"""Have a running site's UI reviewed by a separate Claude session that can only click around it:
its only tools are Chrome's person-like actions (ui-reviewer-settings.json), so it never sees code
or runs page JavaScript, and Chrome reaches no other site. A site the developer shared from its
sandbox (share_site.py) is brought to this machine's localhost for the review. Prints the
findings; nothing is posted anywhere. Usage: ui_review.py <http://localhost:port/...> "<what to check>"
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from share_site import bring, socket_file  # noqa: E402

TIMEOUT = 30 * 60  # seconds before a review is stopped
CHROME = "/usr/bin/google-chrome-stable"  # installed by setup.sh
LOCAL = ("localhost", "127.0.0.1")
NO_PROXY = "http://127.0.0.1:9"  # nothing listens there, so Chrome reaches only what bypasses it: this machine
PROMPT = ("Open {url} and use the site as a person would, to check this: {task}\nLook at every screen you reach, "
          "at desktop width and at phone width (390x844). Report what a user would notice, most severe first: "
          "where it is, what you did, what you saw and what you expected. If nothing is wrong, say so.")


def answers(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
        return True
    except OSError:
        return False


def ui_review(url, task):
    """The review's findings. Raises if the URL isn't a running site on this machine, or the review fails."""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or u.hostname not in LOCAL:
        raise ValueError(f"not a site on this machine: {url}")
    port = u.port or (443 if u.scheme == "https" else 80)
    if not answers(port):
        if not socket_file(port).exists():
            raise RuntimeError(f"nothing answers on port {port}: start the site and share it (share_site.py {port})")
        bring(port)
    with tempfile.TemporaryDirectory() as empty:  # it runs where there is nothing to read; screenshots go here
        chrome = {"command": str(common.UI_REVIEWER_CHROME),
                  "args": ["--headless", "--isolated", "--executable-path", CHROME, "--output-dir", empty,
                           "--proxy-server", NO_PROXY, "--proxy-bypass", ",".join(LOCAL),
                           "--allowed-origins", f"{u.scheme}://{u.netloc}"]}
        servers = Path(empty, "chrome.json")
        servers.write_text(json.dumps({"mcpServers": {"chrome": chrome}}))
        r = subprocess.run(["claude", "-p", PROMPT.format(url=url, task=task), "--tools", "",
                            "--strict-mcp-config", "--mcp-config", str(servers),
                            "--settings", str(common.UI_REVIEWER_SETTINGS)],
                           cwd=empty, capture_output=True, text=True, timeout=TIMEOUT,
                           env={**os.environ, "ENABLE_CLAUDEAI_MCP_SERVERS": "false"})
    if r.returncode != 0:
        raise RuntimeError(f"UI review of {url} failed: {(r.stderr or r.stdout).strip()[-500:]}")
    return r.stdout.strip() or "No findings."


if __name__ == "__main__":
    print(ui_review(sys.argv[1], sys.argv[2]))
