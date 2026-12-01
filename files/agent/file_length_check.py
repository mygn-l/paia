"""Checks that files are short. Run it after creating each file:

  python3 -I ~/agent-vm-setup/files/agent/file_length_check.py <file> [<file> ...]

Prints each file that is over the limit and exits with 1 if there is any.
"""
import sys
from pathlib import Path

MAX_LINES = 100


def problems(path):
    """What is wrong with the file, as a list of messages (empty if it passes)."""
    lines = len(path.read_text().splitlines())
    return [f"{lines} lines, the most is {MAX_LINES}"] if lines > MAX_LINES else []


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit("usage: file_length_check.py <file> [<file> ...]")
    failed = False
    for name in sys.argv[1:]:
        path = Path(name)
        try:
            found = problems(path)
        except (OSError, UnicodeDecodeError) as e:
            found = [str(e)]
        for message in found:
            print(f"{path}: {message}")
        failed = failed or bool(found)
    sys.exit(1 if failed else 0)
