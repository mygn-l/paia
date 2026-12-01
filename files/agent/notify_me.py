"""Message the user on Slack, as the app's bot. Usage: notify_me.py "message"
The message can also come from stdin. It always goes to the user and nowhere else,
and always starts with "Claude: ".
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

common.send_to_me(sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read())
print("sent to the user on Slack")
