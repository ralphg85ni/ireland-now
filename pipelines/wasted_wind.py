"""Wasted wind pipeline.

Pulls today's wind and total generation for Ireland (ROI) and Northern Ireland (NI)
from the EirGrid Smart Grid Dashboard and writes data/wasted-wind/live.json.

The dashboard has no documented public API. This uses the same endpoint the
dashboard and community parsers (e.g. Electricity Maps) call, so it may change
without notice. If a fetch fails, the previous live.json is left untouched and the
script exits non-zero so the GitHub Action shows a failed run.

Standard library only, so the workflow needs no installs.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ENDPOINT = "https://www.smartgriddashboard.com/DashboardService.svc/data"
REGIONS = {"ireland": "ROI", "northern_ireland": "NI"}
AREAS = {"wind": "windactual", "generation": "generationactual"}
LOCAL_TZ = ZoneInfo("Europe/Dublin")
OUT = Path(__file__).resolve().parent.parent / "data" / "wasted-wind" / "live.json"
STATUS = OUT.with_name("live-status.json")


def fetch(area: str, region: str, day: datetime) -> list[dict]:
    params = {
        "area": area,
        "region": region,
        "datefrom": day.strftime("%d-%b-%Y 00:00"),
        "dateto": day.strftime("%d-%b-%Y 23:59"),
    }
    url = f"{ENDPOINT}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "ireland-now (open data hobby project)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} for {area}/{region}: {exc.read()[:200]!r}") from None
    try:
        payload = json.loads(body)
    except ValueError:
        raise RuntimeError(f"Not JSON for {area}/{region}: {body[:200]!r}") from None
    return payload.get("Rows", [])


def to_series(rows: list[dict]) -> dict[str, float]:
    """Map EffectiveTime -> MW, skipping empty future slots."""
    series = {}
    for row in rows:
        value = row.get("Value")
        if value is None or value == "":
            continue
        series[row["EffectiveTime"]] = float(value)
    return series


def summarise(wind: dict[str, float], gen: dict[str, float]) -> dict:
    times = sorted(set(wind) & set(gen), key=lambda t: datetime.strptime(t, "%d-%b-%Y %H:%M:%S"))
    if not times:
        raise ValueError("no overlapping wind and generation readings")
    latest = times[-1]
    shares = [wind[t] / gen[t] * 100 for t in times if gen[t] > 0]
    return {
        "latest_time_local": latest,
        "wind_mw": round(wind[latest]),
        "generation_mw": round(gen[latest]),
        "wind_share_pct": round(wind[latest] / gen[latest] * 100, 1) if gen[latest] > 0 else None,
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
            wind = to_series(fetch(AREAS["wind"], region, today))
            gen = to_series(fetch(AREAS["generation"], region, today))
            result["regions"][key] = summarise(wind, gen)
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
