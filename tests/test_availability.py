import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
import availability as a  # noqa: E402

NOW = datetime(2027, 1, 3, 12, 7, tzinfo=timezone.utc)
LATER = datetime(2027, 3, 1, tzinfo=timezone.utc)


def test_outage_counts_from_last_reading_and_missed_runs_are_left_out(tmp_path):
    slots = {}
    t = NOW - timedelta(hours=30)
    while t < NOW - timedelta(hours=5):
        a.mark(slots, t, "x", True, t)
        t += a.SLOT
    a.mark(slots, NOW, "x", False, NOW - timedelta(hours=5))    # nothing checked in between
    assert sum(v["x"] == "0" for v in slots.values()) == 20     # 5 hours of slots
    a.save(tmp_path, slots, NOW)
    got = a.figure(a.load(tmp_path, NOW), NOW, ["x"])
    assert got["pct"] == 83.3 and got["since"] == "2027-01-02"


def test_no_figure_before_a_day_of_checks():
    slots = {}
    a.mark(slots, NOW, "x", True, NOW)
    assert a.figure(slots, NOW, ["x"]) is None


def test_one_miss_is_never_rounded_up_to_100():
    slots = {}
    for i in range(2000):
        a.mark(slots, LATER - i * a.SLOT, "x", i != 5)
    assert a.figure(slots, LATER, ["x"])["pct"] == 99.9


def test_seed_fills_gaps_but_never_overrides_the_log(tmp_path):
    (tmp_path / "seed-x.csv").write_text("slot_utc,x\n2027-01-01T00:00Z,0\n2027-01-01T00:15Z,0\n")
    slots = {"2027-01-01T00:00Z": {"x": "1"}}
    a.seed(tmp_path, slots)
    assert slots == {"2027-01-01T00:00Z": {"x": "1"}, "2027-01-01T00:15Z": {"x": "0"}}
