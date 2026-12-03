"""Checking and cleaning what the page sends, before it reaches the database. A value is
checked for its type first, then cleaned (spaces trimmed). Null is never accepted; an empty
name is refused; 0, false and an empty date are kept as they are (the page means "nothing"
by them, and store.py turns them into a removed field)."""
import datetime

import config

NAME_MAX = 200
TEXT_MAX = 100


def _text(field, value):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if not value or len(value) > TEXT_MAX:
        raise ValueError(f"{field} must be 1 to {TEXT_MAX} characters")
    return value


def _flag(field, value):
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be true or false")
    return value


def _count(field, value):
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{field} must be a whole number, 0 or more")
    return value


def _date(field, value):
    """A date as YYYY-MM-DD, or an empty one (the page's way of clearing it)."""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a date as YYYY-MM-DD")
    if value.strip() == "":
        return ""
    try:
        return datetime.date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        raise ValueError(f"{field} must be a date as YYYY-MM-DD") from None


FIELDS = {"applied": _count, "later": _flag, "opens": _date, "deadline": _date, "checked": _date}
JOB_FIELDS = {"checked": _flag}  # a job's box is ticked or not


def fields_of(list_name):
    return JOB_FIELDS if list_name == "jobs" else FIELDS


def clean_list(name):
    if name not in config.LISTS:
        raise LookupError(f"no list called '{name}'")
    return name


def clean_name(value):
    if not isinstance(value, str):
        raise ValueError("name must be text")
    value = value.strip()
    if not value or len(value) > NAME_MAX:
        raise ValueError(f"name must be 1 to {NAME_MAX} characters")
    return value


def clean_body(body):
    if not isinstance(body, dict):
        raise ValueError("expected a JSON object")
    return body


def clean_new(body):
    """A new entry: its name, and the group it goes under."""
    body = clean_body(body)
    group = body.get("group", config.NEW_GROUP)
    return clean_name(body.get("name")), _text("group", group)


def clean_details(list_name, body):
    """(name, the fields of this list the body holds, each checked). Other fields are refused."""
    body = clean_body(body)
    allowed = fields_of(list_name)
    values = {}
    for field, value in body.items():
        if field == "name":
            continue
        if field not in allowed:
            raise ValueError(f"{list_name} have no field '{field}'")
        values[field] = allowed[field](field, value)
    return clean_name(body.get("name")), values


def clean_seed_record(list_name, record):
    """A default entry from seed.json: a job is only its title; anything else has a name, a group, and for a
    company the countries it's in, if known."""
    if list_name == "jobs":
        return {"name": clean_name(record)}
    record = clean_body(record)
    cleaned = {"name": clean_name(record.get("name")), "group": _text("group", record.get("group", config.NEW_GROUP))}
    if "countries" in record:
        if not isinstance(record["countries"], list):
            raise ValueError("countries must be a list")
        cleaned["countries"] = [_text("countries", c) for c in record["countries"]]
    return cleaned
