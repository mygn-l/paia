"""Open a public link (tunnel.sh). A tool of the MCP server."""
from links import TARGET, target, tunnel

TOOLS = [{"name": "open_link", "run": lambda args: tunnel(target(args)),
          "description": "Give the user a public link to a site running on this VM (by its port), or to his code editor, "
                     "file manager, LibreOffice, Obsidian, internship lists or workouts (editor, files, office, obsidian, internships, workouts): the link goes to him on Slack, or with how to "
                     "log in to his work email. If it's already up, the link is sent again.",
          "inputSchema": {"type": "object", "required": ["target"], "properties": {"target": TARGET}}}]
