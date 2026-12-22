"""Storm file: every named storm since 2015, measured the same way, so a new one can be compared.

  python pipelines/storms.py

Reads
  data/storms/named.json               named storms and impact dates (Met Office UK Storm Centre)
  data/warnings-history/ie-warnings.csv  Met Éireann's archive, one row per warning (2012–2025)
  data/warnings-log/warnings-*.csv     Ireland Now's own log, both sides, from 21 December 2026
Writes
  data/storms/history.json

A warning belongs to a storm when its text names the storm, or, if it names no storm, when it is a
wind or rain warning in force during the storm's impact dates. For each storm we count the counties
covered at any level, at orange or above, and at red: Ireland's 26 from the archive or our log, and
Northern Ireland's 6 only from our log (the Met Office publishes no usable archive).
Storms between the end of the archive and the start of our log are listed but can't be measured
until Met Éireann publishes that year.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LEVELS = ("yellow", "orange", "red")
STORM_KINDS = ("wind", "rain")     # by type text, lower case; "Wind and rain" matches both
NAME_RE = re.compile(r"Storm\s+([A-ZÁÉÍÓÚ][a-záéíóú]+)")


def ts(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")[:16])
    except ValueError:
        return None


def archive():
    rows = []
    with (DATA / "warnings-history" / "ie-warnings.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append({"side": "IE", "level": r["level"], "type": r["type"], "counties": set(filter(None, r["counties"].split(";"))),
                         "onset": ts(r["onset"]) or ts(r["issued"]), "expiry": ts(r["expiry"]),
                         "named": set(filter(None, r["storm_named"].split(";")))})
    return rows


def log():
    rows, seen = [], set()
    for f in sorted((DATA / "warnings-log").glob("warnings-*.csv")):
        with f.open(newline="") as fh:
            for r in csv.DictReader(fh):
                key = (r["source"], r["id"])
                if key in seen:
                    continue
                seen.add(key)
                seen_lv = [{"amber": "orange"}.get(x.strip().lower(), x.strip().lower())
                           for x in (r.get("levels_seen") or r["level"]).split(";")]
                lv = max((x for x in seen_lv if x in LEVELS), key=LEVELS.index, default="yellow")
                rows.append({"side": "IE" if r["source"] == "met-eireann" else "NI", "level": lv, "type": r["type"],
                             "counties": set(filter(None, r["counties"].split(";"))),
                             "onset": ts(r["onset"]) or ts(r["first_seen_utc"]), "expiry": ts(r["expiry"]) or ts(r["last_seen_utc"]),
                             "named": set(m.title() for m in NAME_RE.findall(r.get("headline", "")))})
    return rows


def log_start():
    try:
        return ts((DATA / "warnings-log" / "started.txt").read_text().strip())
    except Exception:
        return None


def measure(ws, side):
    ws = [w for w in ws if w["side"] == side]
    if not ws:
        return None
    by = {lv: set() for lv in LEVELS}
    for w in ws:
        by[w["level"] if w["level"] in LEVELS else "yellow"].update(w["counties"])
    red = by["red"]
    orange = by["orange"] | red
    anyl = by["yellow"] | orange
    on = [w["onset"] for w in ws if w["onset"]]
    off = [w["expiry"] for w in ws if w["expiry"]]
    hours = round((max(off) - min(on)).total_seconds() / 3600) if on and off and max(off) > min(on) else None
    top = "red" if red else "orange" if orange else "yellow"
    return {"warnings": len(ws), "highest": top, "counties_any": len(anyl), "counties_orange_or_red": len(orange),
            "counties_red": len(red), "red": sorted(red), "orange": sorted(orange - red), "hours": hours,
            "from": min(on).strftime("%Y-%m-%dT%H:%M") if on else None,
            "to": max(off).strftime("%Y-%m-%dT%H:%M") if off else None}


def main():
    named = json.loads((DATA / "storms" / "named.json").read_text())["storms"]
    arch, lg = archive(), log()
    arch_end = datetime(max(w["onset"].year for w in arch if w["onset"]), 12, 31, 23, 59)
    lstart = log_start()
    names = {s["name"] for s in named}
    # storms named in warnings but missing from the list (named by another service): dates from the warnings
    extra = {}
    for w in arch + lg:
        for n in w["named"] - names:
            if w["onset"]:
                e = extra.setdefault(n, [w["onset"], w["expiry"] or w["onset"]])
                e[0], e[1] = min(e[0], w["onset"]), max(e[1], w["expiry"] or w["onset"])
    storms = [dict(s) for s in named] + [{"season": "", "name": n, "start": a.strftime("%Y-%m-%d"),
                                          "end": b.strftime("%Y-%m-%d"), "listed": False} for n, (a, b) in extra.items()]
    out = []
    for s in storms:
        a = datetime.fromisoformat(s["start"])
        b = datetime.fromisoformat(s["end"]) + timedelta(hours=23, minutes=59)
        pool = (arch if b <= arch_end else []) + (lg if lstart and b >= lstart else [])
        mine = [w for w in pool if s["name"] in w["named"]]
        by_dates = [w for w in pool if not w["named"] and any(k in w["type"].lower() for k in STORM_KINDS)
                    and w["onset"] and w["expiry"] and w["onset"] <= b and w["expiry"] >= a]
        ws = mine + by_dates
        row = {"name": s["name"], "season": s["season"], "start": s["start"], "end": s["end"],
               "listed": s.get("listed", True)}
        if not pool:
            row["status"] = "awaiting"     # after the archive, before our log
        elif not ws:
            row["status"] = "no warnings"
        else:
            row["status"] = "measured"
            row["matched"] = "named in warnings" if mine else "by dates"
            row["ie"] = measure(ws, "IE")
            row["ni"] = measure(ws, "NI") if lstart and b >= lstart else None
        out.append(row)
    out.sort(key=lambda r: r["start"])
    ranked = sorted([r for r in out if r.get("ie")], key=lambda r: (-r["ie"]["counties_red"], -r["ie"]["counties_orange_or_red"],
                                                                     -r["ie"]["counties_any"], -(r["ie"]["hours"] or 0)))
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    res = {
        "about": "Named storms since 2015, each measured by the Met Éireann warnings that covered Ireland's 26 counties "
                 "(and, from our own log, Northern Ireland's 6). Ranked by counties under red, then orange or red, then any warning.",
        "sources": ["Met Office, UK Storm Centre (names and dates)",
                    "Met Éireann, archived weather warnings, via data.gov.ie (CC BY 4.0)",
                    "Ireland Now warnings log (Met Éireann and Met Office), from " + (lstart.strftime("%-d %B %Y") if lstart else "December 2026")],
        "archive_ends": arch_end.strftime("%Y-%m-%d"), "log_starts": lstart.strftime("%Y-%m-%d") if lstart else None,
        "measured": len(ranked), "storms": out,
    }
    (DATA / "storms" / "history.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    top = ", ".join(f"{r['name']} ({r['ie']['counties_red']} red, {r['ie']['counties_orange_or_red']} orange+)" for r in ranked[:5])
    print(f"Storms: {len(out)} listed, {len(ranked)} measured. Top: {top}")


if __name__ == "__main__":
    main()
