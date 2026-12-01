"""The user's internship lists, kept in his personal MongoDB cluster. Only the secretary runs this
(the developer's settings refuse it, and its sandbox can't read the cluster's key). It prints
records as JSON, one per line, and stops with an error message if something is wrong.
Run it with the venv's Python, which has the MongoDB driver (setup.sh makes it):

  ~/.agent-state/venv/bin/python -I <repo>/files/agent/internships.py <command> ...

  find <list> <text>                      records whose name contains the text
  list <list> [--group G] [--later] [--applied] [--deadline-before YYYY-MM-DD] [--limit N] [--skip N]
  add <list> '<json record>'              e.g. '{"name": "Acme", "group": "Startups"}'
  set <list> <name> '<json fields>'       change fields (a rename is {"name": "New"})
  unset <list> <name> <field> [...]       remove fields
  applied <list> <name>                   one more application
  remove <list> <name>
  seed [file]                             add the entries that aren't there yet (default: the repo's seed file)

Lists: companies, academia, events, scholarships, jobs. A name may be partial; if it could mean
more than one entry, nothing changes and the error names them, so ask the user which.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import internship_input as clean  # noqa: E402
import internship_store as store  # noqa: E402

LIST_LIMIT = 50  # records `list` shows unless told otherwise
LIST_MAX = 500


def show(records):
    for record in records:
        print(json.dumps(record, ensure_ascii=False))


def list_query(args):
    """The database query for `list`'s filters. Values are cleaned; none is built into text."""
    query = {}
    if args.group is not None:
        query["group"] = clean.FIELDS["group"]("group", args.group)
    if args.later:
        query["later"] = True
    if args.applied:
        query["applied"] = {"$gte": 1}
    if args.deadline_before is not None:
        query["deadline"] = {"$lt": clean.FIELDS["deadline"]("deadline", args.deadline_before)}
    return query


def seed_lists(path):
    """A seed file's lists, every record checked first so a bad file adds nothing. Jobs are plain titles."""
    data = json.loads(Path(path).read_text())
    unknown = set(data) - set(common.INTERNSHIPS_LISTS)
    if unknown:
        raise ValueError(f"unknown lists in {path}: {', '.join(sorted(unknown))}")
    lists = {}
    for name, records in data.items():
        records = [{"name": r} if name == "jobs" else r for r in records]
        lists[name] = [clean.clean_record(name, r) for r in records]
    return lists


def run(args):
    if args.command == "seed":
        lists = seed_lists(args.file or common.INTERNSHIPS_SEED)
        for name, (added, there) in store.seed(store.connect(), lists).items():
            print(f"{name}: {added} added, {there} already there")
        return
    list_name = clean.clean_list(args.list)
    db = store.connect()
    if args.command == "find":
        show(store.find(db, list_name, args.text))
    elif args.command == "list":
        limit = max(1, min(args.limit, LIST_MAX))
        show(store.rows(db, list_name, list_query(args), limit, max(0, args.skip)))
    elif args.command == "add":
        show([store.add(db, list_name, clean.clean_record(list_name, clean.parse_object(args.record)))])
    elif args.command == "set":
        show([store.update(db, list_name, args.name, set_fields=clean.clean_fields(list_name, clean.parse_object(args.fields), with_name=True))])
    elif args.command == "unset":
        show([store.update(db, list_name, args.name, unset_names=clean.clean_field_names(list_name, args.fields))])
    elif args.command == "applied":
        if list_name == "jobs":
            raise ValueError("jobs have no applications")
        show([store.update(db, list_name, args.name, inc={"applied": 1})])
    elif args.command == "remove":
        show([store.remove(db, list_name, args.name)])


def parser():
    p = argparse.ArgumentParser(prog="internships.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    def command(name, *arguments):
        q = sub.add_parser(name)
        for argument in arguments:
            q.add_argument(argument)
        return q

    command("find", "list", "text")
    q = command("list", "list")
    q.add_argument("--group")
    q.add_argument("--later", action="store_true")
    q.add_argument("--applied", action="store_true")
    q.add_argument("--deadline-before", dest="deadline_before")
    q.add_argument("--limit", type=int, default=LIST_LIMIT)
    q.add_argument("--skip", type=int, default=0)
    command("add", "list", "record")
    command("set", "list", "name", "fields")
    command("unset", "list", "name").add_argument("fields", nargs="+")
    command("applied", "list", "name")
    command("remove", "list", "name")
    sub.add_parser("seed").add_argument("file", nargs="?")
    return p


if __name__ == "__main__":
    try:
        run(parser().parse_args())
    except (ValueError, LookupError) as e:  # a wrong input, or an entry that isn't there or isn't clear
        raise SystemExit(f"error: {e}") from None
    except Exception as e:  # the cluster, the key or the file: say which, plainly
        raise SystemExit(f"error: {type(e).__name__}: {e}") from None
