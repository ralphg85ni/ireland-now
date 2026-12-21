"""Temporary probe: capture sample responses from candidate air quality feeds. Delete once done."""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "probe-air"
URLS = {
    "epa-measurements-M.json": "https://data.epa.ie/air/api/v1/Measurements?per_page=3",
    "epa-measurements-page2.json": "https://data.epa.ie/air/api/v1/Measurements?page=2&per_page=3",
    "ukair-ts-4075.json": "https://uk-air.defra.gov.uk/sos-ukair/api/v1/timeseries/4075?expanded=true",
    "ukair-ts-4075-data.json": "https://uk-air.defra.gov.uk/sos-ukair/api/v1/timeseries/4075/getData?timespan=PT12H/" + __import__("datetime").datetime.utcnow().strftime("%Y-%m-%dT%H:00:00Z"),
    "ukair-phenomena.json": "https://uk-air.defra.gov.uk/sos-ukair/api/v1/phenomena",
    "ukair-ts-ni-no2.json": "https://uk-air.defra.gov.uk/sos-ukair/api/v1/timeseries?expanded=true&bbox=" + __import__("urllib.parse").parse.quote('{"ll":{"type":"Point","coordinates":[-8.3,54.0]},"ur":{"type":"Point","coordinates":[-5.3,55.4]}}'),
    "eea-dl-api.json": "https://eeadmz1-downloads-api-appservice.azurewebsites.net/Pollutant",
}
OUT.mkdir(parents=True, exist_ok=True)
log = []
for name, url in URLS.items():
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ireland-now open data project; +https://irelandnow.org)", "Accept": "application/json, text/plain, */*"})
        with urllib.request.urlopen(req, timeout=40) as resp:
            body = resp.read()
            log.append(f"{name}: {resp.status} {resp.headers.get('Content-Type')} {len(body)} bytes")
        (OUT / name).write_bytes(body[:2_000_000])
    except Exception as exc:
        log.append(f"{name}: FAILED {exc}")
(OUT / "log.txt").write_text("\n".join(log) + "\n")
print("\n".join(log))
