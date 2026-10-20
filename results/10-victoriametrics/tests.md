---
title: "Task 10 tests: Q1 alias attribute"
role: "test plan and procedure of the alias-attribute experiment (Q1) and how each run is executed"
task: 10-victoriametrics
covers: [Q1 definition, variants, run procedure, phases, query list, repetitions, extras]
keywords: [alias attribute, cardinality, indexdb, per-day index, backfill, live ingestion, query latency]
related: [setup.md, results.md, victoria-metrics-tutorial.md, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - tests: Q1 alias attribute

## Summary
Q1: a metric has attribute A; we add attribute B whose value is always equal to A. A has 0.1 %, 1 % or 10 % cardinality (distinct values / series). For each cardinality there are two variants, "A only" and "A + B", each ingested into a fresh VM (2 repetitions), plus one reference run without A and B. Every run backfills 2 days of 10 000 services (1.44 M series, 8.3 G samples, about 11 GB), settles, ingests live for 5 minutes, runs a query set and a mixed load. Extras: per-day index off, and the same data size with 1 000 services x 20 days.

## Contents
- [1. Variants and runs](#1-variants-and-runs)
- [2. Run procedure](#2-run-procedure)
- [3. Query set](#3-query-set)
- [4. Metrics per run](#4-metrics-per-run)

## 1. Variants and runs

| Name | Labels | Runs |
|---|---|---|
| `q1-rN-a-C` | A only, C = 0.001 / 0.01 / 0.1 | rep 1, 2 |
| `q1-rN-ab-C` | A and B (B = A), same C | rep 1, 2 |
| `q1-r1-none-0.01` | neither (reference) | rep 1 |
| `q1x-nopdi-{a,ab}-0.01` | as above with `-disablePerDayIndex` | 1 |
| `q1x-long-{a,ab}-0.01` | 1 000 services x 20 days (same ~11 GB), C = 1 % of 144 k series | 1 |

Total 18 runs, about 13.5 min each. The incremental cost of B is "A+B minus A only" at the same C.

## 2. Run procedure

| Phase | What | Duration |
|---|---|---|
| Start | kill stale VM, wipe data dir, start VM on CPUs 0-7 | seconds |
| Backfill | `vmgen` (CPUs 8-11, 4 workers) pushes 2 days at 30 s, series-major, then `/internal/force_flush` | about 5.4 min |
| Settle | poll every 15 s until no active merges and total size stable (3 polls, 0.05 %) | 1 min |
| Sizes | `vm_data_size_bytes`, `du`, `/api/v1/status/tsdb`, series count | seconds |
| Live | 10 ticks at 30 s with current timestamps, all 1.44 M series | 5 min |
| Queries | every query: 1 warm-up + 60 sequential repetitions | about 1 min |
| Mixed | 4 clients, random query from the set, 120 s | 2 min |

Analysis window for CPU and RAM: the whole phase (backfill; live 5 min = the best-5-minute rule is moot because the load is constant by construction); the 2 repetitions are shown as points and averaged.

## 3. Query set
All with explicit `start`/`end` (the series and labels APIs default to the current UTC day), cache disabled, end = end of the backfilled data, ranges ending at that time.

| Name | Query | Window |
|---|---|---|
| `fleet_rate_status` | `sum by (status) (rate(http_server_requests_seconds_count[5m]))` | 6 h, step 5 m |
| `svc_rate_uri_24h` | same with `{instance="svc-N:8080"}`, `by (uri)` | 24 h |
| `jvm_heap_50svc` | `max by (instance) (jvm_memory_used_bytes{area="heap",instance=~"svc-000[0-4].:8080"})` | 6 h |
| `instant_topk_cpu` | `topk(10, process_cpu_usage)` | instant |
| `api_labels` | `/api/v1/labels` | 24 h |
| `filter_attr_{a,b}` | `sum(rate(http_server_requests_seconds_count{attr_x="vK"}[5m]))` | 6 h |
| `group_instant_attr_{a,b}` | `sum by (attr_x) (jvm_threads_live_threads)` | instant |
| `group_range_attr_{a,b}` | `sum by (attr_x) (rate(http_server_requests_seconds_count[5m]))` | 1 h |
| `api_series_attr_{a,b}` | `/api/v1/series` with `{attr_x="vK"}` | 24 h |
| `api_values_attr_{a,b}` | `/api/v1/label/attr_x/values` | 24 h |

B queries run only in A+B variants; the values vK are chosen randomly with a fixed seed.

## 4. Metrics per run
Series count, sample and index bytes (VM and `du`), backfill CPU seconds, wall time and RSS, live CPU cores and RSS, peak RSS, per-query median and p95, mixed p50/p95, CPU cores during mixed, slow-insert counter. Raw files: `raw/<run>/{meta.json,sizes.json,samples.csv,queries.csv,tsdb_*.json,vm.log}`.
