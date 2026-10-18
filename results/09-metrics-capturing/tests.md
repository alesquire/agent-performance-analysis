---
title: "Task 09 tests: what was measured and how"
role: "list of the tests of task 09 with the question each answers, the sessions run, the method, the not-measured list, and the expected runs (E1 and E2) with their plans"
task: 09-metrics-capturing
covers: [T1 contracts, T2 volumetrics, T3 cost matrix, T4 storage, scrape-mode rerun, push vs pull, small rates plan, both-capture plan]
keywords: [tests, sessions, method, plan, runs]
related: [results.md, setup.md, coverage.md]
---

# Task 09 — tests: what was measured and how

*Status 2026-10-16: all tests below are done. Environment: [setup.md](setup.md). Results: [results.md](results.md) (§2 Java, §3 Go), [contracts.md](contracts.md). Scenario numbers are those of [task.md](../../plan/09-metrics-capturing/task.md). Changes of task.md: [changelog](../../plan/09-metrics-capturing/changelog.md).*

> **Scope (task.md):** Beyla is an eBPF filter only, never with its own Java agent (`OTEL_EBPF_JAVAAGENT_ENABLED=false`); in the eBPF-only scenarios (3, 6, 7, 14, 15) there is no agent at all.

## Contents

- [1. Questions and the test that answers each](#1-questions-and-the-test-that-answers-each)
- [2. Essential performance tests](#2-essential-performance-tests)
  - [T3 Cost matrix: the scenarios of task.md, end to end](#t3-cost-matrix-the-scenarios-of-taskmd-end-to-end)
  - [T2 Volumetrics: what the sources produce](#t2-volumetrics-what-the-sources-produce)
  - [T1 Contracts](#t1-contracts)
  - [T4 Storage off vs on](#t4-storage-off-vs-on)
- [3. Sample apps](#3-sample-apps)
- [4. Earlier campaigns kept as supporting data](#4-earlier-campaigns-kept-as-supporting-data)
- [5. Not measured](#5-not-measured)
- [6. How to repeat](#6-how-to-repeat)
- [7. All Collector scenarios in scrape mode, and push vs pull (task.md item 5) — done 2026-10-16 / 17](#7-all-collector-scenarios-in-scrape-mode-and-push-vs-pull-taskmd-item-5--done-2026-10-16--17)
- [8. Expected runs (NOT approved, NOT started: each needs the user's explicit go)](#8-expected-runs-not-approved-not-started-each-needs-the-users-explicit-go)
- [9. Small rates: traces against metrics (task.md item 6), plan v2: scope set by the user 2026-10-17 — Java part APPROVED 2026-10-17 (Go part waits), in progress](#9-small-rates-traces-against-metrics-taskmd-item-6-plan-v2-scope-set-by-the-user-2026-10-17--java-part-approved-2026-10-17-go-part-waits-in-progress)
- [10. Agent and eBPF both capture the metrics (task.md scenarios 16 to 18), plan A: DONE 2026-10-17 (results: results.md §2.9 and §3.5)](#10-agent-and-ebpf-both-capture-the-metrics-taskmd-scenarios-16-to-18-plan-a-done-2026-10-17-results-resultsmd-29-and-35)
- [11. E3: recording against serving, and the idle service (task.md item 6, subitems of 2026-10-18) — plan, NOT approved, NOT started](#11-e3-recording-against-serving-and-the-idle-service-taskmd-item-6-subitems-of-2026-10-18--plan-not-approved-not-started)
  - [11.1 E3-mini: Java agent metrics only, 30 to 60 minutes of machine time (DONE 2026-10-18: Java 19:28 to 20:04, Go the same runs 20:11 to 20:46; results.md 2.11)](#111-e3-mini-java-agent-metrics-only-30-to-60-minutes-of-machine-time-done-2026-10-18-java-1928-to-2004-go-the-same-runs-2011-to-2046-resultsmd-211)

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

**Measured per run:** service CPU (user / kernel), Beyla process CPU, Collector and VMAgent CPU and memory (cgroups, minus the idle Collector of the clean runs), service RSS, Beyla cgroup memory (own part and kernel BPF maps), latency p50 / p90 / p95 (k6), spans accepted per request, remote-write requests and bytes. CPUs are pinned as in tasks 04 / 06 (service on its own vCPUs; Beyla, Collector, VMAgent and load generator on separate ones).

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
| E1 | **Agent and eBPF both capture the metrics** (task.md scenarios 16 to 18): 16 Java and Go, no traces; 17 Go, agent traces; 18 Go, eBPF traces; metrics scraped by VMAgent from both | In all scrape-mode scenarios the agent's metrics are off whenever eBPF captures metrics. The only measurement with both is Java in the older push campaign ([results.md §2.9](results.md): +63 µs against the sum of the single sources 57 µs; 2 repetitions, push, no Go). Plan and sizes: section 10 | **DONE 2026-10-17** (plan A, 18 runs, 2.3 h wall: Java 6 runs 1.0 h, Go 12 runs 1.25 h); results in results.md §2.9 and §3.5 |
| E2 | **DONE 2026-10-18 (Java 00:18 to 06:52, 48 runs; Go 07:52 to 17:48, 72 runs; no failed run; results.md 2.10 and 3.6)** **Small rates, traces against metrics** (task.md item 6), plan v2: Java scenarios 1, 2, 4, 7, 9, 11 and Go 1, 2, 3, 4, 7, 9, 11, 12, 14 at 1, 10, 100, 1000 req/s, 2 repetitions, every hop measured (CPU, memory, bytes), scrape every 30 s | all earlier runs were at 3,440 / 15,600 req/s, where the near-constant metrics cost vanishes next to traces; plan in section 9 | 120 runs, about 18 h plus 1.5 h for smoke and calibration (Java 48 runs 7.2 h, Go 72 runs 10.8 h); **Java part approved 2026-10-17, Go part waits** |
| E3 | **The two blocks of metrics collection and the cost at 0 req/s** (task.md item 6, two subitems added 2026-10-18): split the CPU of the metrics into *recording the primary data* and *answering `/metrics` for the scraper*, by differences (no-scraper and 5 s-scrape variants) and by profiling (JFR for Java, pprof for Go and for Beyla); measure the idle service (0 req/s) | task.md 2026-10-18 14:02; the E2 session has no 0 req/s and no split; plan in section 11 | lean: 106 runs, 14.8 h plus 2 h preparation (full: 126 runs, 17.7 h); **not approved** |
| E3-mini | **E3 in a small form**: Java agent metrics only, 1 repetition, short runs; idle service (0 req/s) and the split recording / serving (no-scraper and 5 s-scrape variants, one JFR run); the full E3 above stays a proposal | task.md item 6 subitems; plan in section 11.1 | 7 runs, about 39 min (30 min: 5 runs; 60 min: 10 runs, adds eBPF), plus about 40 min of preparation; **agreed in the plan, to be started at night on the user's go** |

## 9. Small rates: traces against metrics (task.md item 6), plan v2: scope set by the user 2026-10-17 — Java part APPROVED 2026-10-17 (Go part waits), in progress

*Replaces the first plan (building blocks, plan A / B / C), which the user disapproved.*

**Question.** Trace volume and trace CPU grow with the request rate; the metrics cost (agent collection, scrape, remote write, VMAgent idle) is near-constant. At 3,440 and 15,600 req/s the metrics were negligible. At 1, 10 and 100 req/s, which many idle services serve, where is the balance between traces and metrics in CPU, memory and bytes, along the whole chain, and at which rate do they cross?

**Scope (the user's).**

| | Scenarios of task.md | Variants of the harness |
|---|---|---|
| Java | 1, 2, 4, 7, 9, 11 | `s1`, `s2` (agent traces), `s4` (agent metrics, VMAgent), `s7` (eBPF metrics, VMAgent), `s9` (agent metrics, VMAgent + agent traces), `s11` (eBPF metrics, VMAgent + agent traces) |
| Go | 1, 2, 3, 4, 7, 9, 11, 12, 14 | `base`, `a-t` (agent traces), `e-t` (eBPF traces), `a-mv`, `e-mv`, `a-v`, `h-v` (eBPF metrics + agent traces), `x-v` (agent metrics + eBPF traces), `e-v` (eBPF metrics + eBPF traces) |

Rates: **1, 10, 100 and 1000 req/s**. Metrics are scraped by VMAgent **every 30 s** (the interval of all earlier runs, unchanged; the Collector carries only the traces); the service never pushes metrics. Repetitions: **2**, interleaved per rate. No idle runs (the fixed part is the intercept of the fit over four rates). The store is the counting stub.

**"Capture all the overhead down the line": what is measured in every run (300 s window, per second).**
- CPU of every unit in the chain: the service (extra over the clean run of the same rate), the Beyla process, the Collector (traces), VMAgent; the counting stub is not part of the overhead.
- Memory of the same units (service RSS, Beyla incl. BPF maps, Collector, VMAgent).
- **Bytes on every hop** through counting proxies (`netcount09.py`, on the misc vCPUs, outside the measured units): the scrape of each source (request and response), the OTLP traces from the service or Beyla to the Collector, the remote write to the store; spans per second from the Collector; bytes per span (the 5 s batch timer makes small batches at low rates).
- Per scenario and rate: CPU in µs per second (cores) and, at 100 and 1000 req/s, µs per request; the fit `CPU(rate) = fixed + variable × rate` over the four rates; the **crossover rate** where the traces cost as much as the metrics, in CPU and in bytes; the **share of traces in the telemetry bytes** against the rate.

**Harness changes (preparation, no measurement; backwards compatible, finished sessions are not affected).**
- *Load profile:* `petclinic.js` and `productcatalog.js` get the optional `WARMRATE` and `WARMHI`: ramp to `WARMRATE` (30 s), hold until `WARMHI`, step to `RATE`, hold to the end. Java `WARMRATE` 1,000 req/s, Go 3,000 req/s, `WARMHI` 120 s, `WARMUP` 180 s (high-rate part plus 60 s settle at the target), `MEASURE` 300 s, `WINDOW` 60 s. A JVM that has never seen load runs interpreted code, so every run is pre-warmed; the rate-1000 runs warm up at their own rate. Without the two variables the profile is the old one.
- *Counting proxies on the OTLP trace endpoint* (new, Java `run-one09b.sh`: `nc 4318 otlp_traces`, the agent's endpoint points to the proxy) and **`NETCOUNT` support in `run-one09go.sh`** (new: proxies for the two scrape ports, the remote write and the OTLP endpoint of the agent and of Beyla's traces).
- *Matrix scripts* take the rate in req/s (`rate<N>rps-<variant>-r<rep>`).
- *Analyzer* `scripts/analyze_low09.py` (new) and *figures and doc* `scripts/build_low09.py` (new): small multiples per rate (absolute CPU by area, y from 0), traces against metrics bytes, the share of traces against the rate, a "Small rates" chapter for Java and Go in `results.md`, a section in the summary.

**Steps, with a stop after each (no step starts without the user's go).**
1. *Preparation and smoke* (no results): the harness changes; smoke of every variant at 1 and 1000 req/s (60 + 60 s) in both languages; **proxy check**: one scenario at 1000 req/s with and without the counting proxies (2 runs per language), so that the proxies are shown not to change the service's CPU. About 1 h.
2. *Calibration*: two runs per language at 1 req/s (the clean service and a traced one, warm-up 240 s, window 600 s): is the CPU per second flat in the window, how large is the noise of an idle service; fixes the window (300 s unless the data say otherwise). About 0.5 h.
3. *Java session*, analysis, a first look.
4. *Go session*, analysis, `results.md`, summary.

**Run counts and time** (one run = 180 s warm-up + 300 s window + start / stop and the proxies, about 9 min; measured on E1: Java 10.0 min for a 600 s run, Go 6.2 min for 360 s).

| Session | Variants | Rates | Reps | Runs | Time |
|---|---|---|---|---|---|
| Java | 6 | 1, 10, 100, 1000 | 2 | 48 | 7.2 h |
| Go | 9 | 1, 10, 100, 1000 | 2 | 72 | 10.8 h |
| **Total** | | | | **120** | **18.0 h** plus 1.5 h for steps 1 and 2 |

With 3 repetitions: 180 runs, 27 h. The user chose 2. **Approved 2026-10-17: scenarios 2 and 3 added; the Java part first (steps 1 to 3, 48 runs); the Go part waits for a separate go.**

**Expected result (hypothesis from the 40% runs, to be tested).** Traffic: Java traces about 2.4 KB per request against 270 to 430 B/s of metrics, so the two cross at about 0.1 to 0.2 req/s and at 1 req/s the traces are still about 6 to 9 times the metrics; Go traces about 0.8 KB per request, crossover at 0.3 to 0.5 req/s. CPU differs: the metrics cost is fixed (agent metric reader, Beyla idle, VMAgent idle), the trace cost is about 40 µs per request on Java, so the CPU crossover should sit at a much higher rate than the byte crossover; the idle numbers decide.

**Risks.** (1) At 1 and 10 req/s the extra CPU of any capture may be below the noise of an idle JVM: then only the fixed part (the fit's intercept) and the bytes are results, the variable part comes from 100 and 1000 req/s. (2) Windows hold about 300 and 3,000 requests at 1 and 10 req/s: no latency conclusions at the low rates. (3) The service is pre-warmed: the cold case is not measured. (4) A Python proxy in front of the OTLP endpoint at 1000 req/s carries about 2.4 MB/s (Java); step 1 checks that it keeps up and does not change the service's CPU, otherwise the trace bytes at 1000 req/s are taken from a separate counted run.

Each run needs the user's explicit go; no run was started.

## 10. Agent and eBPF both capture the metrics (task.md scenarios 16 to 18), plan A: DONE 2026-10-17 (results: results.md §2.9 and §3.5)

**Scenarios (new rows of task.md).**

| # | Java | Go | Metrics captured by | Collected by | Traces captured by |
|---|---|---|---|---|---|
| 16 | yes | yes | agent + eBPF | VMAgent | none |
| 17 | no | yes | agent + eBPF | VMAgent | agent → Collector |
| 18 | no | yes | agent + eBPF | VMAgent | eBPF → Collector |

VMAgent scrapes two targets of the one service (agent `:9464` and Beyla `:9400`, two jobs); the Collector does not take part in the metrics. Java has no scenarios 17 and 18 (eBPF traces are weak there, task.md). In 17 Beyla captures metrics only (the agent has the traces); in 18 Beyla captures traces and metrics, and the agent exports metrics only (traces off).

**What the runs answer.**
1. Do the CPU and memory costs add up (agent part + eBPF part), or do they interact? The older Java number is 63.1 µs against 56.9 µs for the sum of the single sources (+6 µs, +11%, 2 repetitions, push): the difference is at the edge of what the earlier session resolved.
2. Does Beyla skip the signals the agent already exports (the vendors' claim, [ebpf-positioning.md](ebpf-positioning.md) section 5), or does the HTTP / RPC histogram appear twice? In the old Java run nothing was skipped. Scrape of both: series per source, duplicates, the doubled storage cost (remote-write bytes).
3. The Go side effect seen in the hybrid: Beyla reporting the agent's own OTLP export as `http_client_*` (+44 series); is it there in 17?

**Variants to build (preparation, no measurement).** Java `s16` (agent metrics on, `OBI=1` metrics only, no traces, VMAgent with two scrape jobs); Go `b-v` (agent metrics + Beyla metrics, no traces), `b-tv` (plus agent traces), `b-ev` (plus Beyla traces); `scrape.yml` with both jobs; the analyzer sums the agent and Beyla series by source; smoke 60 + 60 s of each (4 runs, about 25 min).

**Load and length as in the 40% sessions:** Java 3,440 req/s, 240 + 360 s (about 12 min per run with start and stop); Go 15,600 req/s, 120 + 240 s (about 8 min per run); 3 repetitions, interleaved; extra CPU over the clean service of the same session.

| Plan | Runs | Time |
|---|---|---|
| **A (minimal), CHOSEN by the user 2026-10-17**: only the new scenarios and the clean baseline of the session; the single-source costs are taken from the earlier sessions (across sessions, differences below about 3 pp are not resolved) | Java 16 + clean = 2 variants × 3 = 6; Go 16, 17, 18 + clean = 4 variants × 3 = 12; 18 runs | Java 1.2 h + Go 1.6 h = **2.8 h** |
| B (not chosen): the single-source references in the same session, so that "does the sum hold" is decided by one session | Java: clean, 4, 7, 16 = 4 variants × 3 = 12; Go: clean, 4, 7, 9, 11, 12, 14, 16, 17, 18 = 10 variants × 3 = 30; 42 runs | Java 2.4 h + Go 4.0 h = **6.4 h** |

Smoke and harness checks add about 0.5 h to both. Why B was recommended, and what A gives up: the expected finding is a residual of a few µs (5 to 10% of the sum), which the 3 pp cross-session noise cannot separate from zero. The scenarios 17 and 18 compare with 9 + 11 and 12 + 14 (the single-source rows with the same traces).

With plan A the sum check is made against the single-source costs of the earlier sessions, so a residual below about 3 pp is reported as not resolved. Done: Java s16 = the sum (+70.2 against 70.5 µs); Go 16 and 18 cost +14 µs more than the sum, 17 the sum (cross-session reference, not explained).

## 11. E3: recording against serving, and the idle service (task.md item 6, subitems of 2026-10-18) — plan, NOT approved, NOT started

*Nothing in this section starts without the user's explicit approval, neither the harness changes nor the runs. Earliest possible time: after the Go session of E2 has finished (about 2026-10-18 18:00), because the Go campaign uses the Go run script; finishing it is not a trigger.*

**Questions (task.md).** (a) The collection of metrics has two logical blocks: **recording** the primary data (instrumentation on the request path, the eBPF probes) and **serving** the scraper (the agent's Prometheus exporter answering `/metrics`; for eBPF the Beyla process aggregating and answering). Split the CPU by these two. (b) Collect data also at **0 req/s**, to see what pure scraping costs.

**How the split is measured (no new tool).** CPU(rate, scrape interval) = recording(rate) + serving × scrapes per second + a fixed idle part of the agent. Three controls give the terms:
1. *No scraper*: the agent exposes `/metrics` but nothing scrapes it (VMAgent not started; the new switch `NOSCRAPE=1`). At rate r the CPU of this variant over the clean service is recording(r) + idle. At 0 req/s it is the idle part alone.
2. *The normal 30 s scrape* (the E2 variants `s4`, `s7`, `a-mv`, `e-mv`): serving at 1 scrape per 30 s. The difference to the no-scraper variant is the serving cost per scrape times 1/30 per second.
3. *A fast scrape* (5 s, `SCRAPE_INTERVAL=5s`): six times as many scrapes; the slope against the scrape rate gives the **serving cost per scrape** (µs per scrape) and checks the linearity.
For Java a fourth, independent check: the per-thread CPU sampler of section 2.5 (`DIAG=1`) shows the CPU of the exporter's HTTP threads (serving) against the request threads and the metric reader (recording) at 0 and 1000 req/s (2 runs). For eBPF the two blocks are the probes in the service's threads (recording) and the Beyla process (aggregation and serving), already separated in the CPU figures; the no-scraper and the fast-scrape variants separate serving inside the Beyla process.

**Profiling as the direct measurement of the split (user's suggestion, 2026-10-18): yes, it helps, as a second, independent method next to the differences above.** A CPU profile attributes the samples of one run to code, so recording and serving are read from the stacks instead of being derived from differences of totals.
- *Java: JFR* (the harness already has the `JFR` switch of task 01). `jdk.ExecutionSample` with the period lowered to 1 ms (samples running Java threads only, so the sample count is proportional to CPU time: 2 to 5 millicores over a 300 s window give 600 to 1,500 samples, enough for a split with a few percent of error). A classifier (`scripts/analyze_jfr_split09.py`, uses the `jfr` CLI) assigns each sample by its stack: **serving** = frames of `io.opentelemetry.exporter.prometheus.PrometheusHttpServer`, the JDK HTTP server threads that answer it, `MetricReader.collect`, the metric readers' collection and serialization, the callbacks of the asynchronous instruments (the `jvm.*` observers run at collection); **recording** = frames of `io.opentelemetry.sdk.metrics` instrument `record` / storage calls and of the agent's HTTP metrics (`...Metrics.onEnd`) on the request threads; the traces (`io.opentelemetry.sdk.trace`, the span processors and exporters) and the application itself as separate classes, so that the same run also answers the trace side. Runs: `s1` (clean, to subtract the service's own samples), `s2` (traces), `s4` (metrics, 30 s scrape), `s4f` (metrics, 5 s scrape; the serving share must grow about six times).
- *Go.* The otelc agent and the application are Go: a pprof CPU profile needs the profile handler in the binary. The sources are ours, so the profile variants of `pc-baseline` and `pc-agent` get `net/http/pprof` on a side port (a rebuild, about 1 h; same build for the clean and the agent variants so that the baseline stays comparable); stacks are classified by the packages `go.opentelemetry.io/otel/sdk/metric` (recording: `record`, aggregation) against `go.opentelemetry.io/otel/exporters/prometheus` and `promhttp` (serving). **Beyla** has its own pprof endpoint (`profile_port` in its configuration): the Beyla process splits into the eBPF event handling and metric aggregation (recording) against the Prometheus handler (serving), no rebuild. The eBPF probes themselves run in the kernel in the service's threads: if `bpftool` and `kernel.bpf_stats_enabled=1` are available in the WSL kernel, `bpftool prog show` gives the exact CPU time and call count of each probe program (the recording cost of eBPF, no sampling needed); to be checked in the preparation.
- *Limits.* JFR at 1 ms and pprof add their own CPU, so the profile runs give **fractions** (recording against serving, per class), and the absolute millicores come from the cgroup counters of the runs without profiling. JFR sees Java frames only (JIT compilation, GC threads and the allocation-driven GC cost of recording are not in the samples; the GC share is read from `jdk.GCCPULoad`). At 0 req/s the sample count is small (idle service): the 300 s window may need 600 s.
- The earlier idea of a per-thread-name CPU check (the sampler of section 2.5) is dropped: JFR is finer.

**Runs (per language; 2 repetitions, 180 s warm-up with 120 s at the high rate, 300 s window, counting proxies, about 8.5 min per run).**

| Block | Variants | Rates, req/s | Runs per language | Time per language |
|---|---|---|---|---|
| B: the idle service, E2 scenarios at 0 req/s | Java `s1 s2 s4 s7 s9 s11`; Go `base a-t e-t a-mv e-mv a-v h-v x-v e-v` | 0 | Java 12, Go 18 | Java 1.7 h, Go 2.6 h |
| A: the split by differences | clean (`s1`, `base`), agent metrics: `n` (no scraper), `f` (5 s scrape), eBPF metrics: `n`, `f` (Java `s4n s4f s7n s7f`, Go `a-mvn a-mvf e-mvn e-mvf`) | 0, 10, 1000 | 5 × 3 × 2 = 30 | 4.3 h |
| P: the split by profiling | Java (JFR): `s1 s2 s4 s4f`; Go (pprof of the profile build and of Beyla): `base a-mv a-mvf e-mv e-mvf` | 0, 1000 | Java 4 × 2 × 2 = 16, Go 5 × 2 × 2 = 20 | Java 2.3 h, Go 2.8 h |
| **Total** | | | **Java 58, Go 68 = 126** | **17.7 h** plus 2 h preparation (JFR classifier, Go profile builds, `bpftool` check, smoke) |

**Recommended (lean) option:** block B in full, block A at 0 and 1000 req/s only, block P in full: Java 12 + 20 + 16 = 48, Go 18 + 20 + 20 = 58, **106 runs, 14.8 h** plus 2 h. The no-scraper and fast-scrape differences then cross-check the profile fractions at the two ends of the rate range. Full option: all blocks, 126 runs, 17.7 h plus 2 h.

**Harness changes (after the Go session).** `NOSCRAPE=1` in `run-one09b.sh` and `run-one09go.sh` (skip VMAgent; the scrape files are fetched once after the window, outside it); rate 0 in the matrix scripts (`RATE=0`, k6 holds 0 after the pre-warm) and in `analyze_low09.py` (no requests in the window: no latency, per-second numbers only); the variants `s4n s4f s7n s7f` and `a-mvn a-mvf e-mvn e-mvf`; JFR runs (`JFR=1` with the 1 ms sampling setting, in the Java run script) and the Go profile builds with `net/http/pprof` and Beyla's `profile_port` (profile fetched over the window by `curl`, outside the measured units); the analysis steps `scripts/analyze_jfr_split09.py` and `scripts/analyze_split09.py` (recording and serving per scenario, µs per request and µs per scrape, with the spread of the two repetitions) and a figure with the two blocks stacked. Smoke: every new variant at 0 and 1000 req/s (60 + 60 s).

### 11.1 E3-mini: Java agent metrics only, 30 to 60 minutes of machine time (DONE 2026-10-18: Java 19:28 to 20:04, Go the same runs 20:11 to 20:46; results.md 2.11)

*Asked by the user 2026-10-18: at most 1 hour; the proposal was agreed and put into the plan, to be started **at night** (the recommended 45-minute option, runs 1 to 7, unless the user chooses another). **Nothing is started or prepared until the user says go**; the preparation (below) is part of that go. Java only, the agent's metrics only, one repetition, short runs (120 s warm-up of which 60 s at 1000 req/s, 180 s window, about 5.5 min per run). Earliest possible time: after the E2 Go session has finished; needs approval.*

| # | Run | Answers |
|---|---|---|
| 1 | `s1` clean, 0 req/s | the idle service (reference) |
| 2 | `s4n` agent metrics, **no scraper**, 0 req/s | idle cost of the agent's metrics without any scraping (the recording infrastructure and the exporter threads) |
| 3 | `s4` agent metrics, VMAgent scrapes every 30 s, 0 req/s | the cost of pure scraping at 30 s (item 6b); `s4 − s4n` is the serving |
| 4 | `s4f` agent metrics, scrape every 5 s, 0 req/s | six times the scrapes: serving cost per scrape, linearity |
| 5 | `s4` with **JFR** (1 ms samples), 1000 req/s | recording against serving **under load by profile** (item 6a), classified by stack |
| 6 | `s1` clean, 1000 req/s | reference for the load pair |
| 7 | `s4n` no scraper, 1000 req/s | recording by difference: `s4n − s1`; serving = the E2 value of `s4` minus `s4n` |
| 8 to 10 | `s7`, `s7n`, `s7f` (Beyla metrics, 30 s / none / 5 s), 0 req/s | the same idle split for eBPF (the Beyla process) |

- **30 minutes: runs 1 to 5** (5 runs, about 28 min): the idle scraping cost at 30 s and 5 s, and the profile split at 1000 req/s.
- **45 minutes: runs 1 to 7** (about 39 min): adds the recording-by-difference at 1000 req/s.
- **60 minutes: runs 1 to 10** (about 55 min): adds the idle split for eBPF.
- **Preparation** (my work, no measurement, Java scripts only; about 40 min): the `NOSCRAPE=1` switch and rate 0 in the Java run script, the JFR setting, the small classifier `analyze_jfr_split09.py` and a short analysis script. The Go run script is not touched.
- **Limits:** one repetition (no spread; the E2 repetitions agreed within 0.1 millicore at 0 to 10 req/s); the serving cost at 30 s may be below the resolution at 0 req/s, which is why run 4 uses 5 s; Go and the other scenarios are not covered.

**Output.** A section "Recording against serving" and a section "The idle service" in `results.md` (Java and Go), the figures in the summary, and the answer to narrative 1 of task.md (agent metrics against agent traces from 0 to 10k req/s) with the 0 req/s point.

Each run needs the user's explicit go; no run was started.
