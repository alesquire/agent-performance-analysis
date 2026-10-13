# Task 08 — results: Datadog and Dynatrace vs OpenTelemetry

> **Status (2026-10-13): Java complete — 20 / 40 / 60% (2 repetitions at 60%), Dynatrace with browser monitoring off,
> driver sweep (2 repetitions), rate series, memory and startup series. The gaps between the vendors are explained
> (§5b–§6). Go: §8.** .NET, Python follow.

## 1. Java in brief

![Java overhead vs request rate](images/07-java-overhead-vs-rate.png)

| vs no tracing (20% → 40% → 60% load) | OTel agent | **Datadog** | **Dynatrace** | Dynatrace, RUM off |
|---|---|---|---|---|
| **CPU per request** | +7.6 → +8.8 → +12.0% | +15.1 → +14.9 → **+10.1%** | **+28.6 → +29.3 → +30.5%** | +9.6 → +10.5 → +19.7% |
| Latency p50 | +4 → +5 → +16% | +4 → +6 → +10% | **+22 → +24 → +97%** | +7 → +8 → +32% |
| **Memory (RSS + metaspace)** | +90 → +92 → +115 MB | +197 → +184 → +143 MB | +266 → +245 → +241 MB | +237 → +239 → +217 MB |
| **Startup to first request** (baseline 2.8 s, 5 cold starts) | +1.8 s | **+1.2 s** | **+4.8 s** | – |
| Traces exported | every request | every request | **3.5 … 7.7% of requests** (Adaptive Traffic Management) | same |
| CPU per span (20 / 40%) | 5.4 … 6.0 µs (6.15 spans) | 10.2 … 9.8 µs (6.40 spans) | – (own trace model) | – |

Percentages are vs the baseline of the same level and period (one most-stable 5-min period per level, r1). At 60% the
second repetition differs by up to ±5 points ([§5](#5-the-60-level-5160-reqs)), so read 60% as ±3 points.

1. **Datadog costs about twice the OTel agent's CPU at 20 / 40% and the same at 60% (within noise)** for the same
   requests and nearly the same trace volume (+4% spans). **Why** ([§5b–§6](#5b-what-drives-the-cost-attributes-bytes-spans-sweep-3000-reqs)):
   a fixed cost per traced request (≈ 56 vs ≈ 16 µs on a one-span endpoint): +15 µs more on the request threads,
   +14…22 µs more in the writer thread (one wake-up per trace, falls with the rate), query obfuscation 6 µs.
   The span-tree difference plays no role, per-span and per-attribute costs are about equal.
2. **Dynatrace costs about 3.5× the OTel agent's CPU** although it exports only 4–8% of the traces: it instruments
   every request in full and decides afterwards which to send. Its latency cost is 5× the others' (+0.1 ms per
   request at the median). **Half of it is browser-monitoring HTML parsing** of every page, although nothing is
   injected ([§6](#6-why-the-vendors-differ-java)).
3. **Memory: Datadog +1.6…2×, Dynatrace +2.1…2.8× the OTel agent.** Both are mostly native memory outside what the JVM
   tracks. **Datadog's native memory is mostly glibc malloc arenas** (`MALLOC_ARENA_MAX=2` removes 96 of its 158 MB,
   [§6.4](#64-memory-and-startup)); Dynatrace's is its native agent. RUM off saves no memory.
4. **Startup: Datadog starts fastest of the three (+1.2 s), Dynatrace slowest (+4.8 s**, agent initialisation and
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

## 5. The 60% level (5,160 req/s)

Quiet host (runs 2026-10-12 13:00 → 2026-10-13 01:50): all 12 runs flat (CPU SD ≤ 1.1%), baseline 0.4166 ms = the
agent-off reference (0.416), so the 20 / 40% figures stand. Chosen period r1, minutes 1–6
([`raw/final60/stable/`](raw/final60/stable/comparison.md); RSS outlier limit 60 MB instead of 30: the RSS of the
same variant differs between repetitions by up to 111 MB, `dd-real` 1452 vs 1563 MB).

| CPU per request vs same-repetition baseline | OTel agent | Datadog | Datadog + real Agent | Dynatrace | Dynatrace, RUM off |
|---|---|---|---|---|---|
| chosen period (r1) | +12.0% | +10.1% | +14.2% | +30.5% | +19.7% |
| whole run r1 / r2 | +11.4 / +17.5% | +10.0 / +14.9% | +14.9 / +11.9% | +30.9 / +34.7% | +18.5 / +14.7% |
| absolute r1 / r2, ms (baseline 0.418 / 0.403) | 0.466 / 0.473 | 0.460 / 0.463 | 0.481 / 0.451 | 0.547 / 0.542 | 0.496 / 0.462 |
| Latency p50 (r1 / r2) | +15 / +21% | +10 / +12% | +32 / +8% | **+92 / +75%** | +29 / +14% |

- **At 60% OTel and Datadog cost the same within noise** (absolute 0.466 / 0.473 vs 0.460 / 0.463 ms; the
  percentages move with the baseline, which itself differs by 3.7% between repetitions). The earlier reading "Datadog
  drops below OTel" is not supported; what holds: Datadog's *extra* cost per request falls with load (+15% → +10%),
  the writer wakes less often (§5c).
- **Real Datadog Agent adds ≈ 0…4 points** on the application host (+0.017 ms in r1, −0.01 in r2: not separable).
- **Dynatrace +31…35%, reproducible. RUM off saves 11…20 points** of CPU and half of the latency cost.
- Tails grow for every variant at 60% (baseline p99 1.6–1.8 ms): p99 gaps are mostly queueing, read them with p50.

## 5b. What drives the cost: attributes, bytes, spans (sweep, 3,000 req/s)

![Sweep](images/08-java-sweep.png)

Extra CPU per request vs baseline of the same point, µs (baseline ≈ 138–154 µs; 5 min per point, two repetitions
[`raw/sweep1/`](raw/sweep1/sweep.md), [`raw/sweep2/`](raw/sweep2/sweep.md); chart: line = r1, hollow = r2):

| Driver | OTel agent r1 / r2 | Datadog r1 / r2 |
|---|---|---|
| **Default span(s), nothing added** (OTel 1 span / 15 attributes; Datadog 2 spans / 34 + 12) | – / **15.4** (r1 point lost, fit ≈ 17) | **56.2 / 55.2** |
| per attribute added to the span (64 B) | 0.60 / 0.66 µs | 0.31 / 0.37 µs |
| 10 attributes of 2 KB each (total extra) | 49 / 43 µs | 120 / 117 µs |
| per extra span (≈ 1 µs of work inside), 1 → 20 spans | 0.95 / 1.25 µs | 0.59 / 1.17 µs |
| median latency, default span(s) | +8 µs | +11 µs |

- **Repeatable:** the two repetitions agree within ±4 µs per point (≈ 5%); the span slopes differ more (the 5-span
  point was not repeated): read them as ≈ 1 µs per span for both agents.
- **The gap between the agents is a fixed per-request cost, and the profile shows where** (`/scen/payload`, 3,000 req/s,
  5 min async-profiler; [`raw/scen2/`](raw/scen2/)). The application part is identical (157 µs vs 157 µs); the whole
  difference is in the vendor's own frames. Profile shares × the run's CPU per request (the profiler adds ~2–4%);
  only the first three rows are direct profile figures:

| µs per request | OTel | Datadog |
|---|---|---|
| total CPU (baseline 151) | 172 | 206 |
| vendor code (share of app CPU) | **14 µs (8.3%)** | **48 µs (23.3%)** |
| of which: hand-off of the trace to the writer thread (`offerAndWakeup` 15.5 + `parkUntilNext` 5.5) | ≈ 3 (background threads, explain1) | **21** |
| URL query-string obfuscation (`QueryObfuscator`; this endpoint has `?bytes=0`) | ~0.4 (sanitizer) | **6** |
| serialization (`FlushingBuffer`, UTF-8 cache, msgpack writer) | not itemised | 3.9 |
| tags, span / context objects, rest | not itemised | 17 (residual) |

- **Not a measurement error:** three independent routes (sweep, explain1 single-span, profile) give +45…56 µs vs +13…26.
- The second span is cheap: Datadog with its controller span off (1 span like OTel) 0.1956 vs 0.2027 ms, ≈ 7 µs.
- **Big values hit Datadog 2.5× harder than OTel** (2 KB × 10 attributes: +117…120 vs +43…49 µs): serialization
  and obfuscation work scales with bytes.

## 5c. Rate series: does the cost per request fall with load?

![Rate series](images/09-java-rate-series.png)

Single-span endpoint, 5 + 5 min per point ([`raw/scenrate/`](raw/scenrate/runs.md); 3,000 req/s from explain1).

| µs per request over baseline | 1,000 | 3,000 | 6,000 | 9,000 req/s |
|---|---|---|---|---|
| OTel: total (request threads / background) | 22 (16 / 5) | 16 (13 / 3) | 16 (13 / 3) | 16 (13 / 3) |
| **Datadog: total** (request threads / background) | **60 (34 / 27)** | **53 (28 / 24)** | **47 (28 / 19)** | **45 (28 / 17)** |
| gap Datadog − OTel | 38 | 37 | 31 | 29 |

- **Confirmed in part:** Datadog's writer thread costs 27 → 17 µs per request as the rate rises (fewer wake-ups per
  trace), OTel's stays ≈ 3. The request-thread cost is constant (Datadog 28 vs OTel 13 µs).
- **A fixed gap of ≈ 29 µs remains at 9,000 req/s**: ≈ 15 µs on the request threads (two spans, ~46 tags, propagation)
  and ≈ 14 µs in the writer (serialization, per-trace work).
- Query-string obfuscation off (3,000 req/s): 0.1971 vs 0.2027 ms = **−6 µs**, as the profile said.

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
| **`MALLOC_ARENA_MAX=2`** (40%, 15 min) | not run | **+158 → +78 MB** | not run |
| Datadog trace protocol v0.5 (compact) | – | RSS +47 MB *more* (1589 vs 1542) | – |

- **Datadog's extra native memory is mostly glibc allocator arenas** (96 of 158 MB gone with 2 arenas; the baseline
  itself loses only 16 MB; CPU unchanged, 0.468 vs 0.463 ms). The same setting was **not** tried with the OTel agent,
  so "Datadog needs more arenas than OTel" is not proven; its RSS varies by ±50 MB between identical runs.
- **Dynatrace needs +120 MB and +4 s just by being loaded**; its startup cost does not depend on the sensors.

**Startup** (5 cold starts each, 5 s of load, [`raw/startup/startup.json`](raw/startup/startup.json)):

| | baseline | OTel agent | Datadog | Dynatrace |
|---|---|---|---|---|
| Ready, s (mean ± SD) | 2.81 ± 0.03 | 4.59 ± 0.05 | 3.97 ± 0.03 | **7.57 ± 0.37** |
| Extra vs baseline | – | +1.8 s | +1.2 s | +4.8 s |
| Startup CPU, s | 8.2 | 14.0 | 12.1 | 9.9 |

## 7. Method

As task 03: 15 min warmup + 15 min measure per run, fresh JVM, open-model k6 at a fixed rate, 2 repetitions
interleaved; one most-stable 5-min period per level (here r1 at both levels,
[`raw/final2040/stable/windows.md`](raw/final2040/stable/windows.md)); CPU from the app cgroup; startup = mean of all
runs of a variant. Full tables: [`raw/final2040/stable/comparison.md`](raw/final2040/stable/comparison.md),
[`raw/final60/stable/comparison.md`](raw/final60/stable/comparison.md); Dynatrace RUM off at 20 / 40% (r1) analysed in the same
periods as the other variants ([`raw/norum2040/`](raw/norum2040/comparison.md)). Sweep, rate series and profiles: 5 + 5 min,
3,000 req/s unless stated, `DIAG=1`; setups in [`tests.md`](tests.md) §5–§8. Charts follow the rules: linear axes, Y from 0 unless negative values.

## 8. Go: Datadog and Dynatrace against the OTel compile-time agent

### 8.1 In brief

![Go overhead vs request rate](images/02-go-overhead-vs-rate.png)

OpenTelemetry's Go "agent" (`otelc`), Datadog's (Orchestrion) and Dynatrace's (OneAgent) all work on the unchanged
service source: the first two rewrite it while `go build` runs, Dynatrace patches the running binary. Same service as
task 04 (product-catalog, gRPC + PostgreSQL, 2 spans per request), capacity 39,000 req/s.

| Go vs baseline, 20% → 40% → 60% load | OTel agent | **Datadog** | **Dynatrace** |
|---|---|---|---|
| **CPU per request** | +8.9 → +10.4 → +10.2% | +12.4 → +13.4 → +12.2% | **+17.4 → +20.2 → +22.5%** |
| CPU per request, absolute | +24.5 → +17.5 → +12.8 µs | +34.2 → +22.7 → +15.3 µs | +48.0 → +34.2 → +28.0 µs |
| CPU per span | 12.3 → 8.8 → 6.4 µs | 17.1 → 11.3 → 7.6 µs | – |
| Latency p50 | +2 → +5 → +17% | +6 → +5 → +6% | +2 → +4 → **+102%** |
| Latency p99 | +8 → +53 → +69% | +8 → +67 → +76% | +54 → +158 → **+513%** (+13.6 ms) |
| **Memory (RSS)** | +10 → +11 → +12 MB | **+38 → +44 → +44 MB** | **+40 → +41 → +57 MB** |
| **Startup to first request** | none | none | **+4.6 → +4.0 → +3.6 s** |
| Spans exported per request | 2 | 2 (1.997) | not counted (tenant) |
| Binary | 27.7 MB (+9 MB) | 34.9 MB (+16 MB) | unchanged (patched at run time) |

1. **Datadog costs ~1.3× the OTel agent's CPU** (+12…13% vs +9…10%), the same tracing work in a heavier tracer: ≈ 2–4 µs
   per span more. The gap is far smaller than in Java (2× at 20 / 40%). **Why:** §8.5.
2. **Dynatrace costs ~2× the OTel agent's CPU** (+17…23%) and **breaks down near capacity**: at 60% load it needs 3.6 of the 4
   vCPUs (baseline 2.9), so p50 doubles and p99 grows ×6 (+13.6 ms); its CPU grows with load (+17 → +23%).
3. **Memory: Datadog and Dynatrace need 4–5× the OTel agent's extra** (+38…57 MB vs +10…12 MB on a 25–34 MB service).
4. **Startup: only Dynatrace has one**: +3.6…4.6 s before the first request (its agent loads and fetches configuration from the
   tenant), 123 ms of startup CPU vs 6 ms. Orchestrion and `otelc` do their work at build time.
5. **The OTel agent reproduces task 04**: +8.9…10.4% vs +9.5…10.7%, RSS +10…12 vs +10…14 MB.

### 8.2 What was compared

| | OTel agent (`otelc`) | Datadog (Orchestrion) | Dynatrace (OneAgent) |
|---|---|---|---|
| Injection | at build: `otelc go build` | at build: `orchestrion pin` + `orchestrion go build`, dd-trace-go v2.11.1 | at run time: `LD_PRELOAD=liboneagentproc.so` patches the binary |
| Go version | 1.27.1 | 1.27.1 | **1.26.3**: 1.27.1 and even 1.26.9 are rejected ("unsupported Go version, runtime metadata unavailable", restricted mode, no tracing); 1.26.0 and 1.26.3 are injected |
| Baseline for the comparison | `baseline` (1.27.1) | `baseline` | `baseline126` (same source, Go 1.26.3; CPU / latency / RSS equal to `baseline` within 0.3%) |
| Traces | collector, OTLP | collector's `datadog` receiver → `nop` | the tenant (no local sink), as shipped |

Trace content: [`model.md`](model.md) §2 (same two spans per request; Datadog 49 attributes per request against OTel's 13).

### 8.3 Method and reproducibility

Task 04's harness (k6 open model, 4 vCPUs for the service, PostgreSQL, 10 min warmup + 15 min measure), 5 variants × 20 / 40 / 60%,
repetition 1 at all levels, repetition 2 at 60% (40%: the Dynatrace run was cut by the time limit, repetition 2 not used there).
One most-stable 5-min period per level ([`raw/go/stable/windows.md`](raw/go/stable/windows.md): r1 at 20 / 40%, r2 at 60%,
because r1's Dynatrace RSS differed by 33 MB). All runs flat (CPU SD ≤ 0.5%). Repetitions at 60% agree within 0.2% (CPU per
request: OTel 0.1377 / 0.1379, Datadog 0.1404 / 0.1405, Dynatrace 0.1543 / 0.1542, baseline 0.1252 / 0.1251 ms).
Tables: [`raw/go/stable/comparison.md`](raw/go/stable/comparison.md).

### 8.4 Memory and startup

| 40% load, MB | baseline | OTel agent | Datadog | Dynatrace |
|---|---|---|---|---|
| RSS | 28.9 | 40.3 (+11) | 72.8 (+44) | 70.3 (+41) |
| of which anonymous | 16.2 | 20.9 | **56.1** | 30.1 |
| of which file-mapped | 12.0 | 17.4 | 14.2 | **38.8** |
| Live heap after GC | 4.0 | 6.7 | **16.4** | 4.4 |
| GC cycles per s | 48 | 66 | **22** | 48 |
| Threads | 12 | 12 | 13 | 21 |

- **Datadog keeps ~12 MB more live data** (tracer buffers) and so its GC runs half as often (22 vs 48 cycles/s): its heap goal is
  35 MB against 9 MB. This lowers its CPU slightly (GC share of CPU 2.7% vs 4.8%) and costs the memory.
- **Dynatrace's 41 MB are mostly file-mapped** (its 39 MB agent libraries) and 9 extra threads.

### 8.5 Why the gaps

Explanation runs at 40% load (7 runs, 300 + 300 s; [`raw/go-explain/`](raw/go-explain/runs.txt)), CPU profiles of the OTel agent and Datadog
(pprof, 120 s; [`cpu-*-flat.txt`](raw/go-explain/)).

| 40% load, µs per request over baseline (168.7 µs) | OTel agent | Datadog |
|---|---|---|
| Tracer built in, **switched off** (`OTEL_SDK_DISABLED`, `DD_TRACE_ENABLED=false`) | **+10.0 (+5.9%)** | +4.8 (+2.8%) |
| **Tracing work** (spans, attributes, export) | +9.6 | **+18.5** |
| Total | +19.6 (+11.6%) | +23.3 (+13.8%) |
| Profile: tracer core, µs per request | OTel SDK + API **12.4** (sdk/trace 10.2, exporter 3.0) | `ddtrace/tracer` **25.2** (StartSpan 16.9, tag setting 10.5, sampling 4.3, flush + encoding 4.2) |
| RSS over baseline (switched off) | +10.2 (+5.5) | **+39.4 (+13.1)** |
| Live heap · GC cycles per s (baseline 4.0 MB · 46) | 6.7 MB · 67 | **16.2 MB · 22** |

1. **Datadog's tracing work is 2× the OTel agent's** (18.5 vs 9.6 µs per request; the profile: tracer core 25 vs 12 µs), **but the OTel agent's
   build-time hooks cost 2× Datadog's even with the SDK off** (+10 vs +5 µs: the wrappers and context plumbing `otelc` puts into
   gRPC, `database/sql` and the runtime). Net: Datadog is only ~1.2× the OTel agent's total (+23 vs +20 µs).
   (Subsets of the profile overlap: StartSpan contains tag setting.)
2. **Datadog's memory is its tracer's working set**: 16 MB live heap (span and trace buffers, caches) against 4 MB, so the GC
   target is 34 MB (baseline 9) and the GC runs half as often, which saves ~5 points of CPU (GC 2.7% vs 7.6% of the app's CPU
   with the OTel agent). Merely linking the tracer costs +13 MB (binary +16 MB, initialisation).
3. **Dynatrace** cannot be profiled the same way (no source access, no pprof). What the data shows: its steady-state CPU is
   +17…23%, **startup is what costs time** (4 s and 123 ms of CPU before the first request: agent initialisation and
   configuration from the tenant), 39 MB of mapped agent libraries and 9 more threads; at 60% load it needs 3.6 of the 4 vCPUs,
   which makes requests queue (p50 ×2, p99 ×6): a consequence of its CPU cost near capacity, not a separate effect (inferred, not
   tested with a lower-load repetition).
