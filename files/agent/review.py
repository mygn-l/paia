"""Review a branch in a separate, look-only Claude session, so the reviewer shares
nothing with the agent that wrote it. Prints the confirmed findings, most severe
first; nothing is posted anywhere. It may read Linear, so it can check the branch
against the Linear project. Usage: review.py <repo folder> <branch> [<Linear project>]
This is the thorough review, for new projects; review_fix.py is the light one, for fixes.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

REVIEW_LEVEL = "high"  # /code-review's effort level
REVIEW_TIMEOUT = 30 * 60  # seconds before a review is stopped


def review(repo, branch, linear_project=None, level=REVIEW_LEVEL):
    """The review's findings as text, at the given /code-review effort level. Raises if the review fails."""
    prompt = f"/code-review {level} {branch}"
    if linear_project:
        prompt += (f"\n\nAlso take the Linear project into account: {linear_project}. Read it with "
                   "the Linear tools (its goal, milestones, issues and their checkboxes), and report "
                   "what the branch misses from it or does beyond it.")
    r = subprocess.run(["claude", "-p", prompt,
                        "--settings", str(common.REVIEWER_SETTINGS)],
                       cwd=repo, capture_output=True, text=True, timeout=REVIEW_TIMEOUT)
    if r.returncode != 0:
        raise RuntimeError(f"review of {branch} failed: {(r.stderr or r.stdout).strip()[-500:]}")
    return r.stdout.strip() or "No findings."


if __name__ == "__main__":
    print(review(Path(sys.argv[1]).expanduser().resolve(), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
