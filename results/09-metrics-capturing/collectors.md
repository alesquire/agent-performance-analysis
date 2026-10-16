# Task 09 — collectors: VMAgent vs OTel Collector for metrics collection

*2026-10-16. Versions in use: VMAgent v1.154.0 (vmutils), OTel Collector 0.162.0 contrib. Part A = what we know today (measured in [results.md](results.md) and documented features); part B = **proposed 12-hour task set, not started, waiting for your approval**. Environment: [setup.md](setup.md). Tests: [tests.md](tests.md).*

## 1. Answer first

| Question | Answer today |
|---|---|
| Do the two differ in cost in our scenarios? | **No visible difference**, because the load is tiny: 195 to 281 series every 30 s, about 7 to 9 samples per second. Both processes are nearly idle. |
| Scenario 8 (one Collector for traces and metrics) vs scenario 9 (Collector for traces + VMAgent for metrics) | Java +55.4 vs +52.3 µs per request (sd 6.0, not resolved); Go +22.9 vs +23.0 µs. The same Collector work for the spans is in both; the metrics part is below the noise. |
| What does differ already? | **Memory** (VMAgent +9 to +11 MB, Collector +19 to +23 MB in Java) and **bytes on the wire** (the Collector's remote write is 1.8 to 2.6× VMAgent's: 281 vs 156 B/s Java agent, 273 vs 134 B/s Go agent). |
| So which one is better? | **Cannot be ranked from the data we have.** Differences that matter in practice (series count, scrape interval, churn, relabeling, store outage, shared CPU with traces) are not exercised by one application with 200 series. Part B designs the tests for them. |

## 2. Part A. What is measured so far

All from the cost matrix at 40% load ([results.md §2 and §3](results.md)) and the older Java campaign; the store is a remote-write stub, traces go to a `nop` sink.

| Measure | VMAgent (scrape every 30 s) | OTel Collector | Source |
|---|---|---|---|
| Process CPU, Java, per request | 0.2 µs | 0.2 µs (OTLP push), 0.5 µs (Prometheus scrape, older campaign) | [results.md §2.1](results.md); [raw/cost-pure/pipeline.md](raw/cost-pure/pipeline.md) |
| Memory, Java | +9 to +11 MB | +19 to +23 MB | [results.md §2.1](results.md) |
| Remote write, Java | 142–156 B/s (24 B per series, VM protocol, zstd) | 281–372 B/s (43 B per series, Prometheus protocol, snappy) | [results.md §2.1](results.md); `scripts/hdr-probe09.sh` |
| Remote write, Go | agent 134, eBPF 94 B/s | agent 273, eBPF 212 B/s | [results.md §3.1](results.md) |
| Effect on the source | none (it only scrapes) | OTLP push: Beyla +3 µs per request, agent +30 MB heap (older campaign) | [raw/cost-pure/pipeline.md](raw/cost-pure/pipeline.md) |
| End to end, S8 vs S9, Java | S9 +52.3 | S8 +55.4 | [results.md §2.3](results.md) |
| End to end, S8 vs S9, Go | S9 +23.0 | S8 +22.9 | [results.md §3.3](results.md) |
| Collector work for traces | – | 11–12 µs per request in Java (6.15 spans), 3–4 µs in Go (2 spans) | [results.md §2, §3](results.md) |

**Why no difference shows.** At 280 series every 30 s the work per cycle is under 1 ms for both; the process CPU is dominated by fixed costs (timers, Go runtime, HTTP). A difference needs scale, and the cost of metrics must be compared with the cost of spans, which is far larger.

## 3. Features (documented, to be verified on the versions in use)

Not measured. The "verify" column is what the task set checks.

| Area | VMAgent | OTel Collector (contrib) | Verify |
|---|---|---|---|
| Role | metrics shipper: scrape and receive, relabel, buffer, forward | pipeline for traces, metrics and logs: receive, process, export | – |
| Signals | metrics only (logs have their own agent) | traces, metrics, logs in one process | C10 |
| Scrape | Prometheus scrape configs, service discovery (Kubernetes, Consul, EC2, DNS, files), per-job interval, stream parsing for big targets | `prometheus` receiver embeds the Prometheus scrape engine (same discovery and relabeling) | C1, C2, C4 |
| Push in | Prometheus remote write, OTLP/HTTP metrics, InfluxDB, Graphite, DataDog and others | OTLP gRPC / HTTP, Prometheus remote write, StatsD, many more | C3 |
| Relabeling and filtering | Prometheus relabeling, global and per remote-write URL | Prometheus relabeling (scrape only), `filter` / `transform` (OTTL) / `attributes` processors | C7 |
| Aggregation, dedup | stream aggregation and deduplication built in (`-streamAggr.config`) | no stream aggregation; `interval` processor aggregates cumulative to interval data | optional |
| Remote write protocol | Prometheus (snappy) and VictoriaMetrics native (zstd), negotiated | Prometheus remote write (snappy); OTLP for OTLP stores | C8 |
| Several destinations | yes, per-URL queues, relabeling, replication or sharding | yes, several exporters per pipeline | – |
| Buffering when the store is down | persistent on-disk queue by default (`-remoteWrite.tmpDataPath`, `-remoteWrite.maxDiskUsagePerURL`) | `sending_queue` in memory by default; persistent queue needs the `file_storage` extension; retry then drop | **C6** |
| Overload protection | memory limit through flags; series limits (`-remoteWrite.maxHourlySeries`, `maxDailySeries`) | `memory_limiter` processor (refuses data when over the limit) | C6 |
| Data model | Prometheus samples, no translation | OTLP model (pdata) translated to Prometheus on export: names, units, `_total`, `target_info`, resource attributes | C1, C8 |
| Scaling out | cluster mode for scrape sharding; HA pairs | Target Allocator (Kubernetes) shards the `prometheus` receiver; otherwise run several Collectors | – |
| Self-monitoring | `vmagent_*` metrics | `otelcol_*` internal telemetry | all runs |
| Configuration | scrape YAML + command-line flags | one YAML with receivers, processors, exporters, pipelines | – |

## 4. Hypotheses to confirm or reject

| # | Hypothesis | Test |
|---|---|---|
| H1 | CPU and memory per series grow faster in the Collector (translation to the OTLP model and back) | C1, C2, C11 |
| H2 | Under a store outage VMAgent keeps all data (disk queue); the default Collector loses data after its retry time or when the queue fills | C6 |
| H3 | Dropping and relabeling series is cheaper in VMAgent | C7 |
| H4 | OTLP push costs the Collector more than the scrape of the same series (and costs the source more than serving a scrape) | C3 |
| H5 | The remote-write size gap (1.8 to 2.6×) is mostly the protocol (zstd vs snappy), not the data | C8 |
| H6 | With one Collector for both signals a large metrics load takes CPU from the traces; with Collector + VMAgent it does not | C10 |
| H7 | Churn (new series every scrape) grows memory more in the Collector | C5 |

## 5. Part B. Proposed task set (12 hours, nothing started)

### Method

- **Synthetic target** instead of the application: a small server (static pre-rendered Prometheus text, N series, optional churn that changes label values every scrape; an OTLP push mode for C3). It isolates the collector from application noise and reaches series counts that the PetClinic or product-catalog never produce. Sizes: 200 (as today), 2,000, 20,000, 200,000 series (about 55 MB of text per scrape at 200,000).
- **Same conditions for both:** the same vCPUs (4–5), same remote-write stub or VictoriaMetrics store on other vCPUs, scrape and export every 30 s unless the test varies it. Collector: the configuration used so far (`batch`, `prometheusremotewrite`) and a tuned one (no processors). VMAgent: default flags.
- **Run length:** 120 s warmup + 240 s measure (8 cycles at 30 s), about 7 min with start and stop; the outage test needs 15 min.
- **Measured per run:** process CPU (cgroup, µs per second and per 1,000 samples), RSS mean and peak, remote-write bytes per second and per sample, samples sent (from the tools' own metrics), scrape duration, sample age at arrival, failed or dropped samples. Repetitions: 2 where a number is compared; the difference counts if it exceeds the spread of the repetitions.
- **Stub:** the current stub only counts bytes; the outage test needs the real store (`STORE=full`, VictoriaMetrics on other vCPUs) to count samples that arrive.

### Tests

| ID | Test | Variants | Runs | Hours |
|---|---|---|---|---|
| **C0** | **Preparation (no measurement):** synthetic target, stub with injected delay and errors, Collector and VMAgent configs, sampler for both, check that the stub and the target keep up at 200,000 series; smoke of each test type (60 s) | – | smokes | 1.0 |
| **C1** | **Series scale, scrape:** N = 200 / 2,000 / 20,000 / 200,000, 30 s interval | VMAgent, Collector (prometheus receiver) × 4 sizes × 2 reps | 16 | 1.9 |
| **C11** | **Tuned Collector:** same at 20,000 and 200,000 without processors (no `batch`) | Collector tuned × 2 sizes × 2 reps | 4 | 0.5 |
| **C6** | **Store outage:** 20,000 series; 5 min normal, 5 min store down (503), 5 min recovered; samples that reach the store, memory, catch-up time | VMAgent default; Collector default; Collector with `file_storage` persistent queue × 2 reps | 6 (15 min each) | 1.5 |
| **C3** | **OTLP push vs scrape:** N = 2,000 / 20,000 / 200,000 pushed every 30 s | VMAgent OTLP endpoint, Collector OTLP receiver × 3 sizes × 2 reps | 12 | 1.4 |
| **C10** | **Contention with traces (Go, 40% load):** 15,600 req/s of traces plus 200,000 extra series; throughput, latency and trace CPU | S8-style one Collector vs S9-style Collector + VMAgent × 3 reps | 6 (6.5 min) | 0.65 |
| **C2** | **Scrape interval:** 20,000 series at 60 / 30 / 15 / 5 s | VMAgent, Collector × 4 intervals | 8 | 0.9 |
| **C7** | **Relabeling:** 20,000 series: none / drop half / add three labels | VMAgent relabeling, Collector `filter` / `transform` and scrape relabeling | 6 | 0.7 |
| **C5** | **Churn:** 20,000 series, 0% and 10% new series per scrape, 10 min (staleness handling, memory growth) | VMAgent, Collector × 2 | 4 (10 min) | 0.7 |
| **C4** | **Many targets:** 200,000 series as 1 / 10 / 100 targets | VMAgent, Collector × 3 | 6 | 0.7 |
| **C8** | **Protocol vs data:** VMAgent forced to the Prometheus protocol at 20,000 series, compared with VM native and the Collector (bytes per sample) | VMAgent `-remoteWrite.forcePromProto` × 2 reps | 2 | 0.2 |
| **Q1** | **Per-thread CPU, Java 40% (planned earlier, [status.md](../../plan/09-metrics-capturing/status.md)):** agent code vs application code for scenarios 1, 2, 6, 8, 10 | 1 rep each, `DIAG=1`, 240 + 360 s | 5 | 0.9 |
| | **Total measured** | | **76 runs** | **11.0 h** |
| | Buffer for repeats and failures | | | 1.0 h |
| | **Total** | | | **12.0 h** |

### Order and cut rule

Priority: C0, C1, C6, C3, C10, C11, C2, C7, C5, C4, C8, Q1. If time runs short, the last ones drop first (Q1 can also run on another day); the 12 h window ends with a hard deadline for starting new runs 30 min before the end. Analysis and `collectors.md` part A→B results are written while the later runs measure, not on the benchmark vCPUs.

### What the result will say

For each test one table: VMAgent vs Collector, difference with spread, and a verdict per hypothesis (H1–H7); then one recommendation table (which tool for which situation: few series with traces, many series, unreliable store, relabeling, one pipeline for all signals). The feature table of section 3 is updated with what the tests confirm.

### Needs your approval

1. The whole set (or a subset) for 12 hours, starting after C0 (scripts and smokes, no benchmark measurement).
2. Building the synthetic target and the stub extensions in this repository (scripts only).
3. C6 uses the VictoriaMetrics cluster binaries in `/opt/perf/vm` as the store for a few runs.
4. Whether OTLP push straight into VictoriaMetrics (no collector) should be added as a third path; it is not in the 12 hours.
