"""Runs admin: the user's own Claude session ("admin" in tmux, with Remote Control on and permissions bypassed, in
~/admin). Run it with: python3 -I run.py (the agent program, main.py, runs it): every 5 minutes it opens
the session if it's gone, and turns Remote Control back on if it dropped while the session is up, so the user can
always reach it from claude.ai. python3 -I run.py open prepares admin and opens its session once (start.sh does)."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import prepare  # noqa: E402
import slack  # noqa: E402

CHECK_INTERVAL = 300  # seconds between checks
STARTUP_GRACE = 120  # seconds a new session gets to connect Remote Control before it counts as dropped
NAME = "admin"  # the agent, its tmux session, its Remote Control name and its work folder (~/admin)
TMUX_SESSION = NAME
SESSIONS = paths.HOME / ".claude" / "sessions"  # Claude Code's state file for each running session, by process id
RECONNECT = "/remote-control"  # the command that turns Remote Control back on
OPEN_WAIT = 8  # seconds for Claude to start before checking whether it asks to trust the folder


def tmux(*args):
    return subprocess.run(["tmux", *args], capture_output=True, text=True)


def remote_connected(pid):
    """Whether Claude Code's state for the session in process `pid` holds a Remote Control
    session: Claude Code sets bridgeSessionId when it connects and clears it when it drops."""
    state = SESSIONS / f"{pid}.json"
    return state.exists() and bool(json.loads(state.read_text()).get("bridgeSessionId"))


def check():
    if tmux("has-session", "-t", TMUX_SESSION).returncode == 0:
        pid, created = tmux("display-message", "-p", "-t", TMUX_SESSION, "#{pane_pid} #{session_created}").stdout.split()  # the pane runs claude itself
        if time.time() - int(created) < STARTUP_GRACE:  # just opened: Remote Control may still be connecting
            return
        if not remote_connected(pid):
            tmux("send-keys", "-t", TMUX_SESSION, RECONNECT, "Enter")
            slack.send_to_me("Remote Control dropped in your admin session, so I turned it back on")
        return
    open_main()


def open_main():
    """Prepare admin (see prepare.py: its instructions, plug-ins and connection to the MCP server), then open its
    session, if it isn't open, answering yes if Claude asks whether to trust the folder."""
    if tmux("has-session", "-t", TMUX_SESSION).returncode == 0:
        return
    prepare.prepare(NAME, workdir=paths.HOME / NAME, claude_settings=False)
    tmux("new-session", "-d", "-s", TMUX_SESSION, "-c", str(paths.HOME / NAME),
         f"claude --remote-control {NAME} --model opus --effort high --dangerously-skip-permissions --mcp-config {paths.STATE / f'{NAME}-mcp.json'}")
    time.sleep(OPEN_WAIT)
    if "Yes, I trust this folder" in tmux("capture-pane", "-p", "-t", TMUX_SESSION).stdout:
        tmux("send-keys", "-t", TMUX_SESSION, "Down", "Enter")


if __name__ == "__main__":
    if sys.argv[1:] == ["open"]:
        open_main()
    else:
        while True:
            check()
            time.sleep(CHECK_INTERVAL)
