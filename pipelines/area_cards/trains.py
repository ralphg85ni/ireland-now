"""Trains: how late trains were at the area's stations today (or yesterday, early in the day).

From Irish Rail's train movements (pipelines/train_stops.py). Northern Ireland only has what Irish
Rail reports, which is the Dublin to Belfast Enterprise."""
import csv
import json
from datetime import datetime, timedelta, timezone

MIN_TODAY = 10       # below this, today says too little and yesterday is shown


def build(ctx):
    base = ctx.data / "trains-now"
    p = base / "stations.json"
    if not p.exists():
        return {a["id"]: {"missing": "No train stops recorded yet.", "link": "tiles/trains-now/"} for a in ctx.registry}
    stations = json.loads(p.read_text())["stations"]
    served = {a for _, a in stations.values()}
    now = datetime.now(timezone.utc) - timedelta(hours=3)          # service day turns over at 3am
    today, yesterday = now.strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")
    cutoff = (now - timedelta(days=29)).strftime("%Y-%m-%d")
    rows = {}
    for f in sorted((base / "history").glob("stations-*.csv")):
        with f.open(newline="") as fh:
            for r in csv.DictReader(fh):
                if r["date"] >= cutoff:
                    rows.setdefault(r["area"], []).append(r)
    total = lambda rs, k: sum(int(r[k]) for r in rs)

    out = {}
    for area in ctx.registry:
        aid, name, ni = area["id"], area["name"], area["jurisdiction"] == "NI"
        mine = rows.get(aid, [])
        by_day = {d: [r for r in mine if r["date"] == d] for d in (today, yesterday)}
        if total(by_day[today], "stops") >= MIN_TODAY or (by_day[today] and not by_day[yesterday]):
            day, when = today, "today"
        else:
            day, when = yesterday, "yesterday"
        rs = by_day[day]
        ni_note = "NI Railways services aren't included yet; only Irish Rail's Dublin to Belfast Enterprise is."
        if not rs:
            if ni:
                head, facts = "Northern Ireland's local train services aren't included yet.", {"covered": False}
            elif aid not in served:
                head, facts = f"There are no train stations in {name}.", {"stations": 0}
            else:
                head, facts = f"No train stops recorded in {name} yet today.", {"stops": 0}
            out[aid] = {"note": True, "severity": "none", "link": "tiles/trains-now/", "headline": head, "facts": facts}
            continue
        n, late, very = total(rs, "stops"), total(rs, "late"), total(rs, "very_late")
        pct = late / n * 100
        kind = "Enterprise" if ni else "train"
        head = (f"{late} of {n} {kind} stop{'s' if n != 1 else ''} in {name} {when} "
                f"{'was' if late == 1 else 'were'} 5 minutes or more late.")
        if not late:
            head = f"None of the {n} {kind} stops in {name} {when} was 5 minutes or more late." if n > 1 \
                else f"The one {kind} stop in {name} {when} wasn't 5 minutes or more late."
        detail = []
        if very:
            detail.append(f"{very} of those {'was' if very == 1 else 'were'} 10 minutes or more late.")
        worst = max(rs, key=lambda r: (int(r["late"]), -int(r["stops"])))
        if len(rs) > 1 and int(worst["late"]):
            detail.append(f"Most affected: {worst['station']}, {worst['late']} of {worst['stops']} stops late.")
        days = {r["date"] for r in mine}
        month = None
        if len(days) >= 3:
            month = total(mine, "late") / total(mine, "stops") * 100
            detail.append(f"Over the last {len(days)} days, {month:.0f}% of train stops here were late.")
        if ni:
            detail.append(ni_note)
        out[aid] = {"headline": head, "severity": "low" if pct >= 30 and n >= 20 else "none", "detail": detail,
                    "link": "tiles/trains-now/", "value": f"{pct:.0f}%", "unit": f"late {when}",
                    "facts": {"stops": n, "late": late, "very_late": very, "late_pct": round(pct, 1), "day": day,
                              "avg_late_pct_30d": round(month, 1) if month is not None else None}}
    return out
