"""The usage guard: every 5 minutes, checks how much of Claude's 5-hour and weekly limits
is used (recorded by the agents' status line, see record_usage.py). At USAGE_LIMIT percent,
it shuts both agents off, even mid-item, until the limit resets; the queues don't restart
them before then (see session.py). The poller keeps collecting meanwhile."""
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import developer_queue  # noqa: E402
import session  # noqa: E402
import secretary_queue  # noqa: E402

CHECK_INTERVAL = 300  # seconds between checks
USAGE_LIMIT = 90  # percent of a limit at which the agents are shut off
WINDOWS = {"five_hour": "5-hour", "seven_day": "weekly"}


def over_limit(usage, now):
    """(window, percent, resets_at) of a limit at or over USAGE_LIMIT that hasn't reset yet,
    the one resetting last if several are; None if none is."""
    hits = [(w, r["used_percentage"], r["resets_at"]) for w, r in (usage.get("rate_limits") or {}).items()
            if w in WINDOWS and r.get("used_percentage", 0) >= USAGE_LIMIT and r.get("resets_at", 0) > now]
    return max(hits, key=lambda h: h[2]) if hits else None


def check():
    now = time.time()
    guard = common.read_json(common.USAGE_GUARD, {})
    if guard:
        if now >= guard["until"]:
            common.write_json(common.USAGE_GUARD, {})
            common.send_to_me("the usage limit has reset: the agents are back on")
        return
    hit = over_limit(common.read_json(common.USAGE, {}), now)
    if hit is None:
        return
    window, percent, resets_at = hit
    common.write_json(common.USAGE_GUARD, {"until": resets_at, "window": window, "percent": percent})
    for a in (developer_queue.developer(), secretary_queue.secretary()):
        if session.session_alive(a):
            state = common.read_json(a["state"], {})
            state["interrupted"] = session.agent_status(a) != session.IDLE  # to continue after the reset
            common.write_json(a["state"], state)
            session.tmux("kill-session", "-t", a["tmux"], check=False)
    back = datetime.fromtimestamp(resets_at, common.TIMEZONE).strftime("%a %-I:%M %p")
    common.send_to_me(f"shut the agents off at {percent:.0f}% of the {WINDOWS[window]} limit; back on {back} Eastern")
