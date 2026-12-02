# paia

Runs Claude Code as a small agent system on one Linux VM: a developer session and a secretary session that take tasks from Slack, GitHub and email (a poller turns them into queues), plus your own `main` session, reachable with Remote Control. Everything about you goes in `profile.env` and everything about your company in `company.env`; neither is in this repo. The files in `agents/` are the author's own working rules, written for one person: read them and edit them to suit you.

1. Create a Google Cloud VM:
   - Machine type: `e2-highmem-2` (2 CPUs, 16 GB memory)
   - Region: `northamerica-northeast1` (Montréal)
   - Image: Ubuntu 26.10 Minimal, x86/64
   - Boot disk: Balanced persistent disk, 100 GB
   - Service account: none ("No service account" under Identity and API access)
   - Provisioning: Standard (not Spot)
   - Shielded VM: Secure Boot, vTPM and integrity monitoring on
   - Deletion protection: on
   - Metadata: `enable-oslogin` = `TRUE`

2. On the VM, run (it asks you to log in to GitHub):
   ```
   sudo apt-get update && sudo apt-get install -y git gh nano vim
   gh auth login --hostname github.com --git-protocol https --web
   gh repo clone mygn-l/paia ~/agent-vm-setup
   ```

3. Copy the two example files and fill them in. `profile.env` is about you: your name, Gmail address and its app password, signature name, resume link, website, Slack app name, MongoDB address (the internship lists; setup adds the default lists to it) and the passwords of your code editor and file manager. `company.env` is about the company: its Slack workspace's two tokens (see "Slack app" below) and the sites the agents may reach. The rules and the code read them, and the agents can't. The format is under "profile.env and company.env" below.

   ```
   cp ~/agent-vm-setup/profile.env.example ~/agent-vm-setup/profile.env
   cp ~/agent-vm-setup/company.env.example ~/agent-vm-setup/company.env
   nano ~/agent-vm-setup/profile.env
   nano ~/agent-vm-setup/company.env
   ```

4. Run (it asks you to log in to Claude):
   ```
   bash ~/agent-vm-setup/setup.sh
   ```

5. Turn it on:
   ```
   bash ~/agent-vm-setup/start.sh
   ```

6. Restart:
   ```
   bash ~/agent-vm-setup/restart.sh
   ```

## Showing a site on your phone

An agent runs `bash ~/agent-vm-setup/files/agent/tunnel.sh <port>` to give you a public link to a site running on the VM, sent to you on Slack. It's a free Cloudflare link: random, new each time it starts, and up until it's stopped (`tunnel.sh stop <port>`) or the VM restarts.

Your code editor, code-server (VS Code in the browser), runs on the VM's localhost only. Ask for its link (`tunnel.sh editor`); it asks for the `CODE_SERVER_PASSWORD` in `profile.env`, once per browser.

Your file manager, File Browser (upload, download, preview and share files in the browser, handy on a phone), runs the same way: ask for its link (`tunnel.sh files`), and log in with your `NAME` and the `FILE_BROWSER_PASSWORD` in `profile.env`.

## profile.env and company.env

Both files are one `KEY=value` per line, with no quotes and no `export`. A line starting with `#` is a comment. Every key below must be there, except the optional `ALLOWED_DOMAIN` and `DEVELOPER_DOMAIN` lines, and extra keys are ignored.

`profile.env`, about you:
```
NAME=Alex
FULL_NAME=Alexandra Doe
EMAIL=alex.doe@gmail.com
GMAIL_APP_PASSWORD=abcdefghijklmnop
RESUME_URL=https://example.com/alex-resume.pdf
WEBSITE=alexdoe.example
SLACK_APP=claude2
INTERNSHIPS_MONGODB_URI=mongodb+srv://user:password@cluster.example.mongodb.net
CODE_SERVER_PASSWORD=a-long-random-password
FILE_BROWSER_PASSWORD=another-long-random-password
```
- `NAME` is what the rules call you.
- `FULL_NAME` signs the email replies.
- `EMAIL` is the Gmail inbox the agents read and send from, and `GMAIL_APP_PASSWORD` is that account's app password (Google Account, Security, 2-Step Verification, App passwords).
- `RESUME_URL` and `WEBSITE` are for the secretary, which may also visit the website.
- `SLACK_APP` is the name of the Slack app (see "Slack app" below).
- `INTERNSHIPS_MONGODB_URI` is the connection string of your MongoDB Atlas cluster, for the internship lists.
- `CODE_SERVER_PASSWORD` is the password of your code editor, and `FILE_BROWSER_PASSWORD` that of your file manager, whose user name is your `NAME` (see "Showing a site on your phone").

`company.env`, about the company:
```
SLACK_USER_TOKEN=xoxp-...
SLACK_BOT_TOKEN=xoxb-...
ALLOWED_DOMAIN=api.example.com
ALLOWED_DOMAIN=db.example.com
DEVELOPER_DOMAIN=api.vendor.example
```
- Both tokens come from the company's Slack app (see "Slack app" below).
- `ALLOWED_DOMAIN` is a website of the company that every agent's sandbox may reach, and `DEVELOPER_DOMAIN` is one only the developer may reach. Write one site per line, as many lines as you need. Neither is required.

## Slack app

Only for a new company or workspace; skip it if the Slack app already exists. On a new machine, do it before step 3, because setup needs the tokens.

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
