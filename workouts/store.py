"""The user's workout plan and the sets he's done, in his MongoDB cluster (MONGODB_URI in profile.env, database
workouts): the only code that reads or writes them. The plan is one document per weekday, its exercises, each in a group
(like Upper or Stretches); what's done is one document per date, each exercise's sets as checked or not. Every value is
checked before it's saved (clean.py), and goes to the database as a value, never built into a query."""
import threading

import env_files

URI_SECRET = "MONGODB_URI"
DB_NAME = "workouts"  # its collections: plan (by weekday) and done (by date)
TIMEOUT_MS = 15000  # how long to look for the cluster before failing
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
NAME_MAX, TEXT_MAX, NOTE_MAX, SETS_MAX, EXERCISES_MAX = 80, 20, 200, 20, 40
_lock = threading.Lock()  # one change at a time
_db = []  # the database, once connected


def ex(group, name, sets=1, reps=""):
    return {"group": group, "name": name, "sets": sets, "reps": reps, "load": "", "note": ""}


ROUTINE = [  # every exercise of the starting point, a simple full-body week, by group; DAYS says which groups go on which day
    ex("Strength", "Squat", 3, "10"), ex("Strength", "Push-up", 3, "10"), ex("Strength", "Dumbbell row", 3, "10"),
    ex("Strength", "Lunge", 3, "10 each"),
    ex("Core", "Plank", 3, "30 s"), ex("Core", "Dead bug", 3, "10"),
    ex("Cardio", "Brisk walk", 1, "30 min"),
    ex("Mobility", "Hamstring stretch"), ex("Mobility", "Hip flexor stretch"), ex("Mobility", "Shoulder stretch"),
]
DAYS = {"monday": ("Strength", "Core"), "tuesday": ("Cardio", "Mobility"), "wednesday": ("Strength", "Core"),
        "thursday": ("Cardio", "Mobility"), "friday": ("Strength", "Core"), "saturday": ("Cardio",), "sunday": ()}
DEFAULT_PLAN = {day: [dict(e) for g in groups for e in ROUTINE if e["group"] == g] for day, groups in DAYS.items()}


def db():
    """The database. Raises if the cluster can't be reached."""
    if not _db:
        import pymongo  # only in the site's own Python (setup.sh)
        _db.append(pymongo.MongoClient(env_files.secret(URI_SECRET), serverSelectionTimeoutMS=TIMEOUT_MS)[DB_NAME])
    return _db[0]


def plan():
    found = {d["_id"]: d["exercises"] for d in db().plan.find()}
    return {day: found.get(day, []) for day in WEEKDAYS}


def everything():
    """The plan and every date's sets done: all the page needs, so it can show any day without asking again."""
    return {"plan": plan(), "done": {d["_id"]: d["sets"] for d in db().done.find()}}


def _padded(sets, exercise):
    return (sets.get(exercise["name"], []) + [False] * exercise["sets"])[:exercise["sets"]]


def day(date, weekday):
    """The weekday's exercises, each with its sets done on that date."""
    sets = (db().done.find_one({"_id": date}) or {}).get("sets", {})
    return [{**e, "done": _padded(sets, e)} for e in plan()[weekday]]


def check(date, weekday, name, index, value):
    """Mark one set of an exercise done or not on a date. Raises if the exercise isn't that day's or the set doesn't exist."""
    with _lock:
        exercise = next((e for e in plan()[weekday] if e["name"] == name), None)
        if exercise is None:
            raise LookupError(f"no {name} on {weekday}")
        if not 0 <= index < exercise["sets"]:
            raise ValueError(f"{name} has {exercise['sets']} sets")
        sets = (db().done.find_one({"_id": date}) or {}).get("sets", {})
        sets[name] = _padded(sets, exercise)
        sets[name][index] = value
        db().done.replace_one({"_id": date}, {"sets": sets}, upsert=True)


def set_plan(weekday, exercises):
    """Replace a weekday's exercises (already checked by clean.py)."""
    with _lock:
        db().plan.replace_one({"_id": weekday}, {"exercises": exercises}, upsert=True)


def seed():
    """Give each weekday that has no plan yet the default one; a weekday that has one is never changed. Returns how many."""
    return sum(db().plan.update_one({"_id": d}, {"$setOnInsert": {"exercises": DEFAULT_PLAN[d]}}, upsert=True).upserted_id is not None
               for d in WEEKDAYS)
