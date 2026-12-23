"""Storm file, part 2: record each storm as it happens.

  python pipelines/storm_record.py _site

Every refresh while an orange/amber or red warning is in force anywhere on the island (and for six
hours after the last one ends), this takes a snapshot of what the site already measures:
  warnings   counties under orange/amber or red, both sides (the live warnings API)
  rivers     OPW gauges high, very high and exceptional for the time of year, and the highest ones
  wind       wind generation and its share of demand, both sides (EirGrid and SONI)
  trains     the share of Irish Rail trains running five minutes or more late
and keeps each storm's peaks, with when they happened. A storm is named when Met Éireann's warnings
name it; otherwise it's known by its start date until they do.

All storms live in one file, data/storms/as-it-happened.json (restored from the live site each run,
archived with the daily data): {"current": {...} or null, "episodes": [... closed storms ...]}.
Nothing is recorded between storms, so the file stays small. Started 23 December 2026: storms
before that have warnings only (pipelines/storms.py).
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FILE = DATA / "storms" / "as-it-happened.json"
API = "https://api.irelandnow.org/warnings"
STRONG = {"orange", "amber", "red"}
QUIET_HOURS = 6                     # an episode ends six hours after its last strong warning
NAME_RE = re.compile(r"Storm\s+([A-ZÁÉÍÓÚ][a-záéíóú]+)")
BANDS = ["Low", "Normal", "Above normal", "High", "Very high", "Exceptional", "Record level"]


def iso(t):
    return t.astimezone(timezone.utc).isoformat(timespec="minutes")


def load(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def warnings_now():
    req = urllib.request.Request(API, headers={"User-Agent": "irelandnow.org storm recorder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def snapshot(now, w, site: Path):
    """What the site measures right now, in the same terms as its pages."""
    snap = {"t": iso(now)}
    sides = {}
    for side, src in (("IE", "met-eireann"), ("NI", "met-office")):
        ws = [x for x in w["warnings"] if x["source"] == src]
        red = {c for x in ws if x["level"] == "red" for c in x.get("counties", [])}
        strong = {c for x in ws if x["level"] in STRONG for c in x.get("counties", [])}
        sides[side] = {"orange_or_red": len(strong), "red": len(red)}
    snap["warnings"] = sides
    rv = load(site / "tiles" / "rivers-now" / "data.json")
    if rv:
        live = [g for g in rv["gauges"] if not g.get("stale") and g.get("band") is not None]
        top = sorted(live, key=lambda g: (-g["band"], -(g.get("rank") or 0)))[:5]
        snap["rivers"] = {"reporting": len(live), "high": sum(g["band"] >= 3 for g in live),
                          "very_high": sum(g["band"] >= 4 for g in live), "exceptional": sum(g["band"] >= 5 for g in live),
                          "top": [{"name": g["name"], "river": g["river"], "band": BANDS[g["band"]], "level_m": g["v"]}
                                  for g in top if g["band"] >= 3]}
    wd = load(DATA / "wasted-wind" / "live.json")
    if wd:
        r = wd.get("regions", {})
        snap["wind"] = {k: {"mw": r[s].get("wind_mw"), "share_pct": r[s].get("wind_share_pct")}
                        for k, s in (("IE", "ireland"), ("NI", "northern_ireland")) if s in r}
    tr = load(DATA / "trains-now" / "summary.json")
    if tr and tr.get("today_checks"):
        c = tr["today_checks"][-1]
        if c.get("running", 0) >= 10:
            snap["trains"] = {"time": c["time"], "running": c["running"], "late_pct": c["late_pct"]}
    return snap


def peaks(snaps):
    """The worst moment for each measure, with when it was."""
    def best(fn):
        vals = [(fn(s), s["t"]) for s in snaps]
        vals = [(v, t) for v, t in vals if v is not None]
        if not vals:
            return None
        v, t = max(vals, key=lambda x: x[0])
        return {"value": v, "t": t}
    g = lambda *keys: (lambda s: _dig(s, keys))
    out = {
        "ie_orange_or_red": best(g("warnings", "IE", "orange_or_red")),
        "ie_red": best(g("warnings", "IE", "red")),
        "ni_amber_or_red": best(g("warnings", "NI", "orange_or_red")),
        "ni_red": best(g("warnings", "NI", "red")),
        "rivers_high": best(g("rivers", "high")),
        "rivers_very_high": best(g("rivers", "very_high")),
        "wind_ie_mw": best(g("wind", "IE", "mw")),
        "wind_ie_share_pct": best(g("wind", "IE", "share_pct")),
        "wind_ni_share_pct": best(g("wind", "NI", "share_pct")),
        "trains_late_pct": best(g("trains", "late_pct")),
    }
    # the rivers that rose furthest, by band then how unusual
    seen = {}
    for s in snaps:
        for r in (s.get("rivers") or {}).get("top", []):
            k = (r["name"], r["river"])
            if k not in seen or BANDS.index(r["band"]) > BANDS.index(seen[k]["band"]):
                seen[k] = {**r, "t": s["t"]}
    out["top_rivers"] = sorted(seen.values(), key=lambda r: -BANDS.index(r["band"]))[:5]
    return out


def _dig(d, keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def main(site: Path, now=None, w=None):
    now = now or datetime.now(timezone.utc)
    doc = load(FILE, {"about": "", "current": None, "episodes": []})
    doc["about"] = ("Named storms recorded as they happened: a snapshot each refresh while orange/amber or red "
                    "warnings are in force, and each storm's peaks. Built by pipelines/storm_record.py; started 23 December 2026.")
    try:
        w = w or warnings_now()
    except Exception as e:
        print(f"Storm recorder: warnings unavailable ({e}); nothing recorded")
        return 0
    strong = [x for x in w.get("warnings", []) if x["level"] in STRONG]
    cur = doc.get("current")
    if not strong and not cur:
        print("Storm recorder: no orange or red warnings; nothing to record")
        return 0
    if strong and not cur:
        cur = doc["current"] = {"id": now.strftime("%Y-%m-%dT%H"), "name": None, "started": iso(now), "snapshots": []}
        print(f"Storm recorder: started a new episode {cur['id']}")
    names = [m.group(1) for x in w.get("warnings", []) if x["source"] == "met-eireann"
             for m in [NAME_RE.search(x.get("headline") or "")] if m]
    if names and not cur.get("name"):
        cur["name"] = names[0]
        cur["id"] = names[0]
    if strong:
        cur["last_strong"] = iso(now)
    cur["snapshots"].append(snapshot(now, w, site))
    cur["peaks"] = peaks(cur["snapshots"])
    last = datetime.fromisoformat(cur.get("last_strong", cur["started"]))
    if not strong and now - last >= timedelta(hours=QUIET_HOURS):
        cur["ended"] = iso(now)
        doc["episodes"] = [e for e in doc["episodes"] if e["id"] != cur["id"]] + [cur]
        doc["current"] = None
        print(f"Storm recorder: episode {cur['id']} closed after {len(cur['snapshots'])} snapshots")
    else:
        print(f"Storm recorder: {cur['id']}: {len(cur['snapshots'])} snapshots; "
              f"IE orange+ {cur['snapshots'][-1]['warnings']['IE']['orange_or_red']}, "
              f"rivers high {(cur['snapshots'][-1].get('rivers') or {}).get('high')}")
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    dest = site / "data" / "storms" / "as-it-happened.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(FILE.read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT))
