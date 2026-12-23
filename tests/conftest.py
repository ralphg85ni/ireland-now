# Make pipelines/ and tools/ importable from the tests.
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("pipelines", "tools/checks", "tools/narrative", "tools/warnings_history", "tools/qa"):
    sys.path.insert(0, str(ROOT / p))
