#!/usr/bin/env bash
# Task 04: copy product-catalog into the VM and prefetch every Go module the three builds need. Run as user al with
# internet (mirrored mode); the variant builds (02-build-variants.sh) then work offline in NAT mode.
#   /opt/perf/src/demo-orig : the demo's product-catalog as checked out (unmodified)
# Also proves the agent works on the unmodified service: `otelc go build` + .otelc-build/matched.json.
set -euo pipefail
export PATH=/usr/local/go/bin:$HOME/go/bin:$PATH
DEMO=/mnt/d/Puzzle/jfr/JFR/opentelemetry-demo
OTELC=/opt/perf/agents/otelc
OUT=/opt/perf/src/demo-orig

rm -rf "$OUT" && mkdir -p "$OUT"
cp -r "$DEMO/src/product-catalog/." "$OUT/"
cd "$OUT"
go mod download
go build -o /opt/perf/src/pc-orig .
"$OTELC" go build -o /opt/perf/src/pc-orig-otelc .
echo "matched rules:"; jq -r '.. | .Name? // .name? // empty' .otelc-build/matched.json 2>/dev/null | sort -u | head -40 || true

# Modules for the aligned native build: the agent's SDK versions (otelc v1.1.0 pins otel v1.45.0 / contrib v0.70.0).
tmp=$(mktemp -d) && cd "$tmp" && go mod init prefetch >/dev/null 2>&1
for m in go.opentelemetry.io/otel@v1.45.0 go.opentelemetry.io/otel/sdk@v1.45.0 go.opentelemetry.io/otel/trace@v1.45.0 \
         go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp@v1.45.0 \
         go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracegrpc@v1.45.0 \
         go.opentelemetry.io/contrib/exporters/autoexport@v0.70.0 \
         go.opentelemetry.io/contrib/propagators/autoprop@v0.70.0 \
         go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc@v0.70.0 \
         go.opentelemetry.io/contrib/bridges/otelslog@v0.20.0 \
         github.com/XSAM/otelsql@v0.43.0 github.com/XSAM/otelsql@v0.44.0; do
  go mod download -x "$m" >/dev/null 2>&1 && echo "prefetched $m" || echo "WARN: could not fetch $m"
done
rm -rf "$tmp"
ls -la /opt/perf/src/pc-orig /opt/perf/src/pc-orig-otelc
