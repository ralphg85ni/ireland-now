#!/usr/bin/env bash
# Build the site from the repo alone (no live feeds), the way the refresh workflow assembles it,
# so the browser test can load every page. Usage: tools/qa/build_local.sh [out-dir]
set -euo pipefail
OUT="${1:-_site}"
rm -rf "$OUT"; mkdir -p "$OUT"
tar --exclude=./.git --exclude=./.github --exclude=./.claude --exclude=./tools --exclude=./docs --exclude=./pipelines --exclude=./workers \
    --exclude=./tests --exclude=./node_modules --exclude=./data/raw --exclude=./data/rivers-now --exclude=./README.md \
    --exclude="./$OUT" -cf - . | tar -xf - -C "$OUT"
cp data/rivers-now/baseline.json data/rivers-now/daily.json "$OUT"/tiles/rivers-now/ 2>/dev/null || true
python pipelines/areas.py "$OUT"
python pipelines/hub_status.py "$OUT"
python pipelines/unusual.py "$OUT" >/dev/null
python pipelines/status.py "$OUT"
echo "Built $OUT"
