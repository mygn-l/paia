#!/usr/bin/env bash
# Gives the user a public link to a site running on this VM, so he can open it anywhere, even on
# his phone, and sends him the link on Slack. The link is a free Cloudflare one: random, and new
# each time it starts. It stays up until it is stopped or the VM restarts.
#
#   bash tunnel.sh <port>        start it, or send the link again if it is already up
#   bash tunnel.sh stop <port>   stop it
#   bash tunnel.sh editor        the same for the code editor (code-server): the link and its password go to his work email
#   bash tunnel.sh files         the same for the file manager (File Browser): the link, his name and password go to his work email
#   bash tunnel.sh office        the same for LibreOffice in the browser: the link, his name and password go to his work email
#   bash tunnel.sh obsidian      the same for Obsidian in the browser: the link, his name and password go to his work email
#   bash tunnel.sh internships   the same for his internship lists: the link goes to him on Slack, and only his work email
#                                (WORK_EMAIL in profile.env) gets in: Cloudflare asks for it and sends a one-time code there
set -euo pipefail

HERE="$(dirname "$(readlink -f "$0")")"
REPO="$(dirname "$HERE")"
DIR="$HOME/.agent-state/tunnels"
CLOUDFLARED=/usr/local/bin/cloudflared
TRIES=5           # Cloudflare turns down new free links when they are asked for too often
WAIT_SECONDS=60   # how long each try waits for the link
RETRY_SECONDS=20  # the wait before the next try grows by this much each time

usage() { echo "Usage: bash tunnel.sh <port>|editor|files|office|obsidian|internships | bash tunnel.sh stop <port>|editor|files|office|obsidian|internships" >&2; exit 2; }
[ "${1:-}" = stop ] && { action=stop; port="${2:-}"; } || { action=start; port="${1:-}"; }
port_of() { python3 -I -c "import sys; sys.path.insert(0, '$REPO/general'); import paths, links; print(links.$1)"; }
what="the site on port $port"
login=""  # editor, files, office or obsidian: the link goes to his work email with how to log in (send_login.py)
protect=()  # internships: Cloudflare's email login in front of the link
if [ "$port" = editor ]; then
  port="$(port_of EDITOR_PORT)"
  login=editor
  what="your code editor"
elif [ "$port" = files ]; then
  port="$(port_of FILES_PORT)"
  login=files
  what="your file manager"
elif [ "$port" = office ]; then
  port="$(port_of LIBREOFFICE_PORT)"
  login=office
  what="LibreOffice"
elif [ "$port" = obsidian ]; then
  port="$(port_of OBSIDIAN_PORT)"
  login=obsidian
  what="Obsidian"
elif [ "$port" = internships ]; then
  port="$(port_of INTERNSHIPS_PORT)"
  what="your internship lists"
  protect=(--allowed-mail "$(python3 -I -c "import sys; sys.path.insert(0, '$REPO/general'); import paths, env_files; print(env_files.profile()['WORK_EMAIL'])")")  # only his work email gets in
fi
[[ "$port" =~ ^[0-9]{1,5}$ ]] || usage

mkdir -p "$DIR"
pidfile="$DIR/$port.pid"
log="$DIR/$port.log"
running() { [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; }
link() { grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$log" 2>/dev/null | head -1 || true; }  # empty, not a failure, until Cloudflare gives one
connected() { grep -q 'Registered tunnel connection' "$log" 2>/dev/null; }  # before this, the link doesn't work yet
send() {
  if [ -n "$login" ]; then
    python3 -I "$HERE/send_login.py" "$login" "$1"
    python3 -I "$REPO/tools/notify_me.py" "The link to $what and how to log in are in your work email"
  else
    python3 -I "$REPO/tools/notify_me.py" "Link to $what: $1 (up until it's stopped or the VM restarts)"
  fi
}

bring_pidfile="$DIR/$port.bring.pid"
if [ "$action" = stop ]; then
  if running; then kill "$(cat "$pidfile")"; fi
  if [ -f "$bring_pidfile" ]; then kill "$(cat "$bring_pidfile")" 2>/dev/null || true; fi
  rm -f "$pidfile" "$bring_pidfile"
  echo "Stopped the link to port $port."
  exit 0
fi

# A site the developer shared from its sandbox (share_site.py) isn't on this machine's localhost: bring it here.
if ! curl -s -o /dev/null --max-time 10 "http://localhost:$port/" && [ -S "$HOME/.agent-state/sites/$port.sock" ]; then
  setsid nohup python3 -I "$REPO/sandbox/share_site.py" bring "$port" >"$DIR/$port.bring.log" 2>&1 &
  echo $! >"$bring_pidfile"
  sleep 1
fi
curl -s -o /dev/null --max-time 10 "http://localhost:$port/" || { echo "Nothing answers on port $port; start the site first." >&2; exit 1; }
if running && [ -n "$(link)" ]; then
  send "$(link)"
  echo "Already up, link sent again: $(link)"
  exit 0
fi

for try in $(seq 1 "$TRIES"); do
  setsid nohup "$CLOUDFLARED" tunnel --no-autoupdate --url "http://localhost:$port" "${protect[@]}" >"$log" 2>&1 &
  echo $! >"$pidfile"
  for _ in $(seq 1 "$WAIT_SECONDS"); do
    [ -n "$(link)" ] && connected && break
    running || break
    sleep 1
  done
  url="$(link)"
  if [ -n "$url" ] && connected; then
    send "$url"
    echo "Link sent: $url"
    exit 0
  fi
  if running; then kill "$(cat "$pidfile")"; fi
  rm -f "$pidfile"
  echo "Try $try of $TRIES failed: $(tail -1 "$log")" >&2
  if [ "$try" -lt "$TRIES" ]; then sleep $((try * RETRY_SECONDS)); fi
done
echo "No link after $TRIES tries; see $log" >&2
exit 1
