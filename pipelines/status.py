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

import availability
import datasets
import health
import sources

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# name shown, page, who provides it; keyed like health.SOURCES
LABELS = {
    "wind": ("Wind power", "tiles/wasted-wind/", "EirGrid and SONI"),
    "carbon": ("Electricity carbon", "tiles/carbon-now/", "EirGrid and SONI"),
    "trains": ("Trains", "tiles/trains-now/", "Irish Rail"),
    "ev": ("EV chargers", "tiles/ev-now/", "TII Data Exchange Platform"),
    "buses": ("Buses", "tiles/buses-now/", "National Transport Authority"),
    "bikes": ("Bike share", "tiles/bikes-now/", "dublinbikes and Belfast Bikes"),
    "air": ("Air quality (whole file)", "tiles/air-now/", "EEA and UK-AIR"),
    "air_ireland": ("Air quality, Ireland", "tiles/air-now/", "EPA Ireland via the EEA"),
    "air_northern_ireland": ("Air quality, Northern Ireland", "tiles/air-now/", "UK-AIR"),
}
HIDE = {"air", "rivers"}   # air: the per-side rows say more; rivers: its own row below


def iso(t):
    return t.astimezone(timezone.utc).isoformat(timespec="minutes")


def rivers(site: Path, ok: bool):
    try:
        d = json.loads((site / "tiles" / "rivers-now" / "data.json").read_text())
        t = health.river_time(d)
        age = (datetime.now(timezone.utc) - t).total_seconds() / 3600
        limit = health.RIVER_HOURS
        state = "stale" if age > limit else "ok" if ok else "failed"
        row = {"id": "rivers", "name": "River levels", "page": "tiles/rivers-now/", "provider": "OPW",
               "newest_utc": iso(t), "age_h": round(age, 1), "limit_h": limit, "state": state}
        if state == "stale":
            row["note"] = "no current readings from OPW; still checked every 15 minutes"
        return row
    except Exception as e:
        return {"id": "rivers", "name": "River levels", "page": "tiles/rivers-now/", "provider": "OPW",
                "state": "failed", "note": f"no readable data ({type(e).__name__})"}


def latest(path: Path, key: str):
    try:
        return json.loads(path.read_text())[key]
    except Exception:
        return None


WARNINGS = {"warnings: Met Éireann": "met-eireann", "warnings: Met Office": "met-office"}


def record_availability(rows: list, site: Path, now: datetime) -> dict | None:
    """Note this run's slot in the log and add each source's figure to its row."""
    folder = DATA / "availability"
    slots = availability.load(folder, now)
    availability.seed(folder, slots)
    # Weather warnings have no row here (the page checks them as it loads), only a figure.
    try:
        check = json.loads((DATA / "warnings-log" / "check.json").read_text())
        if now - datetime.fromisoformat(check["checked_utc"]) < availability.SLOT:    # this run's, not an old one
            for name, source in WARNINGS.items():
                availability.mark(slots, now, name, check["sources"][source])
    except (OSError, ValueError, KeyError):
        pass
    missing = latest(DATA / "buses-now" / "live.json", "missing") or []
    operators = list(latest(DATA / "buses-now" / "live.json", "operators") or {})
    parts = {}
    for r in rows:
        if r.get("age_h") is None:
            continue
        current = r["age_h"] <= r["limit_h"]
        newest = datetime.fromisoformat(r["newest_utc"].replace("Z", "+00:00"))
        names = {r["id"]: None}
        if r["id"] == "buses" and operators:
            names = {f"buses: {op}": op for op in operators}
        for name, op in names.items():
            availability.mark(slots, now, name, current and op not in missing, newest)
        parts[r["id"]] = names
    for path in availability.save(folder, slots, now):
        out = site / "data" / "availability" / path.name      # the site is assembled before this step
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(path.read_bytes())
    for r in rows:
        names = parts.get(r["id"])
        if not names:
            continue
        got = availability.figure(slots, now, list(names))
        if got:
            r["availability"] = got
            split = {op: availability.figure(slots, now, [n]) for n, op in names.items() if op}
            if split:
                r["availability"]["parts"] = {op: f["pct"] for op, f in split.items() if f}
    got = availability.figure(slots, now, list(WARNINGS))
    if got:
        split = {n.split(": ")[1]: availability.figure(slots, now, [n]) for n in WARNINGS}
        got["parts"] = {k: f["pct"] for k, f in split.items() if f}
    return got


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

    warnings = None
    try:
        warnings = record_availability(rows, site, now)
    except Exception as e:                  # the status page matters more than this column
        print(f"::warning::Availability wasn't recorded: {e}")

    run_id, repo = os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_REPOSITORY")
    doc = {
        "generated_utc": iso(now),
        "run": {"event": os.environ.get("GITHUB_EVENT_NAME", "local"),
                "url": f"https://github.com/{repo}/actions/runs/{run_id}" if run_id and repo else None},
        "published": os.environ.get("RIVERS_OK") == "true",
        "sources": rows,
        "warnings_availability": warnings,
        "datasets": datasets.rows(DATA, now.date()),
        "references": sources.as_list(),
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
