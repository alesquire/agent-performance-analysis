#!/usr/bin/env bash
# Pre-qualification runs (tests.md §8), all at one rate (60 % of the calibrated maximum), interleaved by question:
#   P1/P3  default runtime config          baseline, agent      -> burn-in time (JIT timeline), thread-pool growth, flatness
#   P2     DATAS off (classic Server GC)   baseline, agent      -> does adaptive GC sizing differ per variant / break flatness?
#   P5     dotnet-counters off             baseline             -> cost of the diagnostic channel (compare with P1 baseline)
# Run as root inside WSL:   prequal.sh <rate> <warmup_s> <measure_s> <outdir>
# Then: analyze.py / flatness.py per group, timeline.py for the burn-in charts.
set -euo pipefail
source "$(dirname "$0")/bench.env"
RATE=$1 WARMUP=$2 MEASURE=$3 OUT=$4
mkdir -p "$OUT"
log() { echo "$(date '+%F %T') $*" | tee -a "$OUT/prequal.log"; }

run() {  # run <group> <name> <agent> [env assignments...]
  local group=$1 name=$2 agent=$3; shift 3
  log "run $group/$name ($*)"
  if ! env "$@" "$SCRIPTS/run-one.sh" "$agent" 0 "$RATE" "$WARMUP" "$MEASURE" "$OUT/$group/$name" >> "$OUT/prequal.log" 2>&1; then
    log "FAILED $group/$name"
  fi
}

log "prequal start: rate=$RATE warmup=${WARMUP}s measure=${MEASURE}s app_env=${APP_ENV:-}"
run p1-default  baseline 0
run p1-default  agent    1
run p2-datasoff baseline 0 APP_ENV="${APP_ENV:-} DOTNET_GCDynamicAdaptationMode=0"
run p2-datasoff agent    1 APP_ENV="${APP_ENV:-} DOTNET_GCDynamicAdaptationMode=0"
run p5-nocounters baseline 0 COUNTERS=0
log "prequal done"
chown -R "$RUN_USER" "$OUT"   # analysis runs as $RUN_USER and writes into the group folders

for g in p1-default p2-datasoff p5-nocounters; do
  runuser -u "$RUN_USER" -- python3 "$SCRIPTS/analyze.py" "$OUT/$g" "$OUT/$g" > /dev/null || true
  runuser -u "$RUN_USER" -- python3 "$SCRIPTS/flatness.py" "$OUT/$g" > "$OUT/$g/flatness.txt" 2>&1 || true
  runuser -u "$RUN_USER" -- python3 "$SCRIPTS/timeline.py" "$OUT/$g/timeline.png" "$OUT/$g"/*/ > /dev/null 2>&1 || true
done
chown -R "$RUN_USER" "$OUT"
log "analysis done"
