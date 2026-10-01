# Results: OpenTelemetry Java agent overhead on Spring PetClinic

> **Status: final.** Headline numbers come from **final campaign #3** (2026-10-01, 16:52–20:54).
> Environment: [setup.md](setup.md). Method, including how every number is measured: [tests.md §0](tests.md#0-how-the-measurement-works-at-a-glance).
> Raw data and charts: [`raw/final3/`](raw/final3/).

## 1. Summary

**Question:** how much CPU, RAM and latency does the OpenTelemetry Java agent (2.31.1, all spans exported) add to a Spring Boot application (Spring PetClinic, JDK 25) at a constant request rate?

| Agent vs. baseline | 20% load (1,720 req/s) | 40% load (3,440 req/s) | 60% load (5,160 req/s)¹ |
|---|---|---|---|
| **CPU per request** | **+0.038 ms (+8.8%)** | **+0.045 ms (+10.7%)** | **+0.043 ms (+9.8%)** |
| **RAM (RSS)** | **+64 MB (+4.6%)** | **+58 MB (+4.1%)** | **+60 MB (+4.3%)** |
| of which metaspace | +24 MB | +24 MB | +24 MB |
| **Latency p50** | +0.023 ms (+4.8%) | +0.033 ms (+7.0%) | +0.121 ms (+22%) |
| **Latency p90** | +0.029 ms (+4.4%) | +0.054 ms (+8.3%) | +0.567 ms (+50%) |
| **Latency p99** | +0.044 ms (+4.4%) | +0.189 ms (+18%) | +1.874 ms (+70%) |

| Agent vs. baseline, startup (pooled over all runs; independent of load level)² | |
|---|---|
| **Time to first request** | **+1.5 s (+41%)**: 3.73 ± 0.81 s → 5.25 ± 0.39 s |
| **CPU used during startup** | **+5.8 s (+60%)**: 9.8 ± 1.4 s → 15.6 ± 1.1 s |

¹ Two runs per variant; values are means, and the between-run spread is given in the sections below.
² Startup happens before any load is applied, so all runs are samples of the same thing: 5 per variant (including the replaced 40% runs, §6).

The 40% level was **re-run** (both variants) after the first 40% runs gave implausible figures: baseline RSS ~30 MB above the other baselines and a low baseline p99. The rerun's steady-state values sit consistently between the 20% and 60% levels. The first 40% runs are kept in [`raw/final3/runs-40pct-misfit/`](raw/final3/runs-40pct-misfit/).

![Agent overhead vs request rate: CPU per request (%), latency p50/p90/p99 (%), memory (MB)](images/06-overhead-vs-rate.png)

**In one sentence:** with every span exported, the agent costs **about 10% more CPU per request** (+0.04–0.05 ms), **about 60 MB of memory**, and **about 1.5 s (+41%) of startup**. Its latency cost is **small (+5%) at low load** but **grows sharply near capacity** (p99 +70% at 60%), because the extra CPU pushes the app closer to saturation, where queueing amplifies every delay.

**Data quality:** all 8 runs passed the flatness criterion (CPU spread 1.3–2.4%, see §8), 0 requests failed, and every span was exported (6.15 spans per request, 0 dropped).

---

## 2. What was measured

| | |
|---|---|
| Application | Spring PetClinic (Spring Boot 4.1.0), extracted-jar layout, H2 in-memory, JDK 25, heap fixed at 1 GB, Tomcat pool fixed at 200 threads |
| Variants | **baseline** (no agent) and **agent** (OpenTelemetry Java agent 2.31.1, all instrumentations on, every request traced, OTLP/HTTP export to a collector that discards spans) |
| Agent exporter settings | `otel.bsp.max.queue.size=65536`, `otel.bsp.max.export.batch.size=4096`, `otel.bsp.schedule.delay=200`. Needed so that **every span is exported**; with the defaults the agent drops spans above ~12,300 spans/s (§7) |
| Load | k6, constant arrival rate (open model), read-only mix of 6 pages; 20 / 40 / 60% of the baseline's maximum throughput (8,600 req/s on 4 vCPUs) |
| Per run | fresh JVM, startup measured, 15 min warmup (discarded), **15 min measure window** |
| Runs | 60% level: 2 runs per variant (interleaved); 40% and 20%: 1 run each; 8 runs in total. The 40% runs were repeated on the same evening (21:23–22:23) after the first ones gave implausible figures |
| Environment | WSL2 (Ubuntu 24.04) on an AMD Ryzen 9 9950X; app pinned to 4 vCPUs; Windows power plan *High performance*; WSL VM restricted to one vCPU per physical core |
| Sources of numbers | CPU: cgroup `cpu.stat`; memory: `/proc`, cgroup, `jcmd`, GC log; latency: k6 (client side, incl. queueing). **JFR is not used** for any number ([tests.md §0](tests.md#0-how-the-measurement-works-at-a-glance)) |

How to read the ± values:
- **At 60%** (2 runs per variant) **± is the between-run standard deviation**, the real run-to-run noise.
- **At 20% and 40%** (one run each) ± is the variation *inside* the run (60 s slices). That is a lower bound for the real uncertainty.

---

## 3. CPU

| | 20% (1,720 req/s) | 40% (3,440 req/s) | 60% (5,160 req/s) |
|---|---|---|---|
| App CPU, baseline | 0.747 cores | 1.441 cores | 2.260 ± 0.049 cores |
| App CPU, agent | 0.813 cores | 1.595 cores | 2.480 ± 0.026 cores |
| **CPU per request, baseline** | 0.4345 ms | 0.4189 ms | 0.438 ± 0.010 ms |
| **CPU per request, agent** | 0.4728 ms | 0.4636 ms | 0.481 ± 0.005 ms |
| **Increase** | **+0.038 ms (+8.8%)** | **+0.045 ms (+10.7%)** | **+0.043 ms (+9.8%)** |
| GC pauses (15 min) | 497 → 535 (+7.6%) | 963 → 1,066 (+10.7%) | 1,458 → 1,610 (+10.4%) |

![CPU per load level](images/02-cpu.png)

- **The agent's cost per request is roughly constant: about 0.04–0.05 ms of CPU per request, or ~10%**, independent of the load level. At 60% the difference (0.043 ms) is about 4× the combined between-run noise, so it is clearly real.
- With about 6 spans per request, that's roughly **7–8 µs of CPU per span**, covering span creation, context propagation, attribute building and OTLP export.
- The agent also allocates more: about **10% more young GCs** at the same load. Total GC pause time grows more (+37% / +70% / +73% at 20 / 40 / 60%) but stays small in absolute terms (≤ 4.5 s per 15 min, i.e. < 0.5% of wall time).
- Capacity: since CPU per request rises ~10%, a CPU-bound service with the agent handles roughly **9% fewer requests per core** at the same utilization.

---

## 4. Memory

| | 20% | 40% | 60% |
|---|---|---|---|
| RSS, baseline → agent | 1,386 → 1,450 MB | 1,391 → 1,448 MB | 1,406 ± 5 → 1,466 ± 3 MB |
| **RSS increase** | **+64 MB** | **+58 MB** | **+60 MB** |
| Metaspace + class space (committed) | +24.0 MB | +24.0 MB | +24.1 MB |
| JIT code cache (used) | +9.6 MB | +9.1 MB | +10.0 MB |
| File-backed pages (mapped jars) | +10 MB | +9 MB | +9–10 MB |
| JVM threads | +5 | +5 | +5 |
| Loaded classes at ready | +4,569 | +4,578 | +4,573 |
| Java heap, live data after GC¹ | +19 MB | +23 MB | +19 MB |

![Memory per load level](images/03-memory.png)

¹ The heap is fixed at 1,024 MB and fully pre-touched (`-Xms = -Xmx`, `AlwaysPreTouch`), so its RSS is the same in both variants. The agent's extra live objects (+19–22 MB, mostly queued and in-flight spans) use part of the existing heap and show up as **more frequent GCs**, not as RSS. A heap sized for the app alone has ~20 MB less headroom with the agent.
Baseline runs differ by up to ~30 MB of RSS from each other (1,386–1,418 MB, including the replaced 40% run), so single-run RSS deltas carry ±15–20 MB of noise. The three levels agree closely (+58 … +64 MB).

**Where the ~60 MB comes from:** metaspace **+24 MB** (the agent's ~4,570 extra classes: ByteBuddy, the SDK, instrumentation helpers) + JIT code cache **+10 MB** + mapped agent jar **+10 MB** + 5 extra threads (stacks, a few MB) + the rest (symbol tables, exporter buffers, native allocations) ≈ 10 MB.

**For container sizing:** plan **≥ 64 MB of extra memory limit** for the agent with these settings, plus ~20 MB of extra heap headroom if the heap is tight.

---

## 5. Latency

| | 20% | 40% | 60% |
|---|---|---|---|
| p50, baseline → agent | 0.479 → 0.502 ms | 0.472 → 0.505 ms | 0.550 ± 0.027 → 0.672 ± 0.023 ms |
| **p50 increase** | +0.023 ms (+4.8%) | +0.033 ms (+7.0%) | **+0.121 ms (+22%)** |
| p90, baseline → agent | 0.654 → 0.683 ms | 0.650 → 0.704 ms | 1.125 ± 0.122 → 1.692 ± 0.074 ms |
| **p90 increase** | +0.029 ms (+4.4%) | +0.054 ms (+8.3%) | **+0.567 ms (+50%)** |
| p99, baseline → agent | 1.005 → 1.049 ms | 1.041 → 1.230 ms | 2.68 ± 0.25 → 4.56 ± 0.23 ms |
| **p99 increase** | +0.044 ms (+4.4%) | +0.189 ms (+18%) | **+1.874 ms (+70%)** |
| Load on effective capacity³ (baseline / agent) | 22% / 24% | 42% / 47% | ~66% / ~73% |

![Latency per load level](images/01-latency.png)

³ CPU used ÷ the ~3.4 cores the app can effectively use on its 4 vCPUs (calibration, [tests.md §5](tests.md#5-load-levels-calibration)).

- **At low load the agent adds only ~0.02–0.04 ms** (+4–5%) at every percentile: the direct cost of creating and exporting spans for each request.
- **Near capacity the latency cost grows non-linearly.** The agent adds ~10% CPU per request, which raises utilization (at 60%: from ~66% to ~73% of effective capacity). Queueing delay grows roughly with utilization / (1 − utilization), so a small CPU increase becomes a large tail-latency increase. This is a property of the system's headroom as much as of the agent ([tests.md §11, F11](tests.md#11-cpu-flatness-what-breaks-it-how-it-is-measured-success-criterion)).
- Latency is measured at the client (k6) with an open-model load, so it includes queueing, as a real user would see it.
- Practical reading: **the agent's latency cost is negligible if the service keeps CPU headroom.** A service already running hot should budget more capacity (~10% more CPU) before adding the agent.

---

## 6. Startup

Startup is measured before any load is applied, so it does not depend on the load level: every run is one sample. Pooled over all campaign #3 runs, including the two replaced 40% runs (5 per variant):

| | baseline | agent | increase |
|---|---|---|---|
| **Time to first successful request** | 3.73 ± 0.81 s (3.06–4.99) | 5.25 ± 0.39 s (4.78–5.66) | **+1.5 s (+41%)** |
| **CPU used until ready** | 9.8 ± 1.4 s (8.7–12.0) | 15.6 ± 1.1 s (14.6–17.0) | **+5.8 s (+60%)** |
| Classes loaded at ready | 17,693 | 22,264 | +4,571 |

± = standard deviation over the 5 runs (min–max in brackets). The baseline's startup varies more between runs (3.1–5.0 s) than the agent's; a single pair of runs can therefore show anything from +0.2 s to +2.1 s, which is why the per-level values are not reported. The chart shows the 4 runs per variant of the final dataset.

![Startup](images/04-startup.png)

- At startup the agent **rewrites bytecode** (ByteBuddy) as classes load and loads ~4,570 classes of its own. That costs **about 1.5 s of wall time and ~6 CPU-seconds** on 4 vCPUs.
- **With a CPU limit this grows:** the extra ~6 CPU-seconds take proportionally longer on a smaller CPU allowance (e.g. ~6 s more at a 1-core limit), so readiness/startup probes need a corresponding margin.
- During the first ~60 s the JIT is still compiling (in both variants). Compilation activity drops to ~0 after about a minute ([tests.md §11.2, C1](tests.md#112-what-can-prevent-cpu-from-being-flat-and-what-actually-did)).

---

## 7. Trace export: the agent's default exporter limit

Campaigns #1 and #2 used the agent's **default** batch-span-processor settings and revealed a limit:

| Default settings (queue 2,048, batch 512, 5 s delay) | 20% | 40% | 60% |
|---|---|---|---|
| Spans produced per request | 6.15 | 6.15 | 6.15 |
| Spans exported per request | 6.15 | 3.70 | 2.42 |
| **Spans dropped** | **0** | **40%** | **61%** |

- With the defaults, the agent's single export thread delivered at most **~12,300 spans/s** (~2,000 req/s at ~6 spans per request) and **silently dropped** the rest, logging ~38,000 "BatchSpanProcessor dropped … spans" warnings per 30-minute run. The collector was not the bottleneck (≤ 0.07 cores).
- With `otel.bsp.max.queue.size=65536`, `otel.bsp.max.export.batch.size=4096`, `otel.bsp.schedule.delay=200`, **0 spans were dropped** at all levels (campaign #3: 6.15 spans per request everywhere, up to 31,000 spans/s).
- Exporting everything costs slightly more CPU than dropping: about +4% CPU per request at 60% in a short test (0.466 → 0.486 ms). Overhead measured with default settings above ~2,000 req/s therefore **understates** the agent's real cost.
- **Practical consequence:** a service handling more than ~2,000 req/s per instance (at ~6 spans per request) with default agent settings **loses traces**. Either raise the batch/queue settings as above, or use sampling.

---

## 8. Stability: CPU over time

Success criterion (agreed): after burn-in, CPU must be flat. At least 95% of the 10 s buckets within ±10% of the window mean, and |trend| ≤ 5% ([tests.md §11.5](tests.md#115-success-criterion)).

| Run | CPU spread (SD, 10 s) | Worst 10 s bucket | Trend over 15 min | Buckets in ±10% | Flat |
|---|---|---|---|---|---|
| 20% baseline | 1.3% | 6.6% | −0.2% | 100% | ✅ |
| 20% agent | 1.4% | 7.4% | 0.0% | 100% | ✅ |
| 40% baseline (rerun) | 3.3% | 9.1% | +2.4% | 100% | ✅ |
| 40% agent (rerun) | 1.6% | 5.5% | +2.4% | 100% | ✅ |
| 60% baseline, run 1 / 2 | 1.8% / 2.1% | 9.5% / 6.3% | +2.4% / +2.9% | 100% / 100% | ✅ ✅ |
| 60% agent, run 1 / 2 | 1.9% / 2.4% | 7.2% / 5.8% | −0.7% / +3.3% | 100% / 100% | ✅ ✅ |

![CPU, load, JIT and host clock over time at 60%](images/timeline-60pct.png)

**All 8 runs are flat** (the strict form, every bucket within ±10%, holds too). Earlier attempts and campaigns showed up to 5–11× dispersion. Getting here required removing a series of environment and measurement artifacts, each one diagnosed and documented in [tests.md §11](tests.md#11-cpu-flatness-what-breaks-it-how-it-is-measured-success-criterion):

| Cause of non-flat CPU | Fix |
|---|---|
| WSL clock fought by NTP (5% slew, 2 s steps) | NTP masked inside WSL |
| WSL mirrored networking (port limit, `getifaddrs` stalls, extra loopback CPU) | NAT networking |
| Load-generator connection bursts | one continuous k6 scenario |
| Tomcat worker pool growing during the run | fixed pool (`min-spare = max = 200`) |
| Windows "Balanced" power plan (core parking; two-level CPU switching) | "High performance" plan; VM limited to one vCPU per physical core |
| Spring Boot fat-jar global lock (`UrlJarFiles$Cache`) | extracted-jar layout |

---

## 9. Earlier campaigns and side findings

These are not part of the headline numbers, but they are measured and relevant.

### 9.1 Cost of JFR (campaign #2, JFR `settings=default`)

JFR was dropped from campaign #3 (agent cost is the research target). Campaign #2 had measured it, with the Tomcat pool fixed but before the power-plan fix:

| vs. baseline | 20% | 40% | 60% |
|---|---|---|---|
| CPU per request, JFR alone | +1.8% | +0.5% | +5.7% |
| RSS, JFR alone | +29 MB | +38 MB | +18 MB |
| RSS, agent + JFR | **+177 MB** | **+218 MB** | **+191 MB** |

- **Always-on JFR (default settings) is cheap in CPU** (≈ 0.5–6%) and costs ~20–40 MB.
- **Agent + JFR is not additive in memory:** +177–218 MB instead of the ~+100 MB the two separate costs would suggest. JFR records the agent's extra classes, methods and deeper stack traces in its buffers and constant pools. **Services that run JFR next to the agent should budget ~200 MB**, not ~60 MB.
- These campaign #2 runs also had the agent dropping spans above 20% load (§7), so the agent part is understated there.

### 9.2 Spring Boot fat-jar lock (debug run #1)

Running PetClinic as an executable fat jar (`java -jar app.jar`) caps throughput at ~2,500 req/s and costs ~60% more CPU per request than the extracted layout (~8,600 req/s). Every Thymeleaf link triggers a classpath lookup through a single global lock in Spring Boot's nested-jar loader. JFR `profile` settings amplified it into a collapse. Details: [tests.md §9](tests.md#9-the-spring-boot-nested-jar-lock-explained).

### 9.3 Tomcat worker-pool ratchet (campaign #1)

With Spring Boot's default pool (min-spare 10, max 200), the worker pool grows during a run and never shrinks; CPU per request rises with it (correlation +0.70…+0.93 at 40%). A fixed pool turned 3 of 4 failing runs flat ([tests.md §11.7–11.8](tests.md#118-verification-does-a-fixed-thread-pool-reduce-cpu-deviation)). In production this means a service's CPU per request depends on how far its thread pool has grown.

---

## 10. Limitations

- **One application, one machine.** PetClinic is a server-rendered app with ~6 spans per request (HTTP server, controller, Hibernate/JDBC, template). Services with more spans per request (outbound HTTP calls, messaging, many DB queries) pay proportionally more. The ~7–8 µs per span figure is the more portable number.
- **No CPU limit.** The app had 4 dedicated vCPUs without a quota. Under a CFS quota (e.g. a 1-core Kubernetes limit) the same extra CPU can cause throttling and much larger latency effects.
- **WSL2 virtualization.** vCPUs are scheduled by Hyper-V; the host was tuned (power plan, affinity) but this is not bare metal. Absolute numbers may differ on other hardware; the agent-vs-baseline differences are the result.
- **Repetitions only at 60%.** At 20% and 40% each variant ran once, and the ± there is within-run variation, a lower bound. The first 40% runs gave an RSS outlier (baseline +30 MB) and were repeated; single runs can be off by that much.
- **All spans sampled and exported.** With sampling (e.g. 10%), export and part of the span-building cost drop; context propagation and instrumentation hooks remain.
- **Memory breakdown without NMT.** Native Memory Tracking was not used (it costs CPU). The ~10 MB "rest" in §4 is not further attributed.

---

## 11. Practical recommendations

1. **Budget about 10% more CPU** per instance for the agent (all requests traced), and keep CPU headroom: near saturation the agent's latency cost multiplies (§5).
2. **Raise the agent's batch export settings** for any instance above ~2,000 req/s: `otel.bsp.max.queue.size=65536`, `otel.bsp.max.export.batch.size=4096`, `otel.bsp.schedule.delay=200`. Otherwise spans are silently dropped (§7). Alternatively, use sampling.
3. **Add ≥ 64 MB to the container memory limit** for the agent, and ~200 MB if JFR runs as well (§4, §9.1).
4. **Give startup probes ~2 s more** (the agent adds ~1.5 s on average, up to ~2 s), and much more under a small CPU limit: the agent adds ~6 CPU-seconds at startup (§6).
5. **Run Spring Boot from the extracted layout** in production (§9.2), and consider a fixed Tomcat pool where predictable CPU per request matters (§9.3).
6. **For benchmarking on Windows/WSL2:** mask NTP inside WSL, use NAT networking, use the High performance power plan, and keep load generators in one continuous scenario (§8).

---

## 12. Data and reproduction

| Campaign | Data | Configuration |
|---|---|---|
| **Final #3 (headline)** | [`raw/final3/`](raw/final3/): `comparison.md`, `flatness.txt`, `summary*.json`, charts, per-run files | baseline + agent, 60/40/20%, fixed pool, tuned exporter, High performance + affinity |
| Final #2 | [`raw/final2/`](raw/final2/) | 4 variants incl. JFR, fixed pool, default exporter, Balanced plan |
| Final #1 | [`raw/final/`](raw/final/) | 4 variants, default pool, default exporter, Balanced plan |
| Diagnostic run | [`raw/diag-60pct/`](raw/diag-60pct/) | agent + JFR, 60%, High performance; per-CPU host data |
| Pool comparison | [`raw/pool-comparison/`](raw/pool-comparison/) | default vs fixed pool, 60% |
| Probes, debug | [`raw/probe/`](raw/probe/), [`raw/debug-*`](raw/) | burn-in probes, debug campaigns |

Reproduce: [setup.md](setup.md) (environment) and [`scripts/campaign.sh`](scripts/campaign.sh). Campaign #3:
`VARIANTS="0 0;1 0" REPS_BY_LEVEL=60=2 DIAG=1 WINDOW=60 campaign.sh final3 8600 900 900 "60 40 20"`.
