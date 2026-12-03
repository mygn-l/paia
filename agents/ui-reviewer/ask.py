"""Asking the UI reviewer, through the MCP server: a running site's UI is reviewed by a separate
Claude session that can only click around it. Its only tools are Chrome's person-like actions, so it never
sees code or runs page JavaScript, and Chrome reaches no other site. A site the developer shared from its
sandbox (share_site.py) is brought to this machine's localhost for the review. Its findings come back;
nothing is posted anywhere.
Run it with: python3 -I ask.py key=value ... (the MCP server offers it as a tool)."""
from pathlib import Path
from urllib.parse import urlparse
import json
import os
import socket
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import asking  # noqa: E402
import prepare  # noqa: E402
from share_site import bring, socket_file  # noqa: E402

MCP = paths.STATE / "ui-reviewer-mcp.json"  # its connection to the MCP server, written by prepare.py
PLAYWRIGHT = paths.STATE / "ui-reviewer" / "node_modules" / ".bin" / "playwright-mcp"  # its hands on Chrome, installed by setup.sh
CHROME = "/usr/bin/google-chrome-stable"  # installed by setup.sh
TIMEOUT = 30 * 60  # seconds before a review is stopped
LOCAL = ("localhost", "127.0.0.1")
NO_PROXY = "http://127.0.0.1:9"  # nothing listens there, so Chrome reaches only what bypasses it: this machine


def answers(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
        return True
    except OSError:
        return False


def ui_review(args):
    """The review's findings. Raises if the URL isn't a running site on this machine, or the review fails."""
    url, task = args["url"], args["task"]
    u = urlparse(url)
    if u.scheme not in ("http", "https") or u.hostname not in LOCAL:
        raise ValueError(f"not a site on this machine: {url}")
    port = u.port or (443 if u.scheme == "https" else 80)
    if not answers(port):
        if not socket_file(port).exists():
            raise RuntimeError(f"nothing answers on port {port}: start the site and share it (share_site.py {port})")
        bring(port)
    with tempfile.TemporaryDirectory() as empty:  # it runs where there is nothing to read; screenshots go here
        chrome = {"command": str(PLAYWRIGHT),
                  "args": ["--headless", "--isolated", "--executable-path", CHROME, "--output-dir", empty,
                           "--proxy-server", NO_PROXY, "--proxy-bypass", ",".join(LOCAL),
                           "--allowed-origins", f"{u.scheme}://{u.netloc}"]}
        servers = Path(empty, "chrome.json")
        prepare.prepare("ui-reviewer")  # its usual connection, which Chrome joins below
        servers.write_text(json.dumps({"mcpServers": {**json.loads(MCP.read_text())["mcpServers"], "chrome": chrome}}))
        return asking.run("ui-reviewer", f"{url}\n{task}", cwd=empty, mcp_config=servers, timeout=TIMEOUT,
                          extra_args=["--tools", "", "--strict-mcp-config"],
                          env={**os.environ, "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}) or "No findings."


TOOLS = [{"name": "ui_review", "run": ui_review,
          "description": "Have the UI reviewer click around a running site on this machine (or one shared from your sandbox with "
                       "share_site.py) and report what's wrong. It never sees code. Takes up to 30 minutes.",
          "inputSchema": {"type": "object", "required": ["url", "task"], "properties": {
              "url": {"type": "string", "description": "http://localhost:<port>/..."},
              "task": {"type": "string", "description": "what to check"}}}}]

if __name__ == "__main__":
    asking.main(TOOLS)
