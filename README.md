# paia

Your personal computer on a Linux VM in the cloud: a code editor, a file manager, LibreOffice and Obsidian in the browser, Docker, and Claude Code.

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

2. On the VM, run:
   ```
   sudo apt update && sudo apt install -y git
   git clone https://github.com/mygn-l/paia ~/paia
   bash ~/paia/bootstrap.sh
   ```
   It installs Claude, which asks you to log in, then sets up the rest with you, and asks whether you also want the websites and the agents ([paia-agents](https://github.com/mygn-l/paia-agents)).
