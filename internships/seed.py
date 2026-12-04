"""The default internship lists (seed.json): every entry the database doesn't have yet is added, by name; nothing is
ever changed or removed. Every entry is checked first, so a bad file adds nothing. Run by setup.sh, with the site's
own Python: python -I seed.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # its own clean.py and store.py first: the other site has the same names
import clean  # noqa: E402
import config  # noqa: E402
import store  # noqa: E402

SEED = config.HERE / "seed.json"


def default_lists():
    data = json.loads(SEED.read_text())
    unknown = set(data) - set(config.LISTS)
    if unknown:
        raise ValueError(f"unknown lists in {SEED}: {', '.join(sorted(unknown))}")
    return {name: [clean.clean_seed_record(name, r) for r in records] for name, records in data.items()}


if __name__ == "__main__":
    lists = default_lists()
    db = store.connect()
    for name, records in lists.items():
        added = store.seed(db, name, records)
        print(f"{name}: {added} added, {len(records) - added} already there")
