---
title: "Task 09 coverage: task.md against what was done"
role: "traceability of the requirements of task.md (tasks, scenarios, questions) to the tests, results and documents"
task: 09-metrics-capturing
covers: [task.md items, scenarios 1 to 18, additional questions, summary narratives]
keywords: [coverage, traceability, task.md]
related: [tests.md, results.md]
---

# Task 09 — coverage of the 15 scenarios (Java and Go)

*Numbering of [task.md](../../plan/09-metrics-capturing/task.md). Status 2026-10-17: **every applicable scenario is measured at 40% load, all with metrics collected by scraping.***

| # | Metrics by → collected by | Traces by → collected by | Java | Go |
|---|---|---|---|---|
| 1 | none | none | M (n=3) | M (n=4 and n=3) |
| 2 | none | agent → Collector | M | M |
| 3 | none | eBPF → Collector | – | M |
| 4 | agent → VMAgent | none | M | M (gap session) |
| 5 | agent → Collector | none | M | M (gap session) |
| 6 | eBPF → Collector | none | M | M (gap session) |
| 7 | eBPF → VMAgent | none | M | M (gap session) |
| 8 | agent → Collector | agent → Collector | M | M (also in the gap session as anchor) |
| 9 | agent → VMAgent | agent → Collector | M | M |
| 10 | eBPF → Collector | agent → Collector | M | M |
| 11 | eBPF → VMAgent | agent → Collector | M | M |
| 12 | agent → VMAgent | eBPF → Collector | – | M (gap session) |
| 13 | agent → Collector | eBPF → Collector | – | M (gap session) |
| 14 | eBPF → VMAgent | eBPF → Collector | – | M |
| 15 | eBPF → Collector | eBPF → Collector | – | M |

M = measured, – = not applicable (task.md).

## Contents

- [Sources](#sources)
- [Remaining limits](#remaining-limits)

## Sources

| Data | Where |
|---|---|
| Java: one session of 2026-10-17, 15 variants interleaved (10 scenarios, **all in scrape mode**, plus the push variants and the 5 s variants of item 5), 3 repetitions, 240 + 360 s | `raw/runs-java-scrape`, analysis `raw/cost-java-scrape` |
| Go scenarios 5, 6, 8, 9, 10, 13, 15: pull session of 2026-10-17 (Collector scraping), 3 repetitions | `raw/runs-go-scrape`, `raw/cost-go-scrape` |
| Go scenarios 4, 7, 12 (VMAgent): gap session of 2026-10-16, 3 repetitions | `raw/runs-go-gaps`, `raw/cost-go-gaps` |
| Go scenarios 2, 3, 11, 14: campaign of 2026-10-15, 40% level, 4 repetitions | `raw/runs-go`, `raw/cost-go` |
| Volumetrics (spans, attributes, data points, wire bytes) Java agent and Beyla, Go agent and Beyla | `raw/volumetrics-java`, `raw/volumetrics-go` |
| Network traffic of push and pull (counting proxies, 100 req/s): 9 runs; idle first attempt kept | `raw/runs-java-net2`, `raw/net-java.json`; `raw/net-java-idle.json` |
| Diagnostic D1: remote-write payloads of VMAgent and the Collector for the same scrape text | `raw/diag-d1` |

## Remaining limits

| Limit | Effect |
|---|---|
| Go is three sessions; the clean Go service moves by about 1 µs between them | cross-session differences below about 1 µs are not resolved |
| Per-thread CPU runs only for Java scenarios 1, 2, 6, 8, 10 (the 2026-10-16 session) | split into service / Beyla / collector for the other scenarios comes from cgroups, not threads |
| The OTLP payload was not measured gzip-compressed | the push traffic is the uncompressed protobuf the exporters send by default |
| Go push versus pull was not measured | item 5 is a Java test |
