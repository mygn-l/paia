"""Checking and cleaning what reaches the internship script, before it touches the database.
A value is checked for its type first, then cleaned (spaces trimmed). Absent, null, empty and
zero stay distinct: null is never accepted (to remove a field, unset it), an empty name is
refused, an empty list of countries and a count of 0 are kept as they are.

To add a field to the records, add one line to FIELDS."""
import datetime
import json

import common

NAME_MAX = 200
TEXT_MAX = 100
RECORD_LISTS = tuple(name for name in common.INTERNSHIPS_LISTS if name != "jobs")


def _text(field, value):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if not value or len(value) > TEXT_MAX:
        raise ValueError(f"{field} must be 1 to {TEXT_MAX} characters")
    return value


def _countries(field, value):
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list of countries")
    return [_text(field, v) for v in value]


def _flag(field, value):
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be true or false")
    return value


def _count(field, value):
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{field} must be a whole number, 0 or more")
    return value


def _date(field, value):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a date as YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        raise ValueError(f"{field} must be a date as YYYY-MM-DD") from None


FIELDS = {"group": _text, "countries": _countries, "open_internship": _flag, "applied": _count,
          "later": _flag, "opens": _date, "deadline": _date, "checked": _date}
JOB_FIELDS = {"checked": _flag}  # a job is a title with a box the user ticks on the site


def clean_list(name):
    if name not in common.INTERNSHIPS_LISTS:
        raise ValueError(f"the list must be one of: {', '.join(common.INTERNSHIPS_LISTS)}")
    return name


def clean_name(value):
    if not isinstance(value, str):
        raise ValueError("name must be text")
    value = value.strip()
    if not value or len(value) > NAME_MAX:
        raise ValueError(f"name must be 1 to {NAME_MAX} characters")
    return value


def fields_of(list_name):
    """The fields a record of this list may hold, besides its name. A job is a title and its box."""
    return JOB_FIELDS if list_name == "jobs" else FIELDS


def parse_object(text):
    try:
        value = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"not valid JSON: {e}") from None
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object, like {\"name\": ...}")
    return value


def clean_fields(list_name, given, with_name=False):
    """The given fields, each checked and cleaned. Fields this list doesn't have are refused."""
    allowed = fields_of(list_name)
    cleaned = {}
    for field, value in given.items():
        if field == "name" and with_name:
            cleaned[field] = clean_name(value)
        elif field in allowed:
            cleaned[field] = allowed[field](field, value)
        else:
            raise ValueError(f"{list_name} have no field '{field}' (they have: {', '.join(['name', *allowed])})")
    return cleaned


def clean_record(list_name, given):
    """A whole record: a name, and any other fields of its list."""
    if "name" not in given:
        raise ValueError("a record needs a name")
    return clean_fields(list_name, given, with_name=True)


def clean_field_names(list_name, names):
    """Fields to remove from a record. The name can't be removed."""
    allowed = fields_of(list_name)
    for field in names:
        if field not in allowed:
            raise ValueError(f"can't remove '{field}' (removable fields: {', '.join(allowed) or 'none'})")
    return list(names)
