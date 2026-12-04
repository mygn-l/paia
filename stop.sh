#!/usr/bin/env bash
# Turns off what start.sh turns on, and keeps it off after a reboot: the agent and its sessions, the MCP server,
# the code editor, the file manager, the internship lists, and last the alert service, so errors while stopping
# are still sent. The next start begins fresh agent sessions. The user's own session (admin) stays open.
# Run from inside the developer's or the secretary's session, it closes that session too: use restart.sh there.
set -euo pipefail
STATE="$HOME/.agent-state"
sudo systemctl disable --now agent 2>/dev/null || true
tmux -L agent kill-server 2>/dev/null || true  # the agents' sessions
rm -f "$STATE/developer.json" "$STATE/secretary.json"  # so the next start begins fresh sessions
echo "The agent is OFF."
sudo systemctl disable --now mcp-server 2>/dev/null || true
echo "The MCP server is OFF."
sudo systemctl disable --now "code-server@$(whoami)" 2>/dev/null || true
echo "Your code editor is OFF."
sudo systemctl disable --now filebrowser 2>/dev/null || true
echo "Your file manager is OFF."
sudo systemctl disable --now internships 2>/dev/null || true
echo "Your internship lists are OFF."
sudo systemctl disable --now workouts 2>/dev/null || true
echo "Your workouts are OFF."
sudo systemctl disable --now alerts 2>/dev/null || true
echo "The alert service is OFF."
