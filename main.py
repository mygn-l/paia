"""The user's agent, the program systemd runs: the poller (each source and its inbox on its own timer), the
scheduler (every minute) and the usage guard (every 5 minutes), each in its own thread, and every always-running
agent, each by running its own run.py (agents/<agent>/run.py) as its own process, so it starts and stops as one.
It messages the user when it starts and when it stops. An error (anything a part's code doesn't catch) ends that
part, or that agent's process: Python writes the crash report to the error output, and the program ends too,
stopping the rest, and stays stopped until it's started again."""
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import config_helper  # noqa: E402
import poller  # noqa: E402
import queues  # noqa: E402
import scheduler  # noqa: E402
import slack  # noqa: E402
import usage_guard  # noqa: E402

QUEUE_INTERVAL = 5  # seconds between looks at each queue


def parts():
    """(part, step, interval) for every part that runs in the program itself, wired as the agents' settings say:
    the poller's routes from what each receives, and a queue for each agent that has one attached."""
    return [*poller.parts(config_helper.routes()),
            *[(f"queue ({agent})", lambda agent=agent: queues.feed(agent), QUEUE_INTERVAL) for agent in config_helper.agents() if config_helper.has_queue(agent)],
            ("agent scheduler", scheduler.check, scheduler.CHECK_INTERVAL),
            ("usage guard", usage_guard.check, usage_guard.CHECK_INTERVAL)]


def loop(step, interval):
    """Run `step` every `interval` seconds forever. An error ends it."""
    while True:
        step()
        time.sleep(interval)


def run():
    def stop(*_):  # systemctl stop: stop cleanly
        sys.exit(0)
    signal.signal(signal.SIGTERM, stop)
    slack.send_to_me("the agent started")
    agents = []
    try:
        threads = [threading.Thread(target=loop, args=(step, interval), name=part, daemon=True)
                   for part, step, interval in parts()]
        for t in threads:
            t.start()
        agents = [subprocess.Popen([sys.executable, "-I", str(paths.AGENTS / agent / "run.py")])
                  for agent in config_helper.agents() if config_helper.runs_always(agent)]
        while all(t.is_alive() for t in threads) and all(a.poll() is None for a in agents):  # a part or an agent that ended hit an error
            time.sleep(1)
        sys.exit(1)  # stays stopped until it's started again
    finally:
        for a in agents:
            if a.poll() is None:
                a.terminate()
        slack.send_to_me("the agent stopped")


if __name__ == "__main__":
    run()
