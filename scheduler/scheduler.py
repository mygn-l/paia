"""The agent scheduler: once a minute, it hands the poller (inbox.py) each agent's scheduled tasks (the tasks its settings
list whose task.json has a time of day) when their time comes, once a day, and the silence check once no agent has had
an item for 2 hours (config_helper.takers says who takes a task)."""
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import clock  # noqa: E402
import json_files  # noqa: E402
import log  # noqa: E402
import config_helper  # noqa: E402
import inbox  # noqa: E402
import queues  # noqa: E402
import session  # noqa: E402

CHECK_INTERVAL = 60  # seconds between checks
STATE = paths.STATE / "scheduler.json"  # the last day each agent's scheduled task was given
SILENCE = "silence"  # the silence check's task
SILENCE_AFTER = 2 * 60 * 60  # seconds without any item for any agent before the silence check


def check():
    """Give every task whose time has come today and that wasn't given today yet.
    A task first seen after its time today waits until tomorrow, so turning the
    agent on in the evening doesn't send the morning news."""
    now = datetime.now(clock.TIMEZONE)
    today, time_now = now.date().isoformat(), now.strftime("%H:%M")
    state = json_files.read(STATE, {})
    for agent in config_helper.agents():
        for task in config_helper.tasks_of(agent):
            time_of_day = config_helper.task_time(task)
            if time_of_day is None:
                continue
            key = f"{agent}: {task}"
            if key not in state:
                state[key] = today if time_now >= time_of_day else None
            elif state[key] != today and time_now >= time_of_day:
                inbox.task(task, agent=agent)
                state[key] = today
                log.say("scheduled task given:", key)
    check_silence(state)
    json_files.write(STATE, state)


def check_silence(state):
    """Give the silence check once no agent has had an item for SILENCE_AFTER seconds, counting from
    the last item any was given or the last silence check, whichever is later. It waits while the queue
    of an agent that takes it holds anything, and until that agent's 2-quiet-hours compaction ran, so the
    check never keeps the compaction from happening."""
    key = SILENCE
    sessions = {agent: json_files.read(session.state_file(agent), {}) for agent in config_helper.agents() if config_helper.runs_always(agent)}
    last = max([s.get("last_item") or 0 for s in sessions.values()] + [state.get(key) or 0])
    if not last:  # nothing to count from yet: start counting now
        state[key] = time.time()
        return
    if time.time() - last < SILENCE_AFTER:
        return
    for agent in config_helper.takers(SILENCE):
        compacted = sessions[agent].get("compacted") or not sessions[agent].get("last_item")
        queue = queues.folder(agent)
        if not compacted or (queue.exists() and any(queue.glob("*.json"))):
            return
    if config_helper.takers(SILENCE):
        inbox.task(SILENCE)
        state[key] = time.time()
        log.say("scheduled task given:", key)


if __name__ == "__main__":  # alone: python3 -I scheduler.py
    while True:
        check()
        time.sleep(CHECK_INTERVAL)
