"""The internships tool, brought by the internships plug-in: the user's internship lists, through his internship site's
own API (the same requests its page sends), so the site stays the only thing that touches the database. A name may
be partial; if it could mean more than one entry, nothing changes and the error names them. A tool of the MCP server."""
import json
import re
import unicodedata
import urllib.error
import urllib.request

from links import INTERNSHIPS_PORT
import site_login

SITE = f"http://127.0.0.1:{INTERNSHIPS_PORT}/api"
TIMEOUT = 30  # seconds; the site may wait up to 15 for its database
LISTS = ("companies", "events", "scholarships", "academia", "jobs")
MATCH_LIMIT = 20  # most entries `find` returns, and most an ambiguity names


def call(list_name, action="", body=None):
    """The site's answer: the whole list ({"groups", "details", ...}). Raises with the site's own error."""
    request = urllib.request.Request(f"{SITE}/{list_name}{'/' + action if action else ''}", data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": site_login.basic_auth("INTERNSHIPS_PASSWORD")})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(json.loads(e.read() or b"{}").get("error", f"the site answered {e.code}")) from None


def normalize(name):
    """A name made plain, as the site matches it: no accents, lower case, punctuation as single spaces."""
    text = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[\W_]+", " ", text.casefold()).split())


def entries(page):
    """Every entry of a list: its name, its group and its details."""
    return [{"name": n, "group": g["name"], **page["details"].get(n, {}),
             **({"open_internship": True} if n in page.get("openInternships", []) else {})}
            for g in page["groups"] for n in g["items"]]


def matching(page, text):
    key = normalize(text)
    if not key:
        raise ValueError("nothing to search for")
    return [e for e in entries(page) if key in normalize(e["name"])]


def one(page, text):
    """The entry `text` means: the one named exactly that, else the only one whose name contains it."""
    found = matching(page, text)
    exact = [e for e in found if normalize(e["name"]) == normalize(text)]
    if exact:
        return exact[0]
    if not found:
        raise LookupError(f"no entry named like '{text}'")
    if len(found) > 1:
        raise LookupError(f"more than one entry could be '{text}': {', '.join(e['name'] for e in found[:MATCH_LIMIT])}")
    return found[0]


def run(args):
    list_name, action = args["list"], args["action"]
    if list_name not in LISTS:
        raise ValueError(f"the list must be one of: {', '.join(LISTS)}")
    page = call(list_name)
    if action == "groups":
        return json.dumps({g["name"]: len(g["items"]) for g in page["groups"]}, ensure_ascii=False)
    if action == "list":
        return json.dumps([e for e in entries(page) if e["group"] == args.get("group")], ensure_ascii=False)
    if action == "find":
        return json.dumps(matching(page, args.get("name", ""))[:MATCH_LIMIT], ensure_ascii=False)
    if action == "add":
        call(list_name, body={"name": args.get("name"), **({"group": args["group"]} if args.get("group") else {})})
        return f"added {args.get('name')} to {list_name}"
    entry = one(page, args.get("name", ""))
    if action == "set":
        call(list_name, "details", {**args.get("details", {}), "name": entry["name"]})
    elif action == "applied":
        call(list_name, "details", {"name": entry["name"], "applied": entry.get("applied", 0) + 1})
    elif action == "remove":
        call(list_name, "remove", {"name": entry["name"]})
        return f"removed {entry['name']} from {list_name}"
    else:
        raise ValueError(f"no action '{action}'")
    return json.dumps(one(call(list_name), entry["name"]), ensure_ascii=False)


TOOLS = [{"name": "internships", "run": run,
          "description": "The user's internship lists (the same records he sees on his internship site). Actions: groups "
                         "(each group and its count), list (the entries of one group), find (entries whose name contains "
                         "name), add (name, and group if any), set (details: applied, later, opens, deadline, checked; jobs "
                         "only checked as true or false; 0, false or an empty date removes it), applied (one more "
                         "application), remove. Returns entries as JSON, or what's wrong.",
          "inputSchema": {"type": "object", "required": ["list", "action"], "properties": {
              "list": {"type": "string", "enum": list(LISTS)},
              "action": {"type": "string", "enum": ["groups", "list", "find", "add", "set", "applied", "remove"]},
              "name": {"type": "string", "description": "an entry's name; part of it is enough"},
              "group": {"type": "string"},
              "details": {"type": "object", "description": "for set, like {\"deadline\": \"2027-01-15\", \"later\": true}"}}}}]
