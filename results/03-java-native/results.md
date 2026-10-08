# Results: baseline vs native OpenTelemetry vs OpenTelemetry agent on Spring PetClinic

> **Status: final.** The data come from the **final campaign** (2026-10-02 22:04 – 2026-10-03 07:06, 18 runs). Every number, table and chart in §1–§6 and §8 is calculated from **one 5-minute analysis period per load level** (§2, §8). Figures from other data are labelled as such (§7 and §9 diagnostics, §8 sensitivity, §10 task 01). §9 explains the differences with the diagnostic runs D14–D17 ([tests.md §11](tests.md#11-why-native-and-agent-differ-diagnostics-d14d17-2026-10-03)).
> Environment and the two instrumentation approaches: [setup.md](setup.md). Method: [tests.md](tests.md), unchanged from [task 01](../01-java-agent/tests.md).
> Data and charts: [`raw/final/stable/`](raw/final/stable/). Reference only (not used for the results): the whole measure window of all 18 runs, [`raw/final/whole-window/`](raw/final/whole-window/).

## 1. Summary

**Question:** the same OpenTelemetry Java library (instrumentation 2.31.1, SDK 1.65.0) can be brought into a Spring Boot application in two ways: as the **Java agent** (`-javaagent`, bytecode rewriting) or **natively**, in the source code (the OTel Spring Boot starter plus hand-written spans for what the starter does not cover). Both produce **the same traces** (6.15 spans per request, ≥ 98% attribute-key and ≥ 94% attribute-value similarity, [setup.md §2](setup.md#2-trace-equivalence-agent-vs-native)). What does each cost compared with the untraced application?

**How the numbers are taken:** each load level was run twice, each time baseline, native and agent back to back. In each repetition the best 5-minute period was found: CPU as steady as possible in all three runs, and RSS flat and at its normal level. The better of the two repetitions' periods was kept. **Only these three periods, one per load level, are used for every metric** (§2, §8).

| vs. baseline | 20% load (1,720 req/s) | 40% load (3,440 req/s) | 60% load (5,160 req/s) |
|---|---|---|---|
| Period used | repetition 2, minutes 0–5 | repetition 2, minutes 2–7 | repetition 1, minutes 0–5 |
| **CPU per request, native** | **+0.041 ms (+9.5%)** | **+0.043 ms (+10.3%)** | **+0.046 ms (+11.0%)** |
| **CPU per request, agent** | **+0.034 ms (+7.9%)** | **+0.040 ms (+9.7%)** | **+0.057 ms (+13.6%)** |
| agent vs native | −1.5% | −0.6% | +2.4% |
| **RAM (RSS), native** | **+37 MB** | **+34 MB** | **+17 MB** |
| **RAM (RSS), agent** | **+73 MB** | **+62 MB** | **+45 MB** |
| RSS + metaspace¹, native / agent | +51 / +98 MB | +48 / +86 MB | +31 / +69 MB |
| **Fixed memory (metaspace + code cache + mapped jars), native / agent** | +19 / +43 MB | +21 / +44 MB | +20 / +43 MB |
| **Java heap live data, native / agent** | +7 / +20 MB | +6 / +20 MB | +7 / +24 MB |
| Latency p50, native / agent | +0.021 / +0.019 ms (+4%) | +0.026 / +0.029 ms (+6%) | +0.042 / +0.070 ms (+8% / +14%) |
| Latency p99, native / agent | +0.024 / +0.020 ms (+3% / +2%) | +0.16 / +0.17 ms (+18% / +20%) | +0.66 / +0.85 ms (+29% / +38%) |

| vs. baseline, startup (the 3 analysed runs per variant) | native | agent |
|---|---|---|
| **Time to first request** | **+0.38 s (+12%)**: 3.04 → 3.42 s | **+1.93 s (+63%)**: 3.04 → 4.97 s |
| **CPU used during startup** | **+1.2 s (+14%)**: 8.8 → 10.0 s | **+6.0 s (+68%)**: 8.8 → 14.8 s |
| Classes loaded at ready | +2,331 | +4,563 |

¹ RSS + metaspace committed, as requested. Metaspace is resident memory and therefore already inside RSS, so this sum counts it twice (+14 MB native, +24 MB agent over baseline). RSS alone is the process's total resident memory.

![Overhead of native and agent vs request rate (memory panel: RSS + metaspace)](images/06-overhead-vs-rate.png)

**In one sentence:** with the same spans exported, **native tracing costs about the same CPU as the agent**: both add **~0.035–0.057 ms (~8–14%) per request**, with no consistent winner (the agent is 1.5% and 0.6% cheaper at 20% and 40%, native 2.4% cheaper at 60%). Native's fixed costs are much smaller: **about half of the agent's RSS overhead** (+17…+37 MB vs +45…+73 MB) and fixed memory (+20 vs +43 MB), **~13–17 MB less live heap**, and **about a fifth of the agent's extra startup time and CPU** (+0.4 s / +1.2 CPU-s instead of +1.9 s / +6.0 CPU-s). Latency is the same at 20% and 40% and slightly better for native at 60%.

**One more finding, about how native tracing is packaged:** the first native build (the starter's jars as separate dependencies, 152 jars on the class path) cost **+54% CPU per request and saturated at 60%**. That had nothing to do with tracing. PetClinic walks the class path on every page link, and the extra 59 jars made every walk slower. Packaging the OTel library as one jar removed the problem (§7).

**Data quality:** in their periods, the 9 analysed runs are flat in the strict form (every 10 s bucket within ±10% of the period mean, worst bucket 0.5–2.4%). Their RSS changes by ≤ 1.1 MB, and each run's RSS is within 30 MB of its variant's normal level. No request failed, ≤ 3 late requests per run, every span exported (6.15 spans per request in both traced variants, 0 dropped).

---

**Factor analysis (2026-10-08, §14):** one span costs **~17–22 µs of CPU in both modes**, whatever the response or request size (0–64 KB), the waiting time (0–10 ms), the handler's CPU time or the thread model; latency +0.01 ms at p50. What matters: **each outgoing call** (native +21 µs, agent +32 µs), the **request rate** (the cost per request falls ~40% from 1,000 to 9,000 req/s), and the **number of JVMs**: memory is per JVM in both modes, and the agent also has a background CPU cost per JVM (≈ 37 millicores; +41 µs per request with 4 JVMs sharing 3,000 req/s), native doesn't. A small endpoint needs ~4 min of warm-up.

## 2. What was measured

| | |
|---|---|
| Application | Spring PetClinic (Spring Boot 4.1.0), built from the local repository, extracted-jar layout, H2 in-memory, JDK 25, heap fixed at 1 GB, Tomcat pool fixed at 200 threads |
| Variants | **baseline**: commit `500158f`, no tracing. **native**: branch `native-otel` (`d9ea833`), OTel Spring Boot starter 2.31.1 + repository/EntityManager/transaction spans in code, the OTel library packaged as one jar ([setup.md §1.5](setup.md#15-how-the-native-instrumentation-is-done-step-by-step)). **agent**: the baseline jar + OTel Java agent 2.31.1 |
| Tracing settings (native = agent) | Every request sampled, OTLP/HTTP protobuf to a collector that discards spans, metrics and logs exporters off, `otel.bsp.max.queue.size=65536`, `otel.bsp.max.export.batch.size=4096`, `otel.bsp.schedule.delay=200` (needed to export every span, [01 results §7](../01-java-agent/results.md#7-trace-export-the-agents-default-exporter-limit)) |
| Trace equivalence | Same span trees for every page of the mix; attribute keys 98.2–100%, values 94.7–96.3% (acceptance: 90% / 80%). Re-checked on the measured one-jar build |
| Load | k6, constant arrival rate (open model), the read-only mix of 6 pages from task 01; 20 / 40 / 60% of task 01's calibrated maximum (8,600 req/s on 4 vCPUs) |
| Per run | fresh JVM, startup measured, 15 min warmup, 15 min measure window |
| Runs | 2 repetitions per load level, each = baseline → native → agent back to back; 18 runs, ~9 h |
| **Analysis period** | **One continuous 5-minute period per load level**, from one repetition (its baseline, native and agent runs). It is the period inside the measure window with the steadiest CPU, among the periods where RSS is flat and at its normal level, and the better of the two repetitions (rule in §8). **Every metric (CPU, memory, GC, latency, startup) comes from the analysed runs and periods only** |
| Environment | as task 01: WSL2 (Ubuntu 24.04) on an AMD Ryzen 9 9950X, app pinned to 4 vCPUs, High performance power plan, one vCPU per physical core |
| Sources of numbers | CPU: cgroup `cpu.stat`; memory: `/proc`, cgroup, `jcmd`, GC log; latency: k6 (client side, incl. queueing), percentiles = mean of the five 1-minute k6 percentiles in the period. **No JFR** in the measured runs |

**± values are the variation inside the period** (CPU over 60 s slices, RSS over 1 s samples). Each variant contributes one run per level, so they are lower bounds for the real uncertainty. The run-to-run spread is shown in §8. Metaspace, code cache, mapped files and class counts are end-of-run snapshots of the analysed runs.

---

## 3. CPU

| | 20% (1,720 req/s) | 40% (3,440 req/s) | 60% (5,160 req/s) |
|---|---|---|---|
| App CPU, baseline | 0.736 ± 0.001 cores | 1.417 ± 0.001 | 2.143 ± 0.012 |
| App CPU, native | 0.806 ± 0.001 | 1.564 ± 0.003 | 2.378 ± 0.016 |
| App CPU, agent | 0.794 ± 0.001 | 1.554 ± 0.002 | 2.435 ± 0.010 |
| **CPU per request, baseline** | 0.4277 ± 0.0006 ms | 0.4120 ± 0.0004 | 0.4153 ± 0.0024 |
| **CPU per request, native** | 0.4684 ± 0.0005 | 0.4546 ± 0.0010 | 0.4608 ± 0.0030 |
| **CPU per request, agent** | 0.4614 ± 0.0004 | 0.4518 ± 0.0005 | 0.4718 ± 0.0019 |
| **Native vs baseline** | **+0.041 ms (+9.5%)** | **+0.043 ms (+10.3%)** | **+0.046 ms (+11.0%)** |
| **Agent vs baseline** | **+0.034 ms (+7.9%)** | **+0.040 ms (+9.7%)** | **+0.057 ms (+13.6%)** |
| Agent vs native | −0.007 ms (−1.5%) | −0.003 ms (−0.6%) | +0.011 ms (+2.4%) |
| GC pauses in the period, baseline / native / agent | 162 / 179 / 179 | 329 / 359 / 359 | 478 / 537 / 535 |
| GC pause time in the period, baseline / native / agent | 239 / 341 / 350 ms | 514 / 808 / 852 ms | 798 / 1,330 / 1,374 ms |

![CPU per load level](images/02-cpu.png)

- **Native and agent cost about the same CPU per request.** The agent is 1.5% and 0.6% cheaper at 20% and 40%; native is 2.4% cheaper at 60%. These differences are about the size of the run-to-run variation (§8): at 60%, native's two repetitions differ by 4% and the agent-vs-native difference changes sign between them. Neither variant is consistently cheaper.
- **Both cost ~0.035–0.057 ms per request (~8–14%)**, which is **~6–9 µs per span** at 6.15 spans per request. That's in line with the 7–8 µs per span task 01 measured for the agent.
- **Both allocate ~10% more**: 9–12% more young GCs at every level, identical in the two variants. Total GC pause time grows by 43–72% (the agent ~3–6% more than native) but stays below 0.5% of wall time.

---

## 4. Memory

| | 20% | 40% | 60% |
|---|---|---|---|
| RSS, baseline / native / agent | 1,387 / 1,424 / 1,461 MB | 1,390 / 1,424 / 1,453 | 1,413 / 1,430 / 1,458 |
| **RSS increase, native / agent** | **+37 / +73 MB** | **+34 / +62 MB** | **+17 / +45 MB** |
| RSS + metaspace, baseline / native / agent² | 1,485 / 1,536 / 1,582 MB | 1,488 / 1,536 / 1,574 | 1,510 / 1,541 / 1,580 |
| **RSS + metaspace increase, native / agent**² | **+51 / +98 MB** | **+48 / +86 MB** | **+31 / +69 MB** |
| Metaspace + class space committed, native / agent | +14.1 / +24.1 MB | +14.0 / +24.0 MB | +14.1 / +24.1 MB |
| JIT code cache used, native / agent | +5.0 / +9.3 MB | +6.7 / +10.6 MB | +5.4 / +9.5 MB |
| File-backed (mapped jars), native / agent | +0.1 / +9.3 MB | +0.0 / +9.2 MB | +0.1 / +9.3 MB |
| **Fixed memory (sum of the three above), native / agent** | **+19.2 / +42.7 MB** | **+20.7 / +43.8 MB** | **+19.6 / +42.9 MB** |
| **Java heap, live data after GC, native / agent**¹ | **+6.9 / +19.8 MB** | **+5.9 / +19.5 MB** | **+6.6 / +23.8 MB** |
| JVM threads, native / agent | +4 / +5 | +4 / +5 | +4 / +5 |
| Class loaders at end of run, baseline / native / agent | 403 / 572 / 641 | 408 / 556 / 645 | 544 / 556 / 629 |
| Loaded classes at end of run, native / agent | +2,632 / +5,051 | +2,621 / +5,032 | +2,481 / +4,889 |

![Memory per load level: total memory (RSS), metaspace, live heap](images/03-memory.png)

![What RSS consists of above the fixed 1,024 MB heap: metaspace, code cache, mapped files, rest](images/07-memory-breakdown.png)

¹ The heap is fixed at 1,024 MB and pre-touched, so it is the same in every variant's RSS. Extra live data reduces the heap's headroom and shows as more frequent GCs.
² Metaspace is resident memory and already part of RSS, so RSS + metaspace counts it twice. The breakdown chart shows metaspace as a part of RSS.

**Where the memory goes** (range over the three levels):

| Component | native vs baseline | agent vs baseline | agent vs native |
|---|---|---|---|
| Metaspace (classes) | +14 MB (~2,500 classes: SDK, exporter, starter auto-configuration, Spring proxies) | +24 MB (~4,900 classes: the same library + ByteBuddy, muzzle, ~250 instrumentation modules' helpers) | +10 MB |
| JIT code cache | +5…+7 MB | +9…+11 MB | +4 MB |
| Mapped jar files | 0 (the OTel bundle is one more jar on the class path) | +9 MB (the 20+ MB agent jar) | +9 MB |
| **Fixed memory** | **+19…+21 MB** | **+43…+44 MB** | **+23 MB** |
| Rest of RSS: thread stacks, malloc arenas, buffers (RSS minus fixed) | −3…+18 MB | +2…+31 MB | |
| **RSS total** | **+17…+37 MB** | **+45…+73 MB** | **+28…+36 MB** |
| Java heap live data (inside the fixed heap) | +6…+7 MB | +20…+24 MB | +13…+17 MB |

- **Native needs about half of the agent's extra memory**: about half of its RSS overhead, and half of its fixed memory. Native's classes are only the library code the application actually uses. The agent carries its whole toolkit: the bytecode-transformation engine (ByteBuddy), the muzzle safety checks, and helper classes for every instrumentation that matched. It also has its own class loaders and a mapped 20+ MB jar.
- **Fixed memory is the same at every load level** (±1 MB), so it is the most reliable memory comparison. The rest of RSS (native allocations outside the JVM's tracked areas) varies by ~20 MB between levels in both tracing variants, and is not further attributed (Native Memory Tracking was not used because it costs CPU).
- **The agent keeps ~13–17 MB more live data on the heap.** Part of it is the agent's caches. Disabling the unused instrumentations (`agent-min`) removes ~5 MB of it, and switching off export removes another 7–9 MB in both variants (queued spans); see §9.2.

---

## 5. Latency

| | 20% | 40% | 60% |
|---|---|---|---|
| p50, baseline / native / agent | 0.476 / 0.497 / 0.495 ms | 0.469 / 0.495 / 0.498 | 0.504 / 0.546 / 0.574 |
| p90, baseline / native / agent | 0.644 / 0.671 / 0.668 | 0.634 / 0.674 / 0.674 | 0.920 / 1.109 / 1.144 |
| p99, baseline / native / agent | 0.939 / 0.963 / 0.959 | 0.872 / 1.029 / 1.044 | 2.26 / 2.92 / 3.11 |
| **p99 increase, native / agent** | +0.024 / +0.020 ms (+3% / +2%) | +0.16 / +0.17 ms (+18% / +20%) | +0.66 / +0.85 ms (+29% / +38%) |

![Latency per load level](images/01-latency.png)

- **At 20% and 40%, native and agent latency are the same**, within 0.015 ms at every percentile. Both add +4–6% at the median.
- **At 60%, native is slightly better** (p50 0.55 vs 0.57 ms, p99 2.92 vs 3.11 ms), in line with its slightly lower CPU in this period. This is within the run-to-run variation at 60%: in the other repetition and in the later minutes of this one, native's p99 was higher than the agent's (§8).
- **Near capacity, both tracing variants multiply the tail**, as in task 01: ~10% more CPU per request pushes the app closer to saturation, where queueing amplifies every delay.

---

## 6. Startup

Startup happens before the load. These are the startups of the 3 analysed runs of each variant (one per load level).

| | baseline | native | agent |
|---|---|---|---|
| **Time to first successful request** | 3.04 ± 0.28 s (2.83–3.43) | 3.42 ± 0.11 s (3.34–3.57) | 4.97 ± 0.24 s (4.63–5.15) |
| **CPU used until ready** | 8.8 ± 0.6 s (8.3–9.6) | 10.0 ± 0.1 s (10.0–10.1) | 14.8 ± 0.7 s (13.9–15.4) |
| Classes loaded at ready | 17,697 | 20,028 | 22,260 |
| RSS at ready | 1,308 MB | 1,335 MB | 1,358 MB |
| **Increase vs baseline** | | **+0.38 s (+12%), +1.2 CPU-s (+14%)** | **+1.93 s (+63%), +6.0 CPU-s (+68%)** |

![Startup](images/04-startup.png)

- **Native startup cost is about a fifth of the agent's.** Native only creates a few dozen extra Spring beans (the OpenTelemetry SDK, the servlet filter, the `DataSource` wrapper, the tracing proxies) and loads the classes they need.
- **The agent pays for bytecode rewriting.** Every class the application loads is matched against ~250 instrumentations and, where one matches, transformed by ByteBuddy. The agent also loads ~2,200 more classes of its own. This is the 4.8 CPU-s and 1.55 s difference between agent and native.
- Under a CPU limit the difference grows: ~5 CPU-s more is ~5 s more at a 1-core limit.

---

## 7. Packaging matters: the class-path effect

The native build went through three packagings before the final one. Each was measured at 60% load in a separate diagnostic session ([tests.md §6.3–6.4, D8–D11](tests.md#10-debug-log)). **These are single short runs (5–15 min warmup, 3–15 min measured), not analysis periods of the final campaign**, and are only comparable within their own session:

| Native build | Jars on the class path | CPU per request vs baseline (same session) | Result |
|---|---|---|---|
| Starter as separate jars (commit `2556a4e`) | **152** (+59) | **+54%** (P1, 0.675 ms; vs task 01's baseline) | **saturated at 60%**: 4,774 of 5,160 req/s delivered, p99 700 ms |
| Same jar, tracing **switched off** (`otel.sdk.disabled=true`) | 152 | **+19.5%** (D8) | the class path alone costs more than the tracing |
| Unused starter modules excluded (`6810a07`) | 134 (+41) | +34% (D9) | p99 453 ms, still queueing |
| OTel library as one jar (`d9ea833`, measured) | **94 (+1)** | +12.7% (D11) | normal |
| **The same build in the final campaign** (analysis periods, §3) | 94 | **+9.5 / +10.3 / +11.0%** at 20 / 40 / 60% | about the same CPU as the agent |
| Agent in the final campaign (analysis periods, §3) | 93 (the agent jar is not on the application class path) | +7.9 / +9.7 / +13.6% | |

![D8 diagnostic (single 8-min runs, its own session): native-off (orange) costs more CPU than native with tracing](raw/diag-classpath/charts/timeline-60pct.png)

**Why:** PetClinic's Thymeleaf templates resolve every link through Spring's resource URL handling. That ends in a classpath resource lookup (`ClassPathResource.isReadable()` → `URLClassPath`), which is not cached for misses: **a miss opens and searches every jar on the class path** ([01 tests.md §9.3](../01-java-agent/tests.md#93-why-petclinic-hits-it-on-every-request)). In a JFR profile at 60% (D10), this lookup took **41% of all CPU samples in the 134-jar native build vs 29% in the agent variant**. The cost grows linearly with the number of jars.

**Practical consequence:** adding a library as many small jars (the OTel starter brings 41–59) **can cost more CPU than the tracing itself** if the application looks up classpath resources at request time. Static resource resolution, template engines and `getResource()` calls in filters do that. Shading the library into one jar, as the agent does, avoids it. So does caching the resource lookups in the application (for Spring: a resource chain with caching, `spring.web.resources.chain.cache=true`, not tested here). Applications without request-time classpath lookups won't see this effect.

---

## 8. Stability and the analysis periods

**Why periods.** A 15-minute window can contain run-level artefacts that have nothing to do with the variant. This campaign had four:
- **native, 60%, repetition 2:** a CPU bump to 2.6–2.8 cores at ~1,100–1,200 s after launch;
- **baseline, 60%, repetition 2:** a drop of the host CPU clock at ~1,280 s;
- **native, 20%, repetition 1:** RSS ~90 MB above every other native run, from the first minute after startup (most likely a malloc-arena effect; not attributable without NMT);
- **baseline, 40%, repetition 1:** an RSS step of ~35 MB at ~1,400–1,500 s.

To keep such artefacts out, the calculations use one 5-minute period per load level, chosen by a fixed rule ([`scripts/pickwindow.py`](scripts/pickwindow.py), [`scripts/stable-window.sh`](scripts/stable-window.sh)):

1. A load level has two repetitions, each one run of baseline, native and agent, back to back.
2. Candidates: the 11 continuous 5-minute periods inside the measure window that start on a k6 1-minute boundary (minutes 0–5, …, 10–15). Latency is recorded per minute, so it comes from exactly the same period as CPU and memory.
3. **Memory conditions**, in every run of the repetition. RSS must be **flat** in the period: 10 s means within 10 MB. It must also be at a **normal level**: the period's mean RSS within 30 MB of the variant's reference level, which is the median over all 6 runs of that variant. Candidates that fail either condition are excluded.
4. **CPU score**: the coefficient of variation (SD / mean) of 10 s CPU buckets in the repetition's **worst** run. The lowest score is the repetition's best period.
5. Of the two repetitions' best periods, the better one is kept. **Only that period is used.**

| Level | Repetition 1 | Repetition 2 | **Used** |
|---|---|---|---|
| 20% | not eligible: native r1's RSS is 93 MB above the native level in every period | best minutes 0–5, CPU CV 0.40%, RSS change ≤ 1.1 MB | **repetition 2, minutes 0–5** |
| 40% | best minutes 2–7, CPU CV 0.58% (later periods excluded: baseline r1's RSS step) | best minutes 2–7, CPU CV 0.44%, RSS change ≤ 0.5 MB | **repetition 2, minutes 2–7** |
| 60% | best minutes 0–5, CPU CV 0.93%, RSS change ≤ 0.5 MB | best minutes 2–7, CPU CV 3.73% (native r2's bump) | **repetition 1, minutes 0–5** |

Full tables, including the RSS reference levels: [`raw/final/stable/windows.md`](raw/final/stable/windows.md). The 9 analysed runs are flat in their period in the strict form: every 10 s bucket within ±10% of the period mean, worst bucket 0.5–2.4%, trend ≤ 2.1% ([`raw/final/stable/flatness.txt`](raw/final/stable/flatness.txt)).

The shaded band in each chart is the period used (whole run of the analysed repetition):

![20%: CPU, load, JIT and host clock, repetition 2; shaded = analysis period](images/timeline-20pct.png)

![40%: repetition 2; shaded = analysis period](images/timeline-40pct.png)

![60%: repetition 1; shaded = analysis period](images/timeline-60pct.png)

**How much the choice matters (reference, not used for the results).** Each variant contributes one run per level, so the ± values don't show the run-to-run variation. For comparison, the whole 15-minute measure window of both repetitions ([`raw/final/whole-window/`](raw/final/whole-window/comparison.md), which includes the artefacts above):

| CPU per request vs baseline | 20% | 40% | 60% |
|---|---|---|---|
| **Analysis periods (the results)**, native / agent | +9.5 / +7.9% | +10.3 / +9.7% | +11.0 / +13.6% |
| Whole window, both repetitions, native / agent | +9.1 / +8.0% | +10.7 / +10.3% | +11.2 / +11.3% |
| Agent vs native, whole window, repetition 1 / repetition 2 | | | +2.5% / −2.2% |

The overheads against baseline agree within ~2 points. The native-vs-agent difference changes sign between repetitions at 60%, so only its size (≤ 2.5%) is meaningful.

---

## 9. Why native and agent differ where they do

Four diagnostics answer this ([tests.md §11](tests.md#11-why-native-and-agent-differ-diagnostics-d14d17-2026-10-03)), all run on 2026-10-03 separately from the final campaign:
- **D14:** a JFR CPU and allocation profile at 60%;
- **D15:** ablations at 60%, analysed with the period rule;
- **D16:** an inventory of what each variant instruments;
- **D17:** Native Memory Tracking at 20%.

They are single runs per variant (D15: the better of 2 repetitions), so differences of a few µs or a few MB are within run-to-run noise.

### 9.1 Per-request CPU: the same library code runs in both

![CPU per request by category, D14](images/08-cpu-by-category.png)

| D14, 60%, µs per request | baseline | native | agent |
|---|---|---|---|
| CPU per request (measured, JFR on) | 460 | 484 | 503 |
| **OTel code, total** | 0 | **34** | **34** |
| of which instrumentation (agent advice / native filter, `DataSource` wrapper, proxies) | – | 13 | 13 |
| of which API / context | – | 5 | 5 |
| of which SDK (span start/end, attributes) | – | 4 | 5 |
| of which export (batch processor, OTLP) | – | 11 | 11 |
| Classpath resource lookup | 128 | 111 | 131 |
| Application (Tomcat, Spring, Hibernate, Thymeleaf, H2) | 332 | 340 | 338 |
| Allocations, relative to baseline (sampled bytes) | 100% | +11.1% | +11.4% |
| of which by OTel code | – | 6.1% of all | 6.6% of all |

- **The OpenTelemetry code costs exactly the same in both variants: 34 µs per request (~5.5 µs per span), in the same proportions.** Instrumentation is 13 µs, export 11, context 5, SDK 4–5. The agent's way of attaching (advice woven into Tomcat, Spring and Hibernate methods, `VirtualField` lookups) and native's (a servlet filter, a `DataSource` wrapper, AOP and JDK proxies) end up costing the same 13 µs. Neither shows a separate hotspot.
- **Both allocate ~11% more**, which matches the 10–12% more young GCs in §3. That part of the overhead is paid in GC threads and is not visible in these Java-thread samples.
- The remaining differences between the variants are in non-OTel code (classpath lookup 111–131 µs, application 332–340 µs). In these single runs that is run-to-run variation, not an effect of tracing.

![D15 ablations at 60%: CPU](images/09-ablation-cpu.png)

| D15, 60%, CPU per request (repetition 1, minutes 0–5)¹ | ms | vs baseline | what it tests |
|---|---|---|---|
| baseline | 0.429 | | |
| native | 0.476 | +0.048 (+11.1%) | |
| **native-noexport** (spans created, not exported) | 0.452 | +0.023 (+5.4%) | export costs ~0.025 ms of native's overhead |
| agent | 0.471 | +0.042 (+9.8%) | |
| **agent-noexport** | 0.460 | +0.031 (+7.3%) | export costs ~0.011 ms of the agent's overhead |
| **agent-min** (only the span-producing instrumentations: tomcat, servlet, spring-webmvc, spring-data, hibernate, jdbc; identical traces) | 0.474 | +0.046 (+10.6%) | the agent's other instrumentations save nothing measurable |

¹ The period rule (§8) chose repetition 1. Repetition 2 had no period with flat, normal RSS. For reference, repetition 2's whole window gives export costs of 0.010 ms (native) and 0.031 ms (agent), and agent-min 2.8% below the agent. The export cost and the agent-min difference therefore vary by ±0.01 ms between runs, and only their size is meaningful.

- **H1 (always-on agent instrumentation) is rejected for CPU.** The agent loads 180 instrumentation modules and changes 234 classes, including JDK executors, class loaders, Logback and Hikari's background tasks (D16, [`raw/diag-inventory/inventory.md`](raw/diag-inventory/inventory.md)). Turning off everything except the six span-producing instrumentations (`agent-min`, same traces) does not change CPU per request beyond run-to-run noise (+0.7% in the analysed run, −2.8% in the other). In PetClinic those instrumentations run rarely or do nothing on the request path.
- **H4 (same SDK and exporter) is confirmed.** Export is ~0.01–0.03 ms per request in both, a quarter to a half of the tracing overhead depending on the run. The rest (span creation, attributes, context, instrumentation, extra GC) remains with export off. The profile (D14) puts export at 11 µs in both.
- **H2 (how the code is attached) makes no measurable difference per request**, as shown by the identical instrumentation share in D14.

### 9.2 Fixed costs: the agent brings a general-purpose machine

![D15 ablations at 60%: memory](images/10-ablation-memory.png)

| D17, 20%, Native Memory Tracking, committed MB | baseline | native | agent | native vs baseline | agent vs baseline |
|---|---|---|---|---|---|
| RSS (whole process) | 1,396 | 1,440 | 1,469 | +44 | +73 |
| **JVM-tracked total (NMT)** | 1,327 | 1,356 | 1,382 | **+28** | **+55** |
| Java heap (fixed) | 1,024 | 1,024 | 1,024 | 0 | 0 |
| Class metadata (Class + Metaspace) | 99.5 | 113.6 | 123.9 | +14.1 | +24.4 |
| Code (JIT code cache, committed) | 63.8 | 71.9 | 79.5 | +8.1 | +15.7 |
| Symbols | 19.4 | 22.2 | 23.5 | +2.8 | +4.1 |
| Internal + arena chunks (agent: instrumentation/JVMTI work memory) | 2.3 | 2.3 | 8.3 | 0 | +6.0 |
| Threads, GC, synchronization, modules, NMT itself | 93.8 | 96.6 | 97.2 | +2.8 | +3.4 |
| **Outside the JVM's tracking** (RSS − NMT: malloc arenas, mapped files) | 69 | 84 | 87 | **+15** | **+18** (of which mapped agent jar +10) |

- **The agent's extra memory is its machinery.** It has 10 MB more class metadata and 8 MB more compiled code than native, because the agent's own classes come on top of the same library: ByteBuddy, muzzle checks, matchers and helpers for 180 modules. It also needs 6 MB of instrumentation work memory that native doesn't need at all, and a mapped 20+ MB jar (+10 MB resident). Native's JVM-tracked overhead is about half of the agent's (+28 vs +55 MB).
- **`agent-min` shows how much of this is due to the unused instrumentations.** It is 20 MB smaller in RSS, 3 MB smaller in metaspace, loads 813 fewer classes, and starts 0.5 s and 1.7 CPU-s faster than the full agent (D15). The rest is the agent's fixed cost, whatever is instrumented.
- **Export holds memory, too.** Without export, the live heap is 7–9 MB smaller in both variants (the batch processor's queued spans) and metaspace ~5 MB smaller (exporter classes not loaded).
- **The agent's extra live heap** (+13–17 MB over native in §4) is partly its caches. The profile attributes 6.6% of the agent's allocations to OTel code against 6.1% for native. The remaining part is not attributed in these runs.
- **Native's extra memory outside the JVM's tracking (+15 MB, D17)** explains why native's RSS varies more than its JVM areas. Its JVM-tracked areas are as deterministic as the other variants' (metaspace 111.6 MB in every run). The one native run with +90 MB RSS (§8) is most likely the same kind of native allocation (malloc arenas) grown further. It was not reproduced in D17, so this is not confirmed.

### 9.3 Summary

1. **Per request, native and agent run the same OpenTelemetry code with the same cost** (34 µs of OTel code per request at 6.15 spans, plus ~11% more allocation). The way the library is attached and the agent's extra instrumentations don't change CPU per request measurably (D14, D15).
2. **The fixed costs are the agent's general-purpose machinery**: its own classes, compiled code, instrumentation work memory, a mapped jar, and bytecode transformation at startup (+1.5 s, +4.8 CPU-s over native). Disabling unused instrumentations (`agent-min`) recovers about a third of that (−20 MB, −1.7 CPU-s), not all of it.
3. **Packaging can matter more than either** (§7): 59 extra jars on the class path cost more CPU than all the tracing, but only in applications with request-time classpath lookups.
4. **Export is a quarter to a half of the per-request overhead in both variants.** Sampling or a lower export volume reduces it equally for both.

---

## 10. Comparison with task 01

The agent was measured in both tasks with the same app version, settings and environment. **Task 01's figures are from its final campaign #3 over the whole measure window** (2 runs at 60%, 1 at 20/40%; it had no analysis periods). Task 03's are from the analysis periods.

| Agent vs baseline | Task 01 (whole window) | Task 03 (analysis periods) |
|---|---|---|
| CPU per request, 20 / 40 / 60% | +8.8 / +10.7 / +9.8% | +7.9 / +9.7 / +13.6% |
| RSS, 20 / 40 / 60% | +64 / +58 / +60 MB | +73 / +62 / +45 MB |
| Metaspace | +24 MB | +24 MB |
| Startup, time / CPU | +1.5 s (+41%) / +5.8 s (+60%) | +1.9 s (+63%) / +6.0 s (+68%) |

The agent's overhead reproduces within ~1 point of CPU at 20% and 40%. At 60% the analysis period gives +13.6% (the whole window of both repetitions gives +11.3%, §8). RSS agrees within ~15 MB, metaspace exactly, and startup CPU within 0.2 s. The baseline started faster in this campaign (3.04 vs 3.73 s), which raises the startup percentage.

---

## 11. Limitations

- **One application.** PetClinic has ~6 spans per request and a small set of instrumented libraries. With more instrumented libraries, the agent's fixed costs grow (more matching instrumentations), and so does native's code. The per-span cost (~6–9 µs) is the more portable number.
- **The native variant was built to match the agent's spans** (repository, Hibernate and commit spans written by hand). A typical native setup with only the starter produces 2 of the 6 spans per request and costs less. It also traces much less.
- **One 5-minute period of one run per variant and level.** The ± values are inside-the-period variation and understate the real uncertainty. Differences below ~2.5% CPU and ~20 MB RSS are within the run-to-run variation (§8). A 5-minute period has fewer GCs and latency samples than 15 minutes.
- **The period rule excludes artefacts by definition.** Results describe the variants' steady behaviour. How often such artefacts occur (here: 4 of 18 runs) is itself a finding, and not reflected in the averages.
- **Latency percentiles over a period** are the mean of five 1-minute k6 percentiles, not a percentile over all requests in the period (k6 keeps no per-request data).
- **No CPU limit, WSL2 virtualization, all spans sampled**: as in [task 01](../01-java-agent/results.md#10-limitations).

---

## 12. Practical recommendations

1. **Choose between agent and native for operational reasons, not for CPU.** With the same spans, both cost ~10% CPU per request.
2. **Native saves memory and startup time:** about half of the agent's extra memory (~30 MB RSS, ~23 MB fixed memory, ~15 MB heap), and about four fifths of the agent's extra startup (+0.4 s instead of +1.9 s; +1.2 instead of +6.0 CPU-s). That matters for many small instances, tight memory limits, small CPU limits at startup, or fast scale-out.
3. **Package native OTel as one jar** (or check the class path) if the application does classpath lookups at request time. Template engines, static resource resolution and `getResource()` in filters all do. 59 extra jars cost +20% CPU per request in PetClinic before any span was created (§7).
4. **With the agent, disable the instrumentations the application doesn't need** (`otel.instrumentation.common.default-enabled=false` plus the needed ones). In PetClinic this kept the traces identical and saved ~20 MB RSS and ~1.7 CPU-s of startup, but no per-request CPU (§9.2).
5. **To reduce the per-request cost, reduce what is exported** (sampling, fewer spans). Export is a quarter to a half of the tracing overhead in both variants (§9.1).
6. **Budget for either variant as task 01 recommends:** ~10% more CPU and CPU headroom near saturation, the raised batch export settings above ~2,000 req/s, and readiness probes with the startup margin of the chosen variant.

---

## 13. Data and reproduction

| Data | Content |
|---|---|
| [`raw/final/stable/`](raw/final/stable/) | **The analysis used here**: `windows.md`/`windows.json` (RSS reference levels, best period per repetition, the choice), `comparison.md`, `flatness.txt`, `summary*.json`, all charts |
| [`raw/final/whole-window/`](raw/final/whole-window/) | Reference only, not used for the results: all 18 runs over the whole measure window |
| [`raw/final/runs/`](raw/final/runs/) | Per-run files of all 18 runs |
| [`raw/diag-bundle/`](raw/diag-bundle/) | D11 gate: the one-jar native build at 60% (single 5 + 3 min runs) |
| [`raw/diag-trimmed/`](raw/diag-trimmed/), [`raw/diag-classpath/`](raw/diag-classpath/), [`raw/p1-native/`](raw/p1-native/) | Class-path diagnostics (§7): 134-jar build, native-off, the 152-jar burn-in probe |
| [`raw/traces/`](raw/traces/), [`raw/traces-bundle/`](raw/traces-bundle/), [`raw/traces-agent-min/`](raw/traces-agent-min/) | Trace equivalence (152-jar build, the measured one-jar build, agent-min vs agent) |
| [`raw/diag-d14/`](raw/diag-d14/) | D14: JFR profiles at 60%, CPU and allocation by category (`*/categories.json`), lock sites, `08-cpu-by-category.png` |
| [`raw/diag-ablation/stable/`](raw/diag-ablation/stable/) | D15: ablations at 60% (agent-min, native/agent-noexport) on the analysis period |
| [`raw/diag-inventory/`](raw/diag-inventory/) | D16: what the agent transforms, what the starter activates |
| [`raw/diag-nmt/`](raw/diag-nmt/) | D17: Native Memory Tracking at 20% (`runs/*/nmt.txt`) |
| [`raw/factors/`](raw/factors/), [`raw/factors-check/`](raw/factors-check/) | §14 factor analysis: `factors.md`, `factors.json`, `matrix.log`, `runs/`, `charts/`; trace check of the scenario endpoints. Scripts: [`factors/`](factors/) |

Reproduce: [setup.md](setup.md) (environment, builds), then [`scripts/final.sh`](scripts/final.sh) (= `VARIANTS="baseline;native;agent" REPS=2 DIAG=1 WINDOW=60 campaign.sh final 8600 900 900 "60 40 20"`), then [`scripts/stable-window.sh final 300`](scripts/stable-window.sh). It picks the periods ([`pickwindow.py`](scripts/pickwindow.py): `--rss-step 10 --rss-outlier 30` by default) and re-runs `analyze.py`, `flatness.py`, `plots.py` and `timeline.py` on the chosen runs with `ANALYSIS_WINDOWS` ([`windows.py`](scripts/windows.py)).

## 14. Factor analysis: what drives the overhead, and what doesn't (2026-10-08)

The same question as task 06 asked for Go ([06 results §12](../06-golang-ebpf/results.md#12-detailed-analysis-what-the-overhead-consists-of-and-what-drives-it)): which properties of a request or a deployment change the CPU, RAM and latency cost of native and agent tracing? Method ([tests.md §12](tests.md#12-factor-analysis-user-2026-10-08-block-b-of-a-12-hour-measurement-set)): PetClinic of this task plus a small scenario controller ([`factors/src`](factors/src)) with endpoints whose response size, request size, waiting time, CPU time and number of outgoing calls are set per request; the same baseline / native / agent builds and settings as §2. Every point is a trio baseline → native → agent run back to back (240 s warmup + 240 s measured, analysis on measured minutes 0–3); overhead = variant − baseline of the same trio. 59 runs, 2026-10-08 11:38–20:05, no failures ([`raw/factors/factors.md`](raw/factors/factors.md)).

**Same traces:** for every scenario endpoint, native and agent produce the same span tree with identical attribute keys: 1 SERVER span per request, plus a CLIENT span and the callee's SERVER span per outgoing call (the native build gets its CLIENT span from a small hand-written wrapper, like its other hand-written spans; [`raw/factors-check/`](raw/factors-check/)).

**How exact it is:** the 0 B point was measured first and last; native and agent differed between the two by 1.6 / 0.9 µs of CPU per request. Latency p95 differences scatter by up to ±0.02 ms where no effect is expected, so smaller differences (including the slightly negative ones) mean "no difference". The memory of the traced JVMs varies from run to run by ±40–100 MB (baseline ±15 MB).

### 14.1 The tracing work is a fixed amount per traced operation

![Factors: CPU](images/12-factors-cpu.png)

| Factor (range tested) | CPU: native | CPU: agent | Latency (p50) | Memory |
|---|---|---|---|---|
| Response body (0 B – 64 KB) | **none** (17–20 µs) | **none** (16–17 µs) | none (+0.005–0.01 ms) | none |
| Request body, POST (0 B – 64 KB) | none (18–21 µs) | none (16–20 µs) | none | none |
| Waiting time in the handler (0 – 10 ms) | none (19–20 µs) | none (16–17 µs) | none (+0.01 ms) | none |
| CPU time in the handler (0.1 – 1 ms) | none (19–25 µs) | none (18–19 µs) | none | none |
| Tomcat threads: 20 / 200 fixed / virtual threads (10 ms waiting) | none (22–23 µs) | weak: virtual threads +5 µs (20 → 26 µs) | none | none |
| Request rate (1,000 – 9,000 req/s) | **falls**: 27 → 15 µs | **falls**: 19 → 11 µs | none | none |
| **Outgoing calls per request** (0 – 4) | **strong: +21 µs per call** | **strong: +32 µs per call** | **+0.01–0.04 ms per call** | none |
| **Number of JVMs** (1 vs 4, same total traffic) | per request unchanged (23 µs) | **+41 µs per request with 4 JVMs** (21 → 62 µs) | agent p95 +0.07 ms with 4 JVMs | **per JVM**: native ~37 MB, agent ~40–140 MB each |

- **One span costs ~17–22 µs of CPU in both modes**, whatever the request carries or how long it takes; native and agent are within a few µs of each other, as in §3. Bytes, waiting and the handler's own CPU work are not traced, so they cost nothing extra.
- **Each outgoing call is a traced operation** (a CLIENT span here, plus the callee's SERVER span): native +21 µs, agent +32 µs per call. The agent's extra ~11 µs per call is probably its java-http-client instrumentation (it also propagates the context through the client's executor), against native's thin wrapper.
- **The cost per request falls with the rate** in both modes (−40% from 1,000 to 9,000 req/s) and not because of wake-ups (see 14.2): at a higher rate the batch exporter ships more spans per batch (fixed per-batch work shared by more spans) and the code stays hot in the CPU caches. In percent it falls too (native +18% → +12%), as the baseline's own CPU per request falls less.
- **Several JVMs: the agent has a per-JVM cost, native doesn't.** With 4 JVMs sharing 3,000 req/s, the agent JVMs used +0.11 cores more **user** CPU than one agent JVM (≈ 37 millicores per extra JVM: the agent's background work, such as the batch exporter thread waking every 200 ms and its JIT-compiled code, exists once per JVM), which is +41 µs per request at 750 req/s per JVM. Native's per-request cost stayed at 23 µs. Memory is per JVM in both modes (+37–42 MB per JVM), unlike Go's eBPF (task 06), where one Beyla serves all processes.

### 14.2 Thread wake-ups: small in Java

![Wake-ups](images/14-factors-wakeups.png)

The same check as for Go (06 results §12.2): extra CPU against extra voluntary context switches per request. Native: 20.5 µs fixed + 19.6 µs per extra wake-up; agent: 18.1 µs fixed + 20.4 µs per extra wake-up (14 single-JVM points; largest deviation 6 / 8 µs). The cost of a wake-up is the same as in Go (~20 µs), but **Java's tracing adds almost no wake-ups** (≤ 0.2 per request; Tomcat's thread pool keeps request threads busy instead of parking them as often as Go's scheduler does), so in Java the raw differences already show the tracing work: thin and bold lines in the chart above are close.

### 14.3 Latency

![Factors: latency](images/13-factors-latency.png)

**+0.004–0.014 ms at p50 for one span, in both modes and for every factor**; p95 within ±0.02 ms of the baseline at these loads (≤ 1.2 of 4 cores). Only the outgoing calls add measurably: +0.01–0.04 ms per call at p50 (agent +0.16 ms with 4 calls, native +0.10 ms), and the agent with 4 JVMs (+0.03 ms p50, +0.07 ms p95), following its extra CPU. As in §5 and in Go, the tail grows only when the extra CPU makes requests queue, i.e. near capacity.

### 14.4 Warm-up: how long a Java run needs

![Warm-up](images/11-factors-warmup.png)

Two 20-minute runs at 3,000 req/s (`/scen/payload` 0 B): the baseline's CPU per request is within ±2% of its steady value from ~1.5 min (one +2.3% bucket at minute 5.75), the agent's from minute 3.75; the factor runs' analysis period (minutes 4–7) is +0.6% / +0.2% off the steady value. The agent then steps up by **+3.6% after minute 15** (GC pause rate unchanged at 14 per minute; not investigated). For a small endpoint, **4 min warmup + 4 min measured** (analysis on minutes 0–3) is enough; PetClinic's pages, with much more code to compile, used 15 min in §2, which stays the safe choice for full applications. Long runs can drift by a few % in the agent; compare runs of the same length.

### 14.5 Java vs Go (task 06), per request with one span

| | Java native | Java agent | Go agent (otelc) | Go eBPF (Beyla) |
|---|---|---|---|---|
| Tracing work per incoming request | ~20 µs | ~18 µs | ~18 µs | ~50 µs (43 in the service + 7 Beyla) |
| Per outgoing call | +21 µs | +32 µs | +17 µs | +110 µs |
| Response / request size, waiting, handler CPU | no effect | no effect | no effect | no effect |
| Extra wake-ups added by tracing | ≤ 0.2 per request | ≤ 0.2 | up to 0.7 | up to 1.7 |
| Several processes | memory and agent background work per JVM | | memory per process | memory shared (Beyla) |

The compiled-in tracers (Java native / agent, Go agent) cost about the same per span; eBPF costs ~2.5× per incoming request and ~4–6× per outgoing call because every probed function call traps into the kernel.
