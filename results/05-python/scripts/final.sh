#!/usr/bin/env bash
# Final campaign of task 05 (layout = tasks 03/04, user decision 2026-10-06): levels 60/40/20% of the calibrated max
# (scripts/max_rps), 15 min warmup + 15 min measure, every level run twice, interleaved baseline -> native -> agent
# per level and repetition. 3 variants x 3 levels x 2 = 18 runs, ~9.5 h.
# Normally started by gate-then-final.sh (systemd unit bench-campaign inside WSL, as root).
# Progress:  bash /mnt/d/Puzzle/jfr/JFR/results/05-python/scripts/progress.sh
set -euo pipefail
S=$(dirname "$0")
VARIANTS="baseline;native;agent" REPS=2 DIAG=1 WINDOW=60 \
  bash "$S/campaign.sh" final "$(cat "$S/max_rps")" 900 900 "60 40 20"
