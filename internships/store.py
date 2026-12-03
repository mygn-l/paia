"""The internship lists in the database: the only code that reads or writes them. One
collection per list; every record has a `key`, its name made plain (case, accents and
punctuation ignored), under a unique index. Values always go to
the database as query parameters, never built into a query string."""
import re
import unicodedata

import config


class NotFound(LookupError):
    pass


class Duplicate(ValueError):
    pass


def normalize(name):
    text = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[\W_]+", " ", text.casefold()).split())


def connect():
    """The database, with its indexes in place. Raises if the cluster can't be reached."""
    import pymongo
    db = pymongo.MongoClient(config.mongodb_uri(), serverSelectionTimeoutMS=config.TIMEOUT_MS)[config.DB_NAME]
    for name in config.LISTS:
        db[name].create_index("key", unique=True)
    return db


def records(db, list_name):
    """Every record of a list, in the order they were added."""
    return list(db[list_name].find({}, {"_id": 0, "key": 0}).sort("_id", 1))


def add(db, list_name, name, group):
    import pymongo.errors
    record = {"name": name, "key": normalize(name)}
    if list_name != "jobs":  # a job is only a title; the page groups jobs by letter
        record["group"] = group
    if list_name == "companies":
        record["countries"] = []
    try:
        db[list_name].insert_one(record)
    except pymongo.errors.DuplicateKeyError:
        raise Duplicate(f"'{name}' is already in {list_name}") from None


def set_details(db, list_name, name, values):
    """Set the given fields of an entry. The page means "nothing" by 0, false and an empty
    date, so those remove the field."""
    changes = {"$set": {k: v for k, v in values.items() if v not in (0, False, "")},
               "$unset": {k: "" for k, v in values.items() if v in (0, False, "")}}
    changes = {op: fields for op, fields in changes.items() if fields}
    if changes and db[list_name].update_one({"key": normalize(name)}, changes).matched_count == 0:
        raise NotFound(f"'{name}' is not in {list_name}")
    if not changes and db[list_name].count_documents({"key": normalize(name)}) == 0:
        raise NotFound(f"'{name}' is not in {list_name}")


def remove(db, list_name, name):
    if db[list_name].delete_one({"key": normalize(name)}).deleted_count == 0:
        raise NotFound(f"'{name}' is not in {list_name}")


def seed(db, list_name, records):
    """Add the records that aren't in the list yet, matched by name; existing entries are never changed.
    Returns how many were added."""
    import pymongo
    ops = [pymongo.UpdateOne({"key": normalize(r["name"])}, {"$setOnInsert": {**r, "key": normalize(r["name"])}}, upsert=True)
           for r in records]
    return db[list_name].bulk_write(ops, ordered=False).upserted_count if ops else 0
