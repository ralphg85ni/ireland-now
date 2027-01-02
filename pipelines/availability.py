"""How much of the time was each source's data current? Shown on /status/.

Each run (pipelines/status.py) notes, for the 15-minute slot it's in, whether each source's newest
reading was within the same age limit the status page uses: 1 if so, 0 if not. When a source is
over its limit, the slots back to that last reading are marked 0 too, so an outage counts from when
readings stopped, not from when the limit was passed. Slots nobody checked (our own missed runs)
stay blank and are left out, so they don't count against the provider.

The figure covers the last 30 days, starting no earlier than 1 January 2027. Buses are measured per
operator, so one going missing shows even while the others report.

Log: data/availability/slots-YYYY-MM.csv, one row per slot, one column per source.
"""
from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

START = datetime(2027, 1, 1, tzinfo=timezone.utc)
SLOT = timedelta(minutes=15)
DAYS = 30
MIN_SLOTS = 96          # a day's worth of checks before a figure is shown


def floor(t: datetime) -> datetime:
    t = t.astimezone(timezone.utc)
    return t.replace(minute=t.minute // 15 * 15, second=0, microsecond=0)


def key(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%MZ")


def parse(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)


def load(folder: Path, now: datetime) -> dict[str, dict[str, str]]:
    """slot -> {source: "1" or "0"}, for this month and last."""
    slots: dict[str, dict[str, str]] = {}
    for m in {now.strftime("%Y-%m"), (now - timedelta(days=DAYS)).strftime("%Y-%m")}:
        p = folder / f"slots-{m}.csv"
        if p.exists():
            with p.open(encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    slots[r.pop("slot_utc")] = {k: v for k, v in r.items() if v in ("0", "1")}
    return slots


def seed(folder: Path, slots: dict) -> None:
    """Earlier checks filled in once from the run logs (seed-*.csv). Never overrides the log itself."""
    for p in folder.glob("seed-*.csv"):
        with p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                row = slots.setdefault(r.pop("slot_utc"), {})
                for k, v in r.items():
                    if v in ("0", "1"):
                        row.setdefault(k, v)


def mark(slots: dict, now: datetime, source: str, current: bool, newest: datetime | None = None) -> None:
    this = floor(now)
    slots.setdefault(key(this), {})[source] = "1" if current else "0"
    if current or newest is None:
        return
    t = max(floor(newest) + SLOT, START)        # the slot holding the last reading still had data
    while t < this:
        slots.setdefault(key(t), {})[source] = "0"
        t += SLOT


def save(folder: Path, slots: dict, now: datetime) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for m in sorted({k[:7] for k in slots}):
        rows = [k for k in sorted(slots) if k.startswith(m)]
        cols = sorted({c for k in rows for c in slots[k]})
        p = folder / f"slots-{m}.csv"
        with p.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["slot_utc", *cols])
            w.writerows([k, *(slots[k].get(c, "") for c in cols)] for k in rows)
        written.append(p)
    return written


def figure(slots: dict, now: datetime, sources: list[str]) -> dict | None:
    """Share of checked slots that were current. None until there's a day of checks."""
    first = max(START, floor(now) - timedelta(days=DAYS))
    seen = [(parse(k), v[s]) for k, v in slots.items() for s in sources if s in v and parse(k) >= first]
    if len(seen) < MIN_SLOTS * len(sources):
        return None
    ok = sum(v == "1" for _, v in seen)
    pct = math.floor(ok / len(seen) * 1000) / 10        # rounded down: 100% means not one miss
    return {"pct": pct, "since": min(t for t, _ in seen).date().isoformat()}
