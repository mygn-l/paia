"""Keeping an always-running agent's Claude session going: its run.py runs it, and it's all an agent is. The
session starts fresh each time the agent program starts and every day at 3AM Eastern; while the program runs, a session
that's gone (like after Claude's usage limit, during which it's closed: usage_guard.py) is started again, continuing
the same day's conversation. It compacts after 2 quiet hours. Whatever is attached to the agent (like a queue, queues.py) asks whether it's
ready for something and gives it, through ready() and give(), under the agent's lock, so only one types at a time.

An agent is described by a dict (agent()): its name, and everything that follows from it: its settings and mcp
(its MCP config) files, state (file), workdir, tmux (session name) and remote (Remote Control name).
"""
import contextlib
import fcntl
import json
import re
import shlex
import subprocess
import time
import uuid
from datetime import datetime, timedelta

import paths
import clock
import json_files
import log
import usage_guard

COMPACT_AFTER = 2 * 60 * 60  # quiet seconds after the last item before compacting
RESET_HOUR = 3
DELIVER_TIMEOUT = 30  # seconds to wait for an item to show up in the conversation
TAIL_BYTES = 256 * 1024  # how much of the conversation's end is read to find its last message
EXIT_TIMEOUT = 20  # seconds to wait for /exit before closing the session by force
TMUX = ["tmux", "-L", "agent"]  # a private tmux server, separate from the user's
TMUX_TIMEOUT = 30
IDLE = "idle"
CONTINUE = "continue"  # after the usage limit, see "System" in the agents' instructions
PROMPT = "❯"  # how Claude Code's input box starts on screen, at its very left (menu entries are indented)
ENTER_RETRY = 5  # seconds before pressing Enter again on text still in the input box
ENTER_TRIES = 4


def tmux(*args, check=True, stdin=None):
    return subprocess.run([*TMUX, *args], capture_output=True, text=True,
                          timeout=TMUX_TIMEOUT, check=check, input=stdin)


def session_alive(a):
    return tmux("has-session", "-t", a["tmux"], check=False).returncode == 0


def session_day():
    """The conversation's day. It changes at 3AM US Eastern, not at midnight."""
    return (datetime.now(clock.TIMEZONE) - timedelta(hours=RESET_HOUR)).date().isoformat()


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
    return paths.HOME / ".claude" / "projects" / folder / f"{session_id}.jsonl"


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
    """Prepare the agent (its own prepare, see prepare.py), then open its session with Remote Control on,
    continuing today's conversation."""
    a["prepare"]()
    started = transcript(a, state["id"]).exists()  # the conversation already exists
    which = ["--resume", state["id"]] if started else ["--session-id", state["id"]]
    cmd = ["claude", "--remote-control", a["remote"], "--settings", str(a["settings"]), "--mcp-config", str(a["mcp"]), *which]
    a["workdir"].mkdir(exist_ok=True)
    tmux("new-session", "-d", "-s", a["tmux"], "-x", "200", "-y", "50", "-c", str(a["workdir"]), shlex.join(cmd))
    log.say(a["name"], "session started", "(continuing)" if started else "(new)")


def stop_session(a):
    """Close the session with /exit, or by force after EXIT_TIMEOUT seconds."""
    tmux("send-keys", "-t", a["tmux"], "/exit", "Enter", check=False)
    for _ in range(EXIT_TIMEOUT):
        if not session_alive(a):
            return
        time.sleep(1)
    tmux("kill-session", "-t", a["tmux"], check=False)


def waiting_in_input(a, text):
    """True if `text` (its first line) still sits in the session's input box: typed, not sent. The input box is the
    last screen line that starts with the prompt; menu entries are indented, and sent messages are above it."""
    lines = tmux("capture-pane", "-p", "-t", a["tmux"], check=False).stdout.splitlines()
    inputs = [line for line in lines if line.startswith(PROMPT)]
    return bool(inputs) and inputs[-1][len(PROMPT):].strip() == text.splitlines()[0].strip()  # strip() also drops the prompt's non-breaking space


def type_in(a, text):
    """Paste text into the session (multi-line safe) and press Enter, again while it stays in the input box: Claude
    Code sometimes misses the Enter (seen with Remote Control on, as a long conversation resumes). Raises if it stays."""
    tmux("load-buffer", "-b", a["tmux"], "-", stdin=text)
    tmux("paste-buffer", "-p", "-d", "-b", a["tmux"], "-t", a["tmux"])
    time.sleep(1)
    tmux("send-keys", "-t", a["tmux"], "Enter")
    for _ in range(ENTER_TRIES):
        time.sleep(ENTER_RETRY)
        if not waiting_in_input(a, text):
            return
        tmux("send-keys", "-t", a["tmux"], "Enter")
    raise RuntimeError(f"{text.splitlines()[0]} stayed in the {a['name']}'s input box")


def delivered(a, session_id, marker):
    """True once the conversation's saved transcript contains `marker`."""
    for _ in range(DELIVER_TIMEOUT):
        path = transcript(a, session_id)
        if path.exists() and marker in path.read_text(errors="replace"):
            return True
        time.sleep(1)
    return False


def usage_paused():
    """True while the agents are off for Claude's usage limit (see usage_guard.py)."""
    return json_files.read(usage_guard.USAGE_GUARD, {}).get("until", 0) > time.time()


def state_file(name):
    """An always-running agent's session state: its conversation's id and day, its last item, and so on."""
    return paths.STATE / f"{name}.json"


def agent(name, prepare=None):
    """The always-running agent `name`, everything about it following from its name; `prepare` prepares it
    (see prepare.py) before its session starts."""
    return {"name": name, "state": state_file(name), "prepare": prepare, "lock": paths.STATE / f"{name}.lock",
            "settings": paths.STATE / f"{name}-settings.json", "mcp": paths.STATE / f"{name}-mcp.json",
            "workdir": paths.HOME / name, "tmux": name, "remote": name}


def run(a, interval=5):
    """Run agent `a` until it's stopped: check it every `interval` seconds. Its run.py does this. It starts a fresh
    conversation: today's is forgotten, unless its session is still open."""
    with lock(a):
        if not session_alive(a):
            json_files.write(a["state"], {})
    while True:
        with lock(a):
            check(a)
        time.sleep(interval)


@contextlib.contextmanager
def lock(a):
    """Only one at a time types into the agent's session: the agent's own check, or what's attached to it."""
    a["lock"].parent.mkdir(parents=True, exist_ok=True)
    with open(a["lock"], "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def ready(a):
    """Whether the session can take something now: it's up, today's, not paused, not owed a "continue", and free."""
    if usage_paused() or not session_alive(a):
        return False
    state = json_files.read(a["state"], {})
    return state.get("day") == session_day() and not state.get("interrupted") and chat_free(a, state)


def give(a, text, marker):
    """Type `text` in and wait until `marker` (in its first line) shows up in the conversation. Raises if it
    never does. Call it under lock(a), once ready(a)."""
    state = json_files.read(a["state"], {})
    type_in(a, text)
    if not delivered(a, state["id"], marker):
        raise RuntimeError(f"{marker} was typed in but never reached the {a['name']}")
    state.update({"last_item": time.time(), "compacted": False})
    json_files.write(a["state"], state)


def pause(a):
    """Close the session for Claude's usage limit, noting whether it was mid-item, to continue after the reset."""
    state = json_files.read(a["state"], {})
    state["interrupted"] = agent_status(a) != IDLE
    json_files.write(a["state"], state)
    tmux("kill-session", "-t", a["tmux"], check=False)
    log.say(a["name"], "closed for the usage limit")


def check(a):
    """Keep agent `a`'s session going. Call it under lock(a)."""
    if usage_paused():  # off for Claude's usage limit, see usage_guard.py
        if session_alive(a):
            pause(a)
        return
    state = json_files.read(a["state"], {})
    alive = session_alive(a)
    if alive and state.get("day") not in (None, session_day()):  # 3AM reset
        if chat_free(a, state):  # never cut off an item in progress
            log.say(a["name"], "daily reset: closing yesterday's session")
            stop_session(a)
            json_files.write(a["state"], todays_session(state))
        return
    state = todays_session(state)
    json_files.write(a["state"], state)
    if not alive:
        start_session(a, state)
        return
    if not chat_free(a, state):
        return
    if state.get("interrupted"):  # shut off mid-item at the usage limit: continue it
        type_in(a, CONTINUE)
        state["interrupted"] = False
        json_files.write(a["state"], state)
        return

    quiet = state["last_item"] is not None and time.time() - state["last_item"] >= COMPACT_AFTER
    if quiet and not state["compacted"]:
        log.say(a["name"], "compacting after 2 quiet hours")
        type_in(a, "/compact")
        state["compacted"] = True
        json_files.write(a["state"], state)
