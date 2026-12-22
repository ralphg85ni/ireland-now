"""Carbon now pipeline.

Carbon intensity of electricity generated on the island (grams of CO2 per kWh), every
15 minutes, for Ireland (ROI), Northern Ireland (NI) and the all-island system, from
the EirGrid / SONI Smart Grid Dashboard.

Writes:
  data/carbon-now/live.json                   now, today, how green vs the last 7 days,
                                              typical greenest hours, forecast if available
  data/carbon-now/history/intensity-YYYY-MM.csv   one row per region per 15 minutes

The dashboard has no documented API; this uses the chart endpoint the dashboard itself
calls (see wasted_wind.py). The forecast areas are tried and reported in live.json
under "forecast_status"; the page only shows a forecast if real data came back.
"""

from __future__ import annotations

import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ENDPOINT = "https://www.smartgriddashboard.com/api/chart/"
REGIONS = {"ROI": "IE", "NI": "NI", "ALL": "ALL"}   # API region -> our code
TZ = ZoneInfo("Europe/Dublin")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "carbon-now"
HIST = OUT / "history"
UA = {"User-Agent": "Ireland Now (+https://irelandnow.org; open data project)"}
TFMT = "%d-%b-%Y %H:%M:%S"


def chart(params: dict) -> list[dict]:
    url = f"{ENDPOINT}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            body = r.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} for {params.get('chartType')}/{params.get('region')}") from None
    rows = json.loads(body).get("Rows", [])
    if not rows:   # say what came back, so an empty answer can be diagnosed from the log
        print(f"  {params.get('chartType')}/{params.get('region')} {params.get('dateFrom')}: no rows ({len(body)} bytes)", file=sys.stderr)
    return rows


def co2_day(region: str, day: datetime) -> dict[str, float]:
    rows = chart({"region": region, "chartType": "co2", "dateRange": "day",
                  "dateFrom": day.strftime("%d-%b-%Y"), "dateTo": day.strftime("%d-%b-%Y"),
                  "areas": "co2emission,co2intensity"})
    out = {}
    for r in rows:
        if r.get("FieldName") == "CO2_INTENSITY" and r.get("Value") not in (None, ""):
            t = datetime.strptime(r["EffectiveTime"], TFMT)
            out[t.strftime("%Y-%m-%dT%H:%M")] = float(r["Value"])
    return out


def read_history(months: list[str]) -> dict[tuple[str, str], float]:
    data = {}
    for m in months:
        p = HIST / f"intensity-{m}.csv"
        if p.exists():
            with p.open(newline="") as f:
                for r in csv.DictReader(f):
                    data[(r["time_local"], r["region"])] = float(r["gco2_kwh"])
    return data


def write_history(data: dict[tuple[str, str], float]) -> None:
    by_month = defaultdict(list)
    for (t, reg), v in data.items():
        by_month[t[:7]].append((t, reg, v))
    for m, rows in by_month.items():
        with (HIST / f"intensity-{m}.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time_local", "region", "gco2_kwh"])
            w.writerows(sorted(rows))


def forecast(now: datetime) -> tuple[list[dict], dict]:
    """Try the dashboard's wind and demand forecasts (all-island, today and tomorrow).
    Returns hourly forecast wind share of demand, plus a note of what the API returned."""
    seen: dict[str, int] = defaultdict(int)
    wind, demand = {}, {}
    for day in (now, now + timedelta(days=1)):
        try:
            rows = chart({"region": "ALL", "chartType": "default", "dateRange": "day",
                          "dateFrom": day.strftime("%d-%b-%Y"), "dateTo": day.strftime("%d-%b-%Y"),
                          "areas": "windforecast,demandforecast"})
        except Exception as exc:
            return [], {"ok": False, "error": str(exc)[:200]}
        for r in rows:
            seen[r.get("FieldName", "?")] += 1
            if r.get("Value") in (None, ""):
                continue
            t = datetime.strptime(r["EffectiveTime"], TFMT).replace(tzinfo=TZ)
            if t <= now:
                continue
            name = r.get("FieldName", "").upper()
            is_fc = "FORECAST" in name or "FCAST" in name   # e.g. WIND_FCAST, DEMAND_FORECAST_VALUE
            if "WIND" in name and is_fc:
                wind.setdefault(t.replace(minute=0), []).append(float(r["Value"]))
            elif "DEMAND" in name and is_fc:
                demand.setdefault(t.replace(minute=0), []).append(float(r["Value"]))
    # The two forecasts come at different steps, so compare hourly averages.
    avg = lambda v: sum(v) / len(v)
    points = [{"hour_local": h.strftime("%Y-%m-%dT%H:%M"),
               "wind_share_pct": round(min(avg(wind[h]) / avg(demand[h]) * 100, 150), 1)}
              for h in sorted(set(wind) & set(demand))
              if avg(demand[h]) > 0 and h <= now + timedelta(hours=36)]
    return points, {"ok": bool(points), "fields_seen": dict(seen)}


def main() -> int:
    now = datetime.now(TZ).replace(second=0, microsecond=0)
    OUT.mkdir(parents=True, exist_ok=True)
    HIST.mkdir(parents=True, exist_ok=True)
    months = sorted({now.strftime("%Y-%m"), (now - timedelta(days=8)).strftime("%Y-%m")})
    hist = read_history(months)

    # Fetch today and yesterday (today's readings can be late, especially after midnight);
    # on a fresh start, backfill the last 7 days so comparisons work at once.
    have_days = {t[:10] for (t, _) in hist}
    days = [now - timedelta(days=d) for d in range(8)] if len(have_days) < 3 else [now, now - timedelta(days=1)]
    fetched = 0
    try:
        for day in {d.strftime("%Y-%m-%d"): d for d in days}.values():
            for api_region, code in REGIONS.items():
                for t, v in co2_day(api_region, day).items():
                    hist[(t, code)] = v
                    fetched += 1
    except Exception as exc:
        print(f"EirGrid fetch failed, keeping previous data: {exc}", file=sys.stderr)
        return 1
    if not fetched:
        print("No carbon readings returned; keeping previous data", file=sys.stderr)
        return 1

    cutoff = (now - timedelta(days=8)).strftime("%Y-%m-%dT%H:%M")
    hist = {k: v for k, v in hist.items() if k[0] >= cutoff or k[0][:7] == now.strftime("%Y-%m")}
    write_history(hist)

    week_start = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
    today = now.strftime("%Y-%m-%d")
    regions = {}
    for code in ("IE", "NI", "ALL"):
        series = sorted((t, v) for (t, r), v in hist.items() if r == code)
        if not series:
            continue
        latest_t, latest_v = series[-1]
        week = [v for t, v in series if t >= week_start]
        greener_than = round(sum(1 for v in week if v > latest_v) / len(week) * 100) if week else None
        by_hour = defaultdict(list)
        for t, v in series:
            if t >= week_start:
                by_hour[int(t[11:13])].append(v)
        typical = [{"hour": h, "avg": round(sum(v) / len(v))} for h, v in sorted(by_hour.items())]
        regions[code] = {
            "latest_time_local": latest_t,
            "gco2_kwh": round(latest_v),
            "greener_than_pct_of_week": greener_than,
            "week_min": round(min(week)) if week else None,
            "week_max": round(max(week)) if week else None,
            "week_avg": round(sum(week) / len(week)) if week else None,
            "today": [{"t": t[11:16], "v": round(v)} for t, v in series if t.startswith(today)],
            "typical_by_hour": typical,
            "greenest_hours": [x["hour"] for x in sorted(typical, key=lambda x: x["avg"])[:3]],
        }

    fc, fc_status = forecast(now)
    live = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "unit": "grams of CO2 per kWh of electricity generated",
        "source": {"name": "EirGrid and SONI Smart Grid Dashboard", "url": "https://www.smartgriddashboard.com/all/co2/"},
        "regions": regions,
        "forecast": fc,
        "forecast_status": fc_status,
    }
    (OUT / "live.json").write_text(json.dumps(live, indent=1) + "\n")
    ie, ni = regions.get("IE", {}), regions.get("NI", {})
    print(f"{now:%H:%M}: IE {ie.get('gco2_kwh')} g/kWh, NI {ni.get('gco2_kwh')} g/kWh; "
          f"{fetched} readings; forecast {'ok' if fc else 'unavailable'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
