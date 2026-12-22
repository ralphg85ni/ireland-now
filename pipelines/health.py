"""Is each live source fresh enough? Run at the end of the 15-minute workflow.

A source failing once or twice (a feed's brief outage, a late publish) only raises a warning,
because the site keeps its last good data. The run fails, and so sends a notification, only when a
source's newest reading is older than its limit below, meaning something needs looking at.

  python pipelines/health.py "wind=failure trains=success ..."   (step outcomes, for the warnings)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(__file__).resolve().parents[1] / "data"
TZ = ZoneInfo("Europe/Dublin")


def wind():
    d = json.loads((DATA / "wasted-wind" / "live.json").read_text())
    t = d["regions"]["ireland"]["latest_time_local"]
    return datetime.strptime(t, "%d-%b-%Y %H:%M:%S").replace(tzinfo=TZ)


def carbon():
    d = json.loads((DATA / "carbon-now" / "live.json").read_text())
    return datetime.strptime(d["regions"]["ALL"]["latest_time_local"], "%Y-%m-%dT%H:%M").replace(tzinfo=TZ)


def air():
    d = json.loads((DATA / "air-now" / "live.json").read_text())
    return datetime.strptime(d["hour_utc"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)


def trains():
    d = json.loads((DATA / "trains-now" / "live.json").read_text())
    return datetime.fromisoformat(d["generated_utc"])


# name: (newest reading, hours allowed). EirGrid figures normally run an hour or two behind;
# air readings reach the EEA a few hours late.
SOURCES = {"wind": (wind, 6), "carbon": (carbon, 6), "air": (air, 8), "trains": (trains, 3)}


def main() -> int:
    outcomes = dict(x.split("=", 1) for x in (sys.argv[1] if len(sys.argv) > 1 else "").split() if "=" in x)
    now = datetime.now(timezone.utc)
    stale = []
    for name, (newest, limit) in SOURCES.items():
        try:
            age = (now - newest()).total_seconds() / 3600
        except Exception as e:
            age, err = None, e
        if outcomes.get(name) == "failure":
            print(f"::warning::{name} didn't refresh this run; showing data from {age:.1f} h ago" if age is not None
                  else f"::warning::{name} didn't refresh this run")
        if age is None:
            stale.append(f"{name}: no readable data ({err})")
        elif age > limit:
            stale.append(f"{name}: newest reading is {age:.1f} h old (limit {limit} h)")
        else:
            print(f"{name}: newest reading {age:.1f} h old")
    if stale:
        for s in stale:
            print(f"::error::{s}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
