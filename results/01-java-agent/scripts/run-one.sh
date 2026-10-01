#!/usr/bin/env bash
# One benchmark run: fresh collector + fresh app JVM + k6 load, all pinned to separate vCPUs.
# Run as root inside WSL:
#   run-one.sh <agent:0|1> <jfr:0|1> <rate> <warmup_s> <measure_s> <outdir> [closed-vus]
# With [closed-vus] set, k6 runs a closed loop (calibration) and <rate> is ignored.
# WINDOW (env, default 60 s) is the k6 latency window length inside the measure phase.
set -euo pipefail
source "$(dirname "$0")/bench.env"

AGENT=$1 JFR=$2 RATE=$3 WARMUP=$4 MEASURE=$5 OUT=$6 CLOSED_VUS=${7:-}
WINDOW=${WINDOW:-60}
POWERSHELL=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
HOST_STOP=/mnt/c/Users/Al/AppData/Local/Temp/bench-host-sampler.stop   # host-sampler.ps1 exits when it exists
mkdir -p "$OUT"; chown "$RUN_USER" "$OUT"

stop_host_sampler() { touch "$HOST_STOP" 2>/dev/null || true; }
cleanup() {
  systemctl stop bench-k6 bench-app bench-col >/dev/null 2>&1 || true
  systemctl reset-failed bench-k6 bench-app bench-col >/dev/null 2>&1 || true
  for p in ${SAMPLER:-} ${JSTAT:-} ${HOSTS:-} ${DIAGS:-} ${HOSTCPUS:-}; do kill "$p" 2>/dev/null || true; done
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

# Clock health: CLOCK_MONOTONIC vs CLOCK_MONOTONIC_RAW. NTP slewing in WSL made MONOTONIC run 5 % fast,
# which skews k6 latencies and JVM timers (tests.md §11). Recorded per run as clock_skew_ppm.
clocks() { python3 -c 'import time;print(time.monotonic(), time.clock_gettime(time.CLOCK_MONOTONIC_RAW))'; }
read -r MONO0 RAW0 < <(clocks)

# --- host sampler: Windows CPU clock (% of base), utility and load, 1 Hz ------------------------
# Runs on the Windows side (WMI); rows carry unix_ms, which matches WSL time once timesyncd is off.
if [[ -x $POWERSHELL ]]; then
  rm -f "$HOST_STOP"
  WIN_SCRIPTS=$(wslpath -m "$SCRIPTS")
  taskset -c "$MISC_CPUS" "$POWERSHELL" -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPTS/host-sampler.ps1" \
    -Seconds $(( WARMUP + MEASURE + 300 )) -StopFile "$(wslpath -m "$HOST_STOP")" 2>/dev/null | tr -d '\r' > "$OUT/host.csv" &
  HOSTS=$!
  if [[ ${DIAG:-0} == 1 ]]; then   # per-logical-CPU host data: parking, clock, utility, busy
    taskset -c "$MISC_CPUS" "$POWERSHELL" -NoProfile -ExecutionPolicy Bypass -File "$WIN_SCRIPTS/host-cpus.ps1" \
      -Seconds $(( WARMUP + MEASURE + 300 )) -StopFile "$(wslpath -m "$HOST_STOP")" 2>/dev/null | tr -d '' > "$OUT/host-cpus.csv" &
    HOSTCPUS=$!
  fi
fi

# --- collector (always running, so every variant has the same background) ------------------
run_unit bench-col "$COL_CPUS" -- /usr/bin/otelcol --config "$SCRIPTS/otelcol-nop.yaml"
for _ in $(seq 50); do curl -sf -o /dev/null http://127.0.0.1:8888/metrics && break; sleep 0.1; done

# --- app ---------------------------------------------------------------------------------
JVM=(-Xms$APP_HEAP -Xmx$APP_HEAP -XX:+AlwaysPreTouch "-Xlog:gc*,safepoint:file=$OUT/gc.log:uptime,level,tags")
# JVM_EXTRA (env): additional JVM flags for diagnostic runs, e.g. "-XX:+SafepointTimeout -XX:SafepointTimeoutDelay=500"
[[ -n ${APP_PROPS:-} ]] && read -r -a _props <<< "$APP_PROPS" && JVM+=("${_props[@]}")
[[ -n ${JVM_EXTRA:-} ]] && read -r -a _extra <<< "$JVM_EXTRA" && JVM+=("${_extra[@]}")
# NMT=1: Native Memory Tracking (summary) for dedicated memory runs only: it costs some CPU, so never in CPU campaigns.
[[ ${NMT:-0} == 1 ]] && JVM+=(-XX:NativeMemoryTracking=summary)
if [[ $AGENT == 1 ]]; then
  JVM+=(-javaagent:"$AGENT_JAR" -Dotel.service.name=petclinic
        -Dotel.exporter.otlp.protocol=http/protobuf -Dotel.exporter.otlp.endpoint=http://127.0.0.1:4318
        -Dotel.metrics.exporter=none -Dotel.logs.exporter=none)
  [[ -n ${AGENT_PROPS:-} ]] && read -r -a _aprops <<< "$AGENT_PROPS" && JVM+=("${_aprops[@]}")
fi
if [[ $JFR == 1 ]]; then
  JVM+=("-XX:StartFlightRecording=filename=$OUT/app.jfr,settings=$JFR_SETTINGS,disk=true,dumponexit=true,maxsize=2g")
fi

T0=$(date +%s%N)
run_unit bench-app "$APP_CPUS" MemoryMax="$APP_MEMORY_MAX" MemorySwapMax=0 -- /usr/bin/java "${JVM[@]}" -jar "$APP_JAR"
APP_PID=$(systemctl show -p MainPID --value bench-app)
taskset -c "$MISC_CPUS" python3 "$SCRIPTS/sampler.py" "$OUT/samples.csv" "$APP_PID" &
SAMPLER=$!
if [[ ${DIAG:-0} == 1 ]]; then   # per-vCPU run-queue wait, softirqs, per-thread-group app CPU
  taskset -c "$MISC_CPUS" python3 "$SCRIPTS/diag-sampler.py" "$OUT" "$APP_PID" &
  DIAGS=$!
fi

# --- startup: time to first successful request -------------------------------------------
READY_MS=
for _ in $(seq 1200); do
  if curl -sf -o /dev/null "$APP_URL/owners?lastName="; then READY_MS=$(( ($(date +%s%N) - T0) / 1000000 )); break; fi
  sleep 0.05
done
[[ -n $READY_MS ]] || { echo "app did not become ready" >&2; exit 1; }
cg=/sys/fs/cgroup/system.slice/bench-app.service
STARTUP_CPU_USEC=$(awk '$1=="usage_usec" {print $2}' $cg/cpu.stat)
STARTUP_RSS_KB=$(awk '/^VmRSS/ {print $2}' /proc/$APP_PID/status)
CLASSES=$(runuser -u "$RUN_USER" -- jcmd "$APP_PID" PerfCounter.print 2>/dev/null | awk -F= '/java.cls.loadedClasses=/ {print $2}')

# JIT timeline: jstat reads the JVM's shared perf-data memory (no attach, no safepoint), every 5 s.
# Columns: Timestamp(uptime s) Compiled Failed Invalid Time(s) FailedType FailedMethod
runuser -u "$RUN_USER" -- taskset -c "$MISC_CPUS" jstat -compiler -t "$APP_PID" 5000 > "$OUT/jit.txt" 2>/dev/null &
JSTAT=$!

# --- load ----------------------------------------------------------------------------------
K6ENV=(-e RATE="$RATE" -e WARMUP="$WARMUP" -e MEASURE="$MEASURE" -e WINDOW="$WINDOW" -e BASE_URL="$APP_URL" -e SUMMARY="$OUT/k6-summary.json")
[[ -n $CLOSED_VUS ]] && K6ENV+=(-e MODE=closed -e VUS="$CLOSED_VUS")
LOAD_START_MS=$(date +%s%3N)
# --local-ips: 16 loopback source addresses x 4096 ephemeral ports (WSL mirrored mode limits the range to 4096)
run_unit bench-k6 "$K6_CPUS" LimitNOFILE=65536 -- /usr/bin/k6 run --quiet --no-color --local-ips 127.0.0.2-127.0.0.17 "${K6ENV[@]}" "$SCRIPTS/petclinic.js"
while systemctl is-active -q bench-k6; do sleep 1; done
LOAD_END_MS=$(date +%s%3N)
stop_host_sampler   # host.csv now ends at the end of the load, which analysis relies on

# --- after-load facts --------------------------------------------------------------------------
SPANS=$(curl -s http://127.0.0.1:8888/metrics | awk '/^otelcol_receiver_accepted_spans/ {s+=$2} END {print s+0}')
runuser -u "$RUN_USER" -- jcmd "$APP_PID" GC.heap_info > "$OUT/heap_info.txt" 2>&1 || true
runuser -u "$RUN_USER" -- jcmd "$APP_PID" VM.metaspace > "$OUT/metaspace.txt" 2>&1 || true
runuser -u "$RUN_USER" -- jcmd "$APP_PID" Compiler.codecache > "$OUT/codecache.txt" 2>&1 || true
cat /proc/"$APP_PID"/smaps_rollup > "$OUT/smaps_rollup.txt" 2>/dev/null || true
[[ ${NMT:-0} == 1 ]] && { runuser -u "$RUN_USER" -- jcmd "$APP_PID" VM.native_memory summary > "$OUT/nmt.txt" 2>&1 || true; }
kill "$JSTAT" 2>/dev/null || true

systemctl stop bench-app   # SIGTERM -> JFR dumponexit
wait "$SAMPLER" 2>/dev/null || true
read -r MONO1 RAW1 < <(clocks)
SKEW_PPM=$(awk -v m0="$MONO0" -v r0="$RAW0" -v m1="$MONO1" -v r1="$RAW1" 'BEGIN {printf "%.0f", ((m1-m0)/(r1-r0)-1)*1e6}')

cat > "$OUT/run.json" <<EOF
{
  "agent": $AGENT, "jfr": $JFR, "rate": $RATE, "closed_vus": "${CLOSED_VUS}",
  "warmup_s": $WARMUP, "measure_s": $MEASURE, "window_s": $WINDOW,
  "app_cpus": "$APP_CPUS", "heap": "$APP_HEAP", "jfr_settings": "$JFR_SETTINGS", "app_props": "${APP_PROPS:-}", "agent_props": "${AGENT_PROPS:-}", "nmt": ${NMT:-0},
  "start_epoch_ms": $((T0 / 1000000)), "ready_ms": $READY_MS,
  "startup_cpu_usec": $STARTUP_CPU_USEC, "startup_rss_kb": $STARTUP_RSS_KB, "startup_loaded_classes": ${CLASSES:-null},
  "load_start_ms": $LOAD_START_MS, "load_end_ms": $LOAD_END_MS,
  "spans_accepted": $SPANS, "clock_skew_ppm": $SKEW_PPM
}
EOF
chown -R "$RUN_USER" "$OUT"
echo "done: $OUT (ready ${READY_MS} ms, spans $SPANS, clock skew ${SKEW_PPM} ppm)"
