#!/usr/bin/env bash
# Opens the user's own Claude session ("main", in tmux, with Remote Control on and permissions
# bypassed), fresh, if it isn't open. Run by start.sh and by the main session guard.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
if ! tmux has-session -t main 2>/dev/null; then
  tmux new-session -d -s main -c "$HOME" "claude --remote-control main --dangerously-skip-permissions"
  sleep 8
  # Claude asks whether to trust the home folder on every start there; answer yes
  if tmux capture-pane -p -t main | grep -q "Yes, I trust this folder"; then
    tmux send-keys -t main Down Enter
  fi
fi
