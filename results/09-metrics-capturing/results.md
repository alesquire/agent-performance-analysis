# Task 09 — results: metrics capturing (agent, Micrometer, eBPF)

*Step 1 of the survey: clean applications. eBPF = Beyla v3.36.0 as an eBPF filter only (no Java agent); Java agent = OTel Java agent 2.31.1; Go agent = `otelc` v1.1.0. **Cost of every scenario of task.md, side by side: section 2 (10 Java scenarios) and section 3 (15 Go scenarios), 40% load.** This document holds what those two do not: the contracts and what agent and eBPF share, Micrometer, the agent and eBPF together, series volumetrics, storage, architecture. Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Contract tables: [contracts.md](contracts.md). eBPF in the industry: [ebpf-positioning.md](ebpf-positioning.md).*

## 1. Answers

> **Disclaimer: the two collection paths are not the same API.** Through **VMAgent** (Java scenarios 4, 7, 9, 11; Go 4, 7, 9, 11, 12, 14) the source exposes a Prometheus endpoint and VMAgent **pulls** it every 30 s (text, gzip). Through the **Collector** (Java 5, 6, 8, 10; Go 5, 6, 8, 10, 13, 15) nothing is scraped: the agent inside the service process (or Beyla, in its own process) **pushes** OTLP/HTTP protobuf every 30 s, the same way it pushes traces. So VMAgent against Collector compares two paths, not two tools on the same input: the source builds a different payload (scrape text vs OTLP), the wire encoding differs (gzip vs uncompressed) and so does the protocol to the store. A like-for-like pair (the Collector scraping the same endpoint) was measured only for Java, in the 2026-10-15 campaign ([collectors.md §6](collectors.md)).

| Question | Answer |
|---|---|
| **Contracts** | **The agent follows semconv, Micrometer does not, Beyla follows semconv for HTTP and process.** Agent: 21 names, 195 series, 53 KB. Micrometer: 76 names, 144 series, 20 KB, own naming. Beyla: 9 logical metrics (12 names with info), 232 series, 70 KB, no JVM metrics. Section 2.2, [contracts.md](contracts.md). |
| **What agent and eBPF share** | **Almost nothing.** Java: of 28 logical metrics, 19 only in the agent (JVM, DB pool), 8 only in eBPF (HTTP body sizes, `process_*`), **1 in both** (the HTTP latency histogram). Go: 11 agent only (Go runtime, RPC sizes), 7 eBPF only (SQL, `process_*`), 1 in both (RPC latency). They are complementary. Sections 2.2 and 3.2. |
| **Cost, Java (40%, 3 repetitions)** | Agent metrics +8.4% (VMAgent) / +8.5% (Collector); eBPF metrics +9.4% / +10.2%; agent traces +14.1%; metrics on top of agent traces +1.4 µs; eBPF metrics on top of agent traces +37 µs. The path (VMAgent or Collector) makes no difference, the source does. section 2. |
| **Cost, Go (40%)** | Agent traces +21 µs (12.6%), eBPF traces +65 µs (38.8%); agent metrics +10 µs, eBPF metrics +58 to +60 µs; VMAgent vs Collector within 2 µs. section 3. |
| **Why does the volume to the store differ between VMAgent and the Collector?** | With the same scrape configuration both send the same samples in the same number of requests; the Collector's requests are 5.4× larger on synthetic data: 3.3× is the protocol (snappy vs zstd), 1.6× is label content not yet identified. In the applications 1.65 to 2.7×, and the Collector fed by OTLP push also carries target and scope information. [collectors.md §6](collectors.md). |
| **Agent and eBPF in one service: CPU split** | Estimated from the single-source scenarios (agent part from the agent-only scenario with the same signal, eBPF probes part from the eBPF-only scenario): Java scenarios 10 and 11 ≈ +43 (agent) + ≈ +29 (eBPF probes), residual −1 and −5 µs; Go scenarios 10 and 11 ≈ +17 + ≈ +46, residual +3 and +4; Go scenarios 12 and 13 (agent metrics + eBPF traces) ≈ +10 + ≈ +46, residual +10 µs (a little more than the sum). The per-thread run is consistent (Java scenario 10: +63 µs in the request threads against +30 and +25 alone). Sections 2.1, 2.3, 3.1. |
| **eBPF beyond metrics, side effects** | Six roles (networking, network monitoring below the process, runtime security, service metrics, profiling, tracing) and the side effects (kernel time in the application's threads, kernel memory, privileges, kernel dependency, event loss, interference with other eBPF tools): [ebpf-positioning.md §9](ebpf-positioning.md). |
| **Micrometer** | Costs the same as the agent for metrics (+6–8%); the **embedded** Micrometer that nothing exposes costs +4 to +5%. Section 2.6. |
| **Agent and eBPF together (Java)** | Cost = the sum (+16.6%), latency +0.06 ms at the median. Section 2.7. |
| **Volumetrics** | **Independent of load**, driven by routes and labels: agent 195 series, Micrometer 144, Beyla 236 per scrape; error traffic adds series (agent +26%). Section 2.5. Spans, attributes and bytes per second: sections 2.4 and 3.4. |
| **Storage** | The remote-write stub is a fair stand-in for VictoriaMetrics (the real store is +2 pp at most). Section 2.6. |

## 2. Java: the scenarios of task.md, side by side

*Scenarios of [task.md](../../plan/09-metrics-capturing/task.md), Java service, 40% load (3,440 req/s), end to end: service, eBPF process, collector and VMAgent. Measured: one session, interleaved, 3 repetitions each. Each row is extra over the clean service of its own session.*

| # | Metrics captured by | Metrics collected by | Traces captured by | Traces collected by | Measured |
|---|---|---|---|---|---|
| 1 | none | none | none | none | n=3 |
| 2 | none | none | agent | otel-collector | n=3 |
| 4 | agent | vmagent | none | none | n=3 |
| 5 | agent | otel-collector | none | none | n=3 |
| 6 | eBPF | otel-collector | none | none | n=3 |
| 7 | eBPF | vmagent | none | none | n=3 |
| 8 | agent | otel-collector | agent | otel-collector | n=3 |
| 9 | agent | vmagent | agent | otel-collector | n=3 |
| 10 | eBPF | otel-collector | agent | otel-collector | n=3 |
| 11 | eBPF | vmagent | agent | otel-collector | n=3 |

> **Disclaimer: the two collection paths are not the same API.** Through **VMAgent** (scenarios 4, 7, 9, 11) the source exposes a Prometheus endpoint and VMAgent **pulls** it every 30 s (text, gzip). Through the **Collector** (scenarios 5, 6, 8, 10) nothing is scraped: the agent inside the service process (or Beyla, in its own process) **pushes** OTLP/HTTP protobuf every 30 s, the same way it pushes traces. So VMAgent against Collector compares two paths, not two tools on the same input: the source builds a different payload (scrape text vs OTLP), the wire encoding differs (gzip vs uncompressed) and so does the protocol to the store. A like-for-like pair (the Collector scraping the same endpoint) was measured only for Java, in the 2026-10-15 campaign ([collectors.md §6](collectors.md)).

### 2.1 Answer first: the scenarios side by side, split by area

Clean service: 383 µs of CPU per request (301 user + 82 kernel), RSS 1381 MB, latency p50 / p90 / p99 0.447 / 0.601 / 0.798 ms.

| # | Scenario | CPU µs per request, agent in the service (user / kernel) | eBPF probes in the service (user / kernel) | eBPF process | collector + VMAgent | **end to end** (% of clean) | RAM MB: service / Beyla total (own) / collector+VMAgent | latency added p50 / p99, ms | traces → collector | metrics → collector or VMAgent | → store |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | agent traces | +42.7 (+41 / +2) | – | – | +11.2 | **+53.9** (14.1%) | +67 / coll. +17 | +0.030 / +0.169 | 8.4 MB/s | 0 | 0 |
| 4 | agent metrics (VMAgent) | +32.1 (+32 / +0) | – | – | +0.2 | **+32.4** (8.4%) | +62 / coll. +9 | +0.028 / +0.070 | 0 | 109 B/s | 156 B/s |
| 5 | agent metrics (Collector) | +32.4 (+32 / +1) | – | – | +0.2 | **+32.6** (8.5%) | +69 / coll. +19 | +0.029 / +0.062 | 0 | 459 B/s | 281 B/s |
| 6 | eBPF metrics (Collector) | – | +28.9 (+2 / +27) | +9.8 | +0.2 | **+38.9** (10.2%) | -3 / Beyla 232 (54) / coll. +23 | +0.034 / +0.048 | 0 | 471 B/s | 372 B/s |
| 7 | eBPF metrics (VMAgent) | – | +29.0 (+2 / +27) | +6.7 | +0.2 | **+36.0** (9.4%) | -1 / Beyla 228 (50) / coll. +11 | +0.034 / +0.045 | 0 | 95 B/s | 142 B/s |
| 8 | agent metrics + traces (Collector) | +43.9 (+42 / +2) | – | – | +11.5 | **+55.4** (14.5%) | +133 / coll. +18 | +0.030 / +0.155 | 8.4 MB/s | 459 B/s | 295 B/s |
| 9 | agent metrics (VMAgent) + agent traces | +41.0 (+40 / +1) | – | – | +11.3 | **+52.3** (13.7%) | +144 / coll. +27 | +0.028 / +0.148 | 8.4 MB/s | 116 B/s | 167 B/s |
| 10 | eBPF metrics + agent traces (Collector) | ≈+43 (S2) | ≈+29 (S6); service +70.5, residual -1.1 | +9.8 | +11.9 | **+92.2** (24.1%) | +63 / Beyla 233 (55) / coll. +18 | +0.063 / +0.208 | 8.4 MB/s | 471 B/s | 467 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | ≈+43 (S2) | ≈+29 (S7); service +66.3, residual -5.4 | +6.8 | +11.7 | **+84.8** (22.1%) | +66 / Beyla 228 (50) / coll. +28 | +0.059 / +0.186 | 8.4 MB/s | 110 B/s | 164 B/s |

![Java areas](images/results-java-areas.png)

*Figure 1. Scenario numbers of task.md on the x axis. Top row: CPU per request by area (the clean service's CPU in grey, the agent in blue, eBPF in green: solid = probes in the service's threads (S3, S6, S7, S14, S15 have no agent), hatched = Beyla's process, the collector and VMAgent in orange), extra memory by area (solid green = Beyla's own memory, hatched green = kernel memory of its BPF maps), baseline latency with what is added on top (p50 and p99). Bottom row: the two data flows and how to read them. Where agent and eBPF are in the same service, the service segment is split into the agent part (blue, from the agent-only scenario with the same signal) and the eBPF probes part (green, from the eBPF-only scenario), scaled to the measured total; the table gives the residual. Collector and VMAgent CPU below 3 µs is drawn at a minimum height (cross hatch) with the true value beside it.*

**Data flow 1 vs data flow 2.** Flow 1 is the traces: what the traces source sends to the Collector over OTLP; traces are one record per span, so they are the bulk of the telemetry, and the Collector drops them (nop sink). Flow 2 is the metrics, in bytes per second and much smaller: the solid bar is what the metrics source sends (OTLP push to the Collector, or the Prometheus scrape by VMAgent), the hatched bar is what the Collector or VMAgent forwards to the store by remote write. The baseline produces no telemetry.


**Takeaways**

- Metrics on top of agent traces are almost free: S8 +55.4 vs S2 +53.9 µs per request (difference +1.4).
- eBPF metrics cost about the same alone (S6 +38.9) and on top of agent traces (S10 − S8 = +36.8); agent metrics alone cost S5 +32.6.
- VMAgent vs Collector as the metrics path changes the end-to-end CPU by -0.2 µs (S4 − S5): the path is not the driver, the source is.

### 2.2 What the agent and eBPF capture: only the agent, only eBPF, both

Logical metric = name without `_bucket` / `_sum` / `_count` / `_total`; info and self-metrics (`target_info`, `beyla_build_info`) left out. Scrapes of the 40% sessions: Java scenario 4 (agent) vs scenario 7 (eBPF), Go scenario 4 vs scenario 7 (`raw/runs-java-all`, `raw/runs-go-gaps`); numbers: `raw/overlap-attrs.json` (`scripts/overlap_attrs09.py`). **Left circle = agent only, right circle = eBPF only, overlap = both** (circle area proportional to the number of metrics).

![Euler diagram, Java](images/overlap-euler.png)

*Figure 2. Logical metrics of the agent (blue) and of eBPF (green) for the Java service: 19 + 1 + 8 = 28.*

| Region | Metrics | Series | What it is |
|---|---|---|---|
| **Agent only** (left) | 19 (68%) | 109 | JVM: `jvm_memory_used/committed/limit_bytes`, `jvm_memory_used_after_last_gc_bytes`, `jvm_gc_duration_seconds`, `jvm_thread`, `jvm_class(_loaded/_unloaded)`, `jvm_cpu(_time/_recent_utilization)`; DB pool: `db_client_connections_*` (create / use / wait time, usage, max, idle, pending) |
| **Both** | 1 (4%) | agent 85 / eBPF 90 | `http_server_request_duration_seconds`, same name, same unit, same semconv name |
| **eBPF only** (right) | 8 (29%) | 142 | `http_server_request_body_size_bytes`, `http_server_response_body_size_bytes` (65 series each), `process_*` (CPU time and utilisation, memory usage and virtual, disk and network I/O) |

**Attributes (label keys), same split:**

| Region | Label keys |
|---|---|
| **Agent only** | `jvm_gc_name`, `jvm_gc_action`, `jvm_memory_type`, `jvm_memory_pool_name`, `jvm_thread_state`, `jvm_thread_daemon`, `pool_name`, `state` (DB pool), `network_protocol_version`, `otel_scope_name` / `_version` / `_schema_url` |
| **Both** | `http_request_method`, `http_response_status_code`, `http_route`, `url_scheme` (the four labels of the shared histogram) |
| **eBPF only** | `server_address`, `server_port`, `service_name`, `service_namespace`, `job`, `instance`, `host_name`; `process_pid`, `process_parent_pid`, `process_command`, `process_owner`; `cpu_mode`, `disk_io_direction`, `network_io_direction` |

**Reading:** the shared histogram has the same four labels in both; the agent adds the protocol version and the instrumentation scope, eBPF adds the server address and port and the identity labels it sets itself (`job` / `instance`; VMAgent needs `honor_labels`). Everything JVM-internal (memory, GC, threads, DB pool) exists only in the agent, because eBPF sees sockets and syscalls, not the heap; everything about the process and the HTTP body sizes exists only in eBPF.

#### Other findings of the contract comparison ([contracts.md](contracts.md))

1. **Gaps**: the agent has no `process_*` and no `db.client.operation.duration`; Beyla (eBPF only) has no JVM, no DB-client and no `db_client_connections_*` metrics; Micrometer has Tomcat, executors, Spring Data and logback that nobody else has.
2. **Errors**: agent `error_type=500`; Micrometer exception class + `outcome`; Beyla no error label on HTTP.
3. **Histograms**: the agent's default buckets put 99.99% of requests in the first bucket; Micrometer has no buckets; the bridge turns summaries into `+Inf`-only histograms.
4. **Identity**: the agent adds `target_info` (19 labels) and `otel_scope_*`; Beyla sets `job` / `instance` itself.

### 2.3 Comparisons between scenarios (end-to-end CPU, µs per request)

| Question | Scenarios | Difference | sd over repetitions |
|---|---|---|---|
| Metrics on top of agent traces, one Collector | S8 − S2 | +1.4 | 1.1 (n=3) |
| Metrics on top of agent traces, VMAgent | S9 − S2 | -1.6 | 7.1 (n=3) |
| VMAgent vs Collector, agent metrics | S4 − S5 | -0.2 | 5.4 (n=3) |
| VMAgent vs Collector, eBPF metrics | S7 − S6 | -2.9 | 1.7 (n=3) |
| VMAgent vs Collector, agent metrics + agent traces | S9 − S8 | -3.0 | 6.0 (n=3) |
| VMAgent vs Collector, eBPF metrics + agent traces | S11 − S10 | -7.4 | 2.2 (n=3) |
| eBPF vs agent, metrics only (Collector) | S6 − S5 | +6.3 | 6.4 (n=3) |
| eBPF vs agent, metrics only (VMAgent) | S7 − S4 | +3.6 | 1.4 (n=3) |
| eBPF vs agent, metrics on top of agent traces (Collector) | S10 − S8 | +36.8 | 2.6 (n=3) |
| eBPF vs agent, metrics on top of agent traces (VMAgent) | S11 − S9 | +32.5 | 6.3 (n=3) |

![Noise](images/results-java-noise.png)

*Figure 3. End-to-end extra CPU per request: one group per scenario, one bar per repetition (shades of blue), black line = mean.*

### 2.4 Where the CPU goes: threads of the service (Java 40%, one run per scenario with per-thread CPU)

CPU µs per request by thread group in one run per scenario (`raw/parts-q1`), difference to the clean service (scenario 1) in brackets. Request threads = Tomcat worker threads, where the application code, the agent's hooks and the eBPF probes' kernel time are charged; agent threads = threads that exist only with an agent (OkHttp export, batch span processor).

| Scenario | Request threads | Tomcat poller | GC + JIT + JVM | Agent / exporter threads | Total | vs clean |
|---|---|---|---|---|---|---|
| 1 clean | 342 | 32 | 1 | 0 | 376 | – |
| 2 agent traces | 373 (**+30**) | 32 | 3 | **13** | 421 | +12.1% |
| 6 eBPF metrics (Collector) | 367 (**+25**) | 33 | 1 | 0 | 401 | +6.7% |
| 8 agent metrics + traces (Collector) | 376 (**+34**) | 32 | 3 | **14** | 425 | +13.1% |
| 10 eBPF metrics + agent traces | 406 (**+63**) | 32 | 2 | **15** | 455 | +21.2% |

![Q1](images/results-java-threads.png)

*Figure 4. Extra CPU per request by thread group, one run per scenario.*

- **The application's own work does not change:** the clean service spends 342 µs per request in the request threads, and the increase in every scenario is in the same threads (agent hooks, eBPF kernel time) plus, for traces, the exporter threads. The assumption of the area charts (the clean service's CPU is constant) holds.
- **Agent traces:** +30 µs in the request threads (the hooks) and +13 µs in exporter threads (`okhttp-dispatch` 5, `OkHttp` 5, `BatchSpanProcessor` 3).
- **eBPF has no threads of its own in the service:** scenario 6 adds +25 µs, all in the Tomcat request threads (kernel time of the probes); Beyla's own process is outside the service (results above).
- **Metrics on top of agent traces:** +4 µs in the request threads (scenario 8 vs 2); the exporter threads do not grow (14 vs 13).
- **eBPF on top of agent traces (scenario 10):** +63 µs in the request threads against +30 (agent traces alone) and +25 (eBPF metrics alone): close to additive (+55), the +8 is within the spread of one run (the 40% session of 3 repetitions gives a residual of −1 µs).

### 2.5 Volumetrics: what the sources produce

| Source | spans / request | attributes / span | resource attrs | distinct span names | traces wire, B / request | **traces flow, MB/s** | metrics per 30 s | data points | point attributes | metrics wire, B per 30 s | **metrics flow, B/s** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agent | 6.19 | 6.93 | 19 | 41 | 2,454 | **8.4** | 24 | 57 | 108 | 13,760 | **459** |
| eBPF (Beyla) | – | – | – | – | – | – | 16 | 40 | 153 | 14,140 | **471** |

*Flows are absolute, at 3,440 req/s: traces = wire bytes per request × 3,440; metrics = OTLP bytes per 30 s export ÷ 30 (uncompressed, push to the Collector). With VMAgent the metrics are scraped as Prometheus text (gzip), which is smaller: S4 109 B/s, S7 95 B/s, S9 116 B/s, S11 110 B/s. Spans per request = spans per trace (one trace = one request). The Collector drops the traces (nop sink).*

```plantuml
@startuml
left to right direction
skinparam shadowing false
rectangle "Service" as svc
rectangle "Agent (SDK) in the service" as ag
rectangle "Beyla (eBPF)" as eb
rectangle "OTel Collector" as col
rectangle "VMAgent" as vm
database "remote-write stub" as st
svc --> ag
svc ..> eb : kernel probes
ag --> col : OTLP traces (flow 1), OTLP metrics (flow 2)
eb --> col : OTLP metrics (flow 2)
ag --> vm : Prometheus scrape (flow 2)
eb --> vm : Prometheus scrape (flow 2)
col --> st : remote write
vm --> st : remote write
@enduml
```

### 2.6 Series per scrape

Series (sample lines) in one scrape after the load, and remote write via VMAgent from the 40% runs ([raw/cost/volumetrics.md](raw/cost/volumetrics.md)).

| Source | Series | Scrape | Remote write via VMAgent | With 404 / 500 traffic |
|---|---|---|---|---|
| Micrometer | 144 | 20 KB | 185 B/s | 153 series, 21 KB |
| Agent | 195 | 53 KB | 156 B/s | 246 series, 69 KB |
| Beyla (eBPF) | 236 | 70 KB | 142 B/s | – |
| Agent + Beyla | 475 | – | 310 B/s | – |
| Micrometer + agent (bridge) | 510 | 112 KB | 522 B/s | – |

![volumetrics](images/volumetrics.png)

*Figure 5. Series and scrape size of one scrape per source, with and without error traffic (404 / 500).*

- **Volume follows the label values (routes, status codes), not the request rate**: the same numbers at 20, 40 and 60%.
- 44% of the agent's series are the HTTP histogram (85 of 195: routes × 15 buckets).
- Beyla puts the **raw path** into `http_route` for an unmatched URL (seen: `/does-not-exist`): every distinct unmatched path would add series.
- With the agent present, Beyla also reports the agent's own Prometheus endpoint (`:9464`, scraped by VMAgent) as an HTTP server: +44 series (Go: 88 → 132).
- The pipeline is negligible: VMAgent 0.09 s of CPU per 100 s, the VictoriaMetrics cluster 0.35 s, the null stub 0.02 s.

### 2.7 In-process sources: Micrometer, agent, traces (campaign 2026-10-14)

CPU = app cgroup CPU per request in one 5-minute period per level, extra over the clean app of the same repetition, mean ± sd ([raw/cost/stats.md](raw/cost/stats.md)). Clean app: 403 µs per request at 20%, 381–388 at 40%, 405 at 60%. These two-repetition numbers are older than the consistent session of section 2 (S4 +8.4%, S2 +14.1% at 40%) and are kept for what that session does not contain: Micrometer, the embedded Micrometer, the load dependence and the split by thread.

| Variant | What it is | 20% (n=2) | 40% (n=3) | 60% (n=2) |
|---|---|---|---|---|
| `legacy` | embedded Micrometer, nothing exposed | – | +5.1 ± 1.5 | +4.1 ± 2.4 |
| `mm` | Micrometer + Prometheus endpoint | +7.1 ± 0.3 | +7.6 ± 1.7 | +6.0 ± 2.0 |
| `otelm` | agent, metrics only | +6.4 ± 0.1 | +7.0 ± 1.0 | +4.4 ± 2.0 |
| `tr` | agent, traces only | – | +11.5 ± 0.8 | +8.3 ± 0.6 |
| `tr+otelm` | agent, traces + metrics | – | +10.2 ± 1.1 | – |
| `mm+otelm` | Micrometer bridged into the agent | – | +16.5 ± 1.4 | – |

![extra CPU per request](images/cost-extra-cpu.png)

*Figure 6. Extra app CPU per request over the clean app, three load levels (bars = means, dots = single repetitions).*

1. **Micrometer and agent metrics cost the same**: `mm` − `otelm` is +0.6 to +1.5 pp, below the spread.
2. **The cost is per request**: the same percentage at 20, 40 and 60%.
3. **Agent, Micrometer and traces cost user time only** (+19 to +42 µs per request, kernel unchanged); eBPF costs kernel time instead.

| Variant | User µs/req | Kernel µs/req | Extra user | Extra kernel |
|---|---|---|---|---|
| `base` | 305 | 82 | – | – |
| `legacy` | 323 | 83 | +19 | +1 |
| `mm` | 334 | 82 | +29 | 0 |
| `otelm` | 332 | 82 | +27 | 0 |
| `tr` | 347 | 84 | +42 | +2 |

![user vs kernel time](images/cost-user-system.png)

*Figure 7. Extra CPU per request at 40%, user and kernel time (mean of the repetitions).*

#### Cost by thread group (40%, one run per variant with per-thread CPU)

| Variant | Tomcat request threads | Tomcat poller | GC + JIT + JVM | Agent / exporter threads | Total | Outside the app |
|---|---|---|---|---|---|---|
| `base` | 346 | 32 | 1 | 0 | 379 | – |
| `legacy` | 371 (**+26**) | 31 | 1 | 0 | 405 (+6.8%) | – |
| `mm` | 366 (**+20**) | 32 | 1 | 0 | 400 (+5.4%) | vmagent < 1 µs |
| `otelm` | 371 (**+26**) | 32 | 1 | 0 | 405 (+6.9%) | vmagent < 1 µs |
| `tr` | 368 (+22) | 32 | 3 | **12** (OkHttp export, batch processor) | 415 (+9.5%) | – |
| `tr+otelm` | 371 (+25) | 32 | 3 | 11 | 418 (+10.2%) | vmagent < 1 µs |

![cost by thread group](images/cost-by-thread-group.png)

*Figure 8. Extra CPU per request by thread group at 40%.*

**All the metrics cost sits in the Tomcat request threads (the hooks that record every request).** Scraping, the endpoint, aggregation and remote write cost less than 1 µs per request; only traces have an export cost (12 µs in exporter threads). The embedded Micrometer pays the same hook as the exposed one. (Per-thread runs for the 40% session of section 2 are queued, [tests.md §5](tests.md).)

#### Storage off vs on

| | `mm+otelm` (stub) | `mm+otelm-full` (VictoriaMetrics) |
|---|---|---|
| App CPU vs base, 40%, r1 / r2 | +17.5% / +15.5% | +20.7% / +17.4% |
| Remote write | 522 B/s | 521 B/s |

![storage](images/storage-off-on.png)

*Figure 9. Storage off (stub) vs on (VictoriaMetrics store), 40%.*

The full store is 2–3 pp higher in both repetitions, equal to the spread; VictoriaMetrics runs on other vCPUs. **The stub is a fair stand-in for storage; if anything it understates by about 2 pp.**

### 2.8 Agent and eBPF together (campaign 2026-10-15, 40%, mean of 2 repetitions)

This combination (agent metrics and eBPF metrics at the same time) is not a scenario of task.md; it answers the vendors' "agent plus eBPF" recommendation.

| Setup | In the app (user / kernel) | eBPF process | Collector | **E2E µs / request** | % of clean | Memory MB |
|---|---|---|---|---|---|---|
| Agent + VMAgent | 26.6 (+24 / +2) | – | 0.2 | **26.8** | 7.0% | 62 |
| eBPF + VMAgent | 23.1 (−4 / +27) | 6.8 | 0.2 | **30.1** | 7.9% | 239 |
| **Agent + eBPF + VMAgent** | 56.0 (+29 / +27) | 6.8 | 0.3 | **63.1** | **16.6%** | 294 |
| Agent + Collector (push) | 28.8 (+27 / +2) | – | 0.2 | **29.0** | 7.6% | 104 |
| eBPF + Collector (push) | 25.7 (−2 / +28) | 9.7 | 0.2 | **35.7** | 9.4% | 260 |
| **Agent + eBPF + Collector (push)** | 59.3 (+32 / +28) | 4.6 | 0.2 | **64.1** | **16.8%** | 334 |

**Both cost the sum (+17%)**: they do not share work, although they overlap on one histogram. The agent costs user time in the request threads, eBPF costs kernel time in the same threads plus its own process. Mean over 20 / 40 / 60%: agent 25–29, eBPF 31–32, both 58–60 µs per request. Latency at 40%: p50 +0.058 / +0.060 ms for both (agent or eBPF alone +0.025–0.032), p99 +0.083 / +0.091 ms. Beyla's process costs less next to the agent (4.2–5.4 µs vs 9.4–10.6 µs with OTLP push); not explained.

### 2.9 Caveats

- One application, one host (WSL2); 240 s warmup + 360 s measure; extra CPU is measured against the clean service of the same session; the collector is a `nop` sink for the traces and the metrics go to a remote-write stub, so the cost of a real trace backend or of VictoriaMetrics is not included.
- Memory: the service's RSS (the clean service's RSS includes the pre-touched heap in Java), collector memory is the cgroup of the collector process(es) minus the idle collector of the clean-service runs, Beyla's memory is its cgroup (own memory plus the kernel memory of its BPF maps).
- Where only eBPF is in a scenario, Beyla runs as an eBPF filter: no Java agent is injected (`OTEL_EBPF_JAVAAGENT_ENABLED=false`).

## 3. Go: the scenarios of task.md, side by side

*Scenarios of [task.md](../../plan/09-metrics-capturing/task.md), Go service, 40% load (15,600 req/s), end to end: service, eBPF process, collector and VMAgent. Measured: two sessions of the Go benchmark (scenarios 2, 3, 8–11, 14, 15: campaign of 2026-10-15, 4 repetitions; scenarios 4–7, 12, 13: gap campaign, 3 repetitions; scenario 8 was repeated in both as a check). Each row is extra over the clean service of its own session.*

| # | Metrics captured by | Metrics collected by | Traces captured by | Traces collected by | Measured |
|---|---|---|---|---|---|
| 1 | none | none | none | none | n=4 |
| 2 | none | none | agent | otel-collector | n=4 |
| 3 | none | none | eBPF | otel-collector | n=4 |
| 4 | agent | vmagent | none | none | n=3 |
| 5 | agent | otel-collector | none | none | n=3 |
| 6 | eBPF | otel-collector | none | none | n=3 |
| 7 | eBPF | vmagent | none | none | n=3 |
| 8 | agent | otel-collector | agent | otel-collector | n=4 |
| 9 | agent | vmagent | agent | otel-collector | n=4 |
| 10 | eBPF | otel-collector | agent | otel-collector | n=4 |
| 11 | eBPF | vmagent | agent | otel-collector | n=4 |
| 12 | agent | vmagent | eBPF | otel-collector | n=3 |
| 13 | agent | otel-collector | eBPF | otel-collector | n=3 |
| 14 | eBPF | vmagent | eBPF | otel-collector | n=4 |
| 15 | eBPF | otel-collector | eBPF | otel-collector | n=4 |

> **Disclaimer: the two collection paths are not the same API.** Through **VMAgent** (scenarios 4, 7, 9, 11, 12, 14) the source exposes a Prometheus endpoint and VMAgent **pulls** it every 30 s (text, gzip). Through the **Collector** (scenarios 5, 6, 8, 10, 13, 15) nothing is scraped: the agent inside the service process (or Beyla, in its own process) **pushes** OTLP/HTTP protobuf every 30 s, the same way it pushes traces. So VMAgent against Collector compares two paths, not two tools on the same input: the source builds a different payload (scrape text vs OTLP), the wire encoding differs (gzip vs uncompressed) and so does the protocol to the store. A like-for-like pair (the Collector scraping the same endpoint) was not measured for Go (for Java: [collectors.md §6](collectors.md)).

### 3.1 Answer first: the scenarios side by side, split by area

Clean service: 169 µs of CPU per request (91 user + 78 kernel), RSS 29 MB, latency p50 / p90 / p99 0.538 / 0.805 / 1.427 ms.

| # | Scenario | CPU µs per request, agent in the service (user / kernel) | eBPF probes in the service (user / kernel) | eBPF process | collector + VMAgent | **end to end** (% of clean) | RAM MB: service / Beyla total (own) / collector+VMAgent | latency added p50 / p99, ms | traces → collector | metrics → collector or VMAgent | → store |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | agent traces | +17.4 (+24 / -7) | – | – | +3.9 | **+21.3** (12.6%) | +11 / coll. +12 | +0.028 / +0.702 | 11.5 MB/s | 0 | 0 |
| 3 | eBPF traces | – | +46.4 (-13 / +59) | +15.9 | +3.1 | **+65.4** (38.8%) | +1 / Beyla 305 (58) / coll. +24 | +0.075 / +1.292 | 12.8 MB/s | 0 | 0 |
| 4 | agent metrics (VMAgent) | +10.3 (+15 / -4) | – | – | +0.0 | **+10.3** (6.1%) | +7 / coll. +6 | +0.017 / +0.284 | 0 | 96 B/s | 134 B/s |
| 5 | agent metrics (Collector) | +10.2 (+15 / -5) | – | – | +0.0 | **+10.2** (6.0%) | +7 / coll. +3 | +0.017 / +0.314 | 0 | 317 B/s | 273 B/s |
| 6 | eBPF metrics (Collector) | – | +46.4 (-14 / +60) | +14.0 | +0.0 | **+60.4** (35.8%) | +1 / Beyla 302 (55) / coll. +6 | +0.075 / +1.209 | 0 | 277 B/s | 212 B/s |
| 7 | eBPF metrics (VMAgent) | – | +45.8 (-14 / +60) | +11.8 | +0.0 | **+57.7** (34.2%) | +1 / Beyla 300 (54) / coll. +5 | +0.072 / +1.192 | 0 | 63 B/s | 94 B/s |
| 8 | agent metrics + traces (Collector) | +19.0 (+27 / -8) | – | – | +4.0 | **+22.9** (13.6%) | +12 / coll. +12 | +0.031 / +0.749 | 11.5 MB/s | 317 B/s | 339 B/s |
| 9 | agent metrics (VMAgent) + agent traces | +19.0 (+27 / -8) | – | – | +3.9 | **+23.0** (13.6%) | +12 / coll. +19 | +0.033 / +0.786 | 11.5 MB/s | 95 B/s | 134 B/s |
| 10 | eBPF metrics + agent traces (Collector) | ≈+17 (S2) | ≈+46 (S6); service +66.8, residual +3.0 | +14.8 | +4.0 | **+85.6** (50.8%) | +12 / Beyla 303 (56) / coll. +13 | +0.409 / +4.118 | 11.5 MB/s | 277 B/s | 263 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | ≈+17 (S2) | ≈+46 (S7); service +67.6, residual +4.3 | +12.3 | +4.0 | **+83.9** (49.8%) | +12 / Beyla 300 (54) / coll. +18 | +0.386 / +3.813 | 11.5 MB/s | 80 B/s | 116 B/s |
| 12 | agent metrics (VMAgent) + eBPF traces | ≈+10 (S4) | ≈+46 (S3); service +67.4, residual +10.8 | +17.0 | +3.2 | **+87.6** (52.0%) | +10 / Beyla 307 (60) / coll. +30 | +0.417 / +4.513 | 12.8 MB/s | 96 B/s | 139 B/s |
| 13 | agent metrics (Collector) + eBPF traces | ≈+10 (S5) | ≈+46 (S3); service +66.7, residual +10.2 | +16.8 | +3.2 | **+86.8** (51.4%) | +10 / Beyla 307 (60) / coll. +24 | +0.397 / +4.370 | 12.8 MB/s | 317 B/s | 268 B/s |
| 14 | eBPF metrics (VMAgent) + eBPF traces | – | +46.4 (-13 / +59) | +18.9 | +3.2 | **+68.4** (40.6%) | +1 / Beyla 306 (59) / coll. +29 | +0.072 / +1.221 | 12.8 MB/s | 62 B/s | 98 B/s |
| 15 | eBPF metrics + traces (Collector) | – | +47.3 (-13 / +60) | +20.9 | +3.2 | **+71.4** (42.3%) | +1 / Beyla 307 (60) / coll. +24 | +0.076 / +1.235 | 12.8 MB/s | 277 B/s | 214 B/s |

![Go areas](images/results-go-areas.png)

*Figure 10. Scenario numbers of task.md on the x axis. Top row: CPU per request by area (the clean service's CPU in grey, the agent in blue, eBPF in green: solid = probes in the service's threads (S3, S6, S7, S14, S15 have no agent), hatched = Beyla's process, the collector and VMAgent in orange), extra memory by area (solid green = Beyla's own memory, hatched green = kernel memory of its BPF maps), baseline latency with what is added on top (p50 and p99). Bottom row: the two data flows and how to read them. Where agent and eBPF are in the same service, the service segment is split into the agent part (blue, from the agent-only scenario with the same signal) and the eBPF probes part (green, from the eBPF-only scenario), scaled to the measured total; the table gives the residual. Collector and VMAgent CPU below 3 µs is drawn at a minimum height (cross hatch) with the true value beside it.*

**Data flow 1 vs data flow 2.** Flow 1 is the traces: what the traces source sends to the Collector over OTLP; traces are one record per span, so they are the bulk of the telemetry, and the Collector drops them (nop sink). Flow 2 is the metrics, in bytes per second and much smaller: the solid bar is what the metrics source sends (OTLP push to the Collector, or the Prometheus scrape by VMAgent), the hatched bar is what the Collector or VMAgent forwards to the store by remote write. The baseline produces no telemetry.


**Takeaways**

- Metrics on top of agent traces are almost free: S8 +22.9 vs S2 +21.3 µs per request (difference +1.6).
- eBPF metrics cost about the same alone (S6 +60.4) and on top of agent traces (S10 − S8 = +62.7); agent metrics alone cost S5 +10.2.
- VMAgent vs Collector as the metrics path changes the end-to-end CPU by +0.1 µs (S4 − S5): the path is not the driver, the source is.
- eBPF traces vs agent traces: S3 +65.4 vs S2 +21.3 µs per request.

### 3.2 What the agent and eBPF capture: only the agent, only eBPF, both

Same method as in section 2.2 (logical metrics of the scrapes of scenarios 4 and 7 of the 40% session; left circle = agent only, right = eBPF only, overlap = both).

![Euler diagram, Go](images/overlap-euler-go.png)

*Figure 11. Logical metrics of the agent (blue) and of eBPF (green) for the Go service: 11 + 1 + 7 = 19.*

| Region | Metrics | Series | What it is |
|---|---|---|---|
| **Agent only** (left) | 11 (58%) | 224 | Go runtime: `go_goroutine`, `go_memory_used/allocated/allocations/gc_goal`, `go_config_gogc_percent`, `go_processor_limit`; RPC sizes: `rpc_server_request_size`, `response_size`, `requests_per_rpc`, `responses_per_rpc` |
| **Both** | 1 (5%) | agent 54 / eBPF 54 | the RPC server latency histogram, under two names: agent `rpc_server_duration_milliseconds` (older semconv, ms), eBPF `rpc_server_call_duration_seconds` (newer semconv, s) |
| **eBPF only** (right) | 7 (37%) | 30 | `db_client_operation_duration_seconds` (the SQL calls, 18 series), `process_*` (CPU, memory, disk, network) |

**Attributes (label keys), same split:**

| Region | Label keys |
|---|---|
| **Agent only** | `rpc_system`, `rpc_service`, `rpc_grpc_status_code`, `go_memory_type`, `otel_scope_name` / `_version` / `_schema_url` |
| **Both** | `rpc_method` |
| **eBPF only** | `rpc_system_name`, `rpc_response_status_code`, `error_type`; `db_system_name`, `db_namespace`, `db_operation_name`, `db_response_status_code`; `server_address`, `server_port`, `service_name`, `service_namespace`, `job`, `instance`, `host_name`; `process_*`, `cpu_mode`, `disk_io_direction`, `network_io_direction` |

**Reading:** the two sources describe the same gRPC calls with **different semconv versions**, so the shared histogram has a different name, unit (ms vs s) and label names (`rpc_system` / `rpc_service` / `rpc_grpc_status_code` vs `rpc_system_name` / `rpc_response_status_code`); only `rpc_method` is identical. eBPF alone sees the SQL calls (`db_*`), the agent alone sees the Go runtime and message sizes. In the hybrid, Beyla also reports the agent's own OTLP export as `http_client_*` (+44 series).

#### Span attributes of the Go traces (agent vs eBPF)

Both give 2.00 spans per request (a gRPC server span and a SQL span); agent and eBPF name them differently (`oteldemo.ProductCatalogService/GetProduct` and `SELECT` vs `/oteldemo.ProductCatalogService/GetProduct` and `SELECT catalog.products`).

| Region | Span attribute keys |
|---|---|
| **Agent only** | `rpc.service`, `rpc.system`, `rpc.grpc.status_code`, `db.namespace`, `network.transport`, `client.port` |
| **Both** | `rpc.method`, `db.system.name`, `db.operation.name`, `db.query.text`, `server.address`, `server.port`, `client.address` |
| **eBPF only** | `rpc.system.name`, `rpc.response.status_code`, `db.collection.name`, `service.peer.name` |

The same pattern as for the metrics: eBPF follows the newer semconv names (`rpc.system.name`, `rpc.response.status_code`), the agent the older ones; the shared keys are the call identity (method, query, server). Java traces exist for the agent only (6.19 spans and 6.93 attributes per request, section 2.3).

### 3.3 Comparisons between scenarios (end-to-end CPU, µs per request)

| Question | Scenarios | Difference | sd over repetitions |
|---|---|---|---|
| Metrics on top of agent traces, one Collector | S8 − S2 | +1.6 | 0.3 (n=4) |
| Metrics on top of agent traces, VMAgent | S9 − S2 | +1.6 | 0.3 (n=4) |
| VMAgent vs Collector, agent metrics | S4 − S5 | +0.1 | 0.3 (n=3) |
| VMAgent vs Collector, eBPF metrics | S7 − S6 | -2.7 | 1.0 (n=3) |
| VMAgent vs Collector, agent metrics + agent traces | S9 − S8 | +0.0 | 0.1 (n=4) |
| VMAgent vs Collector, eBPF metrics + agent traces | S11 − S10 | -1.7 | 0.9 (n=4) |
| eBPF vs agent, metrics only (Collector) | S6 − S5 | +50.2 | 0.9 (n=3) |
| eBPF vs agent, metrics only (VMAgent) | S7 − S4 | +47.4 | 0.6 (n=3) |
| eBPF vs agent, metrics on top of agent traces (Collector) | S10 − S8 | +62.7 | 1.2 (n=4) |
| eBPF vs agent, metrics on top of agent traces (VMAgent) | S11 − S9 | +60.9 | 0.8 (n=4) |
| eBPF traces vs agent traces | S3 − S2 | +44.0 | 0.6 (n=4) |
| VMAgent vs Collector, agent metrics + eBPF traces | S12 − S13 | +0.9 | 1.2 (n=3) |
| VMAgent vs Collector, eBPF metrics + eBPF traces | S14 − S15 | -2.9 | 0.5 (n=4) |
| eBPF vs agent metrics, with eBPF traces (Collector) | S15 − S13 | -15.4 | – |
| eBPF vs agent metrics, with eBPF traces (VMAgent) | S14 − S12 | -19.2 | – |

![Noise](images/results-go-noise.png)

*Figure 12. End-to-end extra CPU per request: one group per scenario, one bar per repetition (shades of blue), black line = mean.*

### 3.4 Volumetrics: what the sources produce

| Source | spans / request | attributes / span | resource attrs | distinct span names | traces wire, B / request | **traces flow, MB/s** | metrics per 30 s | data points | point attributes | metrics wire, B per 30 s | **metrics flow, B/s** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agent | 2.00 | 6.50 | 12 | 5 | 737 | **11.5** | 12 | 23 | 56 | 9,511 | **317** |
| eBPF (Beyla) | 2.00 | 6.50 | 19 | 4 | 819 | **12.8** | 15 | 29 | 66 | 8,301 | **277** |

*Flows are absolute, at 15,600 req/s: traces = wire bytes per request × 15,600; metrics = OTLP bytes per 30 s export ÷ 30 (uncompressed, push to the Collector). With VMAgent the metrics are scraped as Prometheus text (gzip), which is smaller: S4 96 B/s, S7 63 B/s, S9 95 B/s, S11 80 B/s, S12 96 B/s, S14 62 B/s. Spans per request = spans per trace (one trace = one request). The Collector drops the traces (nop sink).*

```plantuml
@startuml
left to right direction
skinparam shadowing false
rectangle "Service" as svc
rectangle "Agent (SDK) in the service" as ag
rectangle "Beyla (eBPF)" as eb
rectangle "OTel Collector" as col
rectangle "VMAgent" as vm
database "remote-write stub" as st
svc --> ag
svc ..> eb : kernel probes
ag --> col : OTLP traces (flow 1), OTLP metrics (flow 2)
eb --> col : OTLP metrics (flow 2)
ag --> vm : Prometheus scrape (flow 2)
eb --> vm : Prometheus scrape (flow 2)
col --> st : remote write
vm --> st : remote write
@enduml
```

### 3.5 Caveats

- One application, one host (WSL2); 120 s warmup + 240 s measure; extra CPU is measured against the clean service of the same session; the collector is a `nop` sink for the traces and the metrics go to a remote-write stub, so the cost of a real trace backend or of VictoriaMetrics is not included.
- Memory: the service's RSS (the clean service's RSS includes the pre-touched heap in Java), collector memory is the cgroup of the collector process(es) minus the idle collector of the clean-service runs, Beyla's memory is its cgroup (own memory plus the kernel memory of its BPF maps).
- Where only eBPF is in a scenario, Beyla runs as an eBPF filter: no Java agent is injected (`OTEL_EBPF_JAVAAGENT_ENABLED=false`).

## 4. Java and Go in one view (40% load, end to end, extra over the clean service)
| Scenario | Java µs / request (%) | Go µs / request (%) |
|---|---|---|
| 2 agent traces | +53.9 (14.1%) | +21.3 (12.6%) |
| 3 eBPF traces | – | +65.4 (38.8%) |
| 5 agent metrics → Collector | +32.6 (8.5%) | +10.2 (6.0%) |
| 6 eBPF metrics → Collector | +38.9 (10.2%) | +60.4 (35.8%) |
| 8 agent metrics + traces, one Collector | +55.4 (14.5%) | +22.9 (13.6%) |
| 10 eBPF metrics + agent traces | +92.2 (24.1%) | +85.6 (50.8%) |
| Beyla memory (own, rest is kernel BPF maps) | 228–233 MB (50–55) | 300–307 MB (54–60) |

**eBPF is relatively much more expensive on the Go service than on the Java service** (metrics: +36% vs +10%; against the agent 5.9× vs 1.2×), because its probes in the service's own threads cost kernel time per socket event whatever the signal, and a Go request is cheap (169 µs vs 383 µs). The Java agent is the heavier one in absolute terms (32 vs 10 µs for metrics). The cost of eBPF is the probes, not the export: capture without export costs almost the same (task 06).

## 5. What this means for the architecture

| Question | Evidence |
|---|---|
| Can eBPF replace the agent for metrics? | Not for the contract: no JVM metrics, no DB pool, no error label, route cardinality (section 2.2). It gives HTTP and process metrics without a restart. Cost: Java +10% vs +8.5% for the agent but as kernel time, +230 MB of memory; Go +36% vs +6%. |
| Does eBPF + agent make sense? | The overlap is one metric, so they are complementary (agent for JVM / runtime and DB pool, eBPF for HTTP / SQL and process). The price is the sum of both (+17% on Java, section 2.7; +51% on Go for eBPF metrics with agent traces, section 3). |
| Is VMAgent needed? | For our applications no: with 200 to 280 series the Collector and VMAgent both use about 0.001 cores and the one Collector for traces and metrics is simpler. At scale yes: with 200,000 series VMAgent uses 4 to 8× less CPU and 7× less memory, loses nothing in a 5-minute store outage with its defaults (the Collector does unless its exporter timeout and retry are raised), and sends 5× fewer bytes. See [collectors.md](collectors.md). |
| Cheapest source of the semconv HTTP + JVM contract | The OTel agent (+8.5%), the same as Micrometer with a non-semconv contract. |

## 6. General caveats

- One application per language (Spring PetClinic, read-only mix; Go product-catalog), one host (WSL2); the cost numbers and their caveats are in sections 2 and 3. Sections 2.5–2.7 come from earlier campaigns with 2 repetitions (40%: 3 for the main variants) and one clean app of 381–388 µs; differences below about 3 pp (agent vs Micrometer, `tr` vs `tr+otelm`, stub vs full store) are not resolved, and in section 2.7 differences below about 5 µs are not resolved.
- The analysis period (RSS-flat rule) needed a relaxed tolerance (45 MB; 67 MB at 20% in section 2.7).
- Beyla memory is the cgroup's `memory.current`; its own part is `anon` from `memory.stat`; the kernel part is the remainder (inferred).
- eBPF is **Beyla v3.36.0**, not the newest OBI (v0.14). Native image mode and OTLP push straight into VictoriaMetrics are later steps ([tests.md §5](tests.md)).
- A `watch -n 30 progress-java.sh` of task 08 ran in the VM during the 2026-10-14 / 15 campaigns; it is the same for every variant and may inflate absolute CPU slightly, not the comparisons.
- `mm+otelm-full` is 2.6 pp above `mm+otelm` in two repetitions: within 2 sd, not explained.

Raw runs: `raw/runs/` (section 2.6), `raw/runs-pure/` (section 2.7), `raw/runs-java-all/` (section 2), `raw/runs-go*/` (section 3), `raw/overlap-attrs.json` (sections 2.2, 3.2); scripts: `scripts/build_doc09.py`, `overlap_attrs09.py`, `overlap09.py`, `overlap_go09.py`, `overlap_chart09.py`.
