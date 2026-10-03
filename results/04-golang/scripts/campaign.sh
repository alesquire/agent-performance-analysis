#!/usr/bin/env bash
# Full campaign: matrix + all analysis, copied to the results folder. Run as root inside WSL:
#   campaign.sh <name> <max_rps> <warmup_s> <measure_s> [level percents, default "25 50 75"]
# Analysis steps are non-fatal: the runs are the product; the analysis can be re-run (stable-window.sh).
# Raw runs:   /opt/perf/runs/t04/<name>/matrix/<run>/
# Results:    results/04-golang/raw/<name>/ (summary, comparison, flatness, charts, per-run small files)
set -euo pipefail
source "$(dirname "$0")/bench.env"
NAME=$1 MAX=$2 WARMUP=$3 MEASURE=$4 LEVELS=${5:-"25 50 75"}
export WINDOW=${WINDOW:-60}
M=$RUNS_DIR/$NAME/matrix
R=$(dirname "$SCRIPTS")/raw/$NAME
log_err() { echo "$(date '+%F %T') $*" | tee -a "$M/matrix.log"; }

bash "$SCRIPTS/run-matrix.sh" "$MAX" "$WARMUP" "$MEASURE" "$M" "$LEVELS"

echo "$(date '+%F %T') analysis" | tee -a "$M/matrix.log"
mkdir -p "$R/charts" "$R/runs"
for step in "analyze.py $M $M" "flatness.py $M --json $M/flatness.json" "plots.py $M $R/charts"; do
  [[ -f $SCRIPTS/${step%% *} ]] || continue
  # shellcheck disable=SC2086
  runuser -u "$RUN_USER" -- python3 "$SCRIPTS"/$step > "$M/${step%%.py*}.out" 2>&1 || log_err "analysis step failed: ${step%% *}"
done
cp "$M"/matrix.log "$R"/; cp "$M"/summary.* "$M"/comparison.md "$M"/flatness.* "$R"/ 2>/dev/null || true
# small per-run files (gctrace extracted from the app's stderr)
for d in "$M"/*/; do
  n=$(basename "$d"); mkdir -p "$R/runs/$n"
  cp "$d"/{run.json,k6-summary.json,samples.csv,host.csv,host-cpus.csv,smaps_rollup.txt,proc_status.txt} "$R/runs/$n"/ 2>/dev/null || true
  grep '^gc ' "$d/bench-app.log" > "$R/runs/$n/gctrace.txt" 2>/dev/null || true
done
chown -R "$RUN_USER" "$M"
echo "$(date '+%F %T') campaign $NAME complete: $R" | tee -a "$M/matrix.log"
