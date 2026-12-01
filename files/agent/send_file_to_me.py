"""Send the user a file on Slack, as the app's bot, with a short note.
Usage: send_file_to_me.py <file> "note"
It always goes to the user and nowhere else, and the note always starts with "Claude: ".
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

if len(sys.argv) != 3:
    raise SystemExit('usage: send_file_to_me.py <file> "note"')
common.send_file_to_me(sys.argv[1], sys.argv[2])
print("file sent to the user on Slack")
