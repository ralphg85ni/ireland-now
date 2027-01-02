"""One line per live tile for the homepage: what's happening right now.

  python pipelines/hub_status.py _site

Writes _site/data/hub/status.json:
  {"generated_utc": …, "tiles": {"<tile id>": {"line": "…", "tone": "none|notable|alert|stale", "at": "HH:MM"}}}

Tone rules, kept deliberately calm (most of the time nothing is notable):
  stale    the source hasn't updated within its normal window; the line says so
  alert    something unusual for the whole tile (an exceptional river; very poor air at 3+ stations; half the trains late;
           15% of EV chargers out of order)
  notable  worth a look (rivers high for the time of year; poor air somewhere; a third of trains late; 8% of chargers out)
  none     everything else
Warnings come straight from the live feed in the browser (assets/hub.js), not from here.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ZoneInfo("Europe/Dublin")
NOW = datetime.fromisoformat(os.environ["HUB_NOW"]) if os.environ.get("HUB_NOW") else datetime.now(timezone.utc)  # HUB_NOW: testing only


def load(*paths):
    for p in paths:
        if p.exists():
            return json.loads(p.read_text())
    raise FileNotFoundError(paths[0])


def hours_since(t):
    return (NOW - t).total_seconds() / 3600


def local(s):
    """'2026-12-21T16:15' in Irish time, or an ISO string with an offset."""
    try:
        t = datetime.fromisoformat(s)
    except ValueError:
        t = datetime.strptime(s, "%d-%b-%Y %H:%M:%S")      # EirGrid's own format
    return t.replace(tzinfo=LOCAL) if t.tzinfo is None else t


def hm(t):
    return t.astimezone(LOCAL).strftime("%H:%M")


def when(t):
    t = t.astimezone(LOCAL)
    return t.strftime("%H:%M") if t.date() == NOW.astimezone(LOCAL).date() else t.strftime("%a %H:%M")


def carbon(site, data):
    d = load(site / "data/carbon-now/live.json", data / "carbon-now/live.json")["regions"]
    ie, ni = d.get("IE"), d.get("NI")
    t = local((ie or ni)["latest_time_local"])
    if hours_since(t) > 6:
        return {"line": f"EirGrid hasn't published new figures since {when(t)}.", "tone": "stale", "at": hm(t)}
    parts = [f"{r['gco2_kwh']:.0f} g in {name}" for name, r in (("Ireland", ie), ("Northern Ireland", ni)) if r]
    line = "CO₂ per kWh: " + ", ".join(parts) + "."
    if ie and ie.get("greener_than_pct_of_week") is not None:
        line += f" Ireland is cleaner than {ie['greener_than_pct_of_week']:.0f}% of the past week."
    return {"line": line, "tone": "none", "at": hm(t)}


def wind(site, data):
    d = load(site / "data/wasted-wind/live.json", data / "wasted-wind/live.json")
    r = d.get("regions", {})
    ie, ni = r.get("ireland", {}), r.get("northern_ireland", {})
    t = local(d["generated_utc"])
    stamp = ie.get("latest_time_local") or ni.get("latest_time_local")
    if stamp:
        t = local(stamp)
    if hours_since(t) > 6:
        return {"line": f"EirGrid hasn't published new figures since {when(t)}.", "tone": "stale", "at": hm(t)}
    if ie.get("wind_share_pct") is None:
        return None
    line = f"Wind is meeting {ie['wind_share_pct']:.0f}% of demand in Ireland"
    line += f" and {ni['wind_share_pct']:.0f}% in Northern Ireland." if ni.get("wind_share_pct") is not None else "."
    return {"line": line, "tone": "none", "at": hm(t)}


def trains(site, data):
    d = load(site / "data/trains-now/summary.json", data / "trains-now/summary.json")
    gen = local(d["generated_local"])
    checks = d.get("today_checks") or []
    c = checks[-1] if checks else None
    if c:
        ct = datetime.strptime(f"{d['service_day']} {c['time']}", "%Y-%m-%d %H:%M").replace(tzinfo=LOCAL)
        if ct < gen.replace(hour=0, minute=0):          # a check after midnight belongs to the next calendar day
            ct = ct.replace(day=gen.day, month=gen.month, year=gen.year)
    if c and hours_since(ct) <= 1.5 and c["running"] >= 10:
        late = c["late_pct"]
        tone = "alert" if late >= 50 else "notable" if late >= 30 else "none"
        return {"line": f"{late:.0f}% of {c['running']} trains running are 5 minutes or more late.", "tone": tone, "at": hm(ct)}
    days = d.get("daily") or []
    if hours_since(gen) > 3:
        return {"line": f"Irish Rail's feed hasn't updated since {when(gen)}.", "tone": "stale", "at": hm(gen)}
    full = [x for x in days if x["ALL"]["trains"] >= 100]
    if full:
        x = full[-1]["ALL"]
        day = datetime.fromisoformat(full[-1]["date"]).strftime("%A")
        return {"line": f"Few trains running now. On {day}, {x['late_pct']:.0f}% of {x['trains']} trains were late at some point.",
                "tone": "none", "at": hm(gen)}
    return None


def air(site, data):
    d = load(site / "data/air-now/live.json", data / "air-now/live.json")
    ss = [s for s in d["stations"] if s.get("fresh") and s.get("band") is not None]
    t = local(d["generated_utc"])
    if not ss or hours_since(t) > 8:
        return {"line": f"Air readings haven't updated since {when(t)}.", "tone": "stale", "at": hm(t)}
    ok = sum(1 for s in ss if s["band"] <= 1)
    worst = max(ss, key=lambda s: s["band"])
    n_worst = sum(1 for s in ss if s["band"] == worst["band"])
    line = f"{ok} of {len(ss)} stations good or fair."
    if worst["band"] >= 2:
        where = worst["name"] if n_worst == 1 else f"{n_worst} stations"
        line += f" Worst: {where}, {worst['band_label'].lower()}."
    # one station very poor on a winter evening (solid fuel) is common: worth a look, not an alert
    tone = "alert" if sum(1 for s in ss if s["band"] >= 4) >= 3 else "notable" if worst["band"] >= 3 else "none"
    return {"line": line, "tone": tone, "at": hm(t)}


def ev(site, data):
    d = load(site / "data/ev-now/live.json", data / "ev-now/live.json")
    t = local(d["updated_utc"].replace("Z", "+00:00"))
    if hours_since(t) > 3:
        return {"line": f"The charger feed hasn't updated since {when(t)}.", "tone": "stale", "at": hm(t)}
    i = d["island"]
    out = i["out"] / i["total"] * 100
    line = f"{i['in_use']:,} of {i['total']:,} public chargers in use; {i['out']:,} out of order ({out:.0f}%)."
    # about 3% out of order is normal; a jump means an operator's network is down
    tone = "alert" if out >= 15 else "notable" if out >= 8 else "none"
    return {"line": line, "tone": tone, "at": hm(t)}


def buses(site, data):
    d = load(site / "data/buses-now/live.json", data / "buses-now/live.json")
    t = local(d["updated_utc"].replace("Z", "+00:00"))
    if hours_since(t) > 3:
        return {"line": f"The NTA's bus feed hasn't updated since {when(t)}.", "tone": "stale", "at": hm(t)}
    a = d["all"]
    canc = f"{a['cancelled_today']:,} trip{'s' if a['cancelled_today'] != 1 else ''} cancelled today."
    if d.get("missing"):
        return {"line": f"{' and '.join(d['missing'])} live data is largely missing. {canc}", "tone": "stale", "at": hm(t)}
    if a["running"] < 30:
        return {"line": f"Few buses running now. {canc}", "tone": "none", "at": hm(t)}
    late = a["late"] / a["running"] * 100
    tone = "alert" if late >= 50 else "notable" if late >= 35 else "none"
    return {"line": f"{late:.0f}% of {a['running']:,} buses running are 5 minutes or more late. {canc}", "tone": tone, "at": hm(t)}


def bikes(site, data):
    d = load(site / "data/bikes-now/live.json", data / "bikes-now/live.json")
    t = min(local(c["updated_utc"].replace("Z", "+00:00")) for c in d["cities"].values())
    if hours_since(t) > 3:
        return {"line": f"A bike feed hasn't updated since {when(t)}.", "tone": "stale", "at": hm(t)}
    parts = []
    for key, name in (("dublin", "Dublin"), ("belfast", "Belfast")):
        c = d["cities"].get(key)
        if c:
            parts.append(f"{name} is closed" if c.get("closed") else
                         f"{c['bikes']:,} bikes in {name} ({c['empty']} station{'' if c['empty'] == 1 else 's'} empty)")
    return {"line": "; ".join(parts) + ".", "tone": "none", "at": hm(t)}


def rivers(site, data):
    d = load(site / "tiles/rivers-now/data.json", data / "rivers-now/data.json")
    gs = [g for g in d["gauges"] if not g.get("stale") and g.get("band") is not None]
    t = health.river_time(d)
    if not gs or hours_since(t) > health.RIVER_HOURS:
        return {"line": f"No current river readings from OPW since {when(t)}.", "tone": "stale", "at": hm(t)}
    t = local(d["updated"])
    high = sum(1 for g in gs if g["band"] >= 3)
    vhigh = sum(1 for g in gs if g["band"] >= 4)
    top = max(g["band"] for g in gs)
    if high:
        line = f"{high} of {len(gs)} gauges high for the time of year" + (f", {vhigh} very high or above." if vhigh else ".")
    else:
        line = f"No gauge is high for the time of year ({len(gs)} reporting)."
    tone = "alert" if top >= 5 else "notable" if vhigh or high >= len(gs) * 0.1 else "none"
    return {"line": line, "tone": tone, "at": hm(t)}


TILES = {"carbon-now": carbon, "wasted-wind": wind, "trains-now": trains, "air-now": air, "rivers": rivers, "ev-now": ev, "buses-now": buses, "bikes-now": bikes}


def main(site: Path):
    data = ROOT / "data"
    out = {}
    for tid, fn in TILES.items():
        try:
            r = fn(site, data)
            if r:
                out[tid] = r
        except Exception as e:                 # one tile failing never blocks the others
            print(f"  {tid}: no status ({type(e).__name__}: {e})")
    dest = site / "data" / "hub" / "status.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"generated_utc": NOW.isoformat(timespec="seconds"), "tiles": out}, ensure_ascii=False, indent=1))
    for k, v in out.items():
        print(f"  {k} [{v['tone']}] {v['line']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
