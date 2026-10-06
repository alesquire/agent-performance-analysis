#!/usr/bin/env bash
# Finds the max throughput of a variant (VARIANT env, default baseline) with closed-loop k6 at increasing VU counts.
# Each step is a fresh app process.
# Also prints the CPU (cores) of app / PostgreSQL / k6 in the measure window, to show what limits the throughput.
#   calibrate.sh <warmup_s> <measure_s> <outdir> [vus list]
set -euo pipefail
source "$(dirname "$0")/bench.env"
WARMUP=$1 MEASURE=$2 OUT=$3
VUS_LIST=${4:-"8 16 32 64 128"}
mkdir -p "$OUT"

best=0
echo '[' > "$OUT/calibration.json"; sep=
for vus in $VUS_LIST; do
  d=$OUT/vus-$vus
  "$SCRIPTS/run-one.sh" "${VARIANT:-baseline}" 0 "$WARMUP" "$MEASURE" "$d" "$vus" >/dev/null
  read -r rps p50 p99 fail app pg k6 < <(python3 "$SCRIPTS/runstats.py" "$d" | jq -r \
    '[.rps, .lat_p50_ms, .lat_p99_ms, .failed_rate, .app_cores, .pg_cores, .k6_cores] | map(. * 1000 | round / 1000) | @tsv')
  printf 'vus=%-4s rps=%8.1f p50=%7.3fms p99=%7.3fms failed=%s  cores: app=%s pg=%s k6=%s\n' \
    "$vus" "$rps" "$p50" "$p99" "$fail" "$app" "$pg" "$k6"
  echo "$sep{\"vus\":$vus,\"rps\":$rps,\"p50_ms\":$p50,\"p99_ms\":$p99,\"failed_rate\":$fail,\"app_cores\":$app,\"pg_cores\":$pg,\"k6_cores\":$k6}" >> "$OUT/calibration.json"; sep=,
  best=$(awk -v a="$best" -v b="$rps" 'BEGIN {print (b > a) ? b : a}')
done
echo ']' >> "$OUT/calibration.json"
chown -R "$RUN_USER" "$OUT"
echo "max_rps=$best"
