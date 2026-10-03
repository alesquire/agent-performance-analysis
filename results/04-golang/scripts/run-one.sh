#!/usr/bin/env bash
# One benchmark run: fresh PostgreSQL + collector + app process + k6 gRPC load, all pinned to separate vCPUs.
# Run as root inside WSL:
#   run-one.sh <variant> <rate> <warmup_s> <measure_s> <outdir> [closed-vus]
# Variants: baseline | native | agent (+ diagnostics: *-noexport, *-off; bench.env app_env).
# With [closed-vus] set, k6 runs a closed loop (calibration) and <rate> is ignored.
# WINDOW (env, default 60 s) is the k6 latency window length inside the measure phase.
# DIAG=1 (env): per-logical-CPU host data (host-cpus.csv), as in task 03.
set -euo pipefail
source "$(dirname "$0")/bench.env"

VARIANT=$1 RATE=$2 WARMUP=$3 MEASURE=$4 OUT=$5 CLOSED_VUS=${6:-}
WINDOW=${WINDOW:-60}
POWERSHELL=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
HOST_STOP=/mnt/c/Users/Al/AppData/Local/Temp/bench-host-sampler.stop   # host-sampler.ps1 exits when it exists
UNITS="bench-k6 bench-app bench-col bench-pg"
mkdir -p "$OUT"; chown "$RUN_USER" "$OUT"

stop_host_sampler() { touch "$HOST_STOP" 2>/dev/null || true; }
cleanup() {
  systemctl stop $UNITS >/dev/null 2>&1 || true
  systemctl reset-failed $UNITS >/dev/null 2>&1 || true
  for p in ${SAMPLER:-} ${HOSTS:-} ${HOSTCPUS:-}; do kill "$p" 2>/dev/null || true; done
  stop_host_sampler
}
trap cleanup EXIT
cleanup

run_unit() {  # run_unit <name> <cpus> <extra systemd props...> -- <cmd...>
  local name=$1 cpus=$2; shift 2
  local props=()
  while [[ $1 != -- ]]; do props+=(-p "$1"); shift; done; shift
  systemd-run -q --unit="$name" -p AllowedCPUs="$cpus" -p User="$RUN_USER" -p WorkingDirectory="$OUT" \
    -p StandardOutput=truncate:"$OUT/$name.log" -p StandardError=truncate:"$OUT/$name.log" "${props[@]}" "$@"
}

clocks() { python3 -c 'import time;print(time.monotonic(), time.clock_gettime(time.CLOCK_MONOTONIC_RAW))'; }
read -r MONO0 RAW0 < <(clocks)

# --- host sampler (Windows side), as in task 03 ------------------------------------------------
if [[ -x $POWERSHELL ]]; then
  rm -f "$HOST_STOP"
  WIN_SCRIPTS=$(wslpath -m "$SCRIPTS")
  taskset -c "$MISC_CPUS" "$POWERSHELL" -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPTS/host-sampler.ps1" \
    -Seconds $(( WARMUP + MEASURE + 300 )) -StopFile "$(wslpath -m "$HOST_STOP")" 2>/dev/null | tr -d '\r' > "$OUT/host.csv" &
  HOSTS=$!
  if [[ ${DIAG:-0} == 1 ]]; then
    taskset -c "$MISC_CPUS" "$POWERSHELL" -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPTS/host-cpus.ps1" \
      -Seconds $(( WARMUP + MEASURE + 300 )) -StopFile "$(wslpath -m "$HOST_STOP")" 2>/dev/null | tr -d '\r' > "$OUT/host-cpus.csv" &
    HOSTCPUS=$!
  fi
fi

# --- PostgreSQL (fresh process on the reused read-only cluster) and collector -------------------
# shellcheck disable=SC2086
run_unit bench-pg "$PG_CPUS" -- "$PG_BIN/postgres" -D "$PG_DATA" $PG_OPTS
for _ in $(seq 100); do "$PG_BIN/pg_isready" -q -h 127.0.0.1 -p "$PG_PORT" && break; sleep 0.1; done
run_unit bench-col "$COL_CPUS" -- /usr/bin/otelcol --config "$SCRIPTS/otelcol-nop.yaml"
for _ in $(seq 50); do curl -sf -o /dev/null http://127.0.0.1:8888/metrics && break; sleep 0.1; done

# --- app ---------------------------------------------------------------------------------------
APP_BIN=$(app_bin "$VARIANT")
APP_ENV=$(app_env "$VARIANT")
ENVP=(); for kv in $APP_ENV; do ENVP+=("Environment=$kv"); done
AGENT=0; [[ $VARIANT == agent* ]] && AGENT=1
TRACED=1; [[ $VARIANT == baseline || $VARIANT == *-off || $VARIANT == *-noexport ]] && TRACED=0
# stdout = the service's per-request slog records -> /dev/null (formatted and written like in production, but
# 30 min x 10k req/s would fill the disk); stderr = gctrace + errors -> bench-app.log
T0=$(date +%s%N)
systemd-run -q --unit=bench-app -p AllowedCPUs="$APP_CPUS" -p User="$RUN_USER" -p WorkingDirectory="$OUT" \
  -p MemoryMax="$APP_MEMORY_MAX" -p MemorySwapMax=0 -p StandardOutput=null -p StandardError=truncate:"$OUT/bench-app.log" \
  "${ENVP[@]/#/-p}" "$APP_BIN"
APP_PID=$(systemctl show -p MainPID --value bench-app)
taskset -c "$MISC_CPUS" python3 "$SCRIPTS/sampler.py" "$OUT/samples.csv" "$APP_PID" &
SAMPLER=$!

# --- startup: time to the first successful ListProducts -------------------------------------------
READY_MS=$(taskset -c "$MISC_CPUS" "$BIN/pcprobe" wait "$APP_ADDR" 60) || { echo "app did not become ready" >&2; exit 1; }
READY_MS=$(( ($(date +%s%N) - T0) / 1000000 ))
cg=/sys/fs/cgroup/system.slice/bench-app.service
STARTUP_CPU_USEC=$(awk '$1=="usage_usec" {print $2}' $cg/cpu.stat)
STARTUP_RSS_KB=$(awk '/^VmRSS/ {print $2}' /proc/$APP_PID/status)

# --- load --------------------------------------------------------------------------------------
K6ENV=(-e RATE="$RATE" -e WARMUP="$WARMUP" -e MEASURE="$MEASURE" -e WINDOW="$WINDOW" -e ADDR="$APP_ADDR" -e SUMMARY="$OUT/k6-summary.json")
[[ -n $CLOSED_VUS ]] && K6ENV+=(-e MODE=closed -e VUS="$CLOSED_VUS")
LOAD_START_MS=$(date +%s%3N)
run_unit bench-k6 "$K6_CPUS" LimitNOFILE=65536 -- /usr/bin/k6 run --quiet --no-color "${K6ENV[@]}" "$SCRIPTS/productcatalog.js"
while systemctl is-active -q bench-k6; do sleep 1; done
LOAD_END_MS=$(date +%s%3N)
stop_host_sampler
[[ -s $OUT/k6-summary.json ]] || { echo "k6 failed (no summary): $(head -c 300 "$OUT/bench-k6.log")" >&2; exit 1; }

# --- after-load facts --------------------------------------------------------------------------
SPANS=$(curl -s http://127.0.0.1:8888/metrics | awk '/^otelcol_receiver_accepted_spans/ {s+=$2} END {print s+0}')
cat /proc/"$APP_PID"/smaps_rollup > "$OUT/smaps_rollup.txt" 2>/dev/null || true
cat /proc/"$APP_PID"/status > "$OUT/proc_status.txt" 2>/dev/null || true
PG_CPU_USEC=$(awk '$1=="usage_usec" {print $2}' /sys/fs/cgroup/system.slice/bench-pg.service/cpu.stat 2>/dev/null || echo 0)
systemctl stop bench-app
wait "$SAMPLER" 2>/dev/null || true
read -r MONO1 RAW1 < <(clocks)
SKEW_PPM=$(awk -v m0="$MONO0" -v r0="$RAW0" -v m1="$MONO1" -v r1="$RAW1" 'BEGIN {printf "%.0f", ((m1-m0)/(r1-r0)-1)*1e6}')

cat > "$OUT/run.json" <<EOF
{
  "variant": "$VARIANT", "agent": $AGENT, "traced": $TRACED, "app_bin": "$APP_BIN", "app_sha256": "$(sha256sum "$APP_BIN" | cut -c1-16)",
  "rate": $RATE, "closed_vus": "${CLOSED_VUS}", "warmup_s": $WARMUP, "measure_s": $MEASURE, "window_s": $WINDOW,
  "app_cpus": "$APP_CPUS", "pg_cpus": "$PG_CPUS", "app_env": "$APP_ENV",
  "start_epoch_ms": $((T0 / 1000000)), "ready_ms": $READY_MS,
  "startup_cpu_usec": $STARTUP_CPU_USEC, "startup_rss_kb": $STARTUP_RSS_KB,
  "load_start_ms": $LOAD_START_MS, "load_end_ms": $LOAD_END_MS, "pg_cpu_usec_total": ${PG_CPU_USEC:-0},
  "spans_accepted": $SPANS, "clock_skew_ppm": $SKEW_PPM
}
EOF
chown -R "$RUN_USER" "$OUT"
echo "done: $OUT (ready ${READY_MS} ms, spans $SPANS, clock skew ${SKEW_PPM} ppm)"
