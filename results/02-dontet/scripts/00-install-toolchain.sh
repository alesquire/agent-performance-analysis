#!/usr/bin/env bash
# Installs the .NET benchmark toolchain inside the WSL distro Ubuntu-24.04-dotnet. Idempotent; run as root
# with internet (host .wslconfig networkingMode=mirrored). Shared tools (k6, otelcol, python) come from
# .claude/skills/wsl-bench-env/scripts/vm-bootstrap.sh (profile dotnet calls this script).
#   wsl -d Ubuntu-24.04-dotnet -u root -- bash /mnt/d/Puzzle/jfr/JFR/results/02-dontet/scripts/00-install-toolchain.sh
set -euo pipefail

DOTNET_CHANNEL="${DOTNET_CHANNEL:-10.0}"
OTEL_DOTNET_VERSION="${OTEL_DOTNET_VERSION:-1.17.0}"
PERF_HOME=/opt/perf
DOTNET_ROOT=$PERF_HOME/dotnet
AGENT_HOME=$PERF_HOME/agents/otel-dotnet-auto-$OTEL_DOTNET_VERSION
TOOLS=$PERF_HOME/tools

export DEBIAN_FRONTEND=noninteractive
# Native deps of the .NET runtime (ICU for globalization, libssl for HTTPS during restore).
apt-get install -y -qq libicu74 libssl3t64 zlib1g ca-certificates curl unzip >/dev/null

# --- .NET SDK (includes the ASP.NET Core runtime) into /opt/perf/dotnet -------------------------
if [[ ! -x $DOTNET_ROOT/dotnet ]] || ! "$DOTNET_ROOT/dotnet" --list-sdks | grep -q "^${DOTNET_CHANNEL}\."; then
  curl -fsSL -o /tmp/dotnet-install.sh https://dot.net/v1/dotnet-install.sh
  bash /tmp/dotnet-install.sh --channel "$DOTNET_CHANNEL" --install-dir "$DOTNET_ROOT" --no-path >/dev/null
fi
ln -sfn "$DOTNET_ROOT/dotnet" /usr/local/bin/dotnet
cat > /etc/profile.d/dotnet.sh <<EOF
export DOTNET_ROOT=$DOTNET_ROOT
export DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1
export PATH=\$PATH:$TOOLS
EOF
export DOTNET_ROOT DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1

# --- OpenTelemetry .NET automatic instrumentation ---------------------------------------------
mkdir -p "$PERF_HOME/agents"
if [[ ! -f $AGENT_HOME/instrument.sh ]]; then
  curl -fsSL -o /tmp/otel-dotnet-auto-install.sh \
    "https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/releases/download/v${OTEL_DOTNET_VERSION}/otel-dotnet-auto-install.sh"
  # The installer's attestation check needs an authenticated GitHub CLI; like the Java agent jar in task 01,
  # the release asset is taken from GitHub over HTTPS without attestation verification.
  SKIP_RELEASE_VERIFICATION=true OTEL_DOTNET_AUTO_HOME="$AGENT_HOME" OTEL_DOTNET_AUTO_VERSION="v$OTEL_DOTNET_VERSION" \
    sh /tmp/otel-dotnet-auto-install.sh >/dev/null
fi
ln -sfn "$AGENT_HOME" "$PERF_HOME/agents/otel-dotnet-auto"

# --- diagnostics (EventPipe): counters, traces, GC dumps ----------------------------------------
mkdir -p "$TOOLS"
for t in dotnet-counters dotnet-trace dotnet-gcdump; do
  [[ -x $TOOLS/$t ]] || dotnet tool install --tool-path "$TOOLS" "$t" >/dev/null
done

chown -R al:al "$PERF_HOME"

# --- report -------------------------------------------------------------------------------------
echo "dotnet sdk:      $(dotnet --version)"
echo "aspnetcore:      $(dotnet --list-runtimes | grep AspNetCore | tail -1)"
echo "otel .NET agent: $(cat "$AGENT_HOME/VERSION" 2>/dev/null || ls "$AGENT_HOME")"
echo "tools:           $(ls "$TOOLS" | grep -v '^\.' | tr '\n' ' ')"
