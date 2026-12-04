#!/usr/bin/env bash
# Sets up the user's agent.
#
#   1. Install git and gh, log in to GitHub, clone this repo (see README.md).
#   2. Fill in profile.env and company.env.
#   3. bash setup.sh            sets everything up, left OFF
#   4. bash start.sh            turns it on (bash stop.sh turns it off, bash restart.sh does both)
#
# It asks you to log in to GitHub and to Claude if you aren't already.
# Safe to run more than once. Needs password-free sudo (Google Cloud VMs have it).
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
GENERAL="$REPO/general"
STATE="$HOME/.agent-state"
CLAUDE_CHANNEL="stable"  # Claude Code's release channel: about a week old, skipping releases with major problems; it then updates itself on it
BUN_VERSION="1.4.4"
CLOUDFLARED_VERSION="2026.11.2"  # Cloudflare's tunnel program, for public links to sites on this VM
CODE_SERVER_VERSION="4.145.2"  # the user's code editor in the browser
FILE_BROWSER_VERSION="2.63.23"  # the user's file manager in the browser
PLAYWRIGHT_MCP_VERSION="0.0.86"  # lets the UI reviewer use Chrome (agents/ui-reviewer/ask.py)
LIBREOFFICE_VERSION="25.8.7.3-r0-ls13"  # linuxserver's LibreOffice image: for the agents, and for the user in the browser
OBSIDIAN_VERSION="v1.15.1-ls155"  # linuxserver's Obsidian image: for the user in the browser
MONGOSH_VERSION="2.14.3"  # the MongoDB shell, which Ubuntu doesn't package
say() { printf '\n== %s\n' "$*"; }

say "System packages (sandbox tools, GitHub CLI, git, Python, tmux, Node.js, Java and Maven, C and C++ with CMake and Clang, the Postgres and Redis clients, R, .NET, PDF tools, and the basics of a developer machine: editors, search, build tools)"
sudo apt-get update -q
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q bubblewrap socat gh git python3 python3-venv curl wget tmux unzip zip nodejs npm poppler-utils \
  vim nano less jq ripgrep build-essential htop tree default-jdk maven cmake clang clangd postgresql-client redis-tools r-base dotnet-sdk-10.0

say "Google Chrome"
if ! command -v google-chrome-stable >/dev/null; then
  curl -fsSL -o /tmp/google-chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
  sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q /tmp/google-chrome.deb
  rm -f /tmp/google-chrome.deb
fi

say "Cloudflare's tunnel program $CLOUDFLARED_VERSION (public links to sites on this VM, sent on Slack by links/tunnel.sh)"
if [ "$(cloudflared --version 2>/dev/null | cut -d' ' -f3)" != "$CLOUDFLARED_VERSION" ]; then
  curl -fsSL -o /tmp/cloudflared "https://github.com/cloudflare/cloudflared/releases/download/$CLOUDFLARED_VERSION/cloudflared-linux-amd64"
  sudo install -m 755 /tmp/cloudflared /usr/local/bin/cloudflared
  rm -f /tmp/cloudflared
fi

say "The MongoDB shell, mongosh $MONGOSH_VERSION"
if [ "$(mongosh --version 2>/dev/null)" != "$MONGOSH_VERSION" ]; then
  curl -fsSL -o /tmp/mongosh.tgz "https://github.com/mongodb-js/mongosh/releases/download/v$MONGOSH_VERSION/mongosh-$MONGOSH_VERSION-linux-x64.tgz"
  tar xzf /tmp/mongosh.tgz -C /tmp
  sudo install -m 755 "/tmp/mongosh-$MONGOSH_VERSION-linux-x64/bin/mongosh" /usr/local/bin/mongosh
  rm -rf /tmp/mongosh.tgz "/tmp/mongosh-$MONGOSH_VERSION-linux-x64"
fi

say "Let the sandbox work (Ubuntu's restriction on it off, also after reboots)"
sudo sysctl -q -w kernel.apparmor_restrict_unprivileged_userns=0
echo "kernel.apparmor_restrict_unprivileged_userns=0" | sudo tee /etc/sysctl.d/60-claude-sandbox.conf >/dev/null
if [ -f /etc/apparmor.d/bwrap-userns-restrict ]; then
  sudo ln -sf /etc/apparmor.d/bwrap-userns-restrict /etc/apparmor.d/disable/bwrap-userns-restrict
  sudo apparmor_parser -R /etc/apparmor.d/bwrap-userns-restrict 2>/dev/null || true
fi
bwrap --ro-bind / / --dev /dev --proc /proc --unshare-user --unshare-pid true

say "Claude Code (its $CLAUDE_CHANNEL channel) and Bun $BUN_VERSION"
if ! command -v claude >/dev/null && [ ! -x "$HOME/.local/bin/claude" ]; then
  curl -fsSL https://claude.ai/install.sh | bash -s "$CLAUDE_CHANNEL"
fi
if [ "$("$HOME/.bun/bin/bun" --version 2>/dev/null)" != "$BUN_VERSION" ]; then
  curl -fsSL https://bun.sh/install | bash -s "bun-v$BUN_VERSION"
fi
export PATH="$HOME/.local/bin:$PATH"

say "Logins (GitHub and Claude), only if you aren't logged in yet"
gh auth status >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
claude auth status >/dev/null 2>&1 || claude auth login

say "profile.env and company.env must be filled in"
chmod 600 "$REPO/profile.env" "$REPO/company.env"
python3 -I -c "
import sys; sys.path.insert(0, '$GENERAL'); import paths, env_files
env_files.profile(); env_files.company(); print('profile.env and company.env: OK')"

say "Your code editor: code-server $CODE_SERVER_VERSION, on this VM's localhost only; open it with links/tunnel.sh editor"
if [ "$(code-server --version 2>/dev/null | head -1 | cut -d' ' -f1)" != "$CODE_SERVER_VERSION" ]; then
  curl -fsSL -o /tmp/code-server.deb "https://github.com/coder/code-server/releases/download/v$CODE_SERVER_VERSION/code-server_${CODE_SERVER_VERSION}_amd64.deb"
  sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q /tmp/code-server.deb
  rm -f /tmp/code-server.deb
fi
EDITOR_PORT="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, links; print(links.EDITOR_PORT)")"
mkdir -p "$HOME/.config/code-server"
EDITOR_PASSWORD="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, env_files; print(env_files.profile()['CODE_SERVER_PASSWORD'])")"
install -m 600 /dev/null "$HOME/.config/code-server/config.yaml"
EDITOR_GRACE=2147483  # seconds a closed tab's window keeps running: the most Node's timers allow (about 24.8 days)
printf 'bind-addr: 127.0.0.1:%s\nauth: password\npassword: %s\ncert: false\nreconnection-grace-time: %s\n' "$EDITOR_PORT" "$EDITOR_PASSWORD" "$EDITOR_GRACE" > "$HOME/.config/code-server/config.yaml"

say "Your code editor's settings, shortcuts and extensions, from code-editor/ if you brought them from another machine"
BROUGHT="$REPO/code-editor"  # the user's files as they are: settings.json and keybindings.json (code-server's User folder), extensions.json (its extensions folder)
EDITOR_USER="$HOME/.local/share/code-server/User"
mkdir -p "$EDITOR_USER"
for f in settings.json keybindings.json; do
  if [ -f "$BROUGHT/$f" ] && [ ! -f "$EDITOR_USER/$f" ]; then cp "$BROUGHT/$f" "$EDITOR_USER/$f"; fi  # never over what was changed on this machine since
done
if [ -f "$BROUGHT/extensions.json" ]; then
  python3 -I -c 'import json, sys; print("\n".join(e["identifier"]["id"] for e in json.load(open(sys.argv[1]))))' "$BROUGHT/extensions.json" |
    while read -r extension; do
      if [ -n "$extension" ]; then code-server --install-extension "$extension" >/dev/null; fi
    done
fi

say "Your file manager: File Browser $FILE_BROWSER_VERSION, on this VM's localhost only; open it with links/tunnel.sh files"
if [ "$(filebrowser version 2>/dev/null | cut -d' ' -f3 | cut -d/ -f1)" != "v$FILE_BROWSER_VERSION" ]; then
  curl -fsSL -o /tmp/filebrowser.tar.gz "https://github.com/filebrowser/filebrowser/releases/download/v$FILE_BROWSER_VERSION/linux-amd64-filebrowser.tar.gz"
  tar xzf /tmp/filebrowser.tar.gz -C /tmp filebrowser
  sudo install -m 755 /tmp/filebrowser /usr/local/bin/filebrowser
  rm -f /tmp/filebrowser.tar.gz /tmp/filebrowser
fi
value() { python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, env_files, links; print($1)"; }
FILES_DB="$HOME/.config/filebrowser/filebrowser.db"  # its settings and the user's login
FILES_USER="$(value "env_files.profile()['NAME']")"
FILES_PASSWORD="$(value "env_files.profile()['FILE_BROWSER_PASSWORD']")"
sudo systemctl stop filebrowser 2>/dev/null || true  # its database can't change while it runs
install -d -m 700 "$HOME/.config/filebrowser"
[ -f "$FILES_DB" ] || filebrowser config init -d "$FILES_DB" >/dev/null
filebrowser config set -d "$FILES_DB" --address 127.0.0.1 --port "$(value links.FILES_PORT)" --root "$HOME" >/dev/null
filebrowser users update "$FILES_USER" -d "$FILES_DB" --password "$FILES_PASSWORD" >/dev/null 2>&1 \
  || filebrowser users add "$FILES_USER" "$FILES_PASSWORD" --perm.admin -d "$FILES_DB" >/dev/null
sudo tee /etc/systemd/system/filebrowser.service >/dev/null <<UNIT
[Unit]
Description=the user's file manager
After=network-online.target

[Service]
User=$(whoami)
ExecStart=/usr/local/bin/filebrowser -d $FILES_DB
Restart=always

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload

say "Your internship lists: the internship site (internships/), on this VM's localhost only; open them with links/tunnel.sh internships"
SITE_PYTHON="$STATE/internships"  # the site's own Python, with the MongoDB driver
sudo systemctl stop internships 2>/dev/null || true  # its Python can't be replaced while it runs
install -d -m 700 "$STATE"
rm -rf "$SITE_PYTHON"  # fresh every time, like the LibreOffice container
python3 -m venv "$SITE_PYTHON"
"$SITE_PYTHON/bin/pip" install -q -r "$REPO/internships/requirements.txt"
"$SITE_PYTHON/bin/python" -I "$REPO/internships/seed.py"  # the default lists: only what isn't there yet
sudo tee /etc/systemd/system/internships.service >/dev/null <<UNIT
[Unit]
Description=the user's internship lists (the site)
After=network-online.target
Wants=network-online.target

[Service]
User=$(whoami)
Environment=HOME=$HOME
ExecStart=$SITE_PYTHON/bin/python -I $REPO/internships/server.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload

say "Your workouts: the workout site (workouts/), on this VM's localhost only; open them with links/tunnel.sh workouts"
SITE_PYTHON="$STATE/workouts"  # the site's own Python, with the MongoDB driver
sudo systemctl stop workouts 2>/dev/null || true  # its Python can't be replaced while it runs
install -d -m 700 "$STATE"
rm -rf "$SITE_PYTHON"  # fresh every time, like the LibreOffice container
python3 -m venv "$SITE_PYTHON"
"$SITE_PYTHON/bin/pip" install -q -r "$REPO/workouts/requirements.txt"
"$SITE_PYTHON/bin/python" -I "$REPO/workouts/seed.py"  # the default plan: only weekdays that have none yet
sudo tee /etc/systemd/system/workouts.service >/dev/null <<UNIT
[Unit]
Description=the user's workouts (the site)
After=network-online.target

[Service]
User=$(whoami)
Environment=HOME=$HOME
ExecStart=$SITE_PYTHON/bin/python -I $REPO/workouts/server.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload

install -d -m 700 "$STATE"

say "What lets the UI reviewer use Chrome: Playwright MCP $PLAYWRIGHT_MCP_VERSION (its own folder)"
npm install -q --no-fund --no-audit --prefix "$STATE/ui-reviewer" "@playwright/mcp@$PLAYWRIGHT_MCP_VERSION"

say "Docker, rootless: it runs as the user, never as root, since the agents can reach local sockets"
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q docker.io docker-compose-v2 rootlesskit uidmap slirp4netns dbus-user-session
sudo systemctl disable --now docker.service docker.socket 2>/dev/null || true  # the root daemon the package starts
sudo rm -f /var/run/docker.sock
DOCKER_TAG="docker-v$(dpkg-query -W -f='${Version}' docker.io | cut -d- -f1)"  # moby's tag for the installed version
for s in dockerd-rootless.sh dockerd-rootless-setuptool.sh; do  # the rootless scripts, which Ubuntu's package leaves out
  curl -fsSL -o "/tmp/$s" "https://raw.githubusercontent.com/moby/moby/$DOCKER_TAG/contrib/$s"
  sudo install -m 755 "/tmp/$s" "/usr/local/bin/$s"
  rm -f "/tmp/$s"
done
sudo ln -sf /usr/bin/docker /usr/local/bin/docker  # the setup tool looks for docker next to itself
for f in /etc/subuid /etc/subgid; do  # the ID ranges containers map their users to
  grep -q "^$(whoami):" "$f" || echo "$(whoami):100000:65536" | sudo tee -a "$f" >/dev/null
done
sudo loginctl enable-linger "$(whoami)"  # the user's own services, rootless Docker included, start at boot without a login
export XDG_RUNTIME_DIR="/run/user/$(id -u)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus"
for _ in $(seq 1 30); do [ -S "$XDG_RUNTIME_DIR/bus" ] && break; sleep 1; done
dockerd-rootless-setuptool.sh install >/dev/null  # sets up, enables and starts the service, and makes docker use it

say "LibreOffice $LIBREOFFICE_VERSION, in Docker: the agents use it with docker exec, and you in the browser, on this VM's localhost only; open it with links/tunnel.sh office"
OFFICE_PORT="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, links; print(links.LIBREOFFICE_PORT)")"
docker rm -f libreoffice >/dev/null 2>&1 || true
docker run -d --name libreoffice --restart unless-stopped --shm-size 1g \
  -e PUID=0 -e PGID=0 -e TZ=Etc/UTC \
  -e CUSTOM_USER="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, env_files; print(env_files.profile()['NAME'])")" \
  -e PASSWORD="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, env_files; print(env_files.profile()['LIBREOFFICE_PASSWORD'])")" \
  -p "127.0.0.1:$OFFICE_PORT:3000" -v "$HOME:$HOME" -v libreoffice-config:/config \
  "lscr.io/linuxserver/libreoffice:$LIBREOFFICE_VERSION" >/dev/null  # PUID 0 is the user himself in rootless Docker, so files keep his ownership; the home folder has the same path inside

say "Obsidian $OBSIDIAN_VERSION, in Docker: you in the browser, on this VM's localhost only, with your vault in ~/obsidian; open it with links/tunnel.sh obsidian"
OBSIDIAN_PORT="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, links; print(links.OBSIDIAN_PORT)")"
mkdir -p "$HOME/obsidian"  # the vault: plain Markdown files the agents can read too
docker rm -f obsidian >/dev/null 2>&1 || true
docker run -d --name obsidian --restart unless-stopped --shm-size 1g \
  -e PUID=0 -e PGID=0 -e TZ=Etc/UTC \
  -e CUSTOM_USER="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, env_files; print(env_files.profile()['NAME'])")" \
  -e PASSWORD="$(python3 -I -c "import sys; sys.path.insert(0, '$GENERAL'); import paths, env_files; print(env_files.profile()['OBSIDIAN_PASSWORD'])")" \
  -p "127.0.0.1:$OBSIDIAN_PORT:3000" -v "$HOME:$HOME" -v obsidian-config:/config \
  "lscr.io/linuxserver/obsidian:$OBSIDIAN_VERSION" >/dev/null  # like LibreOffice: files keep his ownership, the home folder has the same path inside

say "Nothing of the agents' reaches every Claude session on this machine, yours included (each agent prepares itself when it starts: agents/prepare.py)"
USER_CLAUDE_MD="$HOME/.claude/CLAUDE.md"  # loaded by every Claude session on this machine
if [ -f "$USER_CLAUDE_MD" ] && ! grep -qvE "^@$HOME/.claude/(agent-plugins|agent-rules)/" "$USER_CLAUDE_MD"; then rm "$USER_CLAUDE_MD"; fi  # one made only of plug-in imports (older versions wrote it) would give every session the plug-ins
for advisor in "$REPO"/agents/*-advisor; do rm -f "$HOME/.claude/agents/$(basename "$advisor").md"; done  # older versions put the advisors there, where they would reach every session

say "Service: the agent system (poller, scheduler, developer queue and secretary queue, as one program)"
for old in agent-poller agent-main-queue agent-mcp agent-alerts; do  # earlier services: the first two replaced by this one, the last two renamed after their folders
  sudo systemctl disable --now "$old" 2>/dev/null || true
  sudo rm -f "/etc/systemd/system/$old.service"
done
sudo tee /etc/systemd/system/agent.service >/dev/null <<EOF
[Unit]
Description=the user's agent
After=network-online.target
Wants=network-online.target

[Service]
User=$(whoami)
WorkingDirectory=$HOME/developer
Environment=HOME=$HOME
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/usr/bin/python3 -I $REPO/main.py
# its error output (what the code didn't catch, and crash reports) goes to its own file, which the alert service sends
StandardError=append:$STATE/agent-errors.log
# Never more than 75% of the VM's 2 CPUs
CPUQuota=150%

[Install]
WantedBy=multi-user.target
EOF

say "Service: the MCP server (every agent reaches the outside through it, on this machine's localhost only)"
sudo tee /etc/systemd/system/mcp-server.service >/dev/null <<EOF
[Unit]
Description=the user's agents' MCP server
After=network-online.target
Wants=network-online.target

[Service]
User=$(whoami)
WorkingDirectory=$HOME
Environment=HOME=$HOME
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/usr/bin/python3 -I $REPO/mcp-server/server.py
# its error output goes to the agent's error file too, which the alert service sends
StandardError=append:$STATE/agent-errors.log

[Install]
WantedBy=multi-user.target
EOF

say "Service: the alert service (sends the user every error the agent writes to its error file)"
sudo tee /etc/systemd/system/alerts.service >/dev/null <<EOF
[Unit]
Description=the user's agent alerts
After=network-online.target
Wants=network-online.target

[Service]
User=$(whoami)
Environment=HOME=$HOME
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=/usr/bin/python3 -I $REPO/alerts/alerts.py

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload

echo "Set up, and OFF. Turn it on with: bash start.sh"
