#!/usr/bin/env bash
# Turns the user's agent, code editor, file manager and internship lists on, also after a reboot (run setup.sh first;
# stop.sh turns them off), and opens the user's own Claude session ("admin", in tmux, with Remote Control on and
# permissions bypassed) if it isn't open.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
sudo systemctl enable --now alerts  # before the agent, so its first errors are seen
echo "The alert service is ON."
sudo systemctl enable --now mcp-server  # before the agent, so its agents find their tools
echo "The MCP server is ON."
sudo systemctl enable --now agent
echo "The agent is ON."
sudo systemctl enable --now "code-server@$(whoami)"  # the user's code editor, on localhost only (setup.sh)
echo "Your code editor is ON."
sudo systemctl enable --now filebrowser  # the user's file manager, on localhost only (setup.sh)
echo "Your file manager is ON."
sudo systemctl enable --now internships  # the user's internship lists, on localhost only (setup.sh)
echo "Your internship lists are ON."
sudo systemctl enable --now workouts  # the user's workouts, on localhost only (setup.sh)
echo "Your workouts are ON."

python3 -I "$(dirname "$0")/agents/admin/run.py" open
echo "Your session is open: tmux attach -t admin, or from claude.ai/code."
