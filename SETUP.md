# Setting up this machine

`bootstrap.sh` has already installed Claude Code and logged the user in to GitHub and Claude. Set up the rest of this machine from start to finish, in this order. Each value is explained in `profile.env.example` and `company.env.example`.

1. **GitHub**: check `gh auth status`. If it isn't logged in, ask the user to run `! gh auth login --hostname github.com --git-protocol https --web` (it needs them in a browser).
2. **profile.env and company.env**: if either is missing, copy it from its `.example` and `chmod 600` it.
   - Every value is the user's own. Never ask for a secret (the Gmail app password, the Slack tokens) in the chat: tell them which keys to fill and how to get each (the example files' comments, and "The Slack app" below), and ask them to edit the file themselves with `! nano ~/agent-vm-setup/profile.env` (or company.env), then tell you when it's done.
   - Never print or read the values back. To check the files, run `python3 -I -c "import sys; sys.path.insert(0, 'general'); import paths, env_files; env_files.profile(); env_files.company(); print('OK')"`; it names any missing key without showing any value.
3. **Code editor**: ask the user whether they have code editor settings to bring from another machine. If they do, have them copy these files as they are into `~/agent-vm-setup/code-editor/` on this one: `settings.json` and `keybindings.json` from that machine's `~/.local/share/code-server/User/`, and `extensions.json` from its `~/.local/share/code-server/extensions/`. setup.sh puts the first two in place and installs the extensions the third lists.
4. **setup.sh**: run `bash setup.sh` (it takes several minutes; run it in the background and check on it). It asks for nothing once GitHub and Claude are logged in. It downloads the user's internship site from its private GitHub repo (`mygn-l/internship-targets`), so the GitHub login must reach it. If a step fails, find the cause, fix it, and run it again; it's safe to run more than once.
5. **Turning it on**: setup leaves everything off. Ask the user whether to turn it on now; if yes, run `bash start.sh`. `bash stop.sh` turns everything off again, and `bash restart.sh` does both.
6. **Done**: tell the user what is running, and how to get the links to the code editor, the file manager, LibreOffice and the internship lists (`links/tunnel.sh editor`, `tunnel.sh files`, `tunnel.sh office` and `tunnel.sh internships`): the first three are sent to their work email with how to log in, the last on Slack, opening only with their work email.

Never commit profile.env or company.env (they're in .gitignore), and never send their values anywhere.

## The Slack app

Only for a new company or workspace; skip it if the user's Slack app already exists. On a new workspace, do it before step 2, because setup needs its tokens. Walk the user through it:

1. At https://api.slack.com/apps, they click "Create New App", choose "From a manifest", pick the workspace, and paste this manifest (give it to them):
   ```
   display_information:
     name: claude2
   features:
     app_home:
       home_tab_enabled: false
       messages_tab_enabled: true
       messages_tab_read_only_enabled: false
     bot_user:
       display_name: claude2
       always_online: true
   oauth_config:
     scopes:
       user:
         - channels:history
         - channels:read
         - chat:write
         - groups:history
         - groups:read
         - im:history
         - im:read
         - mpim:history
         - mpim:read
         - search:read
         - users:read
       bot:
         - chat:write
         - files:write
         - im:write
   settings:
     org_deploy_enabled: false
     socket_mode_enabled: false
     token_rotation_enabled: false
   ```
2. They click "Install to Workspace" (a workspace admin may have to approve it).
3. Under "OAuth & Permissions", they copy the "User OAuth Token" (`xoxp-...`) into `company.env` as `SLACK_USER_TOKEN`, and the "Bot User OAuth Token" (`xoxb-...`) as `SLACK_BOT_TOKEN`, typing them into the file themselves.
4. In claude.ai, under Settings, Connectors, they connect Slack to the new workspace: the agents read channels through it.

The manifest turns on the app's Messages tab, so the user can message the app; if they create the app by hand instead, they must check "Allow users to send Slash commands and messages from the messages tab" under "App Home". The rules call the app by the `SLACK_APP` name in `profile.env` (`claude2`); if they name it differently, `SLACK_APP` must match. No public address is needed: the poller checks Slack by itself.
