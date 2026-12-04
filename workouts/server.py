"""The user's workout plan: the site, on this machine's localhost only (links.WORKOUTS_PORT). Routes only; checking is
in clean.py and the file in store.py. Every answer is JSON, or {"error": ...} with 400 for input and 404 for what isn't
there. Run by the workouts service (setup.sh).

  GET  /api/day?date=YYYY-MM-DD    that date's exercises, each with its sets done (today by default)
  GET  /api/week?date=YYYY-MM-DD   the 7 days ending on that date: sets done of sets planned, each day
  GET  /api/plan                   the whole plan, by weekday
  GET  /api/all                    the plan, every date's sets done, and today: what the page loads once
  POST /api/check                  {"date", "name", "set": 0-based, "done": true or false}
  POST /api/plan                   {"weekday", "exercises": [{"group", "name", "sets", "reps", "load", "note"}]}"""
import datetime
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # its own clean.py and store.py first: the other site has the same names
import clock  # noqa: E402
import clean  # noqa: E402
import links  # noqa: E402
import store  # noqa: E402
import site_login  # noqa: E402

PAGE = Path(__file__).resolve().parent / "index.html"


def today():
    return datetime.datetime.now(clock.TIMEZONE).date().isoformat()


def day_view(day):
    weekday = clean.weekday_of(day)
    return {"date": day, "weekday": weekday, "today": today(), "exercises": store.day(day, weekday)}


def week_view(last):
    end = datetime.date.fromisoformat(last)
    days = []
    for back in range(6, -1, -1):
        d = (end - datetime.timedelta(days=back)).isoformat()
        exercises = store.day(d, clean.weekday_of(d))
        days.append({"date": d, "weekday": clean.weekday_of(d), "done": sum(sum(e["done"]) for e in exercises),
                     "sets": sum(e["sets"] for e in exercises)})
    return {"days": days}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def respond(self, action):
        try:
            self.send(200, action())
        except json.JSONDecodeError:
            self.send(400, {"error": "the request is not valid JSON"})
        except LookupError as e:
            self.send(404, {"error": str(e)})
        except ValueError as e:
            self.send(400, {"error": str(e)})

    def do_GET(self):
        if site_login.handle(self, "WORKOUTS_PASSWORD", "Workouts"):  # sign in first (general/site_login.py)
            return
        url = urlparse(self.path)
        when = parse_qs(url.query).get("date", [None])[0]
        if url.path == "/":
            return self.send(200, PAGE.read_bytes(), "text/html")
        if url.path == "/api/day":
            return self.respond(lambda: day_view(clean.date(when) if when else today()))
        if url.path == "/api/week":
            return self.respond(lambda: week_view(clean.date(when) if when else today()))
        if url.path == "/api/plan":
            return self.respond(store.plan)
        if url.path == "/api/all":
            return self.respond(lambda: {**store.everything(), "today": today()})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if site_login.handle(self, "WORKOUTS_PASSWORD", "Workouts"):  # sign in first (general/site_login.py)
            return
        path = urlparse(self.path).path
        if path not in ("/api/check", "/api/plan"):
            return self.send(404, {"error": "not found"})

        def action():
            b = clean.body(json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null"))
            if path == "/api/check":
                day = clean.date(b.get("date"))
                if not isinstance(b.get("done"), bool):
                    raise ValueError("done must be true or false")
                store.check(day, clean.weekday_of(day), clean.text("name", b.get("name"), store.NAME_MAX, required=True),
                            clean.count("set", b.get("set"), store.SETS_MAX - 1), b["done"])
                return day_view(day)
            weekday = clean.weekday(b.get("weekday"))
            store.set_plan(weekday, clean.exercises(b.get("exercises")))
            return {"weekday": weekday, "exercises": store.plan()[weekday]}
        self.respond(action)

    def log_message(self, *args):  # each request isn't worth a line in the log
        pass


if __name__ == "__main__":
    print(f"Workouts running at http://localhost:{links.WORKOUTS_PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", links.WORKOUTS_PORT), Handler).serve_forever()
