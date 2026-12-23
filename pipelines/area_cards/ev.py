"""EV chargers: the area's public chargers right now, and how often they've been out of order.

Ireland's counties get a card from TII's live feed. Northern Ireland's councils get a one-line
note: its chargers report under UK rules and aren't in the feed."""
import json
import re

PREFIX = re.compile(r"^(ESB ecars|ePower EV Charging|Circle K)\s+", re.I)


def short(name):
    """'ESB ecars Shannon Town Centre, Tullyvarraga, Shannon, Clare' -> 'Shannon Town Centre'."""
    n = PREFIX.sub("", name.split(",")[0]).strip()
    return n or name


def build(ctx):
    d = json.loads((ctx.data / "ev-now" / "live.json").read_text())
    try:
        hist = json.loads((ctx.data / "ev-now" / "summary.json").read_text())["last_30_days"]
    except Exception:
        hist = {}
    isl = d["island"]
    isl_out = isl["out"] / isl["total"] * 100 if isl["total"] else 0
    dead_by_area = {}
    for s in d.get("sites_all_out", []):
        dead_by_area.setdefault(s["area"], []).append(s)
    out = {}
    for area in ctx.registry:
        aid = area["id"]
        if area["jurisdiction"] == "NI":
            out[aid] = {"note": True, "severity": "none", "link": "tiles/ev-now/",
                        "headline": "Northern Ireland's public chargers aren't in the live feed we use, which covers "
                                    "operators reporting in Ireland. Under UK rules each operator publishes its own feed, "
                                    "and there's no single one for Northern Ireland yet.",
                        "facts": {"covered": False}}
            continue
        a = d["areas"].get(aid)
        if not a:
            out[aid] = {"missing": "No public chargers reporting here right now.", "link": "tiles/ev-now/"}
            continue
        n = a["total"]
        out_pct = a["out"] / n * 100
        head = f"{a['free']:,} of {n:,} public chargers free right now"
        head += f"; {a['out']} out of order." if a["out"] else ", none out of order."
        detail = []
        if a["in_use"]:
            detail.append(f"{a['in_use']} in use." + (f" {a['unknown']} not reporting a status." if a["unknown"] else ""))
        dead = dead_by_area.get(aid, [])
        if dead:
            names = ", ".join(f"{short(s['name'])} ({s['chargers']})" for s in dead[:2])
            detail.append(f"Sites with every charger out of order: {names}"
                          + (f" and {len(dead) - 2} more." if len(dead) > 2 else "."))
        if a.get("long_out"):
            detail.append(f"{a['long_out']} out of order for {d['long_out_days']} days or more.")
        h = hist.get(aid)
        ih = hist.get("island")
        if h and h["days"] >= 3 and ih:
            detail.append(f"Over the last {h['days']} days, on average {h['out_pct']:.1f}% were out of order "
                          f"(all of Ireland: {ih['out_pct']:.1f}%).")
        sev = "low" if out_pct >= 10 and a["out"] >= 3 else "none"
        out[aid] = {"headline": head, "severity": sev, "detail": detail, "link": "tiles/ev-now/",
                    "value": f"{out_pct:.0f}%", "unit": "out of order now",
                    "facts": {"chargers": n, "free": a["free"], "in_use": a["in_use"], "out_of_order": a["out"],
                              "out_pct": round(out_pct, 1), "ireland_out_pct": round(isl_out, 1),
                              "sites_all_out": len(dead), "long_out": a.get("long_out", 0),
                              "avg_out_pct_30d": h["out_pct"] if h and h["days"] >= 3 else None}}
    return out
