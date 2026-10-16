# Task 09 — Java: the scenarios of task.md, side by side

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

## Answer first: the scenarios side by side, split by area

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
| 10 | eBPF metrics + agent traces (Collector) | +70.5 (+42 / +29) | (included, not separable) | +9.8 | +11.9 | **+92.2** (24.1%) | +63 / Beyla 233 (55) / coll. +18 | +0.063 / +0.208 | 8.4 MB/s | 471 B/s | 467 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | +66.3 (+38 / +28) | (included, not separable) | +6.8 | +11.7 | **+84.8** (22.1%) | +66 / Beyla 228 (50) / coll. +28 | +0.059 / +0.186 | 8.4 MB/s | 110 B/s | 164 B/s |

![Java areas](images/results-java-areas.png)

*Figure 1. Scenario numbers of task.md on the x axis. Top row: CPU per request by area (the clean service's CPU in grey, the agent in blue, eBPF in green: solid = probes in the service's threads (S3, S6, S7, S14, S15 have no agent), hatched = Beyla's process, the collector and VMAgent in orange), extra memory by area (solid green = Beyla's own memory, hatched green = kernel memory of its BPF maps), baseline latency with what is added on top (p50 and p99). Bottom row: the two data flows and how to read them. Where agent and eBPF are both in a scenario, the blue service segment includes the kernel time of the eBPF probes (see the user / kernel split in the table).*

**Data flow 1 vs data flow 2.** Flow 1 is the traces: what the traces source sends to the Collector over OTLP; traces are one record per span, so they are the bulk of the telemetry, and the Collector drops them (nop sink). Flow 2 is the metrics, in bytes per second and much smaller: the solid bar is what the metrics source sends (OTLP push to the Collector, or the Prometheus scrape by VMAgent), the hatched bar is what the Collector or VMAgent forwards to the store by remote write. The baseline produces no telemetry.


**Takeaways**

- Metrics on top of agent traces are almost free: S8 +55.4 vs S2 +53.9 µs per request (difference +1.4).
- eBPF metrics cost about the same alone (S6 +38.9) and on top of agent traces (S10 − S8 = +36.8); agent metrics alone cost S5 +32.6.
- VMAgent vs Collector as the metrics path changes the end-to-end CPU by -0.2 µs (S4 − S5): the path is not the driver, the source is.
## 1. Comparisons between scenarios (end-to-end CPU, µs per request)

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

*Figure 2. End-to-end extra CPU per request: one group per scenario, one bar per repetition (shades of blue), black line = mean.*

## 2. Volumetrics: what the sources produce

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

## 3. Caveats

- One application, one host (WSL2); 240 s warmup + 360 s measure; extra CPU is measured against the clean service of the same session; the collector is a `nop` sink for the traces and the metrics go to a remote-write stub, so the cost of a real trace backend or of VictoriaMetrics is not included.
- Memory: the service's RSS (the clean service's RSS includes the pre-touched heap in Java), collector memory is the cgroup of the collector process(es) minus the idle collector of the clean-service runs, Beyla's memory is its cgroup (own memory plus the kernel memory of its BPF maps).
- Where only eBPF is in a scenario, Beyla runs as an eBPF filter: no Java agent is injected (`OTEL_EBPF_JAVAAGENT_ENABLED=false`).