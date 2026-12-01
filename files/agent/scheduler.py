"""The scheduler: once a minute, it pushes each scheduled task (schedule.json) into
the secretary queue when its time of day comes, once a day, and a silence check after
2 hours without any item for either agent."""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import render  # noqa: E402
import secretary_queue  # noqa: E402

CHECK_INTERVAL = 60  # seconds between checks
SILENCE_AFTER = 2 * 60 * 60  # seconds without any item for either agent before the silence check
SILENCE_NAME = "silence check"
SILENCE_TASK = "Check whether the silence is weird."  # how is in agents/secretary-tasks/silence.md


def check():
    """Push every task whose time has come today and that wasn't pushed today yet.
    A task first seen after its time today waits until tomorrow, so turning the
    agent on in the evening doesn't send the morning news."""
    now = datetime.now(common.TIMEZONE)
    today, clock = now.date().isoformat(), now.strftime("%H:%M")
    state = common.read_json(common.SCHEDULER_STATE, {})
    for entry in json.loads(common.SCHEDULE.read_text()):
        name = entry["name"]
        if name not in state:
            state[name] = today if clock >= entry["time"] else None
        elif state[name] != today and clock >= entry["time"]:
            secretary_queue.add_task(name, render.render(entry["task"]))
            state[name] = today
            common.say("scheduled task pushed:", name)
    check_silence(state)
    common.write_json(common.SCHEDULER_STATE, state)


def check_silence(state):
    """Push the silence check once neither agent has had an item for SILENCE_AFTER seconds,
    counting from the last item either was given or the last silence check, whichever is
    later. It waits while the secretary queue holds anything, and until the secretary's
    2-quiet-hours compaction ran, so the check never keeps the compaction from happening."""
    secretary = common.read_json(common.SECRETARY_STATE, {})
    developer = common.read_json(common.DEVELOPER_STATE, {})
    last = max(secretary.get("last_item") or 0, developer.get("last_item") or 0, state.get(SILENCE_NAME) or 0)
    if not last:  # nothing to count from yet: start counting now
        state[SILENCE_NAME] = time.time()
        return
    compacted = secretary.get("compacted") or not secretary.get("last_item")
    queue_empty = not common.SECRETARY_QUEUE.exists() or not any(common.SECRETARY_QUEUE.glob("*.json"))
    if time.time() - last >= SILENCE_AFTER and compacted and queue_empty:
        secretary_queue.add_task(SILENCE_NAME, SILENCE_TASK)
        state[SILENCE_NAME] = time.time()
        common.say("scheduled task pushed:", SILENCE_NAME)
