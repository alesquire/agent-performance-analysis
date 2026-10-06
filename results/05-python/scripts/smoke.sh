#!/usr/bin/env bash
# Smoke test of the 3-variant pipeline: short runs of every variant (not for results). Run as root inside WSL:
#   smoke.sh [rate, default 2000]
set -euo pipefail
S=$(dirname "$0")
source "$S/bench.env"
RATE=${1:-2000}
M=$RUNS_DIR/smoke/matrix
rm -rf "$M"
VARIANTS="baseline;native;agent" bash "$S/run-matrix.sh" "$RATE" 30 60 "$M" "100"
python3 "$S/runstats.py" --table "$M"/*/
for d in "$M"/*/; do
  printf '%-40s spans/req %s\n' "$(basename "$d")" \
    "$(python3 "$S/runstats.py" "$d" | jq -r '.spans_per_req * 1000 | round / 1000')"
done
