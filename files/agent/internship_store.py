"""The internship lists in the user's personal MongoDB cluster: the only code that reads or writes them.
One collection per list. Every record has a `key`, its name made plain (case, accents and
punctuation ignored), under a unique index, so two entries can't differ only by those.
Values always go to the database as query parameters, never built into a query string."""
import re
import unicodedata

import common

FIND_LIMIT = 20  # most records `find` returns, and most candidates an ambiguity lists


class NotFound(LookupError):
    pass


class Ambiguous(LookupError):
    pass


class Duplicate(ValueError):
    pass


def normalize(name):
    """A name made plain for matching: no accents, lower case, punctuation as single spaces."""
    text = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[\W_]+", " ", text.casefold()).split())


def public(doc):
    """A record as the agents see it: without the database's id and the matching key."""
    return {k: v for k, v in doc.items() if k not in ("_id", "key")}


def connect():
    """The internships database. Raises if the cluster can't be reached."""
    import pymongo  # only in the venv made by setup.sh
    client = pymongo.MongoClient(common.secret(common.INTERNSHIPS_URI_SECRET),
                                 serverSelectionTimeoutMS=common.INTERNSHIPS_TIMEOUT_MS)
    return client[common.INTERNSHIPS_DB]


def ensure_indexes(db):
    for name in common.INTERNSHIPS_LISTS:
        db[name].create_index("key", unique=True)


def pick(candidates, text):
    """The one record `text` means among `candidates` (records whose names contain it): the
    one named exactly that if there is one, else the only candidate. Raises if none, or if
    more than one could be meant (the caller asks the user which)."""
    key = normalize(text)
    for doc in candidates:
        if doc["key"] == key:
            return doc
    if not candidates:
        raise NotFound(f"no entry named like '{text}'")
    if len(candidates) > 1:
        names = ", ".join(d["name"] for d in candidates[:FIND_LIMIT])
        raise Ambiguous(f"more than one entry could be '{text}': {names}")
    return candidates[0]


def _containing(db, list_name, text):
    key = normalize(text)
    if not key:
        raise ValueError("nothing to search for")
    return list(db[list_name].find({"key": {"$regex": re.escape(key)}}).sort("key").limit(FIND_LIMIT + 1))


def find(db, list_name, text):
    """Records whose name contains `text`, up to FIND_LIMIT."""
    return [public(d) for d in _containing(db, list_name, text)[:FIND_LIMIT]]


def get_one(db, list_name, text):
    return pick(_containing(db, list_name, text), text)


def rows(db, list_name, query, limit, skip):
    """A page of records, by name. `query` is built by the caller from values, never from text."""
    return [public(d) for d in db[list_name].find(query).sort("key").skip(skip).limit(limit)]


def add(db, list_name, record):
    import pymongo.errors
    try:
        db[list_name].insert_one({**record, "key": normalize(record["name"])})
    except pymongo.errors.DuplicateKeyError:
        raise Duplicate(f"'{record['name']}' is already in {list_name}") from None
    return record


def update(db, list_name, text, set_fields=None, unset_names=(), inc=None):
    """Change one entry (found by `text`, see pick). Returns the record after the change."""
    import pymongo
    import pymongo.errors
    doc = get_one(db, list_name, text)
    change = {}
    if set_fields:
        change["$set"] = dict(set_fields)
        if "name" in set_fields:
            change["$set"]["key"] = normalize(set_fields["name"])
    if unset_names:
        change["$unset"] = {name: "" for name in unset_names}
    if inc:
        change["$inc"] = dict(inc)
    try:
        after = db[list_name].find_one_and_update({"_id": doc["_id"]}, change, return_document=pymongo.ReturnDocument.AFTER)
    except pymongo.errors.DuplicateKeyError:
        raise Duplicate(f"another entry in {list_name} already has that name") from None
    return public(after)


def remove(db, list_name, text):
    """Delete one entry (found by `text`, see pick). Returns the record that was removed."""
    doc = get_one(db, list_name, text)
    db[list_name].delete_one({"_id": doc["_id"]})
    return public(doc)


def seed(db, lists):
    """Add the records of `lists` ({list name: cleaned records}) that aren't there yet, by name.
    Existing entries are never changed. Returns {list name: (added, already there)}."""
    import pymongo
    ensure_indexes(db)
    result = {}
    for name, records in lists.items():
        ops = [pymongo.UpdateOne({"key": normalize(r["name"])}, {"$setOnInsert": {**r, "key": normalize(r["name"])}}, upsert=True)
               for r in records]
        added = db[name].bulk_write(ops, ordered=False).upserted_count if ops else 0
        result[name] = (added, len(records) - added)
    return result
