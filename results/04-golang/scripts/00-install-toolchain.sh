#!/usr/bin/env bash
# Task 04 toolchain for the benchmark VM (profile "go" of the wsl-bench-env skill). Run as root, needs internet
# (host networkingMode=mirrored). Idempotent.
#   Go 1.27.1 (version of the demo's Dockerfile)  -> /usr/local/go
#   PostgreSQL 18 (demo: postgres:18.6, PGDG apt) -> packaged cluster disabled; the benchmark starts its own
#   otelc v1.1.0 (compile-time agent)             -> /opt/perf/agents/otelc
#   Go module cache for all three builds          -> prefetched as user al (NAT mode has no internet)
set -euo pipefail
GO_VERSION=${GO_VERSION:-1.27.1}
OTELC_VERSION=${OTELC_VERSION:-v1.1.0}
PG_MAJOR=${PG_MAJOR:-18}
BENCH_USER=al
export DEBIAN_FRONTEND=noninteractive

apt-get install -y -qq build-essential make >/dev/null

# --- Go -----------------------------------------------------------------------------------------
if [[ "$(/usr/local/go/bin/go version 2>/dev/null | awk '{print $3}')" != "go$GO_VERSION" ]]; then
  tmp=$(mktemp -d)
  curl -fsSL -o "$tmp/go.tgz" "https://go.dev/dl/go${GO_VERSION}.linux-amd64.tar.gz"
  rm -rf /usr/local/go && tar -C /usr/local -xzf "$tmp/go.tgz" && rm -rf "$tmp"
fi
echo 'export PATH=/usr/local/go/bin:$HOME/go/bin:$PATH' > /etc/profile.d/go.sh
export PATH=/usr/local/go/bin:$PATH

# --- PostgreSQL ---------------------------------------------------------------------------------
if ! dpkg -s "postgresql-$PG_MAJOR" >/dev/null 2>&1; then
  install -d /usr/share/postgresql-common/pgdg
  curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc
  echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt noble-pgdg main" \
    > /etc/apt/sources.list.d/pgdg.list
  apt-get update -qq && apt-get install -y -qq "postgresql-$PG_MAJOR" "postgresql-contrib-$PG_MAJOR" >/dev/null 2>&1 \
    || apt-get install -y -qq "postgresql-$PG_MAJOR" >/dev/null
fi
systemctl disable --now postgresql >/dev/null 2>&1 || true

# --- otelc --------------------------------------------------------------------------------------
mkdir -p /opt/perf/agents /opt/perf/src && chown -R "$BENCH_USER:$BENCH_USER" /opt/perf
sudo -u "$BENCH_USER" -H bash -s "$OTELC_VERSION" <<'EOF'
set -euo pipefail
export PATH=/usr/local/go/bin:$HOME/go/bin:$PATH
V=$1
cd /opt/perf/src
[[ -d otelc ]] || git clone -q https://github.com/open-telemetry/opentelemetry-go-compile-instrumentation.git otelc
cd otelc && git fetch -q --tags && git checkout -q "$V"
make build >/dev/null
install -m 755 otelc /opt/perf/agents/otelc
/opt/perf/agents/otelc version 2>/dev/null || /opt/perf/agents/otelc --version 2>/dev/null || true
EOF
echo "toolchain: $(/usr/local/go/bin/go version); postgres $(/usr/lib/postgresql/$PG_MAJOR/bin/postgres --version); otelc $OTELC_VERSION"
