## Code editor

- __NAME__'s code editor is code-server (VS Code in the browser), running on this VM's localhost only.
- To give him its link, run `bash ~/agent-vm-setup/files/agent/tunnel.sh editor` on its own, as a separate command. It sends him the link on Slack; the editor asks for its password, which only he has.
- Stop it with `bash ~/agent-vm-setup/files/agent/tunnel.sh stop editor`.

## File manager

- __NAME__'s file manager is File Browser (upload, download, preview and share files in the browser), running on this VM's localhost only, showing his home folder.
- To give him its link, run `bash ~/agent-vm-setup/files/agent/tunnel.sh files` on its own, as a separate command. It sends him the link on Slack; it asks for his name and its password, which only he has.
- Stop it with `bash ~/agent-vm-setup/files/agent/tunnel.sh stop files`.
