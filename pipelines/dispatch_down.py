"""Monthly dispatch-down pipeline.

Downloads SONI's "Historical Monthly & Qtrly DD Summary Report" workbook and keeps
a copy in data/raw/ so every month's version is archived in git.

Step 1 (this version): download and write a plain-text outline of every sheet to
data/raw/soni-dd-summary-outline.txt, so the parser can be written against the
real layout. Step 2 will turn it into data/wasted-wind/monthly.json.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

SOURCE_URL = "https://cms.soni.ltd.uk/sites/default/files/publications/DD%20Summary%20Report_0.xlsx"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "soni-dd-summary.xlsx"
OUTLINE = ROOT / "data" / "raw" / "soni-dd-summary-outline.txt"


def download() -> None:
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "ireland-now (open data hobby project)"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = resp.read()
    if not body.startswith(b"PK"):
        raise ValueError("download is not an xlsx file")
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(body)
    print(f"Saved {RAW} ({len(body):,} bytes)")


def outline(max_rows: int = 40, max_cols: int = 20) -> None:
    from openpyxl import load_workbook

    wb = load_workbook(RAW, read_only=True, data_only=True)
    lines = []
    for ws in wb.worksheets:
        lines.append(f"=== {ws.title} (rows={ws.max_row}, cols={ws.max_column}) ===")
        for i, row in enumerate(ws.iter_rows(max_col=max_cols, values_only=True), start=1):
            if i > max_rows:
                break
            cells = ["" if v is None else str(v) for v in row]
            if any(cells):
                lines.append(f"{i:>3}: " + " | ".join(cells))
        lines.append("")
    OUTLINE.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUTLINE}")


def main() -> int:
    try:
        download()
    except Exception as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        return 1
    outline()
    return 0


if __name__ == "__main__":
    sys.exit(main())
