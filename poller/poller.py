"""The agent poller: the only way into the agents. It runs each check on its own timer (Slack, email, GitHub) and its
inbox (inbox.py: what the scheduler and the MCP server hand it), and it's the only one that puts anything in an
agent's queue: each task, to the agent it names or every agent that takes it; each job one agent sends another,
to that one; each finished burst of activity, and each message from the user, to the agent its routes say. The
routes are the wiring of whatever runs it (main.py): run alone (python3 -I poller.py) it has none, so
activity is collected and waits. A place's burst is finished once it has been quiet for that source's quiet time
(see source_queues.py)."""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import json_files  # noqa: E402
import log  # noqa: E402
import config_helper  # noqa: E402
import email_check  # noqa: E402
import github_check  # noqa: E402
import inbox  # noqa: E402
import queues  # noqa: E402
import slack_check  # noqa: E402
import source_queues  # noqa: E402

POLLER_STATE = paths.STATE / "poller.json"
SOURCES = {"slack": slack_check, "github": github_check, "email": email_check}  # each has poll(state), INTERVAL, QUIET, STATE_KEYS
INBOX_INTERVAL = 2  # seconds between looks at the inbox
state_lock = threading.Lock()


def split_bursts(pointers, quiet, now):
    """Pointers of one place, split into bursts: pointers less than `quiet` seconds
    apart are one burst. Returns (finished bursts, pointers still waiting). The last
    burst is finished only once `quiet` seconds have passed since its last pointer."""
    pointers = sorted(pointers, key=lambda p: p["ts"])
    bursts = []
    for p in pointers:
        if bursts and p["ts"] - bursts[-1][-1]["ts"] < quiet:
            bursts[-1].append(p)
        else:
            bursts.append([p])
    if bursts and now < bursts[-1][-1]["ts"] + quiet:
        return bursts[:-1], bursts[-1]
    return bursts, []


def move_finished_bursts(source, now, routes):
    """Move every finished burst of `source` on, to the agent `routes` say it goes to; with no route, it waits. Returns how many."""
    queue = json_files.read(source_queues.queue_file(source), {})
    moved, waiting = 0, {}
    for place, pointers in queue.items():
        finished, rest = split_bursts(pointers, SOURCES[source].QUIET, now)
        for burst in finished:
            for agent in routes[source]:
                queues.add_job(queues.folder(agent), source, place, burst)
            moved += 1
        if rest:
            waiting[place] = rest
    json_files.write(source_queues.queue_file(source), waiting)
    return moved


def route(delivery, routes):
    """Put one delivery from the inbox into the right agent's queue; a message from the user with no route waits."""
    if "task" in delivery:
        for agent in [delivery["agent"]] if delivery.get("agent") else config_helper.takers(delivery["task"]):
            queues.add_task(queues.folder(agent), delivery["task"], delivery["text"])
    elif "to" in delivery:
        pointers = [{"ts": time.time(), "link": link} for link in delivery["links"]]
        queues.add_job(queues.folder(delivery["to"]), "forwarded", delivery["note"], pointers)
    elif routes.get("messages"):
        for agent in routes["messages"]:  # no burst: right away
            queues.add_task(queues.folder(agent), "message from the user", delivery["message"])
    else:
        return False
    return True


def read_inbox(routes):
    """Route everything waiting in the inbox, oldest first; what has no route stays."""
    for path in sorted(inbox.INBOX.glob("*.json")) if inbox.INBOX.exists() else []:
        if route(json.loads(path.read_text()), routes):
            path.unlink()


def tick(source, routes):
    """One check of `source`. Sources run on separate timers at the same time, so each reads
    and writes only the state keys it owns, under a lock, and never overwrites another's."""
    keys = SOURCES[source].STATE_KEYS
    with state_lock:
        saved = json_files.read(POLLER_STATE, {})
    mine = {k: saved[k] for k in keys if k in saved}
    try:
        SOURCES[source].poll(mine)
    except Exception as e:  # handled here: the next check tries again
        log.say(f"poller ({source}) check didn't finish, the next one tries again:", f"{type(e).__name__}: {e}")
    with state_lock:
        saved = json_files.read(POLLER_STATE, {})
        saved.update(mine)
        json_files.write(POLLER_STATE, saved)
    moved = move_finished_bursts(source, time.time(), routes) if source in routes else 0
    if moved:
        log.say(source, ":", moved, "finished burst(s) moved on")


def parts(routes):
    """(part, step, interval) for each source and the inbox, each on its own timer. `routes`: which agents
    each source's activity goes to ({"github": ["developer"], ...}), and the user's messages ("messages")."""
    return [*[(f"agent poller ({source})", lambda source=source: tick(source, routes), check.INTERVAL) for source, check in SOURCES.items()],
            ("agent poller (inbox)", lambda: read_inbox(routes), INBOX_INTERVAL)]


def loop(step, interval):
    while True:
        step()
        time.sleep(interval)


if __name__ == "__main__":  # alone: collects, delivers tasks and sends, but no activity (it has no routes)
    threads = [threading.Thread(target=loop, args=(step, interval), name=part) for part, step, interval in parts({})]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
