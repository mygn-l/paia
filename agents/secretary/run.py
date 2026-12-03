"""Runs the secretary: a long-running Claude session, kept going by agents/session.py, prepared the way its settings
say. That's all it is: what it's given comes from what the agent program attaches to it, as its settings list
("attach", "receives"). Run it with: python3 -I run.py (the agent program, main.py, runs it)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import prepare  # noqa: E402
import session  # noqa: E402

NAME = "secretary"

if __name__ == "__main__":
    session.run(session.agent(NAME, lambda: prepare.prepare_agent(NAME)))
