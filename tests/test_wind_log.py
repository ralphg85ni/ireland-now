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


def test_backfill_fills_missing_days_a_few_at_a_time(ww):
    m, d = ww
    days = m.backfill_days(datetime(2026, 12, 24))
    assert [x.day for x in days] == [1, 2, 3, 4, 5, 6]           # oldest first, 6 per run
    (d / "history").mkdir()
    rows = ["time_local,region,wind_mw,demand_mw"]
    for day in range(1, 23):                                     # 1st–22nd complete, except the 5th for NI
        for q in range(96):
            t = f"2026-12-{day:02d}T{q // 4:02d}:{q % 4 * 15:02d}"
            rows.append(f"{t},IE,1,2")
            if day != 5:
                rows.append(f"{t},NI,1,2")
    (d / "history" / "wind-2026-12.csv").write_text("\n".join(rows) + "\n")
    assert [x.day for x in m.backfill_days(datetime(2026, 12, 24))] == [5]
