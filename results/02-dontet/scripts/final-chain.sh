#!/usr/bin/env bash
# Final measurements (tests.md §6), run as one systemd unit so they survive the calling session:
#   1. campaign "final":   DATAS off (bench.env default), 20/40/60 %, 60 % twice, warmup 10 min, measure 15 min
#   2. campaign "datas-on": runtime default GC (DATAS on), 60 % and 20 %, same durations (supplementary)
#   systemd-run --unit=bench-campaign bash final-chain.sh
set -euo pipefail
S=$(dirname "$0")
REPS_BY_LEVEL="60=2" bash "$S/campaign.sh" final 6000 600 900 "60 40 20"
APP_ENV="" bash "$S/campaign.sh" datas-on 6000 600 900 "60 20"
