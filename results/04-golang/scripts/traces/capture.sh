#!/usr/bin/env bash
# Captures one trace per request type of the k6 mix for one variant, as OTLP JSON. Run as root.
#   capture.sh <agent|native> <outdir>
# The app gets exactly the environment of the benchmark runs (bench.env app_env), only the collector differs:
# it forwards to sink.py instead of discarding.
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

# shellcheck disable=SC2086
systemd-run -q --unit=cap-pg -p User="$RUN_USER" -p StandardOutput=null -p StandardError=null "$PG_BIN/postgres" -D "$PG_DATA" $PG_OPTS
for _ in $(seq 100); do "$PG_BIN/pg_isready" -q -h 127.0.0.1 -p "$PG_PORT" && break; sleep 0.1; done
python3 "$HERE/sink.py" "$OUT/traces.jsonl" 4319 & pids+=($!)
/usr/bin/otelcol --config "$HERE/otelcol-capture.yaml" > "$OUT/otelcol.log" 2>&1 & pids+=($!)
sleep 1

ENVP=(); for kv in $(app_env "$VARIANT"); do ENVP+=("-pEnvironment=$kv"); done
app_env "$VARIANT" > "$OUT/app-env.txt"
systemd-run -q --unit=cap-app -p User="$RUN_USER" -p StandardOutput=truncate:"$OUT/app.log" -p StandardError=truncate:"$OUT/app.log" \
  "${ENVP[@]}" "$(app_bin "$VARIANT")"
"$BIN/pcprobe" wait "$APP_ADDR" 30 >/dev/null

# Warm-up so that lazy initialisation (first connections, prepared plans) is not in the traces.
for i in 1 2 3; do
  "$BIN/pcprobe" call "$APP_ADDR" list >/dev/null
  "$BIN/pcprobe" call "$APP_ADDR" get OLJCESPC7Z >/dev/null
  "$BIN/pcprobe" call "$APP_ADDR" search telescope >/dev/null
done
sleep 2.5; : > "$OUT/traces.jsonl"
# The captured requests, one at a time, so traces don't interleave.
"$BIN/pcprobe" call "$APP_ADDR" list >/dev/null; sleep 0.3
"$BIN/pcprobe" call "$APP_ADDR" get 66VCHSJNUP >/dev/null; sleep 0.3
"$BIN/pcprobe" call "$APP_ADDR" search telescope >/dev/null
sleep 2.5
echo "$VARIANT: $(wc -l < "$OUT/traces.jsonl") export batches -> $OUT/traces.jsonl"
