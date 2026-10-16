# Task 09 — Go: the scenarios of task.md, side by side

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

## Answer first: the scenarios side by side, split by area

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
| 10 | eBPF metrics + agent traces (Collector) | +66.8 (+6 / +61) | (included, not separable) | +14.8 | +4.0 | **+85.6** (50.8%) | +12 / Beyla 303 (56) / coll. +13 | +0.409 / +4.118 | 11.5 MB/s | 277 B/s | 263 B/s |
| 11 | eBPF metrics (VMAgent) + agent traces | +67.6 (+6 / +62) | (included, not separable) | +12.3 | +4.0 | **+83.9** (49.8%) | +12 / Beyla 300 (54) / coll. +18 | +0.386 / +3.813 | 11.5 MB/s | 80 B/s | 116 B/s |
| 12 | agent metrics (VMAgent) + eBPF traces | +67.4 (-3 / +71) | (included, not separable) | +17.0 | +3.2 | **+87.6** (52.0%) | +10 / Beyla 307 (60) / coll. +30 | +0.417 / +4.513 | 12.8 MB/s | 96 B/s | 139 B/s |
| 13 | agent metrics (Collector) + eBPF traces | +66.7 (-4 / +70) | (included, not separable) | +16.8 | +3.2 | **+86.8** (51.4%) | +10 / Beyla 307 (60) / coll. +24 | +0.397 / +4.370 | 12.8 MB/s | 317 B/s | 268 B/s |
| 14 | eBPF metrics (VMAgent) + eBPF traces | – | +46.4 (-13 / +59) | +18.9 | +3.2 | **+68.4** (40.6%) | +1 / Beyla 306 (59) / coll. +29 | +0.072 / +1.221 | 12.8 MB/s | 62 B/s | 98 B/s |
| 15 | eBPF metrics + traces (Collector) | – | +47.3 (-13 / +60) | +20.9 | +3.2 | **+71.4** (42.3%) | +1 / Beyla 307 (60) / coll. +24 | +0.076 / +1.235 | 12.8 MB/s | 277 B/s | 214 B/s |

![Go areas](images/results-go-areas.png)

*Figure 1. Scenario numbers of task.md on the x axis. Top row: CPU per request by area (the clean service's CPU in grey, the agent in blue, eBPF in green: solid = probes in the service's threads (S3, S6, S7, S14, S15 have no agent), hatched = Beyla's process, the collector and VMAgent in orange), extra memory by area (solid green = Beyla's own memory, hatched green = kernel memory of its BPF maps), baseline latency with what is added on top (p50 and p99). Bottom row: the two data flows and how to read them. Where agent and eBPF are both in a scenario, the blue service segment includes the kernel time of the eBPF probes (see the user / kernel split in the table).*

**Data flow 1 vs data flow 2.** Flow 1 is the traces: what the traces source sends to the Collector over OTLP; traces are one record per span, so they are the bulk of the telemetry, and the Collector drops them (nop sink). Flow 2 is the metrics, in bytes per second and much smaller: the solid bar is what the metrics source sends (OTLP push to the Collector, or the Prometheus scrape by VMAgent), the hatched bar is what the Collector or VMAgent forwards to the store by remote write. The baseline produces no telemetry.


**Takeaways**

- Metrics on top of agent traces are almost free: S8 +22.9 vs S2 +21.3 µs per request (difference +1.6).
- eBPF metrics cost about the same alone (S6 +60.4) and on top of agent traces (S10 − S8 = +62.7); agent metrics alone cost S5 +10.2.
- VMAgent vs Collector as the metrics path changes the end-to-end CPU by +0.1 µs (S4 − S5): the path is not the driver, the source is.
- eBPF traces vs agent traces: S3 +65.4 vs S2 +21.3 µs per request.
## 1. Comparisons between scenarios (end-to-end CPU, µs per request)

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

*Figure 2. End-to-end extra CPU per request: one group per scenario, one bar per repetition (shades of blue), black line = mean.*

## 2. Volumetrics: what the sources produce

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

## 3. Caveats

- One application, one host (WSL2); 120 s warmup + 240 s measure; extra CPU is measured against the clean service of the same session; the collector is a `nop` sink for the traces and the metrics go to a remote-write stub, so the cost of a real trace backend or of VictoriaMetrics is not included.
- Memory: the service's RSS (the clean service's RSS includes the pre-touched heap in Java), collector memory is the cgroup of the collector process(es) minus the idle collector of the clean-service runs, Beyla's memory is its cgroup (own memory plus the kernel memory of its BPF maps).
- Where only eBPF is in a scenario, Beyla runs as an eBPF filter: no Java agent is injected (`OTEL_EBPF_JAVAAGENT_ENABLED=false`).