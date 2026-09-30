#!/usr/bin/env bash
# Finds the baseline (no agent, no JFR) max throughput with closed-loop k6 at increasing VU counts.
# Each step is a fresh JVM. Prints the best achieved req/s and writes calibration.json.
#   calibrate.sh <warmup_s> <measure_s> <outdir> [vus list]
set -euo pipefail
source "$(dirname "$0")/bench.env"
WARMUP=$1 MEASURE=$2 OUT=$3
VUS_LIST=${4:-"4 8 16 32 64"}
mkdir -p "$OUT"

best=0
echo '[' > "$OUT/calibration.json"; sep=
for vus in $VUS_LIST; do
  d=$OUT/vus-$vus
  "$SCRIPTS/run-one.sh" 0 0 0 "$WARMUP" "$MEASURE" "$d" "$vus" >/dev/null
  read -r rps p50 p99 fail < <(jq -r '.metrics as $m | [
      $m["http_reqs{scenario:measure}"].values.count / '"$MEASURE"',
      $m["http_req_duration{scenario:measure}"].values.med,
      $m["http_req_duration{scenario:measure}"].values["p(99)"],
      $m["http_req_failed{scenario:measure}"].values.rate] | @tsv' "$d/k6-summary.json")
  printf 'vus=%-4s rps=%8.1f p50=%7.2fms p99=%7.2fms failed=%s\n' "$vus" "$rps" "$p50" "$p99" "$fail"
  echo "$sep{\"vus\":$vus,\"rps\":$rps,\"p50_ms\":$p50,\"p99_ms\":$p99,\"failed_rate\":$fail}" >> "$OUT/calibration.json"; sep=,
  best=$(awk -v a="$best" -v b="$rps" 'BEGIN {print (b > a) ? b : a}')
done
echo ']' >> "$OUT/calibration.json"
chown -R "$RUN_USER" "$OUT"
echo "max_rps=$best"
