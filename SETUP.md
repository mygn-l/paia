# Setting up this machine

`bootstrap.sh` has installed Claude Code and opened it. Set up the rest of this machine with the user, in this order. Use each tool's official installer. Ports are in `config.env`.

Every value in profile.env and a website's .env is the user's own. Never ask for one in the chat, never print or read one back, never commit these files, and never send their values anywhere: ask the user to fill the keys themselves with `! nano <file>` (install nano first), then check they're filled with `grep -c`, and have commands read the values from the file.

1. **Ask what they want**, all at once: which of the parts under "What they chose" in step 5.
2. **profile.env**: copy it from `profile.env.example`, `chmod 600`, and have them fill the keys for what they chose.
3. **Code editor settings**: if they chose the code editor and have settings from another machine, have them copy `settings.json`, `keybindings.json` and `extensions.json` into `~/paia/code-editor/`.
4. **Websites' .env**: clone each chosen one to `~/paia-internships` or `~/paia-workouts` (github.com/mygn-l), copy its `.env.example` to `.env`, `chmod 600`, and have them fill `MONGODB_URI`, `NAME` and `PASSWORD`.
5. **Install**. Each part: what it is, where it listens, its login, and anything special. Everything listens on 127.0.0.1 only and is on at boot.
   - Always:
     - **System packages**: `gh git python3 python3-venv curl wget unzip zip nodejs npm poppler-utils vim nano less jq ripgrep build-essential htop tree default-jdk maven cmake clang clangd postgresql-client redis-tools r-base dotnet-sdk-10.0`.
     - **cloudflared**: at `/usr/local/bin/cloudflared`, for `tunnel.sh`.
     - **GitHub login**: if `gh auth status` isn't logged in, ask them to run `! gh auth login --web`; then `gh auth setup-git`.
   - What they chose:
     - **Code editor**: code-server, on `$EDITOR_PORT`, password `CODE_SERVER_PASSWORD`. Set `reconnection-grace-time: 2147483`, so a closed tab keeps running as long as Node allows. Add their brought settings and shortcuts, never over existing ones. Install their brought extensions, or, if they brought none, the default ones: `angular.ng-template anthropic.claude-code leanprover.lean4 llvm-vs-code-extensions.vscode-clangd ms-dotnettools.vscode-dotnet-runtime ms-python.debugpy ms-python.python ms-python.vscode-python-envs ms-toolsai.jupyter ms-toolsai.jupyter-keymap ms-toolsai.jupyter-renderers ms-toolsai.vscode-jupyter-cell-tags ms-toolsai.vscode-jupyter-slideshow muhammad-sammy.csharp redhat.java redhat.vscode-yaml tombi-toml.tombi vscjava.vscode-java-debug`.
     - **File manager**: File Browser, on `$FILES_PORT`, user `NAME` with `FILE_BROWSER_PASSWORD`. Rooted at their home.
     - **Docker**: rootless only, never a root daemon, with lingering on. Also needed by LibreOffice and Obsidian.
     - **LibreOffice**: linuxserver's image, on `$LIBREOFFICE_PORT`, user `NAME` with `LIBREOFFICE_PASSWORD`. `PUID=0 PGID=0` (the user, in rootless Docker), and `$HOME` mounted at the same path.
     - **Obsidian**: linuxserver's image, on `$OBSIDIAN_PORT`, user `NAME` with `OBSIDIAN_PASSWORD`. Like LibreOffice, with the vault in `~/obsidian`.
     - **Google Chrome**: the stable release.
     - **mongosh**: the MongoDB shell.
     - **Bun**: the JavaScript runtime.
     - **Websites**: each one's `install.sh`, on 4321 (internships) or 4322 (workouts), user and password from its `.env`.
     - **Agents**: a developer, a secretary and the user's own Claude session, from github.com/mygn-l/paia-agents. Set up in step 7.
6. **Claude's connectors**: ask the user to connect Slack, GitHub, Linear and Gmail to Claude themselves, at claude.ai, under Settings, Connectors (it needs them in a browser, logged in to each), then tell you when it's done. Claude Code on this machine uses the same connectors. Check with `claude mcp list`: each must show as `claude.ai <name>: … ✔ Connected`.
7. **Agents**: if they chose them, clone github.com/mygn-l/paia-agents to `~/paia-agents` and follow its `SETUP.md`.
8. **Done**: open a link for each part with a page (code editor, file manager, LibreOffice, Obsidian, websites) with `bash ~/paia/tunnel.sh <editor|files|office|obsidian|4321|4322> | grep '^Link:'`, which shows the link without the login. Give the user the links, what's running, and that each logs in with the name and password they put in profile.env (or the website's .env). Later, `bash ~/paia/tunnel.sh <same>` prints a link again, with its login for the code editor, file manager, LibreOffice and Obsidian, and `tunnel.sh stop <same>` closes it.
