"""Air now pipeline.

Builds an all-island picture of air quality from two open sources:

  Ireland:           EPA monitoring stations, as republished hourly by the European
                     Environment Agency (EEA) download service (CC BY 4.0).
  Northern Ireland:  stations in the UK Automatic Urban and Rural Network, via the
                     UK-AIR Sensor Observation Service API (Open Government Licence).

Each station gets a European Air Quality Index (EAQI) band from its latest hourly
PM2.5, PM10, NO2, O3 and SO2 readings; the worst pollutant sets the band.

Writes:
  data/air-now/live.json                      stations, bands and summary
  data/air-now/history/hourly-YYYY-MM.csv     one row per jurisdiction per run
  data/air-now/history/stations-YYYY-MM.csv   one row per station per run
  data/air-now/status.json                    per-source health

The EEA files hold a whole year each, split into blocks; only the last block's needed
columns are downloaded, using HTTP range requests.
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "air-now"
HIST = OUT / "history"
UA = "ireland-now open data project (+https://irelandnow.org)"

EEA_API = "https://eeadmz1-downloads-api-appservice.azurewebsites.net/ParquetFile/urls"
EEA_STATIONS = ("https://air.discomap.eea.europa.eu/arcgis/rest/services/AirQuality/"
                "AirQualityDownloadServiceEUMonitoringStations/MapServer/0/query?"
                "where=CountryCode%3D%27IE%27&outFields=AirQualityStationEoICode,AQStationName"
                "&outSR=4326&returnGeometry=true&f=json")
UKAIR_TS = "https://uk-air.defra.gov.uk/sos-ukair/api/v1/timeseries?expanded=true"

# EIONET pollutant codes used by both sources.
POLLUTANTS = {"6001": "PM2.5", "5": "PM10", "8": "NO2", "7": "O3", "1": "SO2"}
# European Air Quality Index upper bounds (µg/m³, hourly) for bands 0..4; above the last is band 5.
EAQI = {
    "PM2.5": [5, 15, 50, 90, 140],
    "PM10": [15, 45, 120, 195, 270],
    "O3": [60, 100, 120, 160, 180],
    "NO2": [10, 25, 60, 100, 150],
    "SO2": [20, 40, 125, 190, 275],
}
BANDS = ["Good", "Fair", "Moderate", "Poor", "Very poor", "Extremely poor"]
MAX_AGE = timedelta(hours=6)          # older readings are treated as not reporting
# Northern Ireland, excluding Scotland and the Isle of Man.
NI_BOX = {"lat": (54.0, 55.35), "lon": (-8.2, -5.4)}


def get(url: str, data: bytes | None = None, headers: dict | None = None, timeout: int = 60) -> bytes:
    h = {"User-Agent": UA, "Accept": "*/*", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def band_for(pollutant: str, value: float) -> int:
    v = round(value)
    for i, upper in enumerate(EAQI[pollutant]):
        if v <= upper:
            return i
    return len(EAQI[pollutant])


def rate(readings: dict[str, float]) -> tuple[int | None, str | None]:
    """Overall band and the pollutant driving it."""
    scored = [(band_for(p, v), p) for p, v in readings.items()]
    if not scored:
        return None, None
    # Highest band wins; ties go to the pollutant furthest into its band.
    return max(scored, key=lambda s: (s[0], readings[s[1]] / EAQI[s[1]][min(s[0], 4)]))


# ---------------------------------------------------------------- Ireland (EEA)

class RangeFile(io.RawIOBase):
    """Read-only, seekable view of a remote file using HTTP range requests."""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        head = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"})
        with urllib.request.urlopen(head, timeout=60) as r:
            self.size = int(r.headers["Content-Range"].split("/")[-1])
        self.fetched = 0

    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        if n == 0 or self.pos >= self.size:
            return b""
        end = min(self.pos + n, self.size) - 1
        body = get(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        self.pos += len(body)
        self.fetched += len(body)
        return body

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)


def ireland(now: datetime) -> tuple[list[dict], dict]:
    import pyarrow.parquet as pq

    meta = json.loads(get(EEA_STATIONS))
    def tidy(name: str) -> str:
        words = name.split()          # EEA names repeat the county: "Cavan Cavan Town Court House"
        return " ".join(words[1:]) if len(words) > 2 and words[0] == words[1] else name

    stations = {f["attributes"]["AirQualityStationEoICode"]: {
        "name": tidy(f["attributes"]["AQStationName"]),
        "lat": round(f["geometry"]["y"], 5), "lon": round(f["geometry"]["x"], 5)}
        for f in meta.get("features", []) if f.get("geometry")}

    body = json.dumps({"countries": ["IE"], "cities": [], "pollutants": [], "dataset": 1,
                       "dateTimeStart": (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:00:00Z"),
                       "dateTimeEnd": now.strftime("%Y-%m-%dT%H:00:00Z"),
                       "aggregationType": "hour", "email": ""}).encode()
    listing = get(EEA_API, data=body, headers={"Content-Type": "application/json"}).decode("utf-8-sig")
    urls = [l.strip() for l in listing.splitlines() if l.strip().startswith("http")]

    readings: dict[str, dict] = {}
    raw_latest, fetched, failed = None, 0, 0
    for url in urls:
        m = re.search(r"SPO\.IE\.(IE[0-9A-Z]{4,5}?)(?:Sample|_).*_(\d+)\.parquet$", url)
        if not m or m.group(2) not in POLLUTANTS or m.group(1) not in stations:
            continue
        code, pollutant = m.group(1), POLLUTANTS[m.group(2)]
        try:
            rf = RangeFile(url)
            pf = pq.ParquetFile(rf)
            table = pf.read_row_group(pf.metadata.num_row_groups - 1, columns=["End", "Value", "Validity"])
            fetched += rf.fetched
        except Exception as exc:
            failed += 1
            if failed <= 3:
                print(f"  skip {url.rsplit('/', 1)[-1]}: {exc}", file=sys.stderr)
            continue
        rows = [r for r in table.to_pylist() if r["Value"] is not None and r["Validity"] in (1, 2, 3)]
        if not rows:
            continue
        last = max(rows, key=lambda r: r["End"])
        end = last["End"].replace(tzinfo=timezone.utc)   # see TIMEZONE note in status.json
        raw_latest = max(raw_latest or end, end)
        st = readings.setdefault(code, {"time": end, "values": {}})
        st["time"] = max(st["time"], end)
        st["values"][pollutant] = float(last["Value"])

    out = []
    for code, r in readings.items():
        out.append(station_record(code, "IE", stations[code], r["time"], r["values"], now))
    return out, {"files": len(urls), "failed": failed, "bytes_downloaded": fetched,
                 "latest_end_raw": raw_latest.strftime("%Y-%m-%d %H:%M") if raw_latest else None}


# ------------------------------------------------------- Northern Ireland (UK-AIR)

def northern_ireland(now: datetime) -> tuple[list[dict], dict]:
    series = json.loads(get(UKAIR_TS, timeout=90))
    by_station: dict[str, dict] = {}
    for ts in series:
        pid = str(ts.get("parameters", {}).get("phenomenon", {}).get("id", ""))
        if pid not in POLLUTANTS:
            continue
        coords = (ts.get("station", {}).get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        lat, lon = coords[:2]                                         # UK-AIR gives [lat, lon]
        if not (NI_BOX["lat"][0] <= lat <= NI_BOX["lat"][1] and NI_BOX["lon"][0] <= lon <= NI_BOX["lon"][1]):
            continue
        last = ts.get("lastValue") or {}
        if last.get("value") is None or last["value"] < 0 or ts.get("uom") != "ug.m-3":
            continue
        name = ts["station"]["properties"]["label"].rsplit("-", 1)[0].strip()
        when = datetime.fromtimestamp(last["timestamp"] / 1000, tz=timezone.utc)
        st = by_station.setdefault(name, {"lat": round(lat, 5), "lon": round(lon, 5), "time": when, "values": {}})
        st["time"] = max(st["time"], when)
        st["values"][POLLUTANTS[pid]] = float(last["value"])
    out = [station_record(name, "NI", st, st["time"], st["values"], now) for name, st in by_station.items()]
    return out, {"timeseries": len(series), "stations_in_ni": len(by_station)}


def station_record(sid: str, region: str, meta: dict, when: datetime, values: dict, now: datetime) -> dict:
    fresh = now - when <= MAX_AGE
    band, driver = rate(values) if fresh else (None, None)
    return {
        "id": f"{region}-{re.sub(r'[^A-Za-z0-9]+', '-', sid).strip('-')}",
        "name": meta.get("name", sid),
        "region": region,
        "lat": meta["lat"], "lon": meta["lon"],
        "time_utc": when.strftime("%Y-%m-%dT%H:%MZ"),
        "fresh": fresh,
        "band": band,
        "band_label": BANDS[band] if band is not None else None,
        "driver": driver,
        "values": {p: round(v, 1) for p, v in sorted(values.items())},
    }


# ----------------------------------------------------------------- outputs

def summarise(stations: list[dict]) -> dict:
    live = [s for s in stations if s["band"] is not None]
    counts = [sum(1 for s in live if s["band"] == i) for i in range(len(BANDS))]
    drivers: dict[str, int] = {}
    for s in live:
        if s["band"] >= 1:
            drivers[s["driver"]] = drivers.get(s["driver"], 0) + 1
    worst = max(live, key=lambda s: s["band"], default=None)
    return {
        "stations": len(stations),
        "reporting": len(live),
        "band_counts": dict(zip(BANDS, counts)),
        "good_or_fair": counts[0] + counts[1],
        "worst_band": worst["band_label"] if worst else None,
        "drivers_fair_or_worse": dict(sorted(drivers.items(), key=lambda kv: -kv[1])),
    }


def append_csv(path: Path, header: list[str], rows: list[list]) -> None:
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerows(rows)


def write_history(now: datetime, days: int = 7) -> None:
    """Last few days of hourly shares, per region, for the page's chart."""
    months = sorted({now.strftime("%Y-%m"), (now - timedelta(days=days)).strftime("%Y-%m")})
    cutoff = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:00Z")
    seen, points = set(), []
    for m in months:
        path = HIST / f"hourly-{m}.csv"
        if not path.exists():
            continue
        with path.open(newline="") as f:
            for r in csv.DictReader(f):
                key = (r["hour_utc"], r["region"])
                if r["hour_utc"] < cutoff or key in seen or int(r["reporting"] or 0) == 0:
                    continue
                seen.add(key)
                n = int(r["reporting"])
                gf = int(r["good"]) + int(r["fair"])
                points.append({"hour_utc": r["hour_utc"], "region": r["region"], "reporting": n,
                               "good_or_fair_pct": round(gf / n * 100, 1),
                               "moderate_or_worse": n - gf})
    (OUT / "history.json").write_text(json.dumps({"days": days, "points": sorted(points, key=lambda p: p["hour_utc"])}) + "\n")


def main() -> int:
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    OUT.mkdir(parents=True, exist_ok=True)
    HIST.mkdir(parents=True, exist_ok=True)
    status = {"checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sources": {},
              "timezone_note": "EEA does not document the timezone of its Start/End fields; "
                               "they are treated as UTC. Compare latest_end_raw with checked_utc to confirm."}
    stations: list[dict] = []
    unavailable = {}
    for key, region, fn in (("ireland", "IE", ireland), ("northern_ireland", "NI", northern_ireland)):
        last_good = OUT / f"stations-{region}.json"
        try:
            got, info = fn(now)
            if not got:
                raise RuntimeError("no stations returned")
            stations += got
            status["sources"][key] = {"ok": True, "stations": len(got), **info}
            last_good.write_text(json.dumps({"fetched_utc": status["checked_utc"], "stations": got}) + "\n")
        except Exception as exc:
            status["sources"][key] = {"ok": False, "error": str(exc)[:300]}
            print(f"{key} failed: {exc}", file=sys.stderr)
            # Keep that side's stations on the page, marked as having no recent reading, rather
            # than letting them vanish; the page says which side couldn't be fetched, and since when.
            try:
                prev = json.loads(last_good.read_text())
                for st in prev["stations"]:
                    stations.append({**st, "fresh": False, "band": None, "band_label": None, "driver": None})
                unavailable[region] = {"since_utc": prev["fetched_utc"], "error": str(exc)[:120]}
                print(f"{key}: showing {len(prev['stations'])} stations from {prev['fetched_utc']} as not recent", file=sys.stderr)
            except Exception:
                unavailable[region] = {"since_utc": None, "error": str(exc)[:120]}
    (OUT / "status.json").write_text(json.dumps(status, indent=1) + "\n")
    # With neither side current, the page must still say so: write the file with every station marked
    # not recent, dated from the last good run so the freshness check keeps counting from then.
    outage = not any(s.get("fresh") for s in stations)
    previous = {}
    if outage:
        try:
            previous = json.loads((OUT / "live.json").read_text())
        except Exception:
            print("No recent readings from either source and nothing published before", file=sys.stderr)
            return 1
        stations = [{**s, "fresh": False, "band": None, "band_label": None, "driver": None} for s in stations]

    stations.sort(key=lambda s: (s["band"] is None, -(s["band"] or 0), s["name"]))
    regions = {r: summarise([s for s in stations if s["region"] == r]) for r in ("IE", "NI")}
    live = {
        "generated_utc": previous.get("generated_utc", status["checked_utc"]),
        "hour_utc": previous.get("hour_utc", now.strftime("%Y-%m-%dT%H:00Z")),
        "index": {"name": "European Air Quality Index", "bands": BANDS, "thresholds_ugm3": EAQI,
                  "url": "https://airindex.eea.europa.eu/AQI"},
        "sources": {
            "IE": {"name": "EPA Ireland via the European Environment Agency", "licence": "CC BY 4.0",
                   "url": "https://eeadmz1-downloads-webapp.azurewebsites.net/"},
            "NI": {"name": "UK-AIR (Defra / DAERA)", "licence": "Open Government Licence v3.0",
                   "url": "https://uk-air.defra.gov.uk/"},
        },
        "summary": {"island": summarise(stations), **regions},
        "unavailable": unavailable,          # a side that couldn't be fetched this hour, and since when
        "stations": stations,
    }
    (OUT / "live.json").write_text(json.dumps(live, indent=1) + "\n")
    if outage:
        print("No recent readings from either source; page marked as not current", file=sys.stderr)
        return 1            # no history row: there is nothing to record

    stamp = now.strftime("%Y-%m-%dT%H:00Z")
    append_csv(HIST / f"hourly-{now:%Y-%m}.csv",
               ["hour_utc", "region", "reporting"] + [b.lower().replace(" ", "_") for b in BANDS],
               [[stamp, r, s["reporting"], *s["band_counts"].values()]
                for r, s in (("ALL", live["summary"]["island"]), ("IE", regions["IE"]), ("NI", regions["NI"]))])
    append_csv(HIST / f"stations-{now:%Y-%m}.csv",
               ["hour_utc", "station", "region", "reading_utc", "band", "driver"] + list(EAQI),
               [[stamp, s["id"], s["region"], s["time_utc"], s["band"], s["driver"]] + [s["values"].get(p, "") for p in EAQI]
                for s in stations if s["band"] is not None])
    write_history(now)
    isl = live["summary"]["island"]
    print(f"{stamp}: {isl['reporting']} stations reporting (IE {regions['IE']['reporting']}, "
          f"NI {regions['NI']['reporting']}); {isl['good_or_fair']} good or fair")
    return 0


if __name__ == "__main__":
    sys.exit(main())
