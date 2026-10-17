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
| 5 | Does the store (null stub vs VictoriaMetrics) change the cost? | **T4 Storage off vs on** | results.md §2.8 |
| 6 | How do VMAgent and the OTel Collector compare for metrics: scale, interval, push, outage, relabeling, churn, targets, contention with traces? | **T5 Collector tests** (C1–C11, 86 runs, 2026-10-16; diagnostic D1 of the remote-write payloads, 6 runs, 2026-10-17) | [collectors.md](collectors.md) |
| 7 | Push against pull of the Collector, hardware and network traffic (item 5) | **T6** (Java session of 2026-10-17, counting proxies) | results.md §2.4 |

## 2. Essential performance tests

### T3 Cost matrix: the scenarios of task.md, end to end

Same load, same host, clean service as the reference of the session; the metric is **CPU per request** (cgroup CPU ÷ requests of the analysis period), extra over the clean service, summed over the service, Beyla, Collector and VMAgent.

| | Java (PetClinic, Tomcat) | Go (product-catalog, gRPC + PostgreSQL) |
|---|---|---|
| Scenarios | 1, 2, 4, 5, 6, 7, 8, 9, 10, 11 (+ push variants of item 5) | 1–15 |
| Load | **40% = 3,440 req/s** (100% = 8,600) | **40% = 15,600 req/s** (100% = 39,000) |
| Run | 240 s warmup + 360 s measure | 120 s warmup + 240 s measure |
| Repetitions | 3, one session of 2026-10-17, 15 variants interleaved | 3–4 (three sessions: 2026-10-15 campaign, 2026-10-16 gap session, 2026-10-17 pull session) |
| Agent / eBPF | OTel Java agent 2.31.1 / Beyla v3.36.0 | `otelc` v1.1.0 (OTel Go SDK compiled in) / Beyla v3.36.0 |
| Analysis period | best 5-min window, same for all variants | best 4-min window, same for all variants |
| Runs | 45 (2026-10-17 01:52–09:29), 0 failed requests | 24 pull session (2026-10-16 23:22 – 2026-10-17 01:51) + 24 gap session + 2026-10-15 campaign, 0 failed requests |

Variant names in the raw data (`raw/runs-*`): Java `s<N>` = scenario N. Go: `base` = 1; `a-t` = 2; `e-t` = 3; `a-mv` = 4; `a-mc` = 5; `e-mc` = 6; `e-mv` = 7; `a-c` = 8; `a-v` = 9; `h-c` = 10; `h-v` = 11; `x-v` = 12; `x-c` = 13; `e-v` = 14; `e-c` = 15 (a = agent, e = eBPF, h = eBPF metrics + agent traces, x = agent metrics + eBPF traces; t = traces only, m = metrics only, c = Collector, v = VMAgent).

**Paths.** Traces always go over OTLP to the OTel Collector 0.162.0 (`nop` sink). **Metrics are scraped in every scenario** (task.md): by VMAgent or by the Collector's `prometheus` receiver, same endpoint, interval (30 s) and timeout (10 s); both end in the same remote-write stub. The push mode (the agent or Beyla pushes OTLP to the Collector) exists only in the item-5 variants. Scenario 8 and 10 use **one** Collector for both signals.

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
| Java 2026-10-14 | `base`, `mm`, `otelm`, `tr`, `tr+otelm`, `legacy`; 20 / 40 / 60%, 1–2 reps; per-thread CPU for 1, 2, 4, 9 | cost by thread group, Micrometer cost, [results.md §2.8](results.md) |
| Java 2026-10-15 "pure" | agent / eBPF / both × VMAgent / Collector, scrape variant; 40 / 60% × 2 reps, 20% × 1 (39 runs) | the "both" setup (+16.6%), load dependence, [results.md §2.9](results.md) |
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


## 7. All Collector scenarios in scrape mode, and push vs pull (task.md item 5) — done 2026-10-16 / 17

**Why.** task.md now requires that in every scenario VMAgent and the Collector collect metrics **by scraping**; the microservice (agent) or Beyla must not push to the Collector. The 2026-10-16 sessions used OTLP push for the Collector scenarios (Java 5, 6, 8, 10; Go 5, 6, 8, 10, 13, 15), see the disclaimer in [results.md](results.md) §1. Item 5 asks for a dedicated hardware and network-traffic comparison of the Collector in push and pull mode, on Java, metrics only.

**What changes in the harness (preparation, no measurement):**
- Java: `COLL=otelcol-scrape` exists for the metrics-only Collector (scenarios 5, 6); new `otelcol-one-scrape` for scenarios 8 and 10 (one Collector: traces by OTLP, metrics by the `prometheus` receiver scraping the agent's `:9464` or Beyla's `:9400`, same interval and timeout as VMAgent, remote write to the same stub).
- Go: the same receiver in the one Collector for `a-c`, `e-c`, `h-c`, `a-mc`, `e-mc`, `x-c`; new variant names with suffix `p` (pull): `a-mcp`, `e-mcp`, `x-cp`, `a-cp`, `e-cp`, `h-cp`. The scrape configuration of VMAgent and Collector is generated from the same list of targets and interval, and checked identical by a script (answers question 1 of task.md).
- **Network traffic:** the host has no `nft`, `iptables` or `tcpdump`, and `lo` counters cannot be split by port. For item 5 a small counting proxy in front of each endpoint (scrape endpoint, OTLP endpoint, remote-write stub) counts HTTP bytes (headers and body, as sent: gzip or not) per direction and request. TCP / IP headers are not counted (estimated at about 66 bytes per packet). The proxy is used in separate short runs without CPU measurement, so it does not disturb the cost runs.
- Smoke of every new variant (60 + 60 s) and of the proxy.

**Runs.** Load as before: Java 40% (3,440 req/s), 240 + 360 s; Go 40% (15,600 req/s), 120 + 240 s; 3 repetitions, interleaved.

| Block | Content | Runs | Hours |
|---|---|---|---|
| **P0** | Preparation and smokes (above) | short | 1.5 |
| **R1 Go, scrape** | `base` and the six Collector variants in scrape mode (scenarios 5, 6, 8, 10, 13, 15) plus the control `a-v` (scenario 9); the VMAgent scenarios 4, 7, 11, 12, 14 are reused (they already scrape; the Go repetitions agree within about 1 µs and scenario 8 matched across sessions) | 8 variants × 3 = 24 | 2.6 |
| **R2 Java, scrape, one session** | scenarios 1, 2, 4, 5, 6, 7, 8, 9, 10, 11 with the Collector scenarios (5, 6, 8, 10) in scrape mode; all ten rerun so that VMAgent and Collector are compared inside one session (the clean Java service moves by about 5 µs between sessions) | 10 × 3 = 30 | 5.2 |
| **R3 Java, push vs pull (item 5), metrics only** | in the same session as R2: Collector **push** counterparts of scenarios 5 and 6 (`s5p` agent, `s6p` Beyla; the pull and VMAgent partners are S5, S6, S4, S7 of R2) and a 5 s interval amplification for the agent (VMAgent pull, Collector pull, Collector push at 5 s: `s4i5`, `s5i5`, `s5pi5`) | 5 variants × 3 = 15 | 2.6 |
| **N Java, network traffic (item 5)** | counting proxies, idle service (the volume does not depend on load), 3 min after a 1 min warmup: agent push / pull→Collector / pull→VMAgent and Beyla push / pull→Collector / pull→VMAgent at 30 s, agent three modes at 5 s; scrape, push and remote-write bytes per interval | 9, 1 repetition | 0.9 |
| | **Total** | 78 runs | **12.8 h** |
| | Buffer | | 0.5 h |

**What each block answers:**
- R1 and R2: scenarios 4 to 15 of task.md as asked (all in pull mode), with the clean-service reference of the same session; the data-flow chart then compares like with like (same scrape endpoint, same gzip).
- R3 + N: for the Collector, push against pull in CPU (service, source process, Collector), memory, bytes on the wire (source → Collector, Collector → store) and what the source costs when it pushes versus when it is scraped; the 5 s interval amplifies per-export costs that are below the noise at 30 s.

**Order and cut rule.** P0, R1, R2, R3, N. If time is short, N and the 5 s variants go first, then the second and third repetition of R3; R1 and R2 are the answer to the scenario table and stay whole. A shorter option that keeps the scenario table: P0 + R1 + R2 = 9.3 h, with R3 and N in a second window of 3.5 h.

**Needs your approval:** the whole set (about 13 h) or the two windows (9.3 h + 3.5 h); the counting proxies in the repository; the order. Nothing is started.

**Result of the execution.** P0 smokes passed; R1 (24 Go runs), R2 + R3 (45 Java runs) and the network runs finished without a failed run. The network runs were done twice: the first set (idle service, `raw/net-java-idle.json`) was too small in volume because an idle service has no HTTP route series yet, so the set was repeated under 100 req/s (`raw/net-java.json`). The extra diagnostic D1 (VMAgent in both protocols and the Collector scraping the same saved scrape text of the agent and of Beyla, the stub decoding the payloads, `raw/diag-d1/`) explains the larger remote write of the Collector ([collectors.md §6](collectors.md)). Results: [results.md](results.md) §2 (Java), §3 (Go), §2.4 (push against pull and network traffic).

## 8. Expected runs (NOT approved, NOT started: each needs the user's explicit go)

| # | Run | Why | Size |
|---|---|---|---|
| E1 | **Double capture of metrics**: agent metrics (`otel.metrics.exporter=prometheus`) **and** eBPF metrics in the same service, no traces, scraped by VMAgent; Java at 40% (240 + 360 s) and Go at 40% (120 + 240 s); 3 repetitions each, interleaved with the clean and single-source scenarios of the same session | In all scrape-mode scenarios the agent's metrics are off whenever eBPF captures metrics (Java S6, S7, S10, S11; Go `h-*`). The only measurement with both is Java in the older push campaign ([results.md §2.9](results.md): +63 µs, about the sum of both; 2 repetitions, push, no Go). Answers: does double capture cost the sum in scrape mode, and the same on Go | 6 runs, about 1.2 h (estimate at about 12 min per run) |
| E2 | Gap block for 1,000 processes per instance (collectors.md section 1.5): 1,000 targets of 200 series, heavy relabeling, outage and churn at 200,000 series, traces at 100,000 to 600,000 spans/s | the conclusion rests on at most 100 targets and two kinds of relabel rule | 24 runs, about 3.9 h |
| E3 | Overload run (arrival rate above capacity, queue in the thread pool) with agent and eBPF RED side by side, Java and Go | the queue-time difference between the agent's and eBPF's latency ([ebpf-positioning.md](ebpf-positioning.md) section 10) is a vendor claim; our 40% load never queued | to be sized |
