# Task 08 — results: Datadog and Dynatrace vs OpenTelemetry

> **Status (2026-10-11): Java, 20% and 40% load analysed. The 60% level (and with it `dd-real`, the real Datadog
> Agent) is re-run later: in this session it was disturbed by host activity (§5).** Go, .NET, Python follow.

## 1. Java in brief

![Java overhead](images/01-java-overhead.png)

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
   (+4% spans): ~10 µs per span vs ~5.5 µs.
2. **Dynatrace costs about 3.5× the OTel agent's CPU** although it exports only 4–8% of the traces: it instruments
   every request in full and decides afterwards which to send. Its latency cost is 5× the others' (+0.1 ms per
   request at the median).
3. **Memory: Datadog +2×, Dynatrace +2.8× the OTel agent.** Dynatrace's extra memory is mostly outside the Java heap
   (its native agent); Datadog's is in the heap and native memory alike.
4. **Startup: Datadog starts fastest of the three (+1.1 s), Dynatrace slowest (+5.6 s**, it connects to the tenant
   before the app runs).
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

## 6. Method

As task 03: 15 min warmup + 15 min measure per run, fresh JVM, open-model k6 at a fixed rate, 2 repetitions
interleaved; one most-stable 5-min period per level (here r1 at both levels,
[`raw/final2040/stable/windows.md`](raw/final2040/stable/windows.md)); CPU from the app cgroup; startup = mean of all
runs of a variant. Full tables: [`raw/final2040/stable/comparison.md`](raw/final2040/stable/comparison.md).
