"""Warnings log: a running record of every weather warning on the island, from today on.

Every 15 minutes this reads the Ireland Now warnings API (the Cloudflare Worker that also feeds
the Warnings now page, so the log and the page always agree) and keeps one row per warning:
  data/warnings-log/warnings-YYYY.csv   (by the year a warning was first seen)

A warning seen again just has last_seen_utc moved on, so the file grows by one row per warning,
not per check. Met Éireann warnings keep their headline (CC BY 4.0). Met Office warnings keep
only their facts (level, type, counties, times), not their text: its licence is about live
redistribution, so the wording stays on the live page and the Met Office website.

A 15-minute check can miss a warning that is issued and withdrawn within 15 minutes; any
warning in force for longer is caught.
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.irelandnow.org/warnings"
OUT = Path(__file__).resolve().parents[1] / "data" / "warnings-log"
UA = {"User-Agent": "ireland-now warnings log (+https://irelandnow.org)", "Origin": "https://irelandnow.org"}
COLS = ["source", "id", "level", "levels_seen", "type", "headline", "counties", "sea_areas", "issued", "onset", "expiry",
        "valid_text", "first_seen_utc", "last_seen_utc", "checks"]


def fetch() -> dict:
    with urllib.request.urlopen(urllib.request.Request(API, headers=UA), timeout=30) as r:
        return json.load(r)


def row_for(w: dict, now: str) -> dict:
    me = w["source"] == "met-eireann"
    return {
        "source": w["source"], "id": w["id"], "level": w["level"], "levels_seen": w["level"], "type": w.get("type", ""),
        "headline": w.get("headline", "") if me else "",
        "counties": ";".join(w.get("counties", [])), "sea_areas": "yes" if w.get("marine") else "",
        "issued": w.get("updated") or w.get("issued") or "", "onset": w.get("onset") or "",
        "expiry": w.get("expiry") or "", "valid_text": w.get("valid_text", ""),
        "first_seen_utc": now, "last_seen_utc": now, "checks": 1,
    }


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def note_check(sources: dict) -> None:
    """Whether each forecaster answered, for the availability figure on /status/ (pipelines/status.py)."""
    OUT.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    got = {k: bool((sources.get(k) or {}).get("ok")) for k in ("met-eireann", "met-office")}
    (OUT / "check.json").write_text(json.dumps({"checked_utc": now, "sources": got}) + "\n", encoding="utf-8")


def main() -> int:
    try:
        d = fetch()
    except Exception as e:
        print(f"Warnings API unreachable: {e}", file=sys.stderr)
        note_check({})
        return 1
    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat(timespec="minutes")
    OUT.mkdir(parents=True, exist_ok=True)
    years = sorted({now_dt.year, now_dt.year - 1})
    files = {y: OUT / f"warnings-{y}.csv" for y in years}
    rows = {y: read(p) for y, p in files.items()}
    index = {(r["source"], r["id"]): r for y in years for r in rows[y]}
    new = seen = 0
    for w in d.get("warnings", []):
        key = (w["source"], w["id"])
        if key in index:
            r = index[key]
            r["last_seen_utc"] = now
            r["checks"] = str(int(r.get("checks") or 0) + 1)
            # A warning can be upgraded or extended under the same id; keep the latest facts.
            fresh = row_for(w, now)
            if fresh["level"] and fresh["level"] != r["level"]:
                r["levels_seen"] = ">".join(filter(None, [r.get("levels_seen") or r["level"], fresh["level"]]))
            for k in ("level", "headline", "counties", "expiry", "valid_text", "issued"):
                if fresh[k]:
                    r[k] = fresh[k]
            seen += 1
        else:
            r = row_for(w, now)
            rows[now_dt.year].append(r)
            index[key] = r
            new += 1
    for y in years:
        if rows[y] or files[y].exists():
            write(files[y], rows[y])
    note_check(d.get("sources", {}))
    status = {k: ("ok" if v.get("ok") else "unavailable") for k, v in d.get("sources", {}).items()}
    print(f"Warnings log: {new} new, {seen} still in force; sources {status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
