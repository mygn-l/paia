"""The sign-in the user's own sites share (the internship lists and the workouts): his name (NAME) and the site's
password from profile.env. Signing in on the page gives a cookie that keeps him signed in for SESSION_DAYS; the agents'
tools, which call a site's API from this machine, send the same name and password with each request instead. A
session is a signed expiry time, nothing stored: changing the password signs everyone out."""
import base64
import hashlib
import hmac
import html
import time
from urllib.parse import parse_qs

import env_files

SESSION_DAYS = 30
COOKIE = "session"
FAIL_WAIT = 1  # seconds a wrong password waits before its answer, to slow guessing


def credentials(password_key):
    profile = env_files.profile()
    return profile["NAME"], profile[password_key]


def basic_auth(password_key):
    """The Authorization header the agents' tools send."""
    return "Basic " + base64.b64encode(":".join(credentials(password_key)).encode()).decode()


def _signature(password_key, expiry):
    secret = hashlib.sha256(("site session:" + password_key + ":" + credentials(password_key)[1]).encode()).digest()
    return hmac.new(secret, str(expiry).encode(), hashlib.sha256).hexdigest()


def _cookie_ok(handler, password_key):
    for part in (handler.headers.get("Cookie") or "").split(";"):
        name, _, value = part.strip().partition("=")
        expiry, _, signature = value.partition(".")
        if name == COOKIE and expiry.isdigit() and int(expiry) > time.time():
            return hmac.compare_digest(signature, _signature(password_key, int(expiry)))
    return False


def _basic_ok(handler, password_key):
    return hmac.compare_digest(handler.headers.get("Authorization") or "", basic_auth(password_key))


def signed_in(handler, password_key):
    return _cookie_ok(handler, password_key) or _basic_ok(handler, password_key)


def _page(handler, title, status, wrong=False):
    form = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in · {html.escape(title)}</title><style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#f3f1ec;color:#16171a;font:16px/1.4 system-ui,sans-serif}}
@media (prefers-color-scheme:dark){{body{{background:#111214;color:#f2f2f3}}input{{background:#1c1d21!important;color:#f2f2f3;border-color:#2c2e33!important}}}}
form{{display:grid;gap:10px;width:min(320px,88vw)}}h1{{margin:0 0 6px;font-size:1.4rem}}
input{{font:inherit;padding:12px;border-radius:10px;border:1px solid #d9d6cf;background:#fff}}
button{{font:inherit;font-weight:600;padding:12px;border:0;border-radius:10px;background:#e4572e;color:#fff;cursor:pointer}}
p{{margin:0;color:#c0392b;font-size:.9rem}}</style></head><body><form method="post" action="/login">
<h1>{html.escape(title)}</h1><input name="name" placeholder="Name" autocomplete="username" required>
<input name="password" type="password" placeholder="Password" autocomplete="current-password" required>
{'<p>Wrong name or password.</p>' if wrong else ''}<button>Sign in</button></form></body></html>""".encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(form)))
    handler.end_headers()
    handler.wfile.write(form)


def handle(handler, password_key, title):
    """Answer the request if it's the sign-in page, or isn't signed in. Returns True if it answered, False if the
    site should go on with it."""
    path = handler.path.split("?")[0]
    if path == "/login" and handler.command == "GET":
        _page(handler, title, 200)
        return True
    if path == "/login" and handler.command == "POST":
        form = parse_qs(handler.rfile.read(int(handler.headers.get("Content-Length") or 0)).decode(errors="replace"))
        name, password = form.get("name", [""])[0], form.get("password", [""])[0]
        expected = credentials(password_key)
        if not (hmac.compare_digest(name.strip().casefold(), expected[0].casefold()) and hmac.compare_digest(password, expected[1])):
            time.sleep(FAIL_WAIT)
            _page(handler, title, 401, wrong=True)
            return True
        expiry = int(time.time()) + SESSION_DAYS * 86400
        handler.send_response(303)
        handler.send_header("Location", "/")
        handler.send_header("Set-Cookie", f"{COOKIE}={expiry}.{_signature(password_key, expiry)}; Max-Age={SESSION_DAYS * 86400}; "
                                          "Path=/; HttpOnly; Secure; SameSite=Lax")
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return True
    if signed_in(handler, password_key):
        return False
    if path.startswith("/api/"):
        body = b'{"error": "sign in first"}'
        handler.send_response(401)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)
    else:
        handler.send_response(303)
        handler.send_header("Location", "/login")
        handler.send_header("Content-Length", "0")
        handler.end_headers()
    return True
