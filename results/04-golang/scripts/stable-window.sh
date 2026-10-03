#!/usr/bin/env bash
# Re-analyses a finished campaign on ONE 5-minute period per load level (results.md §8):
# pickwindow.py finds, in each repetition of a level, the period with the least CPU fluctuation (worst of the
# repetition's baseline/native/agent runs) and keeps the better repetition. Only that repetition's runs, in that
# period, are analysed; analyze/flatness/plots/timeline use the period for every metric and shade it.
# Run as the benchmark user inside WSL:   stable-window.sh <campaign> [length_s, default 300]
# Output: results/04-golang/raw/<campaign>/stable/ (windows.md/json, comparison, summary, flatness, charts)
set -euo pipefail
S=$(dirname "$0"); source "$S/bench.env"
NAME=$1 LEN=${2:-300}
M=$RUNS_DIR/$NAME/matrix
A=$RUNS_DIR/$NAME/stable            # symlinks to the chosen runs + analysis output (keeps the matrix untouched)
R=$(dirname "$SCRIPTS")/raw/$NAME/stable
rm -rf "$A" "$R"; mkdir -p "$A" "$R/charts"
python3 "$S/pickwindow.py" "$M" --length "$LEN" --json "$R/windows.json" --md "$R/windows.md" > /dev/null
for run in $(python3 -c "import json,sys;print(' '.join(r for w in json.load(open(sys.argv[1])).values() for r in w['runs']))" "$R/windows.json"); do
  ln -s "$M/$run" "$A/"
done
export ANALYSIS_WINDOWS=$R/windows.json
python3 "$S/analyze.py" "$A" "$A" > /dev/null
python3 "$S/flatness.py" "$A" --json "$A/flatness.json" > "$A/flatness.txt"
python3 "$S/plots.py" "$A" "$R/charts" > /dev/null
for pct in $(ls "$A" | sed -n 's/^rate\([0-9]*\)pct-.*/\1/p' | sort -u); do
  python3 "$S/timeline.py" "$R/charts/timeline-${pct}pct.png" $(ls -d "$A"/rate${pct}pct-*) > /dev/null
done
cp "$A"/summary.* "$A"/comparison.md "$A"/flatness.* "$R"/
cat "$R/windows.md"
