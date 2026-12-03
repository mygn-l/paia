"""The secretary queue: short tasks wait here, oldest first, for the secretary (the user's
messages to the Slack app, and scheduled tasks). The secretary does them itself
and forwards big jobs to the developer. See session.py for how it's kept and given tasks."""
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import session  # noqa: E402

CHECK_INTERVAL = 5  # seconds between checks of the agent


def secretary():
    return {"name": "secretary", "queue": common.SECRETARY_QUEUE,
            "settings": common.SECRETARY_SETTINGS, "state": common.SECRETARY_STATE, "workdir": common.SECRETARY_WORKDIR,
            "tmux": "secretary", "remote": "secretary"}


def add_task(name, task):
    """One task in the secretary queue."""
    common.write_json(common.SECRETARY_QUEUE / f"{time.time_ns():020d}-{uuid.uuid4().hex[:6]}.json",
                      {"added": time.time(), "name": name, "task": task})


def item_text(name, task):
    """What the secretary is given."""
    return "\n".join(line for line in (f"[item {name}] {task['name']}", task["task"]) if line)


def check():
    session.check(secretary(), item_text)
