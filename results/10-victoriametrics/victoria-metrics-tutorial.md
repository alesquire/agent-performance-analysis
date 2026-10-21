---
title: "VictoriaMetrics tutorial: storage, index, cardinality, query latency"
role: "technical background for task 10: how VictoriaMetrics (single-node) stores samples and the label index, what drives RAM, CPU, disk and query latency, caveats for benchmarking; ends with hypotheses for Q1 (alias label)"
task: 10-victoriametrics
covers: [Q3 storage physics of a few-value label, data model, ingestion, storage layout, indexdb (global and per-day), series-ID cache and slow inserts, retention, cardinality control, query path, caveats, harness metrics, Q1 hypotheses]
keywords: [VictoriaMetrics, indexdb, per-day index, mergeset, TSID, metricID, active series, churn, slow inserts, parts, merge, retention, cardinality limiter, search limits, status/tsdb, alias label]
related: [../../plan/10-victoriametrics/task.md, ../../plan/10-victoriametrics/status.md, ../09-metrics-capturing/results.md]
sources: "official docs (FAQ, single-server, keyConcepts, troubleshooting) read 2026-10-19; items marked [unverified] come from general knowledge of the source code and must be checked in the harness"
---

# VictoriaMetrics tutorial (technical)

## Summary
VM stores each time series as `metric name + label set`. Two physically separate structures hold the data: **samples** (`data/`, compressed blocks per series, LSM-like parts with background merges) and the **index** (`indexdb/`, maps labels to series IDs; an inverted index). Samples cost a roughly constant small number of bytes each, independent of how many labels the series has. Labels cost in the **index**: every series registers its full label set once (global index) and again for every day it receives data (per-day index). So extra labels, high cardinality and churn load `indexdb`, RAM caches (series-ID cache) and query lookup time, not the sample storage. RAM and CPU of ingestion are dominated by whether *active* series fit the in-memory caches; when they do not, "slow inserts" read the index from disk. Retention is by monthly partition, each with its own indexdb, so removed/discontinued series free space only when the whole partition expires. For Q1 (alias label `B == A`): series count and sample data are unchanged by construction; expected cost is in index size and series-name size. All of that is a hypothesis to measure (see [Task 10 Q1 implications](#q1-implications-hypotheses)).

## Contents

- [Summary](#summary)
- [1. Data model](#1-data-model)
- [2. Ingestion](#2-ingestion)
- [3. Storage layout](#3-storage-layout)
- [4. IndexDB](#4-indexdb)
- [5. Series-ID cache, slow inserts, memory](#5-series-id-cache-slow-inserts-memory)
- [6. Retention](#6-retention)
- [7. Cardinality control](#7-cardinality-control)
- [8. Query path and latency](#8-query-path-and-latency)
- [9. Caveats checklist](#9-caveats-checklist)
- [10. Observability of VM itself (what the harness reads)](#10-observability-of-vm-itself-what-the-harness-reads)
- [11. Why three small values cost megabytes](#11-why-three-small-values-cost-megabytes)
- [Q1 implications (hypotheses)](#q1-implications-hypotheses)
- [Open points to confirm in the harness](#open-points-to-confirm-in-the-harness)

## 1. Data model

| Item | Fact |
|---|---|
| Series | metric name (`__name__` label) + label set; unique combination = one series |
| Sample | `(float64 value, int64 timestamp ms)` |
| Cardinality | number of unique series |
| Active series | received a sample in the last hour (FAQ definition) |
| Churn | rate of new series creation (series ending and being replaced, e.g. `pod` label changes) |
| Types | VM does not store counter/gauge/histogram type; it is a convention in the app/query |
| Limits | 40 labels per series (`-maxLabelsPerTimeseries`), 4 KiB per label value (`-maxLabelValueLen`) |
| Precision | values with >12 significant digits lose precision due to compression |

A Prometheus histogram is N+2 series per label set (`_bucket{le=..}`, `_sum`, `_count`); this is what makes Micrometer timers expensive in series count.

## 2. Ingestion

| Protocol | Endpoint (single-node, port 8428) |
|---|---|
| Prometheus remote write | `/api/v1/write` [unverified path in this read; standard] |
| Prometheus text import | `/api/v1/import/prometheus` (documented) |
| VM JSON line import | `/api/v1/import` (`{"metric":{..},"values":[..],"timestamps":[..]}`) |
| Scrape | built-in or via `vmagent` |

- Samples without a timestamp get the server time.
- `-dedup.minScrapeInterval` deduplicates samples inside the interval (keeps the last by timestamp/value). Dedup = downsampling with zero offset.
- `-maxIngestionRate` caps samples/s.
- Labels should arrive in a consistent order; otherwise the series-ID cache can miss. `-sortLabels=true` is the fallback, costs CPU.
- Backfill: `-maxBackfillAge` rejects old samples; old timestamps land in old monthly partitions and create parts there that may never be merged (see 4).

## 3. Storage layout
```plantuml
@startuml
skinparam shadowing false
folder "-storageDataPath" {
  folder "data/small/YYYY_MM" as small
  folder "data/big/YYYY_MM" as big
  folder "indexdb/<partition>" as idx
  folder "snapshots"
  folder "cache"
}
node "RAM" as ram {
  [in-memory parts\n(flushed per -inmemoryDataFlushInterval)] as mem
  [series-ID cache\n(storage/tsid)] as tsid
  [indexdb block caches] as ic
  [rollup result cache] as rc
}
mem --> small
small --> big : merge
tsid ..> idx : miss -> disk read ("slow insert")
@enduml
```
- Ingested rows buffer in memory (~1 s), go to in-memory parts, flushed to disk per `-inmemoryDataFlushInterval`.
- A **part** is a directory with `timestamps.bin`, `values.bin`, `index.bin`, `metaindex.bin`, `metadata.json` (`RowsCount`, `BlocksCount`, `MinTimestamp`, `MaxTimestamp`, `MinDedupInterval`).
- A **block** holds up to 8K raw samples of **one series**. Timestamps and values are compressed in separate streams (delta/gorilla-style + zstd) [unverified detail]. A series with few samples per block (low sample rate, short life) compresses worse.
- Data is grouped in **monthly partitions**. Each partition has its own indexdb.
- Background merges reduce file count, improve compression and query speed, and apply dedup/downsampling/deletions. A merge is skipped when the result would not fit in free disk space -> more parts -> slower queries. Keep >=20% free (`-storage.minFreeDiskSpaceBytes` stops accepting data below the threshold).
- Merges run per partition; partitions that stopped receiving data eventually stop merging. `/internal/force_merge?partition_prefix=YYYY_MM` forces a merge (extra CPU, IO, temp space).
- Size metrics: `vm_data_size_bytes{type="storage/small"|"storage/big"|"indexdb/file"|...}`.

Bytes/sample: the docs do not state a number. Commonly cited ~0.4-1.2 B/sample for regular gauges/counters [unverified]. We measure: `du` of `data/` / sample count.

## 4. IndexDB
Maps names to IDs and back. Index entry families (stored in a mergeset, an LSM-like sorted key-value structure) [unverified namespaces; the existence of both global and per-day families is documented]:

| Family | Meaning | Used for |
|---|---|---|
| MetricName -> TSID | register new series | ingestion of a new series |
| TSID/metricID -> MetricName | resolve names for results | every query result |
| tag(label=value) -> metricIDs | inverted index (sorted ID lists) | selector matching |
| (date, tag) -> metricIDs | per-day inverted index | queries with range shorter than the partition |
| date -> metricIDs | which series were active on a day | per-day listing |

Docs facts:
- Two index types: **global** (used when query range >= partition range) and **per-day** (shorter ranges). Global entries are created once per partition; per-day entries once per unique date a series is seen.
- So `indexdb` grows with time even for a constant series set. FAQ: with 30-40 labels and ~1 KB of `label=value` text per series, indexdb can reach up to 2x the `data` size.
- `-disablePerDayIndex` (v1.112.0+) disables per-day index for stable series sets: faster ingest, less disk. Re-enabling on existing data makes historical per-day data unsearchable. Prefer on a fresh install with low churn.
- New-series registration is "an order of magnitude slower" than a sample write to a known series.
- Deleted series stay in indexdb until their partition leaves retention.
- Downsampling/dedup do not shrink indexdb (series count unchanged).
- Indexdb rotation follows retention at 04:00 UTC by default (`-retentionTimezoneOffset`).

The entry families above were checked against the source of v1.154.0 (`index_db.go`); the exact rows per series are in section 11.

Implication: **cost of a label = bytes of `name=value` in MetricName->TSID, + one entry in tag->metricIDs per distinct value (posting list bytes per series), + the same again per day**. A label with value count V and series count S adds ~S ID-list entries + V keys.

## 5. Series-ID cache, slow inserts, memory
- VM keeps a cache `labels -> TSID/metricID` for active series (`storage/tsid`). Hit: sample goes straight to the series. Miss: lookup in indexdb on disk ("slow insert").
- Watch `vm_slow_row_inserts_total`, `vm_slow_metric_name_loads_total`, `vm_new_timeseries_created_total`. Docs: slow inserts >5% for >10 min = cache too small for the active series count.
- Docs rule of thumb: >1 CPU core per 100K ingested points/s means too many active series for the RAM.
- `-memory.allowedPercent` (default 60) / `-memory.allowedBytes` size internal caches; they do **not** bound query memory.
- Cache knobs: `-storage.cacheSize*` (default 0 = auto), `-cacheExpireDuration` (30m; raise above scrape interval if slow inserts alert while CPU/RAM are free), `-blockcache.missesBeforeCaching` (2), `-prevCacheRemovalPercent`.
- Go GC: default `GOGC=30`; `GOGC=100` trades memory for CPU.
- Headroom: 50% free RAM, 50% CPU, 20% disk.

## 6. Retention
- `-retentionPeriod`: default 1M (31 d), min 24h; units h/d/w/M/y.
- Monthly partitions; a partition is dropped on the first day of the next month after fully leaving retention; individual parts are removed on merge once fully outside. Maximum disk ≈ retention + 1 month.
- **Metric discontinued**: its samples expire by part/partition; its index entries live until the partition is dropped. There is no per-series TTL (per-series `-retentionFilter` is Enterprise; index is still not trimmed before `-retentionPeriod`).
- `delete_series` removes whole series (not time ranges), frees space only after merges; indexdb entries stay until partition expiry.
- `-futureRetention` (min 2d) allows future timestamps.

## 7. Cardinality control

| Mechanism | Detail |
|---|---|
| `-storage.maxHourlySeries` / `-storage.maxDailySeries` | cap *new* series per hour/day; excess dropped and logged; `-1` = track without enforcing (v1.140.0+); overshoot usually <1% |
| Metrics | `vm_hourly_series_limit_{current,max}_series`, `vm_hourly_series_limit_rows_dropped_total`, daily equivalents |
| Cardinality explorer | vmui, built on `/api/v1/status/tsdb`: top metric names, labels, label=value pairs by series count, labels with most unique values; current date by default, accepts selector and `focusLabel` |
| Stream aggregation / relabeling | drop or aggregate labels before storage (vmagent/ingest) |

`/api/v1/status/tsdb` is the primary source for **internal consumed storage by label**: `seriesCountByMetricName`, `seriesCountByLabelName`, `seriesCountByLabelValuePair`, `labelValueCountByLabelName` [field names unverified]. In cluster mode stats are summed over vmstorage nodes.

## 8. Query path and latency
- Selector -> indexdb lookup (intersect posting lists of matchers) -> metricIDs -> TSIDs -> metric names (for result labels) -> read blocks from parts -> rollup (rate etc.) -> aggregate.
- Cost drivers: number of series matched; number of parts (merge debt); raw samples scanned (range x series); lookbehind of rollups.
- Instant query `/api/v1/query`: lookbehind `step` default 5m. Range query `/api/v1/query_range`: step default 5m; lookbehind = median interval of the last 20 raw samples in the range; ephemeral points may repeat the last sample.
- `-search.latencyOffset` (30s default): newest samples are hidden; do not measure ingest->visible latency without this in mind (`/internal/force_flush` for tests).
- Default time range of `/api/v1/series`, `/api/v1/labels`, `/api/v1/label/<name>/values` is **the current day from 00:00 UTC** (not all time); `start`/`end` are rounded to days. This matters when measuring index-API latency: always pass explicit `start`/`end`.
- `/api/v1/series/count` scans all indexdbs; slow at tens of millions of series.
- Limits (defaults from flags page): `-search.maxConcurrentRequests` 2xCPU max 16; `-search.maxQueueDuration` 10s; `-search.maxQueryDuration` 30s; `-search.maxSeries` 30000 (series API); `-search.maxPointsPerTimeseries` 30000; `-search.maxSamplesPerSeries` 30000000; `-search.maxSamplesPerQuery` 1e9; `-search.maxUniqueTimeseries` auto from concurrency and memory; `-search.maxMemoryPerQuery` 0 (unbounded). Total query memory ≈ maxMemoryPerQuery x concurrency.
- Rollup result cache: `-search.disableCache`, `-search.cacheTimestampOffset` (5m), `-search.resetRollupResultCacheOnStartup`. **For latency benchmarks pass `nocache=1` or disable the cache, otherwise repeated queries measure the cache.**
- `trace=1` on a query returns an execution trace (ms); disable with `-denyQueryTracing`.
- MetricsQL: PromQL-compatible; `rate()` strips metric name unless `keep_metric_names`; `or` inside a selector; implicit subqueries (`rate(sum(x))`) give wrong/expensive results, write `sum(rate(x))`.

## 9. Caveats checklist
1. Series count, not sample count, drives RAM and index. Compute both.
2. Indexdb grows with days even with constant series (per-day entries) -> `-disablePerDayIndex` for static fleets.
3. Index size can exceed sample data with many/long labels.
4. Churn >> active series = slow, index-heavy; check indexdb/(indexdb+storage) ratio >0.5.
5. Backfilled old data creates parts in old partitions that may not merge.
6. Disk space: need free space for merges; <20% free degrades queries.
7. `du` size includes pending merges, snapshots (hard links) and indexdb; use `vm_data_size_bytes` to split.
8. Benchmarks: disable result cache, wait for merges to settle or force-merge to a defined state, pass explicit time ranges, warm the caches in a documented way, keep `-search.latencyOffset` in mind.
9. Single-node scale claim from docs: ~100M active series, 2M samples/s.
10. Query limits silently truncate or fail (maxSeries, maxUniqueTimeseries); check responses for errors in the harness, not only latency.

## 10. Observability of VM itself (what the harness reads)

| Quantity | Source |
|---|---|
| CPU, RSS | `/proc` of the VM process (cgroup), `process_cpu_seconds_total`, `process_resident_memory_bytes` |
| Storage split | `vm_data_size_bytes{type=...}` |
| Physical size | `du -sb -storageDataPath` (data, indexdb, cache separately) |
| Series internals | `/api/v1/status/tsdb`, `vm_new_timeseries_created_total`, `vm_cache_size_bytes{type=...}` |
| Slow inserts | `vm_slow_row_inserts_total`, `vm_slow_metric_name_loads_total` |
| Parts/merges | `vm_parts{type=...}`, `vm_active_merges{type=...}` |
| Query latency | client-side timing + `vm_request_duration_seconds` + `trace=1` |

## 11. Why three small values cost megabytes
**Short answer.** VictoriaMetrics does not store "the label has 3 values". It keeps a separate record for **every series** (here 100 002) and repeats that record **for every day** (here 15). The 3 values of 5 bytes are only a label on the card; the cost is the number of cards. Samples are not touched by a label at all.

### 11.1 Two stores: the ledger and the card catalogue
Think of a library. Every series (one metric with one set of labels) is a book. VictoriaMetrics keeps two things:

- **The ledger (samples).** For each series, a list of "time, number" pairs, packed and compressed. It contains no label text, only numbers. This is the large part of the disk.
- **The card catalogue (index).** To answer "give me all series with `env=prod`", VictoriaMetrics must find them without reading every ledger. The catalogue holds cards that say which series carry which labels. This is where labels live.

```plantuml
@startuml
skinparam shadowing false
rectangle "One series\nhttp_requests{job, instance, env=prod}" as S
database "LEDGER (samples)\nonly: time + number\nno label text" as D
database "CARD CATALOGUE (index)\nlabels -> which series\nlabel text lives here" as I
S --> D : every 30 s one number
S --> I : cards with its labels\n(again on every new day)
@enduml
```

Adding the label `env` therefore changes the catalogue, not the ledger.

### 11.2 Where the label text lives
The index is the "metaspace" for labels, and a new label grows it. But it is not a dictionary "value -> short ID" in which each value is written once. The index is a single sorted list of rows, and the label text is written **inside rows of three kinds**, because VictoriaMetrics must answer three questions quickly:

| Question | Row kind | What the row holds |
|---|---|---|
| What is series number 42? | series card | the full metric name with **all** labels, for this one series |
| Which series have `pod=pod-17`? | label list | `pod=pod-17` followed by the numbers of all series that have it |
| Which series of this metric have `pod=pod-17`? | combined list | metric name + `pod=pod-17` followed by the same kind of number list |

Samples refer to a series only by its number. The pod name is not in a sample block, which is why the sample space does not change.

```plantuml
@startuml
skinparam shadowing false
rectangle "Series number 42" as N
rectangle "Series card
http_requests{..., pod=pod-17}
one per series" as C
rectangle "Label list
pod=pod-17 -> 42, 977
one per value" as L
rectangle "Combined list
http_requests + pod=pod-17 -> 42, 977
one per value" as M
database "Samples
numbers under series 42
no label text" as S
N --> C
N --> L
N --> M
N --> S
@enduml
```

What is written once and what is repeated depends on how many series share a value:

- **Few values, many series** (environment: 3 values, 33 334 series each). The text `env=prod` is written once per list, which is nothing. The cost is the **series numbers** inside the lists: every series adds one number to the label list and one to the combined list. The series card also gets longer by key and value (about 11 bytes).
- **Many values, few series each** (pod: 50 000 values, 2 series each). Each list holds two numbers, so the list is mostly overhead plus the 30-byte text, and the text is written in three places (card, label list, combined list). This is the most expensive case.

So "the label text is stored once and rows refer to it" is true only for the lists, and only to the extent that series share a value. The series card always carries its own full copy, and the cards are never shared between series.

### 11.3 Why it repeats every day
VictoriaMetrics keeps these cards twice: once for the whole month (the global catalogue) and **once per day** (the per-day catalogue). The daily one makes queries for "the last hour" fast, because they look only at today's cards and ignore a year of history. The price: a series that lives 15 days has its cards written 15 times.

```plantuml
@startuml
skinparam shadowing false
skinparam rectangleBackgroundColor white
rectangle "ONE series with the new label env=prod" {
  rectangle "Month catalogue\n3 cards" as G
  rectangle "Day 1\n3 cards" as D1
  rectangle "Day 2\n3 cards" as D2
  rectangle "...\n" as DX
  rectangle "Day 15\n3 cards" as D15
}
G -[hidden]right- D1
D1 -[hidden]right- D2
D2 -[hidden]right- DX
DX -[hidden]right- D15
note bottom of D15
  x 100 002 series
  = 100 002 x 15 x 3 cards
end note
@enduml
```

### 11.4 The arithmetic
Each card is small. Cards are kept in sorted order and neighbours share most of their text, so after compression a card costs only a few bytes (mostly the 8-byte series number). Measured:

- 11.0 MB / 100 002 series = **110 bytes per series**;
- spread over 15 days: **about 7 bytes per series per day**, which is roughly 2 bytes per card.

| What | Size |
|---|---|
| What you counted: 3 values x 5 bytes | 15 bytes |
| What is stored: 100 002 series x 15 days x about 7 bytes | about 11 MB |

The bytes of the value itself are a small part: 5 bytes of text on a card of a few bytes after compression. That is why `k8s.pod.name` with 30 bytes is only 6 times more expensive than the environment name and not 20 times: its extra cost comes mostly from having 50 000 different values (a separate group of cards per value and day), not from the length.

### 11.5 What about the samples?
The ledger of a series is cut into **blocks** of up to 8192 numbers. A block holds time and number pairs and a small header with the series ID. A label does not appear there. A new label cannot make a number take more space.

Why then did the sample space of different runs differ by up to about 20 MB (1 %)? Because the ledger is written in pieces. Incoming data goes into small files (**parts**), and in the background VictoriaMetrics **merges** them into bigger files; a merge joins the pages of the same series into full blocks. If a run stops with a few parts more or less merged, the same numbers sit in more, smaller blocks, each with its own header. That changes the size by about a percent, in either direction, whatever the labels are.

```plantuml
@startuml
skinparam shadowing false
rectangle "Part 1\nseries A: block, series B: block" as P1
rectangle "Part 2\nseries A: block, series B: block" as P2
rectangle "Part 3\nseries A: block, series B: block" as P3
rectangle "After merge\nseries A: 1 full block\nseries B: 1 full block" as M
P1 --> M
P2 --> M
P3 --> M
note bottom of M
  fewer blocks = fewer headers = smaller files
  unmerged state differs from run to run
end note
@enduml
```

This is confirmed by two runs that recorded the number of blocks: one ended with 1 083 979 blocks in 8 parts, the other with 1 125 018 blocks in 9 parts, and the second used 4.1 MB more sample space, about 100 bytes per extra block. So: **a label adds nothing to the sample space, and differences of about 1 % between runs are layout noise.**

### 11.6 What to remember
- A label costs **per series and per day**, not per distinct value: cost is about (series) x (days) x (a few bytes).
- The length of the value matters little; the number of different values matters more, because every value gets its own lists and every series card carries its own copy of the text.
- The index (the label "metaspace") is the only place that grows when you add a label; the samples do not.
- The sample space does not grow with a label.
- The daily catalogue is the multiplier: with `-disablePerDayIndex` the same label costs 7 to 40 times less (Q2), at the price of slower queries over short time ranges.

## Q1 implications (hypotheses)
Alias label `B == A`, V distinct values = 0.1/1/10 % of S series.

| Aspect | Expectation | How to check |
|---|---|---|
| Series count | unchanged (B is a function of A) | `/api/v1/status/tsdb` |
| Sample data (`data/`) | unchanged | `vm_data_size_bytes{type=storage/*}` |
| Active-series cache entry | larger key (longer label set) | `vm_cache_size_bytes`, slow insert rate |
| IndexDB | + `B=v` family: S ID-list entries + V keys, + per-day repeat; + bytes of label in name index | `vm_data_size_bytes{type=indexdb/*}`; repeat with `-disablePerDayIndex` |
| Ingest CPU | small increase per new series (more index entries); steady-state ~unchanged if cache hit | CPU per 100K samples/s |
| Read by A vs by B | equal posting-list size; no difference expected for selectors; slightly larger result names | latency of `sum by (A)` vs `sum by (B)`, `/api/v1/series`, label values |
| Dependence on V | grows with V (more keys, shorter posting lists) | 0.1 / 1 / 10 % |

Decision for the real test: also vary per-day index on/off, since it multiplies the index cost per label by the number of days.

## Open points to confirm in the harness
- Exact bytes/sample at our profile.
- Index entry layout size per label (diff of indexdb between baseline and alias variants gives it directly).
- Cluster vs single-node index behaviour.
