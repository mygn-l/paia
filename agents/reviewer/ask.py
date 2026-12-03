"""Asking the reviewer, through the MCP server: it reviews a branch in a separate, look-only Claude
session, so it shares nothing with the agent that wrote it. Its findings come back, most severe first;
nothing is posted anywhere. It may read Linear, so it can check the branch against the Linear project.
The full review is for new projects; the light one (a low effort level) is for fixes, such as an update
to a branch that was already reviewed.
Run it with: python3 -I ask.py key=value ... (the MCP server offers it as a tool)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import asking  # noqa: E402

FULL, LIGHT = "high", "low"  # /code-review's effort levels
TIMEOUT = 30 * 60  # seconds before a review is stopped


def review(args):
    """The review's findings as text. Raises if the review fails."""
    repo, branch = Path(args["repo"]).expanduser().resolve(), args["branch"]
    prompt = f"/code-review {LIGHT if args.get('light') else FULL} {branch}"
    if args.get("linear_project"):
        prompt += f"\n{args['linear_project']}"
    return asking.run("reviewer", prompt, cwd=repo, timeout=TIMEOUT) or "No findings."


TOOLS = [{"name": "review", "run": review,
          "description": "Have the reviewer review a branch in a separate, look-only session. Returns its confirmed findings, "
                         "most severe first. Takes up to 30 minutes. Set light for a fix to an already-reviewed branch.",
          "inputSchema": {"type": "object", "required": ["repo", "branch"], "properties": {
              "repo": {"type": "string", "description": "the repo's folder"},
              "branch": {"type": "string"},
              "linear_project": {"type": "string", "description": "the Linear project to check the branch against, if any"},
              "light": {"type": "boolean", "description": "the light review, for fixes"}}}}]

if __name__ == "__main__":
    asking.main(TOOLS)
