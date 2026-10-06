#!/usr/bin/env bash
# Runs the matrix: variants x rate levels x repetitions. Fresh app process (and PostgreSQL, collector) per run.
# Run order is interleaved: per level, each repetition runs all variants back to back, so slow drift of the
# host hits all variants alike. Levels run in the order given (e.g. "60 40 20" puts the heaviest level first).
#   run-matrix.sh <max_rps> <warmup_s> <measure_s> <outdir> [level percents, default "25 50 75"]
# Env:
#   VARIANTS       variants separated by ';' (baseline|native|agent, diagnostics see bench.env), default "baseline;native;agent"
#   REPS           repetitions per variant and level      default 1
#   REPS_BY_LEVEL  per-level override, e.g. "60=2" or "60=2,40=1" (other levels use REPS)
set -euo pipefail
source "$(dirname "$0")/bench.env"
MAX_RPS=$1 WARMUP=$2 MEASURE=$3 OUT=$4
LEVELS=${5:-"25 50 75"}
VARIANTS=${VARIANTS:-"baseline;native;agent"}
REPS=${REPS:-1}
REPS_BY_LEVEL=${REPS_BY_LEVEL:-}
mkdir -p "$OUT"
log() { echo "$(date '+%F %T') $*" | tee -a "$OUT/matrix.log"; }

reps_for() {  # reps_for <pct>
  local pair
  for pair in ${REPS_BY_LEVEL//,/ }; do
    if [[ ${pair%%=*} == "$1" ]]; then echo "${pair#*=}"; return; fi
  done
  echo "$REPS"
}

IFS=';' read -r -a VARIANT_LIST <<< "$VARIANTS"
total=0
for pct in $LEVELS; do total=$(( total + ${#VARIANT_LIST[@]} * $(reps_for "$pct") )); done
log "matrix start: max_rps=$MAX_RPS levels=$LEVELS warmup=${WARMUP}s measure=${MEASURE}s variants=$VARIANTS reps=$REPS reps_by_level=${REPS_BY_LEVEL:-none} runs=$total"
for pct in $LEVELS; do
  rate=$(( MAX_RPS * pct / 100 ))
  nrep=$(reps_for "$pct")
  for rep in $(seq 1 "$nrep"); do
    for variant in "${VARIANT_LIST[@]}"; do
      vname=$variant
      name="rate${pct}pct-${rate}rps-${vname}"
      (( nrep > 1 )) && name="$name-r$rep"
      log "run $name"
      if ! "$SCRIPTS/run-one.sh" "$vname" "$rate" "$WARMUP" "$MEASURE" "$OUT/$name" >> "$OUT/matrix.log" 2>&1; then
        log "FAILED $name"
      fi
    done
  done
done
log "matrix done"
chown -R "$RUN_USER" "$OUT"
