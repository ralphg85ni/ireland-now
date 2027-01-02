"""Your area now: assemble one page per area from every card module.

  python pipelines/areas.py SITE_DIR

Reads data/areas/registry.json, shapes.json and modules.json; runs each static card module in
pipelines/area_cards/; writes into SITE_DIR (the built site, not the repo, since these change
every run and are rebuilt from the other pages' data):
  data/areas/a/<id>.json     one file per area: its cards, grouped as in modules.json
  data/areas/index.json      every area with its most pressing card, for the picker
  data/areas/map.json        simplified outlines of all 37 areas as SVG paths, for the locator map
  area/<id>/index.html       a page per area (from area/_template.html), so each has its own address
A module that fails is reported and left out; it never stops the other cards or pages.
"""
from __future__ import annotations

import html
import importlib
import json
import math
import sys
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
AREAS = DATA / "areas"
RANK = {"none": 0, "low": 1, "high": 2}


def inside(x, y, ring):
    c = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = i
    return c


@dataclass
class Ctx:
    registry: list
    shapes: dict
    site: Path
    data: Path

    def area_of(self, lat, lon, snap_km=8):
        """The area a point lies in. Points just off the simplified coastline (ports, headlands)
        snap to the nearest area within snap_km."""
        for a in self.registry:
            x0, y0, x1, y1 = a["bbox"]
            if x0 <= lon <= x1 and y0 <= lat <= y1 and any(inside(lon, lat, r) for r in self.shapes[a["id"]]):
                return a["id"]
        k = math.cos(math.radians(lat))
        best, best_d = None, float("inf")
        for a in self.registry:
            for r in self.shapes[a["id"]]:
                for x, y in r:
                    d = ((x - lon) * k) ** 2 + (y - lat) ** 2
                    if d < best_d:
                        best, best_d = a["id"], d
        return best if best_d ** .5 * 111 <= snap_km else None


def svg_paths(registry, shapes):
    """Equirectangular projection scaled for Ireland's latitude; one path per area."""
    k = math.cos(math.radians(53.5))
    xs = [x * k for s in shapes.values() for r in s for x, _ in r]
    ys = [-y for s in shapes.values() for r in s for _, y in r]
    x0, y0 = min(xs), min(ys)
    scale = 300 / (max(ys) - y0)
    w = (max(xs) - x0) * scale
    paths = {}
    for a in registry:
        d = ""
        for r in shapes[a["id"]]:
            pts = [((x * k - x0) * scale, (-y - y0) * scale) for x, y in r[::2] or r]
            if len(pts) >= 3:
                d += "M" + "L".join(f"{px:.1f},{py:.1f}" for px, py in pts) + "Z"
        paths[a["id"]] = d
    # proj: place a point (lon, lat) on the same map: x = (lon*k - x0)*scale, y = (-lat - y0)*scale
    return {"width": round(w, 1), "height": 300, "paths": paths,
            "proj": {"k": k, "x0": x0, "y0": y0, "scale": scale}}


def main(site: Path) -> int:
    reg = json.loads((AREAS / "registry.json").read_text())["areas"]
    shapes = json.loads((AREAS / "shapes.json").read_text())
    modules = json.loads((AREAS / "modules.json").read_text())
    ctx = Ctx(reg, shapes, site, DATA)
    sys.path.insert(0, str(ROOT / "pipelines"))
    built, failed = {}, {}
    for g in modules["groups"]:
        for m in g["modules"]:
            if m["kind"] != "static":
                continue
            try:
                built[m["id"]] = importlib.import_module(f"area_cards.{m['id']}").build(ctx)
            except Exception as e:
                failed[m["id"]] = str(e)[:200]
                print(f"  card module {m['id']} failed: {e}", file=sys.stderr)
                traceback.print_exc(limit=2)
    now = datetime.now(timezone.utc).isoformat(timespec="minutes")
    out_dir = site / "data" / "areas" / "a"
    out_dir.mkdir(parents=True, exist_ok=True)
    index = []
    for a in reg:
        groups = []
        flags = []
        for g in modules["groups"]:
            cards = []
            for m in g["modules"]:
                card = {"id": m["id"], "title": m["title"], "kind": m["kind"]}
                if m["kind"] == "static":
                    c = built.get(m["id"], {}).get(a["id"])
                    if c is None:
                        c = {"missing": "This card couldn't be built just now."}
                    if c.get("skip"):          # nothing of this kind in the area
                        continue
                    card.update(c)
                    if RANK.get(c.get("severity", "none"), 0):
                        flags.append({"module": m["title"], "severity": c["severity"], "headline": c.get("headline", "")})
                cards.append(card)
            groups.append({"title": g["title"], "cards": cards})
        (out_dir / f"{a['id']}.json").write_text(json.dumps(
            {"area": a, "generated_utc": now, "groups": groups}, ensure_ascii=False, separators=(",", ":")))
        flags.sort(key=lambda f: -RANK[f["severity"]])
        index.append({k: a[k] for k in ("id", "name", "jurisdiction", "kind", "counties")} | {"flags": flags[:2]})
    (site / "data" / "areas" / "index.json").write_text(json.dumps(
        {"generated_utc": now, "failed_modules": failed, "areas": index}, ensure_ascii=False, separators=(",", ":")))
    (site / "data" / "areas" / "map.json").write_text(json.dumps(svg_paths(reg, shapes), separators=(",", ":")))

    tpl = (ROOT / "area" / "_template.html").read_text()
    for a in reg:
        where = (f"{'Council area' if a['kind'] == 'council' else 'County'}"
                 + (f" in {' and '.join(a['counties'])}, Northern Ireland" if a["jurisdiction"] == "NI" else ", Ireland"))
        page = (tpl.replace("{{ID}}", a["id"]).replace("{{NAME}}", html.escape(a["name"]))
                .replace("{{WHERE}}", html.escape(where)))
        d = site / "area" / a["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(page)
    print(f"Areas: {len(reg)} pages, {len(built)} card modules" + (f", failed: {', '.join(failed)}" if failed else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
