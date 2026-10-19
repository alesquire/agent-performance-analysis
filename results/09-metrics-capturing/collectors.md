---
title: "Task 09 collectors: VMAgent against the OTel Collector"
role: "comparison of VMAgent and the OTel Collector for metrics collection: conclusion for 1,000 processes per instance (hardware, features, operation), details, measured tests C1 to C10, explanations (remote-write protocol, scope labels), hypotheses"
task: 09-metrics-capturing
covers: [CPU, memory, bytes to the store, relabeling, outage behaviour, churn, scrape interval, push vs pull, features, sizing for 1,000 processes]
keywords: [VMAgent, OTel Collector, remote write, relabeling, scrape, sizing, outage, churn]
related: [results.md, tests.md, setup.md]
---

# Task 09 — collectors: VMAgent vs OTel Collector for metrics collection

*VMAgent v1.154.0, OTel Collector 0.162.0 (slim build; contrib build where noted). Measured 2026-10-16 / 17: 86 collector runs, 78 + 9 application runs, 6 diagnostic runs. Cost of the application scenarios: [results.md](results.md). Environment: [setup.md](setup.md). Tests: [tests.md](tests.md). Scripts: `scripts/coll/`, raw data: `raw/coll/`.*

## Contents

- [1. Conclusion for the target infrastructure](#1-conclusion-for-the-target-infrastructure)
  - [1.1 Hardware: what one instance needs for 1,000 processes (30 s scrape interval)](#11-hardware-what-one-instance-needs-for-1000-processes-30-s-scrape-interval)
  - [1.2 One process or two](#12-one-process-or-two)
  - [1.3 Features, with relabeling in front](#13-features-with-relabeling-in-front)
  - [1.4 What each tool costs in operation, in one table](#14-what-each-tool-costs-in-operation-in-one-table)
  - [1.5 Not measured, and what it would take](#15-not-measured-and-what-it-would-take)
- [2. What was run](#2-what-was-run)
- [3. Features (documented; what the tests showed is in the last column)](#3-features-documented-what-the-tests-showed-is-in-the-last-column)
- [4. Method](#4-method)
- [5. Results](#5-results)
  - [C1. Series scale, scrape every 30 s](#c1-series-scale-scrape-every-30-s)
  - [C11. Collector without processors](#c11-collector-without-processors)
  - [C3. OTLP push vs scrape](#c3-otlp-push-vs-scrape)
  - [C6. Store outage (20,000 series, 30 s; the store answers 503 from minute 5 to minute 10)](#c6-store-outage-20000-series-30-s-the-store-answers-503-from-minute-5-to-minute-10)
  - [C2. Scrape interval (20,000 series)](#c2-scrape-interval-20000-series)
  - [C7. Relabeling (20,000 series, scrape relabeling in both tools)](#c7-relabeling-20000-series-scrape-relabeling-in-both-tools)
  - [C7z. Collector `filter` processor, anchored regex (drops half)](#c7z-collector-filter-processor-anchored-regex-drops-half)
  - [C7x. Collector processors (filter / transform) instead of scrape relabeling](#c7x-collector-processors-filter--transform-instead-of-scrape-relabeling)
  - [C5. Churn (20,000 series, 10 min)](#c5-churn-20000-series-10-min)
  - [C4. Number of targets (200,000 series in total)](#c4-number-of-targets-200000-series-in-total)
  - [C8. Protocol vs data (20,000 series)](#c8-protocol-vs-data-20000-series)
  - [C10. Contention with traces (Go service at 40%, 15,600 req/s, 200,000 extra series, 3 repetitions)](#c10-contention-with-traces-go-service-at-40-15600-reqs-200000-extra-series-3-repetitions)
- [6. Reading the results](#6-reading-the-results)
  - [Why do VMAgent and the Collector send different amounts to the store? (question of task.md, diagnostic D1)](#why-do-vmagent-and-the-collector-send-different-amounts-to-the-store-question-of-taskmd-diagnostic-d1)
- [7. Hypotheses](#7-hypotheses)
- [8. Which tool when](#8-which-tool-when)
- [9. Limits](#9-limits)

## 1. Conclusion for the target infrastructure

*Target: about **1,000 monitored and traced processes per VMAgent or Collector instance**, **heavy use of metrics relabeling**. Each figure says whether it was measured or extrapolated; what was not measured is listed in 1.5.*

**Recommendation: VMAgent for metrics, the OTel Collector for traces, two processes side by side.** VMAgent needs 6 to 8 times less memory and 3 to 8 times less CPU for the same series at 200,000 series, buffers on disk through a store outage by default, sends 1.65 to 2.8 times fewer bytes to the store, and has the relabeling and cardinality tools the target needs. The Collector stays for traces (VMAgent cannot carry them). Metrics on the same Collector as the traces cost +330 MB of memory and 0.06 cores at 200,000 series and move the p95 by +0.1 ms; VMAgent next to the Collector costs +100 MB and 0.005 cores.

### 1.1 Hardware: what one instance needs for 1,000 processes (30 s scrape interval)

| | VMAgent | OTel Collector | **Collector ÷ VMAgent** | Basis |
|---|---|---|---|---|
| Series to handle | about 200,000 (Java agent 195–202 per process), 240,000 (Beyla on Java), 280,000 (Go agent), 90,000 (Beyla on Go) | the same series | 1× | measured scrapes of one process |
| **CPU, metrics** | 0.006 to 0.014 cores | 0.03 to 0.04 cores | **2.7× to 8.0×** (6.9× with one target, 4.0× with 10, 2.7× with 100, 8.0× in the single-target scale test) | measured at 200,000 series |
| CPU per 1,000 samples | 0.8 to 2.1 ms | 4.7 to 6.5 ms | 2.7× to 8.0× | measured |
| **Memory, metrics** (mean RSS) | 42 to 145 MB (peak 52 to 145) | 340 to 870 MB (peak 360 to 1,040) | **6.2× to 8.4×** (peak 4.0× to 7.2×) | measured; lower figures with 10 to 100 targets, higher with one big target; 1,000 targets of 200 series not tested |
| **Remote write to the store**, per 1,000 processes | Java agent 156 KB/s (13.5 GB/day), Beyla 142 KB/s (12.3 GB/day), Go agent 134, Go Beyla 94 KB/s | Java agent 258 KB/s (22.3 GB/day), Beyla 347 KB/s (30 GB/day), Go agent 294, Go Beyla 156 KB/s | **1.65× Java agent, 2.4× Java Beyla, 2.2× Go agent, 1.7× Go Beyla** (2.8× for Beyla with agent traces) | measured per process, scaled linearly |
| Scrape traffic into the instance | about 115 KB/s (agent), 105 KB/s (Beyla), gzip | about 131 KB/s (agent), 105 KB/s (Beyla) | 1.14× agent, 1.0× Beyla (the Collector asks for OpenMetrics) | measured per process, scaled |
| Scrape interval | see the table below | see the table below | 3.4× to 3.9× at every interval | measured (C2) |
| Churn (processes restarting) | +75% CPU at 10% new series per scrape (0.0012 to 0.0021 cores at 20,000 series) | flat (0.0044 to 0.0047) | 2.2× with churn (3.7× without) | measured; extrapolation to 200,000 series not tested |
| Store outage of 5 minutes | **nothing lost**, disk queue by default; 78 MB peak, 0.0013 cores at 20,000 series | **the 5 minutes are lost** with the defaults; with `timeout: 600s`, unlimited retry (and a persistent queue) nothing is lost: 349 MB peak, 0.0122 cores at 20,000 series, **about 3.5 GB at 200,000 series (extrapolated, memory queue)** | with the fixed Collector: memory 4.5×, CPU 9.4× | measured at 20,000 series |

**Scaling with the scrape interval** (20,000 series, measured; the interval table of the details, section 5, C2). The bytes follow the rate, the CPU rises a little less than the rate because each tool has a fixed cost; the ratio between the tools stays at 3.4× to 3.9×:

| Scrape interval | VMAgent CPU, cores (× of 30 s) | VMAgent remote write, B/s (× of 30 s) | Collector CPU, cores (× of 30 s) | Collector remote write, B/s (× of 30 s) | Collector ÷ VMAgent, CPU |
|---|---|---|---|---|---|
| 5 s | 0.0052 (×4.52) | 27,014 (×5.95) | 0.0203 (×4.66) | 147,264 (×6.00) | 3.9× |
| 15 s | 0.0020 (×1.73) | 8,856 (×1.95) | 0.0078 (×1.80) | 49,091 (×2.00) | 3.9× |
| 30 s | 0.0012 (×1.00) | 4,542 (×1.00) | 0.0044 (×1.00) | 24,544 (×1.00) | 3.8× |
| 60 s | 0.0009 (×0.77) | 2,252 (×0.50) | 0.0030 (×0.69) | 12,279 (×0.50) | 3.4× |

**The traces decide the size of the instance, not the metrics.** In the Collector a span costs about **1.9 µs of CPU** (Java 11.7 µs per request of 6.15 spans, Go 3.9 µs per request of 2 spans, `batch` and a `nop` sink; the export to a real backend comes on top) and about **0.4 KB on the wire**. Per 100,000 spans per second: about 0.19 cores and 40 MB/s. A fleet of 1,000 processes at 10 requests per second each (60,000 spans/s for Java services) needs about 0.11 cores and 24 MB/s for traces against at most 0.04 cores for the metrics; at 100 requests per second each, 1.1 cores and 240 MB/s. Plan the instance for the span rate; plan its memory for the metrics. (Extrapolated from per-request costs measured at 3,440 and 15,600 requests per second; the Collector's memory at 600,000 spans/s was not measured.)

### 1.2 One process or two

| Setup (Go service at 15,600 req/s, 200,000 extra series, measured) | CPU of Collector + VMAgent per request | Memory | p50 / p95 added | 
|---|---|---|---|
| One Collector for traces and metrics | 7.6 µs (3.9 without the extra series) | +339 MB | +0.042 / +0.527 ms |
| Collector for traces, VMAgent for metrics | 4.2 µs | +122 MB | +0.041 / +0.522 ms |
| **One Collector ÷ split** | **1.8×** | **2.8×** | 1.0× / 1.01× |

All spans were delivered in both. Splitting costs one more process (about 10 MB idle) and keeps the metrics scrape out of the trace pipeline.

### 1.3 Features, with relabeling in front

| Capability | VMAgent | OTel Collector | Evidence |
|---|---|---|---|
| **Relabeling at the scrape** (Prometheus syntax: drop, keep, replace, labeldrop, add labels) | yes; dropping half of the series and adding three labels cost **no extra CPU** (0.0011 and 0.0012 against 0.0012 cores at 20,000 series) | yes (the `prometheus` receiver, same syntax); dropping half **lowers** CPU 0.0042 to 0.0028 and memory 117 to 77 MB, adding three labels costs +10% | measured (C7) |
| Relabeling or filtering **after** the scrape | global `-remoteWrite.relabelConfig` and **per destination** `-remoteWrite.urlRelabelConfig` (one scrape, several stores with different label sets) | `filter`, `attributes`, `transform` (OTTL) processors; the same drop through the `filter` processor costs +25% CPU and keeps the memory (166 against 77 MB); `transform` needs the contrib build (idle 256 MB against 38 MB) | processors measured (C7z, C7x); per-destination relabeling documented |
| **Many or complex relabel rule sets** (tens of regex rules per target) | expected cheap, the relabeling is in the scrape path | each processor adds CPU and memory per series | **not measured** |
| Aggregation and deduplication before the store (cut cardinality by summing away per-pod labels) | stream aggregation and dedup built in | `interval` processor only; no stream aggregation | documented, not tested |
| Guard rails against a cardinality explosion | series limits per hour and per day, per-job `sample_limit` / `label_limit` | none for series; `memory_limiter` protects the process | documented, not tested |
| Scale-out beyond one instance (1,000+ targets) | scrape sharding across instances (cluster mode), HA pairs | Target Allocator, Kubernetes only | documented, not tested |
| Buffering during a store outage | persistent disk queue by default | in memory by default; persistent queue and a longer exporter timeout needed | measured (C6) |
| Remote-write protocol | native zstd protocol (1.5× to 1.9× smaller) and the Prometheus protocol | Prometheus protocol with snappy; adds `otel_scope_*` labels to text that has none (+26% bytes on Beyla's text) | measured (C8, diagnostic D1) |
| Signals | metrics only | traces, metrics, logs | — |
| Metric transformations beyond relabeling (type conversion, attributes from resources) | no | OTTL | documented |

**Reading for heavy relabeling.** Relabeling at the scrape is free in VMAgent and equally easy in the Collector. What decides is what comes after: VMAgent can relabel again per destination and aggregate before the store, and protects the store with series limits; the Collector needs processors (CPU, memory, the contrib build for `transform`) and has no aggregation or series limit.

### 1.4 What each tool costs in operation, in one table

| | VMAgent | OTel Collector | **Collector ÷ VMAgent** |
|---|---|---|---|
| Memory for 1,000 processes | 50 to 150 MB | 350 MB to 1 GB | 6× to 8× |
| CPU for 1,000 processes (metrics) | about 0.01 cores | about 0.04 cores | 3× to 8× |
| Network to the store | 12 to 14 GB/day (agent / Beyla) | 22 to 30 GB/day | 1.65× to 2.8× |
| Survives a store outage | yes, as shipped | only after configuration | — |
| Relabeling tools | per scrape, per destination, aggregation, limits | per scrape, processors | — |
| Also carries traces | no | yes | — |

### 1.5 Not measured, and what it would take

The conclusion rests on 200,000 series from at most 100 targets and on relabeling rules of two kinds (drop half, add three labels). For 1,000 processes these gaps matter; each is a short test:

| Gap | Test | Runs | Hours |
|---|---|---|---|
| 1,000 targets of 200 series (the real shape) | VMAgent and Collector scrape 1,000 targets, 200,000 series | 4 | 0.5 |
| Heavy relabeling (30 regex rules: drop, keep, replace, labeldrop) at 200,000 series | both tools at scrape, then the Collector with `filter` / `transform` | 6 | 0.7 |
| Outage at 200,000 series (memory and disk of both) | 5 minutes store down | 4 | 1.0 |
| Churn at 200,000 series | 10% new series per scrape, 10 minutes | 4 | 0.7 |
| Traces at a realistic span rate with the metrics scrape in the same Collector, and with a real exporter | a span generator at 100,000 to 600,000 spans/s | 6 | 1.0 |
| **Total** | | 24 | **3.9** |

*Collection mode: the application scenarios of results.md were rerun on 2026-10-17 with the Collector scraping like VMAgent. The synthetic tests below use the same scrape for both tools unless the test says push (C3). Push appears only in C3 and in the push-versus-pull test of task.md item 5 ([results.md §2.4](results.md)).*

## 2. What was run

| ID | Test | Runs |
|---|---|---|
| C1 | series scale 200 / 2,000 / 20,000 / 200,000, scrape 30 s, 2 repetitions | 16 |
| C11 | Collector without processors, 20,000 / 200,000 series | 4 |
| C3 | OTLP push instead of scrape, 2,000 / 20,000 / 200,000 series | 12 |
| C6 | store outage 5 min of 15 (store behind a proxy that answers 503): VMAgent, Collector, Collector with persistent queue; extra runs with the retry fixed (C6x, C6y) | 6 + 2 + 3 |
| C2 | scrape interval 60 / 30 / 15 / 5 s, 20,000 series | 8 |
| C7 | relabeling: none / drop half / add 3 labels (scrape relabeling); C7x, C7z Collector processors | 6 + 2 + 1 |
| C5 | churn 0% and 10% new series per scrape, 10 min | 4 |
| C4 | 200,000 series as 1 / 10 / 100 targets | 6 |
| C8 | VMAgent forced to the Prometheus protocol, 2 repetitions | 2 |
| C10 | Go service at 40% (15,600 req/s) with 200,000 extra series: one Collector vs Collector + VMAgent, 3 repetitions each, plus the control | 9 |
| Q1 | per-thread CPU of the Java scenarios 1, 2, 6, 8, 10 ([results.md §2](results.md)) | 5 |
| D1 | diagnostic: VMAgent (both protocols) and the Collector scrape the same saved real scrape text (agent, Beyla); the stub decodes the payloads | 6 |
| Pull session | the application scenarios with the Collector scraping (Java 45 runs, Go 24 runs), push versus pull and network traffic (task.md item 5): [results.md §2, §3](results.md) | 78 + 9 |

## 3. Features (documented; what the tests showed is in the last column)

| Area | VMAgent | OTel Collector (contrib) | What the tests showed |
|---|---|---|---|
| Role | metrics shipper: scrape and receive, relabel, buffer, forward | pipeline for traces, metrics and logs | – |
| Signals | metrics only | traces, metrics, logs in one process | C10: carrying 200,000 series next to the traces costs the Collector +3.7 µs per request, the traces are still delivered (p95 +0.1 ms) |
| Scrape | Prometheus scrape configs and service discovery, stream parsing for large targets | `prometheus` receiver (the Prometheus scrape engine) | C1, C2, C4: Collector 3 to 8× the CPU, 2 to 7× the memory; VMAgent CPU grows with the number of targets (0.005 → 0.014 cores for 1 → 100 targets), the Collector's does not |
| Push in | Prometheus remote write, OTLP/HTTP, InfluxDB, Graphite, DataDog | OTLP gRPC / HTTP, Prometheus remote write, StatsD, many more | C3: Collector 0.023 cores for 200,000 series pushed, VMAgent 0.011 |
| Relabeling, filtering | Prometheus relabeling, global and per remote-write URL | scrape relabeling; `filter`, `transform` (OTTL), `attributes` processors | C7: both drop half of the series at the scrape; the `transform` processor needs the contrib build (+230 MB idle) |
| Aggregation, dedup | stream aggregation and dedup built in | `interval` processor only | not tested |
| Remote write protocol | Prometheus (snappy) and VictoriaMetrics native (zstd), negotiated | Prometheus remote write (snappy) | C8: 6.9 vs 22.8 vs 36.8 bytes per sample |
| Buffering when the store is down | persistent disk queue by default | in-memory queue by default; persistent queue needs `file_storage` | **C6: VMAgent lost nothing; the Collector lost the 5 minutes, also with the persistent queue** |
| Overload protection | memory flags, series limits | `memory_limiter` | not tested |
| Data model | Prometheus samples, no translation | OTLP model translated to Prometheus on export | C1: about 1.6× more bytes per sample than VMAgent with the same protocol |
| Scale-out | scrape sharding (cluster mode), HA pairs | Target Allocator (Kubernetes) | not tested |
| Size limit of a scrape | `-promscrape.maxScrapeSize`, default 16 MiB; raised to 1 GiB in all tests (200,000 series are 55 MB of text) | none found | with the documented default (16 MiB) VMAgent cannot take a 55 MB scrape (not run, all tests used 1 GiB) |
| Build | single static binary | slim build 126 MB (38 MB RSS idle), contrib build 407 MB (256 MB RSS idle) | memory of the contrib build is dominated by its components |

## 4. Method

- **Synthetic target** (`scripts/coll/synth09.py`): N series (half counters, half gauges, six labels), scrape endpoint with gzip, or OTLP/HTTP pusher in chunks of 20,000 points; optional churn (new label value per scrape). **Same conditions for both tools:** pinned to the same two vCPUs, same stub, 30 s interval unless varied.
- **Measured:** process CPU and memory from the tool's cgroup (every 10 s, 240 s window after 120 s warmup), samples processed and failures from the tool's own counters, remote-write bytes in the stub. The outage test puts the stub in front of the VictoriaMetrics cluster and counts the samples that reach it.
- **Defaults:** VMAgent with default flags (except the scrape size limit), Collector with `batch` and `prometheusremotewrite` as in the application tests. Repetitions: 2 for the scale, push and outage tests (C1 and C6 agree within a few percent, VMAgent's push runs differ by up to 40%), 1 for the others.

## 5. Results

Tables: mean of the repetitions (ranges in raw/coll/analysis.json). CPU in cores of the tool's cgroup.

### C1. Series scale, scrape every 30 s

| Series | Tool | CPU, cores | CPU µs per 1,000 samples | RSS mean / peak, MB | Remote write, B/s | B per sample | failed |
|---|---|---|---|---|---|---|---|
| 200 | VMAgent | 0.0005 (n=2, range 0.0000) | 76,743 | 8 / 8 | 87 | 12.5 | 0 |
| 200 | OTel Collector | 0.0015 (n=2, range 0.0000) | 214,763 | 19 / 19 | 237 | 34.7 | 0 |
| 2k | VMAgent | 0.0006 (n=2, range 0.0000) | 9,318 | 22 / 26 | 466 | 7.0 | 0 |
| 2k | OTel Collector | 0.0017 (n=2, range 0.0000) | 25,926 | 36 / 38 | 2,278 | 34.1 | 0 |
| 20k | VMAgent | 0.0012 (n=2, range 0.0000) | 1,865 | 43 / 75 | 4,577 | 6.9 | 0 |
| 20k | OTel Collector | 0.0047 (n=2, range 0.0000) | 7,035 | 115 / 131 | 24,541 | 36.8 | 0 |
| 200k | VMAgent | 0.0054 (n=2, range 0.0002) | 811 | 126 / 141 | 47,948 | 7.2 | 0 |
| 200k | OTel Collector | 0.0432 (n=2, range 0.0009) | 6,482 | 867 / 1,041 | 265,843 | 39.9 | 0 |

![C1](images/coll-c1-scale.png)

*Figure C1. CPU, memory and remote-write size against the number of series.*

### C11. Collector without processors

| Series | Collector default (`batch`) CPU / RSS peak | Collector without processors CPU / RSS peak | VMAgent CPU / RSS peak |
|---|---|---|---|
| 20k | 0.0047 / 131 MB | 0.0039 / 132 MB | 0.0012 / 75 MB |
| 200k | 0.0432 / 1041 MB | 0.0409 / 950 MB | 0.0054 / 141 MB |

### C3. OTLP push vs scrape

| Series | Tool | Push: CPU, cores | RSS peak, MB | B per sample | Scrape (C1): CPU, cores | RSS peak, MB |
|---|---|---|---|---|---|---|
| 2k | VMAgent | 0.0007 | 25 | 8.8 | 0.0006 | 26 |
| 2k | OTel Collector | 0.0007 | 72 | 20.8 | 0.0017 | 38 |
| 20k | VMAgent | 0.0019 | 215 | 6.8 | 0.0012 | 75 |
| 20k | OTel Collector | 0.0026 | 94 | 24.8 | 0.0047 | 131 |
| 200k | VMAgent | 0.0106 | 209 | 8.5 | 0.0054 | 141 |
| 200k | OTel Collector | 0.0228 | 184 | 27.4 | 0.0432 | 1,041 |

### C6. Store outage (20,000 series, 30 s; the store answers 503 from minute 5 to minute 10)

| Configuration | Runs | Outage window: half-minute buckets stored (10 expected) | Samples of one metric stored in all | Failed or dropped (tool counter) | RSS peak, MB | CPU, cores |
|---|---|---|---|---|---|---|
| VMAgent, default | 2 | 10, 10 | 3,000 | 0 | 78 | 0.0013 |
| Collector, default (memory queue, 5 s exporter timeout) | 2 | 0, 0 | 2,000 | 200,050 | 289 | 0.0058 |
| Collector, persistent queue | 2 | 0, 1 | 2,000 | 190,048 | 190 | 0.0057 |
| Collector, persistent queue, retry without time limit (5 s timeout still) | 2 | 0, 1 | 2,050 | 190,048 | 174 | 0.0057 |
| Collector, persistent queue, retry without limit, timeout 600 s | 2 | 10, 10 | 3,000 | 0 | 349 | 0.0122 |
| Collector, memory queue, retry without limit, timeout 600 s | 1 | 10 | 2,900 | 0 | 358 | 0.0126 |

![C6](images/coll-c6-outage.png)

*The memory-queue run shows 2,900 samples because its first 30 s window is not in the store (start-up); the outage window is complete.*

*Figure C6. Samples of one metric that reach the store per 30 s window. A gap between minute 5 and 10 means the outage was lost; a continuous row lost nothing.*

### C2. Scrape interval (20,000 series)

| Interval | Tool | CPU, cores | CPU µs per 1,000 samples | RSS mean / peak, MB | Remote write, B/s | B per sample |
|---|---|---|---|---|---|---|
| 5 s | VMAgent | 0.0052 | 1,308 | 45 / 68 | 27,014 | 6.8 |
| 5 s | OTel Collector | 0.0203 | 5,069 | 114 / 136 | 147,264 | 36.8 |
| 15 s | VMAgent | 0.0020 | 1,500 | 40 / 77 | 8,856 | 6.6 |
| 15 s | OTel Collector | 0.0078 | 5,863 | 115 / 147 | 49,091 | 36.8 |
| 30 s | VMAgent | 0.0012 | 1,736 | 39 / 68 | 4,542 | 6.8 |
| 30 s | OTel Collector | 0.0044 | 6,526 | 121 / 132 | 24,544 | 36.8 |
| 60 s | VMAgent | 0.0009 | 2,659 | 57 / 93 | 2,252 | 6.8 |
| 60 s | OTel Collector | 0.0030 | 8,961 | 116 / 121 | 12,279 | 36.8 |

**C2, relative to the 30 s interval**

| Scrape interval | VMAgent CPU, cores (× of 30 s) | VMAgent remote write, B/s (× of 30 s) | Collector CPU, cores (× of 30 s) | Collector remote write, B/s (× of 30 s) | Collector ÷ VMAgent, CPU |
|---|---|---|---|---|---|
| 5 s | 0.0052 (×4.52) | 27,014 (×5.95) | 0.0203 (×4.66) | 147,264 (×6.00) | 3.9× |
| 15 s | 0.0020 (×1.73) | 8,856 (×1.95) | 0.0078 (×1.80) | 49,091 (×2.00) | 3.9× |
| 30 s | 0.0012 (×1.00) | 4,542 (×1.00) | 0.0044 (×1.00) | 24,544 (×1.00) | 3.8× |
| 60 s | 0.0009 (×0.77) | 2,252 (×0.50) | 0.0030 (×0.69) | 12,279 (×0.50) | 3.4× |

### C7. Relabeling (20,000 series, scrape relabeling in both tools)

| Relabeling | Tool | CPU, cores | CPU µs per 1,000 samples | RSS mean / peak, MB | Remote write, B/s | B per sample |
|---|---|---|---|---|---|---|
| add | VMAgent | 0.0012 | 1,841 | 46 / 83 | 4,593 | 6.9 |
| add | OTel Collector | 0.0046 | 6,869 | 129 / 155 | 26,785 | 40.2 |
| drop | VMAgent | 0.0011 | 1,691 | 29 / 53 | 2,238 | 6.7 |
| drop | OTel Collector | 0.0028 | 8,475 | 77 / 86 | 11,663 | 35.0 |
| none | VMAgent | 0.0012 | 1,777 | 42 / 71 | 4,583 | 6.9 |
| none | OTel Collector | 0.0042 | 6,244 | 117 / 126 | 24,541 | 36.8 |

### C7z. Collector `filter` processor, anchored regex (drops half)

| Relabeling | Tool | CPU, cores | CPU µs per 1,000 samples | RSS mean / peak, MB | Remote write, B/s | B per sample |
|---|---|---|---|---|---|---|
| drop-proc | OTel Collector | 0.0035 | 5,220 | 166 / 175 | 11,658 | 35.0 |

### C7x. Collector processors (filter / transform) instead of scrape relabeling

| Relabeling | Tool | CPU, cores | CPU µs per 1,000 samples | RSS mean / peak, MB | Remote write, B/s | B per sample |
|---|---|---|---|---|---|---|
| add-proc | OTel Collector | 0.0052 | 7,738 | 338 / 361 | 26,790 | 40.2 |
| drop-proc | OTel Collector | 0.0030 | 4,479 | 81 / 87 | 6,259 | 34.1 |

### C5. Churn (20,000 series, 10 min)

| Churn | Tool | CPU, cores | CPU µs per 1,000 samples | RSS mean / peak, MB | Remote write, B/s | B per sample |
|---|---|---|---|---|---|---|
| 0% new series per scrape | VMAgent | 0.0012 | 1,778 | 41 / 72 | 4,594 | 6.9 |
| 0% new series per scrape | OTel Collector | 0.0044 | 6,621 | 113 / 124 | 24,543 | 36.8 |
| 10% new series per scrape | VMAgent | 0.0021 | 3,144 | 44 / 81 | 4,972 | 6.8 |
| 10% new series per scrape | OTel Collector | 0.0047 | 6,461 | 121 / 145 | 25,439 | 34.7 |

### C4. Number of targets (200,000 series in total)

| Targets | Tool | CPU, cores | CPU µs per 1,000 samples | RSS mean / peak, MB | Remote write, B/s | B per sample |
|---|---|---|---|---|---|---|
| 1 targets | VMAgent | 0.0055 | 831 | 125 / 145 | 47,820 | 7.2 |
| 1 targets | OTel Collector | 0.0379 | 5,692 | 777 / 1,043 | 232,628 | 34.9 |
| 10 targets | VMAgent | 0.0078 | 1,167 | 46 / 90 | 51,430 | 7.7 |
| 10 targets | OTel Collector | 0.0312 | 4,684 | 341 / 357 | 258,693 | 38.8 |
| 100 targets | VMAgent | 0.0137 | 2,053 | 42 / 52 | 41,297 | 6.2 |
| 100 targets | OTel Collector | 0.0370 | 5,543 | 354 / 369 | 250,875 | 37.5 |

### C8. Protocol vs data (20,000 series)

| Setup | Remote-write B/s | B per sample |
|---|---|---|
| VMAgent, VictoriaMetrics protocol (zstd), C1 | 4,577 | 6.9 |
| VMAgent forced to the Prometheus protocol (snappy) | 15,225 | 22.8 |
| OTel Collector, Prometheus protocol (snappy), C1 | 24,541 | 36.8 |

### C10. Contention with traces (Go service at 40%, 15,600 req/s, 200,000 extra series, 3 repetitions)

The control of the one-Collector case is scenario 8 of the gaps session (`a-c`), the control of the Collector + VMAgent case is a run without the extra series (`a-v`). Extra over the clean service, CPU in µs per request.

| Setup | Collector + VMAgent CPU | End to end | Extra memory (Collector + VMAgent) | Remote write | Latency p50 / p95 added, ms |
|---|---|---|---|---|---|
| one Collector, no extra series (`a-c`) | 3.9 | +22.5 | 12 MB | 341 B/s | +0.028 / +0.418 |
| Collector + VMAgent, no extra series (`a-v`) | 3.9 | +22.7 | 19 MB | 134 B/s | +0.038 / +0.479 |
| **one Collector scrapes 200,000 series** (`a-cs`) | **7.6** | **+26.5** | **339 MB** | 257 KB/s | +0.042 / +0.527 |
| **VMAgent scrapes 200,000 series, Collector keeps traces** (`a-vs`) | **4.2** | **+22.9** | **122 MB** | 43 KB/s | +0.041 / +0.522 |

200,000 series cost the one Collector +3.7 µs per request (+0.06 cores of its single vCPU) and 330 MB; next to the Collector, VMAgent adds 0.3 µs and 100 MB. The traces are still delivered (2.00 spans per request in every run) and the median is nearly unchanged (+0.014 ms over the control); the p95 is +0.11 ms above its control with one Collector (about 2 sd of the repetitions, sd 0.06) and +0.04 ms with VMAgent (below 1 sd).

## 6. Reading the results

- **C1 scale.** CPU and memory grow about linearly with the series for both tools; the Collector uses 2.8× (200 and 2,000 series), 3.8× (20,000) and 8.0× (200,000) the CPU of VMAgent, and 1.6 to 6.9× the memory (mean RSS). At 200,000 series the Collector needs 6.5 ms of CPU per 1,000 samples, VMAgent 0.8 ms.
- **C11.** Removing the `batch` processor changes little (CPU −17% at 20,000 series and −5% at 200,000; mean RSS 810 vs 870 MB at 200,000): the cost is the scrape and the translation, not the processors.
- **C3 push.** The Collector is **cheaper to push to than to scrape**: 0.023 vs 0.043 cores and 184 vs 1,041 MB peak at 200,000 series (the Prometheus receiver parses text and runs relabeling per series). VMAgent is the other way round: 0.011 cores for push vs 0.005 for scrape. At 200,000 series pushed, VMAgent still uses half the Collector's CPU (0.011 vs 0.023). VMAgent's push runs differ by up to 40% between repetitions at 200,000 series (0.0077 and 0.0135 cores), the Collector's by 3%. The cost of producing the OTLP is on the source and is not measured here (it was +30 MB heap and +3 µs per request for Beyla in the application tests).
- **C2 interval.** CPU is linear in the scrape rate for both (5 s costs about 4.5× the 30 s); the ratio Collector / VMAgent stays at 3.4 to 3.9×. Remote write follows the rate (147 KB/s for the Collector at 5 s).
- **C4 targets.** The same 200,000 series as 100 targets: VMAgent's CPU grows 2.5× (0.0055 → 0.0137 cores, many small scrapes), the Collector's stays flat (0.038 → 0.037) and its memory falls from 777 MB to 354 MB because each body is smaller. The Collector's advantage over VMAgent in CPU shrinks from 6.9× to 2.7×; VMAgent is still cheaper in memory (42 vs 354 MB).
- **C5 churn.** 10% new series per scrape cost VMAgent +75% CPU (0.0012 → 0.0021 cores, new series registration) and the Collector nothing (0.0044 → 0.0047); memory stays flat in both over 10 minutes. VMAgent remains below the Collector (0.0021 vs 0.0047).
- **C7 relabeling.** Dropping half of the series at the scrape does not cost VMAgent anything (0.0011 vs 0.0012 cores) and halves the remote write; it lowers the Collector's CPU (0.0042 → 0.0028) and memory (117 → 77 MB). Doing the same with the Collector's `filter` processor costs a little more CPU (0.0035 vs 0.0028) and keeps the memory (166 vs 77 MB): dropping at the scrape avoids creating the data. Adding three labels costs VMAgent nothing and the Collector +10% (0.0046). The `transform` processor needs the contrib build, whose idle memory (256 MB) makes a comparison of memory unfair (338 MB in that run).
- **C8 protocol.** Remote write per sample, 20,000 series: VMAgent with its native protocol 6.9 bytes, VMAgent forced to the Prometheus protocol 22.8, Collector 36.8. Of the 5.3× between Collector and VMAgent, 3.3× is the protocol (zstd vs snappy) and 1.6× is the `otel_scope_name` / `otel_scope_version` labels that the Collector adds to a text without them (diagnostic D1 on real text: Beyla +125 bytes per series; the agent's text has them already). The synthetic values compress well, so read the ratios, not the absolute bytes.
- **C6 outage.** The default Collector loses the whole outage, and the failed-sample counter equals the outage (200,050 points = 10 scrapes). The persistent queue changes nothing by itself. The cause is the exporter `timeout` (5 s default), which bounds the whole retry: the log shows `Exporting failed. Dropping data. context deadline exceeded` 5 s after the first 503. With `timeout: 600s` and retry without time limit the Collector loses nothing (30 of 30 buckets), with a memory queue or a persistent queue alike, at about twice the CPU (0.012 cores, catching up) and 330 to 370 MB peak. VMAgent does it with its defaults, with 78 MB.

### Why do VMAgent and the Collector send different amounts to the store? (question of task.md, diagnostic D1)

**What is identical (verified in the run files and counters):** the same Prometheus endpoint, job, path, interval (30 s) and timeout (10 s) (`scripts/check_scrape_config09.py`, all 15 Java runs of the pull session); the same scrape bytes (110 B/s for VMAgent and 109 B/s for the Collector on the agent; 95 on both for Beyla); the same samples (160,056 and 160,040 on the synthetic test, 202 series per scrape in D1).

**Diagnostic D1.** Both tools scrape the **same saved real scrape text** every 10 s (agent: 202 series, Beyla: 243 series); the stub decodes the Prometheus remote-write payloads (snappy + protobuf) and lists every label; VMAgent runs in its native protocol (zstd, only sized) and forced to the Prometheus protocol (decoded). Compressed bytes in the remote write per series:

| Source of the text | VMAgent, native protocol (zstd) | VMAgent, Prometheus protocol (snappy) | Collector (Prometheus protocol, snappy) | Collector / VMAgent native |
|---|---|---|---|---|
| Agent (202 series; the text has `otel_scope_*` labels) | **23.5** | 39.2 | **35.4** | 1.51× |
| Beyla (243 series; the text has no `otel_scope_*` labels) | **17.6** | 34.0 | **43.0** | 2.44× |
| Synthetic text (C8; no scope labels) | 6.9 | 22.8 | 36.8 | 5.3× |

Decompressed (protobuf before snappy) bytes per series: agent 343.5 (VMAgent) and 308.9 (Collector); Beyla 379.0 and 509.2.

**The two causes, now both verified**
1. **The protocol.** With the same protocol on both sides the Collector is **not larger on the agent's text (35.4 against 39.2 B/series, 10% smaller)**. VMAgent's native protocol with zstd is 1.5× to 1.9× smaller than the Prometheus protocol with snappy (23.5 against 39.2 on the agent, 17.6 against 34.0 on Beyla, 6.9 against 22.8 on repetitive synthetic series). The more repetitive the labels, the more zstd gains: Beyla's series carry long repeated values (`exported_instance`, `exported_job`, route, method), so the protocol gap is largest there.
2. **The scope labels the Collector adds when the text has none.** The Collector's translation puts `otel_scope_name` (the receiver's name, `github.com/open-telemetry/opentelemetry-collector-contrib/receiver/prometheusreceiver`, 99.6 bytes) and `otel_scope_version` (24.9 bytes) on every series of Beyla's text, +125 raw bytes per series: 509 against 379 decompressed (+34%), 43.0 against 34.0 compressed (+26%). The agent's text already carries `otel_scope_*` labels (the agent's exporter writes them), so the Collector adds nothing there; it even drops the `otel_scope_schema_url` label (25 bytes per series) and sends 10% fewer bytes than VMAgent in the same protocol. The synthetic text had no scope labels either, which is where the earlier unexplained 1.6× came from.

**The decomposition of the gap, Collector against VMAgent with defaults:** agent 1.51× = protocol 1.51× (the labels cancel out); Beyla 2.44× = protocol 1.93× × scope labels 1.26×; synthetic 5.3× = protocol 3.3× × scope labels 1.6×. The other small difference is the request shape: VMAgent sends two remote-write requests per scrape and the Collector one (with `batch`); the content of VMAgent's second request was not examined, the bytes per scrape are the sum of both.

**In the application scenarios (Java, 40% load, pull session, remote write in B/s):** agent 156 (VMAgent) against 258 (Collector), 1.65×; Beyla 142 against 347, 2.4×; metrics with agent traces 167 against 270 and 163 against 459 (Beyla sees the agent's own OTLP trace export as 57 more `http_client_*` series, 293 instead of 236, which the Collector sends with its larger per-series cost). The same factor applies to Go (294 against 134, 156 against 94 B/s).

**What would remove the difference:** VMAgent forced to the Prometheus protocol sends as much as the Collector (agent) or less (35.4 against 39.2); for Beyla's text a label-dropping step in the Collector (not tested) would remove the added scope labels; sending OTLP to a store that accepts it natively would avoid the Prometheus remote write altogether (not tested).

## 7. Hypotheses

| # | Hypothesis | Verdict | Evidence |
|---|---|---|---|
| H1 | CPU and memory per series grow faster in the Collector | **Confirmed** | 2.8 to 8.0× CPU, 1.6 to 6.9× memory (C1), at every interval (C2) |
| H2 | VMAgent keeps all data in a store outage, the default Collector loses it | **Confirmed**, with the cause: the exporter timeout, not the queue | C6: 10/10 buckets vs 0/10; fixed by `timeout: 600s` + retry without limit |
| H3 | Dropping and relabeling series is cheaper in VMAgent | **Partly**: VMAgent is cheaper in absolute terms, but the saving from dropping is bigger for the Collector | C7: VMAgent flat (0.0011), Collector 0.0042 → 0.0028 |
| H4 | OTLP push costs the Collector more than scraping the same series | **Rejected**: push is cheaper for the Collector, dearer for VMAgent | C3: Collector 0.023 vs 0.043 cores; VMAgent 0.011 vs 0.005 |
| H5 | The remote-write gap is mostly the protocol | **Confirmed, with a second cause**: the protocol (1.5× to 1.9× on real text, 3.3× on synthetic) and the scope labels the Collector adds when the source has none (1.26× Beyla, 1.6× synthetic) | C8 and diagnostic D1: payloads decoded |
| H6 | A large metrics load takes CPU from the traces in one Collector | **Small effect at this scale**: median +0.014 ms, p95 +0.11 ms (one Collector) vs +0.04 ms (with VMAgent) | C10: 2.00 spans per request in all runs; the Collector doubled its CPU (+3.7 µs per request) |
| H7 | Churn grows the Collector's memory faster | **Rejected** | C5: Collector flat, VMAgent CPU +75% |

## 8. Which tool when

| Situation | Choice | Why |
|---|---|---|
| A few hundred series next to traces (our applications) | **one Collector** | the cost is under 0.002 cores either way and one process is simpler; VMAgent saves about 0.3 µs per request |
| Many series (tens of thousands and more) scraped as Prometheus text | **VMAgent** | 4 to 8× less CPU, 2 to 7× less memory, 3 to 5× fewer bytes on the wire |
| Many small targets | **Collector** (CPU) or VMAgent (memory) | VMAgent's CPU grows with the number of targets, the Collector's does not; VMAgent still uses far less memory |
| The store can be down for minutes | **VMAgent**, or the Collector with `timeout` and `retry_on_failure` raised and a persistent queue | the defaults of the Collector drop data after 5 s of retry |
| Sources push OTLP (secondary case, C3 only) | **Collector** | cheaper to push to than to scrape, and it is the OTLP endpoint of the pipeline anyway; the main comparison above is in scrape mode |
| Data must be rewritten (OTTL), several backends, traces and logs too | **Collector** | VMAgent has relabeling and aggregation for metrics only |
| High churn | **Collector** for CPU; VMAgent still cheaper in absolute terms | VMAgent CPU +75% at 10% churn |

## 9. Limits

- Synthetic series: values compress well (VMAgent at 7 bytes per sample), so remote-write bytes are for comparison only; the Collector's remote-write share of CPU was measured against a stub (Python) and a VictoriaMetrics cluster behind a proxy in the outage tests.
- One host (WSL2), both tools pinned to the same two vCPUs, stub and store on other vCPUs; CPU from cgroup counters every 10 s; one repetition for C2, C4, C5, C7, C8 per setting, two for C1, C3, C6, three for C10.
- The slim Collector build was used everywhere except the persistent-queue and `transform` runs (contrib build, 256 MB idle): their memory is not comparable with the others. VMAgent was run with `-promscrape.maxScrapeSize=1GiB` (default 16 MiB, 200,000 series are 55 MB).
- Not tested: stream aggregation and deduplication (VMAgent), `memory_limiter`, scrape sharding, Kubernetes service discovery, OTLP push straight into VictoriaMetrics, OTLP source-side cost.
