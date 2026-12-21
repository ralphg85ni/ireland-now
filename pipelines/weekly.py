"""This week on the island: a plain-English summary of the last Monday-to-Sunday, written from
every live tile's own history.

  python pipelines/weekly.py            write last week's issue if it's due and not written yet
  python pipelines/weekly.py --force    rewrite last week's issue
  python pipelines/weekly.py --week 2026-W51

Runs inside the 15-minute workflow; the first run after 06:00 Irish time on Monday writes the issue.
Output: data/weekly/<year>-W<week>.json and data/weekly/index.json.
A section is left out when its tile holds fewer than four days of the week.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "weekly"
TZ = ZoneInfo("Europe/Dublin")
MIN_DAYS = 4
DAY = "%A %-d %B"


def months(start: date, end: date) -> list[str]:
    return sorted({start.strftime("%Y-%m"), end.strftime("%Y-%m"), (start - timedelta(days=7)).strftime("%Y-%m")})


def rows(pattern: str, start: date, end: date) -> list[dict]:
    out = []
    for m in months(start, end):
        p = DATA / pattern.format(m=m)
        if p.exists():
            with p.open(newline="") as f:
                out += list(csv.DictReader(f))
    return out


def pct(a: float, b: float) -> float:
    return (a / b - 1) * 100 if b else 0.0


def change(now: float, before: float | None, unit: str = "%", better_down: bool = True) -> str:
    if before is None:
        return ""
    d = pct(now, before)
    if abs(d) < 1:
        return ", about the same as the week before"
    return f", {abs(d):.0f}% {'lower' if d < 0 else 'higher'} than the week before"


def day_name(d: str) -> str:
    return datetime.strptime(d[:10], "%Y-%m-%d").strftime(DAY)


# ---------------------------------------------------------------- sections
def carbon(start: date, end: date) -> dict | None:
    rs = rows("carbon-now/history/intensity-{m}.csv", start, end)
    def week(a, b):
        v = defaultdict(list)
        for r in rs:
            d = r["time_local"][:10]
            if a.isoformat() <= d <= b.isoformat() and r["gco2_kwh"]:
                v[r["region"]].append((r["time_local"], float(r["gco2_kwh"])))
        return v
    w, prev = week(start, end), week(start - timedelta(days=7), start - timedelta(days=1))
    if len({t[:10] for t, _ in w.get("ALL", [])}) < MIN_DAYS:
        return None
    avg = {k: sum(x for _, x in v) / len(v) for k, v in w.items() if v}
    pavg = sum(x for _, x in prev["ALL"]) / len(prev["ALL"]) if len(prev.get("ALL", [])) > 200 else None
    lo, hi = min(w["ALL"], key=lambda t: t[1]), max(w["ALL"], key=lambda t: t[1])
    byday = defaultdict(list)
    for t, x in w["ALL"]:
        byday[t[:10]].append(x)
    best = min(byday, key=lambda d: sum(byday[d]) / len(byday[d]))
    ie, ni = dict(w.get("IE", [])), dict(w.get("NI", []))
    both = [t for t in ie if t in ni]
    ni_cleaner = sum(1 for t in both if ni[t] < ie[t]) / len(both) * 100 if both else None
    lines = [
        f"Electricity on the island averaged {avg['ALL']:.0f} g CO₂ per kWh{change(avg['ALL'], pavg)}.",
        f"Ireland averaged {avg.get('IE', 0):.0f} and Northern Ireland {avg.get('NI', 0):.0f}"
        + (f"; Northern Ireland's was the cleaner of the two {ni_cleaner:.0f}% of the time." if ni_cleaner is not None else "."),
        f"The cleanest day was {day_name(best)}. The cleanest moment was {day_name(lo[0])} at {lo[0][11:16]} "
        f"({lo[1]:.0f} g/kWh); the dirtiest {day_name(hi[0])} at {hi[0][11:16]} ({hi[1]:.0f}).",
    ]
    return {"id": "carbon", "title": "Electricity", "tile": "tiles/carbon-now/",
            "headline": f"{avg['ALL']:.0f} g/kWh on average; cleanest on {datetime.strptime(best, '%Y-%m-%d'):%A}",
            "lines": lines, "stats": {"avg_all": round(avg["ALL"]), "avg_ie": round(avg.get("IE", 0)),
                                       "avg_ni": round(avg.get("NI", 0)), "prev_avg_all": round(pavg) if pavg else None}}


def trains(start: date, end: date) -> dict | None:
    rs = [r for r in rows("trains-now/history/trains-{m}.csv", start, end)
          if int(r["worst_late_mins"] or 0) <= 240]
    def week(a, b):
        return [r for r in rs if a.isoformat() <= r["date"] <= b.isoformat()]
    w, prev = week(start, end), week(start - timedelta(days=7), start - timedelta(days=1))
    days = sorted({r["date"] for r in w})
    if len(days) < MIN_DAYS:
        return None
    on = lambda xs: sum(1 for r in xs if int(r["worst_late_mins"]) < 5) / len(xs) * 100
    share, pshare = on(w), (on(prev) if len({r["date"] for r in prev}) >= MIN_DAYS else None)
    byday = {d: [r for r in w if r["date"] == d] for d in days}
    worst_day = min(byday, key=lambda d: on(byday[d]))
    worst = max(w, key=lambda r: int(r["worst_late_mins"]))
    vlate = sum(1 for r in w if int(r["worst_late_mins"]) >= 10)
    diff = "" if pshare is None else (", about the same as the week before" if abs(share - pshare) < 1 else
                                      f", {'up' if share > pshare else 'down'} from {pshare:.0f}% the week before")
    lines = [
        f"{share:.0f}% of the {len(w):,} Irish Rail trains tracked ran within 5 minutes of time{diff}.",
        f"{vlate:,} were 10 minutes or more late at some point. The worst day was {day_name(worst_day)}, "
        f"with {on(byday[worst_day]):.0f}% on time.",
        f"The most delayed: the {worst['departs']} {worst['origin']} to {worst['destination']} on "
        f"{day_name(worst['date'])}, {worst['worst_late_mins']} minutes late.",
        "Northern Ireland's open rail feed is still down, so NI Railways isn't included.",
    ]
    return {"id": "trains", "title": "Trains", "tile": "tiles/trains-now/",
            "headline": f"{share:.0f}% of trains on time", "lines": lines,
            "stats": {"on_time_pct": round(share, 1), "trains": len(w), "very_late": vlate,
                      "prev_on_time_pct": round(pshare, 1) if pshare is not None else None}}


def air(start: date, end: date) -> dict | None:
    rs = rows("air-now/history/hourly-{m}.csv", start, end)
    w = defaultdict(list)
    for r in rs:
        local = datetime.strptime(r["hour_utc"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc).astimezone(TZ)
        if start <= local.date() <= end and int(r["reporting"] or 0):
            w[r["region"]].append((local, r))
    if len({t.date() for t, _ in w.get("ALL", [])}) < MIN_DAYS:
        return None
    def gf(xs):
        n = sum(int(r["reporting"]) for _, r in xs)
        return sum(int(r["good"]) + int(r["fair"]) for _, r in xs) / n * 100 if n else None
    bad = lambda r: int(r["reporting"]) - int(r["good"]) - int(r["fair"])
    worst_t, worst = max(w["ALL"], key=lambda x: bad(x[1]))
    poor = sum(int(r["poor"]) + int(r["very_poor"]) + int(r["extremely_poor"]) for _, r in w["ALL"])
    lines = [
        f"{gf(w['ALL']):.0f}% of hourly station readings were good or fair on the European Air Quality Index "
        f"(Ireland {gf(w['IE']):.0f}%, Northern Ireland {gf(w['NI']):.0f}%).",
        f"The worst hour was {worst_t:%A} at {worst_t:%H}:00, when {bad(worst)} of {worst['reporting']} stations "
        f"read moderate or worse." + (f" Readings of poor or worse: {poor}." if poor else " No station read poor or worse."),
    ]
    return {"id": "air", "title": "Air", "tile": "tiles/air-now/",
            "headline": f"{gf(w['ALL']):.0f}% of readings good or fair", "lines": lines,
            "stats": {"good_or_fair_pct": round(gf(w["ALL"]), 1), "poor_readings": poor}}


def rivers(start: date, end: date) -> dict | None:
    p = ROOT / "data" / "rivers-now" / "daily.json"
    if not p.exists():
        return None
    log = json.loads(p.read_text())
    w = {d: v for d, v in log.items() if start.isoformat() <= d <= end.isoformat()}
    if len(w) < MIN_DAYS:
        return None
    peak = max(w, key=lambda d: (w[d]["high"], w[d]["vhigh"]))
    pk = w[peak]
    prev = [v for d, v in log.items() if (start - timedelta(days=7)).isoformat() <= d < start.isoformat()]
    pmax = max((v["high"] for v in prev), default=None) if len(prev) >= MIN_DAYS else None
    extra = []
    if pk["exc"]:
        extra.append(f"{pk['exc']} at exceptional levels")
    if pk["rec"]:
        extra.append(f"{pk['rec']} at record levels")
    lines = [
        f"Rivers were highest on {day_name(peak)}, when {pk['high']} of {pk['n']} OPW gauges ran high or above for the time "
        f"of year ({pk['vhigh']} very high{', ' + ', '.join(extra) if extra else ''}).",
    ]
    if pmax is not None:
        lines.append(f"The week before peaked at {pmax} gauges high or above.")
    lines.append("River data covers Ireland's OPW network; Northern Ireland has no open live river feed.")
    return {"id": "rivers", "title": "Rivers", "tile": "tiles/rivers-now/",
            "headline": f"{pk['high']} gauges high at the peak", "lines": lines,
            "stats": {"peak_day": peak, "peak_high": pk["high"], "peak_vhigh": pk["vhigh"], "gauges": pk["n"]}}


def warnings(start: date, end: date) -> dict | None:
    """Warnings in force at any point in the week. Needs the log to have started before the week did."""
    rs = []
    for y in sorted({start.year, end.year}):
        p = DATA / "warnings-log" / f"warnings-{y}.csv"
        if p.exists():
            with p.open(newline="") as f:
                rs += list(csv.DictReader(f))
    first = min((r["first_seen_utc"] for r in rs), default=None)
    log_start = DATA / "warnings-log" / "started.txt"
    began = log_start.read_text().strip() if log_start.exists() else first
    if not began or began[:10] > start.isoformat():
        return None
    a, b = start.isoformat(), (end + timedelta(days=1)).isoformat()
    w = [r for r in rs if r["first_seen_utc"][:10] < b and r["last_seen_utc"][:10] >= a]
    rank = {"yellow": 1, "orange": 2, "amber": 2, "red": 3}
    me = [r for r in w if r["source"] == "met-eireann"]
    mo = [r for r in w if r["source"] == "met-office"]
    counties = {c for r in w for c in r["counties"].split(";") if c}
    if not w:
        return {"id": "warnings", "title": "Warnings", "tile": "tiles/warnings-now/",
                "headline": "No weather warnings all week",
                "lines": ["Neither Met Éireann nor the Met Office issued a weather warning for the island."],
                "stats": {"warnings": 0}}
    top = max(w, key=lambda r: rank.get(r["level"], 0))
    word = {"orange": "orange", "amber": "amber"}.get(top["level"], top["level"])
    types = sorted({r["type"].lower().replace("-", " ") for r in w if r["type"]})
    lines = [f"{len(w)} weather warning{'s' if len(w) != 1 else ''} were in force at some point: {len(me)} from Met Éireann "
             f"and {len(mo)} from the Met Office for Northern Ireland, covering {len(counties)} of 32 counties.",
             f"The highest was {word}. Types: {', '.join(types)}."]
    return {"id": "warnings", "title": "Warnings", "tile": "tiles/warnings-now/",
            "headline": f"{len(w)} warning{'s' if len(w) != 1 else ''}, highest {word}", "lines": lines,
            "stats": {"warnings": len(w), "met_eireann": len(me), "met_office": len(mo), "counties": len(counties)}}


SECTIONS = [warnings, carbon, trains, air, rivers]
NAMES = {"warnings": "Warnings", "carbon": "Electricity", "trains": "Trains", "air": "Air", "rivers": "Rivers"}


def write(year: int, week: int) -> Path | None:
    start = date.fromisocalendar(year, week, 1)
    end = start + timedelta(days=6)
    sections, missing = [], []
    for fn in SECTIONS:
        try:
            s = fn(start, end)
        except Exception as e:      # one broken section never stops the issue
            print(f"  {fn.__name__} skipped: {e}", file=sys.stderr)
            s = None
        if s:
            sections.append(s)
        else:
            missing.append(NAMES[fn.__name__])
    if not sections:
        print("Nothing to write for this week")
        return None
    key = f"{year}-W{week:02d}"
    issue = {"week": key, "start": start.isoformat(), "end": end.isoformat(),
             "title": f"{start:%-d %B} to {end:%-d %B %Y}",
             "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "sections": sections,
             "not_included": missing}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{key}.json"
    path.write_text(json.dumps(issue, ensure_ascii=False, indent=1) + "\n")
    idx_path = OUT / "index.json"
    idx = json.loads(idx_path.read_text()) if idx_path.exists() else {"issues": []}
    idx["issues"] = [i for i in idx["issues"] if i["week"] != key]
    idx["issues"].append({"week": key, "start": issue["start"], "end": issue["end"], "title": issue["title"],
                          "headlines": [f"{s['title']}: {s['headline']}" for s in sections]})
    idx["issues"].sort(key=lambda i: i["week"], reverse=True)
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=1) + "\n")
    print(f"Wrote {path.relative_to(ROOT)} with {len(sections)} sections: {', '.join(s['id'] for s in sections)}")
    return path


def main() -> int:
    now = datetime.now(TZ)
    if "--week" in sys.argv:
        y, w = sys.argv[sys.argv.index("--week") + 1].split("-W")
        return 0 if write(int(y), int(w)) else 1
    last = (now - timedelta(days=7)).isocalendar()
    key = f"{last.year}-W{last.week:02d}"
    done = (OUT / f"{key}.json").exists()
    due = now.weekday() > 0 or now.hour >= 6
    if "--force" in sys.argv or (due and not done):
        write(last.year, last.week)
    else:
        print(f"Weekly: {key} {'already written' if done else 'not due yet'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
