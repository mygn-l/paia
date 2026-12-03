"""A queue, attached to an agent by the agent program when the agent's settings list it ("attach": ["queue"]):
what's waiting for the agent, one file per item, oldest name first (the poller puts items in). When the agent's
session is ready (session.py), feed() gives it the oldest item and deletes it once it shows up in the
conversation. An item is either a task (a name, and its text if it has one) or a job about activity somewhere
(its source, its place, and pointers to it)."""
import json
import time
import uuid

import paths
import json_files
import log
import session
import source_queues


def folder(agent):
    """Where what's for `agent` waits: every agent's queue is named after it."""
    return paths.STATE / f"{agent}-queue"


def add(queue, item):
    json_files.write(queue / f"{time.time_ns():020d}-{uuid.uuid4().hex[:6]}.json", {"added": time.time(), **item})


def add_task(queue, name, text=""):
    """A task: its name, and its text if it has one."""
    add(queue, {"name": name, "task": text})


def add_job(queue, source, place, pointers):
    """A job about activity somewhere: pointers only, the agent reads the content itself."""
    add(queue, {"source": source, "place": place, "pointers": pointers})


def item_text(name, item):
    """What the agent is given: the task, or the job's pointers, nothing else."""
    if "source" in item:
        return "\n".join([f"[item {name}] {item['source']}, {item['place']}",
                          *source_queues.pointer_lines(item["source"], item["pointers"])])
    return "\n".join(line for line in (f"[item {name}] {item['name']}", item["task"]) if line)


def oldest(queue):
    """(file, item) for the oldest item in `queue`, or None when it's empty."""
    files = sorted(queue.glob("*.json")) if queue.exists() else []
    return (files[0], json.loads(files[0].read_text())) if files else None


def feed(agent):
    """Give `agent` its queue's oldest item, if there is one and the agent is ready for it."""
    a = session.agent(agent)
    with session.lock(a):
        found = oldest(folder(agent))
        if found is None or not session.ready(a):
            return
        path, item = found
        session.give(a, item_text(path.stem, item), f"[item {path.stem}]")
        path.unlink()
        log.say("item given to the", agent, path.stem)
