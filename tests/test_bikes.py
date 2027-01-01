"""The bike log reads both feed versions, skips stale or closed data, and never counts a run twice."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
import bikes_now  # noqa: E402

NOW = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)   # a Saturday
TYPES = {"data": {"vehicle_types": [
    {"vehicle_type_id": "pedal", "form_factor": "bicycle", "propulsion_type": "human"},
    {"vehicle_type_id": "e", "form_factor": "bicycle", "propulsion_type": "electric_assist"},
    {"vehicle_type_id": "scooter", "form_factor": "scooter", "propulsion_type": "electric"}]}}


def feeds(v3=False, age=0, renting=True):
    t = NOW - timedelta(minutes=age)
    n = "num_vehicles_available" if v3 else "num_bikes_available"
    name = [{"text": "Main Street", "language": "en"}] if v3 else "Main Street"
    station = {"station_id": "1", "is_installed": True, "is_renting": renting, n: 3, "num_docks_available": 0,
               "vehicle_types_available": [{"vehicle_type_id": "e", "count": 2}, {"vehicle_type_id": "pedal", "count": 1}]}
    return ({"data": {"stations": [{"station_id": "1", "name": name}]}},
            {"last_updated": t.isoformat().replace("+00:00", "Z") if v3 else int(t.timestamp()),
             "data": {"stations": [station]}}, TYPES)


@pytest.mark.parametrize("v3", [False, True])
def test_both_feed_versions(v3):
    assert bikes_now.read_city(*feeds(v3), NOW) == [
        {"station": "1", "name": "Main Street", "lat": None, "lon": None, "bikes": 3, "ebikes": 2, "spaces": 0}]


def test_stale_feed_is_not_logged():
    with pytest.raises(ValueError):
        bikes_now.read_city(*feeds(age=45), NOW)


def test_shut_scheme_is_closed_not_an_error():
    assert bikes_now.read_city(*feeds(renting=False), NOW) == []


def test_summary_from_the_record(tmp_path, monkeypatch):
    monkeypatch.setattr(bikes_now, "HIST", tmp_path)
    bikes_now.record({"belfast": bikes_now.read_city(*feeds(), NOW)}, NOW)
    s = bikes_now.build_summary(NOW)
    assert s["cities"]["belfast"]["days"] == 1 and s["cities"]["dublin"]["days"] == 0
    assert s["cities"]["belfast"]["most_full"] == [{"name": "Main Street", "empty_pct": 0.0, "full_pct": 100.0}]
    assert s["hours"] == [["belfast", "weekend", 12, 0.0, 100.0]]


def test_sums_build_and_a_quick_rerun_adds_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(bikes_now, "HIST", tmp_path)
    city = {"belfast": bikes_now.read_city(*feeds(), NOW)}
    for minutes in (0, 2, 15):
        bikes_now.record(city, NOW + timedelta(minutes=minutes))
    (day,) = bikes_now.read_rows(tmp_path / "days-2027-01.csv")
    assert (day["runs"], day["bikes_sum"], day["empty_runs"], day["full_runs"]) == ("2", "6", "0", "2")
    (hour,) = bikes_now.read_rows(tmp_path / "hours-2027-01.csv")
    assert (hour["daytype"], hour["hour"], hour["runs"]) == ("weekend", "12", "2")
    assert len(bikes_now.read_rows(tmp_path / "snapshots-2027-01.csv")) == 2
