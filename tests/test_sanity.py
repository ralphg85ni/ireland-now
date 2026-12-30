"""Sanity limits: good data passes, broken data is caught, and a failure restores the last good copy."""
import copy
import json
from pathlib import Path

import sanity

ROOT = Path(__file__).resolve().parents[1]


def live(folder, name="live.json"):
    return json.loads((ROOT / "data" / folder / name).read_text())


def test_todays_data_passes():
    assert sanity.carbon(live("carbon-now"), None) == []
    assert sanity.wind(live("wasted-wind"), None) == []
    assert sanity.air(live("air-now"), None) == []
    assert sanity.trains(live("trains-now"), None) == []
    assert sanity.trains_summary(live("trains-now", "summary.json"), None) == []


def test_broken_values_are_caught():
    c = live("carbon-now"); c["regions"]["IE"]["gco2_kwh"] = -5
    assert any("carbon intensity" in p for p in sanity.carbon(c, None))
    w = live("wasted-wind"); w["regions"]["ireland"]["demand_mw"] = 0
    assert sanity.wind(w, None)
    a = live("air-now"); a["stations"] = a["stations"][:3]
    assert sanity.air(a, None)
    t = live("trains-now"); t["overall"]["late"] = t["overall"]["running"] + 5
    assert t["overall"]["running"] == 0 or sanity.trains(t, None)


def test_time_going_backwards_is_caught():
    new = live("carbon-now"); old = copy.deepcopy(new)
    old["regions"]["ALL"]["latest_time_local"] = "2099-01-01T00:00"
    assert any("backwards" in p for p in sanity.carbon(new, old))


def test_small_negative_air_readings_are_normal():
    a = live("air-now")
    fresh = [s for s in a["stations"] if s.get("fresh")]
    if not fresh:                                    # both air feeds can be out at once
        fresh = a["stations"][:1]
        fresh[0].update(fresh=True, band=0, values={})
    fresh[0]["values"]["SO2"] = -0.9
    assert sanity.air(a, None) == []


def test_air_stations_vanishing_is_caught_but_going_stale_is_not():
    old = live("air-now")
    vanished = copy.deepcopy(old); vanished["stations"] = vanished["stations"][: len(old["stations"]) // 3]
    assert any("fell" in p for p in sanity.air(vanished, old))
    stale = copy.deepcopy(old)
    for s in stale["stations"][: int(len(stale["stations"]) * 0.8)]:
        s.update(fresh=False, band=None, band_label=None, driver=None)
    assert sanity.air(stale, old) == []        # an outage on one side: reported by health, not rejected


def test_failure_restores_last_good(tmp_path, monkeypatch):
    data = tmp_path / "data"; (data / "carbon-now").mkdir(parents=True)
    good = live("carbon-now")
    (data / "carbon-now" / "live.json").write_text(json.dumps(good))
    monkeypatch.setattr(sanity, "DATA", data)
    monkeypatch.setattr(sanity, "SNAP", tmp_path / "snap")
    monkeypatch.setattr(sanity, "SOURCES", {"carbon": ("carbon-now", [("live.json", sanity.carbon)])})
    sanity.snapshot()
    bad = copy.deepcopy(good); bad["regions"]["IE"]["gco2_kwh"] = 99999
    (data / "carbon-now" / "live.json").write_text(json.dumps(bad))
    out = tmp_path / "out"; monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    sanity.check()
    assert json.loads((data / "carbon-now" / "live.json").read_text()) == good
    assert "failed=carbon" in out.read_text()
