sudo apt-get install -y curl
source ~/paia/config.env
curl -fsSL https://claude.ai/install.sh | bash -s "$CLAUDE_CHANNEL"
cd ~/paia && ~/.local/bin/claude "Set up this machine: follow SETUP.md."
