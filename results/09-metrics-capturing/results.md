---
title: "Task 09 results: metrics capturing (agent, Micrometer, eBPF)"
role: "measured results of task 09 for a Java and a Go service: the scenarios of task.md side by side (CPU, RAM, latency, traffic by area), what agent and eBPF capture (Euler circles, attribute keys), comparisons, push against pull, volumetrics, Micrometer against the agent (E4), agent and eBPF together, small request rates"
task: 09-metrics-capturing
covers: [scenario table and main diagrams, Euler circles, VMAgent vs Collector, push vs pull, per-thread CPU, volumetrics, series per scrape, Micrometer, agent + eBPF both capturing, small rates 1 to 1000 req/s, caveats]
keywords: [metrics, OTel agent, Beyla, eBPF, Micrometer, VMAgent, OTel Collector, CPU, RAM, latency p95, traffic, Java, Go, small rates]
related: [collectors.md, ebpf-positioning.md, contracts.md, tests.md, setup.md, ../../summary-metrics-and-traces.md]
---

# Task 09 — results: metrics capturing (agent, Micrometer, eBPF)

*Step 1 of the survey: clean applications. eBPF = Beyla v3.36.0 as an eBPF filter only (no Java agent); Java agent = OTel Java agent 2.31.1; Go agent = `otelc` v1.1.0. **Cost of every scenario of task.md, side by side: section 2 (10 Java scenarios) and section 3 (15 Go scenarios), 40% load.** This document holds what those two do not: the contracts and what agent and eBPF share, Micrometer, the agent and eBPF together, series volumetrics, storage, architecture. Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Contract tables: [contracts.md](contracts.md). eBPF in the industry: [ebpf-positioning.md](ebpf-positioning.md).*

## Contents

- [1. Answers](#1-answers)
- [2. Java: the scenarios of task.md, side by side](#2-java-the-scenarios-of-taskmd-side-by-side)
  - [2.1 Answer first: the scenarios side by side, split by area](#21-answer-first-the-scenarios-side-by-side-split-by-area)
  - [2.2 What the agent and eBPF capture: only the agent, only eBPF, both](#22-what-the-agent-and-ebpf-capture-only-the-agent-only-ebpf-both)
  - [2.3 Comparisons between scenarios (end-to-end CPU, µs per request)](#23-comparisons-between-scenarios-end-to-end-cpu-µs-per-request)
  - [2.4 Push against pull of the Collector (task.md item 5, Java, metrics only)](#24-push-against-pull-of-the-collector-taskmd-item-5-java-metrics-only)
  - [2.5 Where the CPU goes: threads of the service (Java 40%, one run per scenario with per-thread CPU)](#25-where-the-cpu-goes-threads-of-the-service-java-40-one-run-per-scenario-with-per-thread-cpu)
  - [2.6 Volumetrics: what the sources produce](#26-volumetrics-what-the-sources-produce)
  - [2.7 Series per scrape](#27-series-per-scrape)
  - [2.8 Micrometer against the agent (task.md item 7, E4; with the earlier Micrometer measurements)](#28-micrometer-against-the-agent-taskmd-item-7-e4-with-the-earlier-micrometer-measurements)
  - [The older session: Micrometer at 20, 40 and 60% load (2026-10-14), kept for what the new rates do not contain](#the-older-session-micrometer-at-20-40-and-60-load-2026-10-14-kept-for-what-the-new-rates-do-not-contain)
  - [2.9 Agent and eBPF both capture the metrics (scenario 16, scrape, 40%, 3 repetitions)](#29-agent-and-ebpf-both-capture-the-metrics-scenario-16-scrape-40-3-repetitions)
  - [2.10 Java: small rates, traces against metrics (task.md item 6)](#210-java-small-rates-traces-against-metrics-taskmd-item-6)
  - [2.11 Recording against serving of the agent's metrics, and the idle service (task.md item 6, E3-mini)](#211-recording-against-serving-of-the-agents-metrics-and-the-idle-service-taskmd-item-6-e3-mini)
  - [2.12 Caveats](#212-caveats)
- [3. Go: the scenarios of task.md, side by side](#3-go-the-scenarios-of-taskmd-side-by-side)
  - [3.1 Answer first: the scenarios side by side, split by area](#31-answer-first-the-scenarios-side-by-side-split-by-area)
  - [3.2 What the agent and eBPF capture: only the agent, only eBPF, both](#32-what-the-agent-and-ebpf-capture-only-the-agent-only-ebpf-both)
  - [3.3 Comparisons between scenarios (end-to-end CPU, µs per request)](#33-comparisons-between-scenarios-end-to-end-cpu-µs-per-request)
  - [3.4 Volumetrics: what the sources produce](#34-volumetrics-what-the-sources-produce)
  - [3.5 Agent and eBPF both capture the metrics (scenarios 16 to 18, scrape, 40%, 3 repetitions)](#35-agent-and-ebpf-both-capture-the-metrics-scenarios-16-to-18-scrape-40-3-repetitions)
  - [3.6 Go: small rates, traces against metrics (task.md item 6)](#36-go-small-rates-traces-against-metrics-taskmd-item-6)
  - [3.7 Caveats](#37-caveats)
- [4. Java and Go in one view (40% load, end to end, extra over the clean service)](#4-java-and-go-in-one-view-40-load-end-to-end-extra-over-the-clean-service)
- [5. What this means for the architecture](#5-what-this-means-for-the-architecture)
- [6. General caveats](#6-general-caveats)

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
| **Micrometer** | **Costs the same as the agent's metrics at every rate** (1000 req/s: 33 ± 4 against 30 ± 0.9 millicores, 7.9% against 7.0% of the clean service; 1 to 100 req/s within 0.1 to 0.7 millicores). **The overlay (agent on top of Micrometer) costs the sum** (65 against 63 millicores) **and carries both metric sets** (92 names, 365 series; the same names with two attribute sets). Recording is at least 97% of the cost under load, serving 0 to 3% (JFR 0.02%). The embedded Micrometer that nothing exposes costs +4 to +5% (older session). Agent: 20 names, Micrometer: 74, identical names: 2. Section 2.8. |
| **Recording against serving, and the idle service (task.md item 6, E3-mini, Java and Go)** | **Under load the agent's metrics cost is almost all the listening to the method calls** (instrumentation 86% Java / 89% Go of the agent's code, SDK recording 4 to 8%, serving the scraper below 3%). **Serving is a per-scrape cost visible at idle**: about 6 to 9 ms of CPU per answered scrape in the JVM, 1.1 ms in Go. The idle service: Java 0.67 millicores (+0.24 for the agent's metrics without a scraper, 1.4 millicores in all with VMAgent = 207%), Go 0.01 (the agent is free, VMAgent 0.22). Section 2.11. |
| **Small rates, Java (task.md item 6, 1 to 1000 req/s)** | **Bytes: traces dominate from 1 req/s on** (93% of the telemetry at 1 req/s, 99.9% at 100; metrics a constant 0.30 KB/s; traces 4.5 KB per request at 1 req/s, 2.4 KB at 1000; equal at about 0.07 req/s). **CPU: traces cost 1.6 to 2.6 times the metrics at every rate, not orders of magnitude**; at 1 req/s the capture costs 1.2 to 5.1 millicores (0.1 to 0.5% of a core, +60% to +250% of the idle service), mostly fixed costs (VMAgent 0.8, Beyla process 2.2); with the agent tracing, its metrics add only the scraper (+1 millicore). Section 2.10. |
| **Small rates, Go (1 to 1000 req/s)** | **Bytes: traces dominate from 1 req/s** (87% of the telemetry at 1 req/s, 99.7% at 100; metrics a constant 0.26 KB/s with the agent, 0.18 with Beyla; equal at about 0.15 req/s). **CPU: the agent is cheap, eBPF is not** (agent metrics 0.35, traces 1.06 millicores at 1 req/s; eBPF metrics 2.2, eBPF traces 1.9, mostly the Beyla process at 1.7 and the probes); traces cost 1.4 to 3 times the agent's metrics, and about the same as eBPF's metrics; agent + eBPF together cost the sum at low rates and up to 30% more at 1000 req/s. Section 3.6. |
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

Clean service: 381 µs of CPU per request (299 user + 81 kernel), RSS 1373 MB, latency p50 / p90 / p95 0.444 / 0.596 / 0.634 ms. In the RAM column a negative difference of the service's RSS or of the collectors is noise and is shown as 0.

| # | Scenario | CPU µs per request, agent in the service (user / kernel) | eBPF probes in the service (user / kernel) | eBPF process | collector + VMAgent | **end to end** (% of clean) | RAM MB: service / Beyla total (own) / collector+VMAgent | latency added p50 / p95, ms | traces → collector | metrics → collector or VMAgent | → store |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | agent traces | +44.1 (+42 / +2) | – | – | +11.2 | **+55.3** (14.5%) | 76 / coll. 17 | +0.031 / +0.059 | 8.4 MB/s | 0 | 0 |
| 4 | agent metrics (VMAgent) | +31.9 (+30 / +2) | – | – | +0.2 | **+32.1** (8.4%) | 66 / coll. 10 | +0.024 / +0.040 | 0 | 110 B/s | 156 B/s |
| 5 | agent metrics (Collector) | +33.2 (+32 / +1) | – | – | +0.5 | **+33.7** (8.9%) | 64 / coll. 20 | +0.029 / +0.044 | 0 | 109 B/s | 258 B/s |
| 6 | eBPF metrics (Collector) | – | +30.9 (+3 / +28) | +6.7 | +0.5 | **+38.1** (10.0%) | 8 / Beyla 228 (50) / coll. 21 | +0.035 / +0.045 | 0 | 95 B/s | 347 B/s |
| 7 | eBPF metrics (VMAgent) | – | +31.5 (+4 / +28) | +6.7 | +0.2 | **+38.4** (10.1%) | 13 / Beyla 228 (50) / coll. 10 | +0.036 / +0.042 | 0 | 95 B/s | 142 B/s |
| 8 | agent metrics + traces (Collector) | +42.6 (+41 / +2) | – | – | +11.7 | **+54.3** (14.3%) | 148 / coll. 19 | +0.029 / +0.052 | 8.4 MB/s | 116 B/s | 270 B/s |
| 9 | agent metrics (VMAgent) + agent traces | +41.8 (+40 / +2) | – | – | +11.4 | **+53.1** (14.0%) | 144 / coll. 28 | +0.028 / +0.050 | 8.4 MB/s | 117 B/s | 167 B/s |
| 10 | eBPF metrics + agent traces (Collector) | ≈+44 (S2) | ≈+31 (S6); service +71.1, residual -3.9 | +6.8 | +12.3 | **+90.2** (23.7%) | 81 / Beyla 228 (51) / coll. 18 | +0.063 / +0.090 | 8.4 MB/s | 111 B/s | 459 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | ≈+44 (S2) | ≈+31 (S7); service +73.6, residual -2.0 | +6.8 | +11.8 | **+92.1** (24.2%) | 79 / Beyla 228 (50) / coll. 28 | +0.065 / +0.095 | 8.4 MB/s | 110 B/s | 163 B/s |
| 16 | agent + eBPF metrics (VMAgent) | ≈+32 (S4) | ≈+31 (S7); service +63.0, residual -0.3 | +6.9 | +0.3 | **+70.2** (18.2%) | 55 / Beyla 229 (51) / coll. 12 | +0.063 / +0.087 | 0 | 214 B/s | 310 B/s |

![Java cpu](images/results-java-cpu.png)

*Figure 1. CPU per request. Left: absolute, axis from 0: the clean service in grey, the agent in blue, eBPF in green (solid = probes in the service's threads; S3, S6, S7, S14, S15 have no agent; hatched = Beyla's process), the OTel Collector in orange and VMAgent in purple, both solid (hatching is used only for the eBPF process; a very small value, below about 1.3% of the axis, is drawn at that minimum height with its true value beside the bar: Collector on the right, VMAgent on the left). Where agent and eBPF are in the same service, the service part is split into the agent part (from the agent-only scenario with the same signal) and the eBPF probes part (from the eBPF-only scenario), scaled to the measured total; the table gives the residual. Right: the same extra CPU in percent of the clean service's CPU per request. Under each scenario: M = metrics captured by, → = metrics collected by (coll = OTel Collector, vma = VMAgent), T = traces captured by (traces always go to the Collector); numbers as in task.md.*

![Java ram](images/results-java-ram.png)

*Figure 2. Extra memory by area: the service's RSS (blue agent, green eBPF; a negative difference, which is noise, is drawn as zero), Beyla's own memory (solid green) and the kernel memory of its BPF maps (green hatch), the collector and VMAgent (orange). Left: absolute MB; right: percent of the clean service's RSS (the Go service has 29 MB, so the percentages there are large).*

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

### 2.8 Micrometer against the agent (task.md item 7, E4; with the earlier Micrometer measurements)

Scenario 4 (metrics only, scraped by VMAgent every 30 s) in three forms: **S4** the agent's metrics, **M4** Micrometer instead of the agent (the Micrometer jar with the Prometheus endpoint, no agent), **MO** the overlay (the agent on top of Micrometer: `-Dotel.instrumentation.micrometer.enabled=true`, the agent's SDK records every Micrometer meter too and VMAgent scrapes the agent's endpoint). New session of 2026-10-18 and 19: the E2 protocol (180 s warm-up, 300 s window), 2 repetitions at 1, 10, 100 and 1000 req/s, one short run at 0 req/s, **the clean service and S4 measured again in the same session**, so every difference below is within one session. 1 millicore = 1 ms of CPU per second. Variants for the split: `m4n` (Micrometer, nobody scrapes it) and two JFR runs (`m4j`, `moj`).

**Extra CPU of the service and VMAgent over the clean service, millicores (spread of the two repetitions); in brackets the % of the clean service's CPU at that rate (clean: 0 req/s 0.7, 1 req/s 1.9, 10 req/s 9.4, 100 req/s 54.6, 1000 req/s 421.3 mcores)**

| Variant | 0 req/s | 1 req/s | 10 req/s | 100 req/s | 1000 req/s |
|---|---|---|---|---|---|
| S4 agent metrics | 1.4 ± 0.0 | 1.1 ± 0.0 (61%) | 1.9 ± 0.1 (21%) | 4.4 ± 0.9 (8%) | 29.6 ± 0.9 (7%) |
| M4 Micrometer | 1.1 ± 0.0 | 1.0 ± 0.1 (52%) | 2.0 ± 0.0 (21%) | 3.7 ± 0.8 (7%) | 33.2 ± 4.0 (8%) |
| MO overlay: agent bridging Micrometer | 1.6 ± 0.0 | 1.7 ± 0.3 (90%) | 3.6 ± 0.1 (38%) | 8.2 ± 0.4 (15%) | 64.8 ± 1.0 (15%) |

![Micrometer against the agent: CPU](images/results-mm-cpu.png)

*Figure 10. Extra CPU of the service and VMAgent, agent metrics (S4), Micrometer (M4) and the overlay (MO), per rate (each panel has its own y axis from 0; at 0 req/s the clean service uses 0.66 millicores, so a percentage is not shown).*

**Memory, latency and bytes**

| Variant | Extra memory (0 / 1 / 1000 req/s), MB | Added p95 at 10 / 100 / 1000 req/s, ms | Metrics on the wire, B/s (scrape + remote write) | Scrape per 30 s | Series |
|---|---|---|---|---|---|
| S4 agent metrics | 57 / 83 / 67 | +0.10 / +0.03 / +0.04 | 123 + 178 = 301 | 53.8 KB text | 195 |
| M4 Micrometer | 5 / 14 / 15 | +0.14 / +0.03 / +0.05 | 667 + 203 = 870 | 19.7 KB text | 138 |
| MO overlay: agent bridging Micrometer | 68 / 73 / 77 | +0.23 / +0.06 / +0.10 | 246 + 345 = 591 | 93.8 KB text | 365 |

![Micrometer against the agent: memory, latency, bytes](images/results-mm-other.png)

*Figure 11. Extra memory, added p95 latency and metrics bytes on the wire. Negative memory differences (noise of a few MB) are drawn as zero.*

**Captured metrics and attributes (1000 req/s scrapes of the same session; names without `_bucket`, `_sum`, `_count`; `target_info` left out)**

| Area | Agent: metrics (series) | Micrometer: metrics (series) | Identical names | Overlay: metrics (series) |
|---|---|---|---|---|
| HTTP server requests | 1 (85) | 4 (21) | 0 | 5 (128) |
| JVM memory | 4 (24) | 7 (34) | 2 | 9 (58) |
| JVM GC | 1 (14) | 7 (8) | 0 | 10 (31) |
| JVM threads | 1 (6) | 5 (10) | 0 | 6 (16) |
| JVM classes and compilation | 3 (3) | 4 (4) | 0 | 7 (7) |
| JVM CPU, process, system | 3 (3) | 10 (10) | 0 | 13 (13) |
| DB connection pool | 7 (59) | 17 (20) | 0 | 22 (78) |
| Executor, Tomcat sessions | 0 (0) | 13 (13) | 0 | 13 (13) |
| Spring Data repository | 0 (0) | 2 (9) | 0 | 2 (12) |
| Logback, disk, application start | 0 (0) | 5 (9) | 0 | 5 (9) |
| **Total** | **20 (194)** | **74 (138)** | **2** | **92 (365)** |

| Area | Agent: attributes (label keys) | Micrometer: attributes (label keys) |
|---|---|---|
| HTTP server requests | `http_request_method`, `http_response_status_code`, `http_route`, `network_protocol_version`, `url_scheme` | `error`, `exception`, `method`, `outcome`, `status`, `uri` |
| JVM memory | `jvm_memory_pool_name`, `jvm_memory_type` | `area`, `id`, `pool` |
| JVM GC | `jvm_gc_action`, `jvm_gc_name` | `action`, `cause`, `gc` |
| JVM threads | `jvm_thread_daemon`, `jvm_thread_state` | `state` |
| JVM classes and compilation | – | `compiler` |
| JVM CPU, process, system | – | `runtime`, `vendor`, `version` |
| DB connection pool | `pool_name`, `state` | `name`, `pool` |
| Executor, Tomcat sessions | – | `name` |
| Spring Data repository | – | `exception`, `method`, `repository`, `state` |
| Logback, disk, application start | – | `level`, `main_application_class`, `path` |

![Micrometer and the agent: what is captured](images/results-mm-euler.png)

*Figure 12. Metric names captured by the agent and by Micrometer. Top left: the same name (2 of 92). Bottom left: the same thing under another name (contracts.md, section 1): all 20 agent names have a counterpart among 33 of the 74 Micrometer names, 41 are only in Micrometer. Right: names per area. The overlay has all of them.*

**Recording against serving (Micrometer)**

| Method | Result |
|---|---|
| By the difference at 1000 req/s (nobody scrapes: `m4n`, scrape every 30 s: `m4`) | recording 31.5 mcores, serving 1.0 mcores = 3% of 32.5 (the spread of `m4` is ±4, so serving is not resolved from zero) |
| By the difference at 0 req/s | `m4n` -0.01, `m4` 0.31 mcores: the scrape every 30 s costs 0.32 mcores of service CPU, as much as the recording of 10 req/s |
| JFR, Micrometer (stacks of 1 ms samples) | Micrometer recording 3.2%, OTel recording 0.0%, tracing 0.0%, other agent code 0.0%, **serving 0.02%** of the CPU samples (the rest is the application) |
| JFR, overlay (stacks of 1 ms samples) | Micrometer recording 3.1%, OTel recording 0.8%, tracing 1.1%, other agent code 6.6%, **serving 0.04%** of the CPU samples (the rest is the application) |

![Recording against serving](images/results-mm-split.png)

*Figure 13. Left: recording and serving of Micrometer by the difference of two runs. Right: the same split by the JFR stacks (JFR itself adds about 90 millicores to the service, so only the shares count).*

![Older session](images/results-mm-old.png)

*Figure 14. The older session (2026-10-14, 40% load = 3,440 req/s): the high-rate end of the same comparison, with the embedded Micrometer and the bridge. The numbers are in the table of the older session below.*

**Reading (Java, Micrometer against the agent).**

1. **Micrometer costs the same as the agent's metrics, at every rate.** At 1000 req/s 33.2 ± 4 millicores (M4) against 29.6 ± 0.9 (S4), 7.9% against 7.0% of the clean service; at 1, 10 and 100 req/s the two differ by 0.1 to 0.7 millicores, below the spread of the repetitions. The fit over the rates gives 32.1 µs per request and 1.1 millicores fixed for Micrometer, 28.2 µs and 1.4 millicores for the agent. The older session (40% load) gave +7.6% and +7.0%: both sessions agree.
2. **The overlay costs the sum of both.** MO 64.8 millicores at 1000 req/s against S4 + M4 = 62.8 (+3%, 15.4% of the clean service; the older session: +16.5%); 8.2 against 8.1 at 100 req/s. Switching on the agent over a service that already has Micrometer doubles the cost of metrics, and it doubles the metrics too (item 5). At 1 req/s the overlay's service part is 0.88 millicores against 0.35 (S4) and 0.22 (M4).
3. **At low rates the cost is VMAgent and the scrape, not the library.** At 0 and 1 req/s the three variants cost 1.0 to 1.7 millicores in total, of which VMAgent 0.76 to 0.84 (the same for all three). The service's part at idle: S4 0.56, M4 0.31, MO 0.81 millicores. Micrometer with nobody scraping costs nothing at idle (`m4n` 0.01 millicores): the whole 0.31 is the scrape every 30 s, for the agent it is 0.34 (0.56 with the scrape, 0.22 without it, [E3-mini](#211-recording-against-serving-of-the-agents-metrics-and-the-idle-service-taskmd-item-6-e3-mini)).
4. **Recording against serving: the same picture as for the agent.** At 1000 req/s Micrometer without a scraper costs 31.5 millicores and with a scrape every 30 s 32.5: serving is 1.0 millicore, 3% (not resolved from zero: the spread is ±4). The JFR stacks agree: only 0.02% (Micrometer) and 0.04% (overlay) of the CPU samples are in the scrape path; 3.2% (Micrometer) and 3.1% (overlay) are in Micrometer's recording code, in the overlay the agent adds OTel recording 0.8%, tracing 1.1% (spans are created even when nothing is exported) and other agent code 6.6% (instrumentation advice, context, the bridge). The most frequent frames of Micrometer's recording are tag handling and meter lookup done again for every request (`MetricsTurboFilter.decide`, `Tags.isSortedSet`, `registerMeterIfNecessary`, `Tags.tagsEqual`). **Narrative 7 of the task (most of the CPU in the internal calls, the scrape about 5%) holds for Micrometer too: recording at least 97% under load; the interval matters only at idle and with a fast scrape.** The JFR runs are slowed by the profiler itself (+122 and +159 millicores over the clean service), so only the shares count, and the classifier sees only the frames that contain Micrometer or OTel code (the cost that sits in Spring's filters without a Micrometer frame on the stack counts as application).
5. **Captured metrics: the agent follows OpenTelemetry semantic conventions with few metrics, Micrometer its own naming with many.** 20 metric names (194 series) from the agent, 74 (138 series) from Micrometer, 2 identical names (`jvm_memory_used_bytes`, `jvm_memory_committed_bytes`, with different attribute keys). Both cover HTTP server requests, JVM memory, GC, threads, classes, CPU and the database pool, under different names and attributes (`http_request_method`, `http_route`, `http_response_status_code` against `method`, `uri`, `status`, `outcome`, `exception`). The agent has no metrics for executor and Tomcat, Spring Data, Logback, disk and the application start (13 + 2 + 5 names only in Micrometer). The agent's HTTP histogram has 85 series (explicit buckets by route and status), Micrometer's HTTP timer 21 (a count, a sum and a max, no buckets): this is where the agent's 195 series come from. **The overlay carries both sets: 92 names, 365 series; `jvm_memory_used_bytes` has 58 series, 24 with the agent's attribute keys and 34 with Micrometer's, under one name** (a sum over the name counts the memory twice), and HTTP is described twice (`http_server_request_duration_seconds` and `http_server_requests_seconds`).
6. **Memory and bytes.** Micrometer adds 5 to 15 MB of RSS over the clean service, the agent 57 to 83 MB, the overlay 62 to 77 MB (the agent's footprint is its own classes, Micrometer is already in the jar). The p95 latency is within +0.23 ms in all variants. On the wire the metrics cost 301 B/s (agent), 870 B/s (Micrometer), 590 B/s (overlay): the agent's response of 53.8 KB of text is compressed to about 3.7 KB per scrape, the Micrometer endpoint of 19.7 KB is sent as it is (about 20 KB per scrape), the overlay scrapes only the agent's endpoint (93.8 KB of text).
7. **What this adds to the earlier results (the older session, below).** The thread-group run shows where the cost sits: the Tomcat request threads (+20 µs for Micrometer, +26 for the agent), scraping under 1 µs per request; all variants cost user time only (+19 to +42 µs), the kernel time of the new runs differs by the noise of the two jars (±20 µs per request, not interpretable). The contract differences (76 Micrometer names, `error_type` against `outcome`, histograms) are in [contracts.md](contracts.md).

### The older session: Micrometer at 20, 40 and 60% load (2026-10-14), kept for what the new rates do not contain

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

*Figure 15. Extra app CPU per request over the clean app, three load levels (bars = means, dots = single repetitions).*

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

*Figure 16. Extra CPU per request at 40%, user and kernel time (mean of the repetitions).*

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

*Figure 17. Extra CPU per request by thread group at 40%.*

**All the metrics cost sits in the Tomcat request threads (the hooks that record every request).** Scraping, the endpoint, aggregation and remote write cost less than 1 µs per request; only traces have an export cost (12 µs in exporter threads). The embedded Micrometer pays the same hook as the exposed one. (Per-thread runs for the 40% session of section 2 are queued, [tests.md §5](tests.md).)

#### Storage off vs on

| | `mm+otelm` (stub) | `mm+otelm-full` (VictoriaMetrics) |
|---|---|---|
| App CPU vs base, 40%, r1 / r2 | +17.5% / +15.5% | +20.7% / +17.4% |
| Remote write | 522 B/s | 521 B/s |

![storage](images/storage-off-on.png)

*Figure 18. Storage off (stub) vs on (VictoriaMetrics store), 40%.*

The full store is 2–3 pp higher in both repetitions, equal to the spread; VictoriaMetrics runs on other vCPUs. **The stub is a fair stand-in for storage; if anything it understates by about 2 pp.**

### 2.9 Agent and eBPF both capture the metrics (scenario 16, scrape, 40%, 3 repetitions)

Task.md scenario 16: the agent exports its metrics on `:9464` and Beyla (eBPF filter only) on `:9400`, one VMAgent scrapes both, no traces. Session 2026-10-17 (E1, plan A), clean service of the same session; the single-source costs are from the scrape session above (cross-session differences below about 3 pp are not resolved).

| Setup | In the service (user / kernel) | Beyla process | VMAgent | **E2E µs / request** | % of clean | Memory MB: service / Beyla (anon) / VMAgent | p50 / p95 added, ms | Series scraped: agent / eBPF | Remote write |
|---|---|---|---|---|---|---|---|---|---|
| **16 agent + eBPF metrics** | +63.0 (+36 / +27) | +6.9 | +0.3 | **+70.2 ± 5.6** | 18.2% | +55 / 229 (51) / +12 | +0.063 / +0.087 | 195 / 280 | 310 B/s |
| 4 agent alone / 7 eBPF alone, summed | 31.9 + 31.5 | 6.7 | 0.2 + 0.2 | 32.1 + 38.4 = **70.5** | | 66 + 12 + 228 | | 195 / 232 | 156 + 142 = 298 B/s |

![Agent and eBPF both capture the metrics](images/results-both-sum.png)

*Figure 19. Agent and eBPF both capturing the metrics, 40% load, 3 repetitions. Left: end-to-end extra CPU measured (right bar, split by area) against the sum of the single-source scenarios (grey; Java 16 = S4 + S7, Go 16 = S4 + S7, Go 17 = S10 + (S8 − S2), Go 18 = S14 + S4); the difference is written on top, red when it exceeds the cross-session noise of about 8 µs. Right: latency added, p50 and p95, over the clean service of the same session.*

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

### 2.10 Java: small rates, traces against metrics (task.md item 6)

Scenarios S2 agent traces; S4 agent metrics; S7 eBPF metrics; S9 agent metrics + traces; S11 eBPF metrics + agent traces, at 1, 10, 100 and 1000 req/s, 2 repetitions each, metrics scraped by VMAgent every 30 s, traces to the Collector; counting proxies on every hop. Window 300 s after a 180 s warm-up (the first 120 s at 1000 req/s so that the service is warm, then the target rate). Extra over the clean service of the same rate; 1 millicore = 1 ms of CPU per second. The CPU is the extra of the service plus the Beyla process, the Collector (over its idle in the clean run) and VMAgent; the counting proxies are not part of the overhead.

**Extra CPU, millicores (spread of the two repetitions); in brackets the % of the clean service's CPU at that rate (clean: 1 req/s 1.8 mcores, 10 req/s 8.8 mcores, 100 req/s 52.9 mcores, 1000 req/s 419.4 mcores)**

| Scenario | 1 req/s | 10 req/s | 100 req/s | 1000 req/s |
|---|---|---|---|---|
| S2 agent traces (`s2`) | 1.9 ± 0.3 (103%) | 7.1 ± 0.0 (81%) | 10.6 ± 0.6 (20%) | 57.8 ± 1.1 (14%) |
| S4 agent metrics (`s4`) | 1.2 ± 0.0 (65%) | 2.8 ± 1.2 (31%) | 4.1 ± 0.8 (8%) | 30.7 ± 3.0 (7%) |
| S7 eBPF metrics (`s7`) | 3.0 ± 0.1 (165%) | 4.0 ± 0.1 (45%) | 7.1 ± 0.2 (13%) | 40.1 ± 2.7 (10%) |
| S9 agent metrics + traces (`s9`) | 3.0 ± 0.1 (163%) | 8.5 ± 0.2 (96%) | 12.0 ± 0.0 (23%) | 54.7 ± 1.6 (13%) |
| S11 eBPF metrics + agent traces (`s11`) | 5.1 ± 0.1 (279%) | 11.2 ± 0.3 (126%) | 18.4 ± 0.1 (35%) | 97.7 ± 1.2 (23%) |

**Where it sits, millicores at 1 req/s and at 1000 req/s: service / Beyla process / Collector / VMAgent; memory MB: service RSS / Beyla total / Collector + VMAgent (a negative difference of the service's RSS is noise and is shown as 0)**

| Scenario | 1 req/s: CPU | 1000 req/s: CPU | memory at 1 req/s | memory at 1000 req/s |
|---|---|---|---|---|
| S2 agent traces | 1.36 / 0.00 / 0.53 / 0.00 | 44.71 / 0.00 / 13.12 / 0.00 | 76 / 0 / 6 | 60 / 0 / 9 |
| S4 agent metrics | 0.36 / 0.00 / 0.00 / 0.81 | 29.92 / 0.00 / 0.00 / 0.79 | 57 / 0 / 8 | 49 / 0 / 9 |
| S7 eBPF metrics | -0.03 / 2.23 / -0.00 / 0.80 | 30.77 / 8.47 / 0.01 / 0.81 | 0 / 249 / 10 | 0 / 220 / 10 |
| S9 agent metrics + traces | 1.65 / 0.00 / 0.52 / 0.79 | 40.93 / 0.00 / 13.01 / 0.78 | 153 / 0 / 14 | 136 / 0 / 18 |
| S11 eBPF metrics + agent traces | 1.41 / 2.28 / 0.57 / 0.84 | 74.91 / 8.65 / 13.39 / 0.80 | 62 / 220 / 16 | 53 / 219 / 19 |

**Bytes per second on the wire (counting proxies): traces / metrics (scrape of every source + remote write) and the share of the traces**

| Scenario | 1 req/s | 10 req/s | 100 req/s | 1000 req/s |
|---|---|---|---|---|
| S2 agent traces | 4.5 KB/s / – | 33.8 KB/s / – | 247.5 KB/s / – | 2.39 MB/s / – |
| S4 agent metrics | – / 0.3 KB/s | – / 0.3 KB/s | – / 0.3 KB/s | – / 0.3 KB/s |
| S7 eBPF metrics | – / 0.3 KB/s | – / 0.3 KB/s | – / 0.3 KB/s | – / 0.3 KB/s |
| S9 agent metrics + traces | 4.6 KB/s / 0.3 KB/s (93.4%) | 33.9 KB/s / 0.3 KB/s (99.1%) | 248.2 KB/s / 0.3 KB/s (99.9%) | 2.39 MB/s / 0.3 KB/s (100.0%) |
| S11 eBPF metrics + agent traces | 4.5 KB/s / 0.3 KB/s (93.6%) | 33.7 KB/s / 0.3 KB/s (99.1%) | 248.2 KB/s / 0.3 KB/s (99.9%) | 2.39 MB/s / 0.3 KB/s (100.0%) |

![Java small rates cpu](images/results-low-java-cpu.png)

*Figure 20. Extra CPU of capturing in millicores, by area, per rate (each panel has its own y axis, from 0). The 0 req/s panel (idle service) has the scenarios measured at 0 req/s only (E3-mini, one repetition, shorter runs); the others are marked not measured.*

![Java small rates cpurel](images/results-low-java-cpurel.png)

*Figure 21. The same extra CPU in % of the clean service's CPU at that rate (at 0 req/s the clean service uses 0.67 millicores).*

![Java small rates ram](images/results-low-java-ram.png)

*Figure 22. Extra memory at 0, 1 and 1000 req/s: it does not depend on the rate. The service's RSS differs from the clean service by a few MB in either direction (up to 10 MB on Java) with no capture in the service (eBPF); a negative difference is noise and is drawn as zero.*

![Java small rates latency](images/results-low-java-latency.png)

*Figure 23. Latency added, p50 and p95, per rate (about 300 requests in the window at 1 req/s: no conclusions below 100 req/s).*

![Java small rates traffic](images/results-low-java-traffic.png)

*Figure 24. Telemetry bytes per second: traces against metrics, per rate (own scale in each panel).*

![Java small rates share](images/results-low-java-share.png)

*Figure 25. Left: share of the traces in the bytes on the wire. Right: CPU of the traces-only against the metrics-only scenario.*

**Reading (Java).**

1. **In CPU the overhead is tiny in absolute terms and large relative to an idle service.** At 1 req/s every scenario costs 1.2 to 5.1 millicores (0.1 to 0.5% of one core); the clean service itself uses 2.0, so the capture is +60% to +250% of it. At 1000 req/s the same scenarios are +8% to +23% (31 to 98 millicores against 419). The percentages of the 40% campaign are the high-rate end of this curve.
2. **Metrics have a fixed cost that does not depend on the rate; traces have a fixed part and a part per request.** VMAgent costs 0.77 to 0.84 millicores at every rate, the Beyla process 2.2 to 2.9 up to 100 req/s (8.5 at 1000), the agent's metrics 0.4 at 1 req/s. The agent's traces and the Collector cost 1.9 millicores at 1 req/s and grow with the rate: 7.1 at 10, 10.6 at 100, 57.8 at 1000. Per request the traces cost 1.9 ms of CPU at 1 req/s, 0.71 ms at 10, 0.11 ms at 100 and 0.06 ms at 1000: the cost per request is 33 times higher at 1 req/s than at 1000 (not isolated; the export threads and the Collector wake up for a few spans only).
3. **Traces cost more CPU than metrics at every rate, but only by a factor of 1.6 to 2.6, not by orders of magnitude** (traces-only against metrics-only: S2 / S4 = 1.6 at 1 req/s, 2.6 at 10, 2.6 at 100, 1.9 at 1000). There is no CPU crossover in 1 to 1000 req/s. With the agent already tracing the metrics are almost free, at every rate: S9 − S2 = +1.1, +1.3, +1.4 and −3.1 millicores (noise at 1000), which is VMAgent's own scrape (0.8) and a little of the agent. eBPF metrics (S7) cost 3.0 millicores at 1 req/s against 1.2 for the agent's metrics (the Beyla process is 2.2 of it), 40 against 31 at 1000.
4. **In bytes the traces dominate from the lowest rate.** The metrics are 0.30 KB/s at every rate (scrape 0.11 to 0.13 plus remote write 0.17 to 0.19). The traces are 4.5 KB/s at 1 req/s (4.5 KB per request: each 5 s batch carries its own resource attributes), 34 KB/s at 10 (3.4 KB per request), 248 KB/s at 100 (2.5 KB) and 2.39 MB/s at 1000 (2.4 KB). The traces are 93% of the telemetry bytes at 1 req/s, 99.1% at 10 and 99.9% at 100. Extrapolating, traces and metrics are equal in bytes at about 0.07 req/s (one request every 15 s).
5. **Memory does not depend on the rate**: the agent +57 to +76 MB (traces or metrics) and +136 to +177 MB with both (spread of two runs), Beyla 220 to 249 MB, Collector +5 to +9 MB, VMAgent 9 to 10 MB.
6. **Latency**: no effect that stands out of the noise (p95 +0.02 to +0.24 ms; about 300 requests per window at 1 req/s, 3,000 at 10). The clean service is itself slower at low rates (p50 1.22 ms at 1 req/s against 0.47 at 1000).
7. **Answer to the question of the task.** "Metrics cost almost nothing next to traces" is true for the bytes from 1 req/s on (93% to 100% traces) and false as a statement about CPU: metrics are 39% to 63% of the traces' CPU at every rate, dominated by VMAgent and, for eBPF, the Beyla process. Both are small in absolute terms (1 to 5 millicores at 1 req/s), and with the agent already tracing the metrics add only the scraper's 1 millicore.
8. **The idle service (0 req/s: one repetition, 120 s warm-up and a 180 s window; E3-mini for scenario 4, the idle block for the other scenarios).** The clean service uses 0.67 millicores. The agent's metrics add 0.54 millicores and VMAgent 0.85, together 1.4 millicores, **207% of the idle service**. Without any scraper the agent's metrics cost 0.24 millicores (the recording infrastructure and the exporter threads); the scrape every 30 s adds 0.30 millicores and a scrape every 5 s 1.2 millicores, that is about **6 to 9 ms of CPU in the JVM per answered scrape** (collecting the JVM metrics and serializing the text); VMAgent itself costs 0.85 (30 s) to 1.45 (5 s) millicores. Under load the order is reversed: at 1000 req/s the agent without a scraper costs 32.6 millicores against 29.9 millicores with the 30 s scraper (E2, another session), so the metrics cost under load is the **recording** and serving is about 0.3 millicores, below what two sessions can resolve. **All scenarios at 0 req/s, extra CPU of everything, millicores:** S2 0.64 (agent traces), S4 1.38, S7 3.0 (eBPF metrics: the Beyla process alone is 2.2), S9 2.0, S11 3.5 (S7 + S2 = 3.6); the eBPF scenarios cost 2 to 3 times the agent ones at idle and the traces scenario is the cheapest, because an idle service has no spans to export and no scrape to answer. The profile of the recording against the serving is in section 2.11.

### 2.11 Recording against serving of the agent's metrics, and the idle service (task.md item 6, E3-mini)

Two logical blocks of the metrics collection (task.md): **recording** the primary data (hooks on the method calls of the request path) and **serving** the scraper (the agent's `/metrics` endpoint). Measured with one repetition per run, 120 s warm-up (60 s of it at the high rate) and a 180 s window, no counting proxies; Java with JFR (1 ms CPU samples) and Go with the pprof build of task 08 (`pc-agent-prof`, the same otelc agent plus a pprof endpoint). Cgroup CPU in millicores; the extra is over the clean service of the same series.

| Run | Rate | Java: service (extra) / VMAgent | Go: service (extra) / VMAgent |
|---|---|---|---|
| clean | 0 req/s | 0.67 (+0.00) / 0.00 | 0.01 (+0.00) / 0.00 |
| agent metrics, **no scraper** | 0 req/s | 0.91 (+0.24) / 0.00 | 0.01 (+0.01) / 0.00 |
| agent metrics, scraped every 30 s | 0 req/s | 1.21 (+0.54) / 0.85 | 0.05 (+0.05) / 0.22 |
| agent metrics, scraped every 5 s | 0 req/s | 2.12 (+1.45) / 1.45 | 0.24 (+0.23) / 0.37 |
| clean | 1000 req/s | 426.33 (+0.00) / 0.00 | 503.50 (+0.00) / 0.00 |
| agent metrics, **no scraper** | 1000 req/s | 458.95 (+32.62) / 0.00 | 532.65 (+29.16) / 0.00 |
| agent metrics, 30 s, with the profiler (JFR / pprof) | 1000 req/s | 550.51 (+124.18) / 0.81 | 524.43 (+20.94) / 0.22 |

**Derived (millicores; CPU per answered scrape in ms)**

| | Java | Go |
|---|---|---|
| Idle: the agent's metrics without any scraper (recording infrastructure, exporter threads) | +0.24 | +0.01 |
| Idle: serving a 30 s scrape (service part) | +0.30 | +0.04 |
| **CPU per answered scrape** (5 s run / 30 s run) | **6.1 / 9.1 ms** | **1.1 / 1.2 ms** |
| 1000 req/s: recording by difference (no scraper minus clean) | 32.6 | 29.2 |
| 1000 req/s: the E2 value with the 30 s scraper (another session) | 29.9 | 28.0 |
| 1000 req/s: serving by difference (E2 minus recording; below the resolution of two sessions) | -2.7 | -1.1 |

![Recording against serving](images/results-split.png)

*Figure 26. Top row: relative values; bottom row: absolute values in millicores of the profile's CPU samples (Java: JFR 1 ms samples; Go: pprof). A: the agent's categories (recording the metrics, instrumentation, spans still created, answering the scraper) as percent of all CPU samples of the service at 1000 req/s (the application and, in Go, the runtime and GC are the rest and are not drawn), and the same in millicores. B: inside the agent's code as percent, and what the profile covers: the JFR samples are 269 of the service's 551 millicores (Java frames only; JIT, GC and native threads are not sampled and the JFR run itself costs extra), the pprof samples 328 of 524. C: the extra CPU of the idle service by scrape setting (absolute), the agent's part with VMAgent on top. D: CPU of the service per answered scrape (absolute).*

**Profile of the agent's code at 1000 req/s.** Java (JFR, 48,758 samples in the window): 31 millicores of agent code, of which instrumentation (method hooks, context and attribute lookups) 26.6 (86%), the spans that are still created with the trace exporter off 3.0 (10%), the recording of the metrics proper (SDK instruments) 1.4 (5%) and serving the scraper 0.09 (0.3%). Go (pprof, sampled millicores): 11.5 millicores, instrumentation 10.3 (89%), recording 0.9 (8%), serving 0.3 (2%).

**Reading.**

1. **Under load the agent's metrics cost is almost all the first block: listening to the method calls.** Of the agent's code at 1000 req/s the instrumentation (method hooks, context and attribute lookups) is 86% in Java (26.6 of 31 millicores) and 89% in Go (10.3 of 11.5 sampled millicores). Recording the data proper in the SDK instruments is 4% to 8% (1.4 and 0.9 sampled millicores) and serving the scraper below 3% (0.09 and 0.28 sampled millicores). Java also pays 3 millicores (10%) for spans that are still created although the trace exporter is off.
2. **The method by differences agrees.** At 1000 req/s the agent without a scraper costs 32.6 (Java) and 29.2 (Go) millicores over the clean service, against 29.9 and 28.0 with the 30 s scraper in the E2 sessions: serving is below what two sessions resolve.
3. **At idle the second block is a per-scrape cost.** An answered scrape costs about 6 to 9 ms of CPU in the JVM (collecting the JVM metrics, serializing the text) and about 1.1 to 1.2 ms in Go: at a 30 s scrape 0.30 and 0.04 millicores, at 5 s 1.2 and 0.23 millicores. VMAgent costs 0.85 (Java) and 0.22 (Go) millicores at 30 s, 1.45 and 0.37 at 5 s.
4. **The idle service.** The clean Java service uses 0.67 millicores and the agent's metrics add 0.24 without a scraper; the Go service uses 0.01 and the agent adds 0.01. The Go agent is free at idle: its idle metrics cost is VMAgent's 0.22 millicores.
5. **Answer to the question of the task.** The two blocks are very different in size: collecting the data by listening to the method calls is 90% (Java) to 98% (Go) of the agent's code for the metrics under load, answering the scraper is a few percent under load and matters only at idle or with a fast scrape (6 to 9 ms per scrape in Java: a 1 s scrape would cost about 6 to 9 millicores). eBPF was not part of this test (its split is the probes in the service against the Beyla process, already separated in the CPU figures).
6. **Limits.** One repetition per run. JFR samples Java frames only (JIT and GC threads are not in it: 269 millicores sampled of 426 for the service) and the JFR run itself costs +124 millicores, so only fractions are used; the pprof samples at 100 Hz (328 of the service's 524 millicores in the window) and the absolute values of the figure are the samples of the profiles, not the cgroup CPU (the runtime and GC are 33% of the Go profile and are not part of the agent's code). The 0 req/s runs have no counting proxies.

### 2.12 Caveats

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

Clean service: 169 µs of CPU per request (91 user + 78 kernel), RSS 29 MB, latency p50 / p90 / p95 0.538 / 0.805 / 0.956 ms. In the RAM column a negative difference of the service's RSS or of the collectors is noise and is shown as 0.

| # | Scenario | CPU µs per request, agent in the service (user / kernel) | eBPF probes in the service (user / kernel) | eBPF process | collector + VMAgent | **end to end** (% of clean) | RAM MB: service / Beyla total (own) / collector+VMAgent | latency added p50 / p95, ms | traces → collector | metrics → collector or VMAgent | → store |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | agent traces | +17.4 (+24 / -7) | – | – | +3.9 | **+21.3** (12.6%) | 11 / coll. 12 | +0.028 / +0.412 | 11.5 MB/s | 0 | 0 |
| 3 | eBPF traces | – | +46.4 (-13 / +59) | +15.9 | +3.1 | **+65.4** (38.8%) | 1 / Beyla 305 (58) / coll. 24 | +0.075 / +0.739 | 12.8 MB/s | 0 | 0 |
| 4 | agent metrics (VMAgent) | +10.3 (+15 / -4) | – | – | +0.0 | **+10.3** (6.1%) | 7 / coll. 6 | +0.017 / +0.175 | 0 | 96 B/s | 134 B/s |
| 5 | agent metrics (Collector) | +10.3 (+15 / -5) | – | – | +0.1 | **+10.4** (6.2%) | 7 / coll. 5 | +0.015 / +0.174 | 0 | 95 B/s | 294 B/s |
| 6 | eBPF metrics (Collector) | – | +45.6 (-13 / +59) | +11.8 | +0.1 | **+57.5** (34.1%) | 1 / Beyla 300 (53) / coll. 4 | +0.077 / +0.725 | 0 | 63 B/s | 156 B/s |
| 7 | eBPF metrics (VMAgent) | – | +45.8 (-14 / +60) | +11.8 | +0.0 | **+57.7** (34.2%) | 1 / Beyla 300 (54) / coll. 5 | +0.072 / +0.692 | 0 | 63 B/s | 94 B/s |
| 8 | agent metrics + traces (Collector) | +18.7 (+26 / -8) | – | – | +3.9 | **+22.6** (13.4%) | 12 / coll. 15 | +0.030 / +0.446 | 11.5 MB/s | 95 B/s | 286 B/s |
| 9 | agent metrics (VMAgent) + agent traces | +18.4 (+26 / -8) | – | – | +3.9 | **+22.2** (13.2%) | 12 / coll. 24 | +0.030 / +0.437 | 11.5 MB/s | 95 B/s | 134 B/s |
| 10 | eBPF metrics + agent traces (Collector) | ≈+17 (S2) | ≈+46 (S6); service +65.5, residual +2.5 | +12.3 | +4.0 | **+81.8** (48.5%) | 12 / Beyla 301 (54) / coll. 15 | +0.440 / +2.784 | 11.5 MB/s | 80 B/s | 243 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | ≈+17 (S2) | ≈+46 (S7); service +67.6, residual +4.3 | +12.3 | +4.0 | **+83.9** (49.8%) | 12 / Beyla 300 (54) / coll. 18 | +0.386 / +2.514 | 11.5 MB/s | 80 B/s | 116 B/s |
| 12 | agent metrics (VMAgent) + eBPF traces | ≈+10 (S4) | ≈+46 (S3); service +67.4, residual +10.8 | +17.0 | +3.2 | **+87.6** (52.0%) | 10 / Beyla 307 (60) / coll. 30 | +0.417 / +2.665 | 12.8 MB/s | 96 B/s | 139 B/s |
| 13 | agent metrics (Collector) + eBPF traces | ≈+10 (S5) | ≈+46 (S3); service +67.1, residual +10.4 | +16.8 | +3.3 | **+87.1** (51.7%) | 9 / Beyla 306 (59) / coll. 25 | +0.378 / +2.426 | 12.8 MB/s | 96 B/s | 297 B/s |
| 14 | eBPF metrics (VMAgent) + eBPF traces | – | +46.4 (-13 / +59) | +18.9 | +3.2 | **+68.4** (40.6%) | 1 / Beyla 306 (59) / coll. 29 | +0.072 / +0.713 | 12.8 MB/s | 62 B/s | 98 B/s |
| 15 | eBPF metrics + traces (Collector) | – | +46.6 (-13 / +60) | +18.7 | +3.2 | **+68.5** (40.6%) | 1 / Beyla 306 (59) / coll. 25 | +0.079 / +0.739 | 12.8 MB/s | 62 B/s | 156 B/s |
| 16 | agent + eBPF metrics (VMAgent) | ≈+10 (S4) | ≈+46 (S7); service +69.6, residual +13.5 | +12.5 | +0.0 | **+82.1** (48.3%) | 11 / Beyla 302 (55) / coll. 7 | +0.577 / +3.254 | 0 | 173 B/s | 251 B/s |
| 17 | agent + eBPF metrics (VMAgent) + agent traces | ≈+19 (S8) | ≈+46 (S7); service +70.0, residual +5.5 | +12.6 | +4.0 | **+86.6** (51.0%) | 15 / Beyla 301 (55) / coll. 19 | +0.756 / +4.130 | 11.5 MB/s | 186 B/s | 265 B/s |
| 18 | agent + eBPF metrics (VMAgent) + eBPF traces | ≈+10 (S4) | ≈+46 (S14); service +69.5, residual +12.8 | +19.9 | +3.2 | **+92.7** (54.6%) | 10 / Beyla 307 (60) / coll. 30 | +0.541 / +3.034 | 12.8 MB/s | 173 B/s | 258 B/s |

![Go cpu](images/results-go-cpu.png)

*Figure 27. CPU per request. Left: absolute, axis from 0: the clean service in grey, the agent in blue, eBPF in green (solid = probes in the service's threads; S3, S6, S7, S14, S15 have no agent; hatched = Beyla's process), the OTel Collector in orange and VMAgent in purple, both solid (hatching is used only for the eBPF process; a very small value, below about 1.3% of the axis, is drawn at that minimum height with its true value beside the bar: Collector on the right, VMAgent on the left). Where agent and eBPF are in the same service, the service part is split into the agent part (from the agent-only scenario with the same signal) and the eBPF probes part (from the eBPF-only scenario), scaled to the measured total; the table gives the residual. Right: the same extra CPU in percent of the clean service's CPU per request. Under each scenario: M = metrics captured by, → = metrics collected by (coll = OTel Collector, vma = VMAgent), T = traces captured by (traces always go to the Collector); numbers as in task.md.*

![Go ram](images/results-go-ram.png)

*Figure 28. Extra memory by area: the service's RSS (blue agent, green eBPF; a negative difference, which is noise, is drawn as zero), Beyla's own memory (solid green) and the kernel memory of its BPF maps (green hatch), the collector and VMAgent (orange). Left: absolute MB; right: percent of the clean service's RSS (the Go service has 29 MB, so the percentages there are large).*

![Go latency](images/results-go-latency.png)

*Figure 29. Latency added by the capture. Left: absolute, axis from 0: the clean service's p50 and p95 (grey) with the added part on top (blue where an agent is in the path, green for eBPF only). Right: the added part in percent of the clean service's value, p50 (light) and p95 (full colour).*

![Go traffic](images/results-go-traffic.png)

*Figure 30. Telemetry traffic, absolute. Left, data flow 1: what the traces source sends to the Collector over OTLP, MB per second (traces are one record per span, so they are the bulk of the telemetry; the Collector drops them, nop sink). Right, data flow 2: the metrics, bytes per second: solid = the scrape response (Prometheus text, gzip) that VMAgent or the Collector reads from the source (blue agent, green eBPF), pale = the same text before gzip, orange hatch = what the Collector or VMAgent forwards to the store by remote write. The scrape is the same for both tools; the remote write differs by protocol and labels ([collectors.md](collectors.md) section 6). The baseline produces no telemetry.*

**Takeaways**

- Metrics on top of agent traces are almost free: S8 +22.6 vs S2 +21.3 µs per request (difference +1.3).
- eBPF metrics cost about the same alone (S6 +57.5) and on top of agent traces (S10 − S8 = +59.2); agent metrics alone cost S5 +10.4.
- VMAgent vs Collector as the metrics path changes the end-to-end CPU by -0.1 µs (S4 − S5): the path is not the driver, the source is.
- eBPF traces vs agent traces: S3 +65.4 vs S2 +21.3 µs per request.

### 3.2 What the agent and eBPF capture: only the agent, only eBPF, both

Same method as in section 2.2 (logical metrics of the scrapes of scenarios 4 and 7 of the 40% session; left circle = agent only, right = eBPF only, overlap = both).

![Euler diagram, Go](images/overlap-euler-go.png)

*Figure 31. Logical metrics of the agent (blue) and of eBPF (green) for the Go service: 11 + 1 + 7 = 19.*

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

*Figure 32. End-to-end extra CPU per request: one group per scenario, one bar per repetition (shades of blue), black line = mean.*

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

*Figure 33. Agent and eBPF both capturing the metrics, 40% load, 3 repetitions. Left: end-to-end extra CPU measured (right bar, split by area) against the sum of the single-source scenarios (grey; Java 16 = S4 + S7, Go 16 = S4 + S7, Go 17 = S10 + (S8 − S2), Go 18 = S14 + S4); the difference is written on top, red when it exceeds the cross-session noise of about 8 µs. Right: latency added, p50 and p95, over the clean service of the same session.*

**On Go the agent's metrics cost more when Beyla's probes are on the same service.** Plain sums miss by +14 µs (+21%, scenarios 16 and 18) and by +3.5 µs (17, within the noise). The agent's metrics alone cost +10.3 µs (S4); on top of eBPF traces +22.2 (S12 − S3) and on top of eBPF metrics +24.4 (S16 − S7); on top of agent traces and eBPF metrics only +4.8 (S17 − S10). The service part is the same in all three scenarios (+69.5 to +70.0), so the excess sits in the service's threads and appears whenever Beyla is attached and the agent records metrics; the cause is not isolated (cross-session reference, three repetitions, sd 0.4 to 1.6). Latency follows the CPU: with 48 to 55% extra CPU the service queues (p50 +0.5 to +0.8 ms on a clean 0.56 ms, p95 +3.0 to +4.1 ms), as in scenario 10 (+0.44 / +2.8).

**Duplicates and side effects.** The RPC histogram is exported by both (agent `rpc_server_duration_milliseconds`, Beyla `rpc_server_call_duration_seconds`, 54 series each), Beyla adds the SQL calls: nothing is skipped. In scenario 17 Beyla reports the agent's own OTLP export as `http_client_*` (+44 series), absent in 16 and 18. The remote write is 251 to 265 B/s against 228 B/s for the two single sources (134 + 94). Beyla's HTTP server series are present in all three; they probably come from the scrapes of the agent's Prometheus port (not verified).

### 3.6 Go: small rates, traces against metrics (task.md item 6)

Scenarios S2 agent traces; S3 eBPF traces; S4 agent metrics; S7 eBPF metrics; S9 agent metrics + traces; S11 eBPF metrics + agent traces; S12 agent metrics + eBPF traces; S14 eBPF metrics + traces, at 1, 10, 100 and 1000 req/s, 2 repetitions each, metrics scraped by VMAgent every 30 s, traces to the Collector; counting proxies on every hop. Window 300 s after a 180 s warm-up (the first 120 s at 3000 req/s so that the service is warm, then the target rate). Extra over the clean service of the same rate; 1 millicore = 1 ms of CPU per second. The CPU is the extra of the service plus the Beyla process, the Collector (over its idle in the clean run) and VMAgent; the counting proxies are not part of the overhead.

**Extra CPU, millicores (spread of the two repetitions); in brackets the % of the clean service's CPU at that rate (clean: 1 req/s 0.9 mcores, 10 req/s 8.5 mcores, 100 req/s 70.3 mcores, 1000 req/s 505.6 mcores)**

| Scenario | 1 req/s | 10 req/s | 100 req/s | 1000 req/s |
|---|---|---|---|---|
| S2 agent traces (`a-t`) | 1.1 ± 0.0 (113%) | 1.7 ± 0.2 (20%) | 8.0 ± 0.2 (11%) | 52.7 ± 2.9 (10%) |
| S3 eBPF traces (`e-t`) | 1.9 ± 0.0 (207%) | 3.5 ± 0.1 (42%) | 23.2 ± 0.5 (33%) | 168.6 ± 5.0 (33%) |
| S4 agent metrics (`a-mv`) | 0.3 ± 0.0 (37%) | 0.8 ± 0.2 (9%) | 5.7 ± 1.2 (8%) | 28.3 ± 2.4 (6%) |
| S7 eBPF metrics (`e-mv`) | 2.2 ± 0.0 (232%) | 3.8 ± 0.2 (45%) | 20.8 ± 0.9 (30%) | 164.7 ± 2.0 (33%) |
| S9 agent metrics + traces (`a-v`) | 1.3 ± 0.1 (144%) | 2.2 ± 0.1 (26%) | 10.3 ± 0.3 (15%) | 58.3 ± 1.1 (12%) |
| S11 eBPF metrics + agent traces (`h-v`) | 3.6 ± 0.0 (384%) | 6.6 ± 0.0 (78%) | 30.6 ± 0.1 (44%) | 263.7 ± 9.5 (52%) |
| S12 agent metrics + eBPF traces (`x-v`) | 2.4 ± 0.0 (259%) | 5.4 ± 0.6 (64%) | 30.4 ± 0.6 (43%) | 255.7 ± 4.5 (51%) |
| S14 eBPF metrics + traces (`e-v`) | 2.3 ± 0.1 (250%) | 3.9 ± 0.7 (47%) | 22.5 ± 0.4 (32%) | 174.7 ± 1.1 (35%) |

**Where it sits, millicores at 1 req/s and at 1000 req/s: service / Beyla process / Collector / VMAgent; memory MB: service RSS / Beyla total / Collector + VMAgent (a negative difference of the service's RSS is noise and is shown as 0)**

| Scenario | 1 req/s: CPU | 1000 req/s: CPU | memory at 1 req/s | memory at 1000 req/s |
|---|---|---|---|---|
| S2 agent traces | 0.74 / 0.00 / 0.32 / 0.00 | 48.69 / 0.00 / 4.05 / 0.00 | 9 / 0 / 3 | 9 / 0 / 7 |
| S3 eBPF traces | 0.25 / 1.65 / 0.03 / 0.00 | 148.14 / 17.42 / 3.05 / 0.00 | 0 / 294 / 5 | 0 / 301 / 14 |
| S4 agent metrics | 0.14 / 0.00 / 0.00 / 0.21 | 28.05 / 0.00 / 0.01 / 0.22 | 9 / 0 / 6 | 7 / 0 / 6 |
| S7 eBPF metrics | 0.22 / 1.74 / 0.00 / 0.20 | 150.74 / 13.75 / 0.00 / 0.22 | 0 / 296 / 6 | 0 / 298 / 6 |
| S9 agent metrics + traces | 0.81 / 0.00 / 0.32 / 0.21 | 54.07 / 0.00 / 4.01 / 0.21 | 12 / 0 / 10 | 10 / 0 / 14 |
| S11 eBPF metrics + agent traces | 1.24 / 1.80 / 0.33 / 0.21 | 245.32 / 14.12 / 4.06 / 0.22 | 9 / 298 / 9 | 9 / 299 / 13 |
| S12 agent metrics + eBPF traces | 0.44 / 1.72 / 0.04 / 0.21 | 232.72 / 19.67 / 3.05 / 0.22 | 9 / 298 / 10 | 7 / 305 / 19 |
| S14 eBPF metrics + traces | 0.21 / 1.88 / 0.04 / 0.21 | 151.15 / 20.16 / 3.14 / 0.23 | 0 / 296 / 12 | 0 / 302 / 20 |

**Bytes per second on the wire (counting proxies): traces / metrics (scrape of every source + remote write) and the share of the traces**

| Scenario | 1 req/s | 10 req/s | 100 req/s | 1000 req/s |
|---|---|---|---|---|
| S2 agent traces | 1.8 KB/s / – | 8.4 KB/s / – | 74.3 KB/s / – | 735.4 KB/s / – |
| S3 eBPF traces | 1.2 KB/s / – | 8.5 KB/s / – | 81.3 KB/s / – | 821.8 KB/s / – |
| S4 agent metrics | – / 0.2 KB/s | – / 0.3 KB/s | – / 0.3 KB/s | – / 0.3 KB/s |
| S7 eBPF metrics | – / 0.2 KB/s | – / 0.2 KB/s | – / 0.2 KB/s | – / 0.2 KB/s |
| S9 agent metrics + traces | 1.8 KB/s / 0.3 KB/s (87.3%) | 8.4 KB/s / 0.3 KB/s (97.0%) | 74.4 KB/s / 0.3 KB/s (99.6%) | 735.5 KB/s / 0.3 KB/s (100.0%) |
| S11 eBPF metrics + agent traces | 1.8 KB/s / 0.2 KB/s (89.1%) | 8.4 KB/s / 0.2 KB/s (97.5%) | 74.4 KB/s / 0.2 KB/s (99.7%) | 736.1 KB/s / 0.2 KB/s (100.0%) |
| S12 agent metrics + eBPF traces | 1.2 KB/s / 0.3 KB/s (81.6%) | 8.5 KB/s / 0.3 KB/s (97.0%) | 83.8 KB/s / 0.3 KB/s (99.7%) | 825.9 KB/s / 0.3 KB/s (100.0%) |
| S14 eBPF metrics + traces | 1.2 KB/s / 0.2 KB/s (86.8%) | 8.3 KB/s / 0.2 KB/s (97.9%) | 81.6 KB/s / 0.2 KB/s (99.8%) | 821.8 KB/s / 0.2 KB/s (100.0%) |

![Go small rates cpu](images/results-low-go-cpu.png)

*Figure 34. Extra CPU of capturing in millicores, by area, per rate (each panel has its own y axis, from 0). The 0 req/s panel (idle service) has the scenarios measured at 0 req/s only (E3-mini, one repetition, shorter runs); the others are marked not measured.*

![Go small rates cpurel](images/results-low-go-cpurel.png)

*Figure 35. The same extra CPU in % of the clean service's CPU at that rate (at 0 req/s the clean service uses 0.01 millicores).*

![Go small rates ram](images/results-low-go-ram.png)

*Figure 36. Extra memory at 0, 1 and 1000 req/s: it does not depend on the rate. The service's RSS differs from the clean service by a few MB in either direction (up to 10 MB on Java) with no capture in the service (eBPF); a negative difference is noise and is drawn as zero.*

![Go small rates latency](images/results-low-go-latency.png)

*Figure 37. Latency added, p50 and p95, per rate (about 300 requests in the window at 1 req/s: no conclusions below 100 req/s).*

![Go small rates traffic](images/results-low-go-traffic.png)

*Figure 38. Telemetry bytes per second: traces against metrics, per rate (own scale in each panel).*

![Go small rates share](images/results-low-go-share.png)

*Figure 39. Left: share of the traces in the bytes on the wire. Right: CPU of the traces-only against the metrics-only scenario.*

**Reading (Go).**

1. **The agent is cheap at every rate, eBPF is not, and eBPF's cost hardly depends on what it captures.** At 1 req/s the agent's metrics cost 0.35 millicores (of which VMAgent 0.21) and its traces 1.06; eBPF metrics cost 2.16 and eBPF traces 1.93, of which the Beyla process is 1.65 to 1.74 millicores at 1 req/s (its idle cost). At 1000 req/s the agent's metrics cost 28 and its traces 53 millicores, eBPF metrics 165 and eBPF traces 169: the probes in the service's threads cost kernel time per request whatever is exported. eBPF metrics are 6 times the agent's metrics at 1 req/s and 5.8 times at 1000 (the 40% campaign: 34% against 6%). Capturing both signals with eBPF (`e-v`: 2.3, 4.0, 22.5, 175 millicores) costs only a little more than metrics alone (`e-mv`: 2.2, 3.8, 20.8, 165).
2. **Absolute and relative.** The clean Go service uses 0.9, 8.5, 70 and 506 millicores at 1, 10, 100 and 1000 req/s. The capture is 0.3 to 3.6 millicores at 1 req/s (+38% to +390% of the idle service) and +6% (agent metrics) to +52% (eBPF with agent traces) at 1000 req/s.
3. **Traces against metrics in CPU.** With the agent traces cost 3.0 times the metrics at 1 req/s, 2.3 at 10, 1.4 at 100 and 1.9 at 1000 (agent traces 1.06, 1.70, 7.99, 52.7 against metrics 0.35, 0.75, 5.7, 28.3 millicores): no crossover, a factor of 1.4 to 3. With eBPF they are equal (the cost is the probes and the Beyla process, not the signal). With the agent already tracing, its metrics add only the scraper: `a-v` − `a-t` = +0.28, +0.46, +2.3, +5.5 millicores.
4. **Bytes: the traces dominate from the lowest rate.** The metrics are a constant 0.26 KB/s with the agent (scrape 0.12 plus remote write 0.15) and 0.18 KB/s with Beyla. The traces are 1.78 KB/s at 1 req/s (1.8 KB per request), 8.4 KB/s at 10, 74 KB/s at 100 and 735 KB/s at 1000 (0.74 KB per request); Beyla's traces 1.17 KB/s, 8.5, 81 and 822 KB/s. The share of the traces in the telemetry bytes (agent) is 87% at 1 req/s, 97% at 10, 99.7% at 100. Extrapolating, traces and metrics are equal in bytes at about 0.15 req/s (one request every 7 s).
5. **Agent and eBPF together cost the sum at low rates and more than the sum at high rates.** `h-v` (eBPF metrics with agent traces) is 3.59, 6.62, 30.6 and 263.7 millicores against the sum of its parts 3.2, 5.5, 28.8 and 217 (+12%, +20%, +6%, +21%); `x-v` (agent metrics with eBPF traces) 2.42, 5.43, 30.4 and 255.7 against 2.3, 4.3, 28.9 and 197 (+6%, +27%, +5%, +30%). The excess grows with the rate: it is a per-request cost, as found in scenarios 16 to 18 (section 3.5).
6. **Memory does not depend on the rate**: the agent +9 to +12 MB in the service, Beyla 294 to 305 MB, VMAgent 5.5 to 6.3 MB, the Collector +3 to +15 MB.
7. **Latency**: p95 +0.03 to +0.08 ms with the agent, +0.09 to +0.16 with eBPF and +0.14 to +0.29 with both; no queueing at these rates, and about 300 requests per window at 1 req/s. The clean service is slower at low rates (p50 1.0 ms at 1 req/s, 0.57 at 1000).
8. **Answer to the question of the task (Go).** In bytes metrics cost almost nothing next to traces from 1 req/s on. In CPU they cost 0.3 to 0.7 of the agent's traces and about the same as eBPF's traces; with eBPF the metrics-only scenario costs 2.2 millicores at 1 req/s, more than the agent's traces and metrics together (1.3).
9. **The idle Go service (0 req/s: one repetition; E3-mini for scenario 4 and the eBPF metrics, the idle block for the others).** The clean service uses 0.01 millicores; the agent's metrics add 0.01 without a scraper, 0.05 with a 30 s scrape and 0.23 with a 5 s scrape (about 1.1 ms of CPU per answered scrape); VMAgent costs 0.22 (30 s) and 0.37 (5 s). **All scenarios at 0 req/s, extra CPU of everything, millicores:** S2 agent traces 0.15, S3 eBPF traces 1.70, S4 agent metrics 0.25, S7 eBPF metrics 1.84, S9 0.48, S14 eBPF metrics + traces 1.88, S11 2.07, S12 2.00. The agent scenarios are 4 to 11 times cheaper than the eBPF ones at idle (the Beyla process and its probes work without a request). The percentage figure has no 0 req/s panel for Go (a percentage of 0.01 millicores is meaningless); the absolute figure has all scenarios. The split into recording and serving is in section 2.11.

### 3.7 Caveats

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
