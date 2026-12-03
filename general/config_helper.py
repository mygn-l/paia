"""What the agents' and the plug-ins' own files say, read the same way by everything that needs it: the poller,
the scheduler, each agent's prepare step and the MCP server. An agent's settings (agents/<agent>/settings.json)
list what the agent program attaches to it ("attach", like a queue), what the poller's activity it receives
("receives": "github", "slack", "email", "messages" from the user), the company sites in its sandbox
("company_sites"), the plug-ins it takes ("plugins"), the tasks it takes ("tasks": each a plug-in), and what the MCP
server offers it ("tools", "may_ask", "may_send"). A plug-in (plugins/<plug-in>) may have settings, with the tools
it brings ("tools"), and a task.json, with its time of day if it's a task that's scheduled (see task_time)."""
import json
from datetime import datetime, timedelta

import paths
import env_files


def read(path):
    return json.loads(path.read_text()) if path.exists() else {}


def agent_settings(agent):
    return read(paths.AGENTS / agent / "settings.json")


def taken(settings):
    """Every plug-in an agent's settings take: its plug-ins, then its tasks, each once."""
    return list(dict.fromkeys([*settings.get("plugins", []), *settings.get("tasks", [])]))


def plugins_of(agent):
    return taken(agent_settings(agent))


def tasks_of(agent):
    """The tasks `agent` takes."""
    return agent_settings(agent).get("tasks", [])


def task_time(plugin):
    """The task's time of day ("HH:MM") if it's scheduled, None if something else hands it out. Its task.json gives
    it as "HH:MM", or as {"profile": KEY, "minutes_before": N} or {"profile": KEY, "minutes_after": N}: N minutes before
    or after the time KEY holds in profile.env."""
    time = read(paths.PLUGINS / plugin / "task.json").get("time")
    if not isinstance(time, dict):
        return time
    at = datetime.strptime(env_files.profile()[time["profile"]], "%H:%M") + timedelta(minutes=time.get("minutes_after", 0) - time.get("minutes_before", 0))
    return at.strftime("%H:%M")


def plugin_settings(plugin):
    return read(paths.PLUGINS / plugin / "settings.json")


def agents():
    """Every agent, by its folder's name."""
    return sorted(p.name for p in paths.AGENTS.iterdir() if (p / "instructions.md").exists())


def runs_always(agent):
    """An always-running agent has a run.py (an on-demand one has an ask.py)."""
    return (paths.AGENTS / agent / "run.py").exists()


def takers(task):
    """The agents whose settings list `task` among their tasks."""
    return [agent for agent in agents() if task in tasks_of(agent)]


def has_queue(agent):
    """Whether the agent program attaches a queue to `agent`."""
    return "queue" in agent_settings(agent).get("attach", [])


def routes():
    """Which agents each kind of the poller's activity goes to, from every agent's "receives"."""
    found = {}
    for agent in agents():
        for source in agent_settings(agent).get("receives", []):
            found.setdefault(source, []).append(agent)
    return found

