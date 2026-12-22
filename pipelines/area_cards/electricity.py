"""Electricity: how clean it is right now on this side of the grid.

The same figure applies to every area on one side of the border, so it's a one-line note for
context, not a card: area pages lead with what's local."""
import json


def build(ctx):
    c = json.loads((ctx.data / "carbon-now" / "live.json").read_text())["regions"]
    try:
        w = json.loads((ctx.data / "wasted-wind" / "live.json").read_text())["regions"]
    except Exception:
        w = {}
    out = {}
    for area in ctx.registry:
        j = area["jurisdiction"]
        r = c.get(j)
        if not r:
            out[area["id"]] = {"missing": "Carbon intensity isn't available right now.", "link": "tiles/carbon-now/"}
            continue
        wind = w.get("northern_ireland" if j == "NI" else "ireland", {})
        side = "Northern Ireland" if j == "NI" else "Ireland"
        pct = r.get("greener_than_pct_of_week")
        head = (f"Cleaner than {pct:.0f}% of the past week in {side}." if pct is not None
                else f"Carbon intensity of electricity in {side} right now.")
        detail = []
        try:
            from datetime import datetime, timezone
            from zoneinfo import ZoneInfo
            t = datetime.strptime(r["latest_time_local"], "%Y-%m-%dT%H:%M").replace(tzinfo=ZoneInfo("Europe/Dublin"))
            if (datetime.now(timezone.utc) - t).total_seconds() > 6 * 3600:
                detail.append(f"EirGrid hasn't published newer figures since {t:%A %H:%M}; these are the latest available.")
        except Exception:
            pass
        if wind.get("wind_share_pct") is not None:
            detail.append(f"Wind is meeting {wind['wind_share_pct']:.0f}% of {side}'s demand.")
        if r.get("greenest_hours"):
            detail.append("Usually cleanest around " + ", ".join(f"{h:02d}:00" for h in sorted(r["greenest_hours"])) + ".")
        line = f"Island context: electricity in {side} is running at {r['gco2_kwh']:.0f} g CO₂ per kWh"
        line += f", cleaner than {pct:.0f}% of the past week." if pct is not None else "."
        if wind.get("wind_share_pct") is not None:
            line += f" Wind is meeting {wind['wind_share_pct']:.0f}% of demand."
        if detail and detail[0].startswith("EirGrid"):
            line += " " + detail[0]
        out[area["id"]] = {"note": True, "headline": line, "severity": "none", "link": "tiles/carbon-now/",
                           "facts": {"side": side, "gco2_kwh": r["gco2_kwh"], "cleaner_than_pct_of_week": pct,
                                     "wind_share_pct": wind.get("wind_share_pct")}}
    return out
