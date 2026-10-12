---
name: wsl-bench-env
description: Create, restore, verify or switch the WSL2 benchmark environment (Ubuntu 24.04 distros for the Java and .NET OTel-agent overhead benchmarks) including host tuning — .wslconfig NAT/mirrored, High-performance power plan, vmmemWSL CPU affinity, timesyncd masking, keep-alive. Use when a distro must be (re)installed, when switching between the Java and .NET distros, when downloads need internet, or before any measurement campaign.
---

# wsl-bench-env — rebuild and verify the benchmark VM

All scripts are in `D:\Puzzle\jfr\JFR\.claude\skills\wsl-bench-env\scripts`
(`/mnt/d/Puzzle/jfr/JFR/.claude/skills/wsl-bench-env/scripts` in WSL). Read the "Calling WSL" section of the
`perf-bench` skill first (Git Bash mangles `wsl.exe` arguments: use `MSYS_NO_PATHCONV=1` and run scripts as files).

## Distros
| Distro | Purpose | Profile |
|---|---|---|
| `Ubuntu-24.04` | Task 01, Java (Spring PetClinic, OTel javaagent) | `java` |
| `Ubuntu-24.04-dotnet` | Task 02, .NET (PetClinic REST, OTel .NET auto-instrumentation) | `dotnet` |
| `Ubuntu-24.04-go` | Task 04, Go (opentelemetry-demo product-catalog, otelc compile-time agent) | `go` |

All WSL2 distros share **one** utility VM: the same kernel, `.wslconfig` (16 vCPUs, 32 GB; 16 GB before 2026-10-11), vmmemWSL process and
host affinity. **Only one distro may be running during a measurement**: `wsl --terminate <other>` first
(`wsl -l -v` shows what runs; its output is UTF-16, pipe it through `iconv -f utf-16le -t utf-8`).

## What the environment consists of (and why)
| Layer | Setting | Set by | Why (evidence in results/01-java-agent/tests.md §11) |
|---|---|---|---|
| Host | `.wslconfig`: processors=16, memory=32GB (16GB until 2026-10-11, host RAM 32→64 GB), swap=0, networkingMode=nat | `host-setup.ps1` | Budget = half the PC; no swap distortion. Mirrored mode: 4,096 ports, `getifaddrs()` hangs ≤1 s, +40% loopback CPU |
| Host | Power plan High performance (`8c5e7fda-…`) | `host-setup.ps1` | Balanced parks cores → two-level CPU at 60% load. Restore Balanced: `powercfg /setactive 381b4222-f694-41f0-9685-ff5bb260df2e` |
| Host | vmmemWSL affinity `0x55555555` (even logical CPUs = 1 per physical core) | `host-affinity.ps1` (admin, UAC) | Two vCPUs never share an SMT core. **Lost on every VM restart** |
| VM | `/etc/wsl.conf`: systemd=true, default user `al` | `vm-bootstrap.sh` | cgroup v2 + `systemd-run` pinning |
| VM | `systemd-timesyncd` masked | `vm-bootstrap.sh` | Otherwise CLOCK_MONOTONIC +5% and wall-clock steps every ~30 s |
| VM | k6, otelcol 0.162.0, python3 matplotlib/numpy, sysstat | `vm-bootstrap.sh` | Shared tooling |
| VM | JDK 25, Maven, OTel javaagent 2.31.1, PetClinic @500158f extracted to `/opt/perf/app` | profile `java` → `results/01-java-agent/scripts/00-…`, `01-…` | Task 01 |
| VM | .NET toolchain + app | profile `dotnet` → `results/02-dontet/scripts/00-…`, `01-…` | Task 02 |
| VM | `wsl-keepalive` transient unit | `vm-verify.sh --start` | Keeps the VM from idling out (which would drop the affinity) |

## Procedures

### A. Create a distro from scratch (or recreate after `wsl --unregister`)
1. Internet for the VM: `powershell -ExecutionPolicy Bypass -File host-setup.ps1 -Network mirrored`, then
   `wsl --shutdown`. **Warn the user first:** `wsl --shutdown` stops Docker Desktop and every distro.
2. Install the distro without the interactive first-run (OOBE): `wsl --install -d Ubuntu-24.04 --name <distro> --no-launch`
   (`--name` only when installing a second copy).
   Then `wsl -d <distro> -u root -- true` to boot it.
3. `wsl -d <distro> -u root -- bash .../vm-bootstrap.sh <profile>`. If it exits with code 2 (systemd not yet PID 1),
   run `wsl --terminate <distro>` and run it again.
4. Back to benchmark mode: `host-setup.ps1 -Network nat`, then `wsl --shutdown`.
5. Run procedure B.

### B. Before every measurement session (after any VM start)
1. `wsl -d <distro> -u root -- bash .../vm-verify.sh --start`: all lines must be OK, with "NAT mode" and clock skew ~0.
2. Terminate any other distro.
3. `powershell -ExecutionPolicy Bypass -File host-affinity.ps1`. It needs a UAC click by the user. If elevation is
   impossible, ask the user to run this in an admin PowerShell: `(Get-Process vmmemWSL).ProcessorAffinity = 0x55555555`
   (expected output 1431655765).
4. `host-setup.ps1 -Network nat` also re-asserts the power plan (prints the active scheme).

### C. Install something later (needs internet)
Mirrored → install → NAT, as in A1/A4. Afterwards re-apply the affinity (B3).

### D. Backup / restore a whole distro
`wsl --export <distro> D:\wsl-backup\<distro>-<date>.tar` / `wsl --import <distro> <dir> <tar>`.
After an import, the default user comes from `/etc/wsl.conf` (`al`).

## Gotchas
- Hidden power plan: `host-setup.ps1` recreates High performance via `powercfg /duplicatescheme`.
- Scripts edited on Windows can get CRLF line endings: `sed -i 's/\r$//' *.sh`.
- `apt`/`curl` hang in NAT mode (there is no internet). That is expected; switch to mirrored.
