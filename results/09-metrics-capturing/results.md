# Task 09 — results: metrics capturing (agent, Micrometer, eBPF)

*Step 1 of the survey: clean applications. eBPF = Beyla v3.36.0 as an eBPF filter only (no Java agent); Java agent = OTel Java agent 2.31.1; Go agent = `otelc` v1.1.0. **Cost of every scenario of task.md, side by side: section 2 (10 Java scenarios) and section 3 (15 Go scenarios), 40% load.** This document holds what those two do not: the contracts and what agent and eBPF share, Micrometer, the agent and eBPF together, series volumetrics, storage, architecture. Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Contract tables: [contracts.md](contracts.md). eBPF in the industry: [ebpf-positioning.md](ebpf-positioning.md).*

## 1. Answers

> **How the metrics are collected: by scraping (pull), in every scenario** (task.md). VMAgent and the Collector scrape the same Prometheus endpoint of the source (the agent's exporter on :9464, Beyla's on :9400) with an identical configuration: same job, path, target, interval (30 s) and timeout (10 s), checked by `scripts/check_scrape_config09.py` on every Java run. Neither the service nor Beyla pushes metrics to the Collector. The push mode is measured only in the dedicated comparison of section 2.4 (task.md item 5). Session note for Go: scenarios 4, 7, 12 come from the gap session of 2026-10-16, 2, 3, 11, 14 from the campaign of 2026-10-15 (VMAgent always scraped), 5, 6, 8, 9, 10, 13, 15 from the pull session of 2026-10-17.

| Question | Answer |
|---|---|
| **Contracts** | **The agent follows semconv, Micrometer does not, Beyla follows semconv for HTTP and process.** Agent: 21 names, 195 series, 53 KB. Micrometer: 76 names, 144 series, 20 KB, own naming. Beyla: 9 logical metrics (12 names with info), 232 series, 70 KB, no JVM metrics. Section 2.2, [contracts.md](contracts.md). |
| **What agent and eBPF share** | **Almost nothing.** Java: of 28 logical metrics, 19 only in the agent (JVM, DB pool), 8 only in eBPF (HTTP body sizes, `process_*`), **1 in both** (the HTTP latency histogram). Go: 11 agent only (Go runtime, RPC sizes), 7 eBPF only (SQL, `process_*`), 1 in both (RPC latency). They are complementary. Sections 2.2 and 3.2. |
| **Cost, Java (40%, 3 repetitions, one session)** | Agent metrics +8.4% (VMAgent) / +8.9% (Collector); eBPF metrics +10.1% / +10.0%; agent traces +14.5%; metrics on top of agent traces −1.0 µs (S8 − S2, within the spread); eBPF metrics on top of agent traces +36 µs (S10 − S8). **VMAgent against Collector, both scraping: no difference beyond the spread** (S4/S5 +32.1/+33.7, S7/S6 +38.4/+38.1, S9/S8 +53.1/+54.3, S11/S10 +92.1/+90.2 µs; sd 0.3 to 3.5). The Collector costs 0.5 µs per request against 0.2 and about 10 MB more memory. Section 2. |
| **Cost, Go (40%)** | Agent traces +21.3 µs (12.6%), eBPF traces +65.4 µs (38.8%); agent metrics +10.3 / +10.4 µs (VMAgent / Collector, 6.1 / 6.2%), eBPF metrics +57.7 / +57.5 µs; metrics with agent traces +22.2 / +22.6; VMAgent vs Collector within 0.5 µs in every pair. Section 3. |
| **Why does the volume to the store differ between VMAgent and the Collector?** | Same scrape configuration, same samples, same scrape bytes (the agent's scrape is 14% larger for the Collector, which asks for OpenMetrics, probably). The Collector sends 1.65 to 2.8× the remote-write bytes of VMAgent because VMAgent uses its own protocol with zstd (1.5× to 1.9× smaller than snappy) and the Collector adds `otel_scope_*` labels when the source's text has none (+26% on Beyla). Both verified by decoding the payloads (diagnostic D1): in the same protocol and for the agent's text the Collector is not larger. [collectors.md §6](collectors.md). |
| **Agent and eBPF in one service: CPU split** | Estimated from the single-source scenarios (agent part from the agent-only scenario with the same signal, eBPF probes part from the eBPF-only scenario): Java scenarios 10 and 11 ≈ +43 (agent) + ≈ +29 (eBPF probes), residual −1 and −5 µs; Go scenarios 10 and 11 ≈ +17 + ≈ +46, residual +3 and +4; Go scenarios 12 and 13 (agent metrics + eBPF traces) ≈ +10 + ≈ +46, residual +10 µs (a little more than the sum). The per-thread run is consistent (Java scenario 10: +63 µs in the request threads against +30 and +25 alone). Sections 2.1, 2.5, 3.1. |
| **Push against pull of the Collector (item 5)** | Hardware is the same within the noise (agent +33.7 µs pull, +35.4 push; Beyla +38.1 pull, +37.4 push; at a 5 s interval +32.3 and +33.6); push moves the cost into the source (Beyla's process +9.6 against +6.7 µs per request). Network traffic: push moves about twice the bytes of pull over the whole path (agent 727 against 407 B/s, Beyla 956 against 488) and three to five times on the source hop (OTLP uncompressed 443 to 526 B/s against a gzip scrape of 105 to 131 B/s); a 5 s interval multiplies the traffic by six, not the CPU. Section 2.4. |
| **eBPF beyond metrics, side effects** | Six roles (networking, network monitoring below the process, runtime security, service metrics, profiling, tracing) and the side effects (kernel time in the application's threads, kernel memory, privileges, kernel dependency, event loss, interference with other eBPF tools): [ebpf-positioning.md §9](ebpf-positioning.md). |
| **Micrometer** | Costs the same as the agent for metrics (+6–8%); the **embedded** Micrometer that nothing exposes costs +4 to +5%. Section 2.8. |
| **Agent and eBPF both capturing the metrics** | **Java (scenario 16): the sum**, +70.2 µs (18.2%) against 32.1 + 38.4 = 70.5; the HTTP histogram is exported twice, nothing skipped. **Go (16 to 18): more than the sum**, +82.1 / +86.6 / +92.7 µs (48 to 55%) against sums of 68.0 / 83.1 / 78.7: the agent's metrics cost +22 to +24 µs instead of +10 when Beyla's probes are attached (not explained); with 48 to 55% extra CPU the Go service queues (p95 +3.0 to +4.1 ms). Sections 2.9 and 3.5. |
| **Volumetrics** | **Independent of load**, driven by routes and labels: agent 195 series, Micrometer 144, Beyla 236 per scrape; error traffic adds series (agent +26%). Section 2.7. Spans, attributes and bytes per second: sections 2.6 and 3.4. |
| **Storage** | The remote-write stub is a fair stand-in for VictoriaMetrics (the real store is +2 pp at most). Section 2.8. |

## 2. Java: the scenarios of task.md, side by side

*Scenarios of [task.md](../../plan/09-metrics-capturing/task.md), Java service, 40% load (3,440 req/s), end to end: service, eBPF process, collector and VMAgent. Measured: one session of 2026-10-17 (scrape mode for every scenario; the push-versus-pull variants of item 5 ran in the same session), interleaved, 3 repetitions each. Each row is extra over the clean service of its own session.*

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
| 16 | agent+eBPF | vmagent | none | none | n=3 |

> **How the metrics are collected: by scraping (pull), in every scenario.** VMAgent and the Collector scrape the same Prometheus endpoint of the source (the agent's exporter on :9464, Beyla's on :9400) with an identical configuration: same job, path, target, interval (30 s) and timeout (10 s), checked by `scripts/check_scrape_config09.py`. Neither the service nor Beyla pushes metrics to the Collector (task.md); the push mode is measured only in the dedicated comparison of section 2 (item 5).

### 2.1 Answer first: the scenarios side by side, split by area

Clean service: 381 µs of CPU per request (299 user + 81 kernel), RSS 1373 MB, latency p50 / p90 / p95 0.444 / 0.596 / 0.634 ms.

| # | Scenario | CPU µs per request, agent in the service (user / kernel) | eBPF probes in the service (user / kernel) | eBPF process | collector + VMAgent | **end to end** (% of clean) | RAM MB: service / Beyla total (own) / collector+VMAgent | latency added p50 / p95, ms | traces → collector | metrics → collector or VMAgent | → store |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | agent traces | +44.1 (+42 / +2) | – | – | +11.2 | **+55.3** (14.5%) | +76 / coll. +17 | +0.031 / +0.059 | 8.4 MB/s | 0 | 0 |
| 4 | agent metrics (VMAgent) | +31.9 (+30 / +2) | – | – | +0.2 | **+32.1** (8.4%) | +66 / coll. +10 | +0.024 / +0.040 | 0 | 110 B/s | 156 B/s |
| 5 | agent metrics (Collector) | +33.2 (+32 / +1) | – | – | +0.5 | **+33.7** (8.9%) | +64 / coll. +20 | +0.029 / +0.044 | 0 | 109 B/s | 258 B/s |
| 6 | eBPF metrics (Collector) | – | +30.9 (+3 / +28) | +6.7 | +0.5 | **+38.1** (10.0%) | +8 / Beyla 228 (50) / coll. +21 | +0.035 / +0.045 | 0 | 95 B/s | 347 B/s |
| 7 | eBPF metrics (VMAgent) | – | +31.5 (+4 / +28) | +6.7 | +0.2 | **+38.4** (10.1%) | +13 / Beyla 228 (50) / coll. +10 | +0.036 / +0.042 | 0 | 95 B/s | 142 B/s |
| 8 | agent metrics + traces (Collector) | +42.6 (+41 / +2) | – | – | +11.7 | **+54.3** (14.3%) | +148 / coll. +19 | +0.029 / +0.052 | 8.4 MB/s | 116 B/s | 270 B/s |
| 9 | agent metrics (VMAgent) + agent traces | +41.8 (+40 / +2) | – | – | +11.4 | **+53.1** (14.0%) | +144 / coll. +28 | +0.028 / +0.050 | 8.4 MB/s | 117 B/s | 167 B/s |
| 10 | eBPF metrics + agent traces (Collector) | ≈+44 (S2) | ≈+31 (S6); service +71.1, residual -3.9 | +6.8 | +12.3 | **+90.2** (23.7%) | +81 / Beyla 228 (51) / coll. +18 | +0.063 / +0.090 | 8.4 MB/s | 111 B/s | 459 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | ≈+44 (S2) | ≈+31 (S7); service +73.6, residual -2.0 | +6.8 | +11.8 | **+92.1** (24.2%) | +79 / Beyla 228 (50) / coll. +28 | +0.065 / +0.095 | 8.4 MB/s | 110 B/s | 163 B/s |
| 16 | agent + eBPF metrics (VMAgent) | ≈+32 (S4) | ≈+31 (S7); service +63.0, residual -0.3 | +6.9 | +0.3 | **+70.2** (18.2%) | +55 / Beyla 229 (51) / coll. +12 | +0.063 / +0.087 | 0 | 214 B/s | 310 B/s |

![Java cpu](images/results-java-cpu.png)

*Figure 1. CPU per request. Left: absolute, axis from 0: the clean service in grey, the agent in blue, eBPF in green (solid = probes in the service's threads; S3, S6, S7, S14, S15 have no agent; hatched = Beyla's process), the OTel Collector in orange and VMAgent in purple, both solid (hatching is used only for the eBPF process; a very small value, below about 1.3% of the axis, is drawn at that minimum height with its true value beside the bar: Collector on the right, VMAgent on the left). Where agent and eBPF are in the same service, the service part is split into the agent part (from the agent-only scenario with the same signal) and the eBPF probes part (from the eBPF-only scenario), scaled to the measured total; the table gives the residual. Right: the same extra CPU in percent of the clean service's CPU per request. Under each scenario: M = metrics captured by, → = metrics collected by (coll = OTel Collector, vma = VMAgent), T = traces captured by (traces always go to the Collector); numbers as in task.md.*

![Java ram](images/results-java-ram.png)

*Figure 2. Extra memory by area: the service's RSS (blue agent, green eBPF; a negative value, which is noise, goes below zero), Beyla's own memory (solid green) and the kernel memory of its BPF maps (green hatch), the collector and VMAgent (orange). Left: absolute MB; right: percent of the clean service's RSS (the Go service has 29 MB, so the percentages there are large).*

![Java latency](images/results-java-latency.png)

*Figure 3. Latency added by the capture. Left: absolute, axis from 0: the clean service's p50 and p95 (grey) with the added part on top (blue where an agent is in the path, green for eBPF only). Right: the added part in percent of the clean service's value, p50 (light) and p95 (full colour).*

![Java traffic](images/results-java-traffic.png)

*Figure 4. Telemetry traffic, absolute. Left, data flow 1: what the traces source sends to the Collector over OTLP, MB per second (traces are one record per span, so they are the bulk of the telemetry; the Collector drops them, nop sink). Right, data flow 2: the metrics, bytes per second: solid = the scrape response (Prometheus text, gzip) that VMAgent or the Collector reads from the source (blue agent, green eBPF), pale = the same text before gzip, orange hatch = what the Collector or VMAgent forwards to the store by remote write. The scrape is the same for both tools; the remote write differs by protocol and labels ([collectors.md](collectors.md) section 6). The baseline produces no telemetry.*

**Takeaways**

- Metrics on top of agent traces are almost free: S8 +54.3 vs S2 +55.3 µs per request (difference -1.0).
- eBPF metrics cost about the same alone (S6 +38.1) and on top of agent traces (S10 − S8 = +35.9); agent metrics alone cost S5 +33.7.
- VMAgent vs Collector as the metrics path changes the end-to-end CPU by -1.6 µs (S4 − S5): the path is not the driver, the source is.

### 2.2 What the agent and eBPF capture: only the agent, only eBPF, both

Logical metric = name without `_bucket` / `_sum` / `_count` / `_total`; info and self-metrics (`target_info`, `beyla_build_info`) left out. Scrapes of the 40% sessions: Java scenario 4 (agent) vs scenario 7 (eBPF), Go scenario 4 vs scenario 7 (`raw/runs-java-all`, `raw/runs-go-gaps`); numbers: `raw/overlap-attrs.json` (`scripts/overlap_attrs09.py`). **Left circle = agent only, right circle = eBPF only, overlap = both** (circle area proportional to the number of metrics).

![Euler diagram, Java](images/overlap-euler.png)

*Figure 5. Logical metrics of the agent (blue) and of eBPF (green) for the Java service: 19 + 1 + 8 = 28.*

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
| Metrics on top of agent traces, one Collector | S8 − S2 | -1.0 | 6.9 (n=3) |
| Metrics on top of agent traces, VMAgent | S9 − S2 | -2.1 | 2.8 (n=3) |
| VMAgent vs Collector, agent metrics | S4 − S5 | -1.6 | 0.3 (n=3) |
| VMAgent vs Collector, eBPF metrics | S7 − S6 | +0.3 | 2.5 (n=3) |
| VMAgent vs Collector, agent metrics + agent traces | S9 − S8 | -1.1 | 4.8 (n=3) |
| VMAgent vs Collector, eBPF metrics + agent traces | S11 − S10 | +1.9 | 2.9 (n=3) |
| eBPF vs agent, metrics only (Collector) | S6 − S5 | +4.4 | 1.1 (n=3) |
| eBPF vs agent, metrics only (VMAgent) | S7 − S4 | +6.2 | 2.0 (n=3) |
| eBPF vs agent, metrics on top of agent traces (Collector) | S10 − S8 | +35.9 | 2.2 (n=3) |
| eBPF vs agent, metrics on top of agent traces (VMAgent) | S11 − S9 | +39.0 | 1.4 (n=3) |

![Noise](images/results-java-noise.png)

*Figure 6. End-to-end extra CPU per request: one group per scenario, one bar per repetition (shades of blue), black line = mean.*

### 2.4 Push against pull of the Collector (task.md item 5, Java, metrics only)

Same session as the scenarios above; push = the agent or Beyla pushes OTLP/HTTP to the Collector every 30 s (or every 5 s), pull = the Collector or VMAgent scrapes the source's Prometheus endpoint. Hardware from the 40% session (3 repetitions), network traffic from separate runs with counting proxies under 100 req/s (the host has no `nft` / `tcpdump`).

**Hardware at 40% load, export / scrape every 30 s (mean of 3 repetitions, extra over the clean service of the same session)**

| Source | Path | Service extra, µs / request | Beyla process | Collector / VMAgent | **End to end, µs / request** | Extra memory: service / Collector or VMAgent, MB | Remote write, B/s |
|---|---|---|---|---|---|---|---|
| Agent | VMAgent, pull | 31.9 | 0.0 | 0.24 | **32.1** | 66 / 10 | 156 |
| Agent | Collector, pull | 33.2 | 0.0 | 0.49 | **33.7** | 64 / 20 | 258 |
| Agent | Collector, push | 35.2 | 0.0 | 0.17 | **35.4** | 67 / 18 | 283 |
| Beyla (eBPF) | VMAgent, pull | 31.5 | 6.7 | 0.23 | **38.4** | 13 / 10 | 142 |
| Beyla (eBPF) | Collector, pull | 30.9 | 6.7 | 0.48 | **38.1** | 8 / 21 | 347 |
| Beyla (eBPF) | Collector, push | 27.5 | 9.6 | 0.22 | **37.4** | 0 / 22 | 374 |

**The same with a 5 s interval (the per-export costs are six times as frequent)**

| Source | Path | Service extra, µs / request | Beyla process | Collector / VMAgent | **End to end, µs / request** | Extra memory: service / Collector or VMAgent, MB | Remote write, B/s |
|---|---|---|---|---|---|---|---|
| Agent, 5 s interval | VMAgent, pull | 33.8 | 0.0 | 0.39 | **34.2** | 69 / 11 | 937 |
| Agent, 5 s interval | Collector, pull | 31.7 | 0.0 | 0.59 | **32.3** | 65 / 26 | 1,504 |
| Agent, 5 s interval | Collector, push | 33.4 | 0.0 | 0.30 | **33.6** | 81 / 24 | 1,662 |

**Network traffic, service under 100 req/s, bytes per second on the wire (HTTP headers and bodies as sent, counting proxies; TCP / IP headers not counted; one run per setup, 180 s window)**

| Setup | Source → tool: scrape response | scrape request | OTLP push | Tool → store: remote write | **Total** | per 30 s interval |
|---|---|---|---|---|---|---|
| Agent, VMAgent pull | 115 | 6 | 0 | 179 | **300** | 9.0 KB |
| Agent, Collector pull | 131 | 12 | 0 | 264 | **407** | 12.2 KB |
| Agent, Collector push | 0 | 0 | 443 | 285 | **727** | 21.8 KB |
| Beyla, VMAgent pull | 105 | 6 | 0 | 167 | **278** | 8.3 KB |
| Beyla, Collector pull | 105 | 12 | 0 | 371 | **488** | 14.6 KB |
| Beyla, Collector push | 0 | 0 | 526 | 431 | **956** | 28.7 KB |
| Agent, VMAgent pull, 5 s | 691 | 39 | 0 | 1,068 | **1,798** | 9.0 KB |
| Agent, Collector pull, 5 s | 774 | 72 | 0 | 1,570 | **2,415** | 12.1 KB |
| Agent, Collector push, 5 s | 0 | 0 | 2,692 | 1,751 | **4,443** | 22.2 KB |

![Push against pull](images/results-java-pushpull.png)

*Figure 7. Left: end-to-end extra CPU per request, VMAgent pull, Collector pull and Collector push, for the agent and for Beyla at 30 s and for the agent at 5 s (40% load, 3 repetitions). Right: bytes per second on the wire over all hops (service under 100 req/s, counting proxies).*

**Reading the comparison**

1. **Hardware: push and pull cost the same within the noise.** End to end the agent costs +33.7 µs with the Collector scraping and +35.4 with the agent pushing (sd 2.1 to 2.4); at 5 s +32.3 and +33.6. The cost moves between the processes: with push Beyla's own process uses +9.6 µs per request instead of +6.7 (it builds and sends the OTLP) while the service part falls from +30.9 to +27.5; the Collector itself costs 0.2 µs with push and 0.5 with scrape, VMAgent 0.2. Memory is the same (the agent's heap grows by 64 to 67 MB either way), the Collector holds 18 to 22 MB.
2. **Network: push moves about twice the bytes of pull on the whole path, and three to five times on the hop from the source.** On the source hop the agent's OTLP push is 443 B/s (uncompressed protobuf, the exporter's default) against 131 B/s for the Collector's gzip scrape and 115 for VMAgent's; for Beyla 526 against 105. The remote write after the Collector is larger with push too (285 against 264, 431 against 371 B/s), because the OTLP path carries resource and scope information. Over all hops the Collector moves 727 B/s with push and 407 with pull (agent), 956 and 488 (Beyla); VMAgent moves 300 and 278. The OTLP exporters could compress (gzip); that was not tested.
3. **The interval multiplies the traffic, not the CPU.** At 5 s the same setups move six times as many bytes (VMAgent 1,798, Collector pull 2,415, Collector push 4,443 B/s) and still cost the same CPU per request within the noise: the per-export work is far below the cost of the requests.
4. **The scrape is not byte-identical for the agent.** The Collector receives 131 B/s and sends 12 B/s of requests, VMAgent 115 and 6, from the same endpoint; for Beyla both receive 105. The Collector's scrape request is larger (about 360 bytes against 180 per scrape), consistent with a longer `Accept` header: the Collector prefers the OpenMetrics format, which the agent's exporter serves (a little larger), while Beyla serves Prometheus text only. This was not verified by capturing the headers.
5. **What the counters do not include:** TCP / IP headers (one long-lived connection each for the scrape and the push, so they are small) and the connection setup of the remote write: the Python stub is HTTP/1.0 and closes the connection after each request, so the remote write opens 8 to 98 connections per 180 s; a real store keeps them alive.

### 2.5 Where the CPU goes: threads of the service (Java 40%, one run per scenario with per-thread CPU)

CPU µs per request by thread group in one run per scenario (`raw/parts-q1`), difference to the clean service (scenario 1) in brackets. Request threads = Tomcat worker threads, where the application code, the agent's hooks and the eBPF probes' kernel time are charged; agent threads = threads that exist only with an agent (OkHttp export, batch span processor).

| Scenario | Request threads | Tomcat poller | GC + JIT + JVM | Agent / exporter threads | Total | vs clean |
|---|---|---|---|---|---|---|
| 1 clean | 342 | 32 | 1 | 0 | 376 | – |
| 2 agent traces | 373 (**+30**) | 32 | 3 | **13** | 421 | +12.1% |
| 6 eBPF metrics (Collector) | 367 (**+25**) | 33 | 1 | 0 | 401 | +6.7% |
| 8 agent metrics + traces (Collector) | 376 (**+34**) | 32 | 3 | **14** | 425 | +13.1% |
| 10 eBPF metrics + agent traces | 406 (**+63**) | 32 | 2 | **15** | 455 | +21.2% |

![Q1](images/results-java-threads.png)

*Figure 8. Extra CPU per request by thread group, one run per scenario.*

- **The application's own work does not change:** the clean service spends 342 µs per request in the request threads, and the increase in every scenario is in the same threads (agent hooks, eBPF kernel time) plus, for traces, the exporter threads. The assumption of the area charts (the clean service's CPU is constant) holds.
- **Agent traces:** +30 µs in the request threads (the hooks) and +13 µs in exporter threads (`okhttp-dispatch` 5, `OkHttp` 5, `BatchSpanProcessor` 3).
- **eBPF has no threads of its own in the service:** scenario 6 adds +25 µs, all in the Tomcat request threads (kernel time of the probes); Beyla's own process is outside the service (results above).
- **Metrics on top of agent traces:** +4 µs in the request threads (scenario 8 vs 2); the exporter threads do not grow (14 vs 13).
- **eBPF on top of agent traces (scenario 10):** +63 µs in the request threads against +30 (agent traces alone) and +25 (eBPF metrics alone): close to additive (+55), the +8 is within the spread of one run (the 40% session of 3 repetitions gives a residual of −1 µs).

### 2.6 Volumetrics: what the sources produce

| Source | spans / request | attributes / span | resource attrs | distinct span names | traces wire, B / request | **traces flow, MB/s** | metrics per 30 s | data points | point attributes | OTLP push of the source, B per 30 s | **OTLP push of the source, B/s (for comparison; the scenarios scrape)** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agent | 6.19 | 6.93 | 19 | 41 | 2,454 | **8.4** | 24 | 57 | 108 | 13,760 | **459** |
| eBPF (Beyla) | – | – | – | – | – | – | 16 | 40 | 153 | 14,140 | **471** |

*Flows are absolute, at 3,440 req/s: traces = wire bytes per request × 3,440; metrics in the scenarios are scraped (Prometheus text, gzip, same for VMAgent and the Collector): S4 110 B/s, S7 95 B/s, S9 117 B/s, S11 110 B/s, S16 214 B/s. Spans per request = spans per trace (one trace = one request). The Collector drops the traces (nop sink).*

**Why the metrics traffic differs when traces are on.** Two effects, both visible in the scrape and in the remote write. (1) The agent: with traces on, its span exporter and processor publish four more series (`otlp_exporter_exported_total`, `otlp_exporter_seen_total`, `processedSpans_total`, `queueSize`): the scrape grows from 195 to 199 series and the remote write from 156 to 167 B/s (VMAgent, S4 to S9) and from 258 to 270 B/s (Collector, S5 to S8). (2) Beyla: it sees the agent's own OTLP trace export to the Collector as outgoing HTTP calls and reports them as `http_client_request_duration_seconds`, `http_client_request_body_size_bytes` and `http_client_response_body_size_bytes` histograms: 57 more series (236 to 293), and the remote write grows from 142 to 163 B/s (VMAgent, S7 to S11) and from 347 to 459 B/s (Collector, S6 to S10). The Collector sends about five times as many bytes per added series as VMAgent (59 against 11 B), because it adds scope labels to Beyla's text and does not have zstd. The four extra agent series cost about 80 bytes each in the remote write (long scope names in their labels); that was not examined further.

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

### 2.7 Series per scrape

Series (sample lines) in one scrape after the load, and remote write via VMAgent from the 40% runs ([raw/cost/volumetrics.md](raw/cost/volumetrics.md)).

| Source | Series | Scrape | Remote write via VMAgent | With 404 / 500 traffic |
|---|---|---|---|---|
| Micrometer | 144 | 20 KB | 185 B/s | 153 series, 21 KB |
| Agent | 195 | 53 KB | 156 B/s | 246 series, 69 KB |
| Beyla (eBPF) | 236 | 70 KB | 142 B/s | – |
| Agent + Beyla | 475 | – | 310 B/s | – |
| Micrometer + agent (bridge) | 510 | 112 KB | 522 B/s | – |

![volumetrics](images/volumetrics.png)

*Figure 9. Series and scrape size of one scrape per source, with and without error traffic (404 / 500).*

- **Volume follows the label values (routes, status codes), not the request rate**: the same numbers at 20, 40 and 60%.
- 44% of the agent's series are the HTTP histogram (85 of 195: routes × 15 buckets).
- Beyla puts the **raw path** into `http_route` for an unmatched URL (seen: `/does-not-exist`): every distinct unmatched path would add series.
- With the agent present, Beyla also reports the agent's own Prometheus endpoint (`:9464`, scraped by VMAgent) as an HTTP server: +44 series (Go: 88 → 132).
- The pipeline is negligible: VMAgent 0.09 s of CPU per 100 s, the VictoriaMetrics cluster 0.35 s, the null stub 0.02 s.

### 2.8 In-process sources: Micrometer, agent, traces (campaign 2026-10-14)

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

*Figure 10. Extra app CPU per request over the clean app, three load levels (bars = means, dots = single repetitions).*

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

*Figure 11. Extra CPU per request at 40%, user and kernel time (mean of the repetitions).*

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

*Figure 12. Extra CPU per request by thread group at 40%.*

**All the metrics cost sits in the Tomcat request threads (the hooks that record every request).** Scraping, the endpoint, aggregation and remote write cost less than 1 µs per request; only traces have an export cost (12 µs in exporter threads). The embedded Micrometer pays the same hook as the exposed one. (Per-thread runs for the 40% session of section 2 are queued, [tests.md §5](tests.md).)

#### Storage off vs on

| | `mm+otelm` (stub) | `mm+otelm-full` (VictoriaMetrics) |
|---|---|---|
| App CPU vs base, 40%, r1 / r2 | +17.5% / +15.5% | +20.7% / +17.4% |
| Remote write | 522 B/s | 521 B/s |

![storage](images/storage-off-on.png)

*Figure 13. Storage off (stub) vs on (VictoriaMetrics store), 40%.*

The full store is 2–3 pp higher in both repetitions, equal to the spread; VictoriaMetrics runs on other vCPUs. **The stub is a fair stand-in for storage; if anything it understates by about 2 pp.**

### 2.9 Agent and eBPF both capture the metrics (scenario 16, scrape, 40%, 3 repetitions)

Task.md scenario 16: the agent exports its metrics on `:9464` and Beyla (eBPF filter only) on `:9400`, one VMAgent scrapes both, no traces. Session 2026-10-17 (E1, plan A), clean service of the same session; the single-source costs are from the scrape session above (cross-session differences below about 3 pp are not resolved).

| Setup | In the service (user / kernel) | Beyla process | VMAgent | **E2E µs / request** | % of clean | Memory MB: service / Beyla (anon) / VMAgent | p50 / p95 added, ms | Series scraped: agent / eBPF | Remote write |
|---|---|---|---|---|---|---|---|---|---|
| **16 agent + eBPF metrics** | +63.0 (+36 / +27) | +6.9 | +0.3 | **+70.2 ± 5.6** | 18.2% | +55 / 229 (51) / +12 | +0.063 / +0.087 | 195 / 280 | 310 B/s |
| 4 agent alone / 7 eBPF alone, summed | 31.9 + 31.5 | 6.7 | 0.2 + 0.2 | 32.1 + 38.4 = **70.5** | | 66 + 12 + 228 | | 195 / 232 | 156 + 142 = 298 B/s |

![Agent and eBPF both capture the metrics](images/results-both-sum.png)

*Figure 14. Agent and eBPF both capturing the metrics, 40% load, 3 repetitions. Left: end-to-end extra CPU measured (right bar, split by area) against the sum of the single-source scenarios (grey; Java 16 = S4 + S7, Go 16 = S4 + S7, Go 17 = S10 + (S8 − S2), Go 18 = S14 + S4); the difference is written on top, red when it exceeds the cross-session noise of about 8 µs. Right: latency added, p50 and p95, over the clean service of the same session.*

**On Java the two cost the sum** (70.2 against 70.5 µs, sd 5.6 over three runs): they do not share work and do not interact. The agent's part is user time in the request threads, eBPF's part is kernel time plus its own process. Nothing is skipped: the HTTP request-duration histogram is exported by both (the one overlap), so the store receives it twice. The scrape and the remote write are also about the sum (475 series, 310 B/s). The older push campaign (below) gave the same: 63.1 against 56.9 µs.

#### Earlier campaign (2026-10-15, the Collector fed by OTLP push, mean of 2 repetitions)

*Historical campaign with the Collector fed by OTLP push ("Collector (push)" in the table); the scrape-mode scenarios with one source at a time are in sections 2.1 and 2.4.*

This combination (agent metrics and eBPF metrics at the same time) is not a scenario of task.md; it answers the vendors' "agent plus eBPF" recommendation.

| Setup | In the app (user / kernel) | eBPF process | Collector | **E2E µs / request** | % of clean | Memory MB |
|---|---|---|---|---|---|---|
| Agent + VMAgent | 26.6 (+24 / +2) | – | 0.2 | **26.8** | 7.0% | 62 |
| eBPF + VMAgent | 23.1 (−4 / +27) | 6.8 | 0.2 | **30.1** | 7.9% | 239 |
| **Agent + eBPF + VMAgent** | 56.0 (+29 / +27) | 6.8 | 0.3 | **63.1** | **16.6%** | 294 |
| Agent + Collector (push) | 28.8 (+27 / +2) | – | 0.2 | **29.0** | 7.6% | 104 |
| eBPF + Collector (push) | 25.7 (−2 / +28) | 9.7 | 0.2 | **35.7** | 9.4% | 260 |
| **Agent + eBPF + Collector (push)** | 59.3 (+32 / +28) | 4.6 | 0.2 | **64.1** | **16.8%** | 334 |

**Both cost the sum (+17%)**: they do not share work, although they overlap on one histogram. The agent costs user time in the request threads, eBPF costs kernel time in the same threads plus its own process. Mean over 20 / 40 / 60%: agent 25–29, eBPF 31–32, both 58–60 µs per request. Latency at 40%: p50 +0.058 / +0.060 ms for both (agent or eBPF alone +0.025–0.032); that campaign was analysed for the p99 only, the p95 of both capturing is in the scrape session above (+0.087 ms). Beyla's process costs less next to the agent (4.2–5.4 µs vs 9.4–10.6 µs with OTLP push); not explained.

### 2.10 Caveats

- One application, one host (WSL2); 240 s warmup + 360 s measure; extra CPU is measured against the clean service of the same session; the collector is a `nop` sink for the traces and the metrics go to a remote-write stub, so the cost of a real trace backend or of VictoriaMetrics is not included.
- Memory: the service's RSS (the clean service's RSS includes the pre-touched heap in Java), collector memory is the cgroup of the collector process(es) minus the idle collector of the clean-service runs, Beyla's memory is its cgroup (own memory plus the kernel memory of its BPF maps).
- Where only eBPF is in a scenario, Beyla runs as an eBPF filter: no Java agent is injected (`OTEL_EBPF_JAVAAGENT_ENABLED=false`).

## 3. Go: the scenarios of task.md, side by side

*Scenarios of [task.md](../../plan/09-metrics-capturing/task.md), Go service, 40% load (15,600 req/s), end to end: service, eBPF process, collector and VMAgent. Measured: three sessions of the Go benchmark (scenarios 2, 3, 11, 14: campaign of 2026-10-15, 4 repetitions; scenarios 4, 7, 12: gap session of 2026-10-16, 3 repetitions; scenarios 5, 6, 8, 9, 10, 13, 15: pull session of 2026-10-17, 3 repetitions). Each row is extra over the clean service of its own session.*

| # | Metrics captured by | Metrics collected by | Traces captured by | Traces collected by | Measured |
|---|---|---|---|---|---|
| 1 | none | none | none | none | n=4 |
| 2 | none | none | agent | otel-collector | n=4 |
| 3 | none | none | eBPF | otel-collector | n=4 |
| 4 | agent | vmagent | none | none | n=3 |
| 5 | agent | otel-collector | none | none | n=3 |
| 6 | eBPF | otel-collector | none | none | n=3 |
| 7 | eBPF | vmagent | none | none | n=3 |
| 8 | agent | otel-collector | agent | otel-collector | n=3 |
| 9 | agent | vmagent | agent | otel-collector | n=3 |
| 10 | eBPF | otel-collector | agent | otel-collector | n=3 |
| 11 | eBPF | vmagent | agent | otel-collector | n=4 |
| 12 | agent | vmagent | eBPF | otel-collector | n=3 |
| 13 | agent | otel-collector | eBPF | otel-collector | n=3 |
| 14 | eBPF | vmagent | eBPF | otel-collector | n=4 |
| 15 | eBPF | otel-collector | eBPF | otel-collector | n=3 |
| 16 | agent+eBPF | vmagent | none | none | n=3 |
| 17 | agent+eBPF | vmagent | agent | otel-collector | n=3 |
| 18 | agent+eBPF | vmagent | eBPF | otel-collector | n=3 |

> **How the metrics are collected: by scraping (pull), in every scenario.** VMAgent and the Collector scrape the same Prometheus endpoint of the source (the agent's exporter on :9464, Beyla's on :9400) with an identical configuration: same job, path, target, interval (30 s) and timeout (10 s). Neither the service nor Beyla pushes metrics to the Collector (task.md). Scenarios 4, 7, 12 (VMAgent) come from the gap session and 2, 3, 11, 14 from the 2026-10-15 campaign (VMAgent always scraped); 5, 6, 8, 9, 10, 13, 15 are the pull session of 2026-10-17 (3 repetitions, with its own clean service).

### 3.1 Answer first: the scenarios side by side, split by area

Clean service: 169 µs of CPU per request (91 user + 78 kernel), RSS 29 MB, latency p50 / p90 / p95 0.538 / 0.805 / 0.956 ms.

| # | Scenario | CPU µs per request, agent in the service (user / kernel) | eBPF probes in the service (user / kernel) | eBPF process | collector + VMAgent | **end to end** (% of clean) | RAM MB: service / Beyla total (own) / collector+VMAgent | latency added p50 / p95, ms | traces → collector | metrics → collector or VMAgent | → store |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | agent traces | +17.4 (+24 / -7) | – | – | +3.9 | **+21.3** (12.6%) | +11 / coll. +12 | +0.028 / +0.412 | 11.5 MB/s | 0 | 0 |
| 3 | eBPF traces | – | +46.4 (-13 / +59) | +15.9 | +3.1 | **+65.4** (38.8%) | +1 / Beyla 305 (58) / coll. +24 | +0.075 / +0.739 | 12.8 MB/s | 0 | 0 |
| 4 | agent metrics (VMAgent) | +10.3 (+15 / -4) | – | – | +0.0 | **+10.3** (6.1%) | +7 / coll. +6 | +0.017 / +0.175 | 0 | 96 B/s | 134 B/s |
| 5 | agent metrics (Collector) | +10.3 (+15 / -5) | – | – | +0.1 | **+10.4** (6.2%) | +7 / coll. +5 | +0.015 / +0.174 | 0 | 95 B/s | 294 B/s |
| 6 | eBPF metrics (Collector) | – | +45.6 (-13 / +59) | +11.8 | +0.1 | **+57.5** (34.1%) | +1 / Beyla 300 (53) / coll. +4 | +0.077 / +0.725 | 0 | 63 B/s | 156 B/s |
| 7 | eBPF metrics (VMAgent) | – | +45.8 (-14 / +60) | +11.8 | +0.0 | **+57.7** (34.2%) | +1 / Beyla 300 (54) / coll. +5 | +0.072 / +0.692 | 0 | 63 B/s | 94 B/s |
| 8 | agent metrics + traces (Collector) | +18.7 (+26 / -8) | – | – | +3.9 | **+22.6** (13.4%) | +12 / coll. +15 | +0.030 / +0.446 | 11.5 MB/s | 95 B/s | 286 B/s |
| 9 | agent metrics (VMAgent) + agent traces | +18.4 (+26 / -8) | – | – | +3.9 | **+22.2** (13.2%) | +12 / coll. +24 | +0.030 / +0.437 | 11.5 MB/s | 95 B/s | 134 B/s |
| 10 | eBPF metrics + agent traces (Collector) | ≈+17 (S2) | ≈+46 (S6); service +65.5, residual +2.5 | +12.3 | +4.0 | **+81.8** (48.5%) | +12 / Beyla 301 (54) / coll. +15 | +0.440 / +2.784 | 11.5 MB/s | 80 B/s | 243 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | ≈+17 (S2) | ≈+46 (S7); service +67.6, residual +4.3 | +12.3 | +4.0 | **+83.9** (49.8%) | +12 / Beyla 300 (54) / coll. +18 | +0.386 / +2.514 | 11.5 MB/s | 80 B/s | 116 B/s |
| 12 | agent metrics (VMAgent) + eBPF traces | ≈+10 (S4) | ≈+46 (S3); service +67.4, residual +10.8 | +17.0 | +3.2 | **+87.6** (52.0%) | +10 / Beyla 307 (60) / coll. +30 | +0.417 / +2.665 | 12.8 MB/s | 96 B/s | 139 B/s |
| 13 | agent metrics (Collector) + eBPF traces | ≈+10 (S5) | ≈+46 (S3); service +67.1, residual +10.4 | +16.8 | +3.3 | **+87.1** (51.7%) | +9 / Beyla 306 (59) / coll. +25 | +0.378 / +2.426 | 12.8 MB/s | 96 B/s | 297 B/s |
| 14 | eBPF metrics (VMAgent) + eBPF traces | – | +46.4 (-13 / +59) | +18.9 | +3.2 | **+68.4** (40.6%) | +1 / Beyla 306 (59) / coll. +29 | +0.072 / +0.713 | 12.8 MB/s | 62 B/s | 98 B/s |
| 15 | eBPF metrics + traces (Collector) | – | +46.6 (-13 / +60) | +18.7 | +3.2 | **+68.5** (40.6%) | +1 / Beyla 306 (59) / coll. +25 | +0.079 / +0.739 | 12.8 MB/s | 62 B/s | 156 B/s |
| 16 | agent + eBPF metrics (VMAgent) | ≈+10 (S4) | ≈+46 (S7); service +69.6, residual +13.5 | +12.5 | +0.0 | **+82.1** (48.3%) | +11 / Beyla 302 (55) / coll. +7 | +0.577 / +3.254 | 0 | 173 B/s | 251 B/s |
| 17 | agent + eBPF metrics (VMAgent) + agent traces | ≈+19 (S8) | ≈+46 (S7); service +70.0, residual +5.5 | +12.6 | +4.0 | **+86.6** (51.0%) | +15 / Beyla 301 (55) / coll. +19 | +0.756 / +4.130 | 11.5 MB/s | 186 B/s | 265 B/s |
| 18 | agent + eBPF metrics (VMAgent) + eBPF traces | ≈+10 (S4) | ≈+46 (S14); service +69.5, residual +12.8 | +19.9 | +3.2 | **+92.7** (54.6%) | +10 / Beyla 307 (60) / coll. +30 | +0.541 / +3.034 | 12.8 MB/s | 173 B/s | 258 B/s |

![Go cpu](images/results-go-cpu.png)

*Figure 15. CPU per request. Left: absolute, axis from 0: the clean service in grey, the agent in blue, eBPF in green (solid = probes in the service's threads; S3, S6, S7, S14, S15 have no agent; hatched = Beyla's process), the OTel Collector in orange and VMAgent in purple, both solid (hatching is used only for the eBPF process; a very small value, below about 1.3% of the axis, is drawn at that minimum height with its true value beside the bar: Collector on the right, VMAgent on the left). Where agent and eBPF are in the same service, the service part is split into the agent part (from the agent-only scenario with the same signal) and the eBPF probes part (from the eBPF-only scenario), scaled to the measured total; the table gives the residual. Right: the same extra CPU in percent of the clean service's CPU per request. Under each scenario: M = metrics captured by, → = metrics collected by (coll = OTel Collector, vma = VMAgent), T = traces captured by (traces always go to the Collector); numbers as in task.md.*

![Go ram](images/results-go-ram.png)

*Figure 16. Extra memory by area: the service's RSS (blue agent, green eBPF; a negative value, which is noise, goes below zero), Beyla's own memory (solid green) and the kernel memory of its BPF maps (green hatch), the collector and VMAgent (orange). Left: absolute MB; right: percent of the clean service's RSS (the Go service has 29 MB, so the percentages there are large).*

![Go latency](images/results-go-latency.png)

*Figure 17. Latency added by the capture. Left: absolute, axis from 0: the clean service's p50 and p95 (grey) with the added part on top (blue where an agent is in the path, green for eBPF only). Right: the added part in percent of the clean service's value, p50 (light) and p95 (full colour).*

![Go traffic](images/results-go-traffic.png)

*Figure 18. Telemetry traffic, absolute. Left, data flow 1: what the traces source sends to the Collector over OTLP, MB per second (traces are one record per span, so they are the bulk of the telemetry; the Collector drops them, nop sink). Right, data flow 2: the metrics, bytes per second: solid = the scrape response (Prometheus text, gzip) that VMAgent or the Collector reads from the source (blue agent, green eBPF), pale = the same text before gzip, orange hatch = what the Collector or VMAgent forwards to the store by remote write. The scrape is the same for both tools; the remote write differs by protocol and labels ([collectors.md](collectors.md) section 6). The baseline produces no telemetry.*

**Takeaways**

- Metrics on top of agent traces are almost free: S8 +22.6 vs S2 +21.3 µs per request (difference +1.3).
- eBPF metrics cost about the same alone (S6 +57.5) and on top of agent traces (S10 − S8 = +59.2); agent metrics alone cost S5 +10.4.
- VMAgent vs Collector as the metrics path changes the end-to-end CPU by -0.1 µs (S4 − S5): the path is not the driver, the source is.
- eBPF traces vs agent traces: S3 +65.4 vs S2 +21.3 µs per request.

### 3.2 What the agent and eBPF capture: only the agent, only eBPF, both

Same method as in section 2.2 (logical metrics of the scrapes of scenarios 4 and 7 of the 40% session; left circle = agent only, right = eBPF only, overlap = both).

![Euler diagram, Go](images/overlap-euler-go.png)

*Figure 19. Logical metrics of the agent (blue) and of eBPF (green) for the Go service: 11 + 1 + 7 = 19.*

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

The same pattern as for the metrics: eBPF follows the newer semconv names (`rpc.system.name`, `rpc.response.status_code`), the agent the older ones; the shared keys are the call identity (method, query, server). Java traces exist for the agent only (6.19 spans and 6.93 attributes per request, section 2.6).

### 3.3 Comparisons between scenarios (end-to-end CPU, µs per request)

| Question | Scenarios | Difference | sd over repetitions |
|---|---|---|---|
| Metrics on top of agent traces, one Collector | S8 − S2 | +1.3 | – |
| Metrics on top of agent traces, VMAgent | S9 − S2 | +0.9 | – |
| VMAgent vs Collector, agent metrics | S4 − S5 | -0.1 | – |
| VMAgent vs Collector, eBPF metrics | S7 − S6 | +0.2 | – |
| VMAgent vs Collector, agent metrics + agent traces | S9 − S8 | -0.4 | 0.2 (n=3) |
| VMAgent vs Collector, eBPF metrics + agent traces | S11 − S10 | +2.1 | – |
| eBPF vs agent, metrics only (Collector) | S6 − S5 | +47.1 | 0.9 (n=3) |
| eBPF vs agent, metrics only (VMAgent) | S7 − S4 | +47.4 | 0.6 (n=3) |
| eBPF vs agent, metrics on top of agent traces (Collector) | S10 − S8 | +59.2 | 0.7 (n=3) |
| eBPF vs agent, metrics on top of agent traces (VMAgent) | S11 − S9 | +61.7 | – |
| eBPF traces vs agent traces | S3 − S2 | +44.0 | 0.6 (n=4) |
| VMAgent vs Collector, agent metrics + eBPF traces | S12 − S13 | +0.5 | – |
| VMAgent vs Collector, eBPF metrics + eBPF traces | S14 − S15 | -0.0 | – |
| eBPF vs agent metrics, with eBPF traces (Collector) | S15 − S13 | -18.7 | 0.9 (n=3) |
| eBPF vs agent metrics, with eBPF traces (VMAgent) | S14 − S12 | -19.2 | – |

![Noise](images/results-go-noise.png)

*Figure 20. End-to-end extra CPU per request: one group per scenario, one bar per repetition (shades of blue), black line = mean.*

### 3.4 Volumetrics: what the sources produce

| Source | spans / request | attributes / span | resource attrs | distinct span names | traces wire, B / request | **traces flow, MB/s** | metrics per 30 s | data points | point attributes | OTLP push of the source, B per 30 s | **OTLP push of the source, B/s (for comparison; the scenarios scrape)** |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agent | 2.00 | 6.50 | 12 | 5 | 737 | **11.5** | 12 | 23 | 56 | 9,511 | **317** |
| eBPF (Beyla) | 2.00 | 6.50 | 19 | 4 | 819 | **12.8** | 15 | 29 | 66 | 8,301 | **277** |

*Flows are absolute, at 15,600 req/s: traces = wire bytes per request × 15,600; metrics in the scenarios are scraped (Prometheus text, gzip, same for VMAgent and the Collector): S4 96 B/s, S7 63 B/s, S9 95 B/s, S11 80 B/s, S12 96 B/s, S14 62 B/s, S16 173 B/s, S17 186 B/s, S18 173 B/s. Spans per request = spans per trace (one trace = one request). The Collector drops the traces (nop sink).*

**Why the metrics traffic differs when traces are on.** The same two effects as on Java. Beyla sees the agent's OTLP trace export as outgoing HTTP calls and reports it as `http_client_*` metrics: 44 more series (88 to 132) in the hybrid, and the remote write grows from 94 to 116 B/s (VMAgent, S7 to S11) and from 156 to 243 B/s (Collector, S6 to S10). With the agent alone the traces change little (S5 294 B/s, S8 286 B/s for the Collector; S4 and S9 134 B/s for VMAgent).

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

### 3.5 Agent and eBPF both capture the metrics (scenarios 16 to 18, scrape, 40%, 3 repetitions)

Task.md scenarios 16 to 18 on the Go service: the agent exports its metrics on `:9464` and Beyla on `:9400`, one VMAgent scrapes both. 16: no traces; 17: agent traces; 18: eBPF (Beyla) traces, the agent's traces off. Session 2026-10-17 (E1, plan A, interleaved with the clean service); the reference costs are the single-source scenarios of the earlier sessions (cross-session differences below about 3 pp, about 5 µs, are not resolved).

| Scenario | In the service (user / kernel) | Beyla process | Collector | **E2E µs / request** | % of clean | Reference: sum of single sources | **Difference** | Memory MB: service / Beyla (anon) / collectors | p50 / p95 added, ms | Spans / request | Remote write |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **16** agent + eBPF metrics | +69.6 (−4 / +74) | +12.5 | 0.0 | **+82.1 ± 0.8** | 48.3% | S4 10.3 + S7 57.7 = 68.0 | **+14.1** | +11 / 302 (55) / +7 | +0.58 / +3.25 | 0 | 251 B/s |
| **17** + agent traces | +70.0 (+8 / +62) | +12.6 | +4.0 | **+86.6 ± 1.6** | 51.0% | S10 81.8 + (S8 − S2 = 1.3) = 83.1 | +3.5 | +15 / 301 (55) / +19 | +0.76 / +4.13 | 2.00 | 265 B/s |
| **18** + eBPF traces | +69.5 (−4 / +74) | +19.9 | +3.2 | **+92.7 ± 0.4** | 54.6% | S14 68.4 + S4 10.3 = 78.7 | **+14.0** | +10 / 307 (60) / +30 | +0.54 / +3.03 | 2.01 | 258 B/s |

![Agent and eBPF both capture the metrics](images/results-both-sum.png)

*Figure 21. Agent and eBPF both capturing the metrics, 40% load, 3 repetitions. Left: end-to-end extra CPU measured (right bar, split by area) against the sum of the single-source scenarios (grey; Java 16 = S4 + S7, Go 16 = S4 + S7, Go 17 = S10 + (S8 − S2), Go 18 = S14 + S4); the difference is written on top, red when it exceeds the cross-session noise of about 8 µs. Right: latency added, p50 and p95, over the clean service of the same session.*

**On Go the agent's metrics cost more when Beyla's probes are on the same service.** Plain sums miss by +14 µs (+21%, scenarios 16 and 18) and by +3.5 µs (17, within the noise). The agent's metrics alone cost +10.3 µs (S4); on top of eBPF traces +22.2 (S12 − S3) and on top of eBPF metrics +24.4 (S16 − S7); on top of agent traces and eBPF metrics only +4.8 (S17 − S10). The service part is the same in all three scenarios (+69.5 to +70.0), so the excess sits in the service's threads and appears whenever Beyla is attached and the agent records metrics; the cause is not isolated (cross-session reference, three repetitions, sd 0.4 to 1.6). Latency follows the CPU: with 48 to 55% extra CPU the service queues (p50 +0.5 to +0.8 ms on a clean 0.56 ms, p95 +3.0 to +4.1 ms), as in scenario 10 (+0.44 / +2.8).

**Duplicates and side effects.** The RPC histogram is exported by both (agent `rpc_server_duration_milliseconds`, Beyla `rpc_server_call_duration_seconds`, 54 series each), Beyla adds the SQL calls: nothing is skipped. In scenario 17 Beyla reports the agent's own OTLP export as `http_client_*` (+44 series), absent in 16 and 18. The remote write is 251 to 265 B/s against 228 B/s for the two single sources (134 + 94). Beyla's HTTP server series are present in all three; they probably come from the scrapes of the agent's Prometheus port (not verified).

### 3.6 Caveats

- One application, one host (WSL2); 120 s warmup + 240 s measure; extra CPU is measured against the clean service of the same session; the collector is a `nop` sink for the traces and the metrics go to a remote-write stub, so the cost of a real trace backend or of VictoriaMetrics is not included.
- Memory: the service's RSS (the clean service's RSS includes the pre-touched heap in Java), collector memory is the cgroup of the collector process(es) minus the idle collector of the clean-service runs, Beyla's memory is its cgroup (own memory plus the kernel memory of its BPF maps).
- Where only eBPF is in a scenario, Beyla runs as an eBPF filter: no Java agent is injected (`OTEL_EBPF_JAVAAGENT_ENABLED=false`).

## 4. Java and Go in one view (40% load, end to end, extra over the clean service)
| Scenario | Java µs / request (%) | Go µs / request (%) |
|---|---|---|
| 2 agent traces | +55.3 (14.5%) | +21.3 (12.6%) |
| 3 eBPF traces | – | +65.4 (38.8%) |
| 5 agent metrics → Collector (scrape) | +33.7 (8.9%) | +10.4 (6.2%) |
| 6 eBPF metrics → Collector (scrape) | +38.1 (10.0%) | +57.5 (34.1%) |
| 8 agent metrics + traces, one Collector (scrape) | +54.3 (14.3%) | +22.6 (13.4%) |
| 10 eBPF metrics + agent traces (scrape) | +90.2 (23.7%) | +81.8 (48.5%) |
| Beyla memory (own, rest is kernel BPF maps) | 228 MB (50–51) | 300–307 MB (53–60) |

**eBPF is relatively much more expensive on the Go service than on the Java service** (metrics: +34% vs +10%; against the agent 5.5× vs 1.1×), because its probes in the service's own threads cost kernel time per socket event whatever the signal, and a Go request is cheap (169 µs vs 383 µs). The Java agent is the heavier one in absolute terms (34 vs 10 µs for metrics). The cost of eBPF is the probes, not the export: capture without export costs almost the same (task 06).

## 5. What this means for the architecture

| Question | Evidence |
|---|---|
| Can eBPF replace the agent for metrics? | Not for the contract: no JVM metrics, no DB pool, no error label, route cardinality (section 2.2). It gives HTTP and process metrics without a restart. Cost: Java +10.0% vs +8.9% for the agent but as kernel time, +228 MB of memory; Go +34% vs +6%. |
| Does eBPF + agent make sense? | The overlap is one metric, so they are complementary (agent for JVM / runtime and DB pool, eBPF for HTTP / SQL and process). The price is the sum of both (+17% on Java, section 2.9; Java eBPF metrics with agent traces +23.7% against +14.5% for agent traces alone; Go +48.5% against +12.6%, section 3). |
| Is VMAgent needed? | For our applications no: both scraping the same endpoint, VMAgent and the Collector differ by less than the spread (Java within 0.3 to 1.9 µs per request, Go within 0.5; the Collector costs 0.5 against 0.2 µs and about 10 MB more memory), and one Collector for traces and metrics is simpler. At scale VMAgent wins: with 200,000 series it uses 4 to 8× less CPU and 7× less memory, loses nothing in a 5-minute store outage with its defaults (the Collector does unless its exporter timeout and retry are raised) and sends 1.5 to 2.8× fewer remote-write bytes (own protocol with zstd; the Collector also adds `otel_scope_*` labels when the source has none). See [collectors.md](collectors.md). |
| Cheapest source of the semconv HTTP + JVM contract | The OTel agent (+8.5%), the same as Micrometer with a non-semconv contract. |

## 6. General caveats

- One application per language (Spring PetClinic, read-only mix; Go product-catalog), one host (WSL2); the cost numbers and their caveats are in sections 2 and 3. Sections 2.7–2.9 come from earlier campaigns with 2 repetitions (40%: 3 for the main variants) and one clean app of 381–388 µs; differences below about 3 pp (agent vs Micrometer, `tr` vs `tr+otelm`, stub vs full store) are not resolved, and in section 2.9 differences below about 5 µs are not resolved.
- The analysis period (RSS-flat rule) needed a relaxed tolerance (45 MB; 67 MB at 20% in section 2.9).
- Beyla memory is the cgroup's `memory.current`; its own part is `anon` from `memory.stat`; the kernel part is the remainder (inferred).
- eBPF is **Beyla v3.36.0**, not the newest OBI (v0.14). Native image mode and OTLP push straight into VictoriaMetrics are later steps ([tests.md §5](tests.md)).
- A `watch -n 30 progress-java.sh` of task 08 ran in the VM during the 2026-10-14 / 15 campaigns; it is the same for every variant and may inflate absolute CPU slightly, not the comparisons.
- `mm+otelm-full` is 2.6 pp above `mm+otelm` in two repetitions: within 2 sd, not explained.

Raw runs: `raw/runs/` (section 2.8), `raw/runs-pure/` (section 2.9), `raw/runs-java-all/` (section 2), `raw/runs-go*/` (section 3), `raw/overlap-attrs.json` (sections 2.2, 3.2); scripts: `scripts/build_doc09.py`, `overlap_attrs09.py`, `overlap09.py`, `overlap_go09.py`, `overlap_chart09.py`.
