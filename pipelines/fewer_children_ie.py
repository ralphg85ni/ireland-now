"""Fewer children, Ireland: Junior Infants intake against births.

National figures come from the CSO's education and births tables (PxStat API, CC BY 4.0):
  EDA42   pupils by class (Junior Infants to 6th class), every year since 1999/2000
  ED104   mainstream primary schools by number of pupils
  VSA16   births by county, final, to the latest finalised year
  VSAS12  births registered by local authority, provisional, for the newest year

Counties come from the Department of Education's per-school files ("Data on Individual
Schools"), which break enrolment down by class only from 2020/21. gov.ie's website refuses
automated requests, so the files' addresses (on assets.gov.ie, which allows them) are listed in
DE_FILES below: add each new year's link by hand when it is published.

Those files don't count classes the same way as the CSO from year to year (from 2025/26 they
spread special-class pupils across the classes), so each county's Junior Infants and class figures
are its share of the per-school total, scaled to the CSO's national figure for that year.
Called from pipelines/fewer_children.py.
"""
from __future__ import annotations

import io
import itertools
import json
import re
import sys
import urllib.request

import openpyxl

CSO = "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/{}/JSON-stat/2.0/en"
UA = {"User-Agent": "ireland-now (+https://irelandnow.org)"}
CLASSES = ["Junior infants", "Senior infants", "1st class", "2nd class", "3rd class", "4th class", "5th class", "6th class"]
LABELS = ["Junior Infants", "Senior Infants", "1st", "2nd", "3rd", "4th", "5th", "6th"]
BANDS = ["Less than 50 pupils", "50-99 pupils", "100-199 pupils", "200-299 pupils", "300-499 pupils", "500 pupils and over"]
BAND_LABELS = ["Under 50", "50–99", "100–199", "200–299", "300–499", "500+"]
FIRST_YEAR = 2009      # same window as Northern Ireland
SMALL = 100            # matches the CSO's size bands
# Department of Education, primary schools enrolment figures (start year: file). Add new years here.
DE_FILES = {
    2020: "https://assets.gov.ie/static/documents/primary-schools-20202021.xlsx",
    2021: "https://assets.gov.ie/static/documents/primary-schools-20212022.xlsx",
    2022: "https://assets.gov.ie/static/documents/primary-schools-20222023.xlsx",
    2023: "https://assets.gov.ie/static/documents/primary-schools-20232024.xlsx",
    2024: "https://assets.gov.ie/static/documents/09fe3ad4/Data_on_Individual_Schools_Mainstream_2024_25.xlsx",
    2025: "https://assets.gov.ie/static/documents/8e1b86ab/Data_on_Individual_Schools_Mainstream..xlsx",
}
DE_PAGE = "https://www.gov.ie/en/department-of-education/collections/primary-schools-enrolment-figures/"
FILE_CLASSES = ["Junior Infants", "Senior Infants", "First Class", "Second Class", "Third Class",
                "Fourth Class", "Fifth Class", "Sixth Class"]
COUNTIES = ["Carlow", "Cavan", "Clare", "Cork", "Donegal", "Dublin", "Galway", "Kerry", "Kildare", "Kilkenny",
            "Laois", "Leitrim", "Limerick", "Longford", "Louth", "Mayo", "Meath", "Monaghan", "Offaly",
            "Roscommon", "Sligo", "Tipperary", "Waterford", "Westmeath", "Wexford", "Wicklow"]


def county_of(area: str) -> str | None:
    """CSO births areas (old and new local authorities) to the 26 counties."""
    a = re.sub(r"\s+", " ", area).replace("Dún", "Dun").strip()
    if a in ("Dublin City", "Dun Laoghaire Rathdown", "Fingal", "South Dublin") or a.startswith(("Dublin City ",
             "Dun Laoghaire", "Fingal ", "South Dublin ")):
        return "Dublin"
    for c in COUNTIES:
        if a == c or a.startswith(c + " ") or a in (f"North {c}", f"South {c}"):
            return c
    return None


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


def get(url: str, cache) -> bytes:
    from fewer_children import get as shared_get
    return shared_get(url, cache)


def per_school(cache) -> dict[int, dict[str, dict]]:
    """{start year: {roll number: {"county", "classes": [8], "total"}}} from the DE files."""
    out = {}
    for y, url in sorted(DE_FILES.items()):
        wb = openpyxl.load_workbook(io.BytesIO(get(url, cache)), read_only=True, data_only=True)
        ws = next(w for w in wb.worksheets if "standard" in w.title.lower())
        rows = ws.iter_rows(values_only=True)
        h = None
        schools = {}
        for r in rows:
            if h is None:
                if r and "Roll Number" in [str(c or "").strip() for c in r]:
                    h = [str(c or "").strip() for c in r]
                    ix = {k: h.index(k) for k in ("Roll Number", "County Description")}
                    cls = [h.index(c) for c in FILE_CLASSES]
                    tot = next(i for i, c in enumerate(h) if c in ("Enrolment per Return", "Total"))
                continue
            if not r or not r[ix["Roll Number"]]:
                continue
            n = lambda v: int(v) if isinstance(v, (int, float)) else 0
            schools[str(r[ix["Roll Number"]]).strip()] = {
                "county": str(r[ix["County Description"]]).strip().title(),
                "classes": [n(r[i]) for i in cls], "total": n(r[tot])}
        out[y] = schools
    return out


def county_births() -> dict[str, dict[int, int]]:
    births: dict[str, dict[int, int]] = {}
    for r in cube("VSA16"):
        if "All Births" not in r["_ids"] or r["value"] is None:
            continue
        area = next((c for c in (county_of(str(x)) for x in r["_ids"]) if c), None)
        if area:
            y = int(next(x for x in r["_ids"] if str(x).isdigit()))
            births.setdefault(area, {})
            births[area][y] = births[area].get(y, 0) + int(r["value"])
    try:
        newer: dict[str, dict[int, int]] = {}
        for r in cube("VSAS12"):
            if "Births Registered" not in r["_ids"] or r["value"] is None:
                continue
            la = next((str(x) for x in r["_ids"] if "Council" in str(x)), None)
            area = county_of(re.sub(r" (City & County|County|City) Council$", "", la.replace("  ", " "))) if la else None
            if area:
                y = int(next(x for x in r["_ids"] if str(x).isdigit()))
                newer.setdefault(area, {})
                newer[area][y] = newer[area].get(y, 0) + int(r["value"])
        for area, ys in newer.items():
            for y, v in ys.items():
                births.setdefault(area, {}).setdefault(y, v)    # final figures win
    except Exception as e:
        print(f"  IE provisional county births skipped: {e}", file=sys.stderr)
    return births


def counties(cache, school_year, cso_class: dict[str, dict[int, int]], outlook) -> dict:
    files = per_school(cache)
    births = county_births()
    years = sorted(files)
    # Scale each county's class counts to the CSO national figure for that year and class.
    scale = {y: [cso_class[c].get(y, 0) / max(1, sum(s["classes"][i] for s in files[y].values()))
                 for i, c in enumerate(CLASSES)] for y in years}
    out = {}
    for county in COUNTIES:
        sch = {y: [s for s in files[y].values() if s["county"] == county] for y in years}
        cls = {y: [sum(s["classes"][i] for s in sch[y]) * scale[y][i] for i in range(8)] for y in years}
        intake = {y: round(cls[y][0]) for y in years}
        open_ = {y: [s for s in sch[y] if s["total"] > 0] for y in years}
        last = years[-1]
        b = births.get(county, {})
        ratio, ahead = outlook(intake, b, 0.5)
        peak = max(intake, key=intake.get)
        out[county] = {
            "name": county,
            "years": [school_year(y) for y in years],
            "intake": [intake[y] for y in years],
            "pupils": [sum(s["total"] for s in open_[y]) for y in years],
            "schools": [len(open_[y]) for y in years],
            "small_schools": [sum(1 for s in open_[y] if s["total"] < SMALL) for y in years],
            "intake_under_10": [sum(1 for s in open_[y] if s["classes"][0] < 10) for y in years],
            "year_groups": [round(v) for v in cls[last]],
            "sizes": [sum(1 for s in open_[last] if lo <= s["total"] <= hi) for lo, hi in
                      ((0, 49), (50, 99), (100, 199), (200, 299), (300, 499), (500, 10**6))],
            "peak": {"year": school_year(peak), "intake": intake[peak]},
            "births": {str(k): v for k, v in sorted(b.items()) if k >= 2009},
            "outlook": {"ratio": ratio, "years": [school_year(y) for y in ahead], "intake": list(ahead.values())},
            "places": {"years": [], "approved": [], "actual": []},
        }
    total = sum(out[c]["intake"][-1] for c in out)
    print(f"  IE counties {school_year(years[0])} to {school_year(years[-1])}: Junior Infants {total:,} across 26 counties")
    return out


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
    try:
        areas = counties(cache, school_year, by_class, outlook)
    except Exception as e:     # keep the national view if the county files fail
        print(f"  IE counties failed: {e}", file=sys.stderr)
        areas = {}
    return {
        "label": "Ireland", "entry_class": "Junior Infants", "area_kind": "county",
        "class_labels": LABELS, "size_bands": BAND_LABELS,
        "small_threshold": SMALL,
        "small_label": "under 100 pupils",
        "years": [school_year(y) for y in years],
        "total": whole, "areas": areas,
        "sources": [
            {"name": "CSO, primary pupils by class (EDA42) and schools by size (ED104), from Department of Education data",
             "url": "https://data.cso.ie/", "licence": "CC BY 4.0"},
            {"name": "CSO, births (VSA16, final; VSAS12, provisional)", "url": "https://data.cso.ie/", "licence": "CC BY 4.0"},
            {"name": "Department of Education, primary schools enrolment figures (per school, from 2020/21)",
             "url": DE_PAGE, "licence": "Open data, free to reuse with attribution"},
        ],
    }
