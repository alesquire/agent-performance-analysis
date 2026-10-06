#!/usr/bin/env bash
# Captures one trace per request type of the k6 mix for one variant, as OTLP JSON. Run as root.
#   capture.sh <agent|native> <outdir>
# The app gets exactly the command line and environment of the benchmark runs (bench.env app_cmd / app_env), only
# the collector differs: it forwards to sink.py instead of discarding.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/../bench.env"
VARIANT=$1 OUT=$2
mkdir -p "$OUT"; rm -f "$OUT/traces.jsonl"; chown "$RUN_USER" "$OUT"
UNITS="cap-app cap-pg"
pids=()
cleanup() {
  systemctl stop $UNITS >/dev/null 2>&1 || true; systemctl reset-failed $UNITS >/dev/null 2>&1 || true
  for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done; wait 2>/dev/null || true
}
trap cleanup EXIT
cleanup

# shellcheck disable=SC2086
systemd-run -q --unit=cap-pg -p User="$RUN_USER" -p StandardOutput=null -p StandardError=null "$PG_BIN/postgres" -D "$PG_DATA" $PG_OPTS
for _ in $(seq 100); do "$PG_BIN/pg_isready" -q -h 127.0.0.1 -p "$PG_PORT" && break; sleep 0.1; done
python3 "$HERE/sink.py" "$OUT/traces.jsonl" 4319 & pids+=($!)
/usr/bin/otelcol --config "$HERE/otelcol-capture.yaml" > "$OUT/otelcol.log" 2>&1 & pids+=($!)
sleep 1

ENVP=(); for kv in $(app_env "$VARIANT"); do ENVP+=("-pEnvironment=$kv"); done
app_env "$VARIANT" > "$OUT/app-env.txt"
# One worker: every captured request lands in the same process (the span tree doesn't depend on the worker).
# shellcheck disable=SC2046
systemd-run -q --unit=cap-app -p User="$RUN_USER" -p StandardOutput=truncate:"$OUT/app.log" -p StandardError=truncate:"$OUT/app.log" \
  "${ENVP[@]}" $(WORKERS=1 app_cmd "$VARIANT")
for _ in $(seq 300); do curl -sf -o /dev/null "http://$APP_ADDR/api/pettypes" && break; sleep 0.1; done

PATHS=(/api/pettypes /api/specialties /api/owners '/api/owners/*/lastname/Davis' /api/owners/1 /api/vets)
# Warm-up so that lazy initialisation (first connections, prepared statements) is not in the traces.
for _ in 1 2 3; do for p in "${PATHS[@]}"; do curl -sf -o /dev/null "http://$APP_ADDR$p"; done; done
# The SDK's batch delay is 5 s (default): wait until the warm-up spans are exported, then start the capture file.
sleep 6.5; : > "$OUT/traces.jsonl"
# The captured requests, one at a time, so traces don't interleave.
for p in "${PATHS[@]}"; do curl -sf -o /dev/null -A trace-capture "http://$APP_ADDR$p"; sleep 0.3; done
sleep 6.5
echo "$VARIANT: $(wc -l < "$OUT/traces.jsonl") export batches -> $OUT/traces.jsonl"
