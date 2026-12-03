"""Fills a template with the profile's values (__NAME__, __EMAIL__, ...), the repo's folder (__REPO__)
the folder of the filled-in rules (__RULES__) and the home folder (__HOME__). Used by install.sh for every rule and settings file.
Usage: render.py <template> <output>"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

RULES = common.HOME / ".claude" / "agent-rules"  # where install.sh writes the rules with the profile filled in


def render(text):
    """The text with every __NAME__-style placeholder filled in. Raises on one it doesn't know."""
    values = {**common.profile(), "REPO": str(common.REPO), "RULES": str(RULES), "HOME": str(common.HOME)}

    def fill(match):
        if match.group(1) not in values:
            raise KeyError(f"unknown placeholder {match.group(0)}")
        return values[match.group(1)]
    return re.sub(r"__([A-Z][A-Z_]*[A-Z])__", fill, text)


if __name__ == "__main__":
    template, output = Path(sys.argv[1]), Path(sys.argv[2])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(template.read_text()))
