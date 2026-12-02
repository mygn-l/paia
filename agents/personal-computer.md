## Code editor

- __NAME__'s code editor is code-server (VS Code in the browser), running on this VM's localhost only.
- To give him its link, run `bash ~/agent-vm-setup/files/agent/tunnel.sh editor` on its own, as a separate command. It sends him the link on Slack; the editor asks for its password, which only he has.
- Stop it with `bash ~/agent-vm-setup/files/agent/tunnel.sh stop editor`.
