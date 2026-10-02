---
name: perf-bench
description: Run and analyze the OpenTelemetry javaagent overhead benchmark (Spring PetClinic + k6 + JFR) in WSL2 Ubuntu-24.04. Use when asked to run a benchmark/calibration/debug run, check the WSL test environment, check CPU flatness, or regenerate results for results/01-java-agent.
---

# perf-bench — OTel agent overhead benchmark in WSL2

Everything under test runs inside the WSL distro `Ubuntu-24.04`. Scripts live on the Windows side in
`D:\Puzzle\jfr\JFR\results\01-java-agent\scripts` = `/mnt/d/Puzzle/jfr/JFR/results/01-java-agent/scripts` in WSL.
Runtime files (app, agent, run outputs) live on the Linux filesystem under `/opt/perf`.
Environment rebuild, host tuning, NAT/mirrored switching and pre-session checks: see the `wsl-bench-env` skill.
**.NET study (task 02):** distro `Ubuntu-24.04-dotnet`, scripts in `results/02-dontet/scripts` (same structure: `run-one.sh`, `campaign.sh`, `prequal.sh`, `final-chain.sh`; `dotnet-counters` instead of jstat/jcmd; `APP_DB` tmpfs SQLite, `APP_ENV` DATAS off by default). Progress: `wsl -d Ubuntu-24.04-dotnet -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/02-dontet/scripts/progress.sh`.

## Calling WSL from the Claude Code Bash tool (Git Bash) — read this first
- `wsl.exe` re-parses its arguments through the login shell, so `$VAR`s, quotes and backslashes inside
  `bash -c '...'` get mangled. **Always write a small script to the scratchpad and run it as a file**:
  `MSYS_NO_PATHCONV=1 wsl.exe -d Ubuntu-24.04 -u root -- bash /mnt/c/.../scratchpad/x.sh`
- `export MSYS_NO_PATHCONV=1` is required, otherwise Git Bash rewrites `/mnt/...` into `C:/Program Files/Git/mnt/...`.
- Run as `-u root` (no password needed); scripts drop to user `al` for the JVM/k6/collector via systemd `User=`.
- Scripts edited on Windows may get CRLF: `sed -i 's/\r$//' $S/*.sh $S/*.py $S/bench.env $S/petclinic.js`.
- Never edit a script while a campaign that uses it is running (bash reads scripts incrementally).
- `wsl.exe -l -v` output is UTF-16: `iconv -f utf-16le -t utf-8`. Windows tool output from WSL is cp866: `iconv -f cp866`.
- Runs longer than 10 min: `run_in_background` and wait for the notification. No Python on the Windows side.

## Environment facts (hard-won — see tests.md §11 and plan/01-java-agent/status.md "Flatness investigation")
- `C:\Users\Al\.wslconfig`: `processors=16`, `memory=16GB`, `swap=0`, **`networkingMode=nat`**.
  - **Benchmarks must run in NAT mode.** Mirrored mode gives Linux only 4,096 ephemeral ports, makes `getifaddrs()`
    hang up to ~1 s under load (JFR `jdk.NetworkUtilization` then blocks safepoints → app freezes), and costs ~40% more
    loopback CPU.
  - NAT mode has **no internet** on this host (only needed for downloads; test traffic is all loopback). To install something: set
    `networkingMode=mirrored` + `dnsTunneling=true`, `wsl --shutdown`, install, switch back, `wsl --shutdown`.
  - Changing `.wslconfig` needs `wsl --shutdown` (also stops Docker Desktop).
- **`systemd-timesyncd` is masked.** If it runs, CLOCK_MONOTONIC runs ~5% fast and the wall clock steps back 1.5–2.4 s
  every ~30 s. Check: `clock_skew_ppm` in every `run.json` must be ~0.
- systemd is on; cgroup v2. Pinning = transient units via `systemd-run -p AllowedCPUs=...`.
- vCPU layout (bench.env): app `0-3`, collector `4-5`, k6 `6-11`, OS/samplers `12-15`.
  WSL vCPUs float over host threads — pinning isolates components from each other, not physical cores.
- Toolchain (scripts/00-install-toolchain.sh): OpenJDK 25 (apt), Maven, k6 (Grafana apt), otelcol core (.deb),
  OTel javaagent at `/opt/perf/agents/opentelemetry-javaagent.jar` (symlink to versioned jar).
- App: source in `/opt/perf/spring-petclinic`; **run from the extracted layout** `/opt/perf/app` (`scripts/01-build-app.sh`),
  H2 in-memory. Never run the fat jar: its nested-jar lock `UrlJarFiles$Cache` dominates near saturation.
- JFR variants use `settings=default` (always-on configuration).
- k6: **one continuous scenario** (ramp to RATE over half the warmup, then hold); phase/window are request tags
  (`phase`, `win=m000..`). Never split the run into several k6 scenarios: each new scenario's VUs connect at once,
  overflow Tomcat's accept queue (100) and cause 1–3 s stalls. `maxVUs` is capped at 1000; `--local-ips 127.0.0.2-17`.

## Scripts
| Script | Purpose |
|---|---|
| `bench.env` | All knobs: paths, CPU sets, heap, JFR settings |
| `run-one.sh <agent> <jfr> <rate> <warmup_s> <measure_s> <outdir> [closed_vus]` | One run. Env: `WINDOW` (latency window, default 60 s), `JVM_EXTRA` (diagnostic JVM flags). Writes `run.json`, `k6-summary.json`, `samples.csv`, `host.csv`, `jit.txt`, `gc.log`, `app.jfr` |
| `calibrate.sh <warmup_s> <measure_s> <outdir> [vus list]` | Baseline max throughput via closed-loop k6 |
| `run-matrix.sh <max_rps> <warmup_s> <measure_s> <outdir> [pcts]` | 4 variants x rate levels, interleaved |
| `petclinic.js` | k6 read-only request mix, open model |
| `sampler.py` | 1 Hz cgroup/proc sampler, CLOCK_MONOTONIC_RAW timing; steal, ctx switches, k6 bytes |
| `host-sampler.ps1` | 1 Hz Windows sampler (WMI): CPU clock % of base, utility, busy |
| `otelcol-nop.yaml` | OTLP receiver -> batch -> nop exporter; `:8888/metrics` proves spans arrived |
| `analyze.py <dir>` | summary.json/csv + comparison.md vs baseline |
| `flatness.py <dir>` | Success criterion per run: 10 s CPU buckets within ±10% of mean, trend ≤ 5% |
| `plots.py <dir> <charts>` | Charts for results.md |
| `progress.sh [dir]` | Progress of the running campaign; `watch -n 5 bash progress.sh` |

Units: `bench-app`, `bench-col`, `bench-k6` (`systemctl status bench-app`; cgroup under `/sys/fs/cgroup/system.slice/`).

## Diagnosing a non-flat or stalling run
- Per-second view of `samples.csv`: if **app and k6 are both idle** during a stall → network/connection problem
  (accept queue, ports). If only the app is idle → look at `gc.log` "Reaching safepoint" times and rerun with
  `JVM_EXTRA="-XX:+SafepointTimeout -XX:SafepointTimeoutDelay=500"` — the app log then names the straggler thread.
- Downward trend + compile time still growing in `jit.txt` → burn-in not finished.
- `host.csv` perf_pct change → CPU clock change; steal > 0 → hypervisor preemption.

## Standard procedure
1. Calibrate: `calibrate.sh 120 60 <dir>/calibration`.
2. Final: `run-matrix.sh <max> 900 900 /opt/perf/runs/final/matrix` (~6 h, 12 runs).
3. Before long runs remind the user to keep the host quiet (AC power, heavy apps closed).
4. Validate every run with `flatness.py` and the validity line of `analyze.py` (0 failed, shortfall < 0.5%,
   spans > 0 for agent runs, k6 CPU well below 6 vCPUs, clock skew ~0).
5. Write results to `results/01-java-agent/results.md`.

## Project rules
- `plan/*.md` are user-owned: never edit. Track progress and findings in `plan/01-java-agent/status.md`.
