#!/usr/bin/env bash
# The first step on a new VM, once this repo is cloned (see README.md): installs the GitHub CLI and
# Claude Code (the version setup.sh pins), logs you in to GitHub and Claude, then opens Claude to set
# up the rest (SETUP.md tells it how).
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"

sudo apt-get update -q
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q gh curl nano

CLAUDE_VERSION="$(sed -n 's/^CLAUDE_VERSION="\(.*\)"$/\1/p' "$REPO/setup.sh")"  # pinned once, in setup.sh
[ -n "$CLAUDE_VERSION" ] || { echo "No CLAUDE_VERSION in $REPO/setup.sh" >&2; exit 1; }
if [ "$(claude --version 2>/dev/null | cut -d' ' -f1)" != "$CLAUDE_VERSION" ]; then
  curl -fsSL https://claude.ai/install.sh | bash -s "$CLAUDE_VERSION"
fi

gh auth status >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web
claude auth status >/dev/null 2>&1 || claude auth login

cd "$REPO"
exec claude "Set up this machine: follow SETUP.md."
