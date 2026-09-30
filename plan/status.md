# Status — 01-jmh-setup

Last updated: 2026-09-30

## Agreed scope (from interview)

| Topic | Decision |
|---|---|
| Measurement approach | Macro load test: the app as a separate process, **k6** for latency, **JFR + OS/cgroup counters** for CPU and RAM. JMH is optional, only for later per-call deep dives. |
| Why not JMH as primary | JMH times code inside one JVM with a closed-loop client, so it hides queueing latency (coordinated omission), can't measure process CPU% or RSS/metaspace, and skips startup on purpose. |
| Application under test | **Spring PetClinic**, H2 in-memory, fixed heap (`-Xms` = `-Xmx`), default G1 GC |
| Variants (4) | no-agent/no-JFR, no-agent/JFR, agent/no-JFR, agent/JFR |
| Agent | Latest released OTel javaagent jar (not built from the local repo) |
| Trace sink | Dummy OTLP collector that receives and discards spans (keeps real export cost) |
| JDK | 25 |
| Environment | WSL2, **Ubuntu 24.04**; at most 8 cores / 16 GB for the test |
| CPU isolation | Pin CPUs: separate core sets for app / k6 / collector |
| Load profile | Fixed arrival rate (open model), 3 levels = 25% / 50% / 75% of the baseline max throughput found in a calibration step |
| Startup | Measured as well: time to ready, plus CPU and loaded classes during startup, per variant |
| Debug runs | 1 min warmup + 1 min measurement, until the pipeline is stable |
| Final run | 15 min warmup + 15 min measurement, 1 repetition (12 runs, about 6 h) |
| Metrics reported | CPU increase, RAM increase (heap, metaspace, RSS), latency increase (p50/p95/p99), startup overhead |
| Deliverables | `results/01-jmh-setup/{setup,tests,results}.md`, plus `scripts/` and `raw/` |
| Skill | Project skill `.claude/skills/perf-bench` for the WSL + bench workflow |
| Workflow | Run end to end; pause only on blockers or decisions |

## Environment findings (2026-09-30)
- WSL2 has only the `docker-desktop` distro, so Ubuntu 24.04 has to be installed (needs admin rights and possibly a reboot).
- The host has Java 8 and no Maven. The toolchain will be installed inside WSL.
- `../opentelemetry-java-instrumentation` is empty (`.git` only). Not needed, because we use the released agent jar.
- `../jmh` is a source checkout. It isn't needed for the primary approach.

## Tasks
- [x] Analyze the goal: is JMH suitable? → Only partly; see the approach above. Detailed write-up: `results/01-jmh-setup/tests.md` §1 (jmh-evaluation.md was merged into tests.md).
- [x] Docs drafted: `results/01-jmh-setup/setup.md`, `tests.md` (results.md is waiting for data)
- [x] Setup WSL2: Ubuntu 24.04.5 on kernel 6.6.87.2-microsoft-standard-WSL2, cgroup v2 (cpuset/cpu/memory). Linux user `al`; root is available via `wsl -d Ubuntu-24.04 -u root`, so no password is needed.
  - `C:\Users\Al\.wslconfig`: `processors=16`, `memory=16GB`, `swap=0`. Verified after `wsl --shutdown`: 16 vCPUs, 15.6 GiB, no swap.
  - Host CPU: AMD Ryzen 9 9950X (16 identical Zen 5 cores, SMT, 2 CCDs × 32 MB L3).
  - Caveat for setup.md: WSL vCPUs float across host threads and CCDs; the guest topology is synthetic. Pinning inside WSL isolates app/k6/collector from each other but doesn't fix physical placement. Keep the host quiet during runs.
  - NAT networking had no internet (all host traffic goes via AmneziaVPN) → switched to `networkingMode=mirrored`, `dnsTunneling=true`.
- [x] Setup toolchain (`scripts/00-install-toolchain.sh`): OpenJDK 25.0.4.1, Maven 3.8.7, k6 v2.3.0, otelcol 0.162.0 (core; the packaged service is disabled), OTel javaagent 2.31.1 in `/opt/perf/agents`.
- [x] perf-bench skill: `.claude/skills/perf-bench/SKILL.md`
- [x] Setup application under test: spring-petclinic @ `500158f` (Spring Boot 4.1.0), built with JDK 25, at `/opt/perf/spring-petclinic`. Smoke test passed for baseline and agent; spans reach the collector.
- [x] Setup JFR and the metrics collection: `scripts/run-one.sh`, run as systemd transient units `bench-app`/`bench-col`/`bench-k6` pinned to vCPUs 0-3 / 4-5 / 6-11. Collected per run: `samples.csv` (1 Hz cgroup CPU and memory, RSS, k6/collector CPU), `gc.log` (GC and safepoints), k6 summary, startup facts, `app.jfr` (`settings=profile`) for the JFR variants.
- [x] Debug calibration (60 s + 60 s, closed loop): baseline max ≈ **2,500 req/s** (reached at 8 VUs, then flat while p99 grows). App uses 3.3 of its 4 vCPUs at saturation. Levels: 625 / 1,250 / 1,875 req/s.
- [x] Debug matrix #1 (fat jar, JFR `profile`): pipeline validated. JFR variants **collapsed at 1,875 req/s**. Cause: the global lock `UrlJarFiles$Cache` in Spring Boot's nested-jar loader, hit by every Thymeleaf link, amplified by JFR `profile` lock events (tests.md §8). Data in `raw/debug-fatjar-profile/`.
  - Decisions (user, 2026-09-30): run the app from the **extracted jar** (`scripts/01-build-app.sh`), and use **JFR `settings=default`**.
  - `jfr-analysis.md` used a different app, so it is not a comparison baseline; the docs were corrected.
  - Added `scripts/progress.sh` for live progress: `wsl -d Ubuntu-24.04 -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/01-jmh-setup/scripts/progress.sh`
- [ ] Debug #2: recalibration + matrix (extracted jar, JFR default) ← running
- [ ] Final run (15 + 15 min × 12)
- [ ] Generate report
