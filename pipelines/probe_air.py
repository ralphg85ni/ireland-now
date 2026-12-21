"""Temporary probe: EEA station metadata for Ireland. Delete once done."""
import urllib.request, urllib.parse
from pathlib import Path
OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "probe-air"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "ireland-now open data project (+https://irelandnow.org)"}
Q = "https://air.discomap.eea.europa.eu/arcgis/rest/services/AirQuality/AirQualityDownloadServiceEUMonitoringStations/MapServer/0/query?"
URLS = {
    "eea-stations-ie.json": Q + urllib.parse.urlencode({"where": "CountryCode='IE'", "outFields": "*", "outSR": "4326", "returnGeometry": "true", "f": "json"}),
}
log = []
for name, url in URLS.items():
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            b = r.read(); (OUT / name).write_bytes(b[:3_000_000]); log.append(f"{name}: OK {len(b)}")
    except Exception as exc:
        log.append(f"{name}: FAILED {exc}")
(OUT / "log.txt").write_text("\n".join(log) + "\n"); print("\n".join(log))
