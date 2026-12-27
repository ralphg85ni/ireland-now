"""The data that's refreshed weekly or monthly, or less often: what it covers and whether it's overdue.

status.py puts this in status.json; the status page shows it under "Monthly and weekly".
"Overdue" means the job that fetches it hasn't run when it should have, or a month that
should have been written up hasn't been.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

MONTHS = "January February March April May June July August September October November December".split()


def month_name(ym: str) -> str:
    return f"{MONTHS[int(ym[5:7]) - 1]} {ym[:4]}"


def months_back(d: date, n: int) -> str:
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    return f"{y}-{m + 1:02d}"


def day(text: str) -> date:
    return datetime.fromisoformat(text).date()


def read(data: Path, name: str):
    return json.loads((data / name).read_text(encoding="utf-8"))


def constraints(data, today):
    d = read(data, "wasted-wind/monthly.json")
    checked = day(d["generated_utc"])
    return {"latest": month_name(d["latest_month"]), "checked": checked.isoformat(), "overdue": (today - checked).days > 35}


def climate(data, today):
    m = read(data, "climate/index.json")["months"][0]
    # written between the 2nd and 6th, or the Monday after: by the 14th last month should be there
    expected = months_back(today, 1 if today.day >= 14 else 2)
    return {"latest": m["label"], "overdue": m["month"] < expected}


def schools(data, today):
    d = read(data, "fewer-children/data.json")
    checked = day(d["checked_utc"])
    years = sorted({j["years"][-1] for j in d["jurisdictions"].values()})
    return {"latest": f"school year {' and '.join(years)}", "checked": checked.isoformat(),
            "overdue": (today - checked).days > 35}


def weekly(data, today):
    w = read(data, "weekly/index.json")["issues"][0]
    end = day(w["end"])
    return {"latest": f"week to {end.day} {MONTHS[end.month - 1]} {end.year}", "overdue": (today - end).days > 8}


def accuracy(data, today):
    m = read(data, "checks/index.json")["months"][0]
    c = m["counts"]
    text = f"{m['label']}: {c['match']} matched" + (f", {c['differs']} differed" if c.get("differs") else "")
    # done by hand review early the following month
    return {"latest": text, "overdue": m["month"] < months_back(today, 1 if today.day >= 14 else 2)}


def ni_rail(data, today):
    d = read(data, "trains-now/ni-status.json")
    checked = day(d["checked_date"])
    since = d.get("first_failed")
    latest = "working" if d.get("available") else "no data" + (f" since {day(since):%d %b %Y}" if since else "")
    return {"latest": latest, "checked": checked.isoformat(), "overdue": (today - checked).days > 2}


def storms(data, today):
    s = read(data, "storms/named.json")["storms"][-1]
    start = day(s["start"])
    return {"latest": f"Storm {s['name']}, {start.day} {MONTHS[start.month - 1]} {start.year}", "overdue": False}


# name, page, how often it's fetched, reader
DATASETS = [
    ("Constraint and curtailment (dispatch-down)", "tiles/wasted-wind/", "Monthly, on the 22nd", constraints),
    ("Last month vs normal", "tiles/last-month/", "Monthly, early in the month", climate),
    ("School enrolments and births", "tiles/fewer-children/", "Checked monthly; published yearly", schools),
    ("This week on the island", "tiles/this-week/", "Weekly, on Monday", weekly),
    ("Accuracy checks", "checks/", "Monthly", accuracy),
    ("NI Railways live feed", "tiles/trains-now/", "Checked daily", ni_rail),
    ("Named storms", "tiles/storms/", "Added by hand when a storm is named", storms),
]


def rows(data: Path, today: date):
    out = []
    for name, page, schedule, reader in DATASETS:
        row = {"name": name, "page": page, "schedule": schedule}
        try:
            row.update(reader(data, today))
        except Exception as e:
            row.update(latest=None, overdue=True, note=f"couldn't be read ({type(e).__name__})")
        out.append(row)
    return out
