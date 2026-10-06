#!/usr/bin/env bash
# Installs the three variants from the local repository petclinic-py (as user al; needs internet the first time,
# afterwards the uv cache is enough: OFFLINE=1). Each variant gets its own code copy and virtual environment:
#   /opt/perf/app-<variant>   git archive of the branch (baseline, agent: main; native: native)
#   /opt/perf/venv-<variant>  CPython 3.14 + the locked requirements (base.txt / agent.txt / native.txt)
#   01-build-app.sh [baseline|agent|native|all]
set -euo pipefail
source "$(dirname "$0")/bench.env"
PY=$(uv python find --managed-python "$PY_VERSION")
WHAT=${1:-all}
build() {  # build <variant> <git ref> <requirements file>
  local v=$1 ref=$2 req=$3 dir venv
  dir=$(app_dir "$v"); venv=$(app_venv "$v")
  rm -rf "$dir" && mkdir -p "$dir"
  git -c safe.directory="$SRC_REPO" -C "$SRC_REPO" archive "$ref" | tar -x -C "$dir"
  rm -rf "$venv"
  uv venv -q --python "$PY" "$venv"
  uv pip install -q ${OFFLINE:+--offline} --python "$venv/bin/python" -r "$dir/requirements/$req"
  # Byte-compile once so the first start of every run doesn't write .pyc files (all variants alike).
  "$venv/bin/python" -m compileall -q "$dir/petclinic" >/dev/null
  echo "$v: $(git -c safe.directory="$SRC_REPO" -C "$SRC_REPO" rev-parse --short "$ref") $req -> $dir, $venv ($("$venv/bin/python" --version))"
}
[[ $WHAT == all || $WHAT == baseline ]] && build baseline main base.txt
[[ $WHAT == all || $WHAT == agent ]] && build agent main agent.txt
[[ $WHAT == all || $WHAT == native ]] && build native native native.txt
true
