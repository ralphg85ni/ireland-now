"""Sanity limits: never publish implausible data; keep the last good copy instead.

  python pipelines/sanity.py snapshot        (after the live data is restored, before sources refresh)
  python pipelines/sanity.py check           (after the sources refresh)

`snapshot` copies each source's folder under data/ (its live file and its history) aside.
`check` tests each source's new files against the limits below. If a source fails, its whole folder
is put back as it was, so the site keeps showing the last good data (and the pages say how old it
is), any bad rows appended to its history are undone, and the run reports it: a ::error:: line and
a "failed" output listing the sources, which the health check turns into a warning or a failure.

The limits are deliberately loose: they catch a broken or changed feed (empty, wrong units, a
format change, time going backwards), not an unusual day. Add a rule here whenever a source is added.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SNAP = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "irelandnow-sanity"


def load(p: Path):
    return json.loads(p.read_text())


def between(problems, label, v, lo, hi):
    if v is None:
        problems.append(f"{label} is missing")
    elif not isinstance(v, (int, float)) or not lo <= v <= hi:
        problems.append(f"{label} = {v!r}, outside {lo}–{hi}")


def not_backwards(problems, label, new, old):
    if new is not None and old is not None and new < old:
        problems.append(f"{label} went backwards: {old} → {new}")


def eirgrid_time(s):
    return datetime.strptime(s, "%d-%b-%Y %H:%M:%S")


# ---------- one function per source: (new data, previous data or None) → list of problems ----------
def carbon(new, old):
    p = []
    regs = new.get("regions") or {}
    for r in ("IE", "NI", "ALL"):
        x = regs.get(r)
        if not x:
            p.append(f"region {r} missing")
            continue
        between(p, f"{r} carbon intensity (g/kWh)", x.get("gco2_kwh"), 0, 1200)
        between(p, f"{r} cleaner-than share (%)", x.get("greener_than_pct_of_week"), 0, 100)
        try:
            datetime.fromisoformat(x["latest_time_local"])
        except Exception:
            p.append(f"{r} time unreadable: {x.get('latest_time_local')!r}")
    if old and not p:
        not_backwards(p, "carbon time", regs["ALL"]["latest_time_local"], old["regions"]["ALL"]["latest_time_local"])
    return p


def wind(new, old):
    p = []
    regs = new.get("regions") or {}
    for r in ("ireland", "northern_ireland"):
        x = regs.get(r)
        if not x:
            p.append(f"region {r} missing")
            continue
        between(p, f"{r} wind (MW)", x.get("wind_mw"), 0, 10000)
        between(p, f"{r} demand (MW)", x.get("demand_mw"), 1, 15000)
        between(p, f"{r} wind share (%)", x.get("wind_share_pct"), 0, 200)   # can pass 100%: exports and storage
        try:
            eirgrid_time(x["latest_time_local"])
        except Exception:
            p.append(f"{r} time unreadable: {x.get('latest_time_local')!r}")
    if old and not p:
        try:
            not_backwards(p, "wind time", eirgrid_time(regs["ireland"]["latest_time_local"]),
                          eirgrid_time(old["regions"]["ireland"]["latest_time_local"]))
        except Exception:
            pass
    return p


def air(new, old):
    p = []
    ss = new.get("stations") or []
    fresh = [s for s in ss if s.get("fresh")]
    # Stations vanishing from the list means a broken file: reject. Stations going stale is an
    # outage on one side: the page marks them, and the health check reports each side separately.
    if len(ss) < 20:
        p.append(f"only {len(ss)} stations listed")
    if old:
        before = len(old.get("stations", []))
        if before >= 20 and len(ss) < before * 0.5:
            p.append(f"stations listed fell from {before} to {len(ss)}")
    for s in fresh:
        if s.get("band") not in range(0, 6):
            p.append(f"{s.get('name')}: band {s.get('band')!r} not 0–5")
            break
        for k, v in (s.get("values") or {}).items():
            # monitors report small negatives around zero (instrument noise): normal, not broken
            if v is not None and not -20 <= v <= 2000:
                p.append(f"{s.get('name')}: {k} = {v} µg/m³, outside −20–2000")
                break
    if old and not p:
        not_backwards(p, "air hour", new.get("hour_utc"), old.get("hour_utc"))
    return p


def trains(new, old):
    p = []
    o = new.get("overall") or {}
    between(p, "trains running", o.get("running"), 0, 400)
    if o.get("running"):
        late = o.get("late")
        between(p, "trains late", late, 0, o["running"])
        between(p, "average lateness (min)", o.get("avg_late_mins"), 0, 600)
    if old and not p:
        not_backwards(p, "trains time", new.get("generated_utc"), old.get("generated_utc"))
    return p


def trains_summary(new, old):
    p = []
    for c in (new.get("today_checks") or [])[-5:]:
        between(p, f"late share at {c.get('time')} (%)", c.get("late_pct"), 0, 100)
    for d in (new.get("daily") or [])[-3:]:
        between(p, f"late share on {d.get('date')} (%)", (d.get("ALL") or {}).get("late_pct"), 0, 100)
    return p


def ev(new, old):
    p = []
    i = new.get("island") or {}
    between(p, "EV chargers reporting", i.get("total"), 500, 30000)
    if i.get("total"):
        parts = sum(i.get(k, 0) for k in ("free", "in_use", "out", "unknown"))
        if parts != i["total"]:
            p.append(f"EV status counts ({parts}) don't add up to the total ({i['total']})")
        between(p, "EV chargers out of order (share)", i.get("out", 0) / i["total"], 0, 0.6)
    if old and not p:
        o = (old.get("island") or {}).get("total") or 0
        if o and i["total"] < o * 0.5:
            p.append(f"EV chargers reporting fell from {o} to {i['total']}")
        not_backwards(p, "EV time", new.get("updated_utc"), old.get("updated_utc"))
    return p


def buses(new, old):
    p = []
    a = new.get("all") or {}
    between(p, "buses running", a.get("running"), 0, 5000)
    if a.get("running"):
        if a.get("on_time", 0) + a.get("late", 0) + a.get("early", 0) != a["running"]:
            p.append("bus counts don't add up to the buses running")
        between(p, "buses late (share)", a.get("late", 0) / a["running"], 0, 0.95)
    between(p, "trips cancelled today", a.get("cancelled_today"), 0, 20000)
    if old and not p:
        not_backwards(p, "bus time", new.get("updated_utc"), old.get("updated_utc"))
    return p


def bikes(new, old):
    p = []
    for name, c in (new.get("cities") or {}).items():
        if c.get("closed"):
            continue
        between(p, f"bike stations in {name}", c.get("stations"), 10, 1000)
        between(p, f"bikes in {name}", c.get("bikes"), 0, 10000)
    if not new.get("cities"):
        p.append("no bike cities in the file")
    if old and not p:
        not_backwards(p, "bike time", new.get("updated_utc"), old.get("updated_utc"))
    return p


# source: (folder under data/, [(file, rule)], step name in the workflow)
SOURCES = {
    "carbon": ("carbon-now", [("live.json", carbon)]),
    "wind": ("wasted-wind", [("live.json", wind)]),
    "air": ("air-now", [("live.json", air)]),
    "trains": ("trains-now", [("live.json", trains), ("summary.json", trains_summary)]),
    "ev": ("ev-now", [("live.json", ev)]),
    "buses": ("buses-now", [("live.json", buses)]),
    "bikes": ("bikes-now", [("live.json", bikes)]),
}


def snapshot():
    if SNAP.exists():
        shutil.rmtree(SNAP)
    SNAP.mkdir(parents=True)
    for name, (folder, _) in SOURCES.items():
        src = DATA / folder
        if src.exists():
            shutil.copytree(src, SNAP / folder)
    print(f"Snapshot of {len(SOURCES)} sources taken")


def check_one(name):
    folder, rules = SOURCES[name]
    problems = []
    for fname, rule in rules:
        new_p, old_p = DATA / folder / fname, SNAP / folder / fname
        try:
            new = load(new_p)
        except FileNotFoundError:
            continue        # a source that hasn't produced this file yet: nothing to judge
        except Exception as e:
            problems.append(f"{fname} unreadable: {e}")
            continue
        try:
            old = load(old_p) if old_p.exists() else None
        except Exception:
            old = None
        try:
            problems += [f"{fname}: {x}" for x in rule(new, old)]
        except Exception as e:
            problems.append(f"{fname}: shape changed ({type(e).__name__}: {e})")
    return problems


def check():
    failed = []
    for name, (folder, _) in SOURCES.items():
        problems = check_one(name)
        if not problems:
            print(f"  {name}: ok")
            continue
        failed.append(name)
        print(f"::error::{name}: new data failed the sanity limits, so the last good copy is kept: " + "; ".join(problems[:4]))
        dest = DATA / folder
        if (SNAP / folder).exists():
            shutil.rmtree(dest, ignore_errors=True)
            shutil.copytree(SNAP / folder, dest)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write(f"failed={' '.join(failed)}\n")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "snapshot":
        snapshot()
    elif cmd == "check":
        sys.exit(check())
    else:
        sys.exit("usage: sanity.py snapshot|check")
