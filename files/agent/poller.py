"""The poller: every minute it checks Slack, GitHub and the user's inbox, puts a
pointer to each new thing into that source's queue, and moves every finished burst on as
one item: GitHub's to the developer queue, the rest to the secretary queue. Pointers only:
the agent reads the content itself (an email's is saved on this machine for it).

A source queue holds pointers per place (a Slack conversation, a PR, an email thread).
A place's burst is finished once it has been quiet for that source's quiet time.

After the agent was off or couldn't reach Slack (no good check for CATCH_UP_AFTER), the Slack activity it missed
goes to the secretary as one catch-up task instead of one task per burst.
"""
import calendar
import email
import email.policy
import imaplib
import json
import re
import subprocess
import threading
import sys
import time
import uuid
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import secretary_queue  # noqa: E402

POLL_INTERVAL = {"slack": 10, "github": 60, "email": 30}  # seconds between checks of each source
CONVERSATIONS_REFRESH = 300  # seconds the user's list of Slack conversations is remembered
UNKNOWN_CONVERSATION_REFRESH = 30  # least seconds between list refreshes forced by a message from a conversation not in it
ERROR_REPORT_GAP = 600  # least seconds between messages to the user about one source's errors
SOURCE_STATE = {"slack": ("slack_since", "slack_checked"), "github": ("github", "github_started"), "email": ("email_uid",)}  # the state keys each source owns
CATCH_UP_AFTER = 60 * 60  # seconds without a good Slack check after which missed activity is one catch-up task
CATCH_UP_NAME = "slack catch-up"  # how is in agents/secretary-tasks/catch-up.md
QUIET = {"slack": 10, "github": 120, "email": 120}  # seconds of quiet that finish a burst
SLACK_PAGE_SIZE = 100
GH_RETRIES = 2  # extra tries after a GitHub server error
GH_RETRY_WAIT = 10  # seconds between them
GH_TIMEOUT = 60
GH_READY = ("CLEAN", "HAS_HOOKS")  # merge states that mean ready to merge
GH_FAILED = ("FAILURE", "ERROR")  # check results that mean failed
GH_CONFLICT = "DIRTY"
GH_UNKNOWN = "UNKNOWN"  # GitHub is still working the merge state out
GH_LIMIT = "100"


# ---------- source queues ----------
TO_DEVELOPER = {"github"}  # sources whose bursts go straight to the developer, not through the secretary


def queue_file(source):
    return common.SOURCE_QUEUES / f"{source}.json"


def add_pointer(source, place, pointer):
    """Put a pointer ({"ts": seconds, ...}) into `source`'s queue, under `place`."""
    queue = common.read_json(queue_file(source), {})
    queue.setdefault(place, []).append(pointer)
    common.write_json(queue_file(source), queue)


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


def add_item(source, place, pointers):
    """One item in the developer queue (a job the secretary forwards): pointers only."""
    item = {"added": time.time(), "source": source, "place": place, "pointers": pointers}
    common.write_json(common.DEVELOPER_QUEUE / f"{time.time_ns():020d}-{uuid.uuid4().hex[:6]}.json", item)


def move_finished_bursts(source, now):
    """Move every finished burst of `source` on: GitHub activity (about code) straight to the
    developer queue, the rest to the secretary queue, which forwards what needs code. Returns how many."""
    queue = common.read_json(queue_file(source), {})
    moved, waiting = 0, {}
    for place, pointers in queue.items():
        finished, rest = split_bursts(pointers, QUIET[source], now)
        for burst in finished:
            if source in TO_DEVELOPER:
                add_item(source, place, burst)
            else:
                secretary_queue.add_task(f"{source}, {place}", "\n".join(common.pointer_lines(source, burst)))
            moved += 1
        if rest:
            waiting[place] = rest
    common.write_json(queue_file(source), waiting)
    return moved


# ---------- Slack ----------
def my_conversations():
    """IDs of every conversation the user is in: channels, private channels, group DMs, DMs."""
    ids, cursor = set(), ""
    while True:
        data = common.slack_api("users.conversations", types="public_channel,private_channel,mpim,im",
                         exclude_archived="true", limit=200, cursor=cursor)
        ids |= {c["id"] for c in data["channels"]}
        cursor = data.get("response_metadata", {}).get("next_cursor")
        if not cursor:
            return ids


_slack_memory = {"ids": None, "conversations": set(), "fetched": 0.0}


def slack_ids():
    """The user's Slack ID and the agent DM's ID. They never change, so they're looked up once."""
    if _slack_memory["ids"] is None:
        _slack_memory["ids"] = (common.my_slack_id(), common.agent_dm())
    return _slack_memory["ids"]


def remembered_conversations(now, force=False):
    """The user's conversations, remembered for CONVERSATIONS_REFRESH seconds. `force` (a message
    came from one not in the list: the user may have just joined it) refreshes sooner, but not
    more often than UNKNOWN_CONVERSATION_REFRESH."""
    age = now - _slack_memory["fetched"]
    if age >= CONVERSATIONS_REFRESH or (force and age >= UNKNOWN_CONVERSATION_REFRESH):
        _slack_memory["conversations"] = my_conversations()
        _slack_memory["fetched"] = now
    return _slack_memory["conversations"]


def new_slack_messages(since):
    """Messages newer than `since` (Slack timestamp), newest first, from one search
    over everything the user can see. Threads included."""
    day = time.strftime("%Y-%m-%d", time.gmtime(float(since) - 2 * 86400))  # 'after:' is by day, in the user's time zone
    found, page = [], 1
    while True:
        data = common.slack_api("search.messages", query=f"after:{day}", sort="timestamp",
                         sort_dir="desc", count=SLACK_PAGE_SIZE, page=page)
        matches = data["messages"]["matches"]
        newer = [m for m in matches if float(m["ts"]) > float(since)]
        found += newer
        pages = data["messages"].get("paging", {}).get("pages", 1)
        if len(newer) < len(matches) or page >= pages:
            return found
        page += 1


def catch_up_text(checked, missed):
    """The catch-up task: when Slack was last checked, then per conversation how many
    messages it missed and a link to the first."""
    off = datetime.fromtimestamp(checked, common.TIMEZONE).strftime("%Y-%m-%d %H:%M %Z")
    lines = [f"Slack activity missed while the agent was off or couldn't reach Slack (last good check {off}), by conversation:"]
    for pointers in missed.values():
        first = min(pointers, key=lambda p: p["ts"])
        lines.append(f"- {len(pointers)} message(s), from {first['link']}")
    return "\n".join(lines)


def poll_slack(state):
    """First run only records where 'now' is, so old messages aren't replayed. After
    CATCH_UP_AFTER without a check, the missed activity becomes one catch-up task."""
    now = time.time()
    since = state.get("slack_since")
    if since is None:
        state.update({"slack_since": f"{now:.6f}", "slack_checked": now})
        return
    checked = state.get("slack_checked")  # absent until the first check that records it
    catching_up = checked is not None and now - checked >= CATCH_UP_AFTER
    missed = {}  # conversation -> pointers, while catching up
    mine = remembered_conversations(now)
    ming, agent_dm = slack_ids()
    newest = since
    for m in new_slack_messages(since):
        newest = max(newest, m["ts"], key=float)
        channel = m["channel"]["id"]
        pointer = {"ts": float(m["ts"]), "link": m["permalink"]}
        if channel == agent_dm:
            if m.get("user") == ming:  # only the user's; the system's own messages (even a long one Slack split) never come back
                secretary_queue.add_task("message from the user", f"The user sent you a message on Slack: {pointer['link']}")  # no burst: to the secretary, which may forward it to the developer
        else:
            if channel not in mine:
                mine = remembered_conversations(time.time(), force=True)
            if channel in mine and catching_up:
                missed.setdefault(channel, []).append(pointer)
            elif channel in mine:
                add_pointer("slack", channel, pointer)
    if missed:
        secretary_queue.add_task(CATCH_UP_NAME, catch_up_text(checked, missed))
    state.update({"slack_since": newest, "slack_checked": now})


# ---------- GitHub ----------
def gh(*args):
    """Run the GitHub CLI and return its JSON. GitHub's own server errors (HTTP 5xx) are
    retried a few times, since they usually clear. Raises with GitHub's reason if it fails."""
    for attempt in range(GH_RETRIES + 1):
        r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=GH_TIMEOUT)
        if r.returncode == 0:
            return json.loads(r.stdout) if r.stdout.strip() else None
        reason = r.stderr.strip() or r.stdout.strip()
        if not re.search(r"HTTP 5\d\d", reason) or attempt == GH_RETRIES:
            raise RuntimeError(f"gh {' '.join(args)}: {reason}")
        time.sleep(GH_RETRY_WAIT)


def gh_time(iso):
    """'2026-11-24T19:15:47Z' -> seconds. Raises on a missing or malformed time."""
    return float(calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")))


_gh_memory = {"me": None}


def gh_me():
    """The GitHub login the system runs as: whoever `gh` is logged in as. It never changes, so it's looked up once."""
    if _gh_memory["me"] is None:
        _gh_memory["me"] = gh("api", "user")["login"]
    return _gh_memory["me"]


def by_someone_else(user):
    """Someone other than the user, and not a bot."""
    login = (user or {}).get("login", "")
    is_bot = (user or {}).get("type") == "Bot" or login.endswith("[bot]")
    return bool(login) and login != gh_me() and not is_bot


def poll_pr(url, repo, seen, record_only):
    """New activity on one of the user's open PRs, as pointers. `seen` is this PR's
    record of what was already found, updated in place."""
    num = url.rstrip("/").split("/")[-1]
    found = []

    for r in gh("api", f"repos/{repo}/pulls/{num}/reviews?per_page=100") or []:  # 1. reviews
        if r["id"] in seen["reviews"] or r.get("state") == "PENDING":
            continue
        seen["reviews"].append(r["id"])
        if by_someone_else(r.get("user")):
            found.append({"ts": gh_time(r["submitted_at"]), "kind": "review", "link": r["html_url"]})

    for c in gh("api", f"repos/{repo}/issues/{num}/comments?per_page=100") or []:  # 2. comments
        if c["id"] in seen["comments"]:
            continue
        seen["comments"].append(c["id"])
        if by_someone_else(c.get("user")):
            found.append({"ts": gh_time(c["created_at"]), "kind": "comment", "link": c["html_url"]})

    info = gh("pr", "view", url, "--json", "headRefOid,mergeStateStatus,statusCheckRollup")
    sha = info["headRefOid"]
    for c in info.get("statusCheckRollup") or []:  # 4. failed checks
        result = c.get("conclusion") or c.get("state")
        key = f"{sha}:{c.get('name') or c.get('context')}"
        if result in GH_FAILED and key not in seen["failed"]:
            seen["failed"].append(key)
            found.append({"ts": time.time(), "kind": "check failed",
                          "link": c.get("detailsUrl") or c.get("targetUrl") or url})

    merge = info.get("mergeStateStatus")  # 5. merge conflict, 6. ready to merge
    if merge and merge != GH_UNKNOWN:
        before, seen["merge"] = seen["merge"], merge
        if before is not None and merge != before:
            if merge == GH_CONFLICT:
                found.append({"ts": time.time(), "kind": "merge conflict", "link": url})
            elif merge in GH_READY and before not in GH_READY:
                found.append({"ts": time.time(), "kind": "ready to merge", "link": url})

    return [] if record_only else found


def poll_github(state):
    """First run only records what already exists, so old activity isn't replayed."""
    st = state.setdefault("github", {"prs": {}, "review_requests": None})
    record_only = not state.get("github_started")
    open_now = set()
    for pr in gh("search", "prs", "--author=@me", "--state=open", "--limit", GH_LIMIT,
                 "--json", "url,repository") or []:
        url = pr["url"]
        open_now.add(url)
        seen = st["prs"].setdefault(url, {"reviews": [], "comments": [], "failed": [], "merge": None})
        for pointer in poll_pr(url, pr["repository"]["nameWithOwner"], seen, record_only):
            add_pointer("github", url, pointer)
    for url in list(st["prs"]):  # merged or closed: stop tracking
        if url not in open_now:
            del st["prs"][url]

    asked = [pr["url"] for pr in gh("search", "prs", "--review-requested=@me", "--state=open",
                                    "--limit", GH_LIMIT, "--json", "url") or []]  # 3. review requests
    if st["review_requests"] is not None and not record_only:
        for url in sorted(set(asked) - set(st["review_requests"])):
            add_pointer("github", url, {"ts": time.time(), "kind": "review request", "link": url})
    st["review_requests"] = sorted(asked)
    state["github_started"] = True


# ---------- Email ----------
class HtmlText(HTMLParser):
    """The visible text of an HTML email, for emails without a plain-text part."""
    def __init__(self):
        super().__init__()
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        self.hidden += tag in ("script", "style")
        if tag in ("br", "p", "div", "tr", "li"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        self.hidden -= tag in ("script", "style") and self.hidden > 0

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def body_text(msg):
    """The email's text: its plain-text part, or else its HTML part's visible text."""
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    if part.get_content_type() == "text/plain":
        return part.get_content()
    parser = HtmlText()
    parser.feed(part.get_content())
    return re.sub(r"\n\s*\n+", "\n\n", "".join(parser.parts)).strip()


def save_attachments(uid, msg):
    """Save the email's attachments in its own folder. Returns their paths."""
    paths = []
    for n, part in enumerate(msg.iter_attachments(), 1):
        name = Path(part.get_filename() or "").name  # never a path out of the folder
        if name in ("", ".", ".."):
            name = f"attachment-{n}"
        folder = common.EMAILS_LIST / str(uid)
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / name).exists():  # another attachment has the same name
            name = f"{n}-{name}"
        (folder / name).write_bytes(part.get_payload(decode=True) or b"")
        paths.append(folder / name)
    return paths


def save_email(uid, msg):
    """Save one email for the agents: <uid>.txt to read, <uid>.json to reply to it."""
    common.EMAILS_LIST.mkdir(parents=True, exist_ok=True)
    headers = [f"{h}: {msg[h]}" for h in ("From", "To", "Cc", "Date", "Subject") if msg[h]]
    attachments = save_attachments(uid, msg)
    if attachments:
        headers.append("Attachments: " + ", ".join(map(str, attachments)))
    (common.EMAILS_LIST / f"{uid}.txt").write_text("\n".join(headers) + "\n\n" + body_text(msg))
    common.write_json(common.EMAILS_LIST / f"{uid}.json", {
        "from": str(msg["From"] or ""), "reply_to": str(msg["Reply-To"] or ""),
        "subject": str(msg["Subject"] or ""), "message_id": str(msg["Message-ID"] or ""),
        "references": str(msg["References"] or "")})


def poll_email(state):
    """New emails in the inbox, read without marking them read, one pointer each
    under its Gmail thread. First run only records where 'now' is."""
    conn = common.imap_login()
    try:
        conn.select("INBOX", readonly=True)
        criteria = "ALL" if state.get("email_uid") is None else f"UID {state['email_uid'] + 1}:*"  # '*' always returns the last email, even if not new
        uids = [int(u) for u in conn.uid("search", None, criteria)[1][0].split()]
        last = state.get("email_uid")
        state["email_uid"] = max(uids, default=last or 0)
        if last is None:
            return
        for uid in (u for u in uids if u > last):
            meta, raw = conn.uid("fetch", str(uid), "(X-GM-THRID INTERNALDATE BODY.PEEK[])")[1][0]
            thread = re.search(rb"X-GM-THRID (\d+)", meta).group(1).decode()
            arrived = time.mktime(imaplib.Internaldate2tuple(meta))
            save_email(uid, email.message_from_bytes(raw, policy=email.policy.default))
            add_pointer("email", thread, {"ts": arrived, "id": str(uid)})
    finally:
        conn.logout()


# ---------- the loop ----------
SOURCES = {"slack": poll_slack, "github": poll_github, "email": poll_email}
state_lock = threading.Lock()
last_error_report = {}


def report_error(source, error):
    """Message the user about a source's error, at most once per ERROR_REPORT_GAP (a source
    checked every few seconds that fails would otherwise message him every few seconds)."""
    now = time.time()
    if now - last_error_report.get(source, 0) >= ERROR_REPORT_GAP:
        last_error_report[source] = now
        common.report_error(f"poller ({source})", error)
    else:
        common.say(f"poller ({source}) error:", f"{type(error).__name__}: {error}")


def tick(source):
    """One check of `source`. Sources run on separate timers at the same time, so each reads
    and writes only the state keys it owns, under a lock, and never overwrites another's."""
    keys = SOURCE_STATE[source]
    with state_lock:
        saved = common.read_json(common.POLLER_STATE, {})
    mine = {k: saved[k] for k in keys if k in saved}
    try:
        SOURCES[source](mine)
    except Exception as e:
        report_error(source, e)
    with state_lock:
        saved = common.read_json(common.POLLER_STATE, {})
        saved.update(mine)
        common.write_json(common.POLLER_STATE, saved)
    moved = move_finished_bursts(source, time.time())
    if moved:
        common.say(source, ":", moved, "finished burst(s) moved on")


def parts():
    """(part, step, interval) for each source, each on its own timer."""
    return [(f"poller ({source})", lambda source=source: tick(source), POLL_INTERVAL[source]) for source in SOURCES]
