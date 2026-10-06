#!/usr/bin/env bash
# Gate only (tests.md §6), no final campaign afterwards: same runs and checks as gate-then-final.sh.
#   systemd-run --unit=bench-gate -p WorkingDirectory=/opt/perf bash .../gate.sh
set -euo pipefail
S=$(dirname "$0")
GATE_ONLY=1 bash "$S/gate-then-final.sh"
