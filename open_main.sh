#!/usr/bin/env bash
# Opens the user's own Claude session ("main", in tmux, with Remote Control on and permissions
# bypassed), fresh, in its own folder (~/main, whose CLAUDE.md install.sh writes), if it isn't open. Run by start.sh and by the main session guard.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
if ! tmux has-session -t main 2>/dev/null; then
  mkdir -p "$HOME/main"
  tmux new-session -d -s main -c "$HOME/main" "claude --remote-control main --dangerously-skip-permissions"
  sleep 8
  # if Claude asks whether to trust the folder, answer yes
  if tmux capture-pane -p -t main | grep -q "Yes, I trust this folder"; then
    tmux send-keys -t main Down Enter
  fi
fi
