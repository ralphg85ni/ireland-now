"""Bikes now: how full each docking station is in Dublin and Belfast, and the record of it.

  python pipelines/bikes_now.py

Both schemes publish GBFS, the shared bike feed standard, with no key.
  Dublin   dublinbikes (JCDecaux), GBFS 3.0, French Open Licence (CC BY 4.0 on data.gov.ie)
  Belfast  Beryl, GBFS 2.2, CDLA Permissive 2.0

Writes:
  data/bikes-now/live.json                     the latest reading for each city, station by station
  data/bikes-now/summary.json                  last 48 hours, and what the record shows over 30 days
  data/bikes-now/history/snapshots-YYYY-MM.csv one row per city per run
  data/bikes-now/history/days-YYYY-MM.csv      one row per station per day (running sums)
  data/bikes-now/history/hours-YYYY-MM.csv     one row per station per hour, weekdays and weekends apart

A station counts only while it is installed and renting. Empty means no bike to take, full means
no space to leave one. A feed older than MAX_AGE is not logged. A fresh feed with no station
renting means the scheme is shut: noted as closed, not logged. Standard library only.
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "bikes-now"
HIST = OUT / "history"
UA = {"User-Agent": "irelandnow.org bike share log (hello@irelandnow.org)"}
TZ = ZoneInfo("Europe/Dublin")   # Belfast keeps the same clock
MAX_AGE = timedelta(minutes=30)
CITIES = {
    "dublin": "https://api.cyclocity.fr/contracts/dublin/gbfs/v3/",
    "belfast": "https://beryl-gbfs-production.web.app/v2_2/Belfast/",
}
SUMS = ["runs", "bikes_sum", "empty_runs", "full_runs"]
SNAP_COLS = ["time_utc", "city", "stations", "bikes", "ebikes", "spaces", "empty", "full"]


def fetch(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read())


def when(v) -> datetime:
    """GBFS 2 sends Unix seconds, GBFS 3 sends ISO text."""
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v, timezone.utc)
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat(timespec="minutes").replace("+00:00", "Z")


def name_of(v) -> str:
    """Plain text in GBFS 2, a list of {text, language} in GBFS 3."""
    return (v[0]["text"] if isinstance(v, list) and v else v or "").strip()


def read_city(info, status, types, now) -> list[dict]:
    age = now - when(status["last_updated"])
    if age > MAX_AGE:
        raise ValueError(f"feed is {int(age.total_seconds() // 60)} minutes old")
    meta = {s["station_id"]: s for s in info["data"]["stations"]}
    electric = {v["vehicle_type_id"] for v in types["data"]["vehicle_types"]
                if v.get("propulsion_type") != "human" and v.get("form_factor") == "bicycle"}
    out = []
    for s in status["data"]["stations"]:
        if not (s.get("is_installed") and s.get("is_renting")):
            continue
        m = meta.get(s["station_id"], {})
        out.append({"station": s["station_id"], "name": name_of(m.get("name")), "lat": m.get("lat"), "lon": m.get("lon"),
                    "bikes": int(s.get("num_vehicles_available", s.get("num_bikes_available", 0))),
                    "ebikes": sum(int(v["count"]) for v in s.get("vehicle_types_available") or []
                                  if v["vehicle_type_id"] in electric),
                    "spaces": int(s.get("num_docks_available", 0))})
    if not status["data"]["stations"]:
        raise ValueError("feed lists no stations")
    return out


def totals(stations) -> dict:
    return {"stations": len(stations), "bikes": sum(s["bikes"] for s in stations),
            "ebikes": sum(s["ebikes"] for s in stations), "spaces": sum(s["spaces"] for s in stations),
            "empty": sum(s["bikes"] == 0 for s in stations), "full": sum(s["spaces"] == 0 for s in stations)}


def read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_rows(path: Path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(rows)


def add_sums(path: Path, keys: list[str], new: list[tuple[dict, dict]], now):
    """new: (key columns, station reading). Adds each reading to its row, once per 10 minutes."""
    rows = {tuple(r[k] for k in keys): r for r in read_rows(path)}
    for key, s in new:
        k = tuple(str(key[c]) for c in keys)
        r = rows.get(k)
        if r and now - when(r["last_utc"]) < timedelta(minutes=10):
            continue
        r = r or {**key, **dict.fromkeys(SUMS, 0)}
        r["name"] = s["name"]
        for col, n in zip(SUMS, (1, s["bikes"], s["bikes"] == 0, s["spaces"] == 0)):
            r[col] = int(r[col]) + int(n)
        r["last_utc"] = iso(now)
        rows[k] = r
    write_rows(path, keys + ["name"] + SUMS + ["last_utc"], [rows[k] for k in sorted(rows)])


def record(cities: dict[str, list[dict]], now: datetime):
    local = now.astimezone(TZ)
    day, month = local.date().isoformat(), local.strftime("%Y-%m")
    daytype = "weekend" if local.weekday() >= 5 else "weekday"

    snaps = HIST / f"snapshots-{month}.csv"
    rows = read_rows(snaps)
    for city, stations in cities.items():
        last = next((r for r in reversed(rows) if r["city"] == city), None)
        if last and now - when(last["time_utc"]) < timedelta(minutes=10):
            continue
        rows.append({"time_utc": iso(now), "city": city, **totals(stations)})
    write_rows(snaps, SNAP_COLS, rows)

    add_sums(HIST / f"days-{month}.csv", ["date", "city", "station"],
             [({"date": day, "city": c, "station": s["station"]}, s) for c, ss in cities.items() for s in ss], now)
    add_sums(HIST / f"hours-{month}.csv", ["daytype", "hour", "city", "station"],
             [({"daytype": daytype, "hour": f"{local.hour:02d}", "city": c, "station": s["station"]}, s)
              for c, ss in cities.items() for s in ss], now)


def history(pattern: str) -> list[dict]:
    rows = []
    for p in sorted(HIST.glob(pattern))[-2:]:
        rows += read_rows(p)
    return rows


def build_summary(now: datetime) -> dict:
    cut = now - timedelta(hours=48)
    recent = [[r["time_utc"], r["city"], int(r["stations"]), int(r["bikes"]), int(r["empty"]), int(r["full"])]
              for r in history("snapshots-*.csv") if when(r["time_utc"]) >= cut]
    first = (now.astimezone(TZ).date() - timedelta(days=29)).isoformat()
    days = [r for r in history("days-*.csv") if r["date"] >= first]
    cities = {}
    for city in CITIES:
        mine = [r for r in days if r["city"] == city]
        stations = {}
        for r in mine:
            s = stations.setdefault(r["station"], {"name": r["name"]} | dict.fromkeys(SUMS, 0))
            for c in SUMS:
                s[c] += int(r[c])
        share = lambda s, c: round(s[c] / s["runs"] * 100, 1)
        ranked = [{"name": s["name"], "empty_pct": share(s, "empty_runs"), "full_pct": share(s, "full_runs")}
                  for s in stations.values() if s["runs"]]
        cities[city] = {"days": len({r["date"] for r in mine}),
                        "most_empty": sorted(ranked, key=lambda s: -s["empty_pct"])[:8],
                        "most_full": sorted(ranked, key=lambda s: -s["full_pct"])[:8]}
    # share of station checks that found a station empty or full, by hour of the day
    hours = {}
    for p in sorted(HIST.glob("hours-*.csv"))[-2:]:
        for r in read_rows(p):
            h = hours.setdefault((r["city"], r["daytype"], int(r["hour"])), [0, 0, 0])
            h[0] += int(r["runs"])
            h[1] += int(r["empty_runs"])
            h[2] += int(r["full_runs"])
    return {"generated_utc": iso(now), "recent_fields": ["time_utc", "city", "stations", "bikes", "empty", "full"],
            "recent": recent, "cities": cities,
            "hours": [[c, d, h, round(e / n * 100, 1), round(f / n * 100, 1)]
                      for (c, d, h), (n, e, f) in sorted(hours.items()) if n]}


def main() -> int:
    now = datetime.now(timezone.utc)
    got = {}
    for city, base in CITIES.items():
        try:
            got[city] = read_city(*(fetch(f"{base}{n}.json") for n in ("station_information", "station_status",
                                                                       "vehicle_types")), now)
        except Exception as e:
            print(f"::warning::{city} bikes not logged this run: {e}")
    if not got:
        return 1
    record({c: s for c, s in got.items() if s}, now)
    try:
        cities = json.loads((OUT / "live.json").read_text())["cities"]     # a city that failed keeps its last reading
    except Exception:
        cities = {}
    for c, s in got.items():
        cities[c] = totals(s) | {"updated_utc": iso(now), "closed": not s, "station_list": s}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "live.json").write_text(json.dumps({"updated_utc": iso(now), "cities": cities}, ensure_ascii=False,
                                              separators=(",", ":")))
    (OUT / "summary.json").write_text(json.dumps(build_summary(now), ensure_ascii=False, separators=(",", ":")))
    for c, s in got.items():
        t = totals(s)
        print(f"{c}: {t['bikes']} bikes ({t['ebikes']} electric) at {t['stations']} stations, "
              f"{t['empty']} empty, {t['full']} full" if s else f"{c}: closed (no station renting)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
