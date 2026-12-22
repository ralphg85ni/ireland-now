"""Build data/warnings-history/ie-counties.json from Met Éireann's archive of weather warnings.

  python tools/warnings_history/build.py ARCHIVE_DIR

ARCHIVE_DIR holds the files from data.gov.ie's "archived-weather-warnings" dataset (CC BY 4.0):
  Weather_warnings_25April2012_17February2021.ods   one row per warning, a True/False column per county
  Archived_Weather_warnings_2021.ods … _2025.ods      one block of rows per warning, flags on a county-code row

Run it by hand when Met Éireann adds a year (usually early in the next one); the output is committed.

What counts: a warning "covers" a county when the county is flagged, or its province, or Ireland as a
whole. In the yearly files a warning can carry more than one flag row (an update re-listing its
counties); we count flag rows, as Met Éireann's own TOTAL row does, so our county totals match theirs
plus the province-wide and national warnings that their county columns leave out.
Years: 2013 onward (2012 starts in late April). 2013–2020 from the long file, 2021 on from the yearly ones.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "warnings-history" / "ie-counties.json"

CODES = {"CK": "Cork", "CE": "Clare", "KY": "Kerry", "LK": "Limerick", "TY": "Tipperary", "WD": "Waterford",
         "GY": "Galway", "LM": "Leitrim", "MO": "Mayo", "RN": "Roscommon", "SO": "Sligo",
         "CW": "Carlow", "DN": "Dublin", "KE": "Kildare", "KK": "Kilkenny", "LS": "Laois", "LD": "Longford",
         "LH": "Louth", "MH": "Meath", "OY": "Offaly", "WH": "Westmeath", "WX": "Wexford", "WW": "Wicklow",
         "DL": "Donegal", "CN": "Cavan", "MN": "Monaghan"}
PROVINCE = {"Munster": ["Cork", "Clare", "Kerry", "Limerick", "Tipperary", "Waterford"],
            "Connacht": ["Galway", "Leitrim", "Mayo", "Roscommon", "Sligo"],
            "Leinster": ["Carlow", "Dublin", "Kildare", "Kilkenny", "Laois", "Longford", "Louth", "Meath",
                         "Offaly", "Westmeath", "Wexford", "Wicklow"],
            "Ulster": ["Donegal", "Cavan", "Monaghan"]}
COUNTIES = sorted(CODES.values())


def kind(text: str) -> str:
    t = str(text).lower()
    if "thunder" in t:
        return "Thunderstorm"
    if "snow" in t:
        return "Snow and ice"
    if "low temp" in t or "ice" in t or "frost" in t:
        return "Low temperature and ice"
    if "high temp" in t or "heat" in t:
        return "High temperature"
    if "fog" in t:
        return "Fog"
    if "wind" in t and "rain" in t:
        return "Wind and rain"
    if "wind" in t or "gale" in t:
        return "Wind"
    if "rain" in t:
        return "Rain"
    return "Other"


def level(text: str) -> str | None:
    t = str(text).lower()
    for w in ("red", "orange", "yellow"):
        if w in t:
            return w
    return None


def long_file(path: Path):
    """2012-04-25 to 2021-02-17: tidy, one row per warning."""
    df = pd.read_excel(path, engine="odf")
    for _, r in df.iterrows():
        t = pd.to_datetime(r["Issue Time"], errors="coerce")
        if pd.isna(t) or not 2013 <= t.year <= 2020:
            continue
        hit = set()
        for c in COUNTIES:
            if bool(r.get(c)) or (c == "Tipperary" and bool(r.get("Tipperary SR"))):
                hit.add(c)
        for p, kids in PROVINCE.items():
            if bool(r.get(p)):
                hit.update(kids)
        if hit:
            yield t.year, level(r["Warning Colour"]) or "yellow", kind(r["Warning Element"]), hit


def year_file(path: Path, year: int):
    """One block of rows per warning. Each block starts at a row with a date in the first column;
    the level is a 1 in the Yellow/Orange/Red columns somewhere in or just before the block, and the
    counties are 1s on one (sometimes more) flag rows."""
    df = pd.read_excel(path, engine="odf", sheet_name=str(year), header=None)
    hdr = [str(v).strip() for v in df.iloc[1]]
    prov_row = [str(v).strip() for v in df.iloc[0]]
    col = {h: i for i, h in enumerate(hdr) if h in CODES or h in ("Yellow", "Orange", "Red", "Ireland")}
    # each "All" column belongs to the province named above it (or the nearest label to its left)
    alls = {}
    for i, h in enumerate(hdr):
        if h == "All":
            p = next((prov_row[j] for j in range(i, -1, -1) if prov_row[j] in PROVINCE), None)
            if p:
                alls[i] = p
    N = df.apply(pd.to_numeric, errors="coerce").fillna(0)
    lv_cols = [col["Yellow"], col["Orange"], col["Red"]]
    county_cols = {col[k]: v for k, v in CODES.items()}
    flag_cols = list(county_cols) + list(alls) + [col["Ireland"]]

    def is_total(i):
        return str(df.iat[i, 0]).strip().upper() == "TOTAL" or N.iloc[i, flag_cols].max() > 1

    def is_start(i):
        v = df.iat[i, 0]
        return isinstance(v, pd.Timestamp) or bool(re.match(r"20\d\d-\d\d-\d\d", str(v)))

    starts = [i for i in range(2, len(df)) if is_start(i)]
    for n, a in enumerate(starts):
        b = starts[n + 1] if n + 1 < len(starts) else len(df)
        # the level marker: inside the block, else on the row just before it (some years put it there)
        marks = []
        for i in range(a, b):
            if is_total(i):
                continue
            for j, w in zip(lv_cols, ("yellow", "orange", "red")):
                if N.iat[i, j] == 1:
                    marks.append(w)
        if not marks and a - 1 >= 2 and not is_total(a - 1):
            marks = [w for j, w in zip(lv_cols, ("yellow", "orange", "red")) if N.iat[a - 1, j] == 1]
        lv = max(marks, key=("yellow", "orange", "red").index) if marks else "yellow"
        # the type: "Type: …" text if present, else the element in column 1
        tx = next((str(df.iat[i, 2]) for i in range(a, b) if str(df.iat[i, 2]).startswith("Type")), str(df.iat[a, 1]))
        k = kind(tx)
        for i in range(a, b):
            if is_total(i):
                continue
            hit = {county_cols[j] for j in county_cols if N.iat[i, j] == 1}
            for j, p in alls.items():
                if N.iat[i, j] == 1:
                    hit.update(PROVINCE[p])
            if N.iat[i, col["Ireland"]] == 1:
                hit.update(COUNTIES)
            if hit:
                yield year, lv, k, hit


def main(archive: Path) -> int:
    rows = []
    rows += list(long_file(archive / "Weather_warnings_25April2012_17February2021.ods"))
    for f in sorted(archive.glob("Archived_Weather_warnings_20*.ods")):
        y = int(re.search(r"(20\d\d)", f.name).group(1))
        got = list(year_file(f, y))
        print(f"{y}: {len(got)} flag rows")
        rows += got
    years = sorted({r[0] for r in rows})
    per = {c: {str(y): {"total": 0, "orange": 0, "red": 0} for y in years} for c in COUNTIES}
    types = {c: Counter() for c in COUNTIES}
    recent = set(years[-5:])
    for y, lv, k, hit in rows:
        for c in hit:
            p = per[c][str(y)]
            p["total"] += 1
            if lv in ("orange", "red"):
                p[lv] += 1
            if y in recent:
                types[c][k] += 1
    out = {
        "about": "Weather warnings covering each county, per year, counted from Met Éireann's archive. "
                 "A warning covers a county when the county, its province or all of Ireland is named.",
        "source": "Met Éireann, archived weather warnings, via data.gov.ie (CC BY 4.0)",
        "source_url": "https://data.gov.ie/dataset/archived-weather-warnings",
        "years": years,
        "types_years": [min(recent), max(recent)],
        "counties": {c: {"years": per[c], "types": dict(types[c].most_common())} for c in COUNTIES},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    last = str(years[-1])
    top = sorted(COUNTIES, key=lambda c: -per[c][last]["total"])
    print(f"Years {years[0]}–{years[-1]}. {last}: most {top[0]} ({per[top[0]][last]['total']}), "
          f"fewest {top[-1]} ({per[top[-1]][last]['total']}). Wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
