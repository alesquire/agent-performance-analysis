---
title: Metrics and traces capturing, what it costs and what to use
role: management summary of task 09 (metrics capturing) for a Java and a Go service; article form, figures for CPU, RAM, latency, traffic and collectors; links to the detailed reports
task: 09-metrics-capturing
covers: [architecture extractors / collectors / storage, CPU RAM latency traffic of agent vs eBPF (Beyla) for traces and metrics, VMAgent vs OTel Collector, when eBPF pays, what is not measured yet]
keywords: [OTel agent, Beyla, eBPF, VMAgent, OTel Collector, VictoriaMetrics, RED metrics, scrape, remote write, Java, Go]
related: [results/09-metrics-capturing/results.md, results/09-metrics-capturing/collectors.md, results/09-metrics-capturing/ebpf-positioning.md, summary.md]
---

# Metrics and traces capturing: what it costs and what to use

*2026-10-17. Details: [results.md](results/09-metrics-capturing/results.md) · [collectors.md](results/09-metrics-capturing/collectors.md) · [ebpf-positioning.md](results/09-metrics-capturing/ebpf-positioning.md).*

## Summary

If the agent already sends traces, its metrics cost nothing extra: the same instrumentation does both. What costs is the volume of traces, which is tens of thousands of times the volume of metrics at the load we measured. eBPF gives the same request metrics from outside the service, but it costs 10% more CPU on Java and 34% on Go, and about 230 to 300 MB of memory per host. It pays back only where an agent cannot be installed, or for the few things only the kernel sees. For collecting metrics VMAgent is much lighter than the OTel Collector; the Collector stays for traces. Small request rates, where metrics may matter more, are not measured yet.

## What we compared

One Java service (Spring PetClinic) and one Go service (a gRPC product catalog) under a constant load of 40% of their capacity (3,440 and 15,600 requests per second). Traces and metrics are captured by the OpenTelemetry agent (or library) or by eBPF (Grafana Beyla, as a pure eBPF filter without a Java agent). Metrics are always scraped, by VMAgent or by the OTel Collector. The numbers below are the extra cost over the same service without any capturing.

```plantuml
@startuml
skinparam componentStyle rectangle
skinparam defaultFontSize 11
skinparam shadowing false
package "1. Extractors" {
  component "OTel agent / library" as ag #lightblue
  component "eBPF (Beyla)" as eb #lightgreen
  component "Micrometer (Java)" as mm #lightgray
}
package "2. Collectors" {
  component "VMAgent" as vm #plum
  component "OTel Collector" as oc #orange
}
package "3. Storage" {
  database "Metrics: VictoriaMetrics" as vs
  database "Traces storage" as ts
}
ag -down-> vm : metrics (scrape)
ag -down-> oc : metrics (scrape), traces (OTLP)
eb -down-> vm : metrics (scrape)
eb -down-> oc : metrics (scrape), Go traces (OTLP)
mm -down-> vm : metrics (scrape)
vm -down-> vs : remote write
oc -down-> vs : remote write
oc -down-> ts : traces
@enduml
```

*Figure 1. The three layers. In each scenario some units are absent.*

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

Traces are one record per span: 8 to 13 MB/s from one service. The metrics are a near-constant 0.2 to 0.3 KB/s (scrape and remote write at 30 s), 30,000 to 50,000 times less. At this load the traces decide what the collector and the network have to carry, and the metrics are noise. For an almost idle service at 1 to 100 requests per second the traces shrink in proportion and the metrics do not; that case is not measured yet.

## Agent or eBPF, and when eBPF pays

![Overlap of the agent and eBPF](summary-pictures/metrics-overlap.png)

*Figure 6. What the agent and eBPF capture: metrics (left) and the attribute keys of those metrics (right).*

The two overlap on one metric only (every metric and attribute is listed in the tables at the end of this section): the request-duration histogram (Java 19 / 1 / 8 metrics, Go 11 / 1 / 7). The agent alone brings the JVM and Go runtime and the connection pool; eBPF alone brings process metrics and, in Go, SQL calls. The attributes tell the same story: the shared histogram carries the same four request attributes in Java (method, status, route, scheme) and only the method in Go, where the two sources use different semantic-convention versions for the rest. eBPF adds the identity of the process and the host (`process_pid`, `process_command`, `service_name`, `server_port`) and the SQL attributes; the agent adds runtime and pool attributes. On the shared histogram the two agree under normal load (Java within 2%; Go eBPF reads 16 to 22% higher, not explained).

The agent times a request inside the process, eBPF from the socket, so eBPF also counts the time a request waits in the thread-pool queue before the handler. Under overload the agent's latency stays flat while eBPF's rises; this comes from Grafana's demonstration and was not measured here, because our load never queued. The vendors split the work the same way: Grafana and OpenTelemetry recommend eBPF next to the SDK for baseline RED metrics and service graphs; Datadog adds eBPF for services that have no tracer and for network and security; Dynatrace uses it only for discovery and network, not for application metrics.

So, with an agent and traces already in place, eBPF buys the client's view of latency under overload, process and network metrics, and coverage of services that cannot take an agent. If none of these matters, the extra 10% (Java) or 34% (Go) of CPU buys nothing new. Details and the attribute-level comparison: [ebpf-positioning.md](results/09-metrics-capturing/ebpf-positioning.md).

Running both on the same service costs the sum of the two on Java (+18% of the service's CPU against 8% for the agent's metrics and 10% for eBPF's). On Go it costs more than the sum: +48% (against +6% and +34% alone), because the agent's metrics cost 22 to 24 µs per request instead of 10 when Beyla's probes are attached to the same service. The metrics are then exported twice, and with that much extra CPU the Go service starts to queue (p95 +3 ms).

![Agent and eBPF both capture the metrics](summary-pictures/metrics-both.png)

*Figure 7. Both capturing the metrics: measured CPU (right bar, by area) against the sum of the single sources (grey), and the latency added.*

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

*Figure 8. One instance for 1,000 processes (about 200,000 series): CPU, memory and bytes to the store.*

Both scrape the same endpoint with the same interval, so they see the same samples. VMAgent needs 3 to 8 times less CPU, 6 to 8 times less memory and sends 1.65 to 2.8 times fewer bytes to the store (its own compressed protocol, and the Collector adds `otel_scope_*` labels). VMAgent also keeps data through a store outage by default; the Collector loses it unless the exporter is configured. Relabeling at the scrape costs the same in both. Pull and push cost the Collector the same CPU, but push moves twice the bytes. The Collector's strength is traces, which VMAgent cannot carry: the practical setup is VMAgent for metrics and the Collector for traces, side by side ([collectors.md](results/09-metrics-capturing/collectors.md)).

## Not measured yet

Small request rates (1, 10, 100 per second, where metrics may weigh as much as traces) are planned, not run ([tests.md](results/09-metrics-capturing/tests.md), section 9).
