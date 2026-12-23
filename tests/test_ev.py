"""EV chargers now: status grouping, our own out-of-order record, and the sanity limits."""
from datetime import timedelta

import ev_now
import sanity


def sites():
    return {"built_utc": "2026-12-23T00:00Z",
            "locations": {"L1": ["ESB ecars Ennis", "Ennis", 52.84, -8.98, "ESB ecars", "clare"],
                          "L2": ["Lidl Naas", "Naas", 53.22, -6.66, "Lidl", "kildare"]},
            "evses": {"IE-ESB|1": ["L1", 150], "IE-ESB|2": ["L1", 22], "IE-LDL|9": ["L2", 22], "IE-LDL|10": ["L2", 22]}}


def dynamic(statuses):
    ops = {}
    for key, st in statuses.items():
        op, uid = key.split("|")
        ops.setdefault(op, []).append({"uid": uid, "status": st, "last_updated": "2026-12-22T19:00:00Z"})
    return {"cpo": [{"idro_id": op, "locations": [{"id": "x", "evses": es}]} for op, es in ops.items()]}


def test_grouping_and_dead_sites():
    live, keep = ev_now.summarise(dynamic({"IE-ESB|1": "CHARGING", "IE-ESB|2": "BLOCKED", "IE-LDL|9": "OUTOFORDER",
                                           "IE-LDL|10": "INOPERATIVE", "IE-XXX|5": "AVAILABLE"}), sites(), {})
    i = live["island"]
    assert (i["total"], i["in_use"], i["out"], i["free"]) == (4, 2, 2, 0)
    assert live["unmatched"] == 1                               # not in the site list: left out, counted
    assert live["fast"]["total"] == 1 and live["fast"]["in_use"] == 1
    assert [s["name"] for s in live["sites_all_out"]] == ["Lidl Naas"]
    assert set(keep) == {"IE-LDL|9", "IE-LDL|10"}


def test_out_record_uses_first_sighting_not_feed_time():
    old = ev_now.iso(ev_now.NOW - timedelta(days=8))
    st = {"IE-ESB|1": "AVAILABLE", "IE-ESB|2": "OUTOFORDER", "IE-LDL|9": "UNKNOWN", "IE-LDL|10": "AVAILABLE"}
    live, keep = ev_now.summarise(dynamic(st), sites(), {"IE-ESB|2": old, "IE-LDL|9": old, "IE-ESB|1": old})
    assert keep["IE-ESB|2"] == old                              # still out: keeps its first sighting
    assert keep["IE-LDL|9"] == old                              # a spell of 'unknown' doesn't reset it
    assert "IE-ESB|1" not in keep                               # working again: leaves the record
    assert live["island"]["long_out"] == 1 and live["areas"]["clare"]["long_out"] == 1


def test_sanity_limits():
    good = {"updated_utc": "2026-12-23T22:30Z", "island": {"total": 4000, "free": 3600, "in_use": 200, "out": 120, "unknown": 80}}
    assert sanity.ev(good, None) == []
    halved = good | {"updated_utc": "2026-12-23T22:45Z", "island": {"total": 1500, "free": 1500, "in_use": 0, "out": 0, "unknown": 0}}
    assert any("fell" in p for p in sanity.ev(halved, good))
    bad_sum = good | {"island": good["island"] | {"free": 10}}
    assert any("add up" in p for p in sanity.ev(bad_sum, None))
