"""Wind log: readings merge without duplicates, and the month's share is energy-weighted."""
import csv
import importlib
import json
from datetime import datetime

import pytest


@pytest.fixture
def ww(tmp_path, monkeypatch):
    import wasted_wind
    m = importlib.reload(wasted_wind)
    monkeypatch.setattr(m, "HIST", tmp_path / "history")
    monkeypatch.setattr(m, "MONTHLY", tmp_path / "wind-monthly.json")
    return m, tmp_path


def test_merge_and_monthly_share(ww):
    m, d = ww
    today = datetime(2026, 12, 24, 0, 30)
    m.log_readings({"IE": {"23-Dec-2026 23:45:00": (2000, 4000), "24-Dec-2026 00:00:00": (1000, 4000)},
                    "NI": {"23-Dec-2026 23:45:00": (300, 1000)}}, today)
    # the next run sees an overlapping reading again, plus a new one
    m.log_readings({"IE": {"24-Dec-2026 00:00:00": (1000, 4000), "24-Dec-2026 00:15:00": (3000, 4000)}}, today)
    rows = list(csv.DictReader((d / "history" / "wind-2026-12.csv").open()))
    assert len(rows) == 4                                         # no duplicates
    ie = json.loads((d / "wind-monthly.json").read_text())["months"]["2026-12"]["IE"]
    assert ie["wind_share_pct"] == 50.0 and ie["readings"] == 3   # 6000 MW / 12000 MW
    assert ie["expected"] == 31 * 96 and ie["complete"] is False


def test_backfill_only_when_the_month_has_no_log(ww):
    m, d = ww
    days = m.backfill_days(datetime(2026, 12, 24))
    assert [x.day for x in days] == list(range(1, 23))           # 1st to the 22nd; yesterday and today come anyway
    (d / "history").mkdir()
    (d / "history" / "wind-2026-12.csv").write_text("time_local,region,wind_mw,demand_mw\n")
    assert m.backfill_days(datetime(2026, 12, 24)) == []
