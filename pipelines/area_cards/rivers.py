"""Rivers: OPW gauges in the area against their own history (Ireland only)."""
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import health

BANDS = ["low", "normal", "above normal", "high", "very high", "exceptional", "record"]


def build(ctx):
    path = ctx.site / "tiles" / "rivers-now" / "data.json"
    if not path.exists():
        path = ctx.data / "rivers-now" / "data.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    gauges = data.get("gauges", [])
    stopped = None              # when OPW's readings stopped, if they have (same rule as the status page)
    if gauges and data.get("updated"):
        t = health.river_time(data)
        if (datetime.now(timezone.utc) - t).total_seconds() > health.RIVER_HOURS * 3600:
            stopped = t.astimezone(ZoneInfo("Europe/Dublin")).strftime("%a %H:%M")
    by_area = {}
    for g in gauges:
        if g.get("stale") or g.get("band") is None:
            continue
        a = ctx.area_of(g["lat"], g["lon"])
        if a:
            by_area.setdefault(a, []).append(g)
    out = {}
    for area in ctx.registry:
        aid = area["id"]
        if area["jurisdiction"] == "NI":
            out[aid] = {"missing": "Northern Ireland's river levels aren't published as open live data (DfI Rivers).",
                        "link": "tiles/data-gaps/"}
            continue
        if stopped:
            out[aid] = {"missing": f"No current river readings from OPW since {stopped}.", "link": "tiles/rivers-now/"}
            continue
        gs = by_area.get(aid, [])
        if not gs:
            out[aid] = {"missing": "No OPW gauge in this county is reporting right now.", "link": "tiles/rivers-now/"}
            continue
        high = [g for g in gs if g["band"] >= 3]
        rising = [g for g in gs if (g.get("d3") or 0) > 0.05]
        top = max(gs, key=lambda g: (g["band"], g.get("rank") or 0))
        if high:
            head = f"{len(high)} of {len(gs)} gauges are high or above for the time of year."
        else:
            n_above = sum(1 for g in gs if g["band"] == 2)
            head = (f"No gauges are high; {n_above} of {len(gs)} are above normal." if n_above
                    else f"All {len(gs)} gauges are at normal levels or below.")
        detail = [f"Highest relative to its own history: {top['name']} on the {top['river']}, "
                  f"{BANDS[top['band']]} for the time of year."]
        if rising:
            detail.append(f"{len(rising)} gauge{'s are' if len(rising) != 1 else ' is'} rising (more than 5 cm in 3 hours).")
        sev = "high" if any(g["band"] >= 4 for g in gs) else "low" if high else "none"
        out[aid] = {"headline": head, "value": str(len(high)), "unit": f"of {len(gs)} gauges high",
                    "severity": sev, "detail": detail, "link": "tiles/rivers-now/",
                    "facts": {"gauges": len(gs), "high_or_above": len(high), "rising": len(rising),
                              "top_gauge": top["name"], "top_river": top["river"], "top_band": BANDS[top["band"]]}}
    return out
