"""Temporary probe: capture sample responses from both rail feeds so the
Trains now pipeline can be written against real data. Delete once done."""

import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "probe"
URLS = {
    "ir-current-trains.xml": "http://api.irishrail.ie/realtime/realtime.asmx/getCurrentTrainsXML",
    "ir-stations.xml": "http://api.irishrail.ie/realtime/realtime.asmx/getAllStationsXML",
    "ir-dundalk.xml": "http://api.irishrail.ie/realtime/realtime.asmx/getStationDataByCodeXML?StationCode=DDALK",
    "ni-3042A7.xml": "https://apis.opendatani.gov.uk/translink/3042A7.xml",
    "ni-index.html": "https://apis.opendatani.gov.uk/translink/",
    "ni-stations.json": "https://apis.opendatani.gov.uk/translink/stations.json",
    "tiger-nir.html": "https://tiger.worldline.global/toc/NIR",
    "tiger-root.html": "https://tiger.worldline.global/",
}

OUT.mkdir(parents=True, exist_ok=True)
log = []
for name, url in URLS.items():
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ireland-now (open data hobby project)"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
            log.append(f"{name}: {resp.status} {resp.headers.get('Content-Type')} {len(body)} bytes")
        (OUT / name).write_bytes(body[:200_000])
    except Exception as exc:
        log.append(f"{name}: FAILED {exc}")
(OUT / "log.txt").write_text("\n".join(log) + "\n")
print("\n".join(log))
