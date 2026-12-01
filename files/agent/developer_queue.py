"""The developer queue: items (pointers only) wait here, oldest first, for the developer,
which does the big jobs the secretary forwards to it. See session.py for how the agent is kept and given items."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import session  # noqa: E402

CHECK_INTERVAL = 5  # seconds between checks of the agent


def developer():
    return {"name": "developer", "queue": common.DEVELOPER_QUEUE,
            "settings": common.DEVELOPER_SETTINGS, "state": common.DEVELOPER_STATE, "workdir": common.DEVELOPER_WORKDIR, "tmux": "developer", "remote": "developer"}


def item_text(name, item):
    """What the agent is given: the item's pointers, nothing else."""
    return "\n".join([f"New item [item {name}]: {item['source']}, {item['place']}",
                      *common.pointer_lines(item["source"], item["pointers"])])


def check():
    session.check(developer(), item_text)
