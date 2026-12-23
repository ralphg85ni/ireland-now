"""Last month vs normal: temperature, rain and sunshine against 1991–2020, north and south.

  python pipelines/climate_month.py [CACHE_DIR]

Reads data/climate/stations.json (chosen by tools/climate/pick_stations.py) and downloads:
  Met Éireann daily station files (CC BY 4.0)        https://clidata.met.ie/cli/climate_data/webdata/dly<n>.csv
  Met Office station files, Armagh and Ballypatrick   https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/
  Met Office Northern Ireland areal series            https://www.metoffice.gov.uk/pub/data/weather/uk/climate/datasets/
  (Met Office data: © Crown copyright, Open Government Licence v3.0)
Writes data/climate/months/<YYYY-MM>.json for the last three months and data/climate/index.json.

Two layers, because the sources arrive at different times:
  first look   main stations (Met Éireann's 9 with full normals), Armagh, Ballypatrick and NI as a whole,
               usually in the first days of the month;
  counties     rainfall from Met Éireann's rain gauges, usually four to six weeks after the month ends.
A month file is rewritten each run, so the county layer fills in as gauges report.

Wetter/drier means more than 110% / less than 90% of normal; warmer/colder means 0.5°C or more either way.
Normal = mean of the complete months 1991–2020, needing at least 24 of the 30 (the WMO's 80% rule).
"Since" = the most recent earlier year at least as wet/warm (or dry/cold) at that station, from its whole record.
"""
from __future__ import annotations

import calendar
import csv
import io
import json
import re
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "climate"
ME = "https://clidata.met.ie/cli/climate_data/webdata/dly{}.csv"
MO_STATION = "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/{}data.txt"
MO_REGION = "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/datasets/{}/date/Northern_Ireland.txt"
NI_STATIONS = [("armagh", "Armagh", "Armagh", 54.352, -6.649), ("ballypatrick", "Ballypatrick Forest", "Antrim", 55.181, -6.153)]
MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
NORMAL = range(1991, 2021)
MIN_YEARS = 24
UA = {"User-Agent": "irelandnow.org (hello@irelandnow.org)"}


def fetch(url, cache: Path | None):
    name = re.sub(r"[^A-Za-z0-9_.]", "_", url.split("//")[1])
    if cache and (cache / name).exists() and time.time() - (cache / name).stat().st_mtime < 6 * 3600:
        return (cache / name).read_text(encoding="latin-1")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        text = r.read().decode("latin-1")
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
        (cache / name).write_text(text, encoding="latin-1")
    time.sleep(0.3)
    return text


# ---------- turning sources into {(year, month): value} ----------
def me_monthly(text):
    """Met Éireann daily CSV → complete-month rain total, mean temperature, sunshine total."""
    i = text.index("\ndate,") + 1
    days = {}
    for r in csv.DictReader(io.StringIO(text[i:])):
        try:
            d = datetime.strptime(r["date"], "%d-%b-%Y")
        except (ValueError, KeyError):
            continue
        days.setdefault((d.year, d.month), []).append(r)
    out = {"rain": {}, "temp": {}, "sun": {}}
    for (y, m), rs in days.items():
        if len(rs) != calendar.monthrange(y, m)[1]:
            continue
        def vals(col):
            v = [(x.get(col) or "").strip() for x in rs]
            return [float(x) for x in v] if all(v) else None
        rain, tx, tn, sun = vals("rain"), vals("maxtp"), vals("mintp"), vals("sun")
        if rain is not None:
            out["rain"][(y, m)] = round(sum(rain), 1)
        if tx is not None and tn is not None:
            out["temp"][(y, m)] = round((statistics.fmean(tx) + statistics.fmean(tn)) / 2, 2)
        if sun is not None:
            out["sun"][(y, m)] = round(sum(sun), 1)
    return out


def mo_station(text):
    """Met Office station file: yyyy mm tmax tmin af rain sun, '*' estimated, '---' missing."""
    out = {"rain": {}, "temp": {}, "sun": {}, "provisional": set()}
    for line in text.splitlines():
        p = line.split()
        if len(p) < 7 or not p[0].isdigit() or not p[1].isdigit():
            continue
        y, m = int(p[0]), int(p[1])
        num = lambda s: None if "---" in s else float(s.strip("*#$"))
        tx, tn, rain, sun = num(p[2]), num(p[3]), num(p[5]), num(p[6])
        if rain is not None:
            out["rain"][(y, m)] = rain
        if tx is not None and tn is not None:
            out["temp"][(y, m)] = round((tx + tn) / 2, 2)
        if sun is not None:
            out["sun"][(y, m)] = sun
        if "Provisional" in line:
            out["provisional"].add((y, m))
    return out


def mo_region(text):
    """Met Office areal series: a year row with jan..dec columns."""
    out = {}
    for line in text.splitlines():
        p = line.split()
        if not p or not p[0].isdigit() or len(p[0]) != 4:
            continue
        y = int(p[0])
        for m in range(12):
            if m + 1 < len(p) and p[m + 1] != "---":
                try:
                    out[(y, m + 1)] = float(p[m + 1])
                except ValueError:
                    pass
    return out


# ---------- comparing one month with its normal and its record ----------
def compare(series, y, m, kind):
    """kind: 'rain' or 'sun' (ratio to normal), 'temp' (difference)."""
    v = series.get((y, m))
    if v is None:
        return None
    base = [series[(yy, m)] for yy in NORMAL if (yy, m) in series]
    if len(base) < MIN_YEARS:
        return None
    normal = statistics.fmean(base)
    past = sorted(yy for (yy, mm) in series if mm == m and yy < y)
    first = past[0] if past else y
    res = {"value": v, "normal": round(normal, 1 if kind != "temp" else 2), "years_of_record": len(past) + 1, "record_from": first}
    # sanity limits: a value this far from normal means a broken file, not weather; leave it out
    if kind == "temp" and abs(v - normal) > 8 or kind != "temp" and normal and not 0 <= v / normal <= 10:
        print(f"  left out: {kind} {v} against normal {normal:.1f} is implausible")
        return None
    if kind == "temp":
        res["diff"] = round(v - normal, 1)
        hi = v >= normal
    else:
        res["pct"] = round(v / normal * 100) if normal else None
        hi = v >= normal
    # the most recent earlier year that matched or beat it, in the same direction
    beat = [yy for yy in past if (series[(yy, m)] >= v if hi else series[(yy, m)] <= v)]
    res["direction"] = "above" if hi else "below"
    res["since"] = max(beat) if beat else None          # None: a record for this station
    return res


def station_result(meta, monthly, y, m, provisional=False):
    r = {k: meta[k] for k in ("id", "name", "county", "lat", "lon") if k in meta}
    for kind in ("temp", "rain", "sun"):
        c = compare(monthly[kind], y, m, kind)
        if c:
            r[kind] = c
    if provisional:
        r["provisional"] = True
    return r if any(k in r for k in ("temp", "rain", "sun")) else None


def standouts(results, y, m):
    """Plain sentences for the notable ones: records, or the most extreme since at least 20 years ago."""
    out = []
    name = MONTH[m - 1]
    words = {"rain": ("wettest", "driest"), "temp": ("warmest", "coldest"), "sun": ("sunniest", "dullest")}
    for r in results:
        for kind in ("rain", "temp", "sun"):
            c = r.get(kind)
            if not c:
                continue
            w = words[kind][0 if c["direction"] == "above" else 1]
            if c["since"] is None and c["years_of_record"] >= 30:
                out.append({"station": r["name"], "kind": kind, "score": 1000 + c["years_of_record"],
                            "text": f"{r['name']}: {w} {name} in its record, back to {c['record_from']}."})
            elif c["since"] is not None and y - c["since"] >= 20:
                out.append({"station": r["name"], "kind": kind, "score": y - c["since"],
                            "text": f"{r['name']}: {w} {name} since {c['since']}."})
    out.sort(key=lambda s: -s["score"])
    return out


def nice(n):
    """'BALLYSHANNON (Cathleen'S Fall)' → 'Ballyshannon (Cathleen's Fall)'; 'M.BALLINGEARY' → 'M.Ballingeary'."""
    out = []
    for w in n.split(" "):
        if w.upper() in ("II", "III", "OPW", "O.P.W.", "W.W.", "G.S."):
            out.append(w.upper().replace("O.P.W.", "OPW"))
            continue
        w = w.lower()
        out.append(re.sub(r"(^|[(.\-])([a-z])", lambda m: m.group(1) + m.group(2).upper(), w))
    return " ".join(out)


def main(cache=None):
    cache = Path(cache) if cache else None
    st = json.loads((OUT / "stations.json").read_text())
    ids = {s["id"]: s for s in st["main"] + st["rain"]}
    me = {}
    for sid in ids:
        try:
            me[sid] = me_monthly(fetch(ME.format(sid), cache))
        except Exception as e:
            print(f"  Met Éireann station {sid}: {e}")
    ni = {}
    for key, name, county, lat, lon in NI_STATIONS:
        try:
            ni[key] = (dict(id=key, name=name, county=county, lat=lat, lon=lon), mo_station(fetch(MO_STATION.format(key), cache)))
        except Exception as e:
            print(f"  Met Office {name}: {e}")
    region = {}
    for kind, var in (("temp", "Tmean"), ("rain", "Rainfall"), ("sun", "Sunshine")):
        try:
            region[kind] = mo_region(fetch(MO_REGION.format(var), cache))
        except Exception as e:
            print(f"  Met Office NI {var}: {e}")

    main_ids = [s["id"] for s in st["main"]]
    latest = max(max(me[i]["rain"]) for i in main_ids if i in me and me[i]["rain"])
    months = []
    y, m = latest
    for _ in range(3):
        months.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)

    index = []
    for y, m in sorted(months):
        mains = [station_result({**ids[i], "name": nice(ids[i]["name"])}, me[i], y, m) for i in main_ids if i in me]
        mains = [r for r in mains if r]
        ni_st = [station_result(meta, data, y, m, (y, m) in data["provisional"]) for meta, data in ni.values()]
        ni_st = [r for r in ni_st if r]
        ni_region = {k: c for k in ("temp", "rain", "sun") if k in region and (c := compare(region[k], y, m, k))}
        counties = {}
        for s in st["rain"]:
            if s["id"] not in me:
                continue
            c = compare(me[s["id"]]["rain"], y, m, "rain")
            if c:
                counties.setdefault(s["county"], []).append({"id": s["id"], "name": nice(s["name"]), "lat": s["lat"], "lon": s["lon"], **c})
        expected = {}
        for s_ in st["rain"]:
            expected[s_["county"]] = expected.get(s_["county"], 0) + 1
        county_out = {k: {"rain_pct": round(statistics.median(x["pct"] for x in v)), "stations": v,
                          "gauges_expected": expected[k], "complete": len(v) >= expected[k]} for k, v in sorted(counties.items())}
        # Counts, not an average: 9 stations aren't a national figure (Met Éireann publishes that).
        n = lambda kind, test: sum(1 for r in mains if kind in r and test(r[kind]))
        doc = {
            "month": f"{y}-{m:02d}", "label": f"{MONTH[m - 1]} {y}",
            "normal_period": "1991–2020",
            "ireland": {"stations": mains,
                        "summary": {"stations": len(mains),
                                    "wetter": n("rain", lambda c: c["pct"] > 110), "drier": n("rain", lambda c: c["pct"] < 90),
                                    "warmer": n("temp", lambda c: c["diff"] >= 0.5), "colder": n("temp", lambda c: c["diff"] <= -0.5)}},
            "northern_ireland": {"stations": ni_st, "region": ni_region or None},
            "counties": county_out, "counties_reporting": len(county_out),
            "counties_complete": sum(1 for v in county_out.values() if v["complete"]),
            "standouts": [s["text"] for s in standouts(mains + ni_st, y, m)[:6]],
            "sources": ["Met Éireann daily station data (CC BY 4.0)",
                        "Contains Met Office data © Crown copyright, Open Government Licence v3.0: Armagh and Ballypatrick Forest station data, and the Northern Ireland areal series (HadUK-Grid)"],
        }
        (OUT / "months").mkdir(parents=True, exist_ok=True)
        (OUT / "months" / f"{y}-{m:02d}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
        print(f"{doc['label']}: {len(mains)} main stations, NI stations {len(ni_st)}, NI region {'yes' if ni_region else 'no'}, "
              f"counties {len(county_out)}/26. Main stations {doc['ireland']['summary']}. " + " | ".join(doc["standouts"][:3]))

    # index: every month file we hold, newest first, with what each has
    for f in sorted((OUT / "months").glob("*.json"), reverse=True):
        d = json.loads(f.read_text())
        index.append({"month": d["month"], "label": d["label"], "main_stations": len(d["ireland"]["stations"]),
                      "ni": bool(d["northern_ireland"]["stations"] or d["northern_ireland"]["region"]),
                      "counties_reporting": d["counties_reporting"], "counties_complete": d.get("counties_complete")})
    (OUT / "index.json").write_text(json.dumps({"months": index}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
