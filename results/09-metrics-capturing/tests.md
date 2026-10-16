# Task 09 — tests: what was measured and how

*Status 2026-10-16: all tests below are done. Environment: [setup.md](setup.md). Results: [results.md](results.md) (§2 Java, §3 Go), [contracts.md](contracts.md). Scenario numbers are those of [task.md](../../plan/09-metrics-capturing/task.md). Changes of task.md: [changelog](../../plan/09-metrics-capturing/changelog.md).*

> **Scope (task.md):** Beyla is an eBPF filter only, never with its own Java agent (`OTEL_EBPF_JAVAAGENT_ENABLED=false`); in the eBPF-only scenarios (3, 6, 7, 14, 15) there is no agent at all.

## 1. Questions and the test that answers each

| # | Question | Test | Where |
|---|---|---|---|
| 1 | What do the sources expose, and how does it map to semconv 1.44? | **T1 Contract**: scrape every source (agent, Micrometer, Beyla), with 4xx / 5xx traffic | [contracts.md](contracts.md) |
| 2 | Where does eBPF sit next to the agent in the industry? | desk research | [ebpf-positioning.md](ebpf-positioning.md) |
| 3 | How much telemetry is produced (spans, attributes, series, data points, bytes per second)? | **T2 Volumetrics** | results-*.md §2 |
| 4 | What does each capture path cost the service and the stack (CPU, RAM, latency), split by area? | **T3 Cost matrix**, Java and Go | results.md §2, §3 |
| 5 | Does the store (null stub vs VictoriaMetrics) change the cost? | **T4 Storage off vs on** | results.md §2.6 |
| 6 | How do VMAgent and the OTel Collector compare for metrics: scale, interval, push, outage, relabeling, churn, targets, contention with traces? | **T5 Collector tests** (C1–C11, 86 runs, 2026-10-16) | [collectors.md](collectors.md) |

## 2. Essential performance tests

### T3 Cost matrix: the scenarios of task.md, end to end

Same load, same host, clean service as the reference of the session; the metric is **CPU per request** (cgroup CPU ÷ requests of the analysis period), extra over the clean service, summed over the service, Beyla, Collector and VMAgent.

| | Java (PetClinic, Tomcat) | Go (product-catalog, gRPC + PostgreSQL) |
|---|---|---|
| Scenarios | 1, 2, 4, 5, 6, 7, 8, 9, 10, 11 | 1–15 |
| Load | **40% = 3,440 req/s** (100% = 8,600) | **40% = 15,600 req/s** (100% = 39,000) |
| Run | 240 s warmup + 360 s measure | 120 s warmup + 240 s measure |
| Repetitions | 3, one session, interleaved | 3–4 (two sessions, scenario 8 in both as a check) |
| Agent / eBPF | OTel Java agent 2.31.1 / Beyla v3.36.0 | `otelc` v1.1.0 (OTel Go SDK compiled in) / Beyla v3.36.0 |
| Analysis period | best 5-min window, same for all variants | best 4-min window, same for all variants |
| Runs | 30 (2026-10-16 02:41–07:46), 0 failed requests | 24 gap session (2026-10-16) + 2026-10-15 campaign, 0 failed requests |

Variant names in the raw data (`raw/runs-*`): Java `s<N>` = scenario N. Go: `base` = 1; `a-t` = 2; `e-t` = 3; `a-mv` = 4; `a-mc` = 5; `e-mc` = 6; `e-mv` = 7; `a-c` = 8; `a-v` = 9; `h-c` = 10; `h-v` = 11; `x-v` = 12; `x-c` = 13; `e-v` = 14; `e-c` = 15 (a = agent, e = eBPF, h = eBPF metrics + agent traces, x = agent metrics + eBPF traces; t = traces only, m = metrics only, c = Collector, v = VMAgent).

**Paths.** Traces always go over OTLP to the OTel Collector 0.162.0 (`nop` sink). Metrics go either to the same Collector (OTLP push every 30 s, `prometheusremotewrite`) or to VMAgent (Prometheus scrape every 30 s); both end in the same remote-write stub. Scenario 8 and 10 use **one** Collector for both signals.

**Measured per run:** service CPU (user / kernel), Beyla process CPU, Collector and VMAgent CPU and memory (cgroups, minus the idle Collector of the clean runs), service RSS, Beyla cgroup memory (own part and kernel BPF maps), latency p50 / p90 / p99 (k6), spans accepted per request, remote-write requests and bytes. CPUs are pinned as in tasks 04 / 06 (service on its own vCPUs; Beyla, Collector, VMAgent and load generator on separate ones).

**Checks that make the numbers usable:** repetitions agree (Go within about 1 µs, Java 1–6 µs); scenario 8 repeated in both Go sessions agrees (22.5 vs 22.9 µs); the clean service of each session is the reference; no failed requests; Java 6.15 and Go 2.00 spans per request in every scenario with traces.

### T2 Volumetrics: what the sources produce

| Run | Service | Load | Mode | Gives |
|---|---|---|---|---|
| Java agent | PetClinic | 100 req/s | Collector with file exporters | spans, attributes, span names, metrics, data points |
| Java agent | PetClinic | 100 req/s | byte-counting OTLP sink | wire bytes of traces and metrics |
| Java Beyla (metrics only) | PetClinic | 100 req/s, 30 + 90 s | files and sink | metrics, data points, wire bytes |
| Go agent, Go Beyla | product-catalog | 1,000 req/s, 20 + 80 s | files and sink, each | spans (2.00 per request), attributes, metrics, wire bytes |
| Scrape sizes | both | in every cost run | Prometheus text, raw and gzip | series per source; VMAgent bytes per second |

Absolute flows in the reports = bytes per request × request rate (traces) and bytes per 30 s export ÷ 30 (metrics).

### T1 Contracts

Scrapes of the agent, Micrometer and Beyla (pure eBPF, no agent) at 20 / 40 / 60% load with 4xx / 5xx traffic; one row per metric with name, type, version and OTel contract version; Go agent and Beyla scraped in the Go runs. Overlap of agent and eBPF: only the HTTP histogram in Java (1 of 28 names), the RPC server histogram in Go.

### T4 Storage off vs on

`mm+otelm` with the null stub vs the full VictoriaMetrics store, 40%, 2 repetitions: the app-side cost is the same, so the null stub is used in all cost runs.

## 3. Sample apps

| App | Content | Used for |
|---|---|---|
| **clean** (Java) | actuator starter and `management.*` removed; no Micrometer jars | all agent and eBPF scenarios, `base` |
| **legacy** (Java) | the app of tasks 01–08 (actuator + Micrometer, nothing exposed) | cost of the embedded Micrometer: +4 to +5% |
| **Micrometer** (Java) | legacy + `micrometer-registry-prometheus` | contract of Micrometer, storage pair |
| product-catalog (Go) | `pc-baseline` (clean), `pc-agent` (`otelc` build) | all Go scenarios |

## 4. Earlier campaigns kept as supporting data

| Campaign | Content | Use |
|---|---|---|
| Java 2026-10-14 | `base`, `mm`, `otelm`, `tr`, `tr+otelm`, `legacy`; 20 / 40 / 60%, 1–2 reps; per-thread CPU for 1, 2, 4, 9 | cost by thread group, Micrometer cost, [results.md §2.6](results.md) |
| Java 2026-10-15 "pure" | agent / eBPF / both × VMAgent / Collector, scrape variant; 40 / 60% × 2 reps, 20% × 1 (39 runs) | the "both" setup (+16.6%), load dependence, [results.md §2.7](results.md) |
| Go 2026-10-15 | variants `base`, `a-t`, `e-t`, `a-c`, `a-v`, `e-c`, `e-v`, `h-c`, `h-v`; 20 / 30 / 40% × 3–4 reps | scenarios 2, 3, 8–11, 14, 15; load dependence, [results.md §3](results.md) |

## 5. Not measured

| Item | Note |
|---|---|
| Per-thread CPU for the 40% Java session | agent code vs application code is assumed (the clean service's CPU is constant); queued as Q1 in [status.md](../../plan/09-metrics-capturing/status.md), needs approval |
| Real trace backend and VictoriaMetrics storage | Collector drops traces (`nop`), metrics go to a stub |
| Java Beyla with its own injected agent | only noted in [ebpf-positioning.md §8](ebpf-positioning.md) |
| Native image, OBI v0.14, other loads for Java | later steps |

## 6. How to repeat

Java distro `Ubuntu-24.04`: `scripts/campaign-java-all09.sh` (matrix), `scripts/java-volumes-campaign09.sh` (volumetrics). Go distro `Ubuntu-24.04-ebpf`: `scripts/go/gaps-campaign09.sh`, `scripts/go/volumes-go-campaign09.sh`. Analysis: `scripts/analyze_go09.py <runs> <out> [--java]`, reports: `scripts/build_doc09.py java|go`. Every run needs the user's explicit approval ([status.md](../../plan/09-metrics-capturing/status.md)).
