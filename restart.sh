#!/usr/bin/env bash
# Restarts the user's agent with fresh sessions, after writing the latest rules, settings and
# instructions from this repo, and reopens the user's own session fresh. Starts it if it isn't
# running. It always restarts, even mid-work.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/.agent-state"
export PATH="$HOME/.local/bin:$PATH"

# Carry on in the background, so restarting from inside the user's main session (which this
# closes) doesn't cut the restart short.
if [ -z "${RESTART_DETACHED:-}" ]; then
  mkdir -p "$STATE"
  RESTART_DETACHED=1 setsid nohup bash "$0" > "$STATE/restart.log" 2>&1 < /dev/null &
  echo "Restarting in the background (log: $STATE/restart.log)."
  exit 0
fi

bash "$REPO/install.sh"
sudo systemctl stop agent 2>/dev/null || true
sudo systemctl stop "code-server@$(whoami)" 2>/dev/null || true  # started again, fresh, by start.sh
sudo systemctl stop filebrowser 2>/dev/null || true  # the same
tmux -L agent kill-server 2>/dev/null || true
rm -f "$STATE/developer.json" "$STATE/secretary.json"  # fresh sessions
tmux kill-session -t main 2>/dev/null || true  # The user's session: reopened fresh by start.sh
bash "$REPO/start.sh"
for _ in $(seq 1 24); do
  [ "$(tmux -L agent ls 2>/dev/null | wc -l)" = 2 ] && break
  sleep 5
done
tmux -L agent ls
