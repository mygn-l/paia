"""Asking the web advisor, through the MCP server: it runs as its own one-off session that only looks
things up, in web search (its settings), and answers with one idea.
Run it with: python3 -I ask.py key=value ... (the MCP server offers it as a tool)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import asking  # noqa: E402

TOOLS = [asking.advisor_tool("web-advisor", "ask_web_advisor", "web search", "WebSearch,WebFetch")]

if __name__ == "__main__":
    asking.main(TOOLS)
