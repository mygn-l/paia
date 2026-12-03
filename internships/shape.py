"""The records of a list as the page wants them: groups of names (in the order they were
added), the details shown next to each entry, and for companies which have an open internship.
Jobs have no group of their own: they are grouped by their first letter ("0-9" for a digit)."""
import config


def group_of(list_name, record):
    if list_name != "jobs":
        return record.get("group", config.NEW_GROUP)
    first = record["name"][:1].upper()
    return "0-9" if first.isdigit() else first if first.isalpha() else config.NEW_GROUP


def to_page(list_name, records):
    groups = {}
    details = {}
    for r in records:
        groups.setdefault(group_of(list_name, r), []).append(r["name"])
        shown = {f: r[f] for f in config.DETAIL_FIELDS if r.get(f)}
        if shown:
            details[r["name"]] = shown
    groups.setdefault(config.NEW_GROUP, [])  # always there, so the page can file new entries under it
    page = {"groups": [{"name": name, "items": items} for name, items in groups.items()], "details": details}
    if list_name == "companies":
        page["openInternships"] = [r["name"] for r in records if r.get("open_internship") is True]
    return page
