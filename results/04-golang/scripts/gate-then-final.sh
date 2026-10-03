#!/usr/bin/env bash
# Gate (tests.md §6), then - only if it passes - the final campaign (final.sh, 18 runs).
# Gate: 3 variants x 1 at 60% of MAX_RPS, 300 s warmup + 180 s measure, checked by gate.py.
# Start inside WSL as root:
#   systemd-run --unit=bench-campaign -p WorkingDirectory=/opt/perf bash /mnt/d/Puzzle/jfr/JFR/results/04-golang/scripts/gate-then-final.sh
set -euo pipefail
S=$(dirname "$0")
source "$S/bench.env"
MAX_RPS=$(cat "$S/max_rps")
M=$RUNS_DIR/gate/matrix
rm -rf "$M"
VARIANTS="baseline;native;agent" WINDOW=60 bash "$S/run-matrix.sh" "$MAX_RPS" 300 180 "$M" "60"
set +e
VERDICT=$(python3 "$S/gate.py" "$M")
set -e
echo "$(date '+%F %T') GATE: $VERDICT" | tee -a "$M/matrix.log"
mkdir -p "$(dirname "$S")/raw/gate"
python3 "$S/runstats.py" --table "$M"/*/ > "$(dirname "$S")/raw/gate/gate.txt"
echo "$VERDICT" >> "$(dirname "$S")/raw/gate/gate.txt"
cp "$M/matrix.log" "$(dirname "$S")/raw/gate/"
chown -R "$RUN_USER" "$M" "$(dirname "$S")/raw/gate" 2>/dev/null || true
if [[ $VERDICT != True* ]]; then
  echo "GATE failed: final campaign NOT started" | tee -a "$M/matrix.log"
  exit 1
fi
[[ ${GATE_ONLY:-0} == 1 ]] && exit 0
bash "$S/final.sh"
