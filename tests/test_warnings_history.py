"""Warnings history: trusting only coverage lines, and the county totals that came from it."""
import json
from pathlib import Path

import build

ROOT = Path(__file__).resolve().parents[1]


def test_region_lines():
    assert build.region_line("Affected Regions: Cork, Kerry")
    assert build.region_line("Status Red - Storm warning for Cork, Kerry and Clare")
    assert not build.region_line("Message: Storm Eunice will track over Ireland")


def test_counties_in_text():
    assert build.counties_in("Clare, Galway, Waterford and Cork") == {"Clare", "Galway", "Waterford", "Cork"}
    assert build.counties_in("Message: winds in Cork") == set()


def test_county_totals_regression():
    d = json.loads((ROOT / "data" / "warnings-history" / "ie-counties.json").read_text())
    assert d["counties"]["Cork"]["years"]["2025"]["total"] == 90
    assert len(d["counties"]) == 26
