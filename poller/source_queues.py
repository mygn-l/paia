"""The source queues: each check (Slack, GitHub, email) puts a pointer to each new thing here, under its
place (a Slack conversation, a PR, an email thread), until the poller moves the place's finished burst on.
Pointers only: the agent reads the content itself (an email's is saved on this machine for it)."""
import paths
import json_files
import mail

SOURCE_QUEUES = paths.STATE / "source-queues"  # slack.json, github.json, email.json


def queue_file(source):
    return SOURCE_QUEUES / f"{source}.json"


def add_pointer(source, place, pointer):
    """Put a pointer ({"ts": seconds, ...}) into `source`'s queue, under `place`."""
    queue = json_files.read(queue_file(source), {})
    queue.setdefault(place, []).append(pointer)
    json_files.write(queue_file(source), queue)


def pointer_lines(source, pointers):
    """An item's pointers as lines for the agent: links (or email files), nothing else."""
    lines = []
    for p in pointers:
        if source == "email":
            lines.append(f"email {p['id']}: {mail.EMAILS_LIST / (p['id'] + '.txt')}")
        elif source == "github":
            lines.append(f"{p['kind']}: {p['link']}")
        else:
            lines.append(p["link"])
    return lines
