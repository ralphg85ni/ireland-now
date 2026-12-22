"""Choose the Met Éireann stations behind "Last month vs normal", and write data/climate/stations.json.

  python tools/climate/pick_stations.py CACHE_DIR

Run by hand (rarely: when a station opens or closes). Downloads every open station's daily file
(cached in CACHE_DIR, about 500 files, slowly) and picks the main stations and the county rain gauges. Daily files are
Met Éireann's (CC BY 4.0): https://clidata.met.ie/cli/climate_data/webdata/dly<number>.csv
"""
from __future__ import annotations

import csv
import io
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://clidata.met.ie/cli/climate_data/webdata/"
OUT = ROOT / "data" / "climate" / "stations.json"
PER_COUNTY = 3


def get(url: str, dest: Path) -> Path | None:
    if dest.exists():
        return dest
    req = urllib.request.Request(url, headers={"User-Agent": "irelandnow.org (hello@irelandnow.org)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            dest.write_bytes(r.read())
    except Exception as e:
        print(f"  {url}: {e}")
        return None
    time.sleep(0.5)
    return dest


def read_daily(path: Path):
    """Met Éireann daily CSV: a free-text header, then a 'date,...' header row and data rows."""
    text = path.read_text(encoding="latin-1")
    i = text.index("\ndate,") + 1
    return list(csv.DictReader(io.StringIO(text[i:])))


MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
NORMAL_YEARS = 24          # of 30 (1991–2020): the WMO's 80% rule for a valid normal


def complete_months(rows, col, years):
    by = {}
    for r in rows:
        try:
            _, mon, yr = r["date"].split("-")
        except ValueError:
            continue
        if int(yr) in years:
            by.setdefault((int(yr), mon.lower()), []).append((r.get(col) or "").strip())
    return {k for k, v in by.items() if v and all(v)}


def normal_years(rows, col):
    """The fewest 1991–2020 years with a complete month, across the 12 months."""
    if col not in rows[0]:
        return 0
    have = complete_months(rows, col, range(1991, 2021))
    return min(sum(1 for y in range(1991, 2021) if (y, m) in have) for m in MON)


def ym(date):
    _, mon, yr = date.split("-")
    return int(yr) * 12 + MON.index(mon.lower())


def main(cache: Path):
    cache.mkdir(parents=True, exist_ok=True)
    det = get(BASE + "StationDetails.csv", cache / "StationDetails.csv")
    rows = list(csv.DictReader(det.open(encoding="latin-1")))
    opened = [r for r in rows if r["close year"].strip() == "(null)" and r["county"] != "Antrim"]
    info = []
    for r in opened:
        n = r["station name"].strip()
        p = get(f"{BASE}dly{n}.csv", cache / f"dly{n}.csv")
        if not p:
            continue
        try:
            daily = read_daily(p)
        except ValueError:
            continue
        if not daily:
            continue
        info.append({"id": n, "name": r["name"].strip(), "county": r["county"], "lat": float(r["latitude"]),
                     "lon": float(r["longitude"]), "height_m": int(float(r["height(m)"] or 0)),
                     "first_year": int(daily[0]["date"].split("-")[-1]), "last": ym(daily[-1]["date"]),
                     "rain_normal_years": normal_years(daily, "rain"), "temp_normal_years": normal_years(daily, "maxtp"),
                     "sunshine": "sun" in daily[0]})
    latest = max(s["last"] for s in info)
    # Main stations: current to the latest month, with rain and temperature normals.
    main_st = [s for s in info if s["last"] == latest and s["rain_normal_years"] >= NORMAL_YEARS
               and s["temp_normal_years"] >= NORMAL_YEARS]
    # County rain: up to three per county with a rain normal, reporting within the last three months,
    # most recently reporting first, then the longest record. Main stations count for their county.
    rain = []
    for county in sorted({s["county"] for s in info}):
        cands = [s for s in info if s["county"] == county and s["rain_normal_years"] >= NORMAL_YEARS and s["last"] >= latest - 2]
        cands.sort(key=lambda s: (-s["last"], s["first_year"]))
        mains = [s for s in cands if s in main_st]
        rest = [s for s in cands if s not in main_st]
        rain += (mains + rest)[:PER_COUNTY]
    clean = lambda s: {k: v for k, v in s.items() if k not in ("last",)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "about": "Met Éireann stations used for Last month vs normal, chosen by tools/climate/pick_stations.py. "
                 "'main': stations reporting up to the latest month with 1991–2020 normals for rain and temperature "
                 f"(at least {NORMAL_YEARS} of 30 years). 'rain': up to three per county with a rainfall normal and recent reports; "
                 "rain gauges usually report four to six weeks after the month ends.",
        "source": "Met Éireann daily data (CC BY 4.0)", "main": [clean(s) for s in main_st], "rain": [clean(s) for s in rain]},
        ensure_ascii=False, indent=1))
    from collections import Counter
    c = Counter(s["county"] for s in rain)
    print(f"Main stations: {len(main_st)}: " + ", ".join(s["name"] for s in main_st))
    print(f"County rain stations: {len(rain)} in {len(c)} counties. Missing: "
          + ", ".join(sorted({r['county'] for r in opened} - set(c) - {'Antrim'})))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
