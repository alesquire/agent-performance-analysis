#!/usr/bin/env bash
# Installs the benchmark toolchain inside WSL2 Ubuntu 24.04. Idempotent; run as root:
#   wsl -d Ubuntu-24.04 -u root -- bash /mnt/d/Puzzle/jfr/JFR/results/01-java-agent/scripts/00-install-toolchain.sh
set -euo pipefail

OTEL_AGENT_VERSION="${OTEL_AGENT_VERSION:-2.31.1}"
OTELCOL_VERSION="${OTELCOL_VERSION:-0.162.0}"
PERF_HOME=/opt/perf

export DEBIAN_FRONTEND=noninteractive

# --- base packages: JDK 25, Maven, build/analysis tools -------------------------------------
apt-get update -qq
apt-get install -y -qq \
  openjdk-25-jdk-headless maven git curl jq unzip gnupg ca-certificates \
  sysstat procps util-linux python3 python3-venv python3-matplotlib python3-numpy >/dev/null

# --- k6 (Grafana apt repo) -------------------------------------------------------------------
if ! command -v k6 >/dev/null; then
  gpg --batch --yes --no-default-keyring --keyring /usr/share/keyrings/k6-archive-keyring.gpg \
    --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys C5AD17C747E3415A3642D57D77C6C491D6AC1D69
  echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main" \
    > /etc/apt/sources.list.d/k6.list
  apt-get update -qq
  apt-get install -y -qq k6 >/dev/null
fi

# --- OpenTelemetry Collector (core distribution) ---------------------------------------------
if ! dpkg -s otelcol >/dev/null 2>&1 || [[ "$(dpkg-query -W -f='${Version}' otelcol)" != "$OTELCOL_VERSION" ]]; then
  tmp=$(mktemp -d)
  curl -fsSL -o "$tmp/otelcol.deb" \
    "https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v${OTELCOL_VERSION}/otelcol_${OTELCOL_VERSION}_linux_amd64.deb"
  dpkg -i "$tmp/otelcol.deb" >/dev/null
  rm -rf "$tmp"
fi
# The package enables a systemd service with its own config; the benchmark starts its own instance.
systemctl disable --now otelcol >/dev/null 2>&1 || true

# --- OpenTelemetry Java agent ----------------------------------------------------------------
mkdir -p "$PERF_HOME/agents"
agent="$PERF_HOME/agents/opentelemetry-javaagent-${OTEL_AGENT_VERSION}.jar"
if [[ ! -s "$agent" ]]; then
  curl -fsSL -o "$agent" \
    "https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases/download/v${OTEL_AGENT_VERSION}/opentelemetry-javaagent.jar"
fi
ln -sfn "$agent" "$PERF_HOME/agents/opentelemetry-javaagent.jar"
chown -R al:al "$PERF_HOME"

# --- report ----------------------------------------------------------------------------------
echo "java:    $(java -version 2>&1 | head -1)"
echo "maven:   $(mvn -v 2>/dev/null | head -1)"
echo "k6:      $(k6 version | head -1)"
echo "otelcol: $(otelcol --version)"
echo "agent:   $(unzip -p "$agent" META-INF/MANIFEST.MF | grep -i 'Implementation-Version' | tr -d '\r')"
