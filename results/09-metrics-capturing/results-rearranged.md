# Task 09 — Java: the four modes of the agent (scenarios 1, 2, 5, 7)

*Scenarios of [task.md](../../plan/09-metrics-capturing/task.md), Java only. 40% load (3,440 req/s), end to end: service, collector, VMAgent. eBPF is not part of these scenarios (kept at zero). The longer analysis: [results.md](results.md).*

| # | Agent mode | Metrics captured by | Metrics collected by | Traces captured by | Traces collected by | Measured |
|---|---|---|---|---|---|---|
| 1 | baseline, no agent | none | none | none | none | n=3 |
| 2 | traces | none | none | agent | otel-collector | n=2 |
| 5 | metrics | agent | otel-collector | none | none | n=2 (campaign of 2026-10-15, own clean service) |
| 7 | metrics + traces | agent | vmagent | agent | otel-collector | n=2 |

## Answer first: the four modes side by side, split by area

| | 1. Baseline (no agent) | 2. Agent: traces | 5. Agent: metrics | 7. Agent: metrics + traces |
|---|---|---|---|---|
| **CPU per request, µs** | | | | |
| Baseline: the service itself (user + kernel) | 387 (305 + 82) | 387 (305 + 82) | 381 (299 + 81) | 387 (305 + 82) |
| Agent: extra in the service (user / kernel) | – | +43.7 (+42 / +2) | +28.8 (+27 / +2) | +38.4 (+36 / +3) |
| Collector process | – | +11.3 | +0.2 | +11.1 |
| VMAgent process | – | – | – | +0.3 |
| eBPF | n/a | n/a | n/a | n/a |
| **End to end extra (% of the clean service)** | – | **+55.0** (14.2%) | **+29.0** (7.6%) | **+49.8** (12.9%) |
| **RAM, MB** | | | | |
| Baseline: service RSS | 1367 | 1367 | 1380 | 1367 |
| Agent: extra RSS of the service | – | +80 | +85 | +167 |
| Collector: memory (extra over the idle collector) | – | 95 RSS (+18) | 19 (cgroup of a metrics-only collector) | 96 RSS (+19) |
| VMAgent | – | – | – | about 9 (not recorded in this campaign; 9–13 MB in the 2026-10-15 campaign) |
| eBPF | n/a | n/a | n/a | n/a |
| **Latency, ms** | | | | |
| Baseline: p50 / p90 / p99 | 0.451 / 0.607 / 0.786 | 0.451 / 0.607 / 0.786 | 0.444 / 0.600 / 0.779 | 0.451 / 0.607 / 0.786 |
| Agent: added p50 / p90 / p99 | – | +0.031 / +0.046 / +0.170 | +0.026 / +0.032 / +0.071 | +0.025 / +0.035 / +0.154 |
| Collector, VMAgent: added | – | 0 (off the request path: the export is asynchronous) | 0 (off the request path: the export is asynchronous) | 0 (off the request path: the export is asynchronous) |
| eBPF | n/a | n/a | n/a | n/a |

| **Telemetry produced, bytes per second on the wire (3,440 req/s)** | | | | |
| Traces: agent → Collector (OTLP, uncompressed) | 0 | 8.4 MB/s (2.5 KB per request) | 0 | 8.4 MB/s (2.5 KB per request) |
| Metrics: agent → Collector (OTLP push) or ← VMAgent (scrape, gzip) | 0 | 0 | 459 B/s (13.8 KB per 30 s) | 125 B/s (3.8 KB per 30 s) |
| **Total produced by the agent** | **0** | **8.4 MB/s** | **459 B/s** | **8.4 MB/s** |
| Onward to the store (remote write) | 0 | 0 (spans dropped by the nop sink) | 281 B/s (from the Collector) | 167 B/s (from VMAgent) |

Scenario 5 has its own clean service (campaign of 2026-10-15), so its baseline column differs slightly (381 vs 387 µs). The Collector in scenario 5 receives only 57 OTLP data points every 30 s and costs +0.2 µs per request (0.7 ms of CPU per second at 3,440 req/s): measured, but too thin to see as a bar; it is labelled in the figure.

![Java areas](images/rearranged-java-areas.png)

*Figure 1. Top row: CPU per request by area (the clean service's own CPU in grey, the agent in blue, the collector in orange, VMAgent in purple; axis starts at 300), extra memory by area, baseline latency with what the agent adds on top (p50 and p99). Bottom row: the two data flows and how to read them.*

**Data flow 1 vs data flow 2.** Flow 1 is the traces: what the agent sends to the Collector over OTLP, in MB per second; traces are one record per span (6 per request), so they are the bulk of the telemetry, and the Collector drops them (nop sink), so nothing goes onward. Flow 2 is the metrics, in bytes per second (about 18,000 times less, hence its own scale): the solid bar is what the agent sends out (OTLP push to the Collector in scenario 5, a Prometheus scrape by VMAgent in scenario 7), the hatched bar is what the Collector or VMAgent forwards to the store by remote write. The baseline produces no telemetry.

- **Traces cost about twice what metrics cost:** +55 µs (traces) against +29 µs (metrics). Traces cost 44 µs in the agent plus 11 µs in the collector, which has to take 6.2 spans per request; metrics cost 29 µs in the agent and under 1 µs in the collector.
- **Metrics + traces cost +50 µs, no more than traces alone (+55 µs):** this is not a saving, it is the noise of the measurement (section 3); the real cost of metrics on top of traces is 0 to a few µs.
- **The agent is all of the latency and RAM cost:** +0.031 ms at the median and +0.17 ms at p99 for traces, +80 to +167 MB for traces and for metrics + traces; the collector and VMAgent are off the request path.

## 1. CPU in more detail

### Where the agent's CPU goes (per-thread run, 40% load, one run per variant)

| CPU µs per request | 1. Baseline | 2. Traces | 5. Metrics | 7. Metrics + traces |
|---|---|---|---|---|
| Tomcat request threads (the agent's hooks run here) | 346 | 368 (+22) | *not run per thread* (metrics via VMAgent, S4: 371, +26) | 371 (+25) |
| Tomcat poller | 32 | 32 | (S4: 32) | 32 |
| GC + JIT + other JVM threads | 1 | 3 (+2) | (S4: 1) | 3 (+2) |
| Agent threads (OkHttp export, batch span processor) | 0 | 12 (+12) | (S4: 0, the Prometheus endpoint is read by VMAgent) | 11 (+11) |
| **Total** | 379 | 415 (+36, +9.5%) | (S4: 405, +6.9%) | 418 (+39, +10.2%) |

**Why scenario 5 is not in this table:** the per-thread sampler was used only in the 2026-10-14 runs (scenarios 1, 2, 7 and the metrics-only run through VMAgent, S4); scenario 5 (metrics pushed over OTLP to the Collector) comes from the 2026-10-15 campaign, which had no per-thread run. The S4 column is its nearest measured relative (the same agent metrics, scraped instead of pushed); the push adds an OTLP export thread of the agent, which is expected to be small (the whole OTLP export of metrics is 57 data points every 30 s). Measuring it per thread takes one run.

![Threads](images/rearranged-java-threads.png)

*Figure 2. Left: CPU per request by thread group (per-thread run, 40% load; axis starts at 300; the scenario 5 bar shows the metrics-only run through VMAgent, S4, because scenario 5 was not run per thread). Right: the agent's export threads in scenarios 2 and 7.*

The agent's cost has two parts: **hooks in the request threads** (+22 to +25 µs: creating spans, recording metrics, propagating context) and **export threads** (+11 to +12 µs: serialising and sending the spans over OTLP). That run (per-thread sampler, 120 + 240 s) shows smaller totals than the main matrix (+44 / +38 µs for the service); read the split from it. Scenario 5 (metrics pushed over OTLP) has no per-thread run; its +29 µs is of the size of the metrics through VMAgent (+27 µs), i.e. the same hook cost.

### The other loads (end-to-end extra CPU, % of the clean service)

| # | Agent mode | 20% (1,720 req/s) | 40% (3,440 req/s) | 60% (5,160 req/s) |
|---|---|---|---|---|
| 2 | traces | – | 14.2 (n=2) | 11.1 (n=2) |
| 5 | metrics | 7.3 (n=1) | 7.6 (n=2) | 7.0 (n=2) |
| 7 | metrics + traces | – | 12.9 (n=2) | – |

![Loads](images/rearranged-java-loads.png)

*Figure 3. End-to-end extra CPU by load and scenario.*

## 2. Volumetrics: what is produced

Counted in a separate short run (100 req/s, 120 s of load, the agent exporting traces and metrics over OTLP to a Collector that writes both to files: `raw/volumetrics-java/`). The counts do not depend on the load.

![Volumetrics](images/rearranged-java-volume.png)

*Figure 4. What the agent produces. Left: spans and span attributes per request. Middle: the most frequent spans per request with their attributes. Right: metrics, OTLP data points and Prometheus series per 30 s.*

### Traces (scenarios 2 and 7)

| | per request | per second at 40% load (3,440 req/s) |
|---|---|---|
| Spans | 6.15 | 21,162 |
| Span attributes (sum over the spans) | 42.6 | 146,656 |
| Attributes per span | 6.93 | |
| Spans per trace | 6.19 | |
| Resource attributes (once per export batch of about 138 spans) | 19 | |
| Distinct span names / attribute keys | 41 / 24 | |

Every span carries `thread.id` and `thread.name`; the database spans (about 2.5 per request) carry `db.name`, `db.operation`, `db.system`, `db.statement`, `db.user`, `db.connection_string`; the HTTP server span carries 14–15 attributes (`url.*`, `http.*`, `client.address`, `user_agent.original`, ...). The Hibernate / JDBC span names contain the random id of the in-memory database (`SELECT <uuid>.owners`), which is why there are 41 distinct span names.

### Metrics (scenarios 5 and 7)

| | per export / scrape (every 30 s) | per second |
|---|---|---|
| Metrics (instruments, OTLP) | 24 (5 histograms, 17 sums, 2 gauges) | |
| Data points (OTLP measurements) | 57 | 1.9 |
| of them histogram data points, with bucket counts | 10, with 133 bucket counts | |
| Attributes on the data points | 108 (and 19 resource attributes per export) | |
| Prometheus series in one scrape (scenario 7; every histogram bucket, sum and count is a series) | 195 (21 names, 53 KB) | 6.5 samples |
| Remote write to the store (compressed) | via VMAgent 167 B/s (scenario 7; 156 B/s for metrics alone); via the Collector 281 B/s (scenario 5) | |

The load changes none of these numbers: series and points follow the label values (routes, status codes), not the request rate.

### Bytes: the telemetry dataflow

![Dataflow](images/rearranged-java-dataflow.png)

*Figure 5. Left: the bytes per second the agent sends out in each scenario (0 in the baseline). Right: every hop, scenario by scenario; the arrow width follows the logarithm of the bytes per second.*

| Bytes per second at 40% load (3,440 req/s) | 1. Baseline | 2. Traces | 5. Metrics | 7. Metrics + traces |
|---|---|---|---|---|
| Agent → Collector, traces (OTLP, no compression) | 0 | 8.4 MB/s (2.5 KB per request; raw 2.5 KB) | – | 8.4 MB/s |
| Agent → Collector, metrics (OTLP push every 30 s) | 0 | – | 459 B/s (13.8 KB per export) | – |
| VMAgent ← agent, metrics (Prometheus scrape every 30 s, gzip) | 0 | – | – | 125 B/s (3.8 KB per scrape; raw 54.7 KB) |
| **Produced by the agent, total** | **0** | **8.4 MB/s** | **459 B/s** | **8.4 MB/s** |
| Onward to the store (remote write) | 0 | 0 (the spans are dropped by the nop sink) | 281 B/s (Collector) | 167 B/s (VMAgent) |

**Why the metrics of scenarios 5 and 7 differ in data flow 2.** Both carry the same content, about 195 series every 30 s; what differs is the protocol and the compression of each hop:

| Per 30 s | Scenario 5: push to the Collector | Scenario 7: scrape by VMAgent |
|---|---|---|
| Agent out | OTLP/HTTP protobuf, **not compressed**: 13.8 KB per export (57 data points) | Prometheus text, **gzip**: 3.8 KB per scrape (54.7 KB raw, 195 series) |
| To the store | Prometheus remote write 0.1.0, **snappy**: 8.5 KB per export (198 series, 43 B per series) | VictoriaMetrics remote write, **zstd**: 4.7 KB per scrape (195 series, 24 B per series) |

The Java agent does not compress its OTLP export (the 15:1 gzip of the scrape text is what makes the scrape 3.7 times smaller than the OTLP push although the text is 3.9 times larger), and VMAgent sends its own remote-write protocol with zstd (seen in the request headers: `X-Victoriametrics-Remote-Write-Version: 1`, `Content-Encoding: zstd`), the Collector the Prometheus protocol with snappy. Our remote-write stub accepts both; a real VictoriaMetrics accepts both too, so the 281 vs 167 B/s is a property of the two senders, not of the data. (Scenario 7 sends 7% more than the metrics-only run, 167 vs 156 B/s; not investigated.)

- **Traces are the bulk of the telemetry:** 8.4 MB/s on the wire, 18,404 times the metrics. This is also why the collector has CPU work for traces and almost none for metrics.
- **Metrics are tiny:** a 30 s export is a few KB, and what reaches the store is a few hundred bytes per second; the Prometheus scrape is 50+ KB of text that gzip reduces to a few KB.

## 3. Why metrics + traces (7) are not cheaper than traces (2)

The table shows scenario 7 (50 µs) 5 µs *cheaper* than scenario 2 (55 µs). Adding work cannot remove work, so this is a measurement artefact:

![Noise](images/rearranged-java-noise.png)

*Figure 6. Every run at 40% load. The same configuration varies between repetitions: baseline 381 / 391 / 388, metrics through VMAgent 412 / 416 / 413, traces 427 / 433 µs.*

| App CPU per request, µs | repetition 1 | repetition 2 | mean |
|---|---|---|---|
| S2 traces | 427.2 | 433.2 | 430.2 |
| S7 metrics + traces | 422.8 | 427.0 | 424.9 |
| S7 − S2 | -4.3 | -6.2 | |

1. **The trace pipeline is identical in both:** 6.15 and 6.15 spans per request, the collector costs 11.3 and 11.1 µs.
2. **The difference sits in the service's own user time** (+42 µs in S2, +36 µs in S7), where the run-to-run variation is of the same size: the same configuration moves by 3–10 µs between repetitions (figure), and each scenario has only 2 repetitions.
3. **Other evidence in the same task points the other way:** in the per-thread runs scenario 7 is 3 µs *more* expensive than scenario 2 (418 vs 415 µs). Two measurements with opposite signs and a spread of ±5 µs: the true cost of metrics on top of traces lies between 0 and a few µs.
4. **A small cost is expected:** once the agent instruments the request for traces, a metric is one more `record` on the same hook (about 1–3 µs); the 27 µs of the metrics-only mode is the agent's fixed hook cost, which traces already pay.

**Reading:** metrics on top of traces cost about 0 to 3 µs (≤ 1% of the service); the 5 µs in the table is noise. To pin the number down, scenarios 2 and 7 have to be repeated at least 6 times each, interleaved with the baseline (about 2 hours).

## 4. Caveats

- One application, one host (WSL2); 240 s warmup + 360 s measure; scenarios 1, 2, 7 from the campaign of 2026-10-14 (n=2–3), scenario 5 from 2026-10-15 (n=2, own clean service: 381 µs instead of 387 µs).
- The collector is a `nop` sink (spans are received and dropped) and the metrics go to a remote-write stub: the cost of a real trace backend or of VictoriaMetrics is not included.
- The service's RSS includes the pre-touched 1 GB heap; collector RSS of scenarios 2 and 7 is the process RSS, of scenario 5 the cgroup.
- VMAgent's CPU in scenario 7 is estimated from its total CPU over the whole run divided by all requests.
- Scenario 5 sends the metrics through the Collector, scenario 7 through VMAgent; the metrics-only mode through VMAgent (S4) costs +27 µs, the same within the noise.