"""EV chargers now: every public charger in Ireland, and whether it's free, in use or out of order.

  python pipelines/ev_now.py

Source: Transport Infrastructure Ireland's Data Exchange Platform (DXP), which every public charge
point operator in Ireland reports to under the EU's Alternative Fuels Infrastructure Regulation
(AFIR). Open, no key, CC BY 4.0. Operators must send a status change within a minute.
  https://dxp.tii.ie/ocpi/dynamic   status of every charger (EVSE), ~0.7 MB, fetched every run
  https://dxp.tii.ie/ocpi/static    sites, chargers and power, ~3.5 MB, fetched once a day

Writes:
  data/ev-now/sites.json                       site list from the static feed, with each site's area
  data/ev-now/out-since.json                   when we first saw each charger out of order (our own record)
  data/ev-now/map.json                         every site now, for the page's map
  data/ev-now/live.json                        right now: island, by area, by operator, long out of order
  data/ev-now/history/snapshots-YYYY-MM.csv    one national row per run
  data/ev-now/history/areas-YYYY-MM.csv        one row per area per day (running sums, updated each run)
  data/ev-now/summary.json                     last 48 hours of runs, and the last 30 days by area

A charger counts once per EVSE (one parking bay's worth of plug). Its status:
  free          AVAILABLE
  in use        CHARGING, or BLOCKED (a car parked in the bay)
  out of order  OUTOFORDER or INOPERATIVE
  unknown       UNKNOWN (the operator can't currently see it)
REMOVED and PLANNED chargers are left out. Standard library only.
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipelines"))
from areas import Ctx  # noqa: E402

OUT = ROOT / "data" / "ev-now"
HIST = OUT / "history"
AREAS = ROOT / "data" / "areas"
BASE = "https://dxp.tii.ie/ocpi/"
UA = {"User-Agent": "irelandnow.org EV chargers page (hello@irelandnow.org)"}
TZ = ZoneInfo("Europe/Dublin")
FAST_KW = 50
LONG_OUT_DAYS = 7
GROUP = {"AVAILABLE": "free", "CHARGING": "in_use", "BLOCKED": "in_use", "OUTOFORDER": "out", "INOPERATIVE": "out",
         "UNKNOWN": "unknown"}
KEYS = ("free", "in_use", "out", "unknown")
NOW = datetime.now(timezone.utc)


def fetch(name: str):
    req = urllib.request.Request(BASE + name, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat(timespec="minutes").replace("+00:00", "Z")


def parse_t(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def sites_due() -> bool:
    try:
        d = json.loads((OUT / "sites.json").read_text())
        return NOW - parse_t(d["built_utc"]) > timedelta(hours=20)
    except Exception:
        return True


def build_sites(static) -> dict:
    reg = json.loads((AREAS / "registry.json").read_text())["areas"]
    ctx = Ctx(reg, json.loads((AREAS / "shapes.json").read_text()), ROOT, ROOT / "data")
    locs, evses, unplaced = {}, {}, 0
    for c in static["cpo"]:
        op = c.get("trading_name") or c.get("legal_entity_name") or c["idro_id"]
        for l in c.get("locations") or []:
            try:
                lat, lon = float(l["coordinates"]["latitude"]), float(l["coordinates"]["longitude"])
            except Exception:
                lat = lon = None
            area = ctx.area_of(lat, lon) if lat is not None else None
            unplaced += area is None
            name = (l.get("name") or l.get("address") or "").strip()
            locs[l["id"]] = [name, (l.get("city") or "").strip(), lat, lon, op, area]
            for e in l.get("evses") or []:
                kw = max([(cn.get("max_electric_power") or 0) for cn in e.get("connectors") or []] or [0]) / 1000
                evses[f"{c['idro_id']}|{e['uid']}"] = [l["id"], round(kw)]
    return {"built_utc": iso(NOW), "source": BASE + "static", "unplaced_sites": unplaced,
            "fields": {"locations": ["name", "town", "lat", "lon", "operator", "area"],
                       "evses": ["location", "max_kw"]},
            "locations": locs, "evses": evses}


def blank():
    return dict.fromkeys(KEYS, 0) | {"total": 0, "long_out": 0}


def summarise(dynamic, sites, seen_out: dict) -> tuple[dict, dict]:
    """seen_out: charger -> when we first saw it out of order (our own record; the feed's own
    timestamps move whenever an operator re-sends its data, so they can't say how long it's been).
    A charger leaves the record once it's free or in use again; an 'unknown' spell doesn't reset it."""
    locs, evs = sites["locations"], sites["evses"]
    island, fast = blank(), blank()
    by_area = defaultdict(blank)
    by_op = defaultdict(blank)
    site_state = defaultdict(lambda: {"n": 0, "out": 0, "since": None, "free": 0, "in_use": 0, "unknown": 0})
    unmatched, newest = 0, None
    statuses = Counter()
    keep = {}
    for c in dynamic["cpo"]:
        for l in c.get("locations") or []:
            for e in l.get("evses") or []:
                st = e.get("status")
                statuses[st] += 1
                g = GROUP.get(st)
                if g is None:
                    continue                                # REMOVED, PLANNED
                key = f"{c['idro_id']}|{e['uid']}"
                meta = evs.get(key)
                loc = locs.get(meta[0]) if meta else None
                if not loc:
                    unmatched += 1
                    continue
                area, op = loc[5], loc[4]
                t = parse_t(e.get("last_updated") or "")
                if t and (newest is None or t > newest):
                    newest = t
                buckets = (island, by_op[op]) + ((by_area[area],) if area else ())
                for b in buckets:
                    b[g] += 1
                    b["total"] += 1
                if meta[1] >= FAST_KW:
                    fast[g] += 1
                    fast["total"] += 1
                s = site_state[meta[0]]
                s["n"] += 1
                if g != "out":
                    s[g] += 1
                if g == "unknown" and key in seen_out:
                    keep[key] = seen_out[key]
                if g != "out":
                    continue
                since = seen_out.get(key) or iso(NOW)
                keep[key] = since
                s["out"] += 1
                if NOW - parse_t(since) >= timedelta(days=LONG_OUT_DAYS):
                    for b in buckets:
                        b["long_out"] += 1
                if s["since"] is None or since > s["since"]:
                    s["since"] = since                       # a site is fully down from when its last charger went

    dead = []
    for lid, s in site_state.items():
        if s["n"] and s["out"] == s["n"]:
            name, town, lat, lon, op, area = locs[lid][:6]
            dead.append({"name": name, "town": town, "operator": op, "area": area, "chargers": s["n"],
                         "since_utc": s["since"], "lat": lat, "lon": lon})
    dead.sort(key=lambda x: (x["since_utc"], -x["chargers"]))
    reg = {a["id"]: a for a in json.loads((AREAS / "registry.json").read_text())["areas"]}
    live = {
        "updated_utc": iso(NOW),
        "newest_change_utc": iso(newest) if newest else None,
        "sites_built_utc": sites["built_utc"],
        "island": island,
        "fast": fast,
        "fast_kw": FAST_KW,
        "long_out_days": LONG_OUT_DAYS,
        "areas": {a: by_area[a] | {"name": reg[a]["name"], "jurisdiction": reg[a]["jurisdiction"]}
                  for a in reg if by_area.get(a, {}).get("total")},
        "operators": sorted(({"name": k} | v for k, v in by_op.items()), key=lambda x: -x["total"]),
        "sites_all_out": dead,
        "sites_reporting": sum(1 for s in site_state.values() if s["n"]),
        "unmatched": unmatched,
        "raw_status_counts": dict(statuses),
    }
    sites_now = [[round(locs[lid][2], 5), round(locs[lid][3], 5), s["free"], s["in_use"], s["out"], s["unknown"],
                  locs[lid][0], locs[lid][1], locs[lid][4]]
                 for lid, s in site_state.items() if s["n"] and locs[lid][2] is not None]
    live["_map"] = {"updated_utc": iso(NOW), "fields": ["lat", "lon", "free", "in_use", "out", "unknown", "name", "town", "operator"],
                    "sites": sites_now}
    return live, keep


def append_snapshot(live):
    HIST.mkdir(parents=True, exist_ok=True)
    p = HIST / f"snapshots-{NOW:%Y-%m}.csv"
    cols = ["time_utc", "total", "free", "in_use", "out", "unknown", "fast_total", "fast_in_use", "fast_out"]
    rows = list(csv.DictReader(p.open())) if p.exists() else []
    if rows and NOW - parse_t(rows[-1]["time_utc"]) < timedelta(minutes=10):
        return                                              # a re-run moments later: don't double count
    i, f = live["island"], live["fast"]
    rows.append({"time_utc": iso(NOW), "total": i["total"], "free": i["free"], "in_use": i["in_use"], "out": i["out"],
                 "unknown": i["unknown"], "fast_total": f["total"], "fast_in_use": f["in_use"], "fast_out": f["out"]})
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(rows)


def update_days(live):
    """One row per area per Irish-time day, with running sums so the day's averages build up run by run."""
    day = NOW.astimezone(TZ).date().isoformat()
    p = HIST / f"areas-{day[:7]}.csv"
    cols = ["date", "area", "runs", "total_sum", "in_use_sum", "out_sum", "peak_in_use", "last_utc"]
    rows = {(r["date"], r["area"]): r for r in csv.DictReader(p.open())} if p.exists() else {}
    for aid, a in list(live["areas"].items()) + [("island", live["island"])]:
        r = rows.get((day, aid))
        if r and NOW - parse_t(r["last_utc"]) < timedelta(minutes=10):
            continue
        r = r or {"date": day, "area": aid, "runs": 0, "total_sum": 0, "in_use_sum": 0, "out_sum": 0, "peak_in_use": 0}
        r["runs"] = int(r["runs"]) + 1
        r["total_sum"] = int(r["total_sum"]) + a["total"]
        r["in_use_sum"] = int(r["in_use_sum"]) + a["in_use"]
        r["out_sum"] = int(r["out_sum"]) + a["out"]
        r["peak_in_use"] = max(int(r["peak_in_use"]), a["in_use"])
        r["last_utc"] = iso(NOW)
        rows[(day, aid)] = r
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r["date"], r["area"])))


def read_csvs(pattern):
    rows = []
    for p in sorted(HIST.glob(pattern))[-2:]:
        rows += list(csv.DictReader(p.open()))
    return rows


def build_summary():
    cut = NOW - timedelta(hours=48)
    snaps = [r for r in read_csvs("snapshots-*.csv") if parse_t(r["time_utc"]) >= cut]
    recent = [[r["time_utc"]] + [int(r[k]) for k in ("total", "free", "in_use", "out", "unknown")] for r in snaps]
    first = (NOW.astimezone(TZ).date() - timedelta(days=29)).isoformat()
    days = [r for r in read_csvs("areas-*.csv") if r["date"] >= first]
    by = defaultdict(list)
    for r in days:
        runs, tot = int(r["runs"]), int(r["total_sum"])
        if not runs or not tot:
            continue
        by[r["area"]].append({"date": r["date"], "runs": runs,
                              "out_pct": round(int(r["out_sum"]) / tot * 100, 1),
                              "in_use_pct": round(int(r["in_use_sum"]) / tot * 100, 1),
                              "peak_in_use": int(r["peak_in_use"]), "avg_total": round(tot / runs)})
    areas = {}
    for aid, ds in by.items():
        ds.sort(key=lambda x: x["date"])
        runs = sum(d["runs"] for d in ds)
        areas[aid] = {"days": len(ds), "first_day": ds[0]["date"],
                      "out_pct": round(sum(d["out_pct"] * d["runs"] for d in ds) / runs, 1),
                      "in_use_pct": round(sum(d["in_use_pct"] * d["runs"] for d in ds) / runs, 1),
                      "peak_in_use": max(d["peak_in_use"] for d in ds)}
    return {"generated_utc": iso(NOW), "recent_fields": ["time_utc", "total", "free", "in_use", "out", "unknown"],
            "recent": recent, "daily_island": by.get("island", []), "last_30_days": areas}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if sites_due():
        try:
            sites = build_sites(fetch("static"))
            (OUT / "sites.json").write_text(json.dumps(sites, ensure_ascii=False, separators=(",", ":")))
            print(f"Site list rebuilt: {len(sites['locations'])} sites, {len(sites['evses'])} chargers, "
                  f"{sites['unplaced_sites']} not placed in an area")
        except Exception as e:
            if not (OUT / "sites.json").exists():
                print(f"::error::EV site list unavailable and no earlier copy: {e}")
                return 1
            print(f"::warning::EV site list not refreshed ({e}); using the earlier copy")
    sites = json.loads((OUT / "sites.json").read_text())
    try:
        seen = json.loads((OUT / "out-since.json").read_text())["chargers"]
        started = json.loads((OUT / "out-since.json").read_text())["started_utc"]
    except Exception:
        seen, started = {}, iso(NOW)
    live, keep = summarise(fetch("dynamic"), sites, seen)
    if live["island"]["total"] == 0:
        print("::error::EV feed returned no chargers; keeping the last good data")
        return 1
    live["out_record_started_utc"] = started
    (OUT / "out-since.json").write_text(json.dumps({"started_utc": started, "chargers": keep}, separators=(",", ":")))
    (OUT / "map.json").write_text(json.dumps(live.pop("_map"), ensure_ascii=False, separators=(",", ":")))
    (OUT / "live.json").write_text(json.dumps(live, ensure_ascii=False, indent=1))
    append_snapshot(live)
    update_days(live)
    (OUT / "summary.json").write_text(json.dumps(build_summary(), ensure_ascii=False, separators=(",", ":")))
    i = live["island"]
    print(f"EV chargers: {i['total']} reporting, {i['free']} free, {i['in_use']} in use, {i['out']} out of order, "
          f"{i['unknown']} unknown; {i['long_out']} out of order over {LONG_OUT_DAYS} days; "
          f"{len(live['sites_all_out'])} sites fully out; {live['unmatched']} not in the site list")
    return 0


if __name__ == "__main__":
    sys.exit(main())
