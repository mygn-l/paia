#!/usr/bin/env bash
# The first step on a new VM, once this repo is cloned (see README.md): installs the GitHub CLI and
# Claude Code (on the release channel setup.sh names), logs you in to GitHub and Claude, then opens Claude to set
# up the rest (SETUP.md tells it how).
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"

sudo apt-get update -q
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q gh curl nano

CLAUDE_CHANNEL="$(sed -n 's/^CLAUDE_CHANNEL="\([a-z]*\)".*/\1/p' "$REPO/setup.sh")"  # chosen once, in setup.sh
[ -n "$CLAUDE_CHANNEL" ] || { echo "No CLAUDE_CHANNEL in $REPO/setup.sh" >&2; exit 1; }
if ! command -v claude >/dev/null; then
  curl -fsSL https://claude.ai/install.sh | bash -s "$CLAUDE_CHANNEL"
fi

gh auth status >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web
claude auth status >/dev/null 2>&1 || claude auth login

cd "$REPO"
exec claude "Set up this machine: follow SETUP.md."
