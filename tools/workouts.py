"""The workouts tool, brought by the workouts plug-in: the user's workout plan and the sets he's done, through his
workout site's own API (the same requests its page sends), so the site stays the only thing that touches its file.
A tool of the MCP server."""
import json
import urllib.error
import urllib.parse
import urllib.request

from links import WORKOUTS_PORT
import site_login

SITE = f"http://127.0.0.1:{WORKOUTS_PORT}/api"
TIMEOUT = 15  # seconds


def call(path, body=None):
    request = urllib.request.Request(SITE + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": site_login.basic_auth("WORKOUTS_PASSWORD")})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(json.loads(e.read() or b"{}").get("error", f"the site answered {e.code}")) from None


def query(args):
    return "?" + urllib.parse.urlencode({"date": args["date"]}) if args.get("date") else ""


def run(args):
    action = args["action"]
    if action == "day":
        result = call("/day" + query(args))
    elif action == "week":
        result = call("/week" + query(args))
    elif action == "plan":
        result = call("/plan")
    elif action == "check":
        result = call("/check", {k: args.get(k) for k in ("date", "name", "set", "done")})
    elif action == "set_day":
        result = call("/plan", {"weekday": args.get("weekday"), "exercises": args.get("exercises")})
    else:
        raise ValueError(f"no action '{action}'")
    return json.dumps(result, ensure_ascii=False)


TOOLS = [{"name": "workouts", "run": run,
          "description": "The user's workout plan and the sets he's done (the same as on his workout page). Actions: day (a "
                         "date's exercises, each with its sets done; today if no date), week (sets done of sets planned for "
                         "the 7 days ending on a date), plan (the whole plan by weekday), check (mark one set done or not: "
                         "date, name, set from 0, done), set_day (replace a weekday's exercises). Returns JSON, or what's wrong.",
          "inputSchema": {"type": "object", "required": ["action"], "properties": {
              "action": {"type": "string", "enum": ["day", "week", "plan", "check", "set_day"]},
              "date": {"type": "string", "description": "YYYY-MM-DD"},
              "name": {"type": "string", "description": "an exercise's name, for check"},
              "set": {"type": "integer", "description": "which set, from 0, for check"},
              "done": {"type": "boolean", "description": "for check"},
              "weekday": {"type": "string", "description": "monday to sunday, for set_day"},
              "exercises": {"type": "array", "description": "for set_day: [{group, name, sets, reps, load, note}]",
                            "items": {"type": "object"}}}}}]
