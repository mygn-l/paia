"""A long-running agent session and its queue, shared by the developer and the task
agent. Every 5 seconds, a queue's check gives its agent the oldest item if the agent
is idle. The session is persistent (restarted if it dies, continuing the same day's
conversation), starts fresh every day at 3AM Eastern, and compacts after 2 quiet hours.

An agent is described by a dict: name, queue (folder), state (file),
workdir, tmux (session name) and remote (Remote Control name).
"""
import json
import re
import shlex
import subprocess
import time
import uuid
from datetime import datetime, timedelta

import common

COMPACT_AFTER = 2 * 60 * 60  # quiet seconds after the last item before compacting
RESET_HOUR = 3
DELIVER_TIMEOUT = 30  # seconds to wait for an item to show up in the conversation
TAIL_BYTES = 256 * 1024  # how much of the conversation's end is read to find its last message
EXIT_TIMEOUT = 20  # seconds to wait for /exit before closing the session by force
TMUX = ["tmux", "-L", "agent"]  # a private tmux server, separate from the user's
TMUX_TIMEOUT = 30
IDLE = "idle"
CONTINUE_TEXT = ("You were shut off at Claude's usage limit in the middle of an item. "
                 "The limit has reset: continue that item where you left off.")


def tmux(*args, check=True, stdin=None):
    return subprocess.run([*TMUX, *args], capture_output=True, text=True,
                          timeout=TMUX_TIMEOUT, check=check, input=stdin)


def session_alive(a):
    return tmux("has-session", "-t", a["tmux"], check=False).returncode == 0


def session_day():
    """The conversation's day. It changes at 3AM US Eastern, not at midnight."""
    return (datetime.now(common.TIMEZONE) - timedelta(hours=RESET_HOUR)).date().isoformat()


def agent_status(a):
    """The session's status as Claude Code reports it (idle, busy, waiting), or None
    while it isn't listed yet."""
    out = subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True,
                         check=True, timeout=TMUX_TIMEOUT).stdout
    for s in json.loads(out or "[]"):
        if s.get("kind") == "interactive" and s.get("cwd") == str(a["workdir"]):
            return s.get("status")
    return None


def transcript(a, session_id):
    folder = re.sub(r"[^A-Za-z0-9]", "-", str(a["workdir"]))
    return common.HOME / ".claude" / "projects" / folder / f"{session_id}.jsonl"


def reply_finished(path):
    """True if the conversation's last message is the agent's finished reply (nothing
    waiting for it, nothing typed since). False if it isn't, or there is no conversation yet."""
    if not path.exists():
        return False
    with open(path, "rb") as f:
        f.seek(max(0, path.stat().st_size - TAIL_BYTES))
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line cut by the seek, or still being written
        if row.get("type") in ("assistant", "user"):
            return row["type"] == "assistant" and row["message"].get("stop_reason") == "end_turn"
    return False


def chat_free(a, state):
    """Can the chat take a new message? Claude's own status says idle, or its last reply is
    finished. The second case is when a leftover background shell keeps Claude's status on busy."""
    return agent_status(a) == IDLE or reply_finished(transcript(a, state["id"]))


def todays_session(state):
    """Today's conversation; a new one after the 3AM reset."""
    if state.get("day") != session_day() or not state.get("id"):
        state.clear()
        state.update({"id": str(uuid.uuid4()), "day": session_day(),
                      "last_item": None, "compacted": False})
    return state


def start_session(a, state):
    """Open the session with Remote Control on, continuing today's conversation."""
    started = transcript(a, state["id"]).exists()  # the conversation already exists
    which = ["--resume", state["id"]] if started else ["--session-id", state["id"]]
    cmd = ["claude", "--remote-control", a["remote"], "--settings", str(a["settings"]), *which]
    a["workdir"].mkdir(exist_ok=True)
    tmux("new-session", "-d", "-s", a["tmux"], "-x", "200", "-y", "50", "-c", str(a["workdir"]), shlex.join(cmd))
    common.say(a["name"], "session started", "(continuing)" if started else "(new)")


def stop_session(a):
    """Close the session with /exit, or by force after EXIT_TIMEOUT seconds."""
    tmux("send-keys", "-t", a["tmux"], "/exit", "Enter", check=False)
    for _ in range(EXIT_TIMEOUT):
        if not session_alive(a):
            return
        time.sleep(1)
    tmux("kill-session", "-t", a["tmux"], check=False)


def type_in(a, text):
    """Paste text into the session (multi-line safe) and press Enter."""
    tmux("load-buffer", "-b", a["tmux"], "-", stdin=text)
    tmux("paste-buffer", "-p", "-d", "-b", a["tmux"], "-t", a["tmux"])
    time.sleep(1)
    tmux("send-keys", "-t", a["tmux"], "Enter")


def delivered(a, session_id, marker):
    """True once the conversation's saved transcript contains `marker`."""
    for _ in range(DELIVER_TIMEOUT):
        path = transcript(a, session_id)
        if path.exists() and marker in path.read_text(errors="replace"):
            return True
        time.sleep(1)
    return False


def oldest_item(queue):
    """(file, item) for the oldest item in `queue`, or None when it's empty."""
    files = sorted(queue.glob("*.json")) if queue.exists() else []
    return (files[0], json.loads(files[0].read_text())) if files else None


def usage_paused():
    """True while the agents are off for Claude's usage limit (see usage_guard.py)."""
    return common.read_json(common.USAGE_GUARD, {}).get("until", 0) > time.time()


def check(a, item_text):
    """Keep agent `a`'s session going, and give it its queue's oldest item if it's idle.
    `item_text(name, item)` is what the agent is given; its first line holds the
    "[item <name>]" marker that confirms delivery."""
    if usage_paused():  # off for Claude's usage limit, see usage_guard.py
        return
    state = common.read_json(a["state"], {})
    alive = session_alive(a)
    if alive and state.get("day") not in (None, session_day()):  # 3AM reset
        if chat_free(a, state):  # never cut off an item in progress
            common.say(a["name"], "daily reset: closing yesterday's session")
            stop_session(a)
            common.write_json(a["state"], todays_session(state))
        return
    state = todays_session(state)
    common.write_json(a["state"], state)
    if not alive:
        start_session(a, state)
        return
    if not chat_free(a, state):
        return
    if state.get("interrupted"):  # shut off mid-item at the usage limit: continue it
        type_in(a, CONTINUE_TEXT)
        state["interrupted"] = False
        common.write_json(a["state"], state)
        return

    found = oldest_item(a["queue"])
    if found is None:
        quiet = state["last_item"] is not None and time.time() - state["last_item"] >= COMPACT_AFTER
        if quiet and not state["compacted"]:
            common.say(a["name"], "compacting after 2 quiet hours")
            type_in(a, "/compact")
            state["compacted"] = True
        common.write_json(a["state"], state)
        return

    path, item = found
    text = item_text(path.stem, item)
    type_in(a, text)
    if not delivered(a, state["id"], f"[item {path.stem}]"):
        raise RuntimeError(f"item {path.stem} was typed in but never reached the {a['name']}")
    path.unlink()
    state.update({"last_item": time.time(), "compacted": False})
    common.write_json(a["state"], state)
    common.say("item given to the", a["name"], path.stem)
