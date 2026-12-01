"""The light review, for fixes (such as an update to a branch that was already reviewed): the
same look-only separate session as review.py, at a low effort level. Prints the confirmed
findings; nothing is posted anywhere. Usage: review_fix.py <repo folder> <branch>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review  # noqa: E402

FIX_LEVEL = "low"  # /code-review's effort level for a fix


def review_fix(repo, branch):
    """The fix's findings as text. Raises if the review fails."""
    return review.review(repo, branch, level=FIX_LEVEL)


if __name__ == "__main__":
    print(review_fix(Path(sys.argv[1]).expanduser().resolve(), sys.argv[2]))
