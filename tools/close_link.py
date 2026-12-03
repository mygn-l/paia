"""Close a public link (tunnel.sh). A tool of the MCP server."""
from links import TARGET, target, tunnel

TOOLS = [{"name": "close_link", "run": lambda args: tunnel("stop", target(args)),
          "description": "Stop a public link once the user is done with it.",
          "inputSchema": {"type": "object", "required": ["target"], "properties": {"target": TARGET}}}]
