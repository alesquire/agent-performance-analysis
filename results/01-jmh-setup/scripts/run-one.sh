#!/usr/bin/env bash
# One benchmark run: fresh collector + fresh app JVM + k6 load, all pinned to separate vCPUs.
# Run as root inside WSL:
#   run-one.sh <agent:0|1> <jfr:0|1> <rate> <warmup_s> <measure_s> <outdir> [closed-vus]
# With [closed-vus] set, k6 runs a closed loop (calibration) and <rate> is ignored.
set -euo pipefail
source "$(dirname "$0")/bench.env"

AGENT=$1 JFR=$2 RATE=$3 WARMUP=$4 MEASURE=$5 OUT=$6 CLOSED_VUS=${7:-}
mkdir -p "$OUT"; chown "$RUN_USER" "$OUT"

cleanup() {
  systemctl stop bench-k6 bench-app bench-col >/dev/null 2>&1 || true
  systemctl reset-failed bench-k6 bench-app bench-col >/dev/null 2>&1 || true
  [[ -n ${SAMPLER:-} ]] && kill "$SAMPLER" 2>/dev/null || true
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

# --- collector (always running, so every variant has the same background) ------------------
run_unit bench-col "$COL_CPUS" -- /usr/bin/otelcol --config "$SCRIPTS/otelcol-nop.yaml"
for _ in $(seq 50); do curl -sf -o /dev/null http://127.0.0.1:8888/metrics && break; sleep 0.1; done

# --- app ---------------------------------------------------------------------------------
JVM=(-Xms$APP_HEAP -Xmx$APP_HEAP -XX:+AlwaysPreTouch "-Xlog:gc*,safepoint:file=$OUT/gc.log:uptime,level,tags")
if [[ $AGENT == 1 ]]; then
  JVM+=(-javaagent:"$AGENT_JAR" -Dotel.service.name=petclinic
        -Dotel.exporter.otlp.protocol=http/protobuf -Dotel.exporter.otlp.endpoint=http://127.0.0.1:4318
        -Dotel.metrics.exporter=none -Dotel.logs.exporter=none)
fi
if [[ $JFR == 1 ]]; then
  JVM+=("-XX:StartFlightRecording=filename=$OUT/app.jfr,settings=$JFR_SETTINGS,disk=true,dumponexit=true,maxsize=2g")
fi

T0=$(date +%s%N)
run_unit bench-app "$APP_CPUS" MemoryMax="$APP_MEMORY_MAX" MemorySwapMax=0 -- /usr/bin/java "${JVM[@]}" -jar "$APP_JAR"
APP_PID=$(systemctl show -p MainPID --value bench-app)
taskset -c "$MISC_CPUS" "$SCRIPTS/sampler.sh" "$OUT/samples.csv" "$APP_PID" &
SAMPLER=$!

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

# --- load ----------------------------------------------------------------------------------
K6ENV=(-e RATE="$RATE" -e WARMUP="$WARMUP" -e MEASURE="$MEASURE" -e BASE_URL="$APP_URL" -e SUMMARY="$OUT/k6-summary.json")
[[ -n $CLOSED_VUS ]] && K6ENV+=(-e MODE=closed -e VUS="$CLOSED_VUS")
LOAD_START_MS=$(date +%s%3N)
run_unit bench-k6 "$K6_CPUS" LimitNOFILE=65536 -- /usr/bin/k6 run --quiet --no-color "${K6ENV[@]}" "$SCRIPTS/petclinic.js"
while systemctl is-active -q bench-k6; do sleep 1; done
LOAD_END_MS=$(date +%s%3N)

# --- after-load facts --------------------------------------------------------------------------
SPANS=$(curl -s http://127.0.0.1:8888/metrics | awk '/^otelcol_receiver_accepted_spans/ {s+=$2} END {print s+0}')
runuser -u "$RUN_USER" -- jcmd "$APP_PID" GC.heap_info > "$OUT/heap_info.txt" 2>&1 || true
runuser -u "$RUN_USER" -- jcmd "$APP_PID" VM.metaspace > "$OUT/metaspace.txt" 2>&1 || true

systemctl stop bench-app   # SIGTERM -> JFR dumponexit
wait "$SAMPLER" 2>/dev/null || true

cat > "$OUT/run.json" <<EOF
{
  "agent": $AGENT, "jfr": $JFR, "rate": $RATE, "closed_vus": "${CLOSED_VUS}",
  "warmup_s": $WARMUP, "measure_s": $MEASURE,
  "app_cpus": "$APP_CPUS", "heap": "$APP_HEAP", "jfr_settings": "$JFR_SETTINGS",
  "start_epoch_ms": $((T0 / 1000000)), "ready_ms": $READY_MS,
  "startup_cpu_usec": $STARTUP_CPU_USEC, "startup_rss_kb": $STARTUP_RSS_KB, "startup_loaded_classes": ${CLASSES:-null},
  "load_start_ms": $LOAD_START_MS, "load_end_ms": $LOAD_END_MS,
  "spans_accepted": $SPANS
}
EOF
chown -R "$RUN_USER" "$OUT"
echo "done: $OUT (ready ${READY_MS} ms, spans $SPANS)"
