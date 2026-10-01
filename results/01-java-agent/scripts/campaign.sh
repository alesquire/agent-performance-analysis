#!/usr/bin/env bash
# Full campaign: matrix + all analysis, copied to the results folder. Run as root inside WSL:
#   campaign.sh <name> <max_rps> <warmup_s> <measure_s> [level percents, default "25 50 75"]
# Example (final): campaign.sh final 7600 900 900
# Raw runs:   /opt/perf/runs/<name>/matrix/<run>/
# Results:    results/01-java-agent/raw/<name>/ (summary, comparison, flatness, charts, per-run small files)
set -euo pipefail
source "$(dirname "$0")/bench.env"
NAME=$1 MAX=$2 WARMUP=$3 MEASURE=$4 LEVELS=${5:-"25 50 75"}
export WINDOW=${WINDOW:-60}
M=$RUNS_DIR/$NAME/matrix
R=$(dirname "$SCRIPTS")/raw/$NAME

bash "$SCRIPTS/run-matrix.sh" "$MAX" "$WARMUP" "$MEASURE" "$M" "$LEVELS"

echo "$(date '+%F %T') analysis" | tee -a "$M/matrix.log"
mkdir -p "$R/charts" "$R/runs"
runuser -u "$RUN_USER" -- python3 "$SCRIPTS/analyze.py" "$M" "$M" > /dev/null
runuser -u "$RUN_USER" -- python3 "$SCRIPTS/flatness.py" "$M" --json "$M/flatness.json" | tee "$M/flatness.txt"
runuser -u "$RUN_USER" -- python3 "$SCRIPTS/plots.py" "$M" "$R/charts" > /dev/null
for pct in $LEVELS; do
  runs=$(ls -d "$M"/rate${pct}pct-* 2>/dev/null)
  [[ -n $runs ]] && runuser -u "$RUN_USER" -- python3 "$SCRIPTS/timeline.py" "$R/charts/timeline-${pct}pct.png" $runs > /dev/null
done
cp "$M"/summary.* "$M"/comparison.md "$M"/flatness.* "$M"/matrix.log "$R"/
# small per-run files (JFR recordings stay in WSL: $M/<run>/app.jfr)
for d in "$M"/*/; do
  n=$(basename "$d"); mkdir -p "$R/runs/$n"
  cp "$d"/{run.json,k6-summary.json,samples.csv,host.csv,host-cpus.csv,vcpus.csv,threads.csv,jit.txt,gc.log,metaspace.txt,heap_info.txt,codecache.txt,smaps_rollup.txt} "$R/runs/$n"/ 2>/dev/null || true
done
chown -R "$RUN_USER" "$M"
echo "$(date '+%F %T') campaign $NAME complete: $R" | tee -a "$M/matrix.log"
