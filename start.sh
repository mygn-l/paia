#!/usr/bin/env bash
# Turns the user's agent, code editor and file manager on (run setup.sh first), and opens the user's own Claude session
# ("main", in tmux, with Remote Control on and permissions bypassed) if it isn't open.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
sudo systemctl enable --now agent
echo "The agent is ON."
sudo systemctl enable --now "code-server@$(whoami)"  # the user's code editor, on localhost only (setup.sh)
echo "Your code editor is ON."
sudo systemctl enable --now filebrowser  # the user's file manager, on localhost only (setup.sh)
echo "Your file manager is ON."

bash "$(dirname "$0")/open_main.sh"
echo "Your session is open: tmux attach -t main, or from claude.ai/code."
