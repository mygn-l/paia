"""The user's workout plan and the sets he's done, in one JSON file: the only code that reads or writes it. The plan is
a list of exercises for each weekday; what's done is, for each date, each exercise's sets as checked or not. Every
value is checked before it's saved, and nothing is ever built into code or a query."""
import threading

import paths
import json_files

DATA = paths.STATE / "workouts.json"
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
NAME_MAX, TEXT_MAX, NOTE_MAX, SETS_MAX, EXERCISES_MAX = 80, 20, 200, 20, 30
_lock = threading.Lock()  # one change at a time


def ex(name, sets, reps, load=""):
    return {"name": name, "sets": sets, "reps": reps, "load": load, "note": ""}


DEFAULT_PLAN = {  # a push, pull and legs week, twice, with Sunday off: the starting point, edited on the page
    "monday": [ex("Bench press", 4, "6-8"), ex("Overhead press", 3, "8-10"), ex("Incline dumbbell press", 3, "10-12"),
               ex("Lateral raise", 3, "12-15"), ex("Triceps pushdown", 3, "10-12")],
    "tuesday": [ex("Deadlift", 3, "5"), ex("Pull-up", 4, "6-10"), ex("Barbell row", 3, "8-10"), ex("Face pull", 3, "15"),
                ex("Biceps curl", 3, "10-12")],
    "wednesday": [ex("Back squat", 4, "6-8"), ex("Romanian deadlift", 3, "8-10"), ex("Leg press", 3, "10-12"),
                  ex("Leg curl", 3, "12"), ex("Calf raise", 4, "12-15")],
    "thursday": [ex("Overhead press", 4, "6-8"), ex("Dumbbell bench press", 3, "8-10"), ex("Dips", 3, "8-12"),
                 ex("Lateral raise", 3, "12-15"), ex("Overhead triceps extension", 3, "10-12")],
    "friday": [ex("Weighted pull-up", 4, "5-8"), ex("Seated cable row", 3, "10-12"), ex("Lat pulldown", 3, "10-12"),
               ex("Rear delt fly", 3, "15"), ex("Hammer curl", 3, "10-12")],
    "saturday": [ex("Front squat", 4, "6-8"), ex("Hip thrust", 3, "8-10"), ex("Walking lunge", 3, "10 each"),
                 ex("Leg extension", 3, "12-15"), ex("Plank", 3, "45 s")],
    "sunday": [],
}


def _read():
    return json_files.read(DATA, {"plan": DEFAULT_PLAN, "done": {}})


def plan():
    return _read()["plan"]


def day(date, weekday):
    """The weekday's exercises, each with its sets done on that date."""
    data = _read()
    done = data["done"].get(date, {})
    return [{**e, "done": (done.get(e["name"], []) + [False] * e["sets"])[:e["sets"]]} for e in data["plan"][weekday]]


def done_on(date):
    return _read()["done"].get(date, {})


def check(date, weekday, name, index, value):
    """Mark one set of an exercise done or not on a date. Raises if the exercise isn't that day's or the set doesn't exist."""
    with _lock:
        data = _read()
        exercise = next((e for e in data["plan"][weekday] if e["name"] == name), None)
        if exercise is None:
            raise LookupError(f"no {name} on {weekday}")
        if not 0 <= index < exercise["sets"]:
            raise ValueError(f"{name} has {exercise['sets']} sets")
        sets = (data["done"].setdefault(date, {}).get(name, []) + [False] * exercise["sets"])[:exercise["sets"]]
        sets[index] = value
        data["done"][date][name] = sets
        json_files.write(DATA, data)


def set_plan(weekday, exercises):
    """Replace a weekday's exercises (already checked by clean.py)."""
    with _lock:
        data = _read()
        data["plan"][weekday] = exercises
        json_files.write(DATA, data)
