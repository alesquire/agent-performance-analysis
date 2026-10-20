---
title: "Task 10 results: Q1, an alias attribute B equal to A in VictoriaMetrics"
role: "measured effect of adding an alias label B (value always equal to A) on VictoriaMetrics storage, ingest CPU, RAM and read latency, at 0.1 / 1 / 10 % cardinality of A; plus per-day index and history-length extras"
task: 10-victoriametrics
covers: [answer to Q1, index size, sample size, ingest CPU, RAM, read latency, per-day index off, 20-day history, caveats]
keywords: [VictoriaMetrics, alias attribute, cardinality, indexdb, per-day index, Micrometer, 1.44 M series, backfill CPU, query latency]
related: [setup.md, tests.md, victoria-metrics-tutorial.md, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - results: Q1, alias attribute B = A

## Summary
**Answer.** Adding B (value always equal to A) does not create series and does not change the sample data; it only grows the **index**: +51 / +58 / +70 MB (+20 / +22 / +25 %) at 0.1 / 1 / 10 % cardinality of A, on a fleet of 1.44 M series and 8.3 G samples (about 11 GB in total). That is 35-49 B per series for two days of history. Ingest CPU is unchanged within noise (±1 %), peak RSS is about +8..15 %, and read latency does not change: filtering, grouping, `series` and `label values` by B take the same time as by A. What costs time is the **cardinality of A itself** (group by A: 70 ms at 0.1 % to 324 ms at 10 %), not the alias. Two thirds of the index is the per-day index: with `-disablePerDayIndex` the index is 92 MB instead of 267 MB, and B still adds +23 %. Against a total of 11 GB the alias costs 0.5 % of disk; the index share is small here because the history is only 2 days.

## Contents
- [1. Answer](#1-answer)
- [2. Storage](#2-storage)
- [3. CPU and RAM](#3-cpu-and-ram)
- [4. Read latency](#4-read-latency)
- [5. Extras: per-day index and long history](#5-extras-per-day-index-and-long-history)
- [6. What drives it](#6-what-drives-it)
- [7. Caveats](#7-caveats)
- [8. Recommendations](#8-recommendations)

## 1. Answer

| Question | Answer (mean of 2 repetitions; 1.44 M series, 2 days, 30 s) |
|---|---|
| Series count | unchanged (1 440 000) |
| Sample data | unchanged (10.86-10.90 GB; differences are noise, 0.2 %) |
| Index | +51 / +58 / +70 MB = +20 / +22 / +25 % at 0.1 / 1 / 10 % |
| Index per series | +35 / +41 / +49 B (grows with the number of distinct values) |
| Ingest CPU (backfill, 1 830-1 860 CPU s) | +0.9 / -0.3 / +1.3 %: no effect |
| Peak RSS | +12 / +8 / +15 % (1.3-1.6 GB) |
| Live ingestion (30 s ticks, 48 k samples/s) | 0.07 cores, no difference |
| Read latency by B vs by A | equal (differences < 5 %, within repetition spread) |

Absolute and percent figures: [index](images/q1-index-size.png), [index %](images/q1-index-size-pct.png).

## 2. Storage

| Variant | Index MB (rep 1 / rep 2) | Sample data GB | Index B/series |
|---|---|---|---|
| no A, no B (reference) | 189 | 10.82 | 131 |
| A 0.1 % | 255 / 260 | 10.88 | 177-181 |
| A+B 0.1 % | 309 / 308 | 10.87 | 214 |
| A 1 % | 264 / 269 | 10.89 | 184-187 |
| A+B 1 % | 325 / 325 | 10.85-10.88 | 226 |
| A 10 % | 278 / 276 | 10.88-10.90 | 192-193 |
| A+B 10 % | 349 / 346 | 10.85-10.93 | 240-242 |

Takeaways:
- A alone already costs +69 / +78 / +88 MB over the reference (+36..47 %), B costs about as much again, a little less.
- The index grows with the number of distinct values because each value is a key plus a posting list: 1 440 values (1 000 series each) are cheaper than 144 000 values (10 series each).
- Repetitions agree within 1-2 %.

![Index size](images/q1-index-size.png)

![Index: reference, A, A+B](images/q1-index-all.png)

![Index change](images/q1-index-size-pct.png)

![Sample data](images/q1-sample-size.png)

## 3. CPU and RAM

| Variant | Backfill CPU s (rep mean) | Peak RSS MB | Live cores |
|---|---|---|---|
| no A, no B | 1 815 | 1 162 | 0.066 |
| A 0.1 / 1 / 10 % | 1 832 / 1 862 / 1 838 | 1 400 / 1 341 / 1 299 | 0.070 / 0.070 / 0.076 |
| A+B 0.1 / 1 / 10 % | 1 849 / 1 856 / 1 862 | 1 569 / 1 451 / 1 496 | 0.074 / 0.072 / 0.077 |

- Ingest: 8.3 G samples in 320-325 s wall at about 25 M samples/s with 8 vCPUs; the label count does not move CPU beyond noise (rep-to-rep spread is up to 2 %).
- A itself adds about +1 % CPU and +12..20 % RSS vs the reference; B adds RSS on top (series names are longer, series-ID cache and index blocks hold them).
- Live phase is trivial: 0.07 cores for 1.44 M series at 30 s; RSS is dominated by caches, not by ingest.

![Backfill CPU](images/q1-backfill-cpu.png)

![Backfill CPU change](images/q1-backfill-cpu-pct.png)

![Peak RSS](images/q1-rss.png)

![Peak RSS change](images/q1-rss-pct.png)

## 4. Read latency
Median of 60 sequential repetitions, cache off, mean of 2 repetitions of the campaign (A+B variants; B and A are queried in the same VM).

| Query | by A, 0.1 / 1 / 10 % | by B, 0.1 / 1 / 10 % |
|---|---|---|
| instant `sum by (X) (jvm_threads_live_threads)`, ms | 9.3 / 15.4 / 18.7 | 9.3 / 15.2 / 18.0 |
| range 1 h `sum by (X) (rate(http_server_requests_seconds_count[5m]))`, ms | 71 / 138 / 324 | 72 / 139 / 324 |
| range 6 h `sum(rate(...{X="vK"}))`, ms | 0.8 / 0.6 / 0.5 | 0.8 / 0.6 / 0.5 |
| `/api/v1/series{X="vK"}` 24 h, ms | 3.9 / 0.9 / 0.7 | 3.9 / 0.9 / 0.6 |
| `/api/v1/label/X/values` 24 h, ms | 1.6 / 11.3 / 126 | 1.6 / 12.2 / 125 |

Queries without A or B (fleet rate by status 110-117 ms, one service 24 h 1.7 ms, heap of 50 services 1.5 ms, topk CPU 10-11 ms, labels 0.5 ms) are the same in all variants including the reference.

Takeaways:
- **No difference between B and A**: the posting-list lookup, the result size and the grouping cost are the same.
- Latency tracks the **cardinality**: group by A (or B) is 70 → 138 → 324 ms because the result has 1 440 / 14 400 / 144 000 groups; label values grows 1.6 → 11 → 126 ms for the same reason.
- Filtering by one value is fast for every cardinality (high cardinality = fewer series per value = faster).

![Group instant](images/q1-lat-group_instant.png)

![Group range](images/q1-lat-group_range.png)

![Filter](images/q1-lat-filter.png)

![Series API](images/q1-lat-api_series.png)

![Label values](images/q1-lat-api_values.png)

The mixed 4-client load (random query out of the set, 2 min) is **not comparable between "A only" and "A+B"**: A+B variants have twice as many A/B queries in the mix, so p50/p95 and CPU differ by construction (raw values in `raw/summary.json`).

## 5. Extras: per-day index and long history

| Run (C = 1 %) | Series | History | Index MB (A / A+B) | B cost | Samples GB |
|---|---|---|---|---|---|
| per-day index on (main) | 1.44 M | 2 days | 267 / 325 | +58 MB (+22 %) | 10.9 |
| `-disablePerDayIndex` | 1.44 M | 2 days | 92 / 113 | +21 MB (+23 %) | 10.85 |
| per-day index on, 1 000 services | 0.288 M | 20 days | 141 / 168 | +27 MB (+19 %) | 10.0-10.1 |

![Extras: index](images/q1-extras-index.png)

- The per-day index is 175 of the 267 MB (about two thirds) after 2 days; it is a pure per-day copy of every label of every series. Backfill CPU is 3 % lower without it (1 792 vs 1 862 s) and RSS 8 % lower. Read latency is the same.
- B costs the same relative amount (+19..23 %) with and without the per-day index.
- Per series and per day B costs about 2.8 B in the per-day index, plus about 35 B once in the global index (estimated from the 2-day and 20-day runs); with a long retention the per-day part dominates. At 1 000 services the index is 141 MB of 10.1 GB, so it is below 2 % of disk.
- Note the 20-day run has only 288 k series: the ratio index/data is lower than in a high-series fleet.

## 6. What drives it
1. **Index entries, not samples.** B adds one key per distinct value and one posting-list entry per series, in the global index once and in the per-day index once per day.
2. **Cardinality of A** controls how much each alias costs (35 → 49 B/series) and how heavy group-by and label-values queries are.
3. **History and per-day index** multiply the label cost by the number of days: this is the lever (`-disablePerDayIndex`) for static fleets.
4. Reads are insensitive to a duplicate label unless the query groups by it with many distinct values.

## 7. Caveats
- Synthetic values (1.3 B/sample); absolute GB will differ on real data, the index numbers (labels only) do not depend on values.
- A and B are on **all** series. If they are on one metric only, scale the cost by the share of series of that metric: 35-49 B per series per two days.
- 2 repetitions per variant; the spread of index size is below 2 %, of CPU up to 2 %, of RSS up to 5 %. CPU differences below 2 % are noise.
- Peak RSS includes memory-mapped parts touched by queries, so it carries some read-phase effect.
- vmmemWSL host affinity was not verified (needs admin); same for all runs. VM and generator are pinned to separate vCPUs inside the VM.
- History is a single monthly partition (October 2026); behaviour across partitions (rotation, retention) is not covered.
- Churn (discontinued series, retention after stop) was not tested here: a separate question.

## 8. Recommendations
- An alias label is cheap on reads and CPU, and costs 35-49 B per series for 2 days of history in the index (+20..25 % of the index, about 0.5 % of the total disk in this profile). It is justified if it removes a join or a regex on the read side; it is not free for a very large number of series with long retention.
- For a stable fleet with a long retention consider `-disablePerDayIndex` on a fresh install (index 267 → 92 MB here, -3 % ingest CPU); it can not be re-enabled for old data.
- Keep the cardinality of a label you group by moderate: group by a label with 144 000 values took 324 ms for a 1 h range, 4.6x the 0.1 % case.
- Always measure with explicit `start`/`end` for the series and labels APIs; they default to the current UTC day.
- Next questions (to be given by the user): churn and retention of discontinued series, the same test with a longer history, cluster mode.
