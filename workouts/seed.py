"""The default workout plan: each weekday that has no plan in the database yet gets its default one; nothing is ever
changed or removed. Run by setup.sh, with the site's own Python: python -I seed.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # its own store.py first: the other site has the same name
import store  # noqa: E402

if __name__ == "__main__":
    print(f"workout plan: {store.seed()} weekday(s) added")
