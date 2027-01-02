"""Is each live source fresh enough? Run at the end of the 15-minute workflow.

A source failing once or twice (a feed's brief outage, a late publish) only raises a warning,
because the site keeps its last good data. The run fails, and so sends a notification, when a
source's newest reading first passes its limit below, and again if it's still stale a day later;
in between, runs pass with a warning so a long outage doesn't notify every 15 minutes.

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


def air_side(region):
    """Newest fresh reading on one side, so Northern Ireland updating can't hide Ireland going stale."""
    def newest():
        d = json.loads((DATA / "air-now" / "live.json").read_text())
        times = [s["time_utc"] for s in d["stations"] if s["region"] == region and s.get("fresh")]
        if not times:
            since = (d.get("unavailable") or {}).get(region, {}).get("since_utc")
            if not since:
                raise ValueError(f"no recent {region} readings")
            return datetime.fromisoformat(since)
        return datetime.strptime(max(times), "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
    return newest


def trains():
    d = json.loads((DATA / "trains-now" / "live.json").read_text())
    return datetime.fromisoformat(d["generated_utc"])


def ev():
    d = json.loads((DATA / "ev-now" / "live.json").read_text())
    return datetime.fromisoformat(d["updated_utc"].replace("Z", "+00:00"))


class NotStarted(Exception):
    """A source that hasn't produced data yet (e.g. waiting for an API key): skipped, not stale."""


def buses():
    p = DATA / "buses-now" / "live.json"
    if not p.exists():
        raise NotStarted("no bus data yet")
    return datetime.fromisoformat(json.loads(p.read_text())["updated_utc"].replace("Z", "+00:00"))


def bikes():
    p = DATA / "bikes-now" / "live.json"
    if not p.exists():
        raise NotStarted("no bike data yet")
    cities = json.loads(p.read_text())["cities"].values()    # the city heard from longest ago counts
    return min(datetime.fromisoformat(c["updated_utc"].replace("Z", "+00:00")) for c in cities)


RIVER_HOURS = 3
RIVERS_FILE = DATA.parent / "_site" / "tiles" / "rivers-now" / "data.json"


def river_time(d: dict) -> datetime:
    """How current OPW's readings are: the middle gauge's latest reading (times are UTC). The middle one,
    so that a few gauges still reporting can't hide the rest stopping. The hub line, the "what stands
    out" line, the status page and the rivers page all go by this."""
    times = sorted(g["t"] for g in d.get("gauges", []) if g.get("t"))
    t = datetime.fromisoformat(times[len(times) // 2] if times else d["updated"])
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def rivers():
    if not RIVERS_FILE.exists():
        raise NotStarted("no river data in this build")
    return river_time(json.loads(RIVERS_FILE.read_text()))


# name: (newest reading, hours allowed). EirGrid figures normally run an hour or two behind;
# air readings reach the EEA a few hours late.
SOURCES = {"wind": (wind, 6), "carbon": (carbon, 6), "air": (air, 8), "trains": (trains, 3), "ev": (ev, 3), "buses": (buses, 3), "bikes": (bikes, 3),
           "rivers": (rivers, RIVER_HOURS),
           "air_ireland": (air_side("IE"), 8), "air_northern_ireland": (air_side("NI"), 8)}


def main() -> int:
    outcomes = dict(x.split("=", 1) for x in (sys.argv[1] if len(sys.argv) > 1 else "").split() if "=" in x)
    now = datetime.now(timezone.utc)
    stale = []
    for name, (newest, limit) in SOURCES.items():
        try:
            age = (now - newest()).total_seconds() / 3600
        except NotStarted as e:
            print(f"{name}: not started ({e})")
            continue
        except Exception as e:
            age, err = None, e
        if outcomes.get(name) == "failure":
            print(f"::warning::{name} didn't refresh this run; showing data from {age:.1f} h ago" if age is not None
                  else f"::warning::{name} didn't refresh this run")
        if age is None:
            stale.append(f"{name}: no readable data ({err})")
        elif age > limit:
            msg = f"{name}: newest reading is {age:.1f} h old (limit {limit} h)"
            # Notify when it first goes stale and again if it's still stale a day later;
            # in between, a warning is enough (the outage is already known).
            if age < limit + 0.5 or 24 <= age < 24.5:
                stale.append(msg)
            else:
                print(f"::warning::{msg}; still stale, already notified")
        else:
            print(f"{name}: newest reading {age:.1f} h old")
    if stale:
        for s in stale:
            print(f"::error::{s}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
