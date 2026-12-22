"""Air: stations in the area on the European Air Quality Index.

A full card only where the area has its own station; elsewhere a one-line note naming the
nearest, since a reading 30 km away says little about this area's air."""
import json
import math


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def build(ctx):
    d = json.loads((ctx.data / "air-now" / "live.json").read_text())
    stations = [s for s in d["stations"] if s.get("band") is not None and s.get("fresh", True)]
    by_area = {}
    for s in stations:
        a = ctx.area_of(s["lat"], s["lon"])
        if a:
            by_area.setdefault(a, []).append(s)
    out = {}
    for area in ctx.registry:
        aid = area["id"]
        ss = by_area.get(aid, [])
        if ss:
            worst = max(ss, key=lambda s: s["band"])
            ok = sum(1 for s in ss if s["band"] <= 1)
            head = (f"Air is good or fair at all {len(ss)} station{'s' if len(ss) != 1 else ''}." if ok == len(ss)
                    else f"{len(ss) - ok} of {len(ss)} station{'s' if len(ss) != 1 else ''} read moderate or worse.")
            detail = [f"Worst reading: {worst['name']}, {worst['band_label'].lower()}"
                      + (f" (driven by {worst['driver']})." if worst.get("driver") else ".")]
            facts = {"stations": len(ss), "good_or_fair": ok, "worst_station": worst["name"], "worst_band": worst["band_label"]}
        else:
            cx = ((area["bbox"][1] + area["bbox"][3]) / 2, (area["bbox"][0] + area["bbox"][2]) / 2)
            near = min(stations, key=lambda s: km(cx, (s["lat"], s["lon"])), default=None)
            if not near:
                out[aid] = {"missing": "No air quality readings available right now.", "link": "tiles/air-now/"}
                continue
            dist = km(cx, (near["lat"], near["lon"]))
            out[aid] = {"note": True, "severity": "none", "link": "tiles/air-now/",
                        "headline": f"No air monitoring station in {area['name']}. The nearest, {near['name']} "
                                    f"(about {dist:.0f} km away), reads {near['band_label'].lower()}.",
                        "facts": {"stations": 0, "nearest_station": near["name"], "nearest_km": round(dist),
                                  "nearest_band": near["band_label"]}}
            continue
        sev = "high" if worst["band"] >= 3 else "low" if worst["band"] == 2 else "none"
        out[aid] = {"headline": head, "severity": sev, "detail": detail, "link": "tiles/air-now/",
                    "value": worst["band_label"], "unit": "worst reading", "facts": facts}
    return out
