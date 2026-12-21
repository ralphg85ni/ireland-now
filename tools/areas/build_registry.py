"""Build the island's area registry: 26 counties and Northern Ireland's 11 councils.

Run by hand when boundaries or populations change (not part of the scheduled jobs):
  pip install pyproj==3.7.1
  python tools/areas/build_registry.py NE_GEOJSON [OSI_COUNTIES_GEOJSON [OSNI_LGD_GEOJSON]]

Boundaries are only used to place river gauges and air stations in an area and draw a small
locator map.
- Ireland's 26 counties: Tailte Éireann (OSi) Counties, National Statutory Boundaries, generalised
  20 m (CC BY 4.0), from data-osi.opendata.arcgis.com (item 7ef9c5102d61424295e98505a00251ea),
  in Irish Transverse Mercator, converted here to latitude and longitude. Without that file,
  Natural Earth's counties are used.
- Northern Ireland's 11 councils: OSNI Local Government Districts 2012 (© Ordnance Survey of
  Northern Ireland, Open Government Licence; dataset item 400fbb5a35da426c8ea5524c473123ba), fetched
  as GeoJSON in latitude and longitude from OSNI's published copy (item 788895a94d604ff1940cf30fa6dd00b9):
  https://utility.arcgis.com/usrsvcs/servers/788895a94d604ff1940cf30fa6dd00b9/rest/services/A_SureStart/SureStartApplication/MapServer/5/query?where=1%3D1&outFields=LGDNAME,LGDCode&outSR=4326&f=geojson
  Without that file, Natural Earth's 26 pre-2015 districts (public domain;
  https://github.com/nvkelso/natural-earth-vector/tree/master/geojson) are merged into the councils,
  which leaves a few edges approximate.

Populations: CSO Census 2022 by county (FY001, CC BY 4.0) and NISRA mid-2024 estimates by council
(Open Government Licence v3.0).

Writes data/areas/registry.json and data/areas/shapes.json.
"""
from __future__ import annotations

import io
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "areas"
UA = {"User-Agent": "ireland-now (+https://irelandnow.org)"}
CSO = "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/FY001/JSON-stat/2.0/en"
NISRA = "https://www.nisra.gov.uk/system/files/statistics/2025-09/MYE24-POP_TOTALS.xlsx"

IE_MERGE = {"Dún Laoghaire–Rathdown": "Dublin", "Fingal": "Dublin", "South Dublin": "Dublin",
            "North Tipperary": "Tipperary", "South Tipperary": "Tipperary", "Laoighis": "Laois"}
NI_OLD = {
    "Antrim": "Antrim and Newtownabbey", "Newtownabbey": "Antrim and Newtownabbey",
    "Ards": "Ards and North Down", "North Down": "Ards and North Down",
    "Armagh": "Armagh City, Banbridge and Craigavon", "Banbridge": "Armagh City, Banbridge and Craigavon",
    "Craigavon": "Armagh City, Banbridge and Craigavon", "Belfast": "Belfast",
    "Ballymoney": "Causeway Coast and Glens", "Coleraine": "Causeway Coast and Glens",
    "Limavady": "Causeway Coast and Glens", "Moyle": "Causeway Coast and Glens",
    "Derry": "Derry City and Strabane", "Strabane": "Derry City and Strabane",
    "Fermanagh": "Fermanagh and Omagh", "Omagh": "Fermanagh and Omagh",
    "Lisburn": "Lisburn and Castlereagh", "Castlereagh": "Lisburn and Castlereagh",
    "Ballymena": "Mid and East Antrim", "Carrickfergus": "Mid and East Antrim", "Larne": "Mid and East Antrim",
    "Mid Ulster": "Mid Ulster", "Cookstown": "Mid Ulster", "Dungannon": "Mid Ulster", "Magherafelt": "Mid Ulster",
    "Newry and Mourne": "Newry, Mourne and Down", "Down": "Newry, Mourne and Down",
}
# Traditional counties each council lies in (weather warnings are issued by county).
NI_COUNTIES = {
    "Antrim and Newtownabbey": ["Antrim"], "Ards and North Down": ["Down"],
    "Armagh City, Banbridge and Craigavon": ["Armagh", "Down"], "Belfast": ["Antrim", "Down"],
    "Causeway Coast and Glens": ["Londonderry", "Antrim"], "Derry City and Strabane": ["Londonderry", "Tyrone"],
    "Fermanagh and Omagh": ["Fermanagh", "Tyrone"], "Lisburn and Castlereagh": ["Antrim", "Down"],
    "Mid and East Antrim": ["Antrim"], "Mid Ulster": ["Tyrone", "Londonderry"],
    "Newry, Mourne and Down": ["Down", "Armagh"],
}


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]+", "-", s.lower()).strip("-")


def simplify(pts, tol):
    """Douglas-Peucker on a ring of [lon, lat]."""
    if len(pts) < 5:
        return pts
    def rec(a, b):
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        best, idx = 0, None
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / ((dx * dx + dy * dy) ** .5 or 1e-12)
            if d > best:
                best, idx = d, i
        if best > tol and idx:
            return rec(a, idx)[:-1] + rec(idx, b)
        return [pts[a], pts[b]]
    # A closed ring starts and ends on the same point, which makes the line between them
    # degenerate; simplify the two halves either side of the middle point instead.
    mid = len(pts) // 2
    out = rec(0, mid)[:-1] + rec(mid, len(pts) - 1)
    return out if len(out) >= 4 else pts


def rings(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [p[0] for p in polys]          # outer rings are enough for placing points


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        return r.read()


def osi_counties(path: str) -> dict[str, list]:
    from pyproj import Transformer
    to_ll = Transformer.from_crs("EPSG:2157", "EPSG:4326", always_xy=True)
    out: dict[str, list] = {}
    for f in json.load(open(path))["features"]:
        name = f["properties"]["COUNTY"].title()
        for ring in rings(f["geometry"]):
            if len(ring) < 40:
                continue                     # skip islets: too small to matter for placing points
            ll = [list(to_ll.transform(x, y)) for x, y in ring]
            r = simplify([[round(x, 3), round(y, 3)] for x, y in ll], 0.006)
            if len(r) >= 4:
                out.setdefault(name, []).append(r)
    if len(out) != 26:
        raise SystemExit(f"OSi file has {len(out)} counties, expected 26")
    return out


def osni_councils(path: str) -> dict[str, list]:
    out: dict[str, list] = {}
    for f in json.load(open(path))["features"]:
        name = next(n for n in NI_COUNTIES if n.lower() == f["properties"]["LGDNAME"].strip().lower())
        for ring in rings(f["geometry"]):
            if len(ring) < 40:
                continue
            r = simplify([[round(x, 3), round(y, 3)] for x, y in ring], 0.006)
            if len(r) >= 4:
                out.setdefault(name, []).append(r)
    if len(out) != 11:
        raise SystemExit(f"OSNI file has {len(out)} councils, expected 11")
    return out


def main(ne_path: str, osi_path: str | None = None, osni_path: str | None = None) -> int:
    ne = json.load(open(ne_path))
    shapes: dict[str, list] = osi_counties(osi_path) if osi_path else {}
    if osni_path:
        shapes.update(osni_councils(osni_path))
    for f in ne["features"]:
        p = f["properties"]
        if p.get("adm0_a3") == "IRL":
            if osi_path:
                continue
            name = IE_MERGE.get(p["name"], p["name"])
        elif p.get("adm0_a3") == "GBR" and p.get("region") == "Northern Ireland":
            if osni_path:
                continue
            name = NI_OLD.get(p["name"])
            if not name:
                raise SystemExit(f"Unmapped NI district: {p['name']}")
        else:
            continue
        for ring in rings(f["geometry"]):
            r = simplify([[round(x, 4), round(y, 4)] for x, y in ring], 0.004)
            if len(r) >= 4:
                shapes.setdefault(name, []).append(r)

    # Populations
    d = json.loads(get(CSO))
    ids = d["id"]
    cats = [list(d["dimension"][k]["category"]["label"].values()) for k in ids]
    import itertools
    pop = {}
    for i, combo in enumerate(itertools.product(*cats)):
        if "2022" in combo and "Both sexes" in combo:
            area = next(c for c in combo if c not in ("2022", "Both sexes", "Population at Each Census"))
            pop[area] = int(d["value"][i] if isinstance(d["value"], list) else d["value"][str(i)])
    wb = openpyxl.load_workbook(io.BytesIO(get(NISRA)), read_only=True, data_only=True)
    for r in wb["Flat"].iter_rows(min_row=2, values_only=True):
        if r and r[3] == 2024 and r[4] == "Unrounded" and str(r[1]).startswith("N09"):
            name = re.sub(r"\s*&\s*", " and ", str(r[2]).strip().title()).replace("Of", "of")
            fixed = next((n for n in NI_COUNTIES if n.lower() == name.lower()), None)
            if fixed:
                pop[fixed] = int(r[5])

    areas = []
    for name in sorted(shapes):
        ni = name in NI_COUNTIES
        xs = [x for ring in shapes[name] for x, _ in ring]
        ys = [y for ring in shapes[name] for _, y in ring]
        areas.append({
            "id": slug(name), "name": name, "jurisdiction": "NI" if ni else "IE",
            "kind": "council" if ni else "county",
            "counties": NI_COUNTIES[name] if ni else [name],
            "population": pop.get(name), "population_source": "NISRA mid-2024" if ni else "CSO Census 2022",
            "bbox": [min(xs), min(ys), max(xs), max(ys)],
        })
    missing = [a["name"] for a in areas if not a["population"]]
    if len(areas) != 37 or missing:
        raise SystemExit(f"Expected 37 areas with populations; got {len(areas)}, missing population: {missing}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "registry.json").write_text(json.dumps({
        "about": "Ireland Now's 37 areas: Ireland's 26 counties and Northern Ireland's 11 councils.",
        "sources": {"boundaries_ie": ("Tailte Éireann (OSi) county boundaries, generalised 20 m, CC BY 4.0" if osi_path
                                      else "Natural Earth (public domain)"),
                    "boundaries_ni": ("OSNI Local Government Districts 2012, © Ordnance Survey of Northern Ireland, Open Government Licence"
                                      if osni_path else "Natural Earth (public domain), pre-2015 districts merged into the 11 councils"),
                    "population_ie": "CSO Census 2022 (FY001), CC BY 4.0",
                    "population_ni": "NISRA mid-2024 population estimates, Open Government Licence v3.0"},
        "areas": areas}, ensure_ascii=False, indent=1) + "\n")
    (OUT / "shapes.json").write_text(json.dumps({a["id"]: shapes[a["name"]] for a in areas}, separators=(",", ":")) + "\n")
    print(f"{len(areas)} areas; shapes {(OUT / 'shapes.json').stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
