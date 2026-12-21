"""Temporary probe: EEA up-to-date air quality for Ireland. Delete once done."""
import json, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "probe-air"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "https://eeadmz1-downloads-api-appservice.azurewebsites.net"
UA = {"User-Agent": "ireland-now open data project (+https://irelandnow.org)", "Content-Type": "application/json", "Accept": "*/*"}
log = []
now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
body = {"countries": ["IE"], "cities": [], "pollutants": [], "dataset": 1,
        "dateTimeStart": (now - timedelta(hours=36)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dateTimeEnd": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "aggregationType": "hour", "email": ""}
for path in ("/ParquetFile/urls", "/ParquetFile/dynamic/urls"):
    try:
        req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers=UA, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            txt = r.read().decode("utf-8", "replace")
        log.append(f"{path}: OK {len(txt)} chars")
        (OUT / ("eea" + path.replace("/", "-") + ".txt")).write_text(txt[:200_000])
        urls = [l.strip() for l in txt.splitlines() if l.strip().startswith("http")]
        log.append(f"  {len(urls)} parquet urls; first: {urls[0] if urls else '-'}")
        for i, u in enumerate(urls[:3]):
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA["User-Agent"]}), timeout=60) as r:
                (OUT / f"eea-sample-{i}.parquet").write_bytes(r.read())
            log.append(f"  saved sample {i}")
    except Exception as exc:
        log.append(f"{path}: FAILED {exc}")
for name, url in {"eea-cities-ie.json": BASE + "/City",  "eea-countries.json": BASE + "/Country"}.items():
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
            (OUT / name).write_bytes(r.read()[:300_000]); log.append(f"{name}: OK")
    except Exception as exc:
        log.append(f"{name}: FAILED {exc}")
(OUT / "log.txt").write_text("\n".join(log) + "\n")
print("\n".join(log))
