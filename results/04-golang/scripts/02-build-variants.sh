#!/usr/bin/env bash
# Builds the three product-catalog binaries offline (NAT mode, module cache prefetched by 01-build-app.sh). Run as al.
#   02-build-variants.sh [baseline|native|agent ...]   (default: all three)
#   baseline : branch perf-baseline (no OTel)                -> /opt/perf/bin/pc-baseline
#   agent    : branch perf-baseline, built with otelc        -> /opt/perf/bin/pc-agent   (+ otelc-matched.json)
#   native   : branch perf-native (OTel in the source code)  -> /opt/perf/bin/pc-native
#   native-otelgrpc : branch perf-native-otelgrpc (diagnostic D1: otelgrpc defaults) -> /opt/perf/bin/pc-native-otelgrpc
# The source of each branch is exported with `git archive` (no working-tree changes) into /opt/perf/src/<variant>.
set -euo pipefail
export PATH=/usr/local/go/bin:$HOME/go/bin:$PATH
export GOPROXY=off GOSUMDB=off GOFLAGS=-mod=mod GOTOOLCHAIN=local   # offline: modules were verified when prefetched
DEMO=/mnt/d/Puzzle/jfr/JFR/opentelemetry-demo
OTELC=/opt/perf/agents/otelc
HERE=$(cd "$(dirname "$0")" && pwd)
BIN=/opt/perf/bin
mkdir -p "$BIN"

branch() { case $1 in baseline|agent) echo perf-baseline ;; native) echo perf-native ;; native-otelgrpc) echo perf-native-otelgrpc ;; esac; }

for v in "${@:-baseline agent native}"; do
  for v in $v; do
    b=$(branch "$v"); d=/opt/perf/src/$v
    rm -rf "$d" && mkdir -p "$d"
    git -C "$DEMO" archive "$b" src/product-catalog | tar -x -C "$d" --strip-components=2
    cd "$d"
    go mod tidy
    if [[ $v == agent ]]; then
      "$OTELC" go build -trimpath -o "$BIN/pc-$v" .
      cp .otelc-build/matched.json "$BIN/pc-$v.otelc-matched.json"
    else
      go build -trimpath -o "$BIN/pc-$v" .
    fi
    echo "$v: $(git -C "$DEMO" rev-parse --short "$b") -> $BIN/pc-$v ($(stat -c %s "$BIN/pc-$v") bytes)"
    go version -m "$BIN/pc-$v" | grep -E "go\.opentelemetry\.io/(otel |otel/sdk |contrib)|otelsql|grpc " | sed 's/^/    /' || true
    if [[ $v == baseline ]]; then   # the harness client, built against the baseline's generated gRPC code
      p=/opt/perf/src/pcprobe; rm -rf "$p" && mkdir -p "$p" && cp "$HERE/pcprobe/main.go" "$p/"
      cd "$p" && go mod init pcprobe >/dev/null 2>&1
      go mod edit -require=github.com/opentelemetry/opentelemetry-demo/src/product-catalog@v0.0.0 \
        -replace=github.com/opentelemetry/opentelemetry-demo/src/product-catalog=/opt/perf/src/baseline
      go mod tidy && go build -o "$BIN/pcprobe" . && echo "pcprobe -> $BIN/pcprobe"
    fi
  done
done
