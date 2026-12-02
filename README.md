# paia

Claude Code as your agent system and personal computer on one Linux VM.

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

2. On the VM, run (it asks you to log in to GitHub and Claude, then Claude sets up the rest with you):
   ```
   sudo apt update && sudo apt install -y git
   git clone https://github.com/mygn-l/paia ~/agent-vm-setup
   bash ~/agent-vm-setup/bootstrap.sh
   ```
