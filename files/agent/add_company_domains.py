"""Add the company's sites (the lines `KEY=site` in company.env) to an agent's sandbox settings.
Usage: add_company_domains.py <settings file> <KEY>
ALLOWED_DOMAIN is for every agent and DEVELOPER_DOMAIN for the developer only. The sites live in
company.env, not in the shared settings, so they stay with the company and out of the portable setup."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402


def add(settings, company, key):
    """Add the `key` sites of the company file to the settings file's allowed sites, each once."""
    sites = [m.group(1).strip() for line in company.read_text().splitlines() if (m := re.match(rf"\s*{re.escape(key)}=(.*)$", line))]
    d = json.loads(settings.read_text())
    allowed = d["sandbox"]["network"]["allowedDomains"]
    for site in sites:
        if site and site not in allowed:
            allowed.append(site)
    settings.write_text(json.dumps(d, indent=2) + "\n")


if __name__ == "__main__":
    add(Path(sys.argv[1]), common.COMPANY, sys.argv[2])
