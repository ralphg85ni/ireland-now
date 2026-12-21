"""Fewer children: primary school intake against births, north and south.

Northern Ireland
  Department of Education school census, school-level primary data, every year since 2009/10
  (P1 = "Year 1"), plus the available-places files (approved vs actual enrolment).
  NISRA Registrar General annual report, births by Local Government District (mother's home).
Ireland
  CSO pupils by class, schools by size and births (pipelines/fewer_children_ie.py).
  Counties follow from the Department of Education's per-school files.

Output: data/fewer-children/data.json. Runs monthly; the files only change once a year.

  python pipelines/fewer_children.py [--cache DIR]     (--cache keeps downloads between runs)
"""
from __future__ import annotations

import io
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "fewer-children"
UA = {"User-Agent": "ireland-now (+https://irelandnow.org)"}
DE = "https://www.education-ni.gov.uk"
DE_ARTICLE = DE + "/articles/school-enrolments-school-level-data"
# Publications the article doesn't link (one has a typo in its address).
DE_EXTRA = ["/publications/school-enrolment-school-level-date-202021"]
NISRA = "https://www.nisra.gov.uk"
SMALL = 105        # DE's Sustainable Schools Policy: minimum rural primary enrolment (P1-P7)
SIZE_BANDS = [(0, 49, "Under 50"), (50, 104, "50–104"), (105, 199, "105–199"),
              (200, 299, "200–299"), (300, 499, "300–499"), (500, 10**6, "500+")]

NI_COUNCILS = {
    "ANTRIM AND NEWTOWNABBEY": "Antrim and Newtownabbey", "ARDS AND NORTH DOWN": "Ards and North Down",
    "ARMAGH CITY, BANBRIDGE AND CRAIGAVON": "Armagh City, Banbridge and Craigavon", "BELFAST": "Belfast",
    "CAUSEWAY COAST AND GLENS": "Causeway Coast and Glens", "DERRY CITY AND STRABANE": "Derry City and Strabane",
    "FERMANAGH AND OMAGH": "Fermanagh and Omagh", "LISBURN AND CASTLEREAGH": "Lisburn and Castlereagh",
    "MID AND EAST ANTRIM": "Mid and East Antrim", "MID ULSTER": "Mid Ulster",
    "NEWRY, MOURNE AND DOWN": "Newry, Mourne and Down",
}
# The 26 pre-2015 councils, for schools that closed before the files carried the new ones.
OLD_TO_NEW = {
    "ANTRIM": "Antrim and Newtownabbey", "NEWTOWNABBEY": "Antrim and Newtownabbey",
    "ARDS": "Ards and North Down", "NORTH DOWN": "Ards and North Down",
    "ARMAGH": "Armagh City, Banbridge and Craigavon", "BANBRIDGE": "Armagh City, Banbridge and Craigavon",
    "CRAIGAVON": "Armagh City, Banbridge and Craigavon", "BELFAST": "Belfast",
    "BALLYMONEY": "Causeway Coast and Glens", "COLERAINE": "Causeway Coast and Glens",
    "LIMAVADY": "Causeway Coast and Glens", "MOYLE": "Causeway Coast and Glens",
    "DERRY": "Derry City and Strabane", "LONDONDERRY": "Derry City and Strabane", "STRABANE": "Derry City and Strabane",
    "FERMANAGH": "Fermanagh and Omagh", "OMAGH": "Fermanagh and Omagh",
    "LISBURN": "Lisburn and Castlereagh", "CASTLEREAGH": "Lisburn and Castlereagh",
    "BALLYMENA": "Mid and East Antrim", "CARRICKFERGUS": "Mid and East Antrim", "LARNE": "Mid and East Antrim",
    "COOKSTOWN": "Mid Ulster", "DUNGANNON": "Mid Ulster", "MAGHERAFELT": "Mid Ulster",
    "NEWRY AND MOURNE": "Newry, Mourne and Down", "NEWRY & MOURNE": "Newry, Mourne and Down", "DOWN": "Newry, Mourne and Down",
}


def get(url: str, cache: Path | None = None) -> bytes:
    """Download a page or file. Pass cache only for data files, which never change once published."""
    f = cache / re.sub(r"[^A-Za-z0-9._-]+", "_", urllib.parse.unquote(url.rsplit("/", 1)[-1]))[-120:] if cache else None
    if f and f.exists():
        return f.read_bytes()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        body = r.read()
    if f:
        f.write_bytes(body)
    return body


def num(v) -> int:
    """Census counts; DE suppresses small numbers with * or #, counted here as zero."""
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return 0


def school_year(start: int) -> str:
    return f"{start}/{str(start + 1)[2:]}"


# ---------------------------------------------------------------- Northern Ireland: DE files
def de_files(cache) -> dict[int, dict[str, str]]:
    """{start year: {"school": url, "places": url}} for every published year."""
    art = get(DE_ARTICLE).decode("utf-8", "replace")
    pubs = set(re.findall(r'href="(/publications/school-enrolments?-school-level-dat[ae]-\d+)"', art)) | set(DE_EXTRA)
    out: dict[int, dict[str, str]] = {}
    for p in sorted(pubs):
        try:
            html = get(DE + p).decode("utf-8", "replace")
        except Exception as e:
            print(f"  skipped {p}: {e}", file=sys.stderr)
            continue
        links = set(re.findall(r'href="([^"]+\.(?:xlsx|xls))"', html, re.I))
        for l in links:
            name = urllib.parse.unquote(l.rsplit("/", 1)[-1]).lower()
            if "primary" not in name or "post" in name:
                continue
            code = re.search(r"(\d+)$", p).group(1)
            start = int(code[:4]) if len(code) in (6, 8) else 2000 + int(code[:2])
            kind = "places" if "available" in name else "school"
            out.setdefault(start, {})[kind] = l if l.startswith("http") else DE + l
    return out


def header_row(ws, pattern: str, limit: int = 15):
    for i, row in enumerate(ws.iter_rows(max_row=limit, values_only=True)):
        cells = [str(c).strip().lower() if c is not None else "" for c in row]
        if any(re.search(pattern, c) for c in cells):
            return i, cells
    raise ValueError(f"no header matching {pattern!r} in {ws.title}")


def is_ref(v) -> bool:
    return str(v).strip().isdigit() and len(str(v).strip()) == 7


def read_school_file(body: bytes) -> tuple[dict, dict]:
    """Returns ({ref: [P1..P7]}, {ref: {"council": new council or None, "old": old council}})."""
    wb = openpyxl.load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    ws = next(w for w in wb.worksheets if "enrol" in w.title.lower())
    hi, h = header_row(ws, r"year ?1$")
    # Newer files repeat Year 1-7 for mainstream, specialist provision and total; the last is the total.
    cols = [[j for j, c in enumerate(h) if re.search(rf"year ?{n}$", c)][-1] for n in range(1, 8)]
    years = {}
    for r in ws.iter_rows(min_row=hi + 2, values_only=True):
        if r and r[0] is not None and is_ref(r[0]):
            years[str(r[0]).strip()] = [num(r[j]) for j in cols]
    ws = next(w for w in wb.worksheets if w.title.lower().startswith("ref"))
    hi, h = header_row(ws, r"^(de(ni)? ?ref|inst_ref)")
    new_col = next((j for j, c in enumerate(h) if "council" in c and ("14" in c or "2014" in c)), None)
    any_col = next(j for j, c in enumerate(h) if "council" in c)
    ref = {}
    for r in ws.iter_rows(min_row=hi + 2, values_only=True):
        if r and r[0] is not None and is_ref(r[0]):
            val = str(r[new_col if new_col is not None else any_col] or "").strip().upper()
            val = re.sub(r"\s*&\s*", " AND ", val)
            ref[str(r[0]).strip()] = {"council": NI_COUNCILS.get(val), "old": val}
    return years, ref


def read_places_file(body: bytes) -> dict[str, tuple[int, int, int]]:
    """{ref: (approved enrolment, actual enrolment, available places)}. The page uses approved minus
    actual: DE's own available-places column is suppressed for a varying number of schools each
    year (25 to 324), so its totals can't be compared over time."""
    wb = openpyxl.load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    hi, h = header_row(ws, r"approved")
    a = next(j for j, c in enumerate(h) if "approved" in c)
    b = next(j for j, c in enumerate(h) if "actual" in c)
    c = next(j for j, c in enumerate(h) if "available" in c)
    out = {}
    for r in ws.iter_rows(min_row=hi + 2, values_only=True):
        if r and r[0] is not None and is_ref(r[0]):
            out[str(r[0]).strip()] = (num(r[a]), num(r[b]), num(r[c]))
    return out


# ---------------------------------------------------------------- Northern Ireland: NISRA births
def nisra_births(cache) -> tuple[dict[str, dict[int, int]], str]:
    """{area: {year: births}} for NI and each council, from the latest Registrar General report."""
    this = datetime.now(timezone.utc).year
    for y in range(this, this - 4, -1):
        page = f"{NISRA}/publications/registrar-general-annual-report-{y}-births"
        try:
            html = get(page).decode("utf-8", "replace")
        except Exception:
            continue
        m = re.search(r'href="([^"]+Births_Tables_\d{4}\.xlsx)"', html, re.I)
        if not m:
            continue
        url = m.group(1) if m.group(1).startswith("http") else NISRA + m.group(1)
        wb = openpyxl.load_workbook(io.BytesIO(get(url, cache)), read_only=True, data_only=True)
        ws = next(w for w in wb.worksheets if w.title.strip().lower() == "table 3.15b")
        hi, h = header_row(ws, r"live births")
        cols = {int(re.search(r"(\d{4})", c).group(1)): j for j, c in enumerate(h) if c.startswith("live births")}
        out: dict[str, dict[int, int]] = {}
        for r in ws.iter_rows(min_row=hi + 2, values_only=True):
            if not r or not r[0]:
                continue
            name = re.sub(r"\s*&\s*", " AND ", str(r[0]).strip().upper())
            area = "Northern Ireland" if name == "NORTHERN IRELAND" else NI_COUNCILS.get(name)
            if area:
                out[area] = {yr: num(r[j]) for yr, j in cols.items()}
        return out, page
    raise RuntimeError("Couldn't find a NISRA Registrar General births report")


# ---------------------------------------------------------------- shared analysis
def outlook(intake: dict[int, int], births: dict[int, int], w_old: float = 0.5, calib_years: int = 6):
    """Intake expected from births already registered.

    A class starting school in autumn of year Y is mostly children born in Y-5 and Y-4.
    Each area's ratio of intake to those births over recent years scales the estimate, so
    migration and school choice are assumed to carry on as they have.
    Returns (ratio, {start year: expected intake}).
    """
    exp = lambda y: w_old * births[y - 5] + (1 - w_old) * births[y - 4]
    years = [y for y in sorted(intake) if y - 5 in births and y - 4 in births][-calib_years:]
    if len(years) < 3:
        return None, {}
    ratio = sum(intake[y] for y in years) / sum(exp(y) for y in years)
    last = max(intake)
    ahead = {y: round(exp(y) * ratio) for y in range(last + 1, max(births) + 5) if y - 5 in births and y - 4 in births}
    return round(ratio, 3), ahead


def summarise(name: str, years: list[int], schools_by_year: dict[int, dict[str, list[int]]],
              places: dict[int, dict[str, tuple[int, int]]], births: dict[int, int], w_old: float) -> dict:
    intake = {y: sum(v[0] for v in schools_by_year[y].values()) for y in years}
    pupils = {y: sum(sum(v) for v in schools_by_year[y].values()) for y in years}
    open_ = {y: [s for s in schools_by_year[y].values() if sum(s) > 0] for y in years}
    last = years[-1]
    sizes = [sum(1 for s in open_[last] if lo <= sum(s) <= hi) for lo, hi, _ in SIZE_BANDS]
    ratio, ahead = outlook(intake, births, w_old) if births else (None, {})
    pl = {y: tuple(sum(v[i] for v in places[y].values()) for i in range(3)) for y in sorted(places) if places[y]}
    peak_year = max(intake, key=intake.get)
    return {
        "name": name,
        "intake": [intake[y] for y in years],
        "pupils": [pupils[y] for y in years],
        "schools": [len(open_[y]) for y in years],
        "small_schools": [sum(1 for s in open_[y] if sum(s) < SMALL) for y in years],
        "intake_under_10": [sum(1 for s in open_[y] if s[0] < 10) for y in years],
        "year_groups": [sum(s[i] for s in schools_by_year[last].values()) for i in range(7)],
        "sizes": sizes,
        "peak": {"year": school_year(peak_year), "intake": intake[peak_year]},
        "births": {str(k): v for k, v in sorted(births.items())},
        "outlook": {"ratio": ratio, "years": [school_year(y) for y in ahead], "intake": list(ahead.values())},
        "places": {"years": [school_year(y) for y in pl], "approved": [v[0] for v in pl.values()],
                   "actual": [v[1] for v in pl.values()]},
    }


# ---------------------------------------------------------------- Northern Ireland: build
def northern_ireland(cache) -> dict:
    files = de_files(cache)
    years = sorted(y for y in files if "school" in files[y])
    if len(years) < 5:
        raise RuntimeError(f"Only found {len(years)} years of DE files")
    by_year, council, old = {}, {}, {}
    places = {}
    for y in years:
        yrs, ref = read_school_file(get(files[y]["school"], cache))
        by_year[y] = yrs
        for k, v in ref.items():
            if v["council"]:
                council.setdefault(k, v["council"])     # the earliest new-council mapping wins
            old.setdefault(k, v["old"])
        if "places" in files[y]:
            places[y] = read_places_file(get(files[y]["places"], cache))
        print(f"  NI {school_year(y)}: {len(yrs)} schools, P1 {sum(v[0] for v in yrs.values()):,}")
    for k, o in old.items():
        if k not in council:
            council[k] = next((n for key, n in OLD_TO_NEW.items() if o == key), None) or \
                         next((n for key, n in OLD_TO_NEW.items() if o.startswith(key)), None)
    unmapped = sorted({old[k] for k in old if not council.get(k)})
    if unmapped:
        print(f"  NI: schools with no council mapping: {unmapped}", file=sys.stderr)
    births, births_src = nisra_births(cache)

    def subset(area):
        keep = lambda d: {k: v for k, v in d.items() if council.get(k) == area}
        return {y: keep(by_year[y]) for y in years}, {y: keep(places[y]) for y in places}

    areas = {}
    for area in sorted(NI_COUNCILS.values()):
        sy, sp = subset(area)
        areas[area] = summarise(area, years, sy, sp, births.get(area, {}), 0.5)
    whole = summarise("Northern Ireland", years, by_year, places, births["Northern Ireland"], 0.5)
    return {
        "label": "Northern Ireland", "entry_class": "P1", "area_kind": "council",
        "class_labels": [f"P{i}" for i in range(1, 8)],
        "size_bands": [b[2] for b in SIZE_BANDS],
        "small_label": "under 105 pupils, the Department of Education's minimum for a rural primary",
        "years": [school_year(y) for y in years],
        "small_threshold": SMALL,
        "total": whole, "areas": areas,
        "sources": [
            {"name": "Department of Education (NI), school enrolment school-level data", "url": DE_ARTICLE,
             "licence": "Open Government Licence v3.0"},
            {"name": "NISRA Registrar General annual report, births", "url": births_src,
             "licence": "Open Government Licence v3.0"},
        ],
    }


def main() -> int:
    cache = None
    if "--cache" in sys.argv:
        cache = Path(sys.argv[sys.argv.index("--cache") + 1])
        cache.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "data.json"
    prev = json.loads(path.read_text()) if path.exists() else {}
    out = {"size_bands": [b[2] for b in SIZE_BANDS], "jurisdictions": {}}
    status = {}
    try:
        out["jurisdictions"]["NI"] = northern_ireland(cache)
        status["NI"] = "ok"
    except Exception as e:
        print(f"Northern Ireland failed: {e}", file=sys.stderr)
        status["NI"] = f"failed: {e}"[:300]
        if "NI" in prev.get("jurisdictions", {}):
            out["jurisdictions"]["NI"] = prev["jurisdictions"]["NI"]
    try:
        from fewer_children_ie import ireland      # added once its sources are reachable
        out["jurisdictions"]["IE"] = ireland(cache, summarise, school_year, SIZE_BANDS)
        status["IE"] = "ok"
    except ModuleNotFoundError:
        status["IE"] = "not built yet"
    except Exception as e:
        print(f"Ireland failed: {e}", file=sys.stderr)
        status["IE"] = f"failed: {e}"[:300]
        if "IE" in prev.get("jurisdictions", {}):
            out["jurisdictions"]["IE"] = prev["jurisdictions"]["IE"]
    if not out["jurisdictions"]:
        return 1
    # Only rewrite (and so only commit) when the figures change.
    body = {k: v for k, v in out.items()}
    old_body = {k: v for k, v in prev.items() if k not in ("checked_utc", "status")}
    if body != old_body or prev.get("status") != status:
        out = {"checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": status, **out}
        path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
        print(f"Wrote {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)")
    else:
        print("No change")
    return 0 if all(v == "ok" or v == "not built yet" for v in status.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
