#!/usr/bin/env bash
# Validation probes at the highest load level, then the full campaign only if both probes are flat.
#   gated-final.sh <campaign_name> <max_rps> [probe_pct=60]
set -uo pipefail
source "$(dirname "$0")/bench.env"
NAME=$1 MAX=$2 PCT=${3:-60}
export WINDOW=${WINDOW:-60}
P=$RUNS_DIR/$NAME-probe
RATE=$(( MAX * PCT / 100 ))
mkdir -p "$P"
log() { echo "$(date '+%F %T') $*" | tee -a "$P/gate.log"; }
log "probe start: rate=$RATE ($PCT%), 900 s + 900 s, APP_PROPS=$APP_PROPS"
for v in "0 0" "1 1"; do
  read -r a j <<< "$v"
  log "probe agent$a-jfr$j"
  bash "$SCRIPTS/run-one.sh" "$a" "$j" "$RATE" 900 900 "$P/agent$a-jfr$j" >> "$P/gate.log" 2>&1 || log "probe agent$a-jfr$j FAILED"
done
chown -R "$RUN_USER" "$P"
runuser -u "$RUN_USER" -- python3 "$SCRIPTS/flatness.py" "$P" --json "$P/flatness.json" | tee -a "$P/gate.log"
flat=$(python3 -c "import json; r = json.load(open('$P/flatness.json')); print(sum(1 for x in r if x['flat']), len(r))")
log "probe flat runs: $flat"
if [[ $flat == "2 2" ]]; then
  log "gate passed -> campaign $NAME"
  bash "$SCRIPTS/campaign.sh" "$NAME" "$MAX" 900 900 "20 40 60"
  log "campaign $NAME finished"
else
  log "gate FAILED -> campaign not started"
fi
