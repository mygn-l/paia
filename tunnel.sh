#!/usr/bin/env bash
set -euo pipefail

REPO="$(dirname "$(readlink -f "$0")")"
source "$REPO/config.env"
DIR="$HOME/.paia/tunnels"
CLOUDFLARED=/usr/local/bin/cloudflared
TRIES=5           # Cloudflare turns down new free links when they are asked for too often
WAIT_SECONDS=60   # how long each try waits for the link
RETRY_SECONDS=20  # the wait before the next try grows by this much each time

usage() { echo "Usage: bash tunnel.sh <port>|editor|files|office|obsidian | bash tunnel.sh stop <port>|editor|files|office|obsidian" >&2; exit 2; }
[ "${1:-}" = stop ] && { action=stop; port="${2:-}"; } || { action=start; port="${1:-}"; }
value() {
  [ -f "$REPO/profile.env" ] || return 0
  sed -n "s/^$1=//p" "$REPO/profile.env" | head -1 | sed -E "s/^\"(.*)\"$/\\1/; s/^'(.*)'$/\\1/"
}
login=()
case "$port" in
  editor) port="$EDITOR_PORT"; login=("Password: $(value CODE_SERVER_PASSWORD)") ;;
  files) port="$FILES_PORT"; login=("User name: $(value NAME)" "Password: $(value FILE_BROWSER_PASSWORD)") ;;
  office) port="$LIBREOFFICE_PORT"; login=("User name: $(value NAME)" "Password: $(value LIBREOFFICE_PASSWORD)") ;;
  obsidian) port="$OBSIDIAN_PORT"; login=("User name: $(value NAME)" "Password: $(value OBSIDIAN_PASSWORD)") ;;
esac
[[ "$port" =~ ^[0-9]{1,5}$ ]] || usage

mkdir -p "$DIR"
pidfile="$DIR/$port.pid"
log="$DIR/$port.log"
running() { [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; }
link() { grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$log" 2>/dev/null | head -1 || true; }  # empty, not a failure, until Cloudflare gives one
connected() { grep -q 'Registered tunnel connection' "$log" 2>/dev/null; }  # before this, the link doesn't work yet
show() {
  echo "Link: $1"
  if [ "${#login[@]}" -gt 0 ]; then printf '%s\n' "${login[@]}"; fi
}

if [ "$action" = stop ]; then
  if running; then kill "$(cat "$pidfile")"; fi
  rm -f "$pidfile"
  echo "Stopped the link to port $port."
  exit 0
fi

curl -s -o /dev/null --max-time 10 "http://localhost:$port/" || { echo "Nothing answers on port $port; start the site first." >&2; exit 1; }
if running && [ -n "$(link)" ]; then
  show "$(link)"
  exit 0
fi

for try in $(seq 1 "$TRIES"); do
  setsid nohup "$CLOUDFLARED" tunnel --no-autoupdate --url "http://localhost:$port" >"$log" 2>&1 &
  echo $! >"$pidfile"
  for _ in $(seq 1 "$WAIT_SECONDS"); do
    [ -n "$(link)" ] && connected && break
    running || break
    sleep 1
  done
  url="$(link)"
  if [ -n "$url" ] && connected; then
    show "$url"
    exit 0
  fi
  if running; then kill "$(cat "$pidfile")"; fi
  rm -f "$pidfile"
  echo "Try $try of $TRIES failed: $(tail -1 "$log")" >&2
  if [ "$try" -lt "$TRIES" ]; then sleep $((try * RETRY_SECONDS)); fi
done
echo "No link after $TRIES tries; see $log" >&2
exit 1
