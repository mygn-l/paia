"""Offline regression tests for the site: what the page sends is checked, records become what the
page draws, and the store treats the page's "nothing" (0, false, empty date) as a removed field.
No database is touched. Run it with the site's own Python (setup.sh): ~/.agent-state/internships/bin/python -I tests/test_site.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # the site's own clean.py and store.py first: the other site has the same names
import clean  # noqa: E402
import config  # noqa: E402
import shape  # noqa: E402
import store  # noqa: E402

failed = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failed.append(what)


def refused(call, *args, kind=ValueError):
    try:
        call(*args)
    except kind:
        return True
    return False


# ---------- what the page sends ----------
check(clean.clean_details("companies", {"name": " Acme ", "applied": 0, "later": False}) == ("Acme", {"applied": 0, "later": False}),
      "clean: 0 and false are kept as they are; the name is trimmed")
check(clean.clean_details("events", {"name": "X", "opens": "", "deadline": "2027-01-16"}) == ("X", {"opens": "", "deadline": "2027-01-16"}),
      "clean: a cleared date stays an empty date")
check(clean.clean_details("jobs", {"name": "Robot", "checked": True}) == ("Robot", {"checked": True}), "clean: a job's box is true or false")
check(all(refused(clean.clean_details, "companies", b) for b in (
    {"name": "A", "applied": None}, {"name": "A", "applied": "1"}, {"name": "A", "applied": True}, {"name": "A", "applied": -1},
    {"name": "A", "later": 1}, {"name": "A", "deadline": "2027-13-40"}, {"name": "A", "color": "red"}, {"name": ""}, {"applied": 1}, [])),
      "clean: null, wrong types, bad dates, unknown fields, a missing or empty name and a non-object are refused")
check(refused(clean.clean_details, "jobs", {"name": "A", "applied": 1}) and refused(clean.clean_details, "jobs", {"name": "A", "checked": "2027-01-01"}),
      "clean: a job has no count, and its box isn't a date")
check(clean.clean_new({"name": " Acme ", "group": "Startups"}) == ("Acme", "Startups") and clean.clean_new({"name": "Acme"}) == ("Acme", config.NEW_GROUP),
      "clean: a new entry goes in the given group, or Unclassified")
check(refused(clean.clean_list, "people", kind=LookupError) and clean.clean_list("jobs") == "jobs", "clean: only the five lists exist")

# ---------- records as the page draws them ----------
records = [{"name": "Google", "group": "Big Tech", "open_internship": True, "applied": 2, "later": True},
           {"name": "Meta", "group": "Big Tech", "open_internship": False},
           {"name": "Acme"},
           {"name": "Tiny", "group": "Startups", "applied": 0, "deadline": ""}]
page = shape.to_page("companies", records)
check(page["groups"] == [{"name": "Big Tech", "items": ["Google", "Meta"]}, {"name": config.NEW_GROUP, "items": ["Acme"]}, {"name": "Startups", "items": ["Tiny"]}],
      "shape: groups and their names, in the order they were added; no group means Unclassified")
check(shape.to_page("events", [{"name": "E", "group": "G"}])["groups"] == [{"name": "G", "items": ["E"]}, {"name": config.NEW_GROUP, "items": []}],
      "shape: every page has an Unclassified group, empty if need be, so new entries have somewhere to go")
check(shape.to_page("jobs", [{"name": "3D Animator"}, {"name": "Accountant"}, {"name": "actor"}, {"name": "Zoologist"}, {"name": "#hashtag"}])["groups"]
      == [{"name": "0-9", "items": ["3D Animator"]}, {"name": "A", "items": ["Accountant", "actor"]}, {"name": "Z", "items": ["Zoologist"]},
          {"name": config.NEW_GROUP, "items": ["#hashtag"]}], "shape: jobs are grouped by first letter, digits together, anything else Unclassified")
check(page["details"] == {"Google": {"applied": 2, "later": True}}, "shape: only fields with a real value are shown (0, false and empty are nothing)")
check(page["openInternships"] == ["Google"], "shape: companies list which have an open internship")
check("openInternships" not in shape.to_page("events", [{"name": "E", "group": "G", "deadline": "2027-01-16"}]), "shape: other lists have no open internships")
check(shape.to_page("events", [{"name": "E", "group": "G", "deadline": "2027-01-16"}])["details"] == {"E": {"deadline": "2027-01-16"}}, "shape: a deadline is shown")


# ---------- the store, with a database that lives in memory ----------
class Coll:
    def __init__(self, docs):
        self.docs = docs

    def update_one(self, flt, changes):
        hits = [d for d in self.docs if d["key"] == flt["key"]]
        for d in hits:
            d.update(changes.get("$set", {}))
            for k in changes.get("$unset", {}):
                d.pop(k, None)
        return type("R", (), {"matched_count": len(hits)})

    def count_documents(self, flt):
        return sum(d["key"] == flt["key"] for d in self.docs)

    def delete_one(self, flt):
        hits = [d for d in self.docs if d["key"] == flt["key"]]
        for d in hits[:1]:
            self.docs.remove(d)
        return type("R", (), {"deleted_count": len(hits[:1])})


docs = [{"name": "Café Zürich", "key": store.normalize("Café Zürich"), "applied": 3, "later": True, "deadline": "2027-01-01"}]
db = {"companies": Coll(docs)}
check(store.normalize("  Vidéotron, Inc. ") == "videotron inc" and store.normalize("A&B-Labs") == "a b labs", "store: names match ignoring case, accents and punctuation")
store.set_details(db, "companies", "cafe zurich", {"applied": 4, "deadline": ""})
check(docs[0]["applied"] == 4 and "deadline" not in docs[0] and docs[0]["later"] is True, "store: a real value is set; an empty date removes the field; other fields stay")
store.set_details(db, "companies", "Café Zürich", {"applied": 0, "later": False})
check("applied" not in docs[0] and "later" not in docs[0], "store: a count of 0 and an unticked box remove the field")
check(refused(store.set_details, db, "companies", "Nope", {"applied": 1}, kind=store.NotFound) and refused(store.set_details, db, "companies", "Nope", {"applied": 0}, kind=store.NotFound),
      "store: changing an entry that isn't there says so, even when the change is only removals")
store.remove(db, "companies", "CAFE ZURICH")
check(docs == [] and refused(store.remove, db, "companies", "Café Zürich", kind=store.NotFound), "store: remove deletes the entry, and a second remove says it's gone")

print("\nALL PASSED" if not failed else f"\n{len(failed)} FAILED")
sys.exit(1 if failed else 0)
