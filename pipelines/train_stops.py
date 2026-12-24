"""Train stops: how late trains were at each station, for the area pages.

The current-trains feed says where a train is, not where it calls, so this follows each train
seen today through Irish Rail's train movements (every stop, scheduled and actual times):

  data/trains-now/stations.json                  station -> name and county or council (weekly)
  data/trains-now/stops-today.json               working store: today's trains and their stops
  data/trains-now/history/stations-YYYY-MM.csv   one row per station per day

A stop counts once the train has actually called: departure at its first station, arrival at the
rest. Late means 5 minutes or more, as on the Trains now page. A train is followed until it
reaches its destination. One that starts and finishes between two runs, and has left the feed,
is missed. Irish Rail provides the data "as is". Standard library only.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipelines"))
from areas import Ctx  # noqa: E402
from trains_now import MAX_PLAUSIBLE_LATE, ON_TIME_MINS, TZ, VERY_LATE_MINS, fetch_xml, records, service_day  # noqa: E402

BASE = "http://api.irishrail.ie/realtime/realtime.asmx/"
OUT = ROOT / "data" / "trains-now"
HIST = OUT / "history"
AREAS = ROOT / "data" / "areas"
FIELDS = ["date", "area", "station", "stops", "late", "very_late"]
STOP_TYPES = {"O", "S", "D"}          # T is a timing point the train passes
BUDGET_S = 120                        # most time one run spends on movements
GIVE_UP_H = 3                         # stop following a train this long after it was due to finish


def place_stations(rows: list[dict], ctx: Ctx) -> dict:
    out = {}
    for r in rows:
        code = (r.get("StationCode") or r.get("StaionCode") or "").strip()
        try:
            lat, lon = float(r["StationLatitude"]), float(r["StationLongitude"])
        except (KeyError, ValueError):
            continue
        area = ctx.area_of(lat, lon) if lat and lon else None
        if code and area:
            out[code] = [r.get("StationDesc", code).strip(), area]
    return out


def clock(value: str) -> int | None:
    """Seconds after midnight, or None. Irish Rail uses 00:00:00 for 'no time'."""
    try:
        h, m, s = (int(x) for x in value.strip().split(":"))
    except (ValueError, AttributeError):
        return None
    return (h * 3600 + m * 60 + s) or None


def parse_stops(rows: list[dict]) -> tuple[dict, bool]:
    """{station code: whole minutes late} for stops made so far, and whether the train has finished."""
    stops, finished = {}, False
    for r in rows:
        kind = r.get("LocationType", "")
        if kind not in STOP_TYPES:
            continue
        which = "Departure" if kind == "O" else "Arrival"
        actual, due = clock(r.get(which, "")), clock(r.get("Scheduled" + which, ""))
        if actual is None or due is None:
            continue
        late = ((actual - due + 43200) % 86400 - 43200) // 60     # works across midnight
        if abs(late) > MAX_PLAUSIBLE_LATE:
            continue
        stops[r.get("LocationCode", "").strip()] = late
        finished = finished or kind == "D"
    return stops, finished


def due_to_finish(rows: list[dict], now: datetime) -> str | None:
    """When the train is due at its destination, as a local time."""
    for r in rows:
        if r.get("LocationType") == "D":
            sec = clock(r.get("ScheduledArrival", ""))
            if sec is not None:
                t = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(seconds=sec)
                if t - now > timedelta(hours=12):
                    t -= timedelta(days=1)
                elif now - t > timedelta(hours=12):
                    t += timedelta(days=1)
                return t.isoformat(timespec="minutes")
    return None


def track(store: dict, current: list[dict], now: datetime) -> dict:
    """Add trains seen running or just finished to today's store."""
    day = service_day(now)
    if store.get("date") != day:
        store = {"date": day, "trains": {}}
    for r in current:
        code, date = r.get("TrainCode", "").strip(), r.get("TrainDate", "").strip()
        if code and date and r.get("TrainStatus") in ("R", "T"):
            store["trains"].setdefault(f"{code}|{date}", {"done": False, "stops": {}, "seen": ""})
    return store


def station_rows(day: str, store: dict, stations: dict) -> list[dict]:
    totals: dict[str, list] = {}
    for t in store["trains"].values():
        for code, late in t["stops"].items():
            if code in stations:
                s = totals.setdefault(code, [0, 0, 0])
                s[0] += 1
                s[1] += late >= ON_TIME_MINS
                s[2] += late >= VERY_LATE_MINS
    return [{"date": day, "area": stations[c][1], "station": stations[c][0],
             "stops": n, "late": late, "very_late": very} for c, (n, late, very) in sorted(totals.items())]


def write_history(day: str, rows: list[dict]) -> None:
    if not rows:
        return
    path = HIST / f"stations-{day[:7]}.csv"
    old = []
    if path.exists():
        with path.open(newline="") as f:
            old = [r for r in csv.DictReader(f) if r["date"] != day]
    HIST.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(old + rows)


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def dump(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def main() -> int:
    now = datetime.now(TZ)
    OUT.mkdir(parents=True, exist_ok=True)
    saved = load(OUT / "stations.json")
    if not saved.get("stations") or saved.get("built", "") < (now - timedelta(days=7)).strftime("%Y-%m-%d"):
        reg = json.loads((AREAS / "registry.json").read_text())["areas"]
        ctx = Ctx(reg, json.loads((AREAS / "shapes.json").read_text()), ROOT, ROOT / "data")
        rows = records(fetch_xml(BASE + "getAllStationsXML"))
        placed = place_stations(rows, ctx)
        print(f"Stations: {len(rows)} listed, {len(placed)} placed in an area")
        if len(placed) < 100:
            raise RuntimeError("station list looks wrong; keeping the old one")
        saved = {"built": now.strftime("%Y-%m-%d"), "stations": placed}
        dump(OUT / "stations.json", saved)

    store = track(load(OUT / "stops-today.json"), records(fetch_xml(BASE + "getCurrentTrainsXML")), now)
    todo = sorted((k for k, t in store["trains"].items() if not t["done"]), key=lambda k: store["trains"][k]["seen"])
    deadline = time.monotonic() + BUDGET_S

    def one(key: str):
        if time.monotonic() > deadline:
            return key, None
        code, date = key.split("|")
        try:
            url = BASE + "getTrainMovementsXML?" + urlencode({"TrainId": code, "TrainDate": date})
            return key, records(fetch_xml(url))
        except Exception:
            return key, None

    fetched = failed = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for key, rows in pool.map(one, todo):
            if rows is None:
                failed += 1
                continue
            fetched += 1
            t = store["trains"][key]
            stops, finished = parse_stops(rows)
            t["stops"].update(stops)
            t["seen"] = now.isoformat(timespec="minutes")
            t["due"] = due_to_finish(rows, now) or t.get("due")
            overdue = t["due"] and now - datetime.fromisoformat(t["due"]) > timedelta(hours=GIVE_UP_H)
            t["done"] = bool(finished or overdue)
    dump(OUT / "stops-today.json", store)
    rows = station_rows(store["date"], store, saved["stations"])
    write_history(store["date"], rows)
    print(f"Train stops: {len(store['trains'])} trains followed, {fetched} fetched, {failed} not fetched; "
          f"{sum(r['stops'] for r in rows)} stops at {len(rows)} stations, {sum(r['late'] for r in rows)} late")
    if todo and not fetched:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
