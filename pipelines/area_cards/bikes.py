"""Bike share: the docking stations in the area, right now (Dublin and Belfast).

Areas with no scheme get no card at all, except the four cities whose TFI Bikes have no open feed."""
import json
from datetime import datetime, timezone

HOURS = 3          # as old as the status page allows
NO_FEED = ("cork", "galway", "limerick", "waterford")


def names(stations):
    got = ", ".join(s["name"].title() for s in stations[:3])
    return got + (f" and {len(stations) - 3} more" if len(stations) > 3 else "")


def build(ctx):
    path = ctx.data / "bikes-now" / "live.json"
    cities = json.loads(path.read_text())["cities"] if path.exists() else {}
    now = datetime.now(timezone.utc)
    by_area, old = {}, set()
    for city in cities.values():
        stale = (now - datetime.fromisoformat(city["updated_utc"].replace("Z", "+00:00"))).total_seconds() > HOURS * 3600
        for s in city.get("station_list", []):
            a = ctx.area_of(s["lat"], s["lon"])
            if a:
                by_area.setdefault(a, []).append(s)
                if stale or city.get("closed"):
                    old.add(a)
    out = {}
    for area in ctx.registry:
        aid = area["id"]
        stations = by_area.get(aid)
        if aid in old:
            out[aid] = {"missing": "No current bike share figures: the scheme is closed or its feed has stopped.",
                        "link": "tiles/bikes-now/"}
        elif stations:
            bikes = sum(s["bikes"] for s in stations)
            empty = [s for s in stations if s["bikes"] == 0]
            full = [s for s in stations if s["spaces"] == 0]
            detail = [f"{sum(s['ebikes'] for s in stations):,} of the bikes are electric."]
            if empty:
                detail.append(f"No bikes at: {names(empty)}.")
            if full:
                detail.append(f"No free space at: {names(full)}.")
            out[aid] = {"headline": f"{bikes:,} bikes at {len(stations)} docking stations right now; "
                                    f"{len(empty)} empty, {len(full)} full.",
                        "value": str(len(empty)), "unit": f"of {len(stations)} stations empty",
                        "severity": "none", "detail": detail, "link": "tiles/bikes-now/",
                        "facts": {"stations": len(stations), "bikes": bikes, "empty": len(empty), "full": len(full)}}
        elif aid in NO_FEED:
            out[aid] = {"note": True, "severity": "none", "link": "tiles/data-gaps/", "facts": {"covered": False},
                        "headline": "TFI Bikes here has no open live feed that we can use."}
        else:
            out[aid] = {"skip": True}
    return out
