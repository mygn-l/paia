"""The main session guard: every 5 minutes, checks the user's own Claude session ("main" in
tmux, see open_main.sh). It opens the session if it's gone, and turns Remote Control back
on if it dropped while the session is still up, so the user can always reach it from claude.ai."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

CHECK_INTERVAL = 300  # seconds between checks
STARTUP_GRACE = 120  # seconds a new session gets to connect Remote Control before it counts as dropped
TMUX_SESSION = "main"
SESSIONS = common.HOME / ".claude" / "sessions"  # Claude Code's state file for each running session, by process id
RECONNECT = "/remote-control"  # the command that turns Remote Control back on
OPEN_MAIN = common.REPO / "open_main.sh"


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
            common.send_to_me("Remote Control dropped in your main session, so I turned it back on")
        return
    subprocess.run(["bash", str(OPEN_MAIN)], check=True, capture_output=True)
