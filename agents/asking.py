"""Asking an on-demand agent: it's prepared from its folder (prepare.py), then runs as its own one-off Claude
session, with its instructions added to Claude's own, its settings, and its connection to the MCP server;
its answer comes back. Each on-demand agent's ask.py uses this, saying only what's particular to it."""
import json
import subprocess
import sys
import tempfile

import paths
import prepare


def run(agent, prompt, cwd=None, extra_args=(), mcp_config=None, env=None, timeout=10 * 60):
    """The agent's answer, as text. `cwd` is where it runs (by default an empty folder, so it has nothing to
    read), `extra_args` go to Claude as they are, and `mcp_config` replaces its usual connection. Raises if it fails."""
    prepare.prepare(agent)
    with tempfile.TemporaryDirectory() as empty:
        r = subprocess.run(["claude", "-p", prompt,
                            "--append-system-prompt-file", str(paths.AGENTS / agent / "instructions.md"),
                            "--settings", str(paths.STATE / f"{agent}-settings.json"),
                            "--mcp-config", str(mcp_config or paths.STATE / f"{agent}-mcp.json"), *extra_args],
                           cwd=cwd or empty, capture_output=True, text=True, timeout=timeout, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"{agent} failed: {(r.stderr or r.stdout).strip()[-500:]}")
    return r.stdout.strip()


def advisor_tool(agent, name, source, builtin_tools, in_repo=False):
    """The tool that asks an advisor: one idea, from its own source only. `builtin_tools` are the only Claude
    tools it has (its settings allow the rest it may use); `in_repo` if it reads the caller's repo."""
    def ask(args):
        return run(agent, args["question"], cwd=args["repo"] if in_repo else None, extra_args=["--tools", builtin_tools])
    properties = {"question": {"type": "string", "description": "the question you're stuck on, with what it needs to be understood"}}
    if in_repo:
        properties["repo"] = {"type": "string", "description": "the repo's folder"}
    return {"name": name, "run": ask,
            "description": f"Ask the {agent} when you're stuck or unsure: one idea, from {source} only.",
            "inputSchema": {"type": "object", "required": list(properties), "properties": properties}}


def main(tools):
    """Run an ask.py from the command line: python3 -I ask.py key=value ... (true and false are yes and no;
    a value starting with [ or { is JSON). Prints the agent's answer."""
    args = {}
    for pair in sys.argv[1:]:
        key, _, value = pair.partition("=")
        args[key] = {"true": True, "false": False}.get(value, json.loads(value) if value[:1] in "[{" else value)
    print(tools[0]["run"](args))

