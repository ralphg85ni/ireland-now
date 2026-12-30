"""Buses: how late the buses in the area are right now, and trips cancelled today on its routes.

Ireland's counties get a card from the NTA's live feed (Dublin Bus, Go-Ahead Ireland, Bus Éireann).
Northern Ireland's councils get a note until Translink's live data is added."""
import json


def build(ctx):
    p = ctx.data / "buses-now" / "live.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text())
    try:
        hist = json.loads((ctx.data / "buses-now" / "summary.json").read_text())["last_30_days"]
    except Exception:
        hist = {}
    out = {}
    missing = " and ".join(d.get("missing") or [])
    for area in ctx.registry:
        aid = area["id"]
        gap = f"{missing} live data is largely missing right now" if aid in (d.get("areas_missing") or []) else ""
        if area["jurisdiction"] == "NI":
            a = d["areas"].get(aid) or {}
            extra = ""
            if a.get("running"):
                n = a["running"]
                extra = (f" Right now {n} Bus Éireann bus{'es' if n != 1 else ''} on cross-border routes "
                         f"{'are' if n != 1 else 'is'} here, {a['late']} running 5 minutes or more late.")
            out[aid] = {"note": True, "severity": "none", "link": "tiles/buses-now/",
                        "headline": "Translink's buses aren't included yet: we're waiting for access to its live data." + extra,
                        "facts": {"covered": False, "cross_border_running": a.get("running", 0),
                                  "cross_border_late": a.get("late", 0)}}
            continue
        a = d["areas"].get(aid)
        if gap and not (a and a["running"]):
            out[aid] = {"note": True, "severity": "none", "link": "tiles/buses-now/",
                        "headline": f"{gap}, so we can't say how buses in {area['name']} are running.",
                        "facts": {"data_missing": True}}
            continue
        if not a or (not a["running"] and not a["cancelled_today"]):
            out[aid] = {"note": True, "severity": "none", "link": "tiles/buses-now/",
                        "headline": f"No tracked buses running in {area['name']} right now.", "facts": {"running": 0}}
            continue
        n = a["running"]
        detail = []
        if n:
            late = a["late"] / n * 100
            head = f"{late:.0f}% of {n} bus{'es' if n != 1 else ''} running here are 5 minutes or more late."
            if a["very_late"]:
                detail.append(f"{a['very_late']} running 10 minutes or more late.")
            if a["early"]:
                detail.append(f"{a['early']} running 2 minutes or more early.")
        else:
            late = None
            head = "No tracked buses running here right now."
        c = a["cancelled_today"]
        detail.append(f"{c} trip{'s' if c != 1 else ''} cancelled today on routes serving {area['name']}." if c
                      else f"No trips cancelled today on routes serving {area['name']}.")
        if gap:
            detail.insert(0, f"{gap}, so this doesn't include all buses.")
        h = hist.get(f"area:{aid}")
        if h and h["days"] >= 3 and h["late_pct"] is not None:
            detail.append(f"Over the last {h['days']} days, {h['late_pct']:.0f}% of buses checked were late, "
                          f"and {h['cancelled']} trips were cancelled.")
        sev = "low" if late is not None and late >= 35 and n >= 10 else "none"
        out[aid] = {"headline": head, "severity": sev, "detail": detail, "link": "tiles/buses-now/",
                    "value": f"{late:.0f}%" if late is not None else "–", "unit": "late now",
                    "facts": {"running": n, "late": a["late"], "very_late": a["very_late"], "early": a["early"],
                              "late_pct": round(late, 1) if late is not None else None, "cancelled_today": c,
                              "avg_late_pct_30d": h["late_pct"] if h and h["days"] >= 3 else None}}
    return out
