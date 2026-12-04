"""Where things are: the repo and its main folders, the agents' state on this machine, and every folder code can
be in. Importing this lets every part import the code in every other folder, so every entry point imports it first."""
import sys
from pathlib import Path

HOME = Path.home()
REPO = Path(__file__).resolve().parents[1]  # wherever agent-vm-setup was cloned (this file is in its general folder)
AGENTS = REPO / "agents"  # one folder per agent
PLUGINS = REPO / "plugins"  # one folder per plug-in: what it adds to an agent (see agents/prepare.py)
STATE = HOME / ".agent-state"  # the agents' state on this machine: their queues, sessions, settings, saved emails
FOLDERS = [REPO / "general", AGENTS, REPO / "poller", REPO / "scheduler", REPO / "usage-guard",
           REPO / "alerts", REPO / "mcp-server", REPO / "tools", REPO / "links", REPO / "sandbox", REPO / "internships", REPO / "workouts",
           *sorted(p for p in [*AGENTS.iterdir(), *PLUGINS.iterdir()] if p.is_dir() and p.name != "__pycache__")]  # where code can be
for folder in FOLDERS:
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
