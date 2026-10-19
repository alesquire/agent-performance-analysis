---
title: "Metrics and traces capturing, what it costs and what to use"
role: "management summary of task 09 (metrics capturing) for a Java and a Go service, article form: the story of the findings, architecture, CPU, RAM, latency, traffic, small rates, recording against serving, agent or eBPF, VMAgent or the OTel Collector, what is not measured"
task: 09-metrics-capturing
covers: [architecture extractors / collectors / storage, CPU RAM latency traffic of agent vs eBPF for traces and metrics, small request rates 1 to 1000 req/s, recording vs serving of the agent metrics, idle service, agent + eBPF together, VMAgent vs OTel Collector, what is not measured]
keywords: [OTel agent, Beyla, eBPF, VMAgent, OTel Collector, VictoriaMetrics, RED metrics, scrape, small rates, recording, serving, Java, Go]
related: [results/09-metrics-capturing/results.md, results/09-metrics-capturing/collectors.md, results/09-metrics-capturing/ebpf-positioning.md, summary.md]
---

# Metrics and traces capturing: what it costs and what to use

*2026-10-17. Details: [results.md](results/09-metrics-capturing/results.md) · [collectors.md](results/09-metrics-capturing/collectors.md) · [ebpf-positioning.md](results/09-metrics-capturing/ebpf-positioning.md).*

## Contents

- [Summary](#summary)
- [What we learned: the story in one page](#what-we-learned-the-story-in-one-page)
- [What we compared](#what-we-compared)
- [CPU](#cpu)
- [RAM](#ram)
- [Latency](#latency)
- [Traffic](#traffic)
- [Small rates](#small-rates)
- [Micrometer, the agent, or both](#micrometer-the-agent-or-both)
- [Agent or eBPF, and when eBPF pays](#agent-or-ebpf-and-when-ebpf-pays)
  - [Captured metrics and attributes, in detail](#captured-metrics-and-attributes-in-detail)
- [VMAgent or the OTel Collector for metrics](#vmagent-or-the-otel-collector-for-metrics)
- [Not measured yet](#not-measured-yet)

## Summary

If the agent already sends traces, its metrics cost nothing extra: the same instrumentation does both. What costs is the volume of traces, which is tens of thousands of times the volume of metrics at the load we measured. eBPF gives the same request metrics from outside the service, but it costs 10% more CPU on Java and 34% on Go, and about 230 to 300 MB of memory per host. It pays back only where an agent cannot be installed, or for the few things only the kernel sees. For collecting metrics VMAgent is much lighter than the OTel Collector; the Collector stays for traces. At small request rates (1 to 1000 req/s) the traces still dominate the bytes from the first request and cost 1 to 3 times the metrics in CPU; both are tiny (0.3 to 5 millicores at 1 req/s). If the service already has Micrometer, the agent's metrics cost the same as Micrometer's, and running both costs the sum and exposes the metrics twice.

## What we learned: the story in one page

*Findings of 2026-10-17 and 2026-10-18, the last two days of task 09. Numbers: one Java and one Go service, scraping every 30 s, extra over the same service with nothing captured.*

**Capturing metrics next to traces is nearly free in the agent, and it does not get relatively more expensive when the traffic falls.** At the 40% load of the first measurements the agent's metrics add nothing visible on top of its traces (−1 µs on Java, +1 µs on Go per request); alone they cost 8% (Java) and 6% (Go). We then went down to almost idle services, 1000, 100, 10 and 1 request per second, and expected the near-constant metrics to catch up with the shrinking traces. They do not. The traces are still 93% (Java) and 87% (Go) of the telemetry bytes at one request per second, and 99.9% at a hundred. The metrics are a constant 0.3 KB/s, so the two would be equal only at one request every 7 to 15 seconds. In CPU the traces cost 1.4 to 3 times the agent's metrics at every rate, never less, so the claim that the metrics cost about half of the traces holds as an order of magnitude, not as equality. At one request per second everything is small: 0.3 to 5 millicores, 0.03% to 0.5% of one core, against 0.7 to 2 millicores for the idle service itself.

**Most of what the agent's metrics cost is the hooks, not the metrics.** The metrics collection has two blocks, recording the data by listening to the method calls and answering the scraper. Under load 86% (Java) to 89% (Go) of the agent's code is the instrumentation that listens to the calls (hooks, context and attribute lookups), recording the values in the SDK instruments is 4% to 8%, and answering the scraper is under 3%. Java even pays about 10% for spans that are created while the trace exporter is off. Answering the scraper is a fixed price per scrape and shows only at idle or with a fast scrape: 6 to 9 ms of CPU in the JVM, 1.1 ms in Go, so a 5 s scrape of a Java agent costs 1.2 millicores. The idle Java service uses 0.67 millicores, the agent's metrics add 0.24 without a scraper and 0.54 with a 30 s scrape, and VMAgent another 0.85: 207% of the idle service, about a millicore in absolute terms. The idle Go service uses 0.01 millicores and its agent adds almost nothing; the only visible idle cost is VMAgent's 0.22. Measured at idle for every scenario (one repetition): the agent costs 0.15 to 0.5 millicores on Go and 0.6 to 2 on Java, eBPF 1.7 to 3.

**eBPF is expensive at every rate, and its cost is the probes and the Beyla process, not the signal.** On Go it costs 6 times the agent's metrics at one request per second (2.2 against 0.35 millicores, of which the Beyla process is 1.7 even when idle) and 5.8 times at a thousand (165 against 28), and capturing the traces as well hardly adds to it. It gives a view the agent cannot give, the process and the wire, and costs a fixed 230 to 300 MB per host. With an agent already in place it is justified by the client's view of latency under overload (a vendor claim we did not measure), by services that cannot take an agent, and by process and network metrics.

**Running both on the same service costs the sum on Java and more than the sum on Go.** Agent and eBPF both capturing the metrics cost +70 µs on Java, equal to the sum of the two alone (32 and 38 µs). On Go the same combination costs 14 µs (20%) more than the sum: the agent's metrics cost 22 to 24 µs instead of 10 once Beyla's probes are on the service, an interaction we did not isolate, and it grows with the rate (+21% to +30% at 1000 req/s). The same histogram is then exported twice, and with that much extra CPU the Go service starts to queue (p95 +3 ms at 40% load).

**Micrometer costs what the agent's metrics cost; both together cost the sum, and the metrics appear twice.** On a Java service at 1000 requests per second Micrometer adds 33 ± 4 millicores and the agent's metrics 30 ± 1 (7.9% and 7.0% of the clean service); at 1 to 100 req/s the two differ by less than a millicore. The agent on top of Micrometer (its Micrometer bridge) costs 65 millicores, the sum, and the scrape then carries 92 metric names in 365 series with the same name (`jvm_memory_used_bytes`) under two sets of attributes. Micrometer's cost is also the recording, at least 97% of it; answering the scraper is 0 to 3%. Micrometer adds only 5 to 15 MB of memory, the agent 57 to 83 MB, but Micrometer sends 3 times more bytes to the store (its endpoint is not compressed), and it exposes 74 metric names against the agent's 20, with only 2 identical names.

**For collecting, VMAgent is the lighter tool and the Collector stays for traces.** For 1,000 processes per instance VMAgent needs 3 to 8 times less CPU and 6 to 8 times less memory than the Collector, sends 1.65 to 2.8 times fewer bytes to the store and keeps data through a store outage by default. This was measured earlier and nothing of the last two days changed it: VMAgent costs a flat 0.2 (Go) to 0.8 (Java) millicores at every rate.

**What to take from this.** Capture metrics and traces with the agent; the metrics add about half of the traces' CPU and almost none of their bytes, and that holds from one request per second to the busiest load we measured. Do not add eBPF for the metrics when an agent is in place unless one of its three unique reasons applies, because it costs more than the agent at every rate and, on Go, more than the sum when both run. A scrape interval of 30 s costs almost nothing; below about 5 s on a Java agent the answering of the scraper starts to show.

**What we did not measure.** The recording / serving split for eBPF, repetitions of the idle runs (one repetition so far), the overload case behind the latency claim, and Java traces captured by eBPF. The runs of the last two days are single or double repetitions; differences below about 3 percentage points between sessions are not resolved. Memory differences of a few MB in the service are noise and are drawn as zero.

## What we compared

One Java service (Spring PetClinic) and one Go service (a gRPC product catalog) under a constant load of 40% of their capacity (3,440 and 15,600 requests per second). Traces and metrics are captured by the OpenTelemetry agent (or library) or by eBPF (Grafana Beyla, as a pure eBPF filter without a Java agent). Metrics are always scraped, by VMAgent or by the OTel Collector. The numbers below are the extra cost over the same service without any capturing.

```plantuml
@startuml
skinparam componentStyle rectangle
skinparam defaultFontSize 11
skinparam shadowing false
package "1. Extractors" {
  rectangle "Microservice (one process)" #white {
    component "Application" as app #white
    component "OTel agent / library" as ag #lightblue
    component "Micrometer (Java)" as mm #lightgray
  }
  component "eBPF (Beyla)\nseparate process, outside the service" as eb #lightgreen
}
package "2. Collectors" {
  component "VMAgent" as vm #plum
  component "OTel Collector" as oc #orange
}
package "3. Storage" {
  database "Metrics: VictoriaMetrics" as vs
  database "Traces storage" as ts
}
ag -[hidden]right- mm
eb .[#1baf7a,bold].> app : observes from outside\nthrough kernel probes
vm -[hidden]right- oc
ag -down-> vm
ag -down-> oc
mm -down-> vm
eb -down-> vm
eb -down-> oc
vm -down-> vs
oc -down-> vs
oc -down-> ts
legend right
  Traces are always pushed to the collector.
  Metrics are always pulled (scraped) by the collector.
endlegend
@enduml
```

*Figure 1. The three layers. Arrows show where the data goes. Traces are always pushed to the collector, metrics are always pulled (scraped) by it. The OTel agent or library and Micrometer run inside the microservice's process; eBPF (Beyla) is a separate process outside it and observes the service through kernel probes. In each scenario some units are absent.*

## CPU

![CPU](summary-pictures/metrics-cpu.png)

*Figure 2. Extra CPU per request as a share of the clean service's CPU, split by who spends it.*

The agent's traces cost about 13 to 15% of the service's CPU. Adding the agent's metrics on top changes almost nothing (14.3% against 14.5% on Java, 13.4% against 12.6% on Go): metrics are a by-product of the same instrumentation. Metrics alone through the agent cost 8% on Java and 6% on Go.

eBPF costs more, and most of all on a cheap service: for the same metrics 10% on Java but 34% on Go, and for traces on Go 39% against the agent's 13%. Nearly all of it is spent inside the service's own threads (kernel time for the probes); the Beyla process itself adds a little. VMAgent and the Collector are almost invisible at this load (0.2 to 0.5 µs per request for metrics, the Collector 4 to 11 µs per request for traces).

## RAM

![RAM](summary-pictures/metrics-ram.png)

*Figure 3. Extra memory in MB. The hatched part is Beyla (its process and the kernel memory of its BPF maps).*

The agent costs memory in every process: 66 to 76 MB on Java (148 MB with traces and metrics together), 7 to 12 MB on Go. eBPF costs a fixed amount per host, not per service: about 230 MB on Java and 300 MB on Go. With many services on one host that fixed amount is shared, so eBPF memory becomes cheaper than per-process agents above roughly 40 services (measured for traces on Go, [summary.md](summary.md)).

## Latency

![Latency](summary-pictures/metrics-latency.png)

*Figure 4. Latency added to the median (p50) and to the p95, in ms, over the clean service.*

At 40% load the agent adds a few hundredths of a millisecond to the median and 0.04 to 0.06 ms to the Java p95. eBPF adds about 0.04 to 0.07 ms to the median. On Go the p95 grows with the CPU the capturing takes: +0.4 ms for the agent's traces, +0.7 ms with eBPF alone and +2.8 ms with agent traces plus eBPF metrics, where capturing takes 48% more CPU and requests start to queue. Latency follows CPU: the more the capturing takes, the closer the service is to saturation.

## Traffic

![Traffic](summary-pictures/metrics-traffic.png)

*Figure 5. Bytes per second a service sends: traces against metrics (metrics drawn at a minimum height).*

Traces are one record per span: 8 to 13 MB/s from one service. The metrics are a near-constant 0.2 to 0.3 KB/s (scrape and remote write at 30 s), 30,000 to 50,000 times less. At this load the traces decide what the collector and the network have to carry, and the metrics are noise. For an almost idle service the traces shrink in proportion to the traffic and the metrics do not; that case is measured in the next section.

## Small rates

![Small rates](summary-pictures/metrics-small-rates.png)

*Figure 6. At 1, 10, 100 and 1000 requests per second: the share of the traces in the telemetry bytes, and the CPU of the traces-only scenario against the metrics-only scenario.*

Many services are almost idle. The traces shrink in proportion to the traffic and the metrics do not, so we measured one Java and one Go service down to 1 request per second. In bytes the traces still dominate from the first request: 93% (Java) and 87% (Go) of the telemetry at 1 req/s, 99.9% at 100. The metrics are a constant 0.3 KB/s; the two are equal at about one request every 7 to 15 seconds. In CPU the traces cost 1.4 to 3 times the agent's metrics at every rate, never less, and with eBPF both cost the same, because eBPF's cost is the probes and the Beyla process (1.7 to 2.9 millicores at 1 req/s), not the signal. In absolute terms everything is small at 1 req/s: 0.3 to 5 millicores, 0.03% to 0.5% of one core, against 0.9 to 2 millicores for the idle service itself. VMAgent costs a flat 0.2 (Go) to 0.8 (Java) millicores at every rate.

![Recording against serving](summary-pictures/metrics-split.png)

*Figure 7. Where the agent's metrics cost goes (one repetition, short runs). A: the agent's code at 1000 req/s by stack, from a JFR profile (Java) and a pprof profile (Go). B: the idle service, by scrape setting. C: CPU of the service per answered scrape.*

The metrics collection has two blocks: recording the data by listening to the method calls, and answering the scraper. Under load almost all of the cost is the first block: the instrumentation hooks, context and attribute lookups are 86% (Java) to 89% (Go) of the agent's code, recording the values in the SDK instruments 4% to 8%, and answering the scraper less than 3%. Answering the scraper is a per-scrape cost that shows only at idle or with a fast scrape: about 6 to 9 ms of CPU per answered scrape in the JVM and 1.1 ms in Go. The idle Java service uses 0.67 millicores, the agent's metrics add 0.24 without a scraper and 0.54 with a 30 s scrape, VMAgent another 0.85, together 207% of the idle service; the idle Go service uses 0.01 millicores and the Go agent adds almost nothing.

## Micrometer, the agent, or both

![Micrometer against the agent: CPU](summary-pictures/metrics-micrometer.png)

*Figure 8. Java, scenario 4 (metrics only, scraped every 30 s). S4: the agent's metrics; M4: Micrometer without an agent; MO: the agent on top of Micrometer. Top: extra CPU in millicores, bottom: the same in % of the clean service. Same session for all, 2 repetitions (1 at 0 req/s).*

A Spring service often already has Micrometer. We measured the same service with Micrometer instead of the agent and with the agent on top of Micrometer. The cost of Micrometer and of the agent's metrics is the same at every rate, from 1 millicore at 1 req/s (0.8 of which is VMAgent) to 33 and 30 millicores at 1000 req/s, 8% and 7% of the clean service. Micrometer's cost is the recording (31.5 of 32.5 millicores at 1000 req/s; the profile finds 0.02% of the samples in the scrape), mostly tag handling and meter lookup done again for every request. The agent on top of Micrometer costs the sum, 65 millicores (15%), because both record every request, and it exposes the metrics twice.

![What Micrometer and the agent capture](summary-pictures/metrics-micrometer-captured.png)

*Figure 9. Metric names captured at 1000 req/s: the agent 20, Micrometer 74. Only 2 names are identical (top left), but every agent metric has a Micrometer counterpart under another name: 20 agent names match 33 of the 74 Micrometer names (bottom left). Micrometer also covers executor, Tomcat, Spring Data, Logback and disk, which the agent does not (right).*

The agent follows the OpenTelemetry semantic conventions (`http_request_method`, `http_route`, `http_response_status_code`); Micrometer has its own names and attributes (`method`, `uri`, `status`, `outcome`, `exception`). Both describe HTTP, JVM memory, GC, threads, classes, CPU and the connection pool, under different names. The agent's HTTP histogram has explicit buckets (85 series), Micrometer's timer has none (21 series). Dashboards and alerts written for one set do not work on the other; with the bridge both sets are in the store. Details and the older 40% measurements: [results.md section 2.8](results/09-metrics-capturing/results.md).

## Agent or eBPF, and when eBPF pays

![Overlap of the agent and eBPF](summary-pictures/metrics-overlap.png)

*Figure 10. What the agent and eBPF capture: metrics (left) and the attribute keys of those metrics (right).*

The two overlap on one metric only (every metric and attribute is listed in the tables at the end of this section): the request-duration histogram (Java 19 / 1 / 8 metrics, Go 11 / 1 / 7). The agent alone brings the JVM and Go runtime and the connection pool; eBPF alone brings process metrics and, in Go, SQL calls. The attributes tell the same story: the shared histogram carries the same four request attributes in Java (method, status, route, scheme) and only the method in Go, where the two sources use different semantic-convention versions for the rest. eBPF adds the identity of the process and the host (`process_pid`, `process_command`, `service_name`, `server_port`) and the SQL attributes; the agent adds runtime and pool attributes. On the shared histogram the two agree under normal load (Java within 2%; Go eBPF reads 16 to 22% higher, not explained).

The agent times a request inside the process, eBPF from the socket, so eBPF also counts the time a request waits in the thread-pool queue before the handler. Under overload the agent's latency stays flat while eBPF's rises; this comes from Grafana's demonstration and was not measured here, because our load never queued. The vendors split the work the same way: Grafana and OpenTelemetry recommend eBPF next to the SDK for baseline RED metrics and service graphs; Datadog adds eBPF for services that have no tracer and for network and security; Dynatrace uses it only for discovery and network, not for application metrics.

So, with an agent and traces already in place, eBPF buys the client's view of latency under overload, process and network metrics, and coverage of services that cannot take an agent. If none of these matters, the extra 10% (Java) or 34% (Go) of CPU buys nothing new. Details and the attribute-level comparison: [ebpf-positioning.md](results/09-metrics-capturing/ebpf-positioning.md).

Running both on the same service costs the sum of the two on Java (+18% of the service's CPU against 8% for the agent's metrics and 10% for eBPF's). On Go it costs more than the sum: +48% (against +6% and +34% alone), because the agent's metrics cost 22 to 24 µs per request instead of 10 when Beyla's probes are attached to the same service. The metrics are then exported twice, and with that much extra CPU the Go service starts to queue (p95 +3 ms).

![Agent and eBPF both capture the metrics](summary-pictures/metrics-both.png)

*Figure 11. Both capturing the metrics: measured CPU (right bar, by area) against the sum of the single sources (grey), and the latency added.*

### Captured metrics and attributes, in detail

**Java: metrics (logical names; a histogram's buckets, sum and count are one metric).**

| Metric | Agent | eBPF | Series, agent / eBPF |
|---|---|---|---|
| `http_server_request_duration_seconds` | ✔ | ✔ | 85 / 90 |
| `db_client_connections_create_time_milliseconds` | ✔ | – | 18 / – |
| `db_client_connections_idle_min` | ✔ | – | 1 / – |
| `db_client_connections_max` | ✔ | – | 1 / – |
| `db_client_connections_pending_requests` | ✔ | – | 1 / – |
| `db_client_connections_usage` | ✔ | – | 2 / – |
| `db_client_connections_use_time_milliseconds` | ✔ | – | 18 / – |
| `db_client_connections_wait_time_milliseconds` | ✔ | – | 18 / – |
| `jvm_class` | ✔ | – | 1 / – |
| `jvm_class_loaded` | ✔ | – | 1 / – |
| `jvm_class_unloaded` | ✔ | – | 1 / – |
| `jvm_cpu` | ✔ | – | 1 / – |
| `jvm_cpu_recent_utilization` | ✔ | – | 1 / – |
| `jvm_cpu_time_seconds` | ✔ | – | 1 / – |
| `jvm_gc_duration_seconds` | ✔ | – | 14 / – |
| `jvm_memory_committed_bytes` | ✔ | – | 8 / – |
| `jvm_memory_limit_bytes` | ✔ | – | 5 / – |
| `jvm_memory_used_after_last_gc_bytes` | ✔ | – | 3 / – |
| `jvm_memory_used_bytes` | ✔ | – | 8 / – |
| `jvm_thread` | ✔ | – | 6 / – |
| `http_server_request_body_size_bytes` | – | ✔ | – / 65 |
| `http_server_response_body_size_bytes` | – | ✔ | – / 65 |
| `process_cpu_time_seconds` | – | ✔ | – / 3 |
| `process_cpu_utilization` | – | ✔ | – / 3 |
| `process_disk_io_bytes` | – | ✔ | – / 2 |
| `process_memory_usage_bytes` | – | ✔ | – / 1 |
| `process_memory_virtual_bytes` | – | ✔ | – / 1 |
| `process_network_io_bytes` | – | ✔ | – / 2 |

**Java: attribute keys (labels).**

| Attribute (label key) | Agent | eBPF | Note |
|---|---|---|---|
| `http_request_method` | ✔ | ✔ | RED histogram `http_server_request_duration_seconds`; eBPF also on the body-size histograms |
| `http_response_status_code` | ✔ | ✔ | same |
| `http_route` | ✔ | ✔ | same; agent: framework template, eBPF: `routes` config |
| `url_scheme` | ✔ | ✔ | same |
| `network_protocol_version` | ✔ | – | RED histogram (HTTP version) |
| `server_address, server_port` | – | ✔ | RED and body-size histograms |
| `service_name, service_namespace` | – | ✔ | all eBPF metrics (resource identity put into labels) |
| `job, instance` | – | ✔ | all eBPF metrics (added by the scrape, the agent's `target_info` carries identity instead) |
| `process_pid, process_parent_pid, process_command, process_owner` | – | ✔ | `process_*` only |
| `host_name` | – | ✔ | `process_*` |
| `cpu_mode, disk_io_direction, network_io_direction` | – | ✔ | `process_*` |
| `jvm_gc_name, jvm_gc_action` | ✔ | – | `jvm_gc_duration` |
| `jvm_memory_type, jvm_memory_pool_name` | ✔ | – | `jvm_memory_*` |
| `jvm_thread_state, jvm_thread_daemon` | ✔ | – | `jvm_thread` |
| `pool_name, state` | ✔ | – | `db_client_connections_*` (DB pool) |
| `otel_scope_name, otel_scope_version, otel_scope_schema_url` | ✔ | – | every agent metric (instrumentation scope; the Collector adds them to eBPF text too, [collectors.md](collectors.md) §6) |

**Go: metrics (logical names; a histogram's buckets, sum and count are one metric).**

| Metric | Agent | eBPF | Series, agent / eBPF |
|---|---|---|---|
| `rpc_server_duration_milliseconds (eBPF: rpc_server_call_duration_seconds)` | ✔ | ✔ | 54 / 54 |
| `go_config_gogc_percent` | ✔ | – | 1 / – |
| `go_goroutine` | ✔ | – | 1 / – |
| `go_memory_allocated_bytes` | ✔ | – | 1 / – |
| `go_memory_allocations` | ✔ | – | 1 / – |
| `go_memory_gc_goal_bytes` | ✔ | – | 1 / – |
| `go_memory_used_bytes` | ✔ | – | 2 / – |
| `go_processor_limit` | ✔ | – | 1 / – |
| `rpc_server_request_size_bytes` | ✔ | – | 54 / – |
| `rpc_server_requests_per_rpc` | ✔ | – | 54 / – |
| `rpc_server_response_size_bytes` | ✔ | – | 54 / – |
| `rpc_server_responses_per_rpc` | ✔ | – | 54 / – |
| `db_client_operation_duration_seconds` | – | ✔ | – / 18 |
| `process_cpu_time_seconds` | – | ✔ | – / 3 |
| `process_cpu_utilization` | – | ✔ | – / 3 |
| `process_disk_io_bytes` | – | ✔ | – / 2 |
| `process_memory_usage_bytes` | – | ✔ | – / 1 |
| `process_memory_virtual_bytes` | – | ✔ | – / 1 |
| `process_network_io_bytes` | – | ✔ | – / 2 |

**Go: attribute keys (labels).**

| Attribute (label key) | Agent | eBPF | Note |
|---|---|---|---|
| `rpc_method` | ✔ | ✔ | RPC duration histogram (agent `rpc_server_duration_milliseconds`, eBPF `rpc_server_call_duration_seconds`; value `GetProduct` vs `/oteldemo.ProductCatalogService/GetProduct`) |
| `rpc_system` | ✔ | – | = eBPF `rpc_system_name` (older / newer semconv) |
| `rpc_system_name` | – | ✔ | = agent `rpc_system` |
| `rpc_grpc_status_code` | ✔ | – | = eBPF `rpc_response_status_code` (`0` vs `OK`) |
| `rpc_response_status_code` | – | ✔ | = agent `rpc_grpc_status_code` |
| `rpc_service` | ✔ | – | eBPF has it inside `rpc_method` |
| `db_system_name, db_namespace, db_operation_name, db_response_status_code, error_type` | – | ✔ | `db_client_operation_duration_seconds` (the SQL calls, 18 series) |
| `server_address, server_port, service_name, service_namespace, job, instance` | – | ✔ | all eBPF metrics |
| `process_pid, process_parent_pid, process_command, process_owner, host_name, cpu_mode, disk_io_direction, network_io_direction` | – | ✔ | `process_*` |
| `go_memory_type` | ✔ | – | `go_memory_used` |
| `otel_scope_name, otel_scope_version, otel_scope_schema_url` | ✔ | – | every agent metric |

## VMAgent or the OTel Collector for metrics

![Collectors](summary-pictures/metrics-collectors.png)

*Figure 12. One instance for 1,000 processes (about 200,000 series): CPU, memory and bytes to the store.*

Both scrape the same endpoint with the same interval, so they see the same samples. VMAgent needs 3 to 8 times less CPU, 6 to 8 times less memory and sends 1.65 to 2.8 times fewer bytes to the store (its own compressed protocol, and the Collector adds `otel_scope_*` labels). VMAgent also keeps data through a store outage by default; the Collector loses it unless the exporter is configured. Relabeling at the scrape costs the same in both. Pull and push cost the Collector the same CPU, but push moves twice the bytes. The Collector's strength is traces, which VMAgent cannot carry: the practical setup is VMAgent for metrics and the Collector for traces, side by side ([collectors.md](results/09-metrics-capturing/collectors.md)).

## Not measured yet

The recording / serving split for eBPF (the agent and Micrometer are split), repetitions of the idle runs (one repetition each), the overload case behind the latency claim, Java traces captured by eBPF; the full set of runs is a proposal ([tests.md](results/09-metrics-capturing/tests.md), section 11).
