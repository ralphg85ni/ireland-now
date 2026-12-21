"""Temporary probe: capture sample responses from candidate air quality feeds. Delete once done."""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "probe-air"
URLS = {
    "epa-swagger.json": "https://data.epa.ie/air/swagger/v1/swagger.json",
    "epa-swagger-index.html": "https://data.epa.ie/air/swagger/index.html",
    "epa-measurements.json": "https://data.epa.ie/air/api/v1/measurements?per_page=5",
    "epa-stations.json": "https://data.epa.ie/air/api/v1/stations",
    "epa-locations.json": "https://data.epa.ie/air/api/v1/locations",
    "airquality-ie-home.html": "https://airquality.ie/",
    "ni-sos-api-root.json": "https://www.airqualityni.co.uk/sos-ni/api/v1/",
    "ni-sos-stations.json": "https://www.airqualityni.co.uk/sos-ni/api/v1/stations",
    "ni-sos-phenomena.json": "https://www.airqualityni.co.uk/sos-ni/api/v1/phenomena",
    "ni-atom.html": "https://www.airqualityni.co.uk/data/atom-dls",
    "ukair-sos-stations.json": "https://uk-air.defra.gov.uk/sos-ukair/api/v1/stations",
}
OUT.mkdir(parents=True, exist_ok=True)
log = []
for name, url in URLS.items():
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ireland-now (open data hobby project)", "Accept": "application/json, text/html;q=0.9, */*;q=0.5"})
        with urllib.request.urlopen(req, timeout=40) as resp:
            body = resp.read()
            log.append(f"{name}: {resp.status} {resp.headers.get('Content-Type')} {len(body)} bytes")
        (OUT / name).write_bytes(body[:400_000])
    except Exception as exc:
        log.append(f"{name}: FAILED {exc}")
(OUT / "log.txt").write_text("\n".join(log) + "\n")
print("\n".join(log))
