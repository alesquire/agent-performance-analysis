#!/usr/bin/env bash
# Bootstraps a fresh Ubuntu 24.04 WSL distro into a benchmark VM. Idempotent; run as root
# (needs internet => host .wslconfig networkingMode=mirrored while it runs):
#   wsl -d <distro> -u root -- bash /mnt/d/Puzzle/jfr/JFR/.claude/skills/wsl-bench-env/scripts/vm-bootstrap.sh <profile>
# Profiles:
#   base    - user al, systemd, timesyncd masked, k6, otelcol, python analysis libs
#   java    - base + task 01 toolchain (JDK 25, Maven, OTel javaagent) + PetClinic build/extract
#   dotnet  - base + task 02 toolchain (results/02-dontet/scripts/00-install-toolchain.sh, when present)
#   go      - base + task 04 toolchain (Go, PostgreSQL 18, otelc) + module prefetch (results/04-golang/scripts/00-, 01-)
#   ebpf    - base + task 06 toolchain (task 04's Go/PG/otelc + Beyla + bpftool) + module prefetch (results/06-golang-ebpf/scripts/00-, 01-)
#   py      - base + task 05 toolchain (PostgreSQL 18, uv, CPython 3.14) + app venvs (results/05-python/scripts/00-, 01-)
set -euo pipefail
PROFILE=${1:-base}
ROOT=/mnt/d/Puzzle/jfr/JFR
BENCH_USER=al
export DEBIAN_FRONTEND=noninteractive

# --- distro config: systemd on, default user al ----------------------------------------------
id "$BENCH_USER" >/dev/null 2>&1 || { adduser --disabled-password --gecos "" "$BENCH_USER" >/dev/null; usermod -aG sudo,adm "$BENCH_USER"; }
cat > /etc/wsl.conf <<EOF
[boot]
systemd=true

[user]
default=$BENCH_USER
EOF
if [[ "$(ps -p 1 -o comm=)" != systemd ]]; then
  echo "systemd is not PID 1 yet: run 'wsl --terminate <distro>' and re-run this script."; exit 2
fi

# --- time: timesyncd fights WSL's own sync (CLOCK_MONOTONIC +5% and wall-clock steps) ----------
systemctl mask --now systemd-timesyncd >/dev/null 2>&1 || true

# --- base packages ------------------------------------------------------------------------------
apt-get update -qq
apt-get install -y -qq git curl jq unzip gnupg ca-certificates sysstat procps util-linux \
  python3 python3-venv python3-matplotlib python3-numpy >/dev/null

# k6 (Grafana apt repo)
if ! command -v k6 >/dev/null; then
  gpg --batch --yes --no-default-keyring --keyring /usr/share/keyrings/k6-archive-keyring.gpg \
    --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys C5AD17C747E3415A3642D57D77C6C491D6AC1D69
  echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main" \
    > /etc/apt/sources.list.d/k6.list
  apt-get update -qq && apt-get install -y -qq k6 >/dev/null
fi

# OTel Collector core (the benchmark starts its own instance; disable the packaged service)
OTELCOL_VERSION=${OTELCOL_VERSION:-0.162.0}
if [[ "$(dpkg-query -W -f='${Version}' otelcol 2>/dev/null)" != "$OTELCOL_VERSION" ]]; then
  tmp=$(mktemp -d)
  curl -fsSL -o "$tmp/otelcol.deb" \
    "https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v${OTELCOL_VERSION}/otelcol_${OTELCOL_VERSION}_linux_amd64.deb"
  dpkg -i "$tmp/otelcol.deb" >/dev/null && rm -rf "$tmp"
fi
systemctl disable --now otelcol >/dev/null 2>&1 || true

mkdir -p /opt/perf/runs && chown -R "$BENCH_USER:$BENCH_USER" /opt/perf

# --- profiles -----------------------------------------------------------------------------------
case "$PROFILE" in
  base) ;;
  java)
    bash "$ROOT/results/01-java-agent/scripts/00-install-toolchain.sh"
    sudo -u "$BENCH_USER" -H bash "$ROOT/results/01-java-agent/scripts/01-build-app.sh" ;;
  dotnet)
    s="$ROOT/results/02-dontet/scripts"
    if [[ -f $s/00-install-toolchain.sh ]]; then bash "$s/00-install-toolchain.sh"; fi
    if [[ -f $s/01-build-app.sh ]]; then sudo -u "$BENCH_USER" -H bash "$s/01-build-app.sh"; fi ;;
  go)
    s="$ROOT/results/04-golang/scripts"
    bash "$s/00-install-toolchain.sh"
    if [[ -f $s/01-build-app.sh ]]; then sudo -u "$BENCH_USER" -H bash "$s/01-build-app.sh"; fi ;;
  ebpf)
    s="$ROOT/results/06-golang-ebpf/scripts"
    bash "$s/00-install-toolchain.sh"
    sudo -u "$BENCH_USER" -H bash "$s/01-build-app.sh" ;;
  py)
    s="$ROOT/results/05-python/scripts"
    bash "$s/00-install-toolchain.sh"
    if [[ -f $s/01-build-app.sh ]]; then sudo -u "$BENCH_USER" -H bash "$s/01-build-app.sh"; fi ;;
  *) echo "unknown profile: $PROFILE"; exit 1 ;;
esac

echo "bootstrap '$PROFILE' done. Next: switch host to NAT (host-setup.ps1 -Network nat; wsl --shutdown),"
echo "then vm-verify.sh --start and host-affinity.ps1."
