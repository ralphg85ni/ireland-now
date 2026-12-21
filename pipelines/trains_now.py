"""Trains now pipeline.

Every run takes a snapshot of every train Irish Rail is currently tracking and:
  1. writes data/trains-now/live.json            (the map and "right now" figures)
  2. appends one row per service type to
     data/trains-now/history/snapshots-YYYY-MM.csv (how late trains are, check by check)
  3. updates data/trains-now/history/trains-YYYY-MM.csv
     (one row per train per day, keeping the worst lateness seen)
  4. rebuilds data/trains-now/summary.json        (today, and the last 30 days)
  5. once a day, checks whether the Northern Ireland rail feed on OpenDataNI is back
     and records the result in data/trains-now/ni-status.json

Source: Irish Rail real-time API (api.irishrail.ie), no key required. Irish Rail
provides it "as is" and notes some lines report scheduled times only.

Standard library only.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

API = "http://api.irishrail.ie/realtime/realtime.asmx/getCurrentTrainsXML_WithTrainType?TrainType={}"
NI_FEED = "https://apis.opendatani.gov.uk/translink/3042A7.xml"
TZ = ZoneInfo("Europe/Dublin")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "trains-now"
HIST = OUT / "history"

ON_TIME_MINS = 5          # "late" means 5 minutes or more behind schedule
VERY_LATE_MINS = 10
TYPE_LABEL = {"D": "DART", "S": "Commuter", "M": "InterCity", "X": "Enterprise"}
CROSS_BORDER = ("Belfast", "Lisburn", "Portadown", "Newry", "Lanyon")
MSG = re.compile(r"^(\d{1,2}:\d{2})\s*-\s*(.+?)\s+to\s+(.+?)\s*\((-?\d+)\s*mins?\s+late\)", re.I)
UA = {"User-Agent": "ireland-now (open data hobby project)"}


def fetch_xml(url: str) -> ET.Element:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as resp:
        return ET.fromstring(resp.read())


def records(root: ET.Element) -> list[dict]:
    return [{c.tag.split("}")[-1]: (c.text or "").strip() for c in child} for child in root]


def parse_train(rec: dict, ttype: str) -> dict | None:
    lines = [l.strip() for l in rec.get("PublicMessage", "").replace("\\n", "\n").split("\n") if l.strip()]
    if len(lines) < 2:
        return None
    m = MSG.match(lines[1])
    if not m:
        return None
    dep, origin, dest, late = m.group(1), m.group(2).strip(), m.group(3).strip(), int(m.group(4))
    if any(p in origin or p in dest for p in CROSS_BORDER):
        ttype = "X"
    try:
        lat, lon = float(rec.get("TrainLatitude", 0)), float(rec.get("TrainLongitude", 0))
    except ValueError:
        lat = lon = 0.0
    return {
        "code": rec.get("TrainCode", ""),
        "type": ttype,
        "status": rec.get("TrainStatus", ""),
        "origin": origin,
        "destination": dest,
        "departs": dep,
        "late_mins": late,
        "where": lines[2] if len(lines) > 2 else "",
        "lat": lat,
        "lon": lon,
        "direction": rec.get("Direction", ""),
    }


MAX_PLAUSIBLE_LATE = 240   # minutes; beyond this the feed is almost always wrong


def implausible(t: dict, now: datetime) -> str | None:
    """Irish Rail sometimes reports 'running' trains that haven't started yet, with a
    phantom position and lateness of several hours. Drop those."""
    try:
        h, m = map(int, t["departs"].split(":"))
    except ValueError:
        return "bad departure time"
    ahead = (h * 60 + m - (now.hour * 60 + now.minute)) % 1440   # minutes until departure
    if 15 < ahead < 720:
        return "scheduled to depart later today"
    if t["late_mins"] > MAX_PLAUSIBLE_LATE:
        return f"lateness over {MAX_PLAUSIBLE_LATE} minutes"
    return None


EXCLUDED: list[dict] = []


def snapshot(now: datetime) -> list[dict]:
    """Running trains with a parsable lateness, tagged DART / Commuter / InterCity / Enterprise."""
    seen: dict[str, dict] = {}
    for code in ("D", "S", "M"):
        for rec in records(fetch_xml(API.format(code))):
            if rec.get("TrainStatus") != "R":   # N = not yet departed, T = terminated
                continue
            t = parse_train(rec, code)
            if not t or t["code"] in seen:
                continue
            reason = implausible(t, now)
            if reason:
                EXCLUDED.append({"code": t["code"], "departs": t["departs"], "origin": t["origin"],
                                 "destination": t["destination"], "reported_late_mins": t["late_mins"],
                                 "reason": reason})
                continue
            seen[t["code"]] = t
    return list(seen.values())


def summarise(trains: list[dict]) -> dict:
    lates = [t["late_mins"] for t in trains]
    return {
        "running": len(trains),
        "on_time": sum(1 for l in lates if l < ON_TIME_MINS),
        "late": sum(1 for l in lates if l >= ON_TIME_MINS),
        "very_late": sum(1 for l in lates if l >= VERY_LATE_MINS),
        "avg_late_mins": round(sum(max(l, 0) for l in lates) / len(lates), 1) if lates else None,
        "max_late_mins": max(lates) if lates else None,
    }


def append_snapshots(now: datetime, trains: list[dict]) -> None:
    path = HIST / f"snapshots-{now:%Y-%m}.csv"
    new = not path.exists()
    by_type = defaultdict(list)
    for t in trains:
        by_type[t["type"]].append(t)
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_local", "type", "running", "on_time", "late", "very_late", "avg_late_mins", "max_late_mins"])
        for ttype in ["ALL", "D", "S", "M", "X"]:
            group = trains if ttype == "ALL" else by_type.get(ttype, [])
            s = summarise(group)
            w.writerow([now.isoformat(timespec="minutes"), ttype, s["running"], s["on_time"], s["late"],
                        s["very_late"], s["avg_late_mins"], s["max_late_mins"]])


def update_trains(now: datetime, trains: list[dict]) -> None:
    """Keep one row per train per service day with the worst lateness seen."""
    path = HIST / f"trains-{now:%Y-%m}.csv"
    fields = ["date", "code", "type", "departs", "origin", "destination", "worst_late_mins", "times_seen"]
    rows: dict[tuple, dict] = {}
    if path.exists():
        with path.open(newline="") as f:
            for r in csv.DictReader(f):
                rows[(r["date"], r["code"])] = r
    day = service_day(now)
    for t in trains:
        key = (day, t["code"])
        r = rows.get(key)
        if r is None:
            rows[key] = {"date": day, "code": t["code"], "type": t["type"], "departs": t["departs"],
                         "origin": t["origin"], "destination": t["destination"],
                         "worst_late_mins": t["late_mins"], "times_seen": 1}
        else:
            r["worst_late_mins"] = max(int(r["worst_late_mins"]), t["late_mins"])
            r["times_seen"] = int(r["times_seen"]) + 1
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for key in sorted(rows):
            w.writerow(rows[key])


def service_day(now: datetime) -> str:
    """Trains after midnight belong to the previous day's service until 3am."""
    return (now - timedelta(hours=3)).strftime("%Y-%m-%d")


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def build_summary(now: datetime) -> dict:
    months = {now.strftime("%Y-%m"), (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")}
    snaps = [r for m in sorted(months) for r in read_csv(HIST / f"snapshots-{m}.csv")]
    trains = [r for m in sorted(months) for r in read_csv(HIST / f"trains-{m}.csv")]
    today = service_day(now)
    cutoff = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=29)).strftime("%Y-%m-%d")

    # Today's checks, all services, for the "through the day" chart.
    today_checks = []
    for r in snaps:
        t = datetime.fromisoformat(r["time_local"])
        if r["type"] == "ALL" and service_day(t) == today and int(r["running"]) > 0:
            today_checks.append({"time": t.strftime("%H:%M"), "running": int(r["running"]),
                                 "late_pct": round(int(r["late"]) / int(r["running"]) * 100, 1)})

    # Daily figures by type from the per-train table: share of trains that were ever 5+ / 10+ mins late.
    days: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: {"trains": 0, "late": 0, "very_late": 0}))
    for r in trains:
        if r["date"] < cutoff:
            continue
        worst = int(r["worst_late_mins"])
        if worst > MAX_PLAUSIBLE_LATE:
            continue
        for key in ("ALL", r["type"]):
            d = days[r["date"]][key]
            d["trains"] += 1
            d["late"] += worst >= ON_TIME_MINS
            d["very_late"] += worst >= VERY_LATE_MINS
    daily = []
    for day in sorted(days):
        entry = {"date": day}
        for key, d in days[day].items():
            entry[key] = {**d, "late_pct": round(d["late"] / d["trains"] * 100, 1) if d["trains"] else None}
        daily.append(entry)

    worst_today = sorted((r for r in trains if r["date"] == today and int(r["worst_late_mins"]) <= MAX_PLAUSIBLE_LATE),
                         key=lambda r: -int(r["worst_late_mins"]))[:5]
    return {
        "generated_local": now.isoformat(timespec="minutes"),
        "service_day": today,
        "definitions": {
            "late": f"{ON_TIME_MINS} or more minutes behind schedule",
            "very_late": f"{VERY_LATE_MINS} or more minutes behind schedule",
            "daily": "Share of trains seen that day that were late at any check (checks roughly every 15 minutes).",
        },
        "today_checks": today_checks,
        "worst_today": [{**{k: r[k] for k in ("code", "type", "departs", "origin", "destination")},
                         "worst_late_mins": int(r["worst_late_mins"])} for r in worst_today],
        "daily": daily,
    }


def check_ni(now: datetime) -> None:
    path = OUT / "ni-status.json"
    prev = json.loads(path.read_text()) if path.exists() else {}
    if prev.get("checked_date") == now.strftime("%Y-%m-%d"):
        return
    try:
        with urllib.request.urlopen(urllib.request.Request(NI_FEED, headers=UA), timeout=20) as resp:
            status, ok = resp.status, resp.status == 200 and resp.read(200).lstrip().startswith(b"<")
    except Exception as exc:
        status, ok = getattr(exc, "code", None) or str(exc)[:80], False
    history = prev.get("history", [])[-29:] + [{"date": now.strftime("%Y-%m-%d"), "ok": ok, "status": status}]
    first_failed = prev.get("first_failed")
    if not ok and not first_failed:
        first_failed = now.strftime("%Y-%m-%d")
    path.write_text(json.dumps({
        "feed": "OpenDataNI: Translink NI Railways real-time passenger information",
        "url": NI_FEED,
        "checked_date": now.strftime("%Y-%m-%d"),
        "available": ok,
        "last_status": status,
        "first_failed": None if ok else first_failed,
        "history": history,
    }, indent=1) + "\n")
    print(f"NI feed check: {'available' if ok else 'unavailable'} ({status})")


def main() -> int:
    now = datetime.now(TZ).replace(second=0, microsecond=0)
    OUT.mkdir(parents=True, exist_ok=True)
    HIST.mkdir(parents=True, exist_ok=True)
    try:
        check_ni(now)
    except Exception as exc:
        print(f"NI check failed (non-fatal): {exc}", file=sys.stderr)
    try:
        trains = snapshot(now)
    except Exception as exc:
        print(f"Irish Rail fetch failed, keeping previous data: {exc}", file=sys.stderr)
        return 1

    by_type = defaultdict(list)
    for t in trains:
        by_type[t["type"]].append(t)
    live = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "time_local": now.isoformat(timespec="minutes"),
        "source": {"name": "Irish Rail real-time API", "url": "http://api.irishrail.ie/realtime/"},
        "thresholds": {"late_mins": ON_TIME_MINS, "very_late_mins": VERY_LATE_MINS},
        "overall": summarise(trains),
        "by_type": {TYPE_LABEL[k]: summarise(v) for k, v in sorted(by_type.items())},
        "trains": sorted(trains, key=lambda t: -t["late_mins"]),
        "excluded": EXCLUDED,
    }
    (OUT / "live.json").write_text(json.dumps(live, indent=1) + "\n")
    append_snapshots(now, trains)
    update_trains(now, trains)
    (OUT / "summary.json").write_text(json.dumps(build_summary(now), indent=1) + "\n")
    print(f"{now:%H:%M}: {len(trains)} trains running, {live['overall']['late']} late")
    return 0


if __name__ == "__main__":
    sys.exit(main())
