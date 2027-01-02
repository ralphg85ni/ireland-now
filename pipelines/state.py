"""Keep the live data files in step between runs without committing them every 15 minutes.

The site itself is the store: every run publishes data/ to GitHub Pages, and the next run
reads it back from there. Git only gets a daily archive (and a safety commit if a run
can't publish), which keeps the repo small.

  python pipelines/state.py restore https://irelandnow.org
      Compare data/state-stamp.json on the live site with the repo copy. If the live site
      is newer, download the state files listed below into data/. Files the live site
      doesn't have (404) keep their repo copy. Any other error stops with exit code 1 and
      changes nothing, so a run never builds on half-restored data.

  python pipelines/state.py stamp
      Write data/state-stamp.json with the current time (done once per run, before publishing).
"""
from __future__ import annotations

import csv
import io
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
STAMP = "state-stamp.json"
UA = {"User-Agent": "ireland-now state restore (+https://irelandnow.org)"}


def months() -> list[str]:
    now = datetime.now(timezone.utc)
    return sorted({now.strftime("%Y-%m"), (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")})


def state_files() -> dict[str, str]:
    """Local path under data/ -> path on the live site."""
    files = [
        "wasted-wind/live.json", "wasted-wind/live-status.json", "wasted-wind/wind-monthly.json",
        "trains-now/live.json", "trains-now/summary.json", "trains-now/ni-status.json",
        "trains-now/stations.json", "trains-now/stops-today.json",
        "air-now/live.json", "air-now/status.json", "air-now/history.json",
        "air-now/stations-IE.json", "air-now/stations-NI.json",
        "carbon-now/live.json",
        "storms/as-it-happened.json",
        "ev-now/live.json", "ev-now/summary.json", "ev-now/sites.json", "ev-now/out-since.json", "ev-now/map.json",
        "buses-now/live.json", "buses-now/summary.json", "buses-now/network.json", "buses-now/schedule.json", "buses-now/today.json",
        "bikes-now/live.json", "bikes-now/summary.json",
    ]
    for m in months():
        files += [f"trains-now/history/snapshots-{m}.csv", f"trains-now/history/trains-{m}.csv",
                  f"trains-now/history/stations-{m}.csv",
                  f"air-now/history/hourly-{m}.csv", f"air-now/history/stations-{m}.csv",
                  f"carbon-now/history/intensity-{m}.csv",
                  f"ev-now/history/snapshots-{m}.csv", f"ev-now/history/areas-{m}.csv",
                  f"buses-now/history/snapshots-{m}.csv", f"buses-now/history/days-{m}.csv",
                  f"wasted-wind/history/wind-{m}.csv",
                  f"bikes-now/history/snapshots-{m}.csv", f"bikes-now/history/days-{m}.csv",
                  f"bikes-now/history/hours-{m}.csv",
                  f"availability/slots-{m}.csv"]
    y = datetime.now(timezone.utc).year
    files += [f"warnings-log/warnings-{y}.csv", f"warnings-log/warnings-{y - 1}.csv"]
    out = {f: f"data/{f}" for f in files}
    out["rivers-now/daily.json"] = "tiles/rivers-now/daily.json"   # rivers serve it from their page
    return out


def fetch(url: str) -> bytes | None:
    """Body, or None for a 404. Raises on anything else after a few tries."""
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except Exception as e:  # network trouble
            err = e
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{url}: {err}")


def valid(name: str, body: bytes) -> bool:
    try:
        text = body.decode("utf-8")
        if name.endswith(".json"):
            json.loads(text)
        else:
            rows = list(csv.reader(io.StringIO(text)))
            if not rows or len(rows[0]) < 2:
                return False
        return True
    except Exception:
        return False


def stamp_time(body: bytes | str | None) -> str:
    try:
        return json.loads(body)["updated_utc"] if body else ""
    except Exception:
        return ""


def restore(base: str) -> int:
    base = base.rstrip("/")
    bust = f"?t={int(time.time())}"
    local = DATA / STAMP
    local_t = stamp_time(local.read_text() if local.exists() else None)
    try:
        live_t = stamp_time(fetch(f"{base}/data/{STAMP}{bust}"))
    except RuntimeError as e:
        print(f"::error::Could not read the live state stamp: {e}")
        return 1
    print(f"Live state: {live_t or 'none'}; repo state: {local_t or 'none'}")
    if not live_t or live_t <= local_t:
        print("Repo copy is current; nothing to restore.")
        return 0

    got: dict[Path, bytes] = {}
    missing = []
    try:
        for name, remote in state_files().items():
            body = fetch(f"{base}/{remote}{bust}")
            if body is None:
                missing.append(name)
                continue
            if not valid(name, body):
                raise RuntimeError(f"{remote} came back damaged")
            got[DATA / name] = body
    except RuntimeError as e:
        print(f"::error::State restore stopped, nothing changed: {e}")
        return 1
    for path, body in got.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    local.write_text(json.dumps({"updated_utc": live_t}) + "\n")
    print(f"Restored {len(got)} files from the live site"
          + (f"; not on the live site yet: {', '.join(missing)}" if missing else ""))
    return 0


def stamp() -> int:
    t = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (DATA / STAMP).write_text(json.dumps({"updated_utc": t}) + "\n")
    print(f"State stamp {t}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "restore":
        sys.exit(restore(sys.argv[2]))
    if len(sys.argv) == 2 and sys.argv[1] == "stamp":
        sys.exit(stamp())
    print(__doc__)
    sys.exit(2)
