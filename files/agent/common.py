"""Shared pieces for the poller, the developer queue and the message script: where things
live on disk, the secrets, the Slack API, messaging the user, and the error messages."""
import json
import os
import re
import signal
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = Path.home()
REPO = Path(__file__).resolve().parents[2]  # wherever agent-vm-setup was cloned
PROFILE = REPO / "profile.env"  # about the user: name, Gmail and its app password, website, MongoDB address. The agents can't read it
COMPANY = REPO / "company.env"  # about the company: its Slack workspace's tokens. The agents can't read it
PROFILE_KEYS = ("NAME", "FULL_NAME", "EMAIL", "GMAIL_APP_PASSWORD", "RESUME_URL", "WEBSITE", "SLACK_APP", "INTERNSHIPS_MONGODB_URI", "CODE_SERVER_PASSWORD", "FILE_BROWSER_PASSWORD", "LIBREOFFICE_PASSWORD", "WORK_EMAIL")  # what profile.env must define
COMPANY_KEYS = ("SLACK_USER_TOKEN", "SLACK_BOT_TOKEN")  # what company.env must define
STATE = HOME / ".agent-state"
EMAILS_LIST = STATE / "emails"  # each email to the inbox, as <id>.txt (what the agents read), <id>.json (for replies) and <id>/ (its attachments)
SOURCE_QUEUES = STATE / "source-queues"  # slack.json, github.json, email.json
DEVELOPER_QUEUE = STATE / "developer-queue"  # one file per item, oldest name first
POLLER_STATE = STATE / "poller.json"
DEVELOPER_STATE = STATE / "developer.json"  # the developer's session
SECRETARY_STATE = STATE / "secretary.json"  # the secretary's session
DEVELOPER_SETTINGS = STATE / "developer-settings.json"  # written by install.sh from the repo's copy
SECRETARY_SETTINGS = STATE / "secretary-settings.json"  # the same, plus the internship script, which only the secretary may run
VENV_PYTHON = STATE / "venv" / "bin" / "python"  # Python with the MongoDB driver, made by setup.sh
INTERNSHIPS_SEED = REPO / "files" / "internships-seed.json"  # the default internship lists, one record per line
INTERNSHIPS_URI_SECRET = "INTERNSHIPS_MONGODB_URI"  # The user's personal MongoDB Atlas cluster, in profile.env
INTERNSHIPS_DB = "internships"  # its database; one collection per list
INTERNSHIPS_LISTS = ("companies", "academia", "events", "scholarships", "jobs")
INTERNSHIPS_TIMEOUT_MS = 15000  # how long to look for the cluster before failing
REVIEWER_SETTINGS = STATE / "reviewer-settings.json"  # the reviewer: may look, never change or post
REVIEWER_INSTRUCTIONS = REPO / "agents" / "reviewer.md"
EDITOR_PORT = 8443  # code-server, the user's code editor, on this machine's localhost only (setup.sh); opened with tunnel.sh editor
FILES_PORT = 8444  # File Browser, the user's file manager, on this machine's localhost only (setup.sh); opened with tunnel.sh files
LIBREOFFICE_PORT = 8445  # LibreOffice in the browser, its container's port on this machine's localhost only (setup.sh); opened with tunnel.sh office
UI_REVIEWER_SETTINGS = STATE / "ui-reviewer-settings.json"  # the UI reviewer: clicks around a site, never sees code or page JavaScript
UI_REVIEWER_INSTRUCTIONS = REPO / "agents" / "ui-reviewer.md"
UI_REVIEWER_CHROME = STATE / "ui-reviewer" / "node_modules" / ".bin" / "playwright-mcp"  # its hands on Chrome, installed by setup.sh
DEVELOPER_WORKDIR = HOME / "developer"  # where the developer works
SECRETARY_QUEUE = STATE / "secretary-queue"  # one file per task for the secretary, oldest name first
SCHEDULER_STATE = STATE / "scheduler.json"  # the last day each scheduled task was pushed
SECRETARY_WORKDIR = HOME / "secretary"  # where the secretary works
SCHEDULE = REPO / "files" / "agent" / "schedule.json"  # the scheduled tasks
TIMEZONE = ZoneInfo("America/New_York")  # for the 3AM reset and the schedule
USAGE = STATE / "usage.json"  # Claude's 5-hour and weekly usage, recorded by the agents' status line
USAGE_GUARD = STATE / "usage-guard.json"  # until when the agents are off for the usage limit



def read_env(path, keys):
    """The KEY=value lines of an env file, by name. Raises if the file is missing or doesn't define every key in `keys`."""
    values = {}
    for line in path.read_text().splitlines():
        m = re.match(r"\s*([A-Z_]+)=(.*)$", line)
        if m:
            values[m.group(1)] = m.group(2).strip()
    missing = [k for k in keys if not values.get(k)]
    if missing:
        raise KeyError(f"{path} must define: {', '.join(missing)}")
    return values


def profile():
    """The profile.env values, by name."""
    return read_env(PROFILE, PROFILE_KEYS)


def company():
    """The company.env values, by name."""
    return read_env(COMPANY, COMPANY_KEYS)


def me():
    """The Gmail inbox the agents read and send from. Read when needed, not on import: the agents' sandbox can't read profile.env."""
    return profile()["EMAIL"]


AGENT_HEADER = "X-Agent"  # on every email the agents send
IMAP_HOST = "imap.gmail.com"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
SLACK_PREFIX = "Claude: "  # starts every message the system sends, so it's clear it isn't the user's
SLACK_TIMEOUT = 30
MAIL_TIMEOUT = 15


def say(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def secret(name):
    """A token or password, from profile.env or company.env. Raises if it's missing."""
    values = {**company(), **profile()}
    if name not in values:
        raise KeyError(f"{name} not found in {PROFILE} or {COMPANY}")
    return values[name]


def app_password():
    """The inbox's app password."""
    return profile()["GMAIL_APP_PASSWORD"]


def imap_login():
    """A logged-in IMAP connection to the inbox."""
    import imaplib
    conn = imaplib.IMAP4_SSL(IMAP_HOST, timeout=MAIL_TIMEOUT)
    conn.login(me(), app_password())
    return conn


def send_email(msg):
    """Send an email (an email.message.EmailMessage) from the inbox."""
    import smtplib
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=MAIL_TIMEOUT) as smtp:
        smtp.login(me(), app_password())
        smtp.send_message(msg)


def read_json(path, default):
    """The file's JSON, or `default` if the file doesn't exist yet."""
    if not path.exists():
        return default
    return json.loads(path.read_text())


def write_json(path, value):
    """Write through a temporary file, so a half-written file is never read."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps(value, indent=2))
    os.replace(tmp, path)


def slack_api(method, token="SLACK_USER_TOKEN", **params):
    """Call Slack, with the user's token unless another is named. Raises if Slack says it failed."""
    req = urllib.request.Request(
        f"https://slack.com/api/{method}", data=urllib.parse.urlencode(params).encode(),
        headers={"Authorization": "Bearer " + secret(token)})
    data = json.load(urllib.request.urlopen(req, timeout=SLACK_TIMEOUT))
    if not data.get("ok"):
        raise RuntimeError(f"Slack {method}: {data.get('error')}")
    return data


def my_slack_id():
    """The user's Slack user ID (the user token is his)."""
    return slack_api("auth.test")["user_id"]


def agent_dm():
    """The DM between the user and the Slack app's bot: the only place messages to the user go,
    and where the user's messages to the agent come from. Looked up, so a new app just works."""
    return slack_api("conversations.open", token="SLACK_BOT_TOKEN", users=my_slack_id())["channel"]["id"]


def pointer_lines(source, pointers):
    """An item's pointers as lines for the agent: links (or email files), nothing else."""
    lines = []
    for p in pointers:
        if source == "email":
            lines.append(f"email {p['id']}: {EMAILS_LIST / (p['id'] + '.txt')}")
        elif source == "github":
            lines.append(f"{p['kind']}: {p['link']}")
        else:
            lines.append(p["link"])
    return lines


def send_to_me(text):
    """Message the user as the Slack app's bot (so he's notified), starting with "Claude: "."""
    slack_api("chat.postMessage", token="SLACK_BOT_TOKEN", channel=agent_dm(), text=SLACK_PREFIX + text)


def send_file_to_me(path, note):
    """Upload a file to the user's DM with the app's bot, with a note starting with "Claude: "."""
    data = Path(path).read_bytes()
    up = slack_api("files.getUploadURLExternal", token="SLACK_BOT_TOKEN", filename=Path(path).name, length=len(data))
    urllib.request.urlopen(urllib.request.Request(up["upload_url"], data=data), timeout=SLACK_TIMEOUT)
    slack_api("files.completeUploadExternal", token="SLACK_BOT_TOKEN", channel_id=agent_dm(),
              files=json.dumps([{"id": up["file_id"], "title": Path(path).name}]),
              initial_comment=SLACK_PREFIX + note)


STOPPING = threading.Event()  # set when the program is told to stop


def report_error(part, error):
    """Message the user that `part` hit an error, unless the program is stopping: then parts
    fail because they're being shut down, not because something is wrong."""
    text = f"{type(error).__name__}: {error}"
    say(part, "error:", text)
    if not STOPPING.is_set():
        send_to_me(f"the {part} hit an error: {text}")



def loop(part, step, interval):
    """Run `step` every `interval` seconds forever. An error in a step is messaged
    and the loop goes on."""
    while True:
        try:
            step()
        except Exception as e:
            report_error(part, e)
        time.sleep(interval)


def wait_until_stopped():
    threading.Event().wait()


def run(parts):
    """Run each (part, step, interval) on its own timer, in one program, until it's
    stopped. Messages the user once when it starts and once when it stops (systemctl,
    a reboot, or a crash)."""
    def stop(*_):  # systemctl stop: stop cleanly
        STOPPING.set()
        sys.exit(0)
    signal.signal(signal.SIGTERM, stop)
    send_to_me("the agent started")
    try:
        for part, step, interval in parts:
            threading.Thread(target=loop, args=(part, step, interval), daemon=True).start()
        wait_until_stopped()
    finally:
        send_to_me("the agent stopped")
