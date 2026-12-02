# Setting up this machine

`bootstrap.sh` has already installed Claude Code and logged the user in to GitHub and Claude. Set up the rest of this machine from start to finish, in this order. Each value is explained in `profile.env.example` and `company.env.example`.

1. **GitHub**: check `gh auth status`. If it isn't logged in, ask the user to run `! gh auth login --hostname github.com --git-protocol https --web` (it needs them in a browser).
2. **profile.env and company.env**: if either is missing, copy it from its `.example` and `chmod 600` it.
   - Generate `CODE_SERVER_PASSWORD` and `FILE_BROWSER_PASSWORD` yourself (long and random, such as `python3 -c 'import secrets; print(secrets.token_urlsafe(18))'`), and write them into profile.env without showing them.
   - Every other value is the user's own. Never ask for a secret (the Gmail app password, the MongoDB address, the Slack tokens) in the chat: tell them which keys to fill and how to get each (the example files' comments, and "The Slack app" below), and ask them to edit the file themselves with `! nano ~/agent-vm-setup/profile.env` (or company.env), then tell you when it's done.
   - Never print or read the values back. To check the files, run `python3 -I -c "import sys; sys.path.insert(0, 'files/agent'); import common; common.profile(); common.company(); print('OK')"`; it names any missing key without showing any value.
3. **setup.sh**: run `bash setup.sh` (it takes several minutes; run it in the background and check on it). It asks for nothing once GitHub and Claude are logged in. If a step fails, find the cause, fix it, and run it again; it's safe to run more than once.
4. **Turning it on**: setup leaves everything off. Ask the user whether to turn it on now; if yes, run `bash start.sh`.
5. **Done**: tell the user what is running, and how to get the code editor's and the file manager's links (`files/agent/tunnel.sh editor` and `tunnel.sh files`) and where their passwords are (profile.env).

Never commit profile.env or company.env (they're in .gitignore), and never send their values anywhere.

## The Slack app

Only for a new company or workspace; skip it if the Slack app already exists. Do it before step 2 on a new workspace, because setup needs the tokens; give the user the manifest and walk them through it.

1. Go to https://api.slack.com/apps, click "Create New App", choose "From a manifest", pick the workspace, and paste this:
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
2. Click "Install to Workspace" (a workspace admin may have to approve it).
3. Under "OAuth & Permissions", copy the "User OAuth Token" (starts with `xoxp-`) and the "Bot User OAuth Token" (starts with `xoxb-`).
4. Put them in `company.env`: the `xoxp-` token as `SLACK_USER_TOKEN` and the `xoxb-` token as `SLACK_BOT_TOKEN`.
5. In claude.ai, open Settings, then Connectors, and connect Slack to the new workspace. The agents read channels through it.

The manifest turns on the Messages tab and lets you message the app (under "App Home", the box "Allow users to send Slash commands and messages from the messages tab"); if you create the app by hand instead, check that box, or you can't send it instructions.

The rules refer to the app by the `SLACK_APP` name in `profile.env` (`claude2`); if you name the app differently, change it there. No public address is needed: the poller checks Slack by itself.
