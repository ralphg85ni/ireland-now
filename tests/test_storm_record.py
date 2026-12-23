"""Storm recorder: an episode opens on orange/red, takes its name when Met Éireann uses one,
keeps its peaks, and closes six hours after the last strong warning."""
import json
from datetime import datetime, timedelta, timezone

import storm_record as sr


def warnings(level_ie=None, level_ni=None, name=None):
    ws = []
    if level_ie:
        ws.append({"source": "met-eireann", "level": level_ie, "counties": ["Kerry", "Cork"] if level_ie == "red" else ["Kerry", "Cork", "Clare"],
                   "headline": f"Storm {name}: wind" if name else "Wind warning"})
    if level_ni:
        ws.append({"source": "met-office", "level": level_ni, "counties": ["Antrim"], "headline": "Wind"})
    return {"warnings": ws}


def test_a_whole_storm(tmp_path, monkeypatch):
    monkeypatch.setattr(sr, "FILE", tmp_path / "data" / "as-it-happened.json")
    site = tmp_path / "site"; (site / "tiles" / "rivers-now").mkdir(parents=True)
    t0 = datetime(2027, 1, 10, 6, tzinfo=timezone.utc)
    step = timedelta(minutes=15)

    def run(i, w, high):
        (site / "tiles" / "rivers-now" / "data.json").write_text(json.dumps({"gauges": [
            {"name": f"G{n}", "river": "R", "band": 4 if n < high else 1, "rank": 99, "v": 2.5, "stale": False} for n in range(10)]}))
        sr.main(site, now=t0 + i * step, w=w)
        return json.loads(sr.FILE.read_text())

    assert not (tmp_path / "data").exists() or sr.main(site, now=t0, w=warnings()) == 0   # quiet: nothing written
    d = run(0, warnings("orange"), 1)
    assert d["current"]["id"] == "2027-01-10T06" and d["current"]["name"] is None
    d = run(1, warnings("red", "amber", name="Chloe"), 4)                                   # named, worse
    assert d["current"]["id"] == "Chloe"
    d = run(2, warnings("orange", name="Chloe"), 2)
    p = d["current"]["peaks"]
    assert p["ie_red"]["value"] == 2 and p["rivers_very_high"]["value"] == 4 and p["ni_amber_or_red"]["value"] == 1
    assert p["rivers_very_high"]["t"] == (t0 + step).isoformat(timespec="minutes")
    d = run(10, warnings(), 0)                                                              # quiet, under 6 h: still open
    assert d["current"] is not None
    d = run(2 + 24, warnings(), 0)                                                          # 6 h after the last strong
    assert d["current"] is None and [e["id"] for e in d["episodes"]] == ["Chloe"]
    assert d["episodes"][0]["peaks"]["ie_red"]["value"] == 2
