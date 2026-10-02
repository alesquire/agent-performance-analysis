# Tests performed (.NET)

**Goal:** quantify how much **CPU, RAM and latency** the **OpenTelemetry .NET automatic instrumentation** adds to an ASP.NET Core application, measured the same way as the Java agent in [task 01](../01-java-agent/tests.md).
- Environment: [setup.md](setup.md).
- Results: [results.md](results.md).
- Running log of decisions and findings: [`plan/02-dontet/status.md`](../../plan/02-dontet/status.md).

**Status (2026-10-02 07:20): complete.**
- Environment ready; app ported; pipeline validated (debug run #1).
- Calibration and pre-qualification done (§5, §8.1).
- Final and supplementary campaigns done; results in [results.md](results.md).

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

[`scripts/calibrate.sh`](scripts/calibrate.sh) finds the baseline's maximum throughput with a closed loop: a fresh process per step, 120 s warmup and 60 s measure.

**Calibration #1, SQLite shared-cache in-memory DB: the app is serialized** (§9 D5):

| VUs | req/s | p50, ms | p99, ms | App CPU, cores of 4 |
|---|---|---|---|---|
| 4 | 1,529 | 1.70 | 7.77 | 2.60 |
| 8 | 1,552 | 4.11 | 14.00 | 2.69 |
| 16 | 1,578 | 9.24 | 21.32 | 2.68 |
| 32 | 1,586 | 18.95 | 37.03 | 2.67 |
| 64 | 1,599 | 38.75 | 66.57 | 2.65 |

Throughput stays flat while latency grows linearly with the number of VUs, and 1.3 of the 4 cores stay idle: the signature of a single global lock.

**Calibration #2, final configuration (SQLite WAL file on tmpfs, private cache):**

| VUs | req/s | p50, ms | p99, ms | App CPU, cores of 4 | k6 CPU, cores |
|---|---|---|---|---|---|
| 4 | 4,106 | 0.68 | 2.63 | 3.11 | 0.87 |
| 16 | 5,634 | 2.60 | 6.53 | 3.67 | 0.87 |
| 64 | **6,030** | 10.20 | 18.06 | 3.75 | 0.63 |

The app is now CPU-bound (3.75 of 4 cores at the peak), and k6 needs under 1 of its 6 cores. The CPU per request at saturation is ~0.62 ms, vs ~0.39 ms for the Java app; the absolute numbers are not comparable (§3).

**Test levels: 20 / 40 / 60% of ~6,000 = 1,200 / 2,400 / 3,600 req/s.** This follows the Java decision: at 75% the heaviest Java variant saturated, and its latency then measured queueing rather than overhead. Expected at 60%: baseline ≈ 2.2 cores, agent ≈ 2.5 cores, i.e. ≈ 65% of the 4-core capacity.

## 6. Test campaigns

| Campaign | Warmup | Measure | Runs | Purpose | Status |
|---|---|---|---|---|---|
| Smoke test | — | — | 2 | App and agent start, all endpoints 200, spans arrive | ✅ (setup.md §4) |
| Debug #1 | 60 s | 60 s | 2 (baseline, agent at 500 req/s) | Validate the pipeline | ✅ §9 |
| Calibration #1 / #2 | 120 s | 60 s | 5 + 3 | Maximum throughput; #1 found the DB lock (§9 D5) | ✅ max ≈ 6,000 req/s |
| Pre-qualification P1, P2, P3, P5, P6 | 15 min | 5 min | 5 at 3,600 req/s (`scripts/prequal.sh`) | Burn-in time, GC mode, thread pool, counters overhead, dropped spans | ✅ §8.1 |
| **Final** (DATAS off) | 10 min (ramp ≤ 2 min) | 15 min (60 s latency windows) | 8: 2 variants × (60% ×2, 40%, 20%), as in the final Java campaign | **Reported results** | ✅ 02:08–05:30, all 8 flat ([results.md](results.md)) |
| Supplementary: DATAS on (runtime default) | 10 min | 15 min | 4: 2 variants × (60%, 20%) | Agent overhead under the default GC configuration | ✅ 05:30–07:11, all 4 flat ([results.md §9.1](results.md#91-the-default-gc-configuration-datas-on)) |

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
| **P1** | How long is burn-in? | C2 JIT settles within ~60 s; 15 min warmup chosen | **Tiered compilation** (tier 0 → tier 1), **Dynamic PGO** (instrumented tier, then re-JIT), OSR. Debug #1: still **5,827 methods** JIT-compiled during the 2nd minute | One long run per variant (e.g. 10 + 5 min at 60%); `timeline.py` JIT panel and `jit_methods_measure`. Warmup = time until JIT activity ≈ 0 and CPU stable, plus margin | ✅ ~3 min → warmup 10 min (§8.1) |
| **P2** | Does adaptive GC sizing make CPU non-flat, or differ structurally between the variants? | Fixed heap `-Xms=-Xmx` + AlwaysPreTouch | **DATAS** (dynamic adaptation, Server GC default since .NET 9). Debug #1: baseline shrank to ~13 MB committed with ~27 gen0 GCs/s; agent ~26 MB, ~10 GCs/s (§9, D3) | A/B: default vs `DOTNET_GCDynamicAdaptationMode=0` (classic Server GC), both variants at 60%. Compare flatness, GC count/pause, CPU per request, RSS. realistic default vs fixed-budget comparability | ✅ confound → DATAS off primary, DATAS on supplementary (§8.1) |
| **P3** | Does the thread pool ratchet like Tomcat's? | C4 Tomcat pool grew during the window → CPU drift; fixed at 200 | **Hill-climbing** thread injection (adds and retires worker threads). Kestrel is async, so a request holds a thread only while it is running | Long run: `tp_workers_end`, process threads over time (`samples.csv`), CPU trend; if it drifts, A/B with a fixed minimum | ✅ no ratchet (§8.1) |
| P4 | Is the environment still flat? | A1 clock, N1–N4 networking, E2 power plan | Same VM, same fixes | `vm-verify.sh` before every session; `clock_skew_ppm`, steal and host clock per run | ✅ (debug #1: skew 0, steal 0%, host clock 121–122%) |
| P5 | Does `dotnet-counters` cost CPU? | `jstat` reads shared memory (no attach) | EventPipe session in the app, 5 s refresh | Baseline at 60% with `COUNTERS=0` vs `1` | ✅ +0.07%, noise (§8.1) |
| P6 | Are spans dropped at high load? | Default BSP dropped spans above ~12,300 spans/s | .NET SDK BatchActivityExportProcessor, same `OTEL_BSP_*` variables | Spans per request at 60%; compare the collector count with requests × spans per request | ✅ 13.66 spans/req, none dropped (§8.1) |

### 8.1 Pre-qualification results (2026-10-02, 00:25–02:06)

Five runs at **3,600 req/s (60%)**, 15 min warmup + 5 min measure, with the tmpfs DB ([`scripts/prequal.sh`](scripts/prequal.sh); data in [`raw/prequal/`](raw/prequal/)).
- **All five runs are flat**: 100% of 10 s buckets within ±10%, CPU SD 0.7–0.9%, trend ≤ 1.4%.
- 0 failed requests, ≤ 2 requests not delivered, clock skew 0, steal 0%, host clock 123% of base.

| | P1 default (DATAS on) | | P2 DATAS off | | P5 counters off |
|---|---|---|---|---|---|
| | baseline | agent | baseline | agent | baseline |
| App CPU, cores | 2.774 | 3.021 (**+8.9%**) | 2.682 | 2.976 (**+11.0%**) | 2.772 |
| Latency p50 / p99, ms | 0.97 / 4.03 | 1.17 / 5.92 | 0.76 / 4.08 | 1.09 / 6.29 | 0.93 / 3.81 |
| RSS, MB | 165 | 264 (**+99**) | 263 | 308 (**+45**) | 162 |
| GC committed, MB | 21 | 75 | 117 | 113 | — |
| GC collections in 5 min (gen2) | **25,024** (0) | 6,365 (165) | 3,312 (0) | 3,602 (2) | — |
| GC pause total in 5 min, s | **17.6** (5.9% of the time) | 12.7 | 6.6 | 8.4 | — |
| Methods JIT-compiled in the 5 min window | **91,271** | 13,550 | 19 | 1,182 | — |

**P1, burn-in: ~3 minutes.**
- With DATAS off, JIT activity drops from 4,860 methods in the first minute to 4–130 per minute by minute 3. App CPU is flat from minute 2 (2.66–2.70 cores in every later minute).
- The agent run shows small periodic re-JIT blips (300–600 methods every few minutes, < 0.01 s of compile time per second), but no trend.
- **Final warmup: 10 min** (> 3× the measured burn-in), measure 15 min as in the Java study.

**P2, DATAS: confirmed confound, turned off for the primary campaign.**
- With the default dynamic sizing, the baseline runs on a ~21 MB heap with **83 gen0 GCs per second**, is paused **5.9%** of the time, and keeps **re-JIT-compiling ~300 methods per second for the whole run**. The JIT panel in [`raw/prequal/p1-default/timeline.png`](raw/prequal/p1-default/timeline.png) shows a steady ~0.035 s of compile time per second.
- Most likely, a cache of generated code (dynamic methods) that is held weakly is cleared by the incessant collections and rebuilt. It is not further diagnosed.
- The agent's extra allocations make DATAS settle at a 3.5× larger heap, so the agent run does *less* GC and re-JIT work than its baseline.
- With DATAS on, "agent minus baseline" therefore mixes the agent's cost with different GC sizing decisions: it understates the CPU and latency overhead (+8.9% vs +11.0% CPU, +20% vs +44% p50) and overstates the memory overhead (+99 vs +45 MB RSS).
- With DATAS off (`DOTNET_GCDynamicAdaptationMode=0`), both variants get the same GC budgets: 3,312 vs 3,602 collections, 117 vs 113 MB committed.
- **Decision (made autonomously; the user delegated the overnight run):**
  - primary campaign with **DATAS off**, the counterpart of Java's fixed `-Xms=-Xmx` heap;
  - supplementary campaign with the **runtime default (DATAS on)** at 60% and 20%, because that is what a default .NET 9+/10 deployment runs.
  - Both are reported.

**P3, thread pool: no ratchet.** Process threads stay constant through the whole run (25–35 depending on the variant), with 5–6 thread-pool workers. Kestrel's async request handling doesn't hold threads, so hill-climbing has nothing to grow. No fixed pool is needed.

**P5, dotnet-counters overhead: none measurable.** Baseline CPU is 2.772 cores without counters vs 2.774 with them (+0.07%, within the 0.7% SD); RSS is +3 MB. The counters stay on in every run.

**P6, dropped spans: none.** Both agent runs exported **13.66 spans per request** (56.34 M and 56.36 M spans for 4.13 M requests; 13.657 vs 13.660), which is ~49,000 spans/s at 60%. The identical ratio means no drops. That is twice Java's ~6 spans per request: every lazy-loaded EF Core query is its own DB span.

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

**D5: SQLite shared-cache mode serialized the app. It is the .NET counterpart of the Spring Boot jar lock.**
- **Symptom (calibration #1):** throughput fixed at ~1,550 req/s from 4 to 64 VUs. Latency grew in proportion to concurrency, and only ~2.65 of 4 cores were used.
- **What it was not:**
  - managed locks: `dotnet.monitor.lock_contentions` ≈ 0.2/s;
  - GC: pauses ≈ 2% of the time.
  
  So the serialization was native.
- **Cause:** with `Mode=Memory;Cache=Shared`, every connection attaches to the same shared B-tree, and SQLite serializes all access to it with one mutex. Each request ran several queries, so they queued on that mutex.
- **Fix:** the same SQLite engine with a private-cache WAL database on tmpfs (`/dev/shm`). The data is still in RAM; each connection has its own page cache, and readers don't block each other.
- **Result:** 4,106 req/s at 4 VUs (×2.7), 6,030 at 64 VUs, CPU-bound.
- **Why it matters:** like the jar lock in Java, a global lock in the app would have turned the agent's overhead into a queueing effect on the lock rather than a CPU cost.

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
