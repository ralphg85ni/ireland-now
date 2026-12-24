import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
import train_stops as ts  # noqa: E402
from area_cards import trains as card  # noqa: E402


def stop(code, kind, sched, actual):
    field = "Departure" if kind == "O" else "Arrival"
    return {"LocationCode": code, "LocationType": kind, "Scheduled" + field: sched, field: actual}


def test_stops_count_only_once_made_and_work_across_midnight():
    rows = [stop("CNLLY", "O", "23:50:00", "23:56:00"), stop("X", "T", "23:55:00", "23:59:00"),
            stop("A", "S", "23:58:00", "00:04:30"), stop("B", "D", "00:20:00", "00:00:00")]
    stops, finished = ts.parse_stops(rows)
    assert stops == {"CNLLY": 6, "A": 6} and not finished
    stops, finished = ts.parse_stops([stop("B", "D", "00:20:00", "00:19:00")])
    assert stops == {"B": -1} and finished


def test_store_resets_each_service_day_and_skips_trains_not_started():
    now = datetime(2026, 12, 24, 12, 0, tzinfo=ts.TZ)
    current = [{"TrainCode": "A1", "TrainDate": "24 Dec 2026", "TrainStatus": "R"},
               {"TrainCode": "A2", "TrainDate": "24 Dec 2026", "TrainStatus": "N"}]
    store = ts.track({"date": "2026-12-23", "trains": {"old": {}}}, current, now)
    assert store["date"] == "2026-12-24" and list(store["trains"]) == ["A1|24 Dec 2026"]


def test_station_totals():
    store = {"trains": {"1": {"stops": {"A": 0, "B": 12, "Z": 9}}, "2": {"stops": {"A": 5}}}}
    rows = ts.station_rows("2026-12-24", store, {"A": ["Alpha", "cork"], "B": ["Beta", "cork"]})
    assert [(r["station"], r["stops"], r["late"], r["very_late"]) for r in rows] == [("Alpha", 2, 1, 0), ("Beta", 1, 1, 1)]


class Ctx:
    def __init__(self, data):
        self.data = data
        self.registry = [{"id": "cork", "name": "Cork", "jurisdiction": "IE"},
                         {"id": "donegal", "name": "Donegal", "jurisdiction": "IE"},
                         {"id": "belfast", "name": "Belfast", "jurisdiction": "NI"}]


def test_card_uses_yesterday_until_today_has_enough(tmp_path):
    base = tmp_path / "trains-now"
    (base / "history").mkdir(parents=True)
    (base / "stations.json").write_text(json.dumps({"stations": {"A": ["Mallow", "cork"]}}))
    now = datetime.now(timezone.utc) - timedelta(hours=3)
    today, yesterday = now.strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")
    with (base / "history" / f"stations-{today[:7]}.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(ts.FIELDS)
        w.writerow([yesterday, "cork", "Mallow", 40, 4, 1])
        w.writerow([today, "cork", "Mallow", 2, 2, 0])
    out = card.build(Ctx(tmp_path))
    assert out["cork"]["headline"] == "4 of 40 train stops in Cork yesterday were 5 minutes or more late."
    assert out["cork"]["value"] == "10%"
    assert out["donegal"]["headline"] == "There are no train stations in Donegal."
    assert out["belfast"]["facts"] == {"covered": False}
