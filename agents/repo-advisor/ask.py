"""Asking the repo advisor, through the MCP server: it runs as its own one-off session that only looks
things up, in the repo's files (its settings), and answers with one idea.
Run it with: python3 -I ask.py key=value ... (the MCP server offers it as a tool)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import asking  # noqa: E402

TOOLS = [asking.advisor_tool("repo-advisor", "ask_repo_advisor", "the repo's files", "Read,Glob,Grep", in_repo=True)]

if __name__ == "__main__":
    asking.main(TOOLS)
