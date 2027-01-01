"""The timetable count: which trips should be on the road, and which counted ones have finished."""
import importlib
import zipfile

import pytest


@pytest.fixture
def b(monkeypatch):
    monkeypatch.setenv("BUS_NOW", "2027-01-01T22:30:00+00:00")   # a Friday
    import buses_now
    return importlib.reload(buses_now)


def test_timetable_check(b, tmp_path):
    files = {
        "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                        "week,1,1,1,1,1,0,0,20260101,20271231\nsun,0,0,0,0,0,0,1,20260101,20271231\n",
        "calendar_dates.txt": "service_id,date,exception_type\nweek,20270101,2\nsun,20270101,1\n",
        "routes.txt": "route_id,agency_id,route_type\nR,1,3\n",
        "trips.txt": "route_id,service_id,trip_id\nR,sun,now\nR,sun,done\nR,week,not_today\n",
        "stop_times.txt": "trip_id,arrival_time,departure_time\nnow,22:00:00,22:00:00\nnow,23:00:00,23:00:00\n"
                          "done,20:00:00,20:00:00\ndone,21:00:00,21:00:00\nnot_today,22:00:00,22:00:00\n"
                          "not_today,23:00:00,23:00:00\n",
    }
    with zipfile.ZipFile(tmp_path / "g.zip", "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    c = b.timetable_check(b.build_schedule(str(tmp_path / "g.zip")), [("now", "20270101", 0), ("done", "20270101", 60)])
    assert c["timetabled_now"] == {"Dublin Bus": 1}              # the holiday runs the Sunday service
    assert (c["found_in_timetable"], c["finished_15min_ago"], c["finished_60min_ago"]) == (2, 1, 1)
