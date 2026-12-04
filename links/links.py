"""What the open_link and close_link tools share: checking a target, and running tunnel.sh. Also the ports of
the user's code editor, file manager, LibreOffice, Obsidian, internship lists and workouts, which tunnel.sh and setup.sh read."""
import re
import subprocess
from pathlib import Path

TUNNEL = Path(__file__).resolve().parent / "tunnel.sh"
NAMED = ("editor", "files", "office", "obsidian", "internships", "workouts")
EDITOR_PORT = 8443  # code-server, the user's code editor, on this machine's localhost only (setup.sh)
FILES_PORT = 8444  # File Browser, the user's file manager, on this machine's localhost only (setup.sh)
LIBREOFFICE_PORT = 8445  # LibreOffice in the browser, its container's port on this machine's localhost only (setup.sh)
OBSIDIAN_PORT = 8446  # Obsidian in the browser, its container's port on this machine's localhost only (setup.sh)
INTERNSHIPS_PORT = 4321  # the user's internship lists: the internship site (internships/), on this machine's localhost only
WORKOUTS_PORT = 4322  # the user's workouts: the workout site (workouts/), on this machine's localhost only
TIMEOUT = 20 * 60  # seconds; Cloudflare can take several tries to give a link
TARGET = {"type": "string", "description": "a port number, or editor, files, office, obsidian, internships or workouts"}


def target(args):
    t = str(args["target"])
    if t not in NAMED and not re.fullmatch(r"\d{1,5}", t):
        raise ValueError(f"not a port or one of {', '.join(NAMED)}: {t}")
    return t


def tunnel(*args):
    r = subprocess.run(["bash", str(TUNNEL), *args], capture_output=True, text=True, timeout=TIMEOUT)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-500:])
    return r.stdout.strip() or "done"
