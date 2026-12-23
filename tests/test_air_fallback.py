"""Air now: when one side can't be fetched, its stations stay listed as not recent; the page says so."""
import json
from pathlib import Path

import air_now
import sanity

ROOT = Path(__file__).resolve().parents[1]


def test_failed_side_is_carried_forward(tmp_path, monkeypatch):
    for f in ("stations-IE.json", "stations-NI.json"):
        (tmp_path / f).write_text((ROOT / "data" / "air-now" / f).read_text())
    (tmp_path / "history").mkdir()
    monkeypatch.setattr(air_now, "OUT", tmp_path)
    monkeypatch.setattr(air_now, "HIST", tmp_path / "history")
    monkeypatch.setattr(air_now, "write_history", lambda now: None)
    ni = json.loads((tmp_path / "stations-NI.json").read_text())["stations"]

    def ireland(now):
        raise RuntimeError("HTTP Error 403: Forbidden")

    def northern_ireland(now):
        return [{**s, "fresh": True, "time_utc": now.strftime("%Y-%m-%dT%H:%MZ")} for s in ni], {}

    monkeypatch.setattr(air_now, "ireland", ireland)
    monkeypatch.setattr(air_now, "northern_ireland", northern_ireland)
    assert air_now.main() == 0
    d = json.loads((tmp_path / "live.json").read_text())
    ie = [s for s in d["stations"] if s["region"] == "IE"]
    assert ie and not any(s["fresh"] or s["band"] is not None for s in ie)
    assert d["summary"]["IE"]["reporting"] == 0 and d["summary"]["NI"]["reporting"] == len(ni)
    assert "IE" in d["unavailable"] and "403" in d["unavailable"]["IE"]["error"]
    assert sanity.air(d, None) == []
