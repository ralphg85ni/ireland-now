"""Monthly dispatch-down pipeline.

Downloads SONI/EirGrid's "Historical Monthly & Qtrly DD Summary Report" workbook,
keeps a copy in data/raw/ (git history archives every version), and turns the
"DD Summary" sheet into data/wasted-wind/monthly.json.

The sheet is laid out as one block per year:
  row with the year in column E
  row of period labels: Jan Feb Mar Qtr1 Apr ... Dec Qtr4 [year total]
  rows: technology (col B, carried down) | region AI/IE/NI (col C, carried down)
        | metric Dispatch Down / Constraints / Curtailments (col D) | values...
Values are fractions (0.12 = 12%). Blank cells mean "not published yet".

The source publishes updates by the 20th of each month.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SOURCE_URL = "https://cms.soni.ltd.uk/sites/default/files/publications/DD%20Summary%20Report_0.xlsx"
SOURCE_PAGE = "https://www.soni.ltd.uk/grid/system-and-renewable-data-reports"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "soni-dd-summary.xlsx"
OUT = ROOT / "data" / "wasted-wind" / "monthly.json"

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TECH = {"wind": "wind", "solar": "solar", "all renewables": "all"}
METRIC = {"dispatch down": "dd", "constraints": "con", "curtailments": "cur"}
REGIONS = {"AI", "IE", "NI"}


def download() -> None:
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "ireland-now (open data hobby project)"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = resp.read()
    if not body.startswith(b"PK"):
        raise ValueError("download is not an xlsx file")
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(body)
    print(f"Saved {RAW} ({len(body):,} bytes)")


def pct(value) -> float | None:
    if isinstance(value, (int, float)):
        return round(value * 100, 2)
    return None


def text(value) -> str:
    return str(value).strip() if value is not None else ""


def parse() -> dict:
    from openpyxl import load_workbook

    ws = load_workbook(RAW, read_only=True, data_only=True)["DD Summary"]
    months: dict[str, dict] = {}
    year_totals: dict[str, dict] = {}
    year = None
    columns: dict[int, str] = {}
    tech = region = None

    for row in ws.iter_rows(values_only=True):
        row = list(row) + [None] * 5
        label_e = row[4]

        # Year marker row: a 4-digit year in column E and nothing in column D.
        if isinstance(label_e, (int, float)) and 2000 < label_e < 2100 and not text(row[3]):
            year, columns, tech, region = int(label_e), {}, None, None
            continue

        # Period header row.
        if year and text(label_e) == "Jan":
            columns = {}
            for i, v in enumerate(row):
                t = text(v)
                if t in MONTHS:
                    columns[i] = f"{year}-{MONTHS.index(t) + 1:02d}"
                elif t == str(year):
                    columns[i] = "year"
            continue

        if not (year and columns):
            continue

        if text(row[1]):
            tech = TECH.get(text(row[1]).lower())
            region = None
        if text(row[2]) in REGIONS:
            region = text(row[2])
        metric = METRIC.get(text(row[3]).lower())
        if not (tech and region and metric):
            continue

        for i, period in columns.items():
            value = pct(row[i])
            if value is None:
                continue
            target = year_totals.setdefault(str(year), {}) if period == "year" \
                else months.setdefault(period, {})
            target.setdefault(tech, {}).setdefault(region, {})[metric] = value

    if not months:
        raise ValueError("no monthly figures found; the sheet layout may have changed")

    ordered = [{"month": m, **months[m]} for m in sorted(months)]
    latest = ordered[-1]["month"]
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "description": "Monthly renewable dispatch-down (constraints + curtailments) as a percentage "
                       "of available energy. AI = all-island, IE = Ireland, NI = Northern Ireland.",
        "unit": "percent",
        "latest_month": latest,
        "source": {
            "name": "EirGrid and SONI, Historical Monthly & Quarterly Dispatch Down Summary Report",
            "url": SOURCE_PAGE,
        },
        "notes": [
            "Wind figures include controllable and non-controllable wind farms.",
            "Solar reporting started in 2019 for Northern Ireland and April 2023 for Ireland.",
            "The source updates by the 20th of each month; recent months can be revised.",
        ],
        "year_to_date": year_totals,
        "months": ordered,
    }


def main() -> int:
    try:
        download()
    except Exception as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        return 1
    try:
        result = parse()
    except Exception as exc:
        print(f"Parse failed, keeping previous monthly.json: {exc}", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}: {len(result['months'])} months to {result['latest_month']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
