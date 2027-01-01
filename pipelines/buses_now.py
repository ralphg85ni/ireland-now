"""Buses now: how late Ireland's buses are right now, and how many trips were cancelled today.

  python pipelines/buses_now.py            (needs NTA_API_KEY in the environment)

Sources (National Transport Authority, CC BY 4.0, provided "as is"):
  GTFS-Realtime TripUpdates  https://api.nationaltransport.ie/gtfsr/v2/TripUpdates?format=json
      one call per run (the key allows one a minute); predictions for every tracked trip, and
      cancellations, for Dublin Bus, Go-Ahead Ireland and Bus Éireann
  GTFS timetable             https://www.transportforireland.ie/transitData/Data/GTFS_Realtime.zip
      ~120 MB; read only when its feed_version changes (checked daily from a few KB), to map each
      stop and route to the county or council it serves

Writes:
  data/buses-now/network.json                 routes (operator, number, areas served) and stop areas
  data/buses-now/today.json                   today's cancelled trips so far (reset each service day)
  data/buses-now/live.json                    right now: by operator and area; cancellations today
  data/buses-now/history/snapshots-YYYY-MM.csv   one row per run per operator, and for all
  data/buses-now/history/days-YYYY-MM.csv        one row per day per area and operator (running sums)
  data/buses-now/summary.json                 last 48 hours of runs; last 30 days by area and operator

A bus is "running" when its trip is in the feed, started (scheduled start in the last 4 hours, not
in the future), not cancelled, and its vehicle reported a position in the last 10 minutes. The last
test matters: the feed keeps listing trips after they finish, which until 28 December 2026 put the
count several hundred too high (see COUNT_FIX). A bus still at its first stop whose predicted delay simply equals the
time since it was due to leave (within 3 minutes) hasn't left, or isn't reporting: the feed's delay
grows with the clock for those. They're counted as "not_left", not as running late. Its lateness is the delay at the next stop the feed predicts:
  late          5 minutes or more behind   (very late: 10 or more)
  early         2 minutes or more ahead (buses shouldn't leave early)
  on time       anything between
Where a bus is: the county or council of its reported position (the vehicle feed, fetched earlier in
the run, if under 10 minutes old); otherwise of its next predicted stop. Cancellations count once per trip, against
every area its route serves. Buses only: rail and Luas are left out (trains have their own page).
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import urllib.error
import urllib.request
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipelines"))
from areas import Ctx  # noqa: E402

OUT = ROOT / "data" / "buses-now"
HIST = OUT / "history"
AREAS = ROOT / "data" / "areas"
FEED = "https://api.nationaltransport.ie/gtfsr/v2/TripUpdates?format=json"
VEHICLES = "https://api.nationaltransport.ie/gtfsr/v2/Vehicles?format=json"
# The key allows one call to the live API every 60 seconds, across both feeds. Positions are fetched
# early in the run (--positions) and kept here; delays are fetched later, at least GAP_S after.
POSITIONS = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "nta-vehicles.json"
GAP_S = 62
POS_MAX_AGE_S = 600
GTFS = "https://www.transportforireland.ie/transitData/Data/GTFS_Realtime.zip"
UA = "irelandnow.org buses page (hello@irelandnow.org)"
TZ = ZoneInfo("Europe/Dublin")
LATE, VERY_LATE, EARLY = 300, 600, -120          # seconds
MAX_RUN_H = 4
NOW = datetime.fromisoformat(os.environ["BUS_NOW"]) if os.environ.get("BUS_NOW") else datetime.now(timezone.utc)  # testing only
# Operators as people know them (two agency ids each for Go-Ahead and Bus Éireann)
OPERATOR = {"1": "Dublin Bus", "03C": "Go-Ahead Ireland", "3": "Go-Ahead Ireland", "2": "Bus Éireann", "WFRD": "Bus Éireann"}
# Counts and late shares saved before this counted finished trips too. The 48-hour chart and the
# 30-day view leave them out; cancellations were counted differently and are kept.
COUNT_FIX = "2026-12-28T23:08Z"
# An operator's buses count as missing from the live feed when there are fewer than MISSING_SHARE as
# many as the other operators' combined, while those have at least MISSING_MIN_OTHERS running (so
# not at night, when one operator legitimately runs very little). Once flagged it stays flagged until
# it's back above CLEAR_SHARE, so the flag doesn't drop off overnight during an outage.
# A very thin holiday service can trigger it too, which the wording on the site allows for.
MISSING_SHARE, CLEAR_SHARE, MISSING_MIN_OTHERS = 0.05, 0.10, 200
AREA_SHARE = 0.25           # a county is affected when the operator runs this much of its routes
# Averages leave out this outage's first hours, saved before missing data was detected.
UNFLAGGED_GAP = ("2026-12-30T00:00Z", "2026-12-30T11:00Z")
KEYS = ("running", "on_time", "late", "very_late", "early", "not_left")


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat(timespec="minutes").replace("+00:00", "Z")


def parse_t(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


# ---------- the timetable: stops and routes to areas ----------
class Remote(io.RawIOBase):
    """A zip on a server that supports range requests, read without downloading all of it."""
    def __init__(self, url):
        self.url, self.pos = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA}), timeout=30) as r:
            self.size = int(r.headers["Content-Length"])

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, o, w=0):
        self.pos = o if w == 0 else self.pos + o if w == 1 else self.size + o
        return self.pos

    def readinto(self, b):
        if self.pos >= self.size or not len(b):
            return 0
        end = min(self.pos + len(b), self.size) - 1
        req = urllib.request.Request(self.url, headers={"User-Agent": UA, "Range": f"bytes={self.pos}-{end}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            d = r.read()
        b[:len(d)] = d
        self.pos += len(d)
        return len(d)


def feed_version() -> str:
    z = zipfile.ZipFile(io.BufferedReader(Remote(GTFS), 1 << 16))
    return next(csv.DictReader(io.TextIOWrapper(z.open("feed_info.txt"), "utf-8-sig")))["feed_version"]


def build_network(path_or_url: str | None = None) -> dict:
    src = path_or_url or GTFS
    if src.startswith("http"):
        tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "nta-gtfs.zip"
        req = urllib.request.Request(src, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as r, tmp.open("wb") as fh:
            while chunk := r.read(1 << 20):
                fh.write(chunk)
        src = str(tmp)
    z = zipfile.ZipFile(src)
    rd = lambda f: csv.DictReader(io.TextIOWrapper(z.open(f), "utf-8-sig"))  # noqa: E731
    reg = json.loads((AREAS / "registry.json").read_text())["areas"]
    ctx = Ctx(reg, json.loads((AREAS / "shapes.json").read_text()), ROOT, ROOT / "data")
    version = next(rd("feed_info.txt"))["feed_version"]
    stops = {}
    for s in rd("stops.txt"):
        try:
            stops[s["stop_id"]] = ctx.area_of(float(s["stop_lat"]), float(s["stop_lon"]))
        except (ValueError, KeyError):
            pass
    routes = {r["route_id"]: r for r in rd("routes.txt") if r.get("route_type") == "3" and r["agency_id"] in OPERATOR}
    trip_route = {t["trip_id"]: t["route_id"] for t in rd("trips.txt") if t["route_id"] in routes}
    served = defaultdict(Counter)
    for st in rd("stop_times.txt"):
        rid = trip_route.get(st["trip_id"])
        if rid and stops.get(st["stop_id"]):
            served[rid][st["stop_id"]] = 1
    out_routes = {}
    for rid, r in routes.items():
        c = Counter(stops[s] for s in served.get(rid, {}))
        out_routes[rid] = [OPERATOR[r["agency_id"]], r.get("route_short_name") or "", r.get("route_long_name") or "",
                           [a for a, _ in c.most_common()]]
    return {"built_utc": iso(NOW), "feed_version": version, "source": GTFS,
            "fields": {"routes": ["operator", "number", "name", "areas (most stops first)"]},
            "routes": out_routes, "stops": {k: v for k, v in stops.items() if v}}


def network() -> dict:
    p = OUT / "network.json"
    try:
        net = json.loads(p.read_text())
    except Exception:
        net = None
    if net and NOW - parse_t(net["built_utc"]) < timedelta(hours=20):
        return net
    try:
        if net and feed_version() == net["feed_version"]:
            net["built_utc"] = iso(NOW)                  # checked today, unchanged
        else:
            net = build_network()
            print(f"Timetable rebuilt: version {net['feed_version']}, {len(net['routes'])} bus routes, {len(net['stops'])} stops")
        p.write_text(json.dumps(net, ensure_ascii=False, separators=(",", ":")))
    except Exception as e:
        if not net:
            raise
        print(f"::warning::Couldn't check the NTA timetable ({e}); using the earlier copy")
    return net


# ---------- the timetable's own count, to check ours against ----------
PAST_END_S = 900    # a counted trip this long past its timetabled finish (lateness allowed) looks finished


def seconds(t: str) -> int:
    h, m, s = (int(x) for x in t.split(":"))
    return h * 3600 + m * 60 + s                                  # can pass 24:00


def services_on(rd, z, day) -> set:
    """Service ids that run on one date: the weekly pattern, then that date's exceptions."""
    ymd, out = day.strftime("%Y%m%d"), set()
    if "calendar.txt" in z.namelist():
        for c in rd("calendar.txt"):
            if c["start_date"] <= ymd <= c["end_date"] and c[day.strftime("%A").lower()] == "1":
                out.add(c["service_id"])
    if "calendar_dates.txt" in z.namelist():
        for c in rd("calendar_dates.txt"):
            if c["date"] == ymd:
                out.add(c["service_id"]) if c["exception_type"] == "1" else out.discard(c["service_id"])
    return out


def build_schedule(path: str) -> dict:
    """First and last time of every bus trip running yesterday, today or tomorrow."""
    z = zipfile.ZipFile(path)
    rd = lambda f: csv.DictReader(io.TextIOWrapper(z.open(f), "utf-8-sig"))  # noqa: E731
    today = NOW.astimezone(TZ).date()
    on = {d.strftime("%Y%m%d"): services_on(rd, z, d) for d in (today + timedelta(days=n) for n in (-1, 0, 1))}
    wanted = set().union(*on.values())
    agency = {r["route_id"]: OPERATOR[r["agency_id"]] for r in rd("routes.txt")
              if r.get("route_type") == "3" and r["agency_id"] in OPERATOR}
    trips = {t["trip_id"]: [None, None, agency[t["route_id"]], t["service_id"]]
             for t in rd("trips.txt") if t["route_id"] in agency and t["service_id"] in wanted}
    for st in rd("stop_times.txt"):
        r = trips.get(st["trip_id"])
        if r is None:
            continue
        for v in (st.get("arrival_time"), st.get("departure_time")):
            if v:
                s = seconds(v)
                r[0] = s if r[0] is None else min(r[0], s)
                r[1] = s if r[1] is None else max(r[1], s)
    return {"built_for": today.strftime("%Y%m%d"), "days": {d: sorted(s) for d, s in on.items()},
            "trips": {k: v for k, v in trips.items() if v[0] is not None}}


def schedule() -> dict:
    """Rebuilt once a day. Kept with the published data, not in git."""
    p = OUT / "schedule.json"
    try:
        s = json.loads(p.read_text())
    except Exception:
        s = None
    if s and s["built_for"] == NOW.astimezone(TZ).strftime("%Y%m%d"):
        return s
    tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "nta-gtfs.zip"
    if not tmp.exists():
        with urllib.request.urlopen(urllib.request.Request(GTFS, headers={"User-Agent": UA}), timeout=300) as r, \
                tmp.open("wb") as fh:
            while chunk := r.read(1 << 20):
                fh.write(chunk)
    s = build_schedule(str(tmp))
    p.write_text(json.dumps(s, separators=(",", ":")))
    return s


def moment(ymd: str, secs: int) -> datetime:
    return datetime.strptime(ymd, "%Y%m%d").replace(tzinfo=TZ) + timedelta(seconds=secs)


def timetable_check(sched: dict, counted: list) -> dict:
    """counted: (trip_id, start_date, delay seconds) of each bus counted as running.
    Compares with how many the timetable has on the road now, and finds counted trips already finished."""
    due = Counter()
    for day, services in sched["days"].items():
        on = set(services)
        for start, end, op, service in sched["trips"].values():
            if service in on and moment(day, start) <= NOW < moment(day, end):
                due[op] += 1
    found = past15 = past60 = 0
    for tid, day, delay in counted:
        t = sched["trips"].get(tid)
        if not t or not day:
            continue
        found += 1
        over = (NOW - moment(day, t[1])).total_seconds() - max(delay, 0)
        past15 += over > PAST_END_S
        past60 += over > 3600
    return {"timetabled_now": dict(sorted(due.items())), "timetabled_total": sum(due.values()),
            "counted": len(counted), "found_in_timetable": found, "finished_15min_ago": past15,
            "finished_60min_ago": past60}


# ---------- what the source itself holds, for the log ----------
def operator_of(trip: dict, routes: dict) -> str:
    rid = g(trip, "route_id", "routeId")
    if not rid:
        return "no route id"
    return routes[rid][0] if rid in routes else "not a listed bus route"


def vehicle_counts(feed: dict, routes: dict) -> dict:
    """Vehicles per operator exactly as sent: all, and those naming a trip."""
    out = defaultdict(lambda: [0, 0])
    for e in feed.get("entity") or []:
        trip = g(g(e, "vehicle") or {}, "trip") or {}
        c = out[operator_of(trip, routes)]
        c[0] += 1
        c[1] += bool(g(trip, "trip_id", "tripId"))
    return {k: {"vehicles": a, "with_trip": b} for k, (a, b) in sorted(out.items())}


def trip_counts(feed: dict, routes: dict, positions: dict) -> dict:
    """Trip predictions per operator before any filtering: all, started in the last 4 hours and not
    cancelled (what was counted before the position rule), and of those, with a position."""
    out = defaultdict(lambda: [0, 0, 0])
    for e in feed.get("entity") or []:
        tu = g(e, "trip_update", "tripUpdate")
        if not tu:
            continue
        trip = g(tu, "trip") or {}
        c = out[operator_of(trip, routes)]
        c[0] += 1
        start = service_start(trip)
        rel = g(trip, "schedule_relationship", "scheduleRelationship", default="SCHEDULED")
        if start and timedelta(0) <= NOW - start <= timedelta(hours=MAX_RUN_H) and rel not in ("CANCELED", "CANCELLED", 3):
            c[1] += 1
            c[2] += g(trip, "trip_id", "tripId") in positions
    return {k: {"trips": a, "started": b, "with_position": c} for k, (a, b, c) in sorted(out.items())}


# ---------- the live feed ----------
def fetch_feed(url: str = FEED) -> dict:
    key = os.environ.get("NTA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NTA_API_KEY isn't set (add it as a repository secret); buses skipped")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "x-api-key": key, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def fetch_positions() -> int:
    """Early in the run: every bus's reported position, kept for the main step."""
    import time
    feed = fetch_feed(VEHICLES)
    pos = {}
    for e in feed.get("entity") or []:
        v = g(e, "vehicle") or {}
        trip, p = g(v, "trip") or {}, g(v, "position") or {}
        tid, lat, lon = g(trip, "trip_id", "tripId"), p.get("latitude"), p.get("longitude")
        if tid and lat is not None and lon is not None:
            pos[tid] = [float(lat), float(lon), int(g(v, "timestamp", default=0) or 0)]
    try:
        routes = json.loads((OUT / "network.json").read_text())["routes"]
        print("source check, vehicles:", vehicle_counts(feed, routes))
    except Exception as e:
        print(f"source check skipped ({type(e).__name__})")
    POSITIONS.write_text(json.dumps({"fetched": time.time(), "positions": pos}))
    print(f"bus positions: {len(feed.get('entity') or [])} vehicles, {len(pos)} with a trip and a position")
    return 0


def load_positions() -> dict:
    """Positions fetched earlier this run, if fresh; waits so the next call keeps the 60-second limit."""
    import time
    try:
        d = json.loads(POSITIONS.read_text())
    except Exception:
        return {}
    wait = GAP_S - (time.time() - d["fetched"])
    if wait > 0:
        print(f"waiting {wait:.0f}s to keep to the NTA's one call a minute")
        time.sleep(wait)
    return d["positions"] if time.time() - d["fetched"] < POS_MAX_AGE_S else {}


def g(d: dict, *names, default=None):
    """GTFS-Realtime as JSON comes in snake_case or camelCase depending on the encoder."""
    for n in names:
        if d and n in d:
            return d[n]
    return default


def describe(feed: dict) -> str:
    """One log line about the feed's shape, to spot format changes. No raw data."""
    ents = feed.get("entity") or feed.get("Entity") or []
    tu = [g(e, "trip_update", "tripUpdate") for e in ents]
    tu = [t for t in tu if t]
    trips = [g(t, "trip") or {} for t in tu]
    stus = [s for t in tu for s in (g(t, "stop_time_update", "stopTimeUpdate") or [])[:1]]
    rel = Counter(g(t, "schedule_relationship", "scheduleRelationship", default="SCHEDULED") for t in trips)
    have = lambda xs, *k: sum(1 for x in xs if g(x, *k) is not None)  # noqa: E731
    return (f"feed: {len(ents)} entities, {len(tu)} trip updates; trips with route_id {have(trips, 'route_id', 'routeId')}, "
            f"start_time {have(trips, 'start_time', 'startTime')}; first stop updates with stop_id {have(stus, 'stop_id', 'stopId')}, "
            f"arrival {have(stus, 'arrival')}, departure {have(stus, 'departure')}; relationships {dict(rel)}")


def service_start(trip: dict) -> datetime | None:
    d, t = g(trip, "start_date", "startDate"), g(trip, "start_time", "startTime")
    if not d or not t:
        return None
    h, m, s = (int(x) for x in t.split(":"))
    base = datetime.strptime(d, "%Y%m%d").replace(tzinfo=TZ)
    return base + timedelta(hours=h, minutes=m, seconds=s)       # GTFS times can pass 24:00


def delay_of(stu: dict):
    for k in ("arrival", "departure"):
        ev = stu.get(k) or {}
        if ev.get("delay") is not None:
            return int(ev["delay"])
    return None


def blank():
    return dict.fromkeys(KEYS, 0)


def summarise(feed: dict, net: dict, today: dict, positions: dict | None = None, area_of=None) -> tuple[dict, dict]:
    """positions: trip_id -> [lat, lon, unix time] from the vehicle feed; area_of(lat, lon) -> area id.
    With a recent position (10 minutes), a bus is placed where it is; otherwise at its predicted stop."""
    routes, stops = net["routes"], net["stops"]
    positions = positions or {}
    by_op, by_area, isl = defaultdict(blank), defaultdict(blank), blank()
    by_route = defaultdict(blank)
    unknown_route = no_delay = no_position = 0
    delays, counted = [], []
    diag = Counter()          # what the very late trips look like, for the log only
    day = NOW.astimezone(TZ).date().isoformat()
    if today.get("date") != day:
        today = {"date": day, "cancelled": {}}
    for e in feed.get("entity") or []:
        tu = g(e, "trip_update", "tripUpdate")
        if not tu:
            continue
        trip = g(tu, "trip") or {}
        rid = g(trip, "route_id", "routeId")
        r = routes.get(rid)
        if not r:
            unknown_route += 1                            # rail, Luas, or a route not in the timetable
            continue
        start = service_start(trip)
        rel = g(trip, "schedule_relationship", "scheduleRelationship", default="SCHEDULED")
        if rel in ("CANCELED", "CANCELLED", 3):
            if start and start.date().isoformat() == day:
                tid = g(trip, "trip_id", "tripId") or f"{rid}-{start.isoformat()}"
                today["cancelled"].setdefault(tid, [rid, start.strftime("%H:%M")])
            continue
        if not start or start > NOW or NOW - start > timedelta(hours=MAX_RUN_H):
            continue
        stus = g(tu, "stop_time_update", "stopTimeUpdate") or []
        d = next((x for x in (delay_of(s) for s in stus) if x is not None), None)
        if d is None:
            no_delay += 1
            continue
        first = stus[0]
        area = None
        p = positions.get(g(trip, "trip_id", "tripId"))
        if p and NOW.timestamp() - p[2] >= POS_MAX_AGE_S:
            p = None
        if positions and not p:
            no_position += 1                              # finished, or not reporting
            continue
        if p and area_of:
            area = area_of(p[0], p[1])
            diag["placed_by_position"] += area is not None
        if area is None:
            area = stops.get(g(first, "stop_id", "stopId")) or (r[3][0] if r[3] else None)
            diag["placed_by_stop"] += 1
        seq = g(first, "stop_sequence", "stopSequence")
        age = (NOW - start).total_seconds()
        at_first = seq is not None and int(seq) <= 1
        # A bus still at its first stop whose "delay" is just the time since it was due to leave hasn't
        # left (or isn't reporting): the feed's delay grows with the clock. Not a bus running late.
        if at_first and d >= LATE and abs(age - d) < 180:
            for b in (isl, by_op[r[0]]) + ((by_area[area],) if area else ()):
                b["not_left"] += 1
            diag["not_left"] += 1
            continue
        if positions:
            diag["vehicle_late"] += d >= LATE
            diag["vehicle_delay_zero"] += d == 0
        delays.append(d)
        counted.append((g(trip, "trip_id", "tripId"), g(trip, "start_date", "startDate"), d))
        if at_first:
            diag["running_at_first_stop"] += 1
        if d >= VERY_LATE:
            diag["very_late"] += 1
            diag[f"very_late_{r[0]}"] += 1
            if at_first:
                diag["very_late_at_first_stop"] += 1
            if len(stus) == 1:
                diag["very_late_one_stop_update"] += 1
            if rel not in ("SCHEDULED", 0, None):
                diag[f"very_late_rel_{rel}"] += 1
            diag["very_late_age_over_2h"] += age > 7200
        k = "late" if d >= LATE else "early" if d <= EARLY else "on_time"
        for b in (isl, by_op[r[0]], by_route[rid]) + ((by_area[area],) if area else ()):
            b["running"] += 1
            b[k] += 1
            b["very_late"] += d >= VERY_LATE

    canc_op, canc_area, canc_route = Counter(), Counter(), Counter()
    for tid, (rid, _) in today["cancelled"].items():
        r = routes.get(rid)
        if not r:
            continue
        canc_op[r[0]] += 1
        canc_route[rid] += 1
        for a in r[3]:
            canc_area[a] += 1
    reg = {a["id"]: a for a in json.loads((AREAS / "registry.json").read_text())["areas"]}
    area_ids = set(by_area) | set(canc_area)
    worst_routes = sorted(((rid, b) for rid, b in by_route.items() if b["running"] >= 3),
                          key=lambda x: (-x[1]["late"] / x[1]["running"], -x[1]["running"]))[:10]
    live = {
        "updated_utc": iso(NOW),
        "feed_time_utc": iso(datetime.fromtimestamp(int(feed["header"]["timestamp"]), timezone.utc))
                         if (feed.get("header") or {}).get("timestamp") else None,
        "service_day": day,
        "thresholds_s": {"late": LATE, "very_late": VERY_LATE, "early": EARLY},
        "all": isl | {"cancelled_today": sum(canc_op.values())},
        "operators": {op: by_op[op] | {"cancelled_today": canc_op[op]} for op in sorted(set(OPERATOR.values()))},
        "areas": {a: by_area[a] | {"cancelled_today": canc_area[a], "name": reg[a]["name"], "jurisdiction": reg[a]["jurisdiction"]}
                  for a in sorted(area_ids) if a in reg},
        "routes_most_late": [{"route": routes[rid][1], "name": routes[rid][2], "operator": routes[rid][0]} | b for rid, b in worst_routes],
        "routes_most_cancelled": [{"route": routes[rid][1], "name": routes[rid][2], "operator": routes[rid][0], "cancelled": n}
                                  for rid, n in canc_route.most_common(10)],
        "skipped": {"not_a_bus_route": unknown_route, "no_prediction": no_delay, "no_recent_position": no_position},
        "delay_minutes": ({"median": round(sorted(delays)[len(delays) // 2] / 60, 1),
                           "p90": round(sorted(delays)[int(len(delays) * .9)] / 60, 1)} if delays else None),
        "coverage": "Dublin Bus, Go-Ahead Ireland and Bus Éireann. Not TFI Local Link or private operators. "
                    "Only buses that reported a position in the last 10 minutes are counted.",
    }
    live["_diag"] = dict(diag)
    live["_counted"] = counted
    return live, today


# ---------- missing data ----------
def missing_operators(operators: dict, before: list) -> list:
    out = []
    for op, b in operators.items():
        others = sum(v["running"] for k, v in operators.items() if k != op)
        if op in before:
            if b["running"] < CLEAR_SHARE * others or not others:
                out.append(op)
        elif others >= MISSING_MIN_OTHERS and b["running"] < MISSING_SHARE * others:
            out.append(op)
    return out


def affected_areas(routes: dict, missing: list) -> list:
    total, gone = Counter(), Counter()
    for op, _, _, areas in routes.values():
        for a in areas:
            total[a] += 1
            gone[a] += op in missing
    return sorted(a for a in total if gone[a] >= AREA_SHARE * total[a])


def mark_missing(live: dict, routes: dict, before: list) -> None:
    missing = missing_operators(live["operators"], before)
    areas = affected_areas(routes, missing) if missing else []
    live["missing"], live["areas_missing"] = missing, areas
    for op in missing:
        live["operators"][op]["data_missing"] = True
    reg = {a["id"]: a for a in json.loads((AREAS / "registry.json").read_text())["areas"]}
    for a in areas:
        if a in reg:
            live["areas"].setdefault(a, blank() | {"cancelled_today": 0, "name": reg[a]["name"],
                                                   "jurisdiction": reg[a]["jurisdiction"]})
            live["areas"][a]["data_missing"] = True


def complete(name: str, live: dict) -> bool:
    """Whether a history group's numbers are whole: not the island, an operator or a county with a gap."""
    missing = live.get("missing") or []
    if not missing:
        return True
    if name.startswith("area:"):
        return name[5:] not in live["areas_missing"]
    return name != "all" and name.removeprefix("op:") not in missing


def in_gap(t: str, group: str) -> bool:
    return UNFLAGGED_GAP[0] <= t < UNFLAGGED_GAP[1] and group not in ("Dublin Bus", "Go-Ahead Ireland",
                                                                     "op:Dublin Bus", "op:Go-Ahead Ireland", "area:dublin")


# ---------- history ----------
def write_csv(p: Path, cols, rows):
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(rows)


def append_snapshot(live):
    HIST.mkdir(parents=True, exist_ok=True)
    p = HIST / f"snapshots-{NOW:%Y-%m}.csv"
    cols = ["time_utc", "group", "running", "on_time", "late", "very_late", "early", "cancelled_today"]
    rows = list(csv.DictReader(p.open())) if p.exists() else []
    if rows and NOW - parse_t(rows[-1]["time_utc"]) < timedelta(minutes=10):
        return
    for name, b in [("all", live["all"])] + list(live["operators"].items()):
        if not complete(name, live):
            continue                                      # a gap in the chart, not a false figure
        rows.append({"time_utc": iso(NOW), "group": name} | {k: b.get(k, 0) for k in cols[2:]})
    write_csv(p, cols, rows)


def update_days(live):
    day = live["service_day"]
    p = HIST / f"days-{day[:7]}.csv"
    cols = ["date", "group", "runs", "running_sum", "late_sum", "very_late_sum", "early_sum", "cancelled", "last_utc"]
    rows = {(r["date"], r["group"]): r for r in csv.DictReader(p.open())} if p.exists() else {}
    groups = [("all", live["all"])] + [(f"op:{k}", v) for k, v in live["operators"].items()] + \
             [(f"area:{k}", v) for k, v in live["areas"].items()]
    for name, b in groups:
        r = rows.get((day, name))
        if r and NOW - parse_t(r["last_utc"]) < timedelta(minutes=10):
            continue
        if r and r["last_utc"] < COUNT_FIX:            # today's row so far was over-counted
            r.update(dict.fromkeys(("runs", "running_sum", "late_sum", "very_late_sum", "early_sum"), 0))
        r = r or dict.fromkeys(cols[2:-1], 0) | {"date": day, "group": name}
        if in_gap(r.get("last_utc") or "", name) and str(r["date"]) == UNFLAGGED_GAP[0][:10]:
            r.update(dict.fromkeys(("runs", "running_sum", "late_sum", "very_late_sum", "early_sum"), 0))
        if b["running"] and complete(name, live):
            r["runs"] = int(r["runs"]) + 1
            for k in ("running", "late", "very_late", "early"):
                r[f"{k}_sum"] = int(r[f"{k}_sum"]) + b[k]
        r["cancelled"] = max(int(r["cancelled"]), b.get("cancelled_today", 0))
        r["last_utc"] = iso(NOW)
        rows[(day, name)] = r
    write_csv(p, cols, sorted(rows.values(), key=lambda r: (r["date"], r["group"])))


def read_csvs(pattern):
    rows = []
    for p in sorted(HIST.glob(pattern))[-2:]:
        rows += list(csv.DictReader(p.open()))
    return rows


def build_summary():
    cut = NOW - timedelta(hours=48)
    recent = [[r["time_utc"], r["group"], int(r["running"]), int(r["late"]), int(r["cancelled_today"])]
              for r in read_csvs("snapshots-*.csv") if parse_t(r["time_utc"]) >= cut and r["time_utc"] >= COUNT_FIX
              and not in_gap(r["time_utc"], r["group"])]
    first = (NOW.astimezone(TZ).date() - timedelta(days=29)).isoformat()
    by = defaultdict(list)
    for r in read_csvs("days-*.csv"):
        if r["date"] < first:
            continue
        run = int(r["running_sum"]) if r["last_utc"] >= COUNT_FIX and not in_gap(r["last_utc"], r["group"]) else 0
        by[r["group"]].append({"date": r["date"], "late_pct": round(int(r["late_sum"]) / run * 100, 1) if run else None,
                               "cancelled": int(r["cancelled"]), "checks": int(r["runs"]) if run else 0})
    groups = {}
    for name, ds in by.items():
        ds.sort(key=lambda x: x["date"])
        rows = [d for d in ds if d["late_pct"] is not None]
        checks = sum(d["checks"] for d in rows)
        groups[name] = {"days": len(rows), "first_day": ds[0]["date"],
                        "late_pct": round(sum(d["late_pct"] * d["checks"] for d in rows) / checks, 1) if checks else None,
                        "cancelled": sum(d["cancelled"] for d in rows), "daily": ds}
    return {"generated_utc": iso(NOW), "recent_fields": ["time_utc", "group", "running", "late", "cancelled_today"],
            "recent": recent, "last_30_days": groups}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if "--positions" in sys.argv:
        try:
            return fetch_positions()
        except SystemExit as e:
            print(e)
            return 1
        except Exception as e:                       # positions are a nice-to-have: the main step falls back
            print(f"::warning::bus positions not fetched ({e})")
            return 0
    positions = load_positions()
    try:
        feed = fetch_feed()
    except urllib.error.HTTPError as e:
        print(f"::error::NTA feed answered HTTP {e.code}" + (" (check the NTA_API_KEY secret)" if e.code in (401, 403) else ""))
        return 1
    print(describe(feed))
    net = network()
    try:
        today = json.loads((OUT / "today.json").read_text())
    except Exception:
        today = {}
    reg = json.loads((AREAS / "registry.json").read_text())["areas"]
    ctx = Ctx(reg, json.loads((AREAS / "shapes.json").read_text()), ROOT, ROOT / "data")
    print("source check, trips:", trip_counts(feed, net["routes"], positions))
    live, today = summarise(feed, net, today, positions, ctx.area_of)
    if live["all"]["running"] == 0 and not today["cancelled"]:
        print("::error::No buses in the feed; keeping the last good data")
        return 1
    print("very late check:", live.pop("_diag"))
    counted = live.pop("_counted")
    try:
        print("timetable check:", timetable_check(schedule(), counted))
    except Exception as e:                                   # a check only: never stops the counts
        print(f"::warning::Timetable check skipped ({type(e).__name__}: {e})")
    (OUT / "today.json").write_text(json.dumps(today, separators=(",", ":")))
    if not positions:                                # without them finished trips would be counted
        print("::error::No bus positions this run; keeping the last good counts")
        return 1
    try:
        before = json.loads((OUT / "live.json").read_text()).get("missing") or []
    except Exception:
        before = []
    mark_missing(live, net["routes"], before)
    if live["missing"]:
        print(f"::warning::Little or no live data from {', '.join(live['missing'])}")
    (OUT / "live.json").write_text(json.dumps(live, ensure_ascii=False, indent=1))
    append_snapshot(live)
    update_days(live)
    (OUT / "summary.json").write_text(json.dumps(build_summary(), ensure_ascii=False, separators=(",", ":")))
    a = live["all"]
    print(f"Buses: {a['running']} running, {a['late']} late ({a['very_late']} very late), {a['early']} early; "
          f"{a['cancelled_today']} trips cancelled today; delay (min) {live['delay_minutes']}; skipped {live['skipped']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
