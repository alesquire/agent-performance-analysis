#!/usr/bin/env bash
# One benchmark run: fresh PostgreSQL + collector + app (gunicorn master + WORKERS uvicorn workers) + k6 HTTP load,
# all pinned to separate vCPUs. Run as root inside WSL:
#   run-one.sh <variant> <rate> <warmup_s> <measure_s> <outdir> [closed-vus]
# Variants: baseline | native | agent (bench.env app_cmd / app_env).
# With [closed-vus] set, k6 runs a closed loop (calibration) and <rate> is ignored.
# WINDOW (env, default 60 s) is the k6 latency window length inside the measure phase.
# DIAG=1 (env): per-logical-CPU host data (host-cpus.csv), as in tasks 03/04.
set -euo pipefail
source "$(dirname "$0")/bench.env"

VARIANT=$1 RATE=$2 WARMUP=$3 MEASURE=$4 OUT=$5 CLOSED_VUS=${6:-}
WINDOW=${WINDOW:-60}
POWERSHELL=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
HOST_STOP=/mnt/c/Users/Al/AppData/Local/Temp/bench-host-sampler.stop   # host-sampler.ps1 exits when it exists
UNITS="bench-k6 bench-app bench-col bench-pg"
CG=/sys/fs/cgroup/system.slice/bench-app.service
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

# Sum of a /proc/<pid>/<file> field over all app processes (master + workers), kB.
procs_kb() {  # procs_kb <field> [status|smaps_rollup]
  local k=0 p v
  for p in $(cat "$CG/cgroup.procs" 2>/dev/null); do
    v=$(awk -v f="$1:" '$1==f {print $2}' "/proc/$p/${2:-status}" 2>/dev/null || true)
    k=$(( k + ${v:-0} ))
  done
  echo $k
}

# --- host sampler (Windows side), as in tasks 03/04 ----------------------------------------------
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
APP_CMD=$(app_cmd "$VARIANT")
APP_ENV=$(app_env "$VARIANT")
ENVP=(); for kv in $APP_ENV; do ENVP+=("-pEnvironment=$kv"); done
AGENT=0; [[ $VARIANT == agent* ]] && AGENT=1
TRACED=1; [[ $VARIANT == baseline ]] && TRACED=0
# No access log (gunicorn's default); warnings and errors of master and workers -> bench-app.log
T0=$(date +%s%N)
# shellcheck disable=SC2086
systemd-run -q --unit=bench-app -p AllowedCPUs="$APP_CPUS" -p User="$RUN_USER" -p WorkingDirectory="$OUT" \
  -p MemoryMax="$APP_MEMORY_MAX" -p MemorySwapMax=0 \
  -p StandardOutput=truncate:"$OUT/bench-app.log" -p StandardError=truncate:"$OUT/bench-app.log" \
  "${ENVP[@]}" $APP_CMD
APP_PID=$(systemctl show -p MainPID --value bench-app)   # gunicorn master (opentelemetry-instrument execs into it)
taskset -c "$MISC_CPUS" python3 "$SCRIPTS/sampler.py" "$OUT/samples.csv" "$APP_PID" &
SAMPLER=$!

# --- startup: time to the first successful request. Every worker imports the app itself after the fork. ----------
ready=0
for _ in $(seq 3000); do
  [[ $(taskset -c "$MISC_CPUS" curl -s -o /dev/null -w '%{http_code}' --max-time 1 "http://$APP_ADDR/api/pettypes" 2>/dev/null) == 200 ]] \
    && { ready=1; break; }
  sleep 0.01
done
(( ready )) || { echo "app did not become ready: $(tail -c 500 "$OUT/bench-app.log")" >&2; exit 1; }
READY_MS=$(( ($(date +%s%N) - T0) / 1000000 ))
sleep 1   # let the remaining workers finish their imports before the CPU and memory snapshot
STARTUP_CPU_USEC=$(awk '$1=="usage_usec" {print $2}' "$CG/cpu.stat")
STARTUP_PROCS=$(wc -l < "$CG/cgroup.procs")
STARTUP_RSS_KB=$(procs_kb VmRSS)
STARTUP_PSS_KB=$(procs_kb Pss smaps_rollup)

# --- load --------------------------------------------------------------------------------------
K6ENV=(-e RATE="$RATE" -e WARMUP="$WARMUP" -e MEASURE="$MEASURE" -e WINDOW="$WINDOW" -e BASE_URL="http://$APP_ADDR" -e SUMMARY="$OUT/k6-summary.json")
[[ -n $CLOSED_VUS ]] && K6ENV+=(-e MODE=closed -e VUS="$CLOSED_VUS")
[[ ${NOREUSE:-0} == 1 ]] && K6ENV+=(-e NOREUSE=1)
LOAD_START_MS=$(date +%s%3N)
run_unit bench-k6 "$K6_CPUS" LimitNOFILE=65536 -- /usr/bin/k6 run --quiet --no-color "${K6ENV[@]}" "$SCRIPTS/petclinic.js"
while systemctl is-active -q bench-k6; do sleep 1; done
LOAD_END_MS=$(date +%s%3N)
stop_host_sampler
[[ -s $OUT/k6-summary.json ]] || { echo "k6 failed (no summary): $(head -c 300 "$OUT/bench-k6.log")" >&2; exit 1; }

# --- after-load facts --------------------------------------------------------------------------
SPANS=$(curl -s http://127.0.0.1:8888/metrics | awk '/^otelcol_receiver_accepted_spans/ {s+=$2} END {print s+0}')
: > "$OUT/smaps_rollup.txt"; : > "$OUT/proc_status.txt"
for p in $(sort -n "$CG/cgroup.procs"); do   # master first (lowest pid), then the workers
  { echo "== pid $p $(tr '\0' ' ' < "/proc/$p/cmdline" | cut -c1-160)"; cat "/proc/$p/smaps_rollup"; } >> "$OUT/smaps_rollup.txt" 2>/dev/null || true
  { echo "== pid $p"; cat "/proc/$p/status"; } >> "$OUT/proc_status.txt" 2>/dev/null || true
done
PG_CPU_USEC=$(awk '$1=="usage_usec" {print $2}' /sys/fs/cgroup/system.slice/bench-pg.service/cpu.stat 2>/dev/null || echo 0)
systemctl stop bench-app
wait "$SAMPLER" 2>/dev/null || true
read -r MONO1 RAW1 < <(clocks)
SKEW_PPM=$(awk -v m0="$MONO0" -v r0="$RAW0" -v m1="$MONO1" -v r1="$RAW1" 'BEGIN {printf "%.0f", ((m1-m0)/(r1-r0)-1)*1e6}')

cat > "$OUT/run.json" <<EOF
{
  "variant": "$VARIANT", "agent": $AGENT, "traced": $TRACED, "app_cmd": "$APP_CMD", "workers": $WORKERS,
  "rate": $RATE, "closed_vus": "${CLOSED_VUS}", "warmup_s": $WARMUP, "measure_s": $MEASURE, "window_s": $WINDOW,
  "noreuse": ${NOREUSE:-0}, "app_cpus": "$APP_CPUS", "pg_cpus": "$PG_CPUS", "app_env": "$APP_ENV",
  "start_epoch_ms": $((T0 / 1000000)), "ready_ms": $READY_MS,
  "startup_cpu_usec": $STARTUP_CPU_USEC, "startup_procs": $STARTUP_PROCS,
  "startup_rss_kb": $STARTUP_RSS_KB, "startup_pss_kb": $STARTUP_PSS_KB,
  "load_start_ms": $LOAD_START_MS, "load_end_ms": $LOAD_END_MS, "pg_cpu_usec_total": ${PG_CPU_USEC:-0},
  "spans_accepted": $SPANS, "clock_skew_ppm": $SKEW_PPM
}
EOF
chown -R "$RUN_USER" "$OUT"
echo "done: $OUT (ready ${READY_MS} ms, spans $SPANS, clock skew ${SKEW_PPM} ppm)"
