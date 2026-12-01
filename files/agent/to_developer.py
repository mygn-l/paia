"""Forward a job from the secretary to the developer, through the developer queue: what needs
doing, and the links it's about (Slack messages, GitHub activity, or email files).
Usage: to_developer.py "<what needs doing>" <link> [<link> ...]
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poller  # noqa: E402

note, links = sys.argv[1], sys.argv[2:]
if not links:
    raise SystemExit("usage: to_developer.py \"<what needs doing>\" <link> [<link> ...]")
poller.add_item("forwarded by the secretary", note, [{"ts": time.time(), "link": link} for link in links])
print("forwarded to the developer")
