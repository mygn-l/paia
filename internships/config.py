"""Constants and settings, defined once. The database is the user's MongoDB cluster: its connection string is
INTERNSHIPS_MONGODB_URI in profile.env."""
from pathlib import Path

import env_files
import links

HERE = Path(__file__).resolve().parent
HOST = "127.0.0.1"  # only this computer can reach the site
PORT = links.INTERNSHIPS_PORT
URI_SECRET = "INTERNSHIPS_MONGODB_URI"
DB_NAME = "internships"  # one collection per list
TIMEOUT_MS = 15000  # how long to look for the cluster before failing
LISTS = ("companies", "events", "scholarships", "academia", "jobs")  # the pages, and the collections
PAGES = {"/": "companies", "/events": "events", "/scholarships": "scholarships", "/academia": "academia", "/jobs": "jobs"}
NEW_GROUP = "Unclassified"  # where an entry without a group is shown, and where new entries go by default
DETAIL_FIELDS = ("applied", "later", "opens", "deadline", "checked")  # what the page shows next to an entry


def mongodb_uri():
    """The connection string. Raises if profile.env doesn't have it."""
    return env_files.secret(URI_SECRET)
