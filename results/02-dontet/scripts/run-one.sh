#!/usr/bin/env bash
# One benchmark run (.NET): fresh collector + fresh app process + k6 load, all pinned to separate vCPUs.
# Port of task 01's run-one.sh; the <jfr> argument is kept for script compatibility and must be 0.
# Run as root inside WSL (distro Ubuntu-24.04-dotnet):
#   run-one.sh <agent:0|1> <jfr:0> <rate> <warmup_s> <measure_s> <outdir> [closed-vus]
# With [closed-vus] set, k6 runs a closed loop (calibration) and <rate> is ignored.
# WINDOW (env, default 60 s) is the k6 latency window length inside the measure phase.
# DIAG=1 adds per-vCPU / per-host-CPU diagnostics (diag-sampler.py, host-cpus.ps1) as in task 01.
set -euo pipefail
source "$(dirname "$0")/bench.env"

AGENT=$1 JFR=$2 RATE=$3 WARMUP=$4 MEASURE=$5 OUT=$6 CLOSED_VUS=${7:-}
[[ $JFR == 0 ]] || { echo "JFR does not exist for .NET: <jfr> must be 0" >&2; exit 2; }
WINDOW=${WINDOW:-60}
POWERSHELL=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
HOST_STOP=/mnt/c/Users/Al/AppData/Local/Temp/bench-host-sampler.stop   # host-sampler.ps1 exits when it exists
mkdir -p "$OUT"; chown "$RUN_USER" "$OUT"

stop_host_sampler() { touch "$HOST_STOP" 2>/dev/null || true; }
cleanup() {
  systemctl stop bench-k6 bench-app bench-col >/dev/null 2>&1 || true
  systemctl reset-failed bench-k6 bench-app bench-col >/dev/null 2>&1 || true
  for p in ${SAMPLER:-} ${COUNTERS_PID:-} ${HOSTS:-} ${DIAGS:-} ${HOSTCPUS:-}; do kill "$p" 2>/dev/null || true; done
  stop_host_sampler
}
trap cleanup EXIT
cleanup

run_unit() {  # run_unit <name> <cpus> <extra systemd props...> -- <cmd...>
  local name=$1 cpus=$2; shift 2
  local props=()
  while [[ $1 != -- ]]; do props+=(-p "$1"); shift; done; shift
  systemd-run -q --unit="$name" -p AllowedCPUs="$cpus" -p User="$RUN_USER" -p WorkingDirectory="$OUT" \
    -p StandardOutput=file:"$OUT/$name.log" -p StandardError=file:"$OUT/$name.log" "${props[@]}" "$@"
}

# Clock health: CLOCK_MONOTONIC vs CLOCK_MONOTONIC_RAW (task 01 tests.md §11). Recorded as clock_skew_ppm.
clocks() { python3 -c 'import time;print(time.monotonic(), time.clock_gettime(time.CLOCK_MONOTONIC_RAW))'; }
read -r MONO0 RAW0 < <(clocks)

# --- host sampler: Windows CPU clock (% of base), utility and load, 1 Hz ------------------------
if [[ -x $POWERSHELL ]]; then
  rm -f "$HOST_STOP"
  WIN_SCRIPTS=$(wslpath -m "$SCRIPTS")
  taskset -c "$MISC_CPUS" "$POWERSHELL" -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPTS/host-sampler.ps1" \
    -Seconds $(( WARMUP + MEASURE + 300 )) -StopFile "$(wslpath -m "$HOST_STOP")" 2>/dev/null | tr -d '\r' > "$OUT/host.csv" &
  HOSTS=$!
  if [[ ${DIAG:-0} == 1 ]]; then   # per-logical-CPU host data: parking, clock, utility, busy
    taskset -c "$MISC_CPUS" "$POWERSHELL" -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPTS/host-cpus.ps1" \
      -Seconds $(( WARMUP + MEASURE + 300 )) -StopFile "$(wslpath -m "$HOST_STOP")" 2>/dev/null | tr -d '\r' > "$OUT/host-cpus.csv" &
    HOSTCPUS=$!
  fi
fi

# --- collector (always running, so every variant has the same background) ------------------
run_unit bench-col "$COL_CPUS" -- /usr/bin/otelcol --config "$SCRIPTS/otelcol-nop.yaml"
for _ in $(seq 50); do curl -sf -o /dev/null http://127.0.0.1:8888/metrics && break; sleep 0.1; done

# --- app ---------------------------------------------------------------------------------
# Content root = app dir, so appsettings.json (log level Warning) is found although the unit's cwd is $OUT.
ENVV=(ASPNETCORE_URLS="$APP_URL" ASPNETCORE_CONTENTROOT="$APP_DIR" DOTNET_ROOT="$PERF_HOME/dotnet"
      DOTNET_GCHeapHardLimit="$APP_HEAP_LIMIT" DOTNET_CLI_TELEMETRY_OPTOUT=1 PETCLINIC_SQLITE="$APP_DB")
[[ -n ${APP_ENV:-} ]] && read -r -a _e <<< "$APP_ENV" && ENVV+=("${_e[@]}")
if [[ $AGENT == 1 ]]; then
  # Exactly the variables the agent's instrument.sh exports (profiler + startup hook), version-independent.
  mapfile -t _ae < <(env -i HOME=/tmp OTEL_DOTNET_AUTO_HOME="$(readlink -f "$AGENT_HOME")" \
    bash -c '. "$OTEL_DOTNET_AUTO_HOME/instrument.sh" >/dev/null && env' | grep -E '^(CORECLR_|DOTNET_|OTEL_)')
  ENVV+=("${_ae[@]}" OTEL_SERVICE_NAME=petclinic-net OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
         OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 OTEL_TRACES_EXPORTER=otlp
         OTEL_METRICS_EXPORTER=none OTEL_LOGS_EXPORTER=none)
  [[ -n ${AGENT_ENV:-} ]] && read -r -a _a <<< "$AGENT_ENV" && ENVV+=("${_a[@]}")
fi
printf '%s\n' "${ENVV[@]}" > "$OUT/app-env.txt"
UNITENV=(); for e in "${ENVV[@]}"; do UNITENV+=("Environment=$e"); done

T0=$(date +%s%N)
run_unit bench-app "$APP_CPUS" MemoryMax="$APP_MEMORY_MAX" MemorySwapMax=0 "${UNITENV[@]}" -- "$DOTNET" "$APP_DLL"
APP_PID=$(systemctl show -p MainPID --value bench-app)
taskset -c "$MISC_CPUS" python3 "$SCRIPTS/sampler.py" "$OUT/samples.csv" "$APP_PID" &
SAMPLER=$!
if [[ ${DIAG:-0} == 1 ]]; then
  taskset -c "$MISC_CPUS" python3 "$SCRIPTS/diag-sampler.py" "$OUT" "$APP_PID" &
  DIAGS=$!
fi

# --- startup: time to first successful request -------------------------------------------
READY_MS=
for _ in $(seq 1200); do
  if curl -sf -o /dev/null "$APP_URL$READY_PATH"; then READY_MS=$(( ($(date +%s%N) - T0) / 1000000 )); break; fi
  sleep 0.05
done
[[ -n $READY_MS ]] || { echo "app did not become ready" >&2; tail -20 "$OUT/bench-app.log" >&2; exit 1; }
cg=/sys/fs/cgroup/system.slice/bench-app.service
STARTUP_CPU_USEC=$(awk '$1=="usage_usec" {print $2}' $cg/cpu.stat)
STARTUP_RSS_KB=$(awk '/^VmRSS/ {print $2}' /proc/$APP_PID/status)
# Managed + native assemblies mapped at ready (counterpart of "classes loaded" in task 01)
ASSEMBLIES=$(awk '$6 ~ /\.dll$/ {print $6}' /proc/$APP_PID/maps | sort -u | wc -l)

# Runtime counters (EventPipe, no stop-the-world): GC, JIT, thread pool, locks. Written on clean exit only,
# hence --duration = rest of the run + margin; the runner waits for it before stopping the app.
if [[ $COUNTERS == 1 ]]; then
  runuser -u "$RUN_USER" -- env DOTNET_ROOT="$PERF_HOME/dotnet" taskset -c "$MISC_CPUS" "$TOOLS/dotnet-counters" collect \
    -p "$APP_PID" --refresh-interval "$COUNTERS_INTERVAL" --format csv -o "$OUT/counters.csv" --counters System.Runtime \
    --duration "$(date -u -d @$(( WARMUP + MEASURE + 15 )) +%H:%M:%S)" > "$OUT/counters.log" 2>&1 &
  COUNTERS_PID=$!
fi

# --- load ----------------------------------------------------------------------------------
K6ENV=(-e RATE="$RATE" -e WARMUP="$WARMUP" -e MEASURE="$MEASURE" -e WINDOW="$WINDOW" -e BASE_URL="$APP_URL" -e SUMMARY="$OUT/k6-summary.json")
[[ -n $CLOSED_VUS ]] && K6ENV+=(-e MODE=closed -e VUS="$CLOSED_VUS")
LOAD_START_MS=$(date +%s%3N)
run_unit bench-k6 "$K6_CPUS" LimitNOFILE=65536 -- /usr/bin/k6 run --quiet --no-color --local-ips 127.0.0.2-127.0.0.17 "${K6ENV[@]}" "$SCRIPTS/petclinic.js"
while systemctl is-active -q bench-k6; do sleep 1; done
LOAD_END_MS=$(date +%s%3N)
stop_host_sampler

# --- after-load facts --------------------------------------------------------------------------
SPANS=$(curl -s http://127.0.0.1:8888/metrics | awk '/^otelcol_receiver_accepted_spans/ {s+=$2} END {print s+0}')
cat /proc/"$APP_PID"/smaps_rollup > "$OUT/smaps_rollup.txt" 2>/dev/null || true
THREADS_END=$(awk '/^Threads/ {print $2}' /proc/"$APP_PID"/status)
# Thread-pool size: the runtime counter only reports per-interval changes (UpDownCounter), so count the workers.
TP_WORKERS=$(cat /proc/"$APP_PID"/task/*/comm 2>/dev/null | grep -c '^.NET TP Worker' || true)
[[ -n ${COUNTERS_PID:-} ]] && { wait "$COUNTERS_PID" 2>/dev/null || true; }

systemctl stop bench-app
wait "$SAMPLER" 2>/dev/null || true
read -r MONO1 RAW1 < <(clocks)
SKEW_PPM=$(awk -v m0="$MONO0" -v r0="$RAW0" -v m1="$MONO1" -v r1="$RAW1" 'BEGIN {printf "%.0f", ((m1-m0)/(r1-r0)-1)*1e6}')

cat > "$OUT/run.json" <<EOF
{
  "runtime": "dotnet", "agent": $AGENT, "jfr": 0, "rate": $RATE, "closed_vus": "${CLOSED_VUS}",
  "warmup_s": $WARMUP, "measure_s": $MEASURE, "window_s": $WINDOW,
  "app_cpus": "$APP_CPUS", "heap": "$APP_HEAP_LIMIT", "app_env": "${APP_ENV:-}", "app_db": "$APP_DB", "agent_env": "${AGENT_ENV:-}",
  "counters": $COUNTERS, "counters_interval_s": $COUNTERS_INTERVAL,
  "start_epoch_ms": $((T0 / 1000000)), "ready_ms": $READY_MS,
  "startup_cpu_usec": $STARTUP_CPU_USEC, "startup_rss_kb": $STARTUP_RSS_KB, "startup_loaded_classes": $ASSEMBLIES,
  "load_start_ms": $LOAD_START_MS, "load_end_ms": $LOAD_END_MS, "threads_end": ${THREADS_END:-null}, "tp_workers_end": ${TP_WORKERS:-null},
  "spans_accepted": $SPANS, "clock_skew_ppm": $SKEW_PPM
}
EOF
chown -R "$RUN_USER" "$OUT"
echo "done: $OUT (ready ${READY_MS} ms, spans $SPANS, clock skew ${SKEW_PPM} ppm)"
