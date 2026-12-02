#!/usr/bin/env bash
# Writes the user's rules, the advisors, and the agents' settings and instructions from this
# repo to where Claude reads them. Run by setup.sh and restart.sh.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
CODE="$REPO/files/agent"
STATE="$HOME/.agent-state"
say() { printf '\n== %s\n' "$*"; }
RULES="$HOME/.claude/agent-rules"  # the rules with the profile (profile.env) filled in; Claude loads these
render() { python3 -I "$CODE/render.py" "$1" "$2"; }  # a template with the profile's values, the repo's folder and the rules' folder filled in

say "The rules (every file in agents/ but the agents' own instructions), written with the profile filled in, and loaded in full by every Claude session on this machine"
mkdir -p "$HOME/.claude"
rm -rf "$RULES"
mkdir -p "$RULES/secretary-tasks"
for f in "$REPO"/agents/*.md; do
  case "$(basename "$f")" in
    developer.md|secretary.md) ;;  # only the developer and the secretary load these
    *) render "$f" "$RULES/$(basename "$f")"; echo "@$RULES/$(basename "$f")" ;;
  esac
done > "$HOME/.claude/CLAUDE.md"
for f in "$REPO"/agents/secretary-tasks/*.md; do render "$f" "$RULES/secretary-tasks/$(basename "$f")"; done  # the secretary's task notes

say "The three advisors (web, Linear and Slack, repo) the agents may ask when stuck"
mkdir -p "$HOME/.claude/agents"
cp "$REPO"/files/advisors/*.md "$HOME/.claude/agents/"

say "The agents' settings, instructions and work folders"
install -d -m 700 "$STATE"
render "$CODE/agent-settings.json" "$STATE/agent-settings.json"
python3 -I "$CODE/add_company_domains.py" "$STATE/agent-settings.json" ALLOWED_DOMAIN  # the company's sites, for every agent
for agent in developer secretary; do  # the shared settings plus each one's own (the internship script: the secretary's alone)
  render "$CODE/$agent-settings.json" "$STATE/$agent-own.json"
  [ "$agent" = developer ] && python3 -I "$CODE/add_company_domains.py" "$STATE/$agent-own.json" DEVELOPER_DOMAIN  # the company's sites, for the developer only
  python3 -I "$CODE/merge_settings.py" "$STATE/agent-settings.json" "$STATE/$agent-own.json" "$STATE/$agent-settings.json"
  rm "$STATE/$agent-own.json"
done
rm "$STATE/agent-settings.json"
render "$CODE/reviewer-settings.json" "$STATE/reviewer-settings.json"
render "$CODE/ui-reviewer-settings.json" "$STATE/ui-reviewer-settings.json"
mkdir -p "$HOME/developer"
render "$REPO/agents/developer.md" "$HOME/developer/CLAUDE.md"  # loaded only by the developer
mkdir -p "$HOME/secretary"
render "$REPO/agents/secretary.md" "$HOME/secretary/CLAUDE.md"  # loaded only by the secretary
python3 -I - "$HOME/developer" "$HOME/secretary" <<'PY'
import json, sys
from pathlib import Path
f = Path.home() / ".claude.json"  # trust the work folders and their rule imports, so unattended sessions don't stop to ask
d = json.loads(f.read_text()) if f.exists() else {}
for folder in sys.argv[1:]:
    project = d.setdefault("projects", {}).setdefault(folder, {})
    project["hasTrustDialogAccepted"] = True
    project["hasClaudeMdExternalIncludesApproved"] = True  # the agents' instructions load rule files from this repo
    project["hasClaudeMdExternalIncludesWarningShown"] = True
f.write_text(json.dumps(d, indent=2))
PY
