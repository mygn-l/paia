"""Checking what the page or an agent sends, before it reaches the store: each value's type first, then its size. A
date is YYYY-MM-DD, a weekday one of the seven, an exercise a group, a name, a number of sets, and text for its reps, load
and note."""
import datetime

import store


def text(field, value, most, required=False):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if len(value) > most or (required and not value):
        raise ValueError(f"{field} must be {'1' if required else '0'} to {most} characters")
    return value


def date(value):
    try:
        return datetime.date.fromisoformat(text("date", value, 10, required=True)).isoformat()
    except ValueError:
        raise ValueError("date must be YYYY-MM-DD") from None


def weekday_of(day):
    return store.WEEKDAYS[datetime.date.fromisoformat(day).weekday()]


def weekday(value):
    value = text("weekday", value, 10, required=True).lower()
    if value not in store.WEEKDAYS:
        raise ValueError(f"weekday must be one of: {', '.join(store.WEEKDAYS)}")
    return value


def count(field, value, most):
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= most:
        raise ValueError(f"{field} must be a whole number from 0 to {most}")
    return value


def exercise(value):
    if not isinstance(value, dict):
        raise ValueError("an exercise must be an object")
    sets = count("sets", value.get("sets"), store.SETS_MAX)
    if sets == 0:
        raise ValueError("an exercise needs at least 1 set")
    return {"group": text("group", value.get("group", ""), store.TEXT_MAX),
            "name": text("name", value.get("name"), store.NAME_MAX, required=True), "sets": sets,
            "reps": text("reps", value.get("reps", ""), store.TEXT_MAX), "load": text("load", value.get("load", ""), store.TEXT_MAX),
            "note": text("note", value.get("note", ""), store.NOTE_MAX)}


def exercises(value):
    if not isinstance(value, list) or len(value) > store.EXERCISES_MAX:
        raise ValueError(f"exercises must be a list of at most {store.EXERCISES_MAX}")
    cleaned = [exercise(e) for e in value]
    names = [e["name"].casefold() for e in cleaned]
    if len(set(names)) != len(names):
        raise ValueError("two exercises on a day can't have the same name")
    return cleaned


def body(value):
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value
