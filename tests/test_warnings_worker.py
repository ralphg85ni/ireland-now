"""Runs the warnings service's JavaScript test (tests/warnings_worker.mjs)."""
import subprocess
from pathlib import Path


def test_warnings_worker_rejects_a_cut_off_feed():
    script = Path(__file__).with_name("warnings_worker.mjs")
    r = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
