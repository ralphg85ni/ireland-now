"""Storms: measuring warnings, and regressions on the archive bug fixed in December 2026."""
import json
from datetime import datetime
from pathlib import Path

import storms

ROOT = Path(__file__).resolve().parents[1]


def w(level, counties, side="IE"):
    return {"side": side, "level": level, "type": "Wind", "counties": set(counties),
            "onset": datetime(2026, 1, 1, 6), "expiry": datetime(2026, 1, 1, 18), "named": set()}


def test_measure_counts_each_county_once_at_its_highest_level():
    m = storms.measure([w("yellow", ["Cork", "Kerry", "Clare"]), w("orange", ["Cork", "Kerry"]), w("red", ["Kerry"])], "IE")
    assert (m["counties_red"], m["counties_orange_or_red"], m["counties_any"]) == (1, 2, 3)
    assert m["highest"] == "red" and m["hours"] == 12


def test_history_regressions():
    h = json.loads((ROOT / "data" / "storms" / "history.json").read_text())
    by = {s["name"]: s for s in h["storms"]}
    assert by["Éowyn"]["ie"]["counties_red"] == 26 and by["Ophelia"]["ie"]["counties_red"] == 26
    # Eunice's red warning covered four counties, not the whole country (the "Ireland" keyword bug)
    assert set(by["Eunice"]["ie"]["red"]) == {"Clare", "Cork", "Kerry", "Waterford"}
    ranks = sorted(s["rank"] for s in h["storms"] if s.get("rank"))
    assert ranks == list(range(1, len(ranks) + 1))
