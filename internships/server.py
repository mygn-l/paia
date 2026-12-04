"""The user's internship lists: the site, on this machine's localhost only (links.INTERNSHIPS_PORT). Routes only;
checking is in clean.py, the database in store.py, and the page's layout in shape.py. Run by the internships service (setup.sh).
Every request answers with the whole list (what the page redraws from), or {"error": ...}
with the status that says what went wrong: 400 for input, 404 for what isn't there,
409 for a name already in the list, 503 when the database can't be reached."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # its own clean.py and store.py first: the other site has the same names
import clean  # noqa: E402
import config  # noqa: E402
import shape  # noqa: E402
import store  # noqa: E402
import site_login  # noqa: E402

DB = None


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, content_type="application/json"):
        payload = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(payload)

    def whole(self, list_name):
        return shape.to_page(list_name, store.records(DB, list_name))

    def respond(self, action):
        try:
            self.send(200, action())
        except json.JSONDecodeError:
            self.send(400, {"error": "the request is not valid JSON"})
        except store.NotFound as e:
            self.send(404, {"error": str(e)})
        except store.Duplicate as e:
            self.send(409, {"error": str(e)})
        except LookupError as e:
            self.send(404, {"error": str(e.args[0])})
        except ValueError as e:
            self.send(400, {"error": str(e)})
        except Exception as e:  # the cluster can't be reached, or the key is wrong
            self.send(503, {"error": f"database: {type(e).__name__}"})

    def do_GET(self):
        if site_login.handle(self, "INTERNSHIPS_PASSWORD", "Internship lists"):  # sign in first (general/site_login.py)
            return
        if self.path in config.PAGES:
            return self.send(200, (config.HERE / "index.html").read_bytes(), "text/html")
        parts = self.path.split("/")
        if len(parts) == 3 and parts[1] == "api":
            return self.respond(lambda: self.whole(clean.clean_list(parts[2])))
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if site_login.handle(self, "INTERNSHIPS_PASSWORD", "Internship lists"):  # sign in first (general/site_login.py)
            return
        parts = self.path.split("/")
        if parts[:2] != ["", "api"] or len(parts) not in (3, 4) or (len(parts) == 4 and parts[3] not in ("details", "remove")):
            return self.send(404, {"error": "not found"})

        def action():
            list_name = clean.clean_list(parts[2])
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
            if len(parts) == 3:
                store.add(DB, list_name, *clean.clean_new(body))
            elif parts[3] == "details":
                store.set_details(DB, list_name, *clean.clean_details(list_name, body))
            else:
                store.remove(DB, list_name, clean.clean_name(clean.clean_body(body).get("name")))
            return self.whole(list_name)
        self.respond(action)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    DB = store.connect()
    print(f"Internship lists running at http://localhost:{config.PORT}", flush=True)
    HTTPServer((config.HOST, config.PORT), Handler).serve_forever()
