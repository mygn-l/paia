"""The time zone the system's times are in: the 3AM fresh start, the scheduled tasks' times, and the times
shown to the user."""
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("America/New_York")
