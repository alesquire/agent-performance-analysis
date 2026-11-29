#!/usr/bin/env bash
# Checks that a benchmark distro is in the state the measurements assume. Run as root:
#   wsl -d <distro> -u root -- bash .../vm-verify.sh [--start]
# --start also launches the keep-alive unit (stops WSL idling out and losing the host affinity).
# Prints OK/FAIL/WARN per check; exit code = number of FAILs.
fails=0
ok()   { printf '  OK    %s\n' "$*"; }
fail() { printf '  FAIL  %s\n' "$*"; fails=$((fails+1)); }
warn() { printf '  WARN  %s\n' "$*"; }
chk()  { if eval "$2" >/dev/null 2>&1; then ok "$1"; else fail "$1"; fi; }

[[ ${1:-} == --start ]] && { systemctl is-active -q wsl-keepalive || systemd-run -q --unit=wsl-keepalive sleep infinity; }

echo "VM ($(. /etc/os-release; echo "$PRETTY_NAME"), kernel $(uname -r), distro ${WSL_DISTRO_NAME:-?})"
[[ "$(nproc)" == 16 ]] && ok "16 vCPUs" || fail "vCPUs = $(nproc), expected 16 (.wslconfig processors=16)"
mem=$(awk '/MemTotal/{printf "%d", $2/1048576+0.5}' /proc/meminfo)
(( mem >= 31 && mem <= 32 )) && ok "RAM ${mem} GiB" || fail "RAM ${mem} GiB, expected ~32 (.wslconfig memory=32GB)"
[[ "$(awk '/SwapTotal/{print $2}' /proc/meminfo)" == 0 ]] && ok "no swap" || fail "swap present (.wslconfig swap=0)"
chk "systemd is PID 1" '[[ $(ps -p 1 -o comm=) == systemd ]]'
chk "cgroup v2" '[[ -f /sys/fs/cgroup/cgroup.controllers ]]'
chk "systemd-timesyncd masked" '[[ $(systemctl is-enabled systemd-timesyncd 2>/dev/null) == masked ]]'
skew=$(python3 - <<'EOF'
import time
m0, r0 = time.clock_gettime(time.CLOCK_MONOTONIC), time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
time.sleep(3)
m1, r1 = time.clock_gettime(time.CLOCK_MONOTONIC), time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
print(round(((m1-m0)/(r1-r0)-1)*1e6))
EOF
)
(( ${skew#-} < 200 )) && ok "clock skew ${skew} ppm" || fail "clock skew ${skew} ppm (timesyncd running?)"
ports=$(cat /proc/sys/net/ipv4/ip_local_port_range | tr '\t' '-')
if timeout 3 curl -fsI https://github.com >/dev/null 2>&1; then
  warn "internet reachable => networkingMode=mirrored: OK for installs, NOT for benchmarks (ports $ports)"
else
  ok "no internet => NAT mode (benchmark mode), ports $ports"
fi
chk "user al" 'id al'
chk "k6"       'command -v k6'
chk "otelcol"  'command -v otelcol'
chk "matplotlib" 'python3 -c "import matplotlib, numpy"'
command -v java   >/dev/null && ok "java: $(java -version 2>&1 | head -1)"
[[ -e /opt/perf/agents/opentelemetry-javaagent.jar ]] && ok "OTel javaagent present"
[[ -d /opt/perf/app ]] && ok "PetClinic (Java) extracted at /opt/perf/app"
command -v dotnet >/dev/null && ok "dotnet SDK $(dotnet --version 2>/dev/null)"
[[ -f /opt/perf/agents/otel-dotnet-auto/instrument.sh ]] && ok "OTel .NET agent $(cat /opt/perf/agents/otel-dotnet-auto/VERSION 2>/dev/null | head -1)"
[[ -f /opt/perf/app-net/PetClinic.Api.dll ]] && ok "PetClinic (.NET) published at /opt/perf/app-net"
[[ -x /usr/local/go/bin/go ]] && ok "go: $(/usr/local/go/bin/go version)"
[[ -x /opt/perf/agents/otelc ]] && ok "otelc (compile-time agent) present"
ls /usr/lib/postgresql/*/bin/postgres >/dev/null 2>&1 && ok "postgres: $(/usr/lib/postgresql/*/bin/postgres --version | head -1)"
systemctl is-active -q wsl-keepalive && ok "wsl-keepalive running" || warn "wsl-keepalive not running (use --start)"
echo "Host side (cannot be checked from here): power plan High performance; vmmemWSL affinity 0x55555555"
echo "  -> run .claude/skills/wsl-bench-env/scripts/host-affinity.ps1 after every WSL VM start."
exit $fails
