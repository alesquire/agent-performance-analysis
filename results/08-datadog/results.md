# Task 08 — results: Datadog and Dynatrace vs OpenTelemetry

> **Status (2026-10-12): Java 20 / 40% analysed; the gaps between the vendors explained (§6). Running: what drives
> the agents' cost (attributes / bytes / spans per request, tests.md §6). The 60% level (with `dd-real`) is re-run
> later (§5).** Go, .NET, Python follow.

## 1. Java in brief

![Java overhead vs request rate](images/07-java-overhead-vs-rate.png)

| vs no tracing (20% → 40% load) | OTel agent | **Datadog** | **Dynatrace** |
|---|---|---|---|
| **CPU per request** | +7.6% … +8.8% | **+15.1% … +14.9%** | **+28.6% … +29.3%** |
| CPU per request, absolute | +0.033 … +0.037 ms | +0.065 … +0.063 ms | +0.124 … +0.123 ms |
| CPU per span | 5.4 … 6.0 µs (6.15 spans) | 10.2 … 9.8 µs (6.40 spans) | – (own trace model) |
| Latency p50 | +0.017 … +0.024 ms | +0.021 … +0.029 ms | **+0.105 … +0.116 ms (+22…+24%)** |
| Latency p99 | +0.04 … +0.22 ms | +0.01 … +0.24 ms | +0.13 … +0.35 ms |
| **Memory (RSS + metaspace)** | +90 … +92 MB | **+197 … +184 MB** | **+266 … +245 MB** |
| **Startup to first request** (baseline 3.2 s) | +1.9 s | **+1.1 s** | **+5.6 s** |
| Traces exported | every request | every request | **3.5 … 7.7% of requests** (Adaptive Traffic Management) |

1. **Datadog costs about twice the OTel agent's CPU** for the same requests and nearly the same trace volume
   (+4% spans): ~10 µs per span vs ~5.5 µs. **Why** ([§6](#6-why-the-vendors-differ-java)): its background writer
   costs ~21 µs per trace whatever the trace size (OTel ~3 µs); the span-tree difference plays no role.
2. **Dynatrace costs about 3.5× the OTel agent's CPU** although it exports only 4–8% of the traces: it instruments
   every request in full and decides afterwards which to send. Its latency cost is 5× the others' (+0.1 ms per
   request at the median). **Half of it is browser-monitoring HTML parsing** of every page, although nothing is
   injected ([§6](#6-why-the-vendors-differ-java)).
3. **Memory: Datadog +2×, Dynatrace +2.8× the OTel agent.** Both are mostly native memory outside what the JVM
   tracks: Datadog ~120 MB, Dynatrace its native agent ([§6.4](#64-memory-and-startup)).
4. **Startup: Datadog starts fastest of the three (+1.1 s), Dynatrace slowest (+5.6 s**, agent initialisation and
   the tenant connection, the same with every sensor off).
5. **The OTel figures reproduce task 03** at 20 / 40% (CPU per request within 1.5–3%, overhead +7.6 / +8.8% vs +7.9 /
   +9.7%, startup +1.92 vs +1.93 s), so the three vendors can be compared with tasks 01–06.

## 2. CPU

| CPU per request, ms | 20% (1,720 req/s) | 40% (3,440 req/s) |
|---|---|---|
| baseline | 0.4333 | 0.4213 |
| OTel agent | 0.4662 (+7.6%) | 0.4582 (+8.8%) |
| Datadog | 0.4987 (+15.1%) | 0.4842 (+14.9%) |
| Dynatrace | 0.5574 (+28.6%) | 0.5447 (+29.3%) |
| GC pauses (count), baseline / OTel / Datadog / Dynatrace | 161 / 177 / 175 / 192 | 328 / 360 / 342 / 390 |

- **Same overhead at both levels** for every vendor: a fixed cost per request, as found in tasks 03 / 06.
- **Allocation**: OTel and Datadog add ~9–10% young GCs (span objects in the heap); Dynatrace +19% even with little
  extra live heap.
- The repetitions agree within 0.5–2% at both levels (all 16 runs flat, 0 failed or dropped requests).

## 3. Memory

| 20% load, MB vs baseline | OTel agent | Datadog | Dynatrace |
|---|---|---|---|
| RSS + metaspace | +90 | +197 | +266 |
| Java heap, live after GC | +23 | +21 | **+3** |
| Metaspace + class space | +24 | +20 | +16 |
| JIT code cache | +9 | +9 | +6 |
| Mapped files (agent jars / libraries) | +10 | +9 | **+25** |
| Loaded classes | +4,900 (+23%) | +4,400 (+21%) | +930 (+4.5%) |

- **Dynatrace keeps its state outside the JVM** (native agent: few extra classes, almost no heap) but needs the most
  memory in total.
- **Datadog's extra ~100 MB over OTel** is mostly anonymous native memory (RSS grows more than heap + metaspace).

## 4. Trace content and volume

Details: [tests.md §2](tests.md#2-variants-and-trace-content-done), [`raw/traces-java/semantic.md`](raw/traces-java/semantic.md).

| Per request (k6 mix) | OTel agent | Datadog | Dynatrace |
|---|---|---|---|
| Spans | 6.15 | 6.40 | not comparable locally |
| Span attributes / bytes | 43 / 1,384 B | 57 / 1,292 B without internal tags; 115 / 3,324 B with them | – |
| Same meaning as OTel (matched spans): keys / values | – | 81% / 100% | – |
| Exported | 100% | 100% | 3.5–7.7% |

[Dynatrace kept share per run](raw/final/dt-share.md): 20% 5.7 / 7.7%, 40% 4.0 / 3.5% (≈ 6,000–8,000 traces per
minute; 1,000 per minute in the first minutes of a new tenant).

## 5. The 60% level (to be re-run)

Gate and 60% runs (2026-10-10 16:01–22:04) were disturbed: CPU per request of the same variant varied by up to 14%
between runs (baseline 0.4423–0.5032 ms vs task 03's 0.4153), in step with host load; 0 of 12 runs strictly flat.
The night levels (20 / 40%) are flat and reproduce task 03. Data kept in [`raw/final/`](raw/final/) and
[`raw/gate/`](raw/gate/) (gate verdict: [`gate.md`](raw/gate/gate.md)); the 60% numbers are not used. To re-run:
all 5 variants × 2 at a quiet time (~5 h).

## 6. Why the vendors differ (Java)

Rule (task.md): differences > 25% must be explained. Method: ablation ladders per vendor, CPU profiles, a single-span
endpoint, Native Memory Tracking — 27 runs at 40% (3,440 req/s), 10 + 5 min, 2026-10-11 23:03 → 05:55
([tests.md §5](tests.md#5-explaining-the-java-differences-plan), data [`raw/explain1/`](raw/explain1/runs.md)).
Reference = the "agent loaded, switched off" runs (0.416 ms per request; the night's first baseline run, 0.399 ms, was
low). Run-to-run noise of a step: ±0.004–0.006 ms.

### 6.1 In brief

![Where the extra CPU goes](images/03-java-cpu-causes.png)

| Extra CPU per request, ms | Total | Where it goes |
|---|---|---|
| OTel agent | **+0.028** | creating spans +0.022, export +0.006 |
| Datadog | **+0.047** | OTel's work + **0.013 in its background writer** + 0.007 in the request threads |
| Dynatrace | **+0.118** | **browser-monitoring HTML parsing 0.060**, JDBC sensor 0.018, the rest of its tracing ~0.04 |

- **Datadog's extra is a cost per trace, not per span.** Its writer thread costs ~21–24 µs per trace for 2 spans
  and for 6.4 spans alike; OTel's export costs ~3 µs for 1 span and ~9 µs for 6 spans.
- **Dynatrace's extra is inside the request** (synchronous), so it is also its latency: switching browser
  monitoring off halves both the CPU and the p50 cost.
- **Not the cause**: span trees (equal trees keep the gap), Datadog's query-string obfuscation and extra
  propagation formats (within noise), Dynatrace's optional sensors (≈ 0).

### 6.2 Datadog vs OTel

| ms per request (40%) | CPU | vs reference | request threads | background (writer / export) | spans |
|---|---|---|---|---|---|
| reference (agent off) | 0.416 | – | 0.409 | 0.000 | – |
| OTel, spans not exported | 0.438 | +0.022 | 0.431 | 0.000 | 0 |
| OTel | 0.444 | +0.028 | 0.427 | 0.009 | 6.15 |
| Datadog | 0.463 | +0.047 | 0.434 | **0.022** | 6.40 |
| OTel, no Hibernate spans | 0.448 | +0.032 | 0.432 | 0.007 | 4.40 |
| Datadog, no spring-web spans (= same tree) | 0.468 | +0.052 | 0.440 | **0.020** | 4.40 |
| Datadog, only needed integrations | 0.470 | +0.054 | 0.441 | 0.022 | 6.40 |
| Datadog, 2 propagation formats (as OTel) | 0.473 | +0.056 | 0.442 | 0.022 | 6.40 |
| Datadog, no query-string obfuscation | 0.460 | +0.044 | 0.433 | 0.020 | 6.40 |

![Background CPU per trace](images/04-java-cost-per-trace.png)

**Single-span endpoint** (`/scen/payload`, 3,000 req/s, baseline 0.150 ms; Datadog adds its controller span = 2):

| | CPU | vs baseline | request threads | background |
|---|---|---|---|---|
| OTel | 0.166 | +0.016 (+11%) | +0.013 | 0.003 |
| Datadog | 0.203 | **+0.053 (+35%)** | +0.028 | **0.024** |
| Dynatrace | 0.235 | **+0.085 (+57%)** | +0.080 | 0.004 |

- **Background**: Datadog's writer costs ~0.022 ms per request with 6.4 spans and ~0.024 with 2: **≈ 21–24 µs per
  trace, almost independent of its size**. Profile ([`profile-dd.md`](raw/explain1/profile-dd.md)): the hand-over of
  every finished trace to the writer with a thread wake-up (`offerAndWakeup` 2.6% + `parkUntilNext` 0.9% of app
  CPU), msgpack serialization and HTTP (~1.5%). OTel batches spans and wakes its exporter every 200 ms.
- **Request threads**: Datadog +0.007–0.009 over OTel (span context and tag maps per span, query obfuscation 0.6%).
- **Consequence**: Datadog's overhead is largest on light requests (single span: +35% vs OTel +11%) and shrinks
  relative to the work per request.

### 6.3 Dynatrace

![Dynatrace, one switch at a time](images/05-java-dynatrace-switches.png)

| ms per request (40%) | CPU | vs reference | p50, ms |
|---|---|---|---|
| reference (agent off) | 0.416 | – | 0.474 |
| Dynatrace, every sensor off (agent loaded) | 0.419 | +0.003 | 0.477 |
| Dynatrace, as shipped | 0.534 | **+0.118** | 0.586 (+0.112) |
| … browser monitoring off (`RUM_CAPTURING`) | 0.474 | +0.058 | 0.526 (+0.052) |
| … JDBC sensor off | 0.516 | +0.100 | 0.565 (+0.091) |
| … optional sensors off (threading, exceptions, request attributes, log enrichment, OTel / OpenTracing bridges) | 0.542 | +0.126 | 0.592 |

- **Browser monitoring (real user monitoring)**: Dynatrace wraps every HTML response writer and parses the page
  character by character to find where to inject its JavaScript tag. PetClinic serves HTML, no web application is
  configured, nothing is injected (pages byte-identical) — the parsing still costs **0.060 ms per request, half of
  Dynatrace's CPU and latency overhead**. JSON / binary APIs do not pay it.
- **JDBC sensor** (SQL capture and normalization): 0.018 ms for ~4 queries per request.
- **The rest (~0.04 ms)**: request tracing itself (PurePath with timing and CPU time per node), mostly in the
  native agent (`liboneagentjava.so`, 5% of app CPU in the [profile](raw/explain1/profile-dt.md)). On the
  single-span endpoint (no HTML, no SQL) Dynatrace still costs +0.080 ms in the request threads.
- Profile shares of app CPU: OTel 6.5%, Datadog 10.8%, Dynatrace 17.7% (measured: 6.3 / 10.2 / 22%; the profile
  misses part of Dynatrace's work, e.g. Tomcat writes made through its wrapper).

### 6.4 Memory and startup

![Extra memory split](images/06-java-memory-split.png)

| vs baseline | OTel | Datadog | Dynatrace |
|---|---|---|---|
| RSS | +77 MB | **+158 MB** | **+240 MB** |
| JVM-tracked memory (NMT committed) | +48 MB | +34 MB | – |
| **Outside what the JVM tracks** | ~+20 MB | **~+120 MB** | native agent (24 MB library + its heap) |
| Agent loaded, switched off | +14 MB | +37 MB | **+120 MB** |
| Startup | +1.6 s | +0.8 s | **+4.0 s** (all sensors off: +4.1 s) |

- **Datadog's extra memory is native** (allocated outside the Java heap, metaspace and other JVM pools); which
  component allocates it is not identified (no native library mapped besides its jar).
- **Dynatrace needs +120 MB and +4 s just by being loaded**; its startup cost does not depend on the sensors.

## 7. Method

As task 03: 15 min warmup + 15 min measure per run, fresh JVM, open-model k6 at a fixed rate, 2 repetitions
interleaved; one most-stable 5-min period per level (here r1 at both levels,
[`raw/final2040/stable/windows.md`](raw/final2040/stable/windows.md)); CPU from the app cgroup; startup = mean of all
runs of a variant. Full tables: [`raw/final2040/stable/comparison.md`](raw/final2040/stable/comparison.md).
