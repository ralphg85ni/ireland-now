"""Fewer children, Ireland: Junior Infants intake against births.

National figures come from the CSO's education and births tables (PxStat API, CC BY 4.0):
  EDA42   pupils by class (Junior Infants to 6th class), every year since 1999/2000
  ED104   mainstream primary schools by number of pupils
  VSA16   births by county, final, to the latest finalised year
  VSAS12  births registered by local authority, provisional, for the newest year

Counties need the Department of Education's per-school files (class breakdowns from 2020/21),
which are added separately; until then Ireland is shown as a whole.
Called from pipelines/fewer_children.py.
"""
from __future__ import annotations

import itertools
import json
import urllib.request

CSO = "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/{}/JSON-stat/2.0/en"
UA = {"User-Agent": "ireland-now (+https://irelandnow.org)"}
CLASSES = ["Junior infants", "Senior infants", "1st class", "2nd class", "3rd class", "4th class", "5th class", "6th class"]
LABELS = ["Junior Infants", "Senior Infants", "1st", "2nd", "3rd", "4th", "5th", "6th"]
BANDS = ["Less than 50 pupils", "50-99 pupils", "100-199 pupils", "200-299 pupils", "300-499 pupils", "500 pupils and over"]
BAND_LABELS = ["Under 50", "50–99", "100–199", "200–299", "300–499", "500+"]
FIRST_YEAR = 2009      # same window as Northern Ireland


def cube(table: str) -> list[dict]:
    """A CSO JSON-stat 2.0 table as rows of {dimension label: category label, "value": v}."""
    with urllib.request.urlopen(urllib.request.Request(CSO.format(table), headers=UA), timeout=90) as r:
        d = json.load(r)
    names = [d["dimension"][k].get("label", k) for k in d["id"]]
    cats = []
    for k in d["id"]:
        c = d["dimension"][k]["category"]
        order = sorted(c["index"], key=c["index"].get) if isinstance(c["index"], dict) else c["index"]
        cats.append([c["label"][o] for o in order])
    vals = d["value"]
    rows = []
    for i, combo in enumerate(itertools.product(*cats)):
        v = vals.get(str(i)) if isinstance(vals, dict) else vals[i]
        rows.append({**dict(zip(names, combo)), "_ids": combo, "value": v})
    return rows


def pick(rows, **want):
    """Rows whose category labels include every wanted value (dimension names vary between tables)."""
    return [r for r in rows if all(v in r["_ids"] for v in want.values())]


def year_of(label: str) -> int:
    return int(str(label)[:4])


def ireland(cache, summarise, school_year, size_bands) -> dict:
    from fewer_children import outlook     # shared method with Northern Ireland

    pupils = cube("EDA42")
    by_class = {c: {} for c in CLASSES}
    for r in pupils:
        if "All ages" in r["_ids"] and r["value"] is not None:
            for c in CLASSES:
                if c in r["_ids"]:
                    by_class[c][year_of(next(x for x in r["_ids"] if "-" in str(x) and str(x)[:4].isdigit()))] = int(r["value"])
    years = sorted(y for y in by_class[CLASSES[0]] if y >= FIRST_YEAR)
    if len(years) < 5:
        raise RuntimeError("CSO EDA42 returned too few years")
    intake = {y: by_class[CLASSES[0]][y] for y in years}
    total = {y: sum(by_class[c].get(y, 0) for c in CLASSES) for y in years}

    schools = cube("ED104")
    band = {}
    for r in pick(schools, s="Mainstream Primary Schools"):
        if r["value"] is None:
            continue
        yr = year_of(next(x for x in r["_ids"] if "-" in str(x) and str(x)[:4].isdigit()))
        for b in ["All pupils", *BANDS]:
            if b in r["_ids"]:
                band.setdefault(yr, {})[b] = int(r["value"])

    births = {}
    for r in pick(cube("VSA16"), area="State", stat="All Births"):
        if r["value"] is not None:
            births[int(next(x for x in r["_ids"] if str(x).isdigit()))] = int(r["value"])
    try:   # newest year, provisional, from registrations by local authority
        for r in pick(cube("VSAS12"), area="Ireland", stat="Births Registered"):
            y = int(next(x for x in r["_ids"] if str(x).isdigit()))
            if r["value"] is not None and y not in births:
                births[y] = int(r["value"])
    except Exception:
        pass

    ratio, ahead = outlook(intake, births, 0.5)
    last = years[-1]
    peak = max(intake, key=intake.get)
    whole = {
        "name": "Ireland",
        "intake": [intake[y] for y in years],
        "pupils": [total[y] for y in years],
        "schools": [band.get(y, {}).get("All pupils") for y in years],
        "small_schools": [(band[y][BANDS[0]] + band[y][BANDS[1]]) if y in band else None for y in years],
        "intake_under_10": None,
        "year_groups": [by_class[c][last] for c in CLASSES],
        "sizes": [band.get(last, {}).get(b, 0) for b in BANDS],
        "peak": {"year": school_year(peak), "intake": intake[peak]},
        "births": {str(k): v for k, v in sorted(births.items()) if k >= 2009},
        "outlook": {"ratio": ratio, "years": [school_year(y) for y in ahead], "intake": list(ahead.values())},
        "places": {"years": [], "approved": [], "actual": []},
    }
    print(f"  IE {school_year(years[0])} to {school_year(last)}: Junior Infants {intake[last]:,}; births to {max(births)}")
    return {
        "label": "Ireland", "entry_class": "Junior Infants", "area_kind": "county",
        "class_labels": LABELS, "size_bands": BAND_LABELS,
        "small_threshold": 100,
        "small_label": "under 100 pupils",
        "years": [school_year(y) for y in years],
        "total": whole, "areas": {},
        "notes": "Counties are being added from the Department of Education's school-level files.",
        "sources": [
            {"name": "CSO, primary pupils by class (EDA42) and schools by size (ED104), from Department of Education data",
             "url": "https://data.cso.ie/", "licence": "CC BY 4.0"},
            {"name": "CSO, births (VSA16, final; VSAS12, provisional)", "url": "https://data.cso.ie/", "licence": "CC BY 4.0"},
        ],
    }
