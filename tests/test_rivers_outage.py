"""With no current OPW readings, nothing may read as an all-clear: hub line, standout line and status page."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
import hub_status  # noqa: E402
import status  # noqa: E402
import unusual  # noqa: E402


def site(tmp_path, ages_h):
    now = datetime.now(timezone.utc)
    gauges = [{"t": (now - timedelta(hours=a)).strftime("%Y-%m-%dT%H:%M"), "stale": a > 6, "band": 1} for a in ages_h]
    d = tmp_path / "tiles" / "rivers-now"
    d.mkdir(parents=True)
    (d / "data.json").write_text(json.dumps({"updated": now.isoformat(timespec="minutes"), "gauges": gauges}))
    return tmp_path


def test_stopped_readings(tmp_path):
    s = site(tmp_path, [4, 5, 5, 0.2])                  # one gauge still reporting can't hide the rest
    assert hub_status.rivers(s, s / "none")["tone"] == "stale"
    line = unusual.rivers(s)["line"]
    assert "No current river readings" in line and "Nothing unusual" not in line
    assert status.rivers(s, True)["state"] == "stale"


def test_current_readings(tmp_path):
    s = site(tmp_path, [0.2, 0.5, 1])
    assert hub_status.rivers(s, s / "none")["tone"] == "none"
    assert unusual.rivers(s)["line"].startswith("Nothing unusual")
    assert status.rivers(s, True)["state"] == "ok"
