# Tests performed (.NET)

**Goal:** quantify how much **CPU, RAM and latency** the **OpenTelemetry .NET automatic instrumentation** adds to an ASP.NET Core application, measured the same way as the Java agent in [task 01](../01-java-agent/tests.md).
- Environment: [setup.md](setup.md).
- Results: [results.md](results.md).
- Running log of decisions and findings: [`plan/02-dontet/status.md`](../../plan/02-dontet/status.md).

**Status (2026-10-01):**
- Environment ready; app ported; pipeline validated (debug run #1).
- **Calibration and pre-qualification in progress.**
- Sections marked *pending* are filled in as the data arrives.

Contents:
0. [How the measurement works (at a glance)](#0-how-the-measurement-works-at-a-glance)
1. [Method](#1-method)
2. [Variants](#2-variants)
3. [Workload](#3-workload)
4. [Run procedure](#4-run-procedure)
5. [Load levels (calibration)](#5-load-levels-calibration)
6. [Test campaigns](#6-test-campaigns)
7. [Analysis](#7-analysis)
8. [Pre-qualification](#8-pre-qualification)
9. [Debug findings](#9-debug-findings)
10. [CPU flatness: success criterion](#10-cpu-flatness-success-criterion)

---

## 0. How the measurement works (at a glance)

**One run** = one variant at one fixed request rate:
1. A fresh collector and a fresh .NET process start.
2. Startup is measured.
3. k6 sends requests at a **constant arrival rate** (open model): a warmup that is discarded, then a **measure window** that is reported. The durations are set in pre-qualification (§8).
4. Samplers record the whole time.

Variants are compared **at the same request rate**, so any difference is the cost of the agent.

**Where every number comes from** (same rulers as Java wherever they exist):

| Reported metric | Source of truth | How |
|---|---|---|
| **CPU** (cores, CPU ms per request) | **cgroup** `cpu.stat usage_usec` of the app unit | Kernel accounting of every thread of the process: request threads, GC, JIT, agent exporter. Sampled every second with a raw-clock timestamp. CPU per request = cores ÷ request rate. |
| **Memory**: RSS, anonymous memory | `/proc/<pid>/status`, cgroup `memory.stat` | Every second during the measure window |
| Memory: GC heap, GC committed | `dotnet-counters` (`dotnet.gc.last_collection.heap.size`, `…memory.committed_size`) | Every 5 s, averaged over the measure window. Counterpart of Java's live heap / metaspace rows. |
| **Latency** p50 / p90 / p99 | **k6, client side** | Per 60 s window and for the whole window; includes queueing |
| Startup | Readiness probe in `run-one.sh` | Time and cgroup CPU until the first HTTP 200; assemblies mapped at that moment |
| Traces written | Collector `otelcol_receiver_accepted_spans` | Proves the agent exported spans |
| GC work, JIT activity, thread pool, locks, host clock | `dotnet-counters`, `/proc`, Windows WMI | Explaining non-flat runs and per-variant differences (§8, §10) |

`dotnet-counters` is the diagnostic channel, as `jstat`/`jcmd` were for Java. CPU and RSS never come from it, so its own cost (if any) is inside both variants equally. That cost is checked in pre-qualification (§8, P5).

---

## 1. Method

The method is the same as for Java: a **macro load test** of the whole application (open-model load, process-level counters), not a microbenchmark. The reasoning in [Java tests.md §1](../01-java-agent/tests.md#1-choosing-the-method-what-jmh-can-and-cannot-give-us) applies unchanged to .NET.

The .NET counterpart of JMH is **BenchmarkDotNet**. It has the same strengths:
- per-call timing, JIT-aware warmup;
- `[MemoryDiagnoser]` allocation per operation;
- EventPipe profilers.

It also has the same blind spots for this question:
- a closed-loop harness hides queueing latency (coordinated omission);
- no process CPU% under a realistic concurrent load;
- no RSS, no startup.

It remains an option for a later per-call deep dive, for example the allocations per request added by the agent's `Activity` objects. It is not used for the headline numbers.

## 2. Variants

| Variant | Agent | Answers |
|---|---|---|
| `baseline` | – | Reference |
| `agent` | ✓ (OTel .NET auto-instrumentation 1.17.0) | **Cost of the agent** |

There are no JFR variants:
- .NET has no JFR. Its closest counterpart, an always-on EventPipe session, is not part of the task.
- The Java study's final campaign also dropped the JFR variants (user decision).

## 3. Workload

[`scripts/petclinic.js`](scripts/petclinic.js) uses the same k6 engine as Java:
- one continuous `ramping-arrival-rate` scenario;
- ramp 10% → 100% of the rate over half the warmup (at most 120 s), then constant;
- `phase` and `win` tags, `maxVUs` 1000, 16 source IPs.

The request mix is read-only (writes would grow the database during a long run). **It has the same weights as the Java page mix**, each mapped to the REST endpoint doing the equivalent database work:

| Weight | Java request | .NET request | Work |
|---|---|---|---|
| 10% | `GET /` | `GET /api/pettypes` | small list, 1 query |
| 10% | `GET /owners/find` | `GET /api/specialties` | small list, 1 query |
| 20% | `GET /owners?lastName=` | `GET /api/owners` | all owners + pets + visits (lazy loading, several queries) |
| 15% | `GET /owners?lastName=Davis` | `GET /api/owners/*/lastname/Davis` | filtered query + pets |
| 30% | `GET /owners/{1..10}` | `GET /api/owners/{1..10}` | owner + pets + pet types + visits |
| 15% | `GET /vets.html` | `GET /api/vets` | vets + specialties (many-to-many) |

**The responses differ in kind:** Java renders HTML pages with Thymeleaf, .NET serializes JSON. Absolute CPU per request and latency are therefore **not comparable across the two studies**. Only the *relative* overhead of each agent on its own app is.

## 4. Run procedure

For every run, [`scripts/run-one.sh`](scripts/run-one.sh) does the following:

1. Starts a fresh collector and a **fresh .NET process**. Nothing is reused between runs.
2. **Startup measurement:** polls `GET /api/pettypes` every 50 ms. At the first `200` it records:
   - the elapsed time;
   - the app cgroup's CPU time and RSS;
   - the number of assemblies mapped (`.dll` in `/proc/<pid>/maps`).
3. Starts `dotnet-counters` (5 s interval) for the rest of the run.
4. **Warmup** at the target rate (discarded), then the **measure window** at the same rate (reported). It is one k6 scenario, so there is no connection burst at the phase change.
5. After the load:
   - collector span count, `smaps_rollup`, thread count, `.NET TP Worker` count;
   - waits for `dotnet-counters` to write its CSV, then stops the app;
   - writes `run.json` with `clock_skew_ppm`.

Validity checks for every run:
- 0 failed requests;
- < 0.5% of requests not delivered;
- spans accepted for agent runs, with dropped spans = 0;
- k6 CPU well below its 6 vCPUs;
- clock skew ≈ 0.

## 5. Load levels (calibration)

*Pending.* [`scripts/calibrate.sh`](scripts/calibrate.sh) finds the baseline's maximum throughput with a closed loop at 4, 8, 16, 32 and 64 VUs: a fresh process per step, 120 s warmup and 60 s measure.

The test levels follow the Java decision: **20 / 40 / 60% of the maximum**. 75% saturated the heaviest Java variant, and its latency then measured queueing, not overhead. The levels are re-checked here: if the agent at 60% exceeds ~80% of the effective capacity, the top level is lowered.

## 6. Test campaigns

| Campaign | Warmup | Measure | Runs | Purpose | Status |
|---|---|---|---|---|---|
| Smoke test | — | — | 2 | App and agent start, all endpoints 200, spans arrive | ✅ (setup.md §4) |
| Debug #1 | 60 s | 60 s | 2 (baseline, agent at 500 req/s) | Validate the pipeline | ✅ §9 |
| Calibration | 120 s | 60 s | 5 | Maximum throughput | 🔄 |
| Pre-qualification P1–P5 | see §8 | | | Burn-in time, GC mode, thread pool, counters overhead | ⏳ |
| **Final** | from P1 | 15 min (60 s latency windows) | 8: 2 variants × (60% ×2, 40%, 20%), as in the final Java campaign | Reported results | ⏳ |

Runs are **interleaved**: at each level the variants run back to back, so slow host drift affects both alike.

## 7. Analysis

[`scripts/analyze.py`](scripts/analyze.py) computes per run, over the measure window only:
- **latency:** p50 / p90 / p99 / max from k6, plus SD and best/worst over the 60 s windows;
- **CPU:** average app cores and **CPU ms per request**, SD over 60 s slices;
- **memory:**
  - RSS (avg, max, SD) and anonymous memory;
  - **GC committed**;
  - **GC heap after the last collection** (all generations: the live-data counterpart of Java's "heap after young GC");
  - assemblies loaded, process threads, thread-pool workers;
- **GC and runtime:** collections (all generations and gen2), pause time, allocation rate, lock contentions per second, **methods JIT-compiled during the measure window** (burn-in check);
- **startup:** time to ready, CPU seconds, assemblies mapped at ready.

Each variant is compared with `baseline` at the same level:
- the absolute Δ comes first for latency, CPU per request and memory;
- "(≈ noise)" marks a Δ smaller than the combined SD.

With repetitions, `aggregate()` reports the **between-run** SD. Charts are drawn by [`plots.py`](scripts/plots.py) (bars with whiskers, overhead-vs-rate lines) and [`timeline.py`](scripts/timeline.py) (CPU, delivered load, JIT time and host clock over the whole run). The noise-display rules are the same as Java's ([Java tests.md §7](../01-java-agent/tests.md#7-analysis)).

## 8. Pre-qualification

The task requires re-running the preliminary tests, because .NET behaves differently. Each Java lesson maps onto a .NET mechanism that has to be checked before the final campaign:

| # | Question | Java lesson | .NET mechanism | Test | Status |
|---|---|---|---|---|---|
| **P1** | How long is burn-in? | C2 JIT settles within ~60 s; 15 min warmup chosen | **Tiered compilation** (tier 0 → tier 1), **Dynamic PGO** (instrumented tier, then re-JIT), OSR. Debug #1: still **5,827 methods** JIT-compiled during the 2nd minute | One long run per variant (e.g. 10 + 5 min at 60%); `timeline.py` JIT panel and `jit_methods_measure`. Warmup = time until JIT activity ≈ 0 and CPU stable, plus margin (≥ the Java 15 min if needed, for comparability) | ⏳ |
| **P2** | Does adaptive GC sizing make CPU non-flat, or differ structurally between the variants? | Fixed heap `-Xms=-Xmx` + AlwaysPreTouch | **DATAS** (dynamic adaptation, Server GC default since .NET 9). Debug #1: baseline shrank to ~13 MB committed with ~27 gen0 GCs/s; agent ~26 MB, ~10 GCs/s (§9, D3) | A/B: default vs `DOTNET_GCDynamicAdaptationMode=0` (classic Server GC), both variants at 60%. Compare flatness, GC count/pause, CPU per request, RSS. **Decision by the user:** realistic default vs fixed-budget comparability | ⏳ |
| **P3** | Does the thread pool ratchet like Tomcat's? | C4 Tomcat pool grew during the window → CPU drift; fixed at 200 | **Hill-climbing** thread injection (adds and retires worker threads). Kestrel is async, so a request holds a thread only while it is running | Long run: `tp_workers_end`, process threads over time (`samples.csv`), CPU trend; if it drifts, A/B with a fixed minimum (`DOTNET_ThreadPool_ForceMinWorkerThreads` / `System.Threading.ThreadPool.MinThreads`) | ⏳ |
| P4 | Is the environment still flat? | A1 clock, N1–N4 networking, E2 power plan | Same VM, same fixes | `vm-verify.sh` before every session; `clock_skew_ppm`, steal and host clock per run | ✅ (debug #1: skew 0, steal 0%, host clock 121–122%) |
| P5 | Does `dotnet-counters` cost CPU? | `jstat` reads shared memory (no attach) | EventPipe session in the app, 5 s refresh | Baseline at 60% with `COUNTERS=0` vs `1` | ⏳ |
| P6 | Are spans dropped at high load? | Default BSP dropped spans above ~12,300 spans/s | .NET SDK BatchActivityExportProcessor, same `OTEL_BSP_*` variables | Spans per request at 60%; compare the collector count with requests × spans per request | ⏳ |

## 9. Debug findings

**D1: the upstream sample did not compile, and one endpoint was not implemented.** Both were fixed in the port ([setup.md §4](setup.md#4-application-under-test)).

**D2: debug run #1** (2026-10-01; 500 req/s; 1 min warmup + 1 min measure; raw data in `/opt/perf/runs/debug-1`):
- The pipeline works end to end:
  - 0 failed and 0 dropped requests;
  - spans exported (agent run);
  - **both runs flat**: 100% of 10 s buckets within ±10%, CPU SD 0.7–1.0%, trend < 1%;
  - clock skew 0, steal 0%.
- First indications, from a run far too short to report: CPU per request +12%, latency p50/p90/p99 +11–13%, RSS +58 MB, startup +99% (0.97 → 1.94 s).

**D3: DATAS sizes the GC heap per variant.**
- Baseline: GC committed starts at 38 MB and shrinks to ~13 MB within 5 s. From then on gen0 collections run at ~27/s (1,660 in the minute, 1.08 s total pause).
- Agent: allocates ~11% more per second, settles at ~26 MB committed, ~10 collections/s (746, 0.85 s).
- So the baseline does *more* GC work than the agent run. That would understate the agent's CPU cost, and it is a configuration effect, not an agent property. See P2.

**D4: runtime counters.**
- `dotnet-counters` writes its CSV only on a clean exit, so `run-one.sh` uses `--duration`.
- The thread-pool size counter is an UpDownCounter, reported as a per-interval change, so it was always 0. The size is counted from `/proc` instead (`tp_workers_end`).

## 10. CPU flatness: success criterion

The criterion is the same as in the Java study ([Java tests.md §11.5](../01-java-agent/tests.md#115-success-criterion)), computed by the unchanged [`scripts/flatness.py`](scripts/flatness.py):

| Check | Rule | Role |
|---|---|---|
| **CPU flat** | ≥ 95% of the 10 s buckets of app CPU within **±10%** of the window mean, **and** linear trend within **±5%**. The strict form (every bucket) is reported alongside. | **Primary success criterion** |
| Load flat | Delivered bytes per 10 s within ±2%; < 0.5% of requests not delivered | Prerequisite |
| Latency flat | Per-window p50 within ±10% of the mean; p99 reported | Secondary |
| Burn-in over | JIT activity during the measure window ≈ 0 (`jit_methods_measure`, JIT panel) | Explains a failing trend (replaces Java's `jit.txt` check) |
| Clock healthy | \|`clock_skew_ppm`\| < 100 | Validity |

The candidate causes of non-flat CPU were catalogued and verified for Java in [Java tests.md §11.2](../01-java-agent/tests.md#112-what-can-prevent-cpu-from-being-flat-and-what-actually-did).
- The environment-level causes are already fixed here: clock (A1), networking (N1–N4), power plan (E2).
- The runtime-level causes have .NET-specific counterparts, which are tested in §8: burn-in (C1 → P1), GC (C3 → P2), pool growth (C4 → P3).
