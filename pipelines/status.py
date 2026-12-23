"""Status page data: how fresh each source is, written every run for /status/.

  python pipelines/status.py _site

Uses the same freshness rules as the health check (pipelines/health.py), so the page and the
alerts always agree. Reads the step outcomes from the environment (OUTCOMES, SANITY_FAILED,
RIVERS_OK, set by the workflow) and writes _site/data/status.json. Not committed: it's rebuilt
every run, and the live copy is what the outside check (workers/refresh-timer) reads.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import health

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# name shown, page, who provides it; keyed like health.SOURCES
LABELS = {
    "wind": ("Wind power", "tiles/wasted-wind/", "EirGrid and SONI"),
    "carbon": ("Electricity carbon", "tiles/carbon-now/", "EirGrid and SONI"),
    "trains": ("Trains", "tiles/trains-now/", "Irish Rail"),
    "ev": ("EV chargers", "tiles/ev-now/", "TII Data Exchange Platform"),
    "buses": ("Buses", "tiles/buses-now/", "National Transport Authority"),
    "air": ("Air quality (whole file)", "tiles/air-now/", "EEA and UK-AIR"),
    "air_ireland": ("Air quality, Ireland", "tiles/air-now/", "EPA Ireland via the EEA"),
    "air_northern_ireland": ("Air quality, Northern Ireland", "tiles/air-now/", "UK-AIR"),
}
HIDE = {"air"}          # the per-side rows say more than the whole-file one


def iso(t):
    return t.astimezone(timezone.utc).isoformat(timespec="minutes")


def rivers(site: Path, ok: bool):
    try:
        d = json.loads((site / "tiles" / "rivers-now" / "data.json").read_text())
        t = datetime.fromisoformat(d["updated"])
        age = (datetime.now(timezone.utc) - t).total_seconds() / 3600
        state = "ok" if ok and age <= 3 else "stale" if age > 3 else "failed"
        return {"id": "rivers", "name": "River levels", "page": "tiles/rivers-now/", "provider": "OPW",
                "newest_utc": iso(t), "age_h": round(age, 1), "limit_h": 3, "state": state}
    except Exception as e:
        return {"id": "rivers", "name": "River levels", "page": "tiles/rivers-now/", "provider": "OPW",
                "state": "failed", "note": f"no readable data ({type(e).__name__})"}


def latest(path: Path, key: str):
    try:
        return json.loads(path.read_text())[key]
    except Exception:
        return None


def main(site: Path):
    now = datetime.now(timezone.utc)
    outcomes = dict(x.split("=", 1) for x in os.environ.get("OUTCOMES", "").split() if "=" in x)
    rejected = set(os.environ.get("SANITY_FAILED", "").split())
    rows = []
    for key, (newest, limit) in health.SOURCES.items():
        if key in HIDE:
            continue
        name, page, provider = LABELS.get(key, (key, "", ""))
        row = {"id": key, "name": name, "page": page, "provider": provider, "limit_h": limit}
        try:
            t = newest()
        except health.NotStarted:
            continue
        except Exception as e:
            row.update(state="stale", note=f"no recent readings ({e})")
            t = None
        if t is not None:
            age = (now - t).total_seconds() / 3600
            row.update(newest_utc=iso(t), age_h=round(age, 1), state="ok" if age <= limit else "stale")
        base = key.split("_")[0]
        if base in rejected:
            row["note"] = "this run's data failed the sanity limits; showing the last good copy"
        elif outcomes.get(base) == "failure":
            row["note"] = "didn't refresh this run; showing the last good data"
        if key == "air_ireland":
            un = (latest(DATA / "air-now" / "live.json", "unavailable") or {}).get("IE")
            if un:
                row["note"] = f"couldn't be fetched: {un.get('error', '')}"
        rows.append(row)
    rows.append(rivers(site, os.environ.get("RIVERS_OK") == "true"))
    rows.sort(key=lambda r: ["Wind", "Elec", "Rive", "Air ", "Trai"].index(r["name"][:4]) if r["name"][:4] in ["Wind", "Elec", "Rive", "Air ", "Trai"] else 9)

    run_id, repo = os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_REPOSITORY")
    weekly = latest(DATA / "weekly" / "index.json", "issues")
    climate = latest(DATA / "climate" / "index.json", "months")
    checks = latest(DATA / "checks" / "index.json", "months")
    doc = {
        "generated_utc": iso(now),
        "run": {"event": os.environ.get("GITHUB_EVENT_NAME", "local"),
                "url": f"https://github.com/{repo}/actions/runs/{run_id}" if run_id and repo else None},
        "published": os.environ.get("RIVERS_OK") == "true",
        "sources": rows,
        "periodic": {
            "weekly_summary": weekly[0]["week"] if weekly else None,
            "last_month": climate[0]["label"] if climate else None,
            "accuracy_check": ({"month": checks[0]["label"], **checks[0]["counts"]} if checks else None),
        },
        "summary": {"ok": sum(r["state"] == "ok" for r in rows), "total": len(rows)},
    }
    dest = site / "data" / "status.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    print(f"Status: {doc['summary']['ok']} of {doc['summary']['total']} sources fresh")
    for r in rows:
        if r["state"] != "ok":
            print(f"  {r['name']}: {r['state']} {r.get('note', '')}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
