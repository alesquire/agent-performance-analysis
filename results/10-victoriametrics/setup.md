---
title: "Task 10 setup: VictoriaMetrics test harness"
role: "environment and architecture of the VictoriaMetrics single-node harness: components, CPU pinning, data profile, generator, measurement tools"
task: 10-victoriametrics
covers: [environment, architecture diagram, data profile, generator, sampler, query set, flags, caveats]
keywords: [VictoriaMetrics, single-node, vmgen, Micrometer profile, harness, CPU pinning, indexdb]
related: [tests.md, results.md, victoria-metrics-tutorial.md, ../09-metrics-capturing/setup.md]
---
# Task 10 - setup: VictoriaMetrics harness

## Summary
One VictoriaMetrics single-node process (v1.154.0) on the Java WSL distro, pinned to 8 vCPUs; a Go generator (`vmgen`) pinned to 4 other vCPUs writes a synthetic Micrometer-like fleet through the JSON-line import API (series-major, 1 h per line); a Python orchestrator (`run10.py`) starts a fresh VM per variant, backfills 2 days at 30 s, lets merges settle, runs 5 minutes of live ingestion, then a query set and a 2-minute mixed load, and records CPU, RSS, sizes and latencies. Data profile is the Micrometer scrape of task 09 (144 series per service) times 10 000 services = 1.44 M series, 8.3 G samples, about 11 GB on disk.

## Contents
- [1. Environment](#1-environment)
- [2. Architecture](#2-architecture)
- [3. Data profile](#3-data-profile)
- [4. Measurement tools](#4-measurement-tools)
- [5. VictoriaMetrics flags](#5-victoriametrics-flags)
- [6. Caveats](#6-caveats)

## 1. Environment

| Item | Value |
|---|---|
| Host / VM | WSL2 `Ubuntu-24.04` (Java distro, reused), 16 vCPU, 32 GB, NAT, kernel 6.6.87.2 |
| VictoriaMetrics | single-node `victoria-metrics-prod` v1.154.0 in `/opt/perf/vm10` |
| CPU pinning | VM: CPUs 0-7 (`taskset`); generator: 8-11; queries and sampler: unpinned client (light) |
| Storage | ext4 virtual disk of the distro (`/opt/perf/vm10/data`), wiped before each run |
| Not verified | vmmemWSL host affinity (needs admin to read/set); equal for all variants |

## 2. Architecture
```plantuml
@startuml
skinparam shadowing false
node "WSL Ubuntu-24.04" {
  [run10.py\n(orchestrator, sampler, queries)] as orch
  [vmgen (Go)\nCPU 8-11] as gen
  database "VictoriaMetrics\nsingle-node, CPU 0-7\n/opt/perf/vm10/data" as vm
  file "template.txt\n(Micrometer scrape,\n144 series)" as tpl
}
orch --> gen : start / args
tpl --> gen
gen --> vm : POST /api/v1/import\n(JSON lines, 1 h per series)
orch --> vm : /metrics (5 s), /api/v1/query*,\n/api/v1/series, /status/tsdb,\n/internal/force_flush
orch ..> vm : /proc CPU + RSS
@enduml
```

## 3. Data profile

| Item | Value |
|---|---|
| Source | `results/09-metrics-capturing/raw/contracts/mm/scrape-micrometer.txt`: 144 series, 76 names, 14 label keys of Spring PetClinic |
| Services | 10 000 (labels `job="petclinic"`, `instance="svc-NNNNN:8080"`) |
| Series | 1.44 M (10 000 x 144) |
| Interval, history | 30 s, 2 days = 5 760 samples per series, 8.29 G samples |
| Attribute A | `attr_a="vN"` on every series, N = hash(series) mod V; V = 0.1 / 1 / 10 % of the series count (1 440 / 14 400 / 144 000 values; 1 000 / 100 / 10 series per value) |
| Attribute B | `attr_b` = the same value as `attr_a` (alias), added in the "A+B" variants |
| Values | stateless function of (series, tick): counters (30 % idle, others 1..200 per tick with jitter), `_sum` with 9 decimals, gauges (volatile ones change each tick, others every 8..64 ticks) |
| Result | 1.3 B/sample compressed (real traffic may differ), 177-214 B of index per series |

Choice of A scope: A and B are on **all** series (not on one metric), so the effect is large enough to be measured; per-series cost can be scaled to a smaller metric.

## 4. Measurement tools

| What | How |
|---|---|
| CPU | `/proc/<pid>/stat` of VM per phase and every 5 s (`samples.csv`) |
| RAM | `VmRSS` every 5 s, peak per run |
| Internal storage | `vm_data_size_bytes{type=...}` (samples vs indexdb), `/api/v1/status/tsdb` (per label), `vm_cache_size_bytes` |
| Physical storage | `du -sb` of `data/small`, `data/big`, `data/indexdb`, `cache` |
| Latency | client side wall time per query, 60 repetitions after 1 warm-up (sequential); mixed load: 4 clients, 120 s, random query mix |
| Query cache | off (`-search.disableCache`, `nocache=1`) |

## 5. VictoriaMetrics flags
`-retentionPeriod=3M -httpListenAddr=127.0.0.1:8428 -search.disableCache -search.maxUniqueTimeseries=100000000 -search.maxSeries=100000000 -search.maxTagValues=100000000 -search.maxTagKeys=1000000 -search.maxLabelsAPISeries=100000000 -search.maxQueryDuration=600s -search.maxQueueDuration=600s -search.maxLabelsAPIDuration=600s`; extras: `-disablePerDayIndex` for the "no per-day index" variants.

## 6. Caveats
- Synthetic values: compression ratio is an estimate, absolute GB differ from real fleets; relative effects of B (index) do not depend on values.
- History is 2 days in the main matrix, so the per-day index is only 2x the global one; the "long" extra runs 20 days at equal size.
- Samples older than now are inserted in the current monthly partition (2026_10); single partition.
- The generator and VM share one VM-host; pinning separates CPUs, not memory bandwidth or disk.
