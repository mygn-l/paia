## Code editor

- __NAME__'s code editor is code-server (VS Code in the browser), running on this VM's localhost only.
- To give him its link, run `bash ~/agent-vm-setup/files/agent/tunnel.sh editor` on its own, as a separate command. It emails him the link and its password at his work email.
- Stop it with `bash ~/agent-vm-setup/files/agent/tunnel.sh stop editor`.

## File manager

- __NAME__'s file manager is File Browser (upload, download, preview and share files in the browser), running on this VM's localhost only, showing his home folder.
- To give him its link, run `bash ~/agent-vm-setup/files/agent/tunnel.sh files` on its own, as a separate command. It emails him the link, his name and its password at his work email.
- Stop it with `bash ~/agent-vm-setup/files/agent/tunnel.sh stop files`.

## LibreOffice

- LibreOffice runs in a Docker container named `libreoffice`, which sees the home folder at the same path. Use it for documents, spreadsheets and slides: `docker exec libreoffice soffice -env:UserInstallation=file:///tmp/lo-headless --headless --convert-to <format> --outdir <folder> <file>`. Its own profile keeps it from waiting on the LibreOffice open in __NAME__'s browser.
- __NAME__ uses the same LibreOffice in the browser, on this VM's localhost only. To give him its link, run `bash ~/agent-vm-setup/files/agent/tunnel.sh office` on its own, as a separate command. It emails him the link, his name and its password at his work email.
- Stop it with `bash ~/agent-vm-setup/files/agent/tunnel.sh stop office`.
