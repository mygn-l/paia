#!/usr/bin/env bash
# Restarts everything: stop.sh, then start.sh, so the agents start fresh sessions from this repo as it is now
# (each prepares its latest settings, instructions and plug-ins as it starts). It always restarts, even mid-work.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/.agent-state"

# Carry on in the background, so restarting from inside the developer's or the secretary's session
# (which this closes) doesn't cut the restart short.
if [ -z "${RESTART_DETACHED:-}" ]; then
  mkdir -p "$STATE"
  RESTART_DETACHED=1 setsid nohup bash "$0" > "$STATE/restart.log" 2>&1 < /dev/null &
  echo "Restarting in the background (log: $STATE/restart.log)."
  exit 0
fi

bash "$REPO/stop.sh"
bash "$REPO/start.sh"
for _ in $(seq 1 24); do  # the agents' two sessions open within 2 minutes
  [ "$(tmux -L agent ls 2>/dev/null | wc -l)" = 2 ] && break
  sleep 5
done
tmux -L agent ls
