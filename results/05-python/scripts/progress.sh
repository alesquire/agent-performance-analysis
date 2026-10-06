#!/usr/bin/env bash
# Shows the progress of the running calibration or matrix: current run, phase, ETA, live app metrics.
# Usage (inside WSL):   bash progress.sh [campaign_dir]
# Live view:            watch -n 5 bash progress.sh
# From Windows:         wsl -d Ubuntu-24.04-py -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/05-python/scripts/progress.sh
source "$(dirname "$0")/bench.env"
now=$(date +%s)

# The running run's directory is the WorkingDirectory of its systemd units.
cur=
for u in bench-k6 bench-app bench-col; do
  if systemctl is-active -q $u; then cur=$(systemctl show -p WorkingDirectory --value $u); break; fi
done
dir=${1:-${cur:+$(dirname "$cur")}}
if [[ -z $dir ]]; then
  last=$(ls -td "$RUNS_DIR"/*/*/ 2>/dev/null | head -1)
  echo "nothing running right now. Last campaign: ${last:-none}"
  [[ -n $last && -f $last/matrix.log ]] && tail -1 "$last/matrix.log" | sed 's/^/  /'
  exit 0
fi

# warmup/measure of the current run, taken from the k6 command line
k6cmd=$(systemctl show -p ExecStart --value bench-k6 2>/dev/null)
warmup=$(grep -oP 'WARMUP=\K[0-9]+' <<< "$k6cmd" | head -1)
measure=$(grep -oP 'MEASURE=\K[0-9]+' <<< "$k6cmd" | head -1)

if [[ -f $dir/matrix.log ]]; then
  kind=matrix
  hdr=$(head -1 "$dir/matrix.log")
  warmup=${warmup:-$(grep -oP 'warmup=\K[0-9]+' <<< "$hdr")}
  measure=${measure:-$(grep -oP 'measure=\K[0-9]+' <<< "$hdr")}
  total=$(grep -oP 'runs=\K[0-9]+' <<< "$hdr" || true)
  [[ -n $total ]] || total=$(( $(grep -oP 'levels=\K[0-9 ]+(?= warmup)' <<< "$hdr" | wc -w) * 4 ))
  started=$(grep -c ' run ' "$dir/matrix.log")
else
  kind=calibration
  total=5   # default VU list "4 8 16 32 64"
  started=$(ls -d "$dir"/*/ 2>/dev/null | wc -l)
  warmup=${warmup:-60}; measure=${measure:-60}
fi

echo "campaign: $kind  $dir"
echo "progress: run $started of $total   current: $(basename "${cur:-?}")"

if systemctl is-active -q bench-k6; then
  el=$(( now - $(date -d "$(systemctl show -p ActiveEnterTimestamp --value bench-k6)" +%s) ))
  if (( el < warmup )); then phase="warmup  $el / ${warmup}s"; else phase="measure $((el - warmup)) / ${measure}s"; fi
  left=$(( warmup + measure - el + 5 ))
else
  phase="starting app"; left=$(( warmup + measure + 15 ))
fi
echo "phase:    $phase"
eta=$(( left + (total - started) * (warmup + measure + 20) ))
note=""; [[ $kind == calibration ]] && note=" (+ ~$(( 12 * (warmup + measure + 20) / 60 )) min matrix afterwards)"
printf 'ETA:      ~%dh %02dm, around %s%s\n' $((eta / 3600)) $((eta % 3600 / 60)) "$(date -d "@$((now + eta))" '+%H:%M')" "$note"

# Live app view. Display only: the recorded data comes from sampler.py. The app's cgroup disappears when a run
# ends, so every read tolerates the unit vanishing between the two samples (previously printed an awk error).
cg=/sys/fs/cgroup/system.slice/bench-app.service
usage() { awk '$1=="usage_usec" {print $2}' "$cg/cpu.stat" 2>/dev/null; }
u1=$(usage)
if [[ -n $u1 ]]; then
  sleep 1
  u2=$(usage)
  if [[ -n $u2 ]]; then
    rss=$(for p in $(cat "$cg/cgroup.procs" 2>/dev/null); do awk '/^VmRSS/ {print $2}' /proc/"$p"/status 2>/dev/null; done | awk '{s+=$1} END {print int(s/1024)}')
    spans=$(curl -s -m 1 http://127.0.0.1:8888/metrics 2>/dev/null | awk '/^otelcol_receiver_accepted_spans/ {s+=$2} END {print s+0}')
    printf 'app now:  CPU %.2f cores (of 4), RSS (all processes) %s MB, spans received %s\n' \
      "$(awk -v a="$u1" -v b="$u2" 'BEGIN {print (b-a)/1e6}')" "${rss:-?}" "${spans:-?}"
  else
    echo "app now:  run just ended (switching to the next run)"
  fi
fi

echo
if [[ $kind == matrix ]]; then
  echo "recent:"; grep -E ' run | FAILED |done:' "$dir/matrix.log" | tail -4 | sed 's/^/  /'
else
  echo "finished steps:"
  for d in "$dir"/*/; do
    [[ -f $d/k6-summary.json ]] || continue
    jq -r --arg n "$(basename "$d")" --argjson m "$(jq .measure_s "$d/run.json" 2>/dev/null || echo 60)" \
      '.metrics as $x | "  \($n): \(($x["http_reqs{phase:measure}"].values.count / $m) | floor) req/s, p99 \($x["http_req_duration{phase:measure}"].values["p(99)"] * 100 | floor / 100) ms"' \
      "$d/k6-summary.json"
  done
fi
