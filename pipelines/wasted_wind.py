"""Wasted wind pipeline.

Pulls today's wind output and system demand for Ireland (ROI) and Northern Ireland
(NI) from the EirGrid Smart Grid Dashboard and writes data/wasted-wind/live.json.
Wind is shown as a share of demand, as the dashboard itself does (total generation
is only published all-island).

The dashboard has no documented public API. This uses the chart endpoint the
dashboard itself calls (/api/chart/, in use since the older DashboardService.svc
endpoint was retired in 2026), so it may change without notice. If a fetch fails, the previous live.json is left untouched and the
script exits non-zero so the GitHub Action shows a failed run.

Standard library only, so the workflow needs no installs.
"""

from __future__ import annotations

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
    try:
        for key, region in REGIONS.items():
            # Yesterday as well as today, so the newest readings are used even when today's are late.
            rows = fetch(region, today - timedelta(days=1)) + fetch(region, today)
            result["regions"][key] = summarise(to_series(rows, "WIND_ACTUAL"), to_series(rows, "SYSTEM_DEMAND"))
    except Exception as exc:  # keep last good file, record why
        print(f"Fetch failed, keeping previous data: {exc}", file=sys.stderr)
        write_status(False, str(exc))
        return 1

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
