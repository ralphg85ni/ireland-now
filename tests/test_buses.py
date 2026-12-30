"""Buses now: lateness at the next stop, which trips count as running, cancellations once per trip."""
import importlib
import os

import pytest

NET = {"built_utc": "2026-12-23T10:00Z", "feed_version": "v",
       "routes": {"R1": ["Dublin Bus", "39A", "Ongar - UCD", ["dublin"]],
                  "R2": ["Bus Éireann", "X30", "Dublin - Limerick", ["limerick", "kildare", "dublin"]]},
       "stops": {"S1": "dublin", "S2": "kildare"}}


@pytest.fixture
def b(monkeypatch):
    monkeypatch.setenv("BUS_NOW", "2026-12-23T12:00:00+00:00")
    import buses_now
    return importlib.reload(buses_now)


def trip(tid, rid, start, delay=None, stop="S1", rel="SCHEDULED", camel=False):
    t = {"tripId": tid, "routeId": rid, "startTime": start, "startDate": "20261223", "scheduleRelationship": rel} if camel \
        else {"trip_id": tid, "route_id": rid, "start_time": start, "start_date": "20261223", "schedule_relationship": rel}
    stus = [] if delay is None else [{"stop_id" if not camel else "stopId": stop, "arrival": {"delay": delay}}]
    return {"id": tid, ("tripUpdate" if camel else "trip_update"): {"trip": t, ("stopTimeUpdate" if camel else "stop_time_update"): stus}}


def test_lateness_and_areas(b):
    feed = {"header": {"timestamp": "1798027200"}, "entity": [
        trip("a", "R1", "11:30:00", 60),                     # on time
        trip("b", "R1", "11:40:00", 420),                    # late
        trip("c", "R2", "10:00:00", 720, stop="S2"),         # very late, in Kildare
        trip("d", "R2", "11:50:00", -180, camel=True),       # early (camelCase encoder)
        trip("e", "R1", "12:30:00", 0),                      # not started: left out
        trip("f", "R1", "06:00:00", 0),                      # started over 4 h ago: left out
        trip("g", "RAIL", "11:00:00", 0),                    # not a bus route
    ]}
    live, today = b.summarise(feed, NET, {})
    a = live["all"]
    assert (a["running"], a["on_time"], a["late"], a["very_late"], a["early"]) == (4, 1, 2, 1, 1)
    assert live["areas"]["kildare"]["late"] == 1 and live["areas"]["dublin"]["running"] == 3
    assert live["operators"]["Bus Éireann"]["running"] == 2
    assert live["skipped"]["not_a_bus_route"] == 1


def test_cancellations_once_per_trip_and_per_day(b):
    feed = {"entity": [trip("x", "R2", "13:00:00", rel="CANCELED"), trip("y", "R1", "09:00:00", rel="CANCELED")]}
    live, today = b.summarise(feed, NET, {"date": "2026-12-22", "cancelled": {"old": ["R1", "08:00"]}})
    assert set(today["cancelled"]) == {"x", "y"}              # yesterday's list was reset
    live, today = b.summarise(feed, NET, today)               # seen again next run: still one each
    assert live["all"]["cancelled_today"] == 2
    assert live["areas"]["limerick"]["cancelled_today"] == 1 and live["areas"]["dublin"]["cancelled_today"] == 2
    assert live["routes_most_cancelled"][0]["cancelled"] == 1


def test_no_key_stops_cleanly(b, monkeypatch):
    monkeypatch.delenv("NTA_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        b.fetch_feed()


def test_ni_council_note_mentions_cross_border_buses(tmp_path):
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
    from area_cards import buses as card
    (tmp_path / "buses-now").mkdir()
    (tmp_path / "buses-now" / "live.json").write_text(json.dumps({"areas": {
        "derry-city-and-strabane": {"running": 2, "late": 1, "very_late": 0, "early": 0, "cancelled_today": 0}}}))
    class Ctx:
        data = tmp_path
        registry = [{"id": "derry-city-and-strabane", "name": "Derry City and Strabane", "jurisdiction": "NI"},
                    {"id": "belfast", "name": "Belfast", "jurisdiction": "NI"}]
    out = card.build(Ctx())
    assert "2 Bus Éireann buses on cross-border routes are here, 1 running" in out["derry-city-and-strabane"]["headline"]
    assert "cross-border" not in out["belfast"]["headline"]


def test_bus_still_at_first_stop_with_delay_equal_to_time_since_start_has_not_left(b):
    def at_first(tid, start, delay):
        e = trip(tid, "R1", start, delay)
        e["trip_update"]["stop_time_update"][0]["stop_sequence"] = 1
        return e
    feed = {"entity": [at_first("n", "11:40:00", 1200),     # due 20 min ago, "20 min late": hasn't left
                       at_first("d", "11:40:00", 600),      # left its first stop 10 min late: running late
                       trip("m", "R1", "11:30:00", 900)]}   # mid-route, 15 min late
    live, _ = b.summarise(feed, NET, {})
    a = live["all"]
    assert (a["running"], a["late"], a["not_left"]) == (2, 2, 1)


def test_recent_position_places_the_bus(b):
    feed = {"entity": [trip("p", "R2", "11:30:00", 60, stop="S1")]}           # next stop in Dublin
    now = b.NOW.timestamp()
    live, _ = b.summarise(feed, NET, {}, {"p": [52.66, -8.63, now - 60]}, lambda lat, lon: "limerick")
    assert "limerick" in live["areas"] and "dublin" not in live["areas"]
    live, _ = b.summarise(feed, NET, {}, {"p": [52.66, -8.63, now - 3600]}, lambda lat, lon: "limerick")
    assert live["all"]["running"] == 0 and live["skipped"]["no_recent_position"] == 1


def test_finished_trip_left_in_the_feed_is_not_counted(b):
    feed = {"entity": [trip("on", "R1", "11:30:00", 0), trip("done", "R1", "09:00:00", 900)]}
    live, _ = b.summarise(feed, NET, {}, {"on": [53.3, -6.2, b.NOW.timestamp() - 30]}, lambda lat, lon: "dublin")
    assert (live["all"]["running"], live["all"]["late"]) == (1, 0)


def test_over_counted_history_is_left_out_but_cancellations_stay(b, tmp_path, monkeypatch):
    monkeypatch.setattr(b, "HIST", tmp_path)
    monkeypatch.setattr(b, "COUNT_FIX", b.iso(b.NOW))
    old = b.iso(b.NOW - b.timedelta(hours=1))
    (tmp_path / "snapshots-2026-12.csv").write_text(
        f"time_utc,group,running,on_time,late,very_late,early,cancelled_today\n{old},all,900,800,100,0,0,4\n")
    (tmp_path / "days-2026-12.csv").write_text(
        "date,group,runs,running_sum,late_sum,very_late_sum,early_sum,cancelled,last_utc\n"
        f"{b.NOW.date().isoformat()},all,5,4500,500,0,0,4,{old}\n")
    s = b.build_summary()
    day = s["last_30_days"]["all"]["daily"][0]
    assert s["recent"] == [] and day["late_pct"] is None and day["cancelled"] == 4


def ops(dublin, goahead, eireann):
    return {"Dublin Bus": {"running": dublin}, "Go-Ahead Ireland": {"running": goahead}, "Bus Éireann": {"running": eireann}}


def test_missing_operator_rule(b):
    assert b.missing_operators(ops(365, 151, 9), []) == ["Bus Éireann"]        # 30 December
    assert b.missing_operators(ops(340, 143, 316), []) == []                   # a normal morning
    assert b.missing_operators(ops(70, 2, 25), []) == []                       # night: too few to judge
    assert b.missing_operators(ops(60, 12, 1), ["Bus Éireann"]) == ["Bus Éireann"]   # stays overnight
    assert b.missing_operators(ops(340, 140, 200), ["Bus Éireann"]) == []      # back


def test_gaps_are_left_out_of_island_and_county_history(b):
    routes = {"a": ["Bus Éireann", "1", "", ["cork"]], "b": ["Dublin Bus", "2", "", ["dublin"]],
              "c": ["Dublin Bus", "3", "", ["dublin"]], "d": ["Dublin Bus", "4", "", ["dublin"]],
              "e": ["Dublin Bus", "5", "", ["dublin"]], "f": ["Bus Éireann", "6", "", ["dublin"]]}
    assert b.affected_areas(routes, ["Bus Éireann"]) == ["cork"]
    live = {"missing": ["Bus Éireann"], "areas_missing": ["cork"]}
    assert [g for g in ["all", "op:Dublin Bus", "op:Bus Éireann", "area:cork", "area:dublin"]
            if b.complete(g, live)] == ["op:Dublin Bus", "area:dublin"]
