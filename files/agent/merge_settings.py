"""Add one agent's own settings to the shared ones. Usage: merge_settings.py <shared> <own> <output>
Lists are joined (nothing repeated); objects are merged key by key. install.sh uses it to make
the developer's and the secretary's settings: the internship script is allowed out of the sandbox
for the secretary only, and refused for the developer."""
import json
import sys
from pathlib import Path


def merge(shared, own):
    if isinstance(shared, dict) and isinstance(own, dict):
        return {**shared, **{k: merge(shared[k], v) if k in shared else v for k, v in own.items()}}
    if isinstance(shared, list) and isinstance(own, list):
        return shared + [x for x in own if x not in shared]
    return own


if __name__ == "__main__":
    shared, own, output = (Path(p) for p in sys.argv[1:4])
    output.write_text(json.dumps(merge(json.loads(shared.read_text()), json.loads(own.read_text())), indent=2) + "\n")
