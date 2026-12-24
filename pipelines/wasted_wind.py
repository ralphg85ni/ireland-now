"""Wasted wind pipeline.

Pulls today's wind output and system demand for Ireland (ROI) and Northern Ireland
(NI) from the EirGrid Smart Grid Dashboard and writes data/wasted-wind/live.json.
Wind is shown as a share of demand, as the dashboard itself does (total generation
is only published all-island).

The dashboard has no documented public API. This uses the chart endpoint the
dashboard itself calls (/api/chart/, in use since the older DashboardService.svc
endpoint was retired in 2026), so it may change without notice. If a fetch fails, the previous live.json is left untouched and the
script exits non-zero so the GitHub Action shows a failed run.

It also keeps every 15-minute reading in a monthly log, for checking against EirGrid's own monthly
figures (docs/CHECKS.md):
  data/wasted-wind/history/wind-YYYY-MM.csv   time_local, region, wind_mw, demand_mw
  data/wasted-wind/wind-monthly.json          per month and side: wind's share of demand (energy-weighted:
                                               total wind MWh / total demand MWh), readings held and expected
Each run merges yesterday's and today's readings, so a missed run leaves no gap. When a month's log
doesn't exist yet, it's filled from the 1st of that month (one request per day per side).

Standard library only, so the workflow needs no installs.
"""

from __future__ import annotations

import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ENDPOINT = "https://www.smartgriddashboard.com/api/chart/"
REGIONS = {"ireland": "ROI", "northern_ireland": "NI"}
LOCAL_TZ = ZoneInfo("Europe/Dublin")
OUT = Path(__file__).resolve().parent.parent / "data" / "wasted-wind" / "live.json"
STATUS = OUT.with_name("live-status.json")
HIST = OUT.parent / "history"
MONTHLY = OUT.parent / "wind-monthly.json"
SIDE = {"ireland": "IE", "northern_ireland": "NI"}
TFMT = "%d-%b-%Y %H:%M:%S"


def fetch(region: str, day: datetime) -> list[dict]:
    params = {
        "region": region,
        "chartType": "default",
        "dateRange": "day",
        "dateFrom": day.strftime("%d-%b-%Y"),
        "dateTo": day.strftime("%d-%b-%Y"),
        "areas": "windactual,demandactual",
    }
    url = f"{ENDPOINT}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "ireland-now (open data hobby project)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} for {region}: {exc.read()[:200]!r}") from None
    try:
        payload = json.loads(body)
    except ValueError:
        raise RuntimeError(f"Not JSON for {region}: {body[:200]!r}") from None
    rows = payload.get("Rows", [])
    if not rows:   # say what came back, so an empty answer can be diagnosed from the log
        print(f"  {region} {day:%d-%b-%Y}: no rows (keys {sorted(payload)[:6]}, {len(body)} bytes)", file=sys.stderr)
    return rows


def to_series(rows: list[dict], field: str) -> dict[str, float]:
    """Map EffectiveTime -> MW for one FieldName, skipping empty future slots."""
    series = {}
    for row in rows:
        if row.get("FieldName") != field:
            continue
        value = row.get("Value")
        if value is None or value == "":
            continue
        series[row["EffectiveTime"]] = float(value)
    return series


def summarise(wind: dict[str, float], demand: dict[str, float]) -> dict:
    times = sorted(set(wind) & set(demand), key=lambda t: datetime.strptime(t, "%d-%b-%Y %H:%M:%S"))
    if not times:
        raise ValueError("no overlapping wind and demand readings for yesterday or today")
    latest = times[-1]
    # "Today" is the day of the newest reading: just after midnight, or if EirGrid runs late, that's yesterday.
    times = [t for t in times if t[:11] == latest[:11]]
    shares = [wind[t] / demand[t] * 100 for t in times if demand[t] > 0]
    return {
        "latest_time_local": latest,
        "wind_mw": round(wind[latest]),
        "demand_mw": round(demand[latest]),
        "wind_share_pct": round(wind[latest] / demand[latest] * 100, 1) if demand[latest] > 0 else None,
        "today_avg_wind_share_pct": round(sum(shares) / len(shares), 1) if shares else None,
        "readings_today": len(times),
    }


def log_readings(readings: dict[str, dict[str, tuple[float, float]]], today: datetime) -> None:
    """readings: side -> {EirGrid time -> (wind, demand)}. Merge into the month files and rebuild the summary."""
    HIST.mkdir(parents=True, exist_ok=True)
    by_month: dict[str, dict[tuple[str, str], tuple[float, float]]] = {}
    for side, series in readings.items():
        for t, wd in series.items():
            iso = datetime.strptime(t, TFMT).strftime("%Y-%m-%dT%H:%M")
            by_month.setdefault(iso[:7], {})[(iso, side)] = wd
    for month, new in by_month.items():
        p = HIST / f"wind-{month}.csv"
        rows = {}
        if p.exists():
            for r in csv.DictReader(p.open()):
                rows[(r["time_local"], r["region"])] = (float(r["wind_mw"]), float(r["demand_mw"]))
        rows.update(new)
        with p.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["time_local", "region", "wind_mw", "demand_mw"])
            for (t, side), (wind, dem) in sorted(rows.items()):
                w.writerow([t, side, round(wind), round(dem)])
    summary = {}
    for p in sorted(HIST.glob("wind-*.csv")):
        month = p.stem[5:]
        y, m = int(month[:4]), int(month[5:])
        days = ((datetime(y + (m == 12), m % 12 + 1, 1) - datetime(y, m, 1)).days)
        sums: dict[str, list[float]] = {}
        for r in csv.DictReader(p.open()):
            s = sums.setdefault(r["region"], [0, 0, 0])
            s[0] += float(r["wind_mw"]); s[1] += float(r["demand_mw"]); s[2] += 1
        summary[month] = {side: {"wind_share_pct": round(w / d * 100, 1) if d else None,
                                 "wind_gwh": round(w / 4 / 1000, 1), "demand_gwh": round(d / 4 / 1000, 1),
                                 "readings": int(n), "expected": days * 96, "complete": n >= days * 96 * 0.98}
                          for side, (w, d, n) in sums.items()}
    MONTHLY.write_text(json.dumps({
        "about": "Wind's share of system demand per month, from EirGrid and SONI's 15-minute readings (Smart Grid "
                 "Dashboard): total wind MWh over total demand MWh. MWh = MW / 4 per reading. Ireland (IE) and "
                 "Northern Ireland (NI) separately. 'complete' means at least 98% of the month's readings are held.",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "months": summary}, indent=1) + "\n", encoding="utf-8")


FILL_PER_RUN = 6


def backfill_days(today: datetime) -> list[datetime]:
    """Earlier days this month (before yesterday, which every run fetches anyway) with fewer than 90 of
    their 96 readings on either side, oldest first, at most FILL_PER_RUN, so each run stays short and
    later runs fill the rest. Also repairs any gap left by an outage."""
    have: dict[tuple[str, str], int] = {}
    p = HIST / f"wind-{today:%Y-%m}.csv"
    if p.exists():
        for r in csv.DictReader(p.open()):
            k = (r["time_local"][:10], r["region"])
            have[k] = have.get(k, 0) + 1
    out = []
    for d in range(1, max(1, today.day - 1)):
        day = today.replace(day=d)
        k = day.strftime("%Y-%m-%d")
        if min(have.get((k, s), 0) for s in SIDE.values()) < 90:
            out.append(day)
    return out[:FILL_PER_RUN]


def main() -> int:
    today = datetime.now(LOCAL_TZ)
    result = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "name": "EirGrid and SONI Smart Grid Dashboard",
            "url": "https://www.smartgriddashboard.com/",
        },
        "regions": {},
    }
    readings = {}
    try:
        for key, region in REGIONS.items():
            # Yesterday as well as today, so the newest readings are used even when today's are late.
            rows = fetch(region, today - timedelta(days=1)) + fetch(region, today)
            wind, demand = to_series(rows, "WIND_ACTUAL"), to_series(rows, "SYSTEM_DEMAND")
            result["regions"][key] = summarise(wind, demand)
            readings[SIDE[key]] = {t: (wind[t], demand[t]) for t in set(wind) & set(demand)}
    except Exception as exc:  # keep last good file, record why
        print(f"Fetch failed, keeping previous data: {exc}", file=sys.stderr)
        write_status(False, str(exc))
        return 1

    # The monthly wind log. Never lets a logging problem stop the live figures.
    try:
        extra, filled = backfill_days(today), 0
        for day in extra:
            try:
                for key, region in REGIONS.items():
                    rows = fetch(region, day)
                    wind, demand = to_series(rows, "WIND_ACTUAL"), to_series(rows, "SYSTEM_DEMAND")
                    readings[SIDE[key]].update({t: (wind[t], demand[t]) for t in set(wind) & set(demand)})
                filled += 1
            except Exception as exc:          # a slow day is skipped; a later run tries again
                print(f"  wind log: {day:%d %b} not filled ({exc})", file=sys.stderr)
        log_readings(readings, today)
        if extra:
            print(f"Wind log: filled {filled} of {len(extra)} earlier days of {today:%B %Y} this run")
    except Exception as exc:
        print(f"::warning::Wind log not updated: {exc}", file=sys.stderr)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
    write_status(True, None)
    return 0


def write_status(ok: bool, error: str | None) -> None:
    """Small health file so failures are visible without access to the Action logs."""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    STATUS.write_text(json.dumps({
        "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ok": ok,
        "error": error,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
