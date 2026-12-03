"""The poller's inbox: how anything else hands the poller something for the agents (the scheduler's tasks, the
MCP server's send, the Slack check's messages from the user and catch-ups). One file per delivery, oldest name
first; the poller routes each one into the right agent's queue (poller.py), and is the only one that does."""
import time
import uuid

import paths
import json_files

INBOX = paths.STATE / "inbox"


def drop(delivery):
    json_files.write(INBOX / f"{time.time_ns():020d}-{uuid.uuid4().hex[:6]}.json", delivery)


def task(name, text="", agent=None):
    """A task, for `agent`, or for every agent that takes it (in its settings' "tasks")."""
    drop({"task": name, "text": text, "agent": agent})


def send(agent, note, links):
    """A job one agent sends another: what needs doing, and the links it's about."""
    drop({"to": agent, "note": note, "links": links})


def message(link):
    """A message from the user to the Slack app."""
    drop({"message": link})
