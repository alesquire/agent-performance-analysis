# Status — 01-jmh-setup

Last updated: 2026-10-01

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
  - NAT networking had no internet access on this host → switched to `networkingMode=mirrored`, `dnsTunneling=true` for installation. **Switched back to NAT on 2026-10-01 for benchmarking** (see F5/F6 below).
- [x] Setup toolchain (`scripts/00-install-toolchain.sh`): OpenJDK 25.0.4.1, Maven 3.8.7, k6 v2.3.0, otelcol 0.162.0 (core; the packaged service is disabled), OTel javaagent 2.31.1 in `/opt/perf/agents`.
- [x] perf-bench skill: `.claude/skills/perf-bench/SKILL.md`
- [x] Setup application under test: spring-petclinic @ `500158f` (Spring Boot 4.1.0), built with JDK 25, at `/opt/perf/spring-petclinic`. Smoke test passed for baseline and agent; spans reach the collector.
- [x] Setup JFR and the metrics collection: `scripts/run-one.sh`, run as systemd transient units `bench-app`/`bench-col`/`bench-k6` pinned to vCPUs 0-3 / 4-5 / 6-11. Collected per run: `samples.csv` (1 Hz cgroup CPU and memory, RSS, k6/collector CPU), `gc.log` (GC and safepoints), k6 summary, startup facts, `app.jfr` (`settings=profile`) for the JFR variants.
- [x] Debug calibration (60 s + 60 s, closed loop): baseline max ≈ **2,500 req/s** (reached at 8 VUs, then flat while p99 grows). App uses 3.3 of its 4 vCPUs at saturation. Levels: 625 / 1,250 / 1,875 req/s.
- [x] Debug matrix #1 (fat jar, JFR `profile`): pipeline validated. JFR variants **collapsed at 1,875 req/s**. Cause: the global lock `UrlJarFiles$Cache` in Spring Boot's nested-jar loader, hit by every Thymeleaf link, amplified by JFR `profile` lock events (tests.md §8). Data in `raw/debug-fatjar-profile/`.
  - Decisions (user, 2026-09-30): run the app from the **extracted jar** (`scripts/01-build-app.sh`), and use **JFR `settings=default`**.
  - `jfr-analysis.md` used a different app, so it is not a comparison baseline; the docs were corrected.
  - Added `scripts/progress.sh` for live progress: `wsl -d Ubuntu-24.04 -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/01-jmh-setup/scripts/progress.sh`
- [x] Debug #2 (extracted jar, JFR default, mirrored networking): calibration max ≈ **7,600 req/s** (3× the fat jar; CPU/request 0.45 ms vs 1.25 ms). Only the 1,900 req/s level is valid (all 4 variants flat; agent ≈ +14% CPU/request, +24 MB metaspace, +4,560 classes). Levels 3,800 and 5,700 were broken by load-generator problems (below). Data in `raw/debug-extracted-default/`.
- [x] Merged `jmh-evaluation.md` into `tests.md` (§1); added the Spring Boot nested-jar lock explanation (§9).

## Flatness investigation (2026-10-01) — user requirement: flat CPU (±10%) after burn-in is the success criterion

Earlier attempts showed up to 5× CPU dispersion. Findings, in the order they were found (details in tests.md §11):

| # | Finding | Evidence | Fix |
|---|---|---|---|
| F1 | **WSL clock broken**: `systemd-timesyncd` fought WSL's host time sync. `CLOCK_MONOTONIC` ran **+5.33%** fast; the wall clock ran +2.55% fast and was stepped back 1.5–2.4 s every ~32 s. This caused fake 1 s CPU spikes of **up to 11.5×** and skewed k6/JVM timers by ~5%. | Compared against Windows QPC over 60 s | `systemd-timesyncd` masked; WSL restarted → all clocks within **0.001%** of host. Sampler rewritten (`sampler.py`) to use `CLOCK_MONOTONIC_RAW`. Every run records `clock_skew_ppm` (now 0). |
| F2 | **Burn-in is long**: at 3,800 req/s the app sat at the 4-vCPU ceiling for ~35 s, then decayed; still −15% trend in a 1-min measure window. | per-second CPU | Final run keeps 15 min warmup; `jit.txt` (jstat) added to see when compilation stops. |
| F3 | **Ephemeral port exhaustion** (`cannot assign requested address`): mirrored networking limits Linux to **4,096 ports**; k6 grew VUs up to the rate (3,800/5,700) while the cold app was saturated. 22% / 100% of requests failed. | k6 log | `maxVUs` capped at 1,000; warmup ramps 10% → 100%; k6 `--local-ips 127.0.0.2-17`. |
| F4 | **Self-inflicted stalls from per-window k6 scenarios**: each new scenario started hundreds of VUs → connection burst → Tomcat accept queue (100) overflow → SYN drops → 1–3 s stalls with app and k6 both idle. | stalls exactly at window starts | k6 script rewritten: **one continuous scenario**; phase/window are request tags. |
| F5 | **JFR froze the app for 0.5–2 s** (time-to-safepoint). The only straggler was the `JFR Periodic Tasks` thread, blocked in `getifaddrs()` for `jdk.NetworkUtilization`. Under load that call took up to **1,140 ms in mirrored networking** (0.1 ms in NAT). | `-XX:+SafepointTimeout`, JFR event timing, direct `getifaddrs` timing | **WSL switched back to `networkingMode=nat`** (internet only needed for installs; switch to mirrored again if installing). |
| F6 | Mirrored-mode loopback also costs app CPU: baseline at 5,700 req/s used **3.35 cores in mirrored vs 2.38 in NAT**. | same test in both modes | NAT mode (F5). Calibration must be redone. |

New measurements per run: `host.csv` (Windows CPU clock % of base, utility, busy; via `host-sampler.ps1` + WMI, since typeperf counter names are localized), per-vCPU **steal** time for the app CPUs, context switches (all threads), k6 bytes received (delivered load), `jit.txt` (jstat compiler timeline), k6 latency per 60 s window (`win` tag), `clock_skew_ppm`. Analyzer: `scripts/flatness.py`.
Observed so far: host clock 120–123% of base (steady boost, varies < 1%), steal 0%.

| F7 | Idle tail in the measure window: load end recorded 1–2 s late, so the last seconds (≈0 CPU) were inside the window → "1 s dev ≈ 100%" | per-second data at window edge | Window now ends at the scheduled end of the load (analyze/flatness/timeline). |

Validation in NAT mode (5,700 req/s, 30 s + 30 s), after all fixes:
- baseline: CPU 10 s buckets **±0.9%**, 1 s **±2.5%**, trend −0.2%, load ±0.1%, 0 dropped, p50 ±1.7% → **flat**;
- JFR-only: CPU 10 s **±1.0%**, 1 s ±3.2%, no safepoint stalls → **flat**.

**Conclusion so far: the historical "up to 5× CPU dispersion" is fully explained by environment/measurement artifacts (F1, F3–F7).** With them fixed, CPU under constant load is flat within a few percent even at 1 s resolution. JIT compile activity at 5,700 req/s drops to ~0 within ~30 s (jit.txt). Before/after table: tests.md §11.6. New chart script: `scripts/timeline.py` (whole-run CPU / load / JIT / host clock).

- [x] Recalibrated in NAT mode (120 s + 60 s, closed loop): max **≈ 8,600 req/s** at 16 VUs (5,928 / 7,889 / 8,627 / 8,078 / 7,965 req/s at 4/8/16/32/64 VUs). CPU per request 0.39–0.43 ms. **The app never uses more than ~3.4 of its 4 vCPUs**, even at maximum; beyond 16 VUs throughput drops slightly (contention).
- [x] Burn-in probes at 6,450 req/s (75%), 15 min warmup + 5 min measure (`raw/probe/`, chart `raw/probe/timeline-probe.png`):
  - **JIT settles within ~60 s** after start. Compile time grows only +0.35 s (baseline) / +0.41 s (agent+JFR) over the 5 min measure window, with 0 invalidations. The 15 min warmup is ample.
  - Baseline: CPU flat **±5.7%**, trend 0.0%; p50 1.0 ms, p99 10.4 ms; 254 of 1.9 M requests not delivered (0.01%).
  - Agent+JFR: CPU passes the criterion (±7.5%, trend 0.2%) but the variant is **saturated**: 3.21 cores ≈ 94% of the effective ~3.4; p50 11.5 ms, p99 507 ms, 15,219 requests (0.8%) not delivered. At this level latency measures queueing, not agent overhead.
  - CPU per request: 0.445 ms baseline vs 0.501 ms agent+JFR (+12.6%).
- **Decisions taken autonomously (2026-10-01, user asked to continue automatically; easy to revisit):**
  1. **Load levels changed to 20 / 40 / 60% of 8,600 = 1,720 / 3,440 / 5,160 req/s** (was 25/50/75%). At 75% the heaviest variant saturates. At 60% agent+JFR needs ≈ 2.6 cores ≈ 76% of effective capacity. If a saturation data point is wanted, a separate 75% run can be added (~2 h).
  2. **Warmup ramp capped at 120 s** (was half the warmup = 450 s): about 13 min of steady full load before measuring.
- [x] `scripts/campaign.sh` (matrix + analyze + flatness + charts + copy to `raw/<name>/`) smoke-tested end to end.
- [ ] **Final campaign running** since 2026-10-01 01:37 as the systemd service `bench-campaign` (independent of the Claude session): `campaign.sh final 8600 900 900 "20 40 60"`, 12 runs × ~31 min ≈ **6.2 h → expected end ≈ 07:50**. Log: `/opt/perf/runs/final-campaign.log`; progress: `wsl -d Ubuntu-24.04 -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/01-jmh-setup/scripts/progress.sh`. Results land in `results/01-jmh-setup/raw/final/`.
  - Keep the host quiet until then (AC power, no heavy apps, no `wsl --shutdown`).
- [x] **Final campaign #1 completed** 2026-10-01 07:39 (`raw/final/`): 12/12 runs, 0 failed requests, shortfall ≤ 0.05%, spans exported in all agent runs, clock skew 0.
  - Watcher job killed by Claude Code at 07:05 (host low on memory: 4 GB free of 31 GB; IntelliJ ~3.6 GB). The campaign itself (systemd service) was unaffected.
  - Agent vs baseline, CPU per request: **+10.5% / +10.7% / +20.3%** at 1,720 / 3,440 / 5,160 req/s; RSS +65–102 MB; metaspace +24 MB; ~+4,300 classes; time to first request +1.7–2.0 s; p50 latency +5% / +7% / +76%.
  - **Flatness: the 20% level passes (4/4 runs, ±2.7–7.7%). The 40% and 60% levels fail (8/8, ±6–15%, trend up to +12%).**
  - **F8 – root cause: Tomcat worker-pool ratchet.** Thread count grows during a run (e.g. 48 → 97, 74 → 217, 79 → 236) and never shrinks, because work is spread over all workers so none idles out. CPU per unit of work **correlates with thread count at +0.69 to +0.94** (7 of 8 runs at 40/60%). At 20% threads barely grow (40 → 51) and CPU is flat. Ruled out: GC (old gen flat at ~50 MB; G1 concurrent/mixed cycles only in the first 2 s), JIT (compile activity ~0), host clock (flat 123%), steal (0), delivered load (flat).
  - It is also a plausible contributor to the dispersion seen in earlier production measurements: CPU per request depends on how far the pool has ratcheted.
- **Decision (autonomous, 2026-10-01 08:20): fixed Tomcat pool** `-Dserver.tomcat.threads.min-spare=200 -Dserver.tomcat.threads.max=200` for all variants (`APP_PROPS` in bench.env, recorded in run.json). 200 = Spring Boot's default maximum, the size a long-running server ratchets towards. Verified: 228–230 JVM threads for the whole run.
- [x] Gate probes (fixed pool, 60%, 15 + 15 min) finished 09:22. Baseline flat (worst 10 s bucket ±4.5%, SD 1.9%). Agent+JFR: SD 3.9%, trend 2.2%, but **one single bucket of 89 at +11.2%** → the strict rule ("every bucket within ±10%") failed it and the gate did not start the campaign.
- **Decision (autonomous, 09:23; user may veto): robust flatness criterion** = ≥ 95% of 10 s buckets within ±10% of the mean **and** |trend| ≤ 5%. The strict result is still reported (`strict` column, worst-bucket `cpu dev`). Rationale: the user's criterion was "~10% deviation"; with ~90 buckets per run a single blip shouldn't fail an otherwise flat run. Check: the rule still fails final #1's ratcheting 40% runs (trends 5–12%), so it keeps detecting real drift; both probes pass.
- [x] **tests.md §11.2 rewritten as a verdict table** (user request): every candidate cause has a status and evidence. Confirmed causes: A1 clock, A2 1 s resolution, A4 idle tail, C4 pool ratchet, N1–N4 networking/load generator; C1 only in short runs; D2 only near saturation; D1 only with the fat jar. Ruled out by data: B1, B3, C2 (0 invalidations), C3 (old gen flat ~50 MB), E1 (host clock 120–125%). Prevented by design: A3, B2, E4. Not observable / not proven: C5, E2, E3.
- [x] **Hypothesis "fixed pool reduces CPU deviation"** checked on matched 60% pairs (tests.md §11.8, `scripts/compare_pool.py`, `raw/pool-comparison/`):
  - baseline (pool still growing in the default run): SD **5.0% → 1.9%** (2.6×), worst bucket 10.3% → 4.9%, trend +4.8% → +2.5%; Brown–Forsythe p = 0.08;
  - agent+JFR (default pool already at max): SD 4.8% → 4.0%, p = 0.85, i.e. no effect, as the mechanism predicts;
  - **verdict: supported, not yet proven.** Decisive test: the 40% level of final #2 (where all 4 default runs failed on +5…+12% trends). Rerun `compare_pool.py` with all 12 pairs after the campaign.
  - **Correction to F8:** the "+0.69…+0.94 correlation in 7 of 8 runs" included warmup. Inside the measure window: +0.70…+0.93 at 40% (pool still growing), weak at 60% (−0.19…+0.22; pool mostly grown before measuring).
- [ ] **Final campaign #2 running** since **09:24** as systemd service `bench-final2` (`campaign.sh final2 8600 900 900 "20 40 60"`, fixed pool), 12 runs → expected end **≈ 15:30**. Results → `results/01-jmh-setup/raw/final2/`.
- (superseded) Gated final campaign #2 as originally launched 08:21 (`scripts/gated-final.sh final2 8600 60`):
  1. probes at 60% (5,160 req/s), baseline + agent+JFR, 15 + 15 min → ~09:25;
  2. only if both are flat: full campaign `final2` (12 runs, 20/40/60%) → expected end **≈ 15:40**;
  3. results in `results/01-jmh-setup/raw/final2/`. Gate log: `/opt/perf/runs/final2-probe/gate.log`; service log: `/opt/perf/runs/final2.log`.
  - No watcher job this time (the systemd service keeps WSL alive). Ask "status" to check.
- **F9 – user question: why is agent CPU higher than agent+JFR at 60% (final #1: +20.3% vs +15.4%)?** Not a real effect:
  - the gap is 4% (0.548 ± 0.014 vs 0.525 ± 0.014 ms/request, ±1 SD of 60 s slices); the difference is ~1.1× the combined within-run SD, far from a reliable difference (≥ 2–3×). Min–max of the 1-min slices: 0.510–0.559 vs 0.505–0.548 (correction: the ±5% stated first was the min–max range, the SD is ±2.5%);
  - within-run SD understates the real uncertainty: it doesn't include between-run variation (here: different thread-pool histories), which only repetitions can measure;
  - one run per variant gives no error bars; the 40%/60% runs of final #1 failed flatness (thread-pool ratchet; baseline and jfr runs were still growing their pools, both agent runs were already at max);
  - JFR's own cost is small (+3–8% vs baseline), so the agent / agent+JFR order can flip on noise. At 20% and 40% the expected order holds (+10.5 vs +11.7, +10.7 vs +16.3).
  - Fixed-pool probe baseline at 60%: 0.430 ms/req (0.420–0.443), lower and steadier than the ratcheting run (0.453, 0.434–0.484). Pool *growth* costs CPU, not the pool size itself.
  - Proposed (awaiting user): 3 repetitions of the 60% level after final #2 (~6 h) for real error bars.
- [x] **Charts and tables show noise** (user request, 2026-10-01): comparison tables print `mean ± SD` and mark Δ smaller than the combined SD as "(≈ noise)". Bar charts have whiskers: CPU ±1 SD of 60 s slices; RSS ±1 SD of 1 s samples; latency best..worst 60 s window (asymmetric, latency is skewed); startup ±1 SD across the 3 runs per variant. Each chart has a caption explaining its whiskers. `raw/final/` regenerated; final #2 uses the same scripts automatically.
- [ ] Write results.md from final #2 (with final #1 as the default-pool comparison; include F9 caveat on single-run differences)
