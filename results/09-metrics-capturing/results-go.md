# Task 09 — Go: scenarios 1, 2, 3, 4, 5, 8, 10, 12, 14

*Scenarios of [task.md](../../plan/09-metrics-capturing/task.md), Go service (product-catalog: gRPC + PostgreSQL), same format as [results-java.md](results-java.md). 30% load (11,700 req/s), end to end: service, eBPF process and collector. Measured in the Go campaign of 2026-10-15 (all variants interleaved, 4 repetitions, 120 + 240 s); scenarios 4, 5 and 12 have no measurements yet.*

| # | Mode | Metrics captured by | Metrics collected by | Traces captured by | Traces collected by | Measured |
|---|---|---|---|---|---|---|
| 1 | baseline | none | none | none | none | n=4 |
| 2 | agent traces | none | none | agent | otel-collector | n=4 |
| 3 | eBPF traces | none | none | eBPF | otel-collector | n=4 |
| 4 | agent metrics | agent | vmagent | none | none | **not measured** |
| 5 | agent metrics | agent | otel-collector | none | none | **not measured** |
| 8 | agent metrics + traces | agent | otel-collector | agent | otel-collector | n=4 (ONE collector for both signals) |
| 10 | eBPF metrics + agent traces | eBPF | otel-collector | agent | otel-collector | n=4 (ONE collector for both signals) |
| 12 | agent metrics + eBPF traces | agent | otel-collector | eBPF | otel-collector | **not measured** |
| 14 | eBPF metrics + traces | eBPF | otel-collector | eBPF | otel-collector | n=4 (ONE collector for both signals) |

## Answer first: the scenarios side by side, split by area

| | 1. Baseline | 2. Agent: traces | 3. eBPF: traces | 8. Agent: metrics + traces | 10. eBPF metrics + agent traces | 14. eBPF: metrics + traces |
|---|---|---|---|---|---|---|
| **CPU per request, µs** | | | | | | |
| Baseline: the service itself (user + kernel) | 208 (103 + 104) | 208 (103 + 104) | 208 (103 + 104) | 208 (103 + 104) | 208 (103 + 104) | 208 (103 + 104) |
| Agent hooks / eBPF probes: extra in the service (user / kernel) | – | +21.3 (+29 / -7) | +54.4 (-11 / +65) | +23.5 (+32 / -8) | +77.5 (+12 / +65) | +53.7 (-10 / +64) |
| eBPF process (Beyla) | – | – | +15.5 | – | +14.3 | +20.6 |
| Collector process | – | +3.8 | +3.1 | +3.8 | +3.9 | +3.2 |
| **End to end extra (% of the clean service)** | – | **+25.1** (12.1%) | **+73.0** (35.1%) | **+27.3** (13.2%) | **+95.7** (46.1%) | **+77.6** (37.4%) |
| **RAM, MB** | | | | | | |
| Baseline: service RSS | 27 | 27 | 27 | 27 | 27 | 27 |
| Agent: extra RSS of the service | – | +10 | +0 | +11 | +10 | +0 |
| eBPF: Beyla cgroup (of it its own memory; the rest is kernel memory of the BPF maps) | – | – | 304 (57) | – | 302 (56) | 306 (59) |
| Collector: extra memory (cgroup) | – | +10 | +20 | +11 | +11 | +19 |
| **Latency, ms** | | | | | | |
| Baseline: p50 / p90 / p99 | 0.538 / 0.734 / 1.035 | 0.538 / 0.734 / 1.035 | 0.538 / 0.734 / 1.035 | 0.538 / 0.734 / 1.035 | 0.538 / 0.734 / 1.035 | 0.538 / 0.734 / 1.035 |
| Agent / eBPF: added p50 / p90 / p99 | – | +0.017 / +0.060 / +0.326 | +0.048 / +0.128 / +0.602 | +0.019 / +0.063 / +0.364 | +0.119 / +0.606 / +1.817 | +0.047 / +0.125 / +0.612 |
| Collector: added | – | 0 (off the request path) | 0 (off the request path) | 0 (off the request path) | 0 (off the request path) | 0 (off the request path) |
| **Telemetry produced** | | | | | | |
| Spans per request → spans per second at 30% load (11,700 req/s) | 0 | 2.00 → 23,400 | 2.00 → 23,400 | 2.00 → 23,400 | 2.00 → 23,400 | 2.00 → 23,400 |
| Traces on the wire | 0 | not measured | not measured | not measured | not measured | not measured |
| Metrics from the source, per 30 s | 0 | 0 | 0 | 23 OTLP data points (bytes not measured) | 30 OTLP data points (bytes not measured) | 28 OTLP data points (bytes not measured) |
| Onward to the store (remote write, bytes per second) | 0 | 0 | 0 | 343 B/s | 262 B/s | 214 B/s |

![Go areas](images/results-go-areas.png)

*Figure 1. Top row: CPU per request by area (the clean service's CPU in grey, the agent in blue, Beyla's process hatched green, the collector in orange; axis starts at 150), extra memory by area, baseline latency with what the agent or eBPF adds on top (p50 and p99). Bottom row: the two data flows and how to read them. Scenarios 4, 5, 12 are not measured and not drawn.*

**Data flow 1 vs data flow 2.** Flow 1 is the traces: spans per second that reach the Collector (2 per request); the wire bytes of the Go traces were not measured (for Java they are 2.4 KB per request). Flow 2 is the metrics, in bytes per second: hatched is what the Collector forwards to the store (remote write); the OTLP bytes the sources push were not measured. The baseline produces no telemetry.

- **eBPF traces (S3) cost 2.9 times the agent's traces (S2):** +73 against +25 µs per request. The agent's 21 µs are in-process work; eBPF's 54 µs are in the service's threads (+65 µs kernel, -11 µs user) plus 15 µs in Beyla; Beyla holds 304 MB (57 MB its own, the rest kernel memory of the BPF maps).
- **Metrics on top of traces are cheap:** agent +2.2 µs (S8 against S2), eBPF +4.6 µs (S14 against S3).
- **The hybrid (S10: eBPF metrics + agent traces) is the most expensive:** +96 µs (+46%), because the eBPF probes cost the same whatever they export and the agent's traces come on top; its p99 grows by 1.82 ms.

## 1. CPU in more detail

### The service's CPU use and why the tail grows

| | 1. Baseline | 2. Agent: traces | 3. eBPF: traces | 8. Agent: metrics + traces | 10. eBPF metrics + agent traces | 14. eBPF: metrics + traces |
|---|---|---|---|---|---|---|
| Service CPU, cores of the 4 available (11,700 req/s) | 2.43 | 2.68 | 3.07 | 2.71 | 3.34 | 3.06 |
| p99 latency, ms | 1.04 | 1.36 | 1.64 | 1.40 | 2.85 | 1.65 |

The agent's work is user time in the service; eBPF's is kernel time in the service's own threads (the probes run on every socket event), and its user time is lower than the baseline's. The service is the more loaded the more CPU the instrumentation takes, and the p99 follows the CPU use. Per-thread CPU was not recorded in the Go campaign.

## 2. Volumetrics: what is produced

| | Value | Source |
|---|---|---|
| Spans per request, agent and eBPF alike | 2.00 (gRPC server + SQL) | spans accepted by the Collector / requests |
| Spans per second at 30% load | 23,400 | |
| Attributes per span, wire bytes of traces | **not measured** | |
| Agent metrics: series in a Prometheus scrape | 281 | `scrape-otel.txt` of the 30% runs |
| eBPF metrics: series in a Prometheus scrape | 88 (132 next to the agent, which adds Beyla's view of the agent's own OTLP export; scrape of the VMAgent variants of the same campaign) | `scrape-ebpf.txt` |
| OTLP data points per 30 s export: agent (S8) / eBPF metrics + agent traces (S10) / eBPF (S14) | 23 / 30 / 28 | collector counters / (run length / 30 s) |
| Remote write to the store, bytes per second | S8 343 B/s, S10 262 B/s, S14 214 B/s | stub counters |

## 3. What metrics add on top of traces

Per repetition (the scenarios ran interleaved): agent, S8 − S2 = +2.4, +1.7, +2.4, +2.3 µs (mean +2.2, sd 0.3); eBPF, S14 − S3 = +6.5, +4.8, +2.7, +4.5 µs (mean +4.6, sd 1.5).

![Noise](images/results-go-noise.png)

*Figure 2. End-to-end extra CPU per request in every repetition at 30% load.*

The differences have the same sign in every repetition and the repetitions agree within about 1 µs, so in Go (unlike in the Java campaign) the cost of metrics on top of traces is resolved: about 2 µs for the agent and 5 µs for eBPF (Beyla's metrics export).

## 4. What is missing

| Scenario | Missing | Note |
|---|---|---|
| 4, 5 | agent metrics without traces (VMAgent, Collector) | two Go variants; the harness exists |
| 12 | agent metrics with eBPF traces (one Collector) | Beyla traces next to the agent's metrics on the agent build |
| all | wire bytes and attributes of the Go traces; OTLP bytes of the Go metrics | counted with a byte-counting sink and a file exporter, as for Java |

No measurement for these has been started; each needs your approval.

## 5. Caveats

- One service, one host (WSL2); 120 + 240 s runs (task 06: this length reproduced its 15 + 15 min result within 0.3%); 4 repetitions at 30% load; scenario 10 is the hybrid variant `h-c`, scenario 14 is `e-c`, scenario 8 is `a-c` of the campaign.
- The collector is a `nop` sink for the traces and the metrics go to a remote-write stub: the cost of a real trace backend or of VictoriaMetrics is not included.
- Beyla runs with the settings of task 06 (SQL text attribute for traces); its BPF map memory is not configurable. Next to the agent (scenario 10) Beyla also reports the agent's own OTLP export as `http_client_*` series.
- The analysis period (RSS-flat rule) needed the relaxed tolerance of 45 MB at all levels; other loads (20%, 40%) are in [results.md](results.md) section 7.