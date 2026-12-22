"""Warnings history: how often this area is under a weather warning, and how that compares.

Ireland's counties: Met Éireann's archive, 2013 onward (data/warnings-history/ie-counties.json,
built by tools/warnings_history/build.py), ranked among the 26 counties.
Northern Ireland: the Met Office publishes no archive we can use, so its history is our own log
(data/warnings-log/, since 21 December 2026), shown as a short note until there's a year of it.
"""
import csv
import json
import statistics
from datetime import datetime

LINK = "tiles/warnings-now/"


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def logged(ctx):
    """Unique warnings in our own log, with the counties each one covered."""
    seen = {}
    for f in sorted((ctx.data / "warnings-log").glob("warnings-*.csv")):
        with f.open(newline="") as fh:
            for r in csv.DictReader(fh):
                seen[(r["source"], r["id"])] = {"source": r["source"], "level": r["level"],
                                                "counties": set(filter(None, r["counties"].split(";")))}
    return list(seen.values())


def started(ctx):
    try:
        t = datetime.fromisoformat((ctx.data / "warnings-log" / "started.txt").read_text().strip()[:16])
        return f"{t.day} {t:%B %Y}"
    except Exception:
        return "December 2026"


def build(ctx):
    hist = json.loads((ctx.data / "warnings-history" / "ie-counties.json").read_text())
    years = [str(y) for y in hist["years"]]
    last = years[-1]
    typical_years = years[-10:]
    totals = {c: v["years"][last]["total"] for c, v in hist["counties"].items()}
    log = logged(ctx)
    since = started(ctx)
    out = {}
    for area in ctx.registry:
        mine = set(area["counties"])
        n_log = sum(1 for w in log if w["counties"] & mine)
        if area["jurisdiction"] == "NI":
            where = " and ".join(f"County {c}" for c in area["counties"])
            out[area["id"]] = {
                "note": True, "severity": "none", "link": LINK,
                "headline": (f"Warning history starts with our own log: {n_log} Met Office warning"
                             f"{'' if n_log == 1 else 's'} for {where} since {since}. "
                             "The Met Office publishes no archive we can use, so comparisons come once there's a year of it."),
                "facts": {"logged_since": since, "logged_warnings": n_log},
            }
            continue
        c = area["counties"][0]
        v = hist["counties"].get(c)
        if not v:
            out[area["id"]] = {"missing": "No warning history for this county.", "link": LINK}
            continue
        y = v["years"][last]
        n = y["total"]
        more = sum(1 for t in totals.values() if t > n)
        tied = sum(1 for t in totals.values() if t == n) > 1
        rank = more + 1
        typical = round(statistics.median(v["years"][k]["total"] for k in typical_years))
        strong = y["orange"] + y["red"]
        if rank == 1:
            pos = "more than any other county" if not tied else "joint most of the 26 counties"
        elif rank > len(totals) / 2:
            low = sum(1 for t in totals.values() if t < n) + 1
            pos = ("the fewest of the 26 counties" if low == 1 and not tied
                   else f"{'joint ' if tied else ''}{'' if low == 1 else ordinal(low) + ' '}fewest of the 26 counties")
        else:
            pos = f"{'joint ' if tied else ''}{ordinal(rank)} most of the 26 counties"
        diff = n - typical
        vs = ("about a typical year" if abs(diff) <= max(3, typical * .08)
              else f"{'more' if diff > 0 else 'fewer'} than its typical {typical}")
        detail = [f"That's {vs} ({typical_years[0]}–{last} median).",
                  f"{strong} {'was' if strong == 1 else 'were'} orange or red."]
        kinds = [k for k in v["types"] if k != "Other"][:2]
        if kinds:
            a, b = hist["types_years"]
            detail.append(f"Most often for {kinds[0].lower()}" + (f", then {kinds[1].lower()}" if len(kinds) > 1 else "")
                          + f" ({a}–{b}).")
        if n_log:
            detail.append(f"We've logged {n_log} more since {since}; Met Éireann's archive for 2026 isn't out yet.")
        out[area["id"]] = {
            "headline": f"{area['name']} was covered by {n} weather warnings in {last}, {pos}.",
            "value": str(n), "unit": f"warnings in {last}", "severity": "none", "detail": detail, "link": LINK,
            "facts": {"year": int(last), "warnings": n, "orange_or_red": strong, "rank_of_26": rank,
                      "typical": typical, "typical_years": f"{typical_years[0]}–{last}",
                      "most_common": kinds, "logged_since": since, "logged_warnings": n_log},
        }
    return out
