#!/usr/bin/env bash
# Runs the full matrix: {no-agent, agent} x {no-jfr, jfr} x rate levels. Fresh JVM per run.
# Run order is interleaved per rate level so slow drift of the host hits all variants alike.
#   run-matrix.sh <max_rps> <warmup_s> <measure_s> <outdir> [level percents, default "25 50 75"]
set -euo pipefail
source "$(dirname "$0")/bench.env"
MAX_RPS=$1 WARMUP=$2 MEASURE=$3 OUT=$4
LEVELS=${5:-"25 50 75"}
mkdir -p "$OUT"
log() { echo "$(date '+%F %T') $*" | tee -a "$OUT/matrix.log"; }

log "matrix start: max_rps=$MAX_RPS levels=$LEVELS warmup=${WARMUP}s measure=${MEASURE}s"
for pct in $LEVELS; do
  rate=$(( MAX_RPS * pct / 100 ))
  for variant in "0 0" "1 0" "0 1" "1 1"; do
    read -r agent jfr <<< "$variant"
    name="rate${pct}pct-${rate}rps-agent${agent}-jfr${jfr}"
    log "run $name"
    if ! "$SCRIPTS/run-one.sh" "$agent" "$jfr" "$rate" "$WARMUP" "$MEASURE" "$OUT/$name" >> "$OUT/matrix.log" 2>&1; then
      log "FAILED $name"
    fi
  done
done
log "matrix done"
chown -R "$RUN_USER" "$OUT"
