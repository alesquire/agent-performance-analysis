# Results: OpenTelemetry .NET automatic instrumentation overhead on PetClinic (.NET 10)

> **Status: final.** Headline numbers from the primary campaign `final` (2026-10-02, 02:08–05:30, DATAS off); the runtime-default GC configuration from the supplementary campaign `datas-on` (05:30–07:11, §9.1).
> Environment: [setup.md](setup.md). Method, including how every number is measured: [tests.md §0](tests.md#0-how-the-measurement-works-at-a-glance).
> Raw data and charts: [`raw/final/`](raw/final/). Java counterpart: [../01-java-agent/results.md](../01-java-agent/results.md).

## 1. Summary

**Question:** how much CPU, RAM and latency does the OpenTelemetry .NET automatic instrumentation add to an ASP.NET Core application at a constant request rate? The setup:
- agent 1.17.0, all spans exported;
- application: the PetClinic REST API on .NET 10, EF Core + SQLite.

| Agent vs. baseline | 20% load (1,200 req/s) | 40% load (2,400 req/s) | 60% load (3,600 req/s)¹ |
|---|---|---|---|
| **CPU per request** | **+0.120 ms (+15.1%)** | **+0.099 ms (+12.7%)** | **+0.090 ms (+12.2%)** |
| **RAM (RSS)** | **+59 MB (+23%)** | **+46 MB (+17%)** | **+42 MB (+16%)** |
| **Latency p50** | +0.074 ms (+11%) | +0.077 ms (+12%) | +0.359 ms (+49%) |
| **Latency p90** | +0.242 ms (+20%) | +0.270 ms (+21%) | +1.045 ms (+63%) |
| **Latency p99** | +0.507 ms (+27%) | +1.499 ms (+54%) | +2.551 ms (+61%) |

| Agent vs. baseline, startup (pooled over all runs; independent of load level)² | |
|---|---|
| **Time to first request** | **+0.91 s (+92%)**: 0.99 ± 0.02 s → 1.90 ± 0.04 s |
| **CPU used during startup** | **+1.04 s (+114%)**: 0.91 ± 0.02 s → 1.95 ± 0.03 s |

¹ Two runs per variant. The values are means, and the between-run spread is given in the sections below.
² Startup happens before any load is applied, so every run is a sample of the same thing: 4 per variant.

![Agent overhead vs request rate: CPU per request (%), latency p50/p90/p99 (%), memory (MB)](images/06-overhead-vs-rate.png)

**In one sentence:** with every span exported, the .NET agent costs:
- **about 12–15% more CPU per request** (+0.09–0.12 ms, i.e. **~7–9 µs per span** at 13.7 spans per request);
- **about 40–60 MB of memory**;
- **about 0.9 s of startup**, which **doubles** the startup of this fast-starting app.

Its latency cost is **+11–27% at low load** and grows to **+50–60% at 60% load**, where the extra CPU pushes the app closer to saturation.

**Compared with the Java agent** ([task 01](../01-java-agent/results.md), same machine, VM, load levels relative to each app's maximum, and method):

| Agent vs. baseline | Java agent 2.31.1 on Spring PetClinic | .NET agent 1.17.0 on PetClinic REST (DATAS off) | .NET, default GC (DATAS on) |
|---|---|---|---|
| Spans per request | 6.15 | 13.66 | 13.66 |
| CPU per request | +8.8 … +10.7% (+0.04–0.05 ms) | +12.2 … +15.1% (+0.09–0.12 ms) | +10.1 … +10.6% (+0.08–0.09 ms) |
| **CPU per span** | **~7–8 µs** | **~7–9 µs** | ~6–7 µs |
| RSS | +58 … +64 MB | +42 … +59 MB | +72 … +99 MB |
| Latency p50, low → 60% load | +5% → +22% | +11% → +49% | +11% → +32% |
| Latency p99, low → 60% load | +4% → +70% | +27% → +61% | +32% → +64% |
| Startup, time / CPU | +1.5 s (+41%) / +5.8 CPU-s | +0.9 s (+92%) / +1.0 CPU-s | +0.9 s / +1.0 CPU-s |

- **Per span, the two agents cost about the same CPU (~7–9 µs).** The .NET agent costs more per request here because this app produces more than twice as many spans per request (every lazy-loaded EF Core query is traced).
- **Memory:** both add roughly 40–65 MB with fixed GC budgets.
- **Startup:** the .NET agent's startup cost is much smaller in absolute terms (no bytecode rewriting of thousands of classes), but it doubles the startup of a fast-starting .NET app.
- **Latency:** both behave the same way. The overhead is moderate with headroom and multiplies near saturation.
- **Caveat:** the applications differ (HTML vs JSON, Hibernate/H2 vs EF Core/SQLite), so absolute numbers are not comparable. The relative overheads and the per-span cost are.

**Data quality:**
- All 8 runs passed the flatness criterion, including the strict form: CPU SD 0.7–1.2%, every 10 s bucket within ±10% (§8).
- 0 requests failed, and at most 0.002% were not delivered.
- Every span was exported: 13.66 spans per request at every level, 0 dropped.

**GC configuration:** the runtime's dynamic GC heap sizing (DATAS) was turned off for these numbers, the counterpart of the Java study's fixed heap. Under the .NET default (DATAS on), the same comparison gives **+10–11% CPU per request and +72–99 MB RSS** (§9.1). There the GC sizes the heap differently for the two variants, which makes the baseline costlier and the agent's heap larger.

---

## 2. What was measured

| | |
|---|---|
| Application | PetClinic REST API (IntentArchitect sample, ported to .NET 10): ASP.NET Core MVC controllers, AutoMapper, EF Core 10 with lazy loading, SQLite WAL database on tmpfs (in RAM). Server GC, heap limit 1 GiB, **DATAS off**. Framework-dependent JIT build. |
| Variants | **baseline** (no agent) and **agent** (OpenTelemetry .NET automatic instrumentation 1.17.0: CLR profiler + startup hook, all default instrumentations, every request traced, OTLP/HTTP export to a collector that discards spans) |
| Agent exporter settings | `OTEL_BSP_MAX_QUEUE_SIZE=65536`, `OTEL_BSP_MAX_EXPORT_BATCH_SIZE=4096`, `OTEL_BSP_SCHEDULE_DELAY=200`, as in the Java study (~49,000 spans/s at 60%, none dropped, §7) |
| Load | k6, constant arrival rate (open model), read-only mix of 6 REST endpoints with the same weights as the Java page mix. 20 / 40 / 60% of the baseline's maximum throughput (~6,000 req/s on 4 vCPUs). |
| Per run | Fresh process, startup measured, **10 min warmup** (burn-in measured at ~3 min, [tests.md §8.1](tests.md#81-pre-qualification-results-2026-10-02-0025-0206)), **15 min measure window** |
| Runs | 60%: 2 runs per variant (interleaved); 40% and 20%: 1 run each; 8 runs in total |
| Environment | WSL2 (Ubuntu 24.04, distro `Ubuntu-24.04-dotnet`) on an AMD Ryzen 9 9950X; app pinned to 4 vCPUs; Windows power plan *High performance*; WSL VM restricted to one vCPU per physical core. Same as the Java study. |
| Sources of numbers | CPU: cgroup `cpu.stat`; memory: `/proc`, cgroup, `dotnet-counters`; latency: k6 (client side, including queueing) |

How to read the ± values:
- **At 60%** (2 runs per variant), **± is the between-run standard deviation**, the real run-to-run noise.
- **At 20% and 40%** (one run each), ± is the variation *inside* the run (60 s slices), which is a lower bound.

---

## 3. CPU

| | 20% (1,200 req/s) | 40% (2,400 req/s) | 60% (3,600 req/s) |
|---|---|---|---|
| App CPU, baseline | 0.960 cores | 1.866 cores | 2.640 ± 0.012 cores |
| App CPU, agent | 1.105 cores | 2.103 cores | 2.962 ± 0.003 cores |
| **CPU per request, baseline** | 0.800 ms | 0.778 ms | 0.733 ± 0.003 ms |
| **CPU per request, agent** | 0.921 ms | 0.876 ms | 0.823 ± 0.001 ms |
| **Increase** | **+0.120 ms (+15.1%)** | **+0.099 ms (+12.7%)** | **+0.090 ms (+12.2%)** |
| Allocation rate, baseline → agent | 287 → 319 MB/s (+11%) | 573 → 640 MB/s (+12%) | 859 → 960 MB/s (+12%) |
| GC collections (15 min) | 3,327 → 3,691 (+11%) | 6,632 → 7,222 (+9%) | 9,921 → 10,807 (+9%) |
| GC pause total (15 min) | 6.3 → 8.3 s | 12.8 → 17.4 s | 20.9 → 27.3 s |
| Gen2 collections (15 min) | 0 → 0 | 0 → 5 | 0 → 15.5 |

![CPU per load level](images/02-cpu.png)

- **The agent costs about 0.09–0.12 ms of CPU per request, or 12–15%.**
  - At 60% the difference (0.090 ms) is about 28× the combined between-run noise.
  - The relative cost is a little higher at low load (+15% at 20%), where fixed per-request work weighs more against a baseline that is itself less efficient (0.80 vs 0.73 ms per request: less batching, more idle wake-ups).
- **Per span: ~6.6–8.8 µs of CPU** (13.66 spans per request). That is the same order as the Java agent (7–8 µs per span). The .NET agent's higher *per-request* cost comes from the number of spans: every lazy-loaded EF Core query is its own DB span.
- **The agent allocates ~11–12% more** (span objects, attributes, export buffers). That means ~9–11% more GCs, and at 40–60% a few gen2 collections that the baseline never needs. GC pause time grows by 31–36%, but stays at 1–3% of wall time.
- **Capacity:** with ~12% more CPU per request, a CPU-bound service with the agent handles roughly **11% fewer requests per core** at the same utilization.
- **Steady-state re-JIT (minor):** the agent run keeps compiling a few methods per second during the measure window (124 / 5,091 / 9,000 methods per 15 min at 20 / 40 / 60%). This tracks its gen2 collections, which most likely clear cached dynamic methods that are then regenerated. The cost is ≤ 1.8 s of compile time per 15 min (0.2% of one core), so it doesn't affect the CPU numbers.

---

## 4. Memory

| | 20% | 40% | 60% |
|---|---|---|---|
| RSS, baseline → agent | 260 → 319 MB | 262 → 308 MB | 264 ± 0.1 → 306 ± 0.1 MB |
| **RSS increase** | **+59 MB** | **+46 MB** | **+42 MB** |
| Anonymous memory (GC heap, runtime and native allocations) | +43 MB | +31 MB | +27 MB |
| GC committed | +11 MB | −3 MB | −5 MB |
| GC heap after the last collection (live data + survivors) | +12 MB | +2 MB | +1 MB |
| Process threads | +4 | +8 | +5 |
| Assemblies loaded | +36 (140 → 176) | +36 | +36 |

![Memory per load level](images/03-memory.png)

**Where the ~40–60 MB comes from.** At 60%, `smaps_rollup` of run 1 shows +39 MB RSS:
- **+22.5 MB anonymous memory**: GC heap growth and the agent's native and runtime allocations (the profiler's instrumentation maps, type data for the 36 extra assemblies, exporter buffers);
- **+19.9 MB shared memory (`Shmem`)**: most likely **JIT-compiled code**. Since .NET 7, executable memory is double-mapped through a shared-memory file for W^X protection, so code shows up as `Shmem`. The agent's assemblies and its rewritten methods mean more compiled code;
- **~0 MB more file-backed pages**: the agent's assemblies are small compared with the framework.

The GC heap itself grows little at 40–60%: Server GC with fixed budgets already sizes it generously (~113–118 MB committed in both variants). The extra live data (+1–12 MB) fits inside it.

At 20% the baseline's GC budget is smaller, so the agent's extra live data shows more clearly (+11 MB committed, +12 MB heap). Single-run RSS values have a few MB of noise (±2–4 MB within a run).

**For container sizing:** plan **≥ 64 MB of extra memory limit** for the agent with these settings, the same rule of thumb as for the Java agent. Under the default GC configuration (DATAS on) plan **≥ 100 MB** (§9.1).

---

## 5. Latency

| | 20% | 40% | 60% |
|---|---|---|---|
| p50, baseline → agent | 0.670 → 0.744 ms | 0.668 → 0.745 ms | 0.740 ± 0.005 → 1.099 ± 0.002 ms |
| **p50 increase** | +0.074 ms (+11%) | +0.077 ms (+12%) | **+0.359 ms (+49%)** |
| p90, baseline → agent | 1.241 → 1.483 ms | 1.286 → 1.556 ms | 1.667 ± 0.024 → 2.712 ± 0.001 ms |
| **p90 increase** | +0.242 ms (+20%) | +0.270 ms (+21%) | **+1.045 ms (+63%)** |
| p99, baseline → agent | 1.875 → 2.382 ms | 2.760 → 4.259 ms | 4.16 ± 0.11 → 6.71 ± 0.06 ms |
| **p99 increase** | +0.507 ms (+27%) | +1.499 ms (+54%) | **+2.551 ms (+61%)** |
| Load on effective capacity³ (baseline / agent) | 26% / 29% | 50% / 56% | 70% / 79% |

![Latency per load level](images/01-latency.png)

³ CPU used ÷ the ~3.75 cores the app reaches at saturation on its 4 vCPUs (calibration, [tests.md §5](tests.md#5-load-levels-calibration)).

- **At low load the agent adds ~0.07 ms at the median (+11%)** and ~0.25–0.5 ms in the tail.
  - That is more than the Java agent's +5% at low load, consistent with ~2× more spans per request.
  - The tail is also affected by the agent's extra GC work: more collections and, from 40%, gen2 collections. Server GC pauses all request threads.
- **Near capacity the latency cost grows non-linearly, as in the Java study.** At 60% the agent raises utilization from ~70% to ~79% of the effective capacity. Queueing delay grows roughly with utilization ÷ (1 − utilization), so the median overhead jumps from +12% (at 40%) to +49%.
- Practical reading: **the agent's latency cost is moderate if the service keeps CPU headroom.** A service already running hot should add ~12–15% capacity before enabling the agent.

---

## 6. Startup

Pooled over all 8 runs (4 per variant):

| | baseline | agent | increase |
|---|---|---|---|
| **Time to first successful request** | 0.99 ± 0.02 s (0.97–1.03) | 1.90 ± 0.04 s (1.87–1.94) | **+0.91 s (+92%)** |
| **CPU used until ready** | 0.91 ± 0.02 s | 1.95 ± 0.03 s | **+1.04 s (+114%)** |
| RSS at ready | 128 MB | 175 MB | +47 MB |
| Assemblies mapped at ready | 137 | 173 | +36 |

![Startup](images/04-startup.png)

- At startup the agent loads its CLR profiler (native) and its managed startup hook. It initializes the OpenTelemetry SDK and loads 36 extra assemblies, and the profiler rewrites the IL of instrumented methods as they are JIT-compiled.
- That costs **~0.9 s of wall time and ~1 CPU-second**. Absolute startup cost is smaller than the Java agent's (+1.5 s, +5.8 CPU-s), but relative to this fast-starting app (1 s) it **doubles** startup.
- Startup is very reproducible in .NET (SD 0.02–0.04 s), unlike the Java baseline (3.1–5.0 s).
- **With a CPU limit this grows:** ~1 extra CPU-second takes ~1 s more on a 1-core limit, so readiness probes need ~2 s of margin.

---

## 7. Trace export

- The agent produced and exported **13.66 spans per request at every load level**:
  - 13.67 at 20%, 13.66 at 40%, 13.66 at 60%;
  - 71.1 M spans per 25-minute run at 60%, ≈ **49,000 spans/s**.
- The identical ratio at every level shows **no spans were dropped**. The collector used ≤ 0.08 cores.
- Spans per request are more than twice the Java agent's (6.15). The app's EF Core lazy loading issues a separate query per navigation (owners → pets → visits, pet types), and the agent traces each query.
- The .NET agent uses the same `OTEL_BSP_*` settings as Java. With the tuned settings (queue 65,536, batch 4,096, 200 ms) every span was exported. With its defaults (queue 2,048, batch 512, 5 s), the Java agent dropped spans above ~12,300 spans/s. The .NET defaults were not tested here, but at ~49,000 spans/s the same limit is likely.
- **Practical consequence:** busy services should either raise the batch/queue settings or use sampling.

---

## 8. Stability: CPU over time

Success criterion (as in the Java study): after burn-in, CPU must be flat. At least 95% of the 10 s buckets within ±10% of the window mean, and |trend| ≤ 5% ([tests.md §10](tests.md#10-cpu-flatness-success-criterion)).

| Run | CPU spread (SD, 10 s) | Worst 10 s bucket | Trend over 15 min | Buckets in ±10% | Flat |
|---|---|---|---|---|---|
| 20% baseline | 0.7% | 1.6% | −0.2% | 100% | ✅ |
| 20% agent | 0.8% | 2.7% | −0.2% | 100% | ✅ |
| 40% baseline | 0.8% | 3.9% | −0.1% | 100% | ✅ |
| 40% agent | 0.7% | 2.3% | +0.1% | 100% | ✅ |
| 60% baseline, run 1 / 2 | 1.2% / 0.7% | 3.3% / 2.1% | +2.1% / +0.1% | 100% / 100% | ✅ ✅ |
| 60% agent, run 1 / 2 | 1.2% / 0.9% | 3.3% / 2.6% | +2.7% / +0.5% | 100% / 100% | ✅ ✅ |

![CPU, load, JIT and host clock over time at 60%](images/timeline-60pct.png)

**All 8 runs are flat, and the strict form holds too.** The worst 10 s bucket is 3.9% from the mean. This is flatter than the Java final campaign (SD 1.3–3.3%, worst bucket 9.5%).
- The environment fixes from the Java study carry over unchanged: NTP masked, NAT networking, one continuous k6 scenario, High performance power plan, vCPU affinity.
- Two .NET-specific causes had to be removed first:

| Cause | Effect | Fix |
|---|---|---|
| SQLite shared-cache in-memory DB (one global mutex) | App serialized at ~1,600 req/s with 1.3 of 4 cores idle | Private-cache WAL DB on tmpfs ([tests.md §9 D5](tests.md#9-debug-findings)) |
| DATAS dynamic GC sizing | Different heap size, GC rate and re-JIT churn per variant | `DOTNET_GCDynamicAdaptationMode=0` for the primary campaign (§9.1) |

Unlike Tomcat in the Java study, the .NET thread pool did not grow during runs: 5–6 workers, constant thread count. Kestrel's async request handling doesn't hold threads.

---

## 9. Side findings

### 9.1 The default GC configuration (DATAS on)

The primary numbers use `DOTNET_GCDynamicAdaptationMode=0`. A default .NET 9/10 deployment runs with **DATAS**, the dynamic GC heap sizing, turned on. The supplementary campaign `datas-on` (2026-10-02 05:30–07:11; 60% and 20%; 10 + 15 min; 1 run each; [`raw/datas-on/`](raw/datas-on/)) measured the same comparison under the default. All 4 runs were flat, 0 requests failed, and 0 spans were dropped.

| Agent vs. baseline | 20%, DATAS **on** | 20%, DATAS off | 60%, DATAS **on** | 60%, DATAS off |
|---|---|---|---|---|
| CPU per request | +0.091 ms (**+10.6%**) | +0.120 ms (+15.1%) | +0.077 ms (**+10.1%**) | +0.090 ms (+12.2%) |
| RSS | **+72 MB** | +59 MB | **+99 MB** | +42 MB |
| Latency p50 | +11% | +11% | +32% | +49% |
| Latency p99 | +32% | +27% | +64% | +61% |
| GC collections in 15 min, baseline → agent | 32,779 → 14,271 | 3,327 → 3,691 | 73,204 → 19,482 | 9,921 → 10,807 |
| Methods JIT-compiled in 15 min, baseline → agent | 116,283 → 23,693 | 34 → 124 | 75,346 → 41,237 | 44 → 8,957 |
| RSS, baseline / agent (absolute) | 159 / 231 MB | 260 / 319 MB | 166 / 265 MB | 264 / 306 MB |
| CPU per request, baseline / agent (absolute) | 0.855 / 0.946 ms | 0.800 / 0.921 ms | 0.766 / 0.843 ms | 0.733 / 0.823 ms |

What DATAS changes:
- **The baseline becomes more expensive, and the agent's *relative* overhead looks smaller.**
  - Under DATAS the baseline keeps a tiny heap (16–22 MB committed) and collects up to 81 times per second.
  - It also **re-JIT-compiles 80–130 methods per second for the whole run**; the JIT panel of the timeline below shows a steady compile load.
  - Its CPU per request rises by 4–7% compared with DATAS off.
  - The agent's extra allocations make DATAS pick a 2.5–3.5× larger heap, with fewer collections and less re-JIT. So the agent run escapes part of that cost.
  - Measured under DATAS, the agent costs **+10–11% CPU per request instead of +12–15%**. The absolute agent cost (0.08–0.09 ms) is closer to the DATAS-off value than the percentages suggest.
- **Memory overhead looks larger (+72–99 MB instead of +42–59 MB)**, because DATAS grows the agent's heap more. In absolute terms DATAS saves ~100 MB in *both* variants: the agent under DATAS on (231–265 MB) uses less memory than the baseline with DATAS off (260–264 MB).
- **Latency:** the median overhead at 60% is lower under DATAS (+32% vs +49%), because the DATAS baseline is already slower (p50 0.91 vs 0.74 ms, from GC pauses). The tail overhead (p99 +61–64%) is the same.

**Which numbers to use.**
- **DATAS off** (§1–§8) isolates the agent's own cost with the GC operating point held equal. It is the counterpart of the Java study's fixed heap and the right basis for comparing agents.
- **DATAS on** is what a default deployment sees. Expect ~10% more CPU per request, ~70–100 MB more RSS, and a startup cost of +0.9 s that is unaffected by the GC mode.

The re-JIT under frequent GCs is most likely a cache of generated code (dynamic methods) that is held weakly. It was not diagnosed further (a `dotnet-trace` session would identify the methods).

Pre-qualification at 60% (single 15 + 5 min runs, [tests.md §8.1](tests.md#81-pre-qualification-results-2026-10-02-0025-0206)) showed the same picture:

| Agent vs. baseline, 3,600 req/s | DATAS on (.NET default) | DATAS off (primary) |
|---|---|---|
| CPU per request | +8.9% | +11.0% |
| Latency p50 / p99 | +20% / +47% | +44% / +54% |
| RSS | +99 MB | +45 MB |
| GC collections, baseline / agent (5 min) | 25,024 / 6,365 | 3,312 / 3,602 |
| JIT-compiled methods, baseline / agent (5 min) | 91,271 / 13,550 | 19 / 1,182 |

![Supplementary campaign, DATAS on, 60%: the baseline keeps JIT-compiling for the whole run](images/timeline-datas-on-60pct.png)

With DATAS on, the baseline:
- keeps its heap at ~21 MB;
- collects 83 times per second (5.9% of the time paused);
- keeps **re-JIT-compiling ~300 methods per second** for the whole run (JIT panel above).

The agent's extra allocations make DATAS settle at a 3.5× larger heap, with a quarter of the collections and far less re-JIT. So under DATAS the "agent vs. baseline" difference partly measures two different GC operating points:
- it understates CPU and latency overhead;
- it overstates memory overhead.

### 9.2 SQLite shared cache: the .NET counterpart of the Spring Boot jar lock

The first calibration was capped at ~1,600 req/s, independent of concurrency, with 1.3 cores idle. The cause was SQLite's shared-cache in-memory mode, where all connections share one B-tree behind one mutex. A global lock like this would have turned the agent's CPU cost into queueing on the lock, as the fat-jar lock threatened to in the Java study. Details: [tests.md §9 D5](tests.md#9-debug-findings).

---

## 10. Limitations

- **One application, one machine.** The app is a JSON REST API with lazy-loaded EF Core queries, which gives ~14 spans per request. Services with fewer spans per request pay less per request. **The per-span cost (~7–9 µs) is the more portable number.**
- **Java vs .NET is not an apples-to-apples comparison of the apps:**
  - Thymeleaf HTML vs JSON;
  - Hibernate + H2 vs EF Core + SQLite;
  - 6 vs 14 spans per request.

  Each agent's *relative* overhead on its own app is the result. Absolute CPU per request and latency are not comparable across the studies.
- **GC configuration matters** (§9.1). The primary numbers use DATAS off. A default .NET 9/10 deployment runs DATAS on, where the measured overhead differs (lower CPU and latency %, higher memory).
- **No CPU limit.** The app had 4 dedicated vCPUs without a quota. Under a CFS quota the extra CPU can cause throttling and larger latency effects.
- **WSL2 virtualization**, tuned but not bare metal. Absolute numbers may differ on other hardware; the agent-vs-baseline differences are the result.
- **Repetitions only at 60%.** At 20% and 40%, ± is within-run variation, a lower bound. The two 60% repetitions agreed within 0.5% CPU and ~1 MB RSS.
- **All spans sampled and exported.** With sampling, the export cost and part of the span-building cost drop.

---

## 11. Practical recommendations

1. **Budget about 12–15% more CPU** per instance for the .NET agent (all requests traced, ~14 spans per request); about 10–11% under the default GC configuration, where the baseline itself is costlier (§9.1). Keep CPU headroom: near saturation the latency cost multiplies (§5).
2. **Watch the number of spans per request.** The cost scales with it (~7–9 µs each). Chatty data access (lazy loading, N+1 queries) multiplies both the app's work and the agent's. Disabling instrumentations that aren't needed (`OTEL_DOTNET_AUTO_TRACES_*_INSTRUMENTATION_ENABLED=false`) or sampling reduces it.
3. **Raise the batch export settings** for busy instances (`OTEL_BSP_MAX_QUEUE_SIZE`, `OTEL_BSP_MAX_EXPORT_BATCH_SIZE`, `OTEL_BSP_SCHEDULE_DELAY`), or use sampling (§7).
4. **Add ≥ 64 MB to the container memory limit** for the agent with DATAS off (§4), and **≥ 100 MB under the default GC configuration (DATAS on)**, where the agent's larger allocation rate makes the GC grow its heap more (§9.1).
5. **Give startup probes ~1–2 s more**, and more under a small CPU limit: the agent adds ~1 CPU-second at startup (§6).
6. **When benchmarking .NET:**
   - make the GC configuration explicit (DATAS on vs off changes the comparison, §9.1);
   - check for global locks in the app under test (§9.2);
   - measure burn-in, which is short here (~3 min) because of tiered compilation.

---

## 12. Data and reproduction

| Campaign | Data | Configuration |
|---|---|---|
| **Final (headline)** | [`raw/final/`](raw/final/): `comparison.md`, `flatness.txt`, `summary*.json`, charts, per-run files | baseline + agent, 60/40/20%, DATAS off, tmpfs DB, tuned exporter, warmup 10 min, measure 15 min |
| Supplementary: DATAS on | [`raw/datas-on/`](raw/datas-on/) | as final, runtime-default GC, 60% and 20% |
| Pre-qualification | [`raw/prequal/`](raw/prequal/) | P1/P2/P3/P5/P6 at 60%, 15 + 5 min |
| Calibration | [`raw/calibration/`](raw/calibration/) (shared cache), [`raw/calibration-shm/`](raw/calibration-shm/) (tmpfs) | closed loop, 120 + 60 s |
| Debug | [`raw/debug-1/`](raw/debug-1/) | 500 req/s, 1 + 1 min |

Reproduce:
1. Set up the environment as in [setup.md](setup.md) (skill `wsl-bench-env`, `vm-bootstrap.sh dotnet`).
2. Run [`scripts/final-chain.sh`](scripts/final-chain.sh), which runs `REPS_BY_LEVEL=60=2 campaign.sh final 6000 600 900 "60 40 20"` and then `APP_ENV="" campaign.sh datas-on 6000 600 900 "60 20"`.
