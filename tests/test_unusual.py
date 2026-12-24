"""What stands out: lines compare with the page's own normal, and say so when the record is too short."""
import importlib
import json

import pytest


@pytest.fixture
def u(tmp_path, monkeypatch):
    monkeypatch.setenv("UNUSUAL_NOW", "2026-12-24T12:00:00+00:00")
    import unusual
    m = importlib.reload(unusual)
    monkeypatch.setattr(m, "DATA", tmp_path)
    return m, tmp_path


def put(root, path, obj):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


def test_carbon_notable_only_at_the_extremes(u):
    m, d = u
    side = lambda p, g: {"greener_than_pct_of_week": p, "gco2_kwh": g, "week_avg": 150}  # noqa: E731
    put(d, "carbon-now/live.json", {"regions": {"IE": side(95, 80), "NI": side(60, 170)}})
    r = m.carbon(None)
    assert r["level"] == "notable" and "Ireland's electricity is cleaner now than 95%" in r["line"]
    put(d, "carbon-now/live.json", {"regions": {"IE": side(55, 140), "NI": side(40, 190)}})
    assert m.carbon(None)["level"] == "none"


def test_ev_says_when_the_record_is_too_short(u):
    m, d = u
    area = lambda n, t, o: {"name": n, "total": t, "out": o}  # noqa: E731
    put(d, "ev-now/live.json", {"island": {"total": 1000, "out": 30},
                                "areas": {"clare": area("Clare", 100, 11), "cork": area("Cork", 300, 6)}})
    put(d, "ev-now/summary.json", {"last_30_days": {"island": {"days": 2, "out_pct": 3.0}}})
    r = m.ev(None)
    assert r["level"] == "building" and "Clare" in r["line"] and "(2 so far)" in r["line"]
    put(d, "ev-now/summary.json", {"last_30_days": {"island": {"days": 10, "out_pct": 0.8}}})
    r = m.ev(None)
    assert r["level"] == "notable" and "3.0% now, against an average of 0.8%" in r["line"]


def test_storms_counts_by_the_same_date_each_season(u):
    m, d = u
    storms = [{"season": "2024/25", "name": n, "start": s} for n, s in (("A", "2024-10-01"), ("B", "2024-11-01"), ("C", "2025-01-10"))]
    storms += [{"season": "2025/26", "name": "D", "start": "2025-12-30"}]
    storms += [{"season": "2026/27", "name": n, "start": s} for n, s in (("E", "2026-10-20"), ("F", "2026-11-02"), ("G", "2026-12-01"))]
    put(d, "storms/named.json", {"storms": storms})
    r = m.storms(None)
    # by 24 Dec: 2024/25 had 2, 2025/26 had 0; this season 3 = the most of any season by this date
    assert r["level"] == "notable" and "3 named storms so far" in r["line"] and "most of any season" in r["line"]


def test_warnings_without_our_log_says_nothing(u):
    m, d = u
    assert m.warnings(None) is None


def test_warnings_log_started_but_empty_means_none_in_force(u):
    m, d = u
    (d / "warnings-log").mkdir()
    (d / "warnings-log" / "started.txt").write_text("2026-12-21")
    (d / "warnings-history").mkdir()
    (d / "warnings-history" / "ie-warnings.csv").write_text(
        "issued,onset,expiry,level,type,counties,storm_named\n2020-12-05T10:00,2020-12-05T10:00,2020-12-06T10:00,yellow,Wind,Cork,\n")
    r = m.warnings(None)
    assert r["line"].startswith("No warnings in force.") and "of December days" in r["line"]
