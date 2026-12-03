"""Share a site the developer runs inside its sandbox with what runs outside it (the UI reviewer,
tunnel.sh). On Linux each sandboxed command has its own localhost, so a site started there can't be
reached from outside. Inside, next to the site, `share_site.py <port>` passes each connection made
to a socket file (SITES/<port>.sock) on to the site; outside, `share_site.py bring <port>` listens on
this machine's localhost:<port> and passes each connection into that socket file. Both run until
stopped. Start the site and share it together, in the background: <start the site> & share_site.py <port>
"""
import os
import socket
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
from proxy_relay import pipe  # noqa: E402

SITES = paths.STATE / "sites"  # one socket file per shared site, named by its port
BACKLOG = 64


def socket_file(port):
    return SITES / f"{port}.sock"


def pass_on(client, port):
    """Connect one client to the site on this sandbox's localhost, and relay both ways."""
    try:
        site = socket.create_connection(("127.0.0.1", port))
    except OSError:
        client.close()
        return
    threading.Thread(target=pipe, args=(client, site), daemon=True).start()
    pipe(site, client)
    client.close()


def bring(port):
    """Outside the sandbox: serve the shared site on this machine's localhost:port, in the background."""
    listener = socket.create_server(("127.0.0.1", port), backlog=BACKLOG)

    def relay(client):
        try:
            site = socket.socket(socket.AF_UNIX)
            site.connect(str(socket_file(port)))
        except OSError:
            client.close()
            return
        threading.Thread(target=pipe, args=(client, site), daemon=True).start()
        pipe(site, client)
        client.close()

    def serve():
        while True:
            client, _ = listener.accept()
            threading.Thread(target=relay, args=(client,), daemon=True).start()
    threading.Thread(target=serve, daemon=True).start()


def share(port):
    SITES.mkdir(parents=True, exist_ok=True)
    path = socket_file(port)
    path.unlink(missing_ok=True)  # left by a share that was stopped
    listener = socket.socket(socket.AF_UNIX)
    listener.bind(str(path))
    os.chmod(path, 0o600)
    listener.listen(BACKLOG)
    print(f"sharing port {port} at {path}", flush=True)
    while True:
        client, _ = listener.accept()
        threading.Thread(target=pass_on, args=(client, port), daemon=True).start()


if __name__ == "__main__":
    if sys.argv[1] == "bring":
        bring(int(sys.argv[2]))
        threading.Event().wait()
    else:
        share(int(sys.argv[1]))
