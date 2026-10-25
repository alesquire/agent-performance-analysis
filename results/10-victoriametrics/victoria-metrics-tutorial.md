---
title: "VictoriaMetrics tutorial: how samples and labels are stored"
role: "short tutorial for task 10: how VictoriaMetrics (single-node) stores samples and the label index (IndexDB), what is written when a new series, a new label value or a new day arrives, what an alias label costs; two pictures carry the structure; based only on the VictoriaMetrics documentation and source code (v1.154.0), no measurements"
task: 10-victoriametrics
covers: [samples and IndexDB, MetricName, metric group, MetricID, TSID, label order, global index, per-day index, index row kinds, insert and merge, alias label, estimate of the index increase, practical notes]
keywords: [VictoriaMetrics, indexdb, MetricName, metric group, TSID, MetricID, global index, per-day index, mergeset, series, label, alias, retention, disablePerDayIndex]
related: [results-q3.md, results-q4.md, results-q2.md, scripts/index_picture.py, scripts/index_picture_calc.py, ../../plan/10-victoriametrics/task.md]
sources: "VictoriaMetrics docs (FAQ, single-server, keyConcepts, troubleshooting) read 2026-10-19; row kinds, TSID, MetricID, label order and merge checked in the v1.154.0 source (lib/storage, lib/mergeset, lib/encoding); no measurement results are used"
---
# VictoriaMetrics tutorial

## Summary
VictoriaMetrics keeps two separate stores. **Samples** are blocks of numbers with no label text. **IndexDB** knows which labels every series has; label text lives only there. When a new series arrives, VictoriaMetrics writes a fixed set of rows into IndexDB, and writes the per-day part of that set again on every day the series is active. Two pictures show the rows, their layout and their size; the text only adds what the pictures do not say. A label costs space in IndexDB per series and per day, so a label with 3 values costs about as much as one with 3 000.

## Contents
- [Summary](#summary)
- [1. Two stores](#1-two-stores)
- [2. What identifies a series](#2-what-identifies-a-series)
- [3. What IndexDB contains](#3-what-indexdb-contains)
- [4. The index in one picture](#4-the-index-in-one-picture)
- [5. A new series arrives](#5-a-new-series-arrives)
- [6. Insert and merge](#6-insert-and-merge)
- [7. An alias label](#7-an-alias-label)
- [8. Practical notes from the docs](#8-practical-notes-from-the-docs)

## 1. Two stores
```plantuml
@startuml
skinparam shadowing false
skinparam defaultTextAlignment center
package "One monthly partition, e.g. 2026_10" {
  database "SAMPLES\ndata/small, data/big\nblocks of timestamps and values\nno label text" as S
  database "INDEXDB\nindexdb/2026_10\nwhich labels each series has\nall label text lives here" as I
}
rectangle "Series\nhttp_requests{env=prod, pod=pod-1}" as X
X --> S : every sample
X --> I : once per new series,\nagain on every new day
@enduml
```

- **Samples** are written in small **parts** that background merges join into bigger ones. A **block** inside a part holds up to 8192 timestamps and values of one series and starts with the TSID of the series, so it has no label text.
- **IndexDB** is one sorted list of rows (key and value; the first byte of the key is the kind). All label text is in these rows.
- Since v1.133.0 every monthly partition has its own IndexDB, dropped together with the partition when it leaves retention; older versions have one IndexDB for the whole retention.

## 2. What identifies a series
Example: a sample arrives as `http_requests{pod="pod-1", env="prod"}`, 5 requests.

| Term | What it is | In the example |
|---|---|---|
| Metric group | just the metric name, the value of `__name__` | `http_requests` |
| MetricName | the metric group plus all labels in a fixed order: the full text identity of a series | `http_requests{env="prod", pod="pod-1"}` (the labels came as `pod`, `env` and are reordered) |
| MetricID | an 8-byte number given to a series when it is first seen; IndexDB uses it as the short handle of the series | `1` here for simplicity; real ones start from the current time in nanoseconds and grow by 1 for each new series |
| TSID | a 24-byte record: hash of the metric group (8 B), hash of the value of the first label (4 B), hash of the value of the second label (4 B), MetricID (8 B) | hash(`http_requests`), hash(`prod`), hash(`pod-1`), 1 |

```plantuml
@startuml
skinparam shadowing false
skinparam defaultTextAlignment center
rectangle "MetricName\nhttp_requests{env=prod, pod=pod-1}" as N
rectangle "MetricID\n1" as M
rectangle "TSID\nhash(http_requests), hash(prod), hash(pod-1), MetricID 1" as T
rectangle "Sample block\nstarts with TSID" as B
N --> M : new series gets a number
M --> T
T --> B
@enduml
```

Another series with the same group, `http_requests{env="prod", pod="pod-2"}`, has a different MetricName, its own MetricID (2) and its own TSID.

- **TSID is not a hash of all labels.** It has 24 bytes for 2 labels or for 40; the other labels are not in it. Only the MetricID makes a series unique; the three hashes keep related series next to each other, because sample blocks are sorted by TSID.
- **What are JobID and InstanceID?** The names come from Prometheus, where `job` is a service and `instance` is one process of it (`app:8080`). The source defines `JobID` as "the id of an individual job (aka service)" and `InstanceID` as "the id of an instance (aka process)". In reality they are only hashes of the values of the first and the second label, and the source adds "it is OK if their meaning differ from their naming". Here `JobID` is hash(`prod`) and `InstanceID` is hash(`pod-1`). The labels `job` and `instance` are not required; a series with fewer than two labels leaves the unused field at 0.
- **Label order** (`commonTagKeys` in `metric_name.go`): job-like keys first (`namespace`, `ns`, `datacenter`, `dc`, `environment`, `env`, `cluster`, `service`, `job`, `model`, `type`, `sensor_type`, `db`), then instance-like keys (`instance`, `host`, `server`, `pod`, `node`, `device`, `tenant`, `client`, `name`, `measurement`), then all other keys alphabetically. The first letter may also be upper case. With a duplicate key the last value wins.

## 3. What IndexDB contains
There is no table of label values: label text is written inside the rows below.

**Global rows**, written once per series (per partition):

| Kind | Key | Value | Used to |
|---|---|---|---|
| 3 | MetricID | the whole MetricName | turn a number back into a name |
| 2 | MetricID | TSID | find the sample blocks of a series |
| 1 | one label `key=value`, or the metric group, or a label together with the metric group | list of MetricIDs | find the series that have this label |

**Per-day rows**, written on every day the series receives data:

| Kind | Key | Value | Used to |
|---|---|---|---|
| 5 | date, MetricID | none | list the series active on a day |
| 7 | date, the whole MetricName | TSID | find a known series when a sample arrives |
| 6 | date and a label, as in kind 1 | list of MetricIDs | find series by label for a short time range |

```plantuml
@startuml
skinparam shadowing false
skinparam defaultTextAlignment center
package "IndexDB" {
  package "GLOBAL: once per series" as G {
    rectangle "3: MetricID to MetricName" as R3
    rectangle "2: MetricID to TSID" as R2
    rectangle "1: label to MetricIDs" as R1
  }
  package "PER DAY: again on every day" as P {
    rectangle "5: date, MetricID" as R5
    rectangle "7: date, MetricName to TSID" as R7
    rectangle "6: date, label to MetricIDs" as R6
  }
}
rectangle "Sample blocks" as B
R1 --> R3 : MetricIDs found, get names
R6 --> R3
R2 --> B : TSID finds the blocks
@enduml
```

**How the rows look inside** (`index_db.go`, `metric_name.go`). IndexDB is a mergeset: a sorted list of byte strings called **items**. There are no columns and no separate "value": the tables above split an item into key and value only for reading. An item is the kind byte, then the fields joined without gaps. Text fields (`__name__`, label key, label value) end with the byte `\x01`; MetricID and date are 8 bytes, big-endian; the TSID is 24 bytes; a list of MetricIDs is 8 bytes per ID, appended at the end of the item.

| Kind | Item layout (bytes in order) |
|---|---|
| 3 | `03` MetricID, MetricName |
| 2 | `02` MetricID, TSID |
| 1, label | `01` key `\x01` value `\x01` MetricID, MetricID, ... |
| 1, metric group | `01` `\x01` group `\x01` MetricID, ... (the key is empty) |
| 1, label with group | `01` `\xfe` length of group, group, key `\x01` value `\x01` MetricID, ... |
| 5 | `05` date, MetricID |
| 7 | `07` date, MetricName, `\x02`, TSID |
| 6 | the same as kind 1 with the date after the `06` |

MetricName inside kinds 3 and 7 is the group with `\x01`, then every label as key `\x01` value `\x01`. A byte `\x00`, `\x01` or `\x02` inside a text is written as `\x00` followed by `0`, `1` or `2`.

Take series A (MetricID 1) and B (MetricID 2) from the example, on day 20751 (2026-10-25). Because the list is sorted, the items stand in this order; `|` only marks field borders, it is not stored:

```
03 | 1 | http_requests \x01 env \x01 prod \x01 pod \x01 pod-1 \x01
03 | 2 | http_requests \x01 env \x01 prod \x01 pod \x01 pod-2 \x01
02 | 1 | TSID of A
02 | 2 | TSID of B
05 | 20751 | 1
05 | 20751 | 2
06 | 20751 | \x01 http_requests \x01 | 1, 2
06 | 20751 | env \x01 prod \x01 | 1, 2
06 | 20751 | pod \x01 pod-1 \x01 | 1
06 | 20751 | pod \x01 pod-2 \x01 | 2
06 | 20751 | \xfe 13 http_requests env \x01 prod \x01 | 1, 2
06 | 20751 | \xfe 13 http_requests pod \x01 pod-1 \x01 | 1
06 | 20751 | \xfe 13 http_requests pod \x01 pod-2 \x01 | 2
07 | 20751 | http_requests \x01 env \x01 prod \x01 pod \x01 pod-1 \x01 \x02 | TSID of A
07 | 20751 | http_requests \x01 env \x01 prod \x01 pod \x01 pod-2 \x01 \x02 | TSID of B
```

The kind 1 items look like the kind 6 items without the date; they stand before kind 2. The two items `env=prod` for A and B are one item with two IDs only after a merge; before it they are two items that differ in the last 8 bytes. Three things follow from the layout:

- **Search is a prefix scan.** To find `env="prod"` for today, VictoriaMetrics seeks to `06 | 20751 | env \x01 prod \x01` and reads items while this prefix holds; the rest of each item is the list of MetricIDs. Kinds do not mix, because the kind byte is the first byte.
- **Label text is repeated in several kinds.** The text `pod-1` stands in kind 3, kind 7, kind 6 (twice, plain and with the group), and in the same kinds of the global index; there is no shared dictionary. This is why the label size multiplies (section 4).
- **Neighbours share prefixes.** Items of kind 7 of one day start with the same bytes (`07`, date, group, first labels), and block encoding stores a shared prefix once (section 6).

- **A query** `http_requests{env="prod"}` for the last hour reads the kind 6 rows of today, gets the list of MetricIDs, turns them into names (kind 3) and TSIDs (kind 2), and reads those sample blocks. The per-day index is used if the query range is shorter than the partition, the global index otherwise.
- **Merged rows.** A row of kind 1 or 6 holds up to 64 MetricIDs, so a label shared by 1 000 series is stored as about 16 rows with the same key.
- **`-disablePerDayIndex`** drops kinds 5, 6 and 7 and adds a global kind 0 (MetricName to TSID). Kind 4 marks deleted series.

## 4. The index in one picture
![IndexDB row kinds and their logical size](images/index-map.png)

The picture puts the entities, the six row kinds, global against per day, and the logical size of every kind together for 100 002 series over one year. The sizes are computed from the row layout in the source ([`scripts/index_picture_calc.py`](scripts/index_picture_calc.py), [`scripts/index_picture.py`](scripts/index_picture.py)), before block compression, not measured. Two kinds dominate: kind 7 (the whole name of every series, on every day) and kind 6 (the labels again, per day). The picture assumes one global index; with monthly partitions a year has 13 and the global kinds are 13 times larger (`INDEX_PARTS=13` in the script).

## 5. A new series arrives
Series A is stored. Series B arrives for the first time; it differs from A only by the pod, so `pod=pod-2` is a **new label value** and `env=prod` is an old one.

- A: `http_requests{env="prod", pod="pod-1"}`, MetricID 1
- B: `http_requests{env="prod", pod="pod-2"}`, MetricID 2

B writes these global rows. **New key** means no row with this key existed; **old key** means a row exists and B only adds its MetricID to it.

| Kind | Key | Value | Key is |
|---|---|---|---|
| 3 | 2 | MetricName of B | new |
| 2 | 2 | TSID of B | new |
| 1 | `http_requests` | 2 | old |
| 1 | `env=prod` | 2 | old |
| 1 | `pod=pod-2` | 2 | **new** |
| 1 | `http_requests` together with `env=prod` | 2 | old |
| 1 | `http_requests` together with `pod=pod-2` | 2 | **new** |

The per-day rows are the same 7 with the date in front (kinds 5, 7, 6), written again on every day B receives data. For a series with n labels (not counting the metric name) that is 3 + 2n rows: 2 for the series itself, 1 for the metric group, 2 for every label (the label alone, and the label with the metric group).

| What happens | Global rows | Per-day rows |
|---|---|---|
| A sample arrives for a series already seen today | none | none |
| The same series gets its first sample on a **new day** | none | 3 + 2n |
| A **new series**, label values seen before | 3 + 2n | 3 + 2n |
| A **new series** with a **new label value** | 3 + 2n, two of them new keys with new text | 3 + 2n, two of them new keys |
| A **new month** begins and the series continues | 3 + 2n again, in the new partition (v1.133.0 and later) | 3 + 2n per day |

Changing a label value on a running application creates a new series with a new MetricID and the full set of rows. That is what churn costs.

**Does the index grow faster than linearly?** The number of rows does not: a series always writes the same number of rows, and no row depends on how many other series exist. The total is series x (3 + 2n) x (1 + days). The only irregularity is that a value shared by N series takes about N / 64 rows.

## 6. Insert and merge
The rows are written fast in a raw form, and a background merge turns them into the compact form.

- **At insert** every row is a separate entry. A new series adds its rows, and each row of kind 1 or 6 carries **one** MetricID. Entries wait in an in-memory block (up to 64 KB), sorted by key, and become an in-memory part within a second. Nothing is folded yet.
- **At merge** several sorted parts become one bigger part. Only kinds 1 and 6 change: rows with the same key are folded into one row with sorted MetricIDs, up to 64 (`mergeTagToMetricIDsRows`). Kinds 2, 3, 5, 7 have unique keys and are only sorted into place. A row that already has 64 MetricIDs is copied as it is.
- **Example**, `env=prod` (key header 10 B, plus 8 B per MetricID) on 130 series: just inserted, 130 rows of 18 B = 2 340 B; after a merge, rows of 64, 64 and 2 MetricIDs = 3 x 10 + 130 x 8 = 1 070 B. The row with 2 MetricIDs grows to 64 as more series arrive.
- **A block on disk** holds up to 64 KB of sorted rows: the common prefix of the rows is stored once, each row keeps only the part after the prefix it shares with the previous row, and the result is compressed with zstd (stored plain if zstd saves less than 10 %). The zstd level depends on the size of the part (level -5 up to 65 536 rows, higher for bigger merges), so the same rows take less space after a bigger merge.

So the sizes in the pictures are sizes before compression: the code gives the structure and an upper bound, not the size on disk, which depends on how similar neighbouring rows are and on the merge state.

## 7. An alias label
An alias is a new label with the same value as an existing one, for example `k8s_pod_name` next to `pod`.

![IndexDB with the label pod and its alias k8s_pod_name](images/index-map-alias.png)

The picture adds `pod` to the same series, then the alias `k8s_pod_name` (a 30-byte Deployment pod name, 50 001 pods). Every bar is stacked: the series without pod, the original `pod`, and the alias. The table at the bottom gives the formula of every kind with the numbers of the example.

- **Where it is added:** kinds 3 and 7 (the text of the label, K + V + 2 bytes in every series name, kind 7 on every day) and kinds 1 and 6 (2 rows per distinct value and 2 MetricIDs per series). Kinds 2 and 5 do not change.
- **Why few values still cost:** the text in kinds 3 and 7 is paid per series and per day, whatever the number of values; the number of values U only enters kinds 1 and 6. So a label with 3 values costs about as much as one with 3 000 in kinds 3 and 7, which are most of the cost. The exact bytes for the 3-value case are in [results-q3.md](results-q3.md#6-logical-size-of-the-new-rows-3-values).
- **The key counts like the value:** K and V enter the formulas as K + V + 2. A longer key costs more in the logical size; how much of it survives compression is a measured question ([results-q4.md](results-q4.md)).
- **TSID and sort order:** the TSID changes only if the new label becomes one of the first two labels of the series (section 2); `pod` and `k8s_pod_name` do not.
- **To estimate your case:** put S, P, D, K, V, U into the four formulas of the picture. The result is the logical increase before compression.

## 8. Practical notes from the docs
- Limits: 40 labels per series (`-maxLabelsPerTimeseries`), 4 KiB per label value (`-maxLabelValueLen`).
- FAQ: with 30-40 labels and about 1 KB of `label=value` text per series, IndexDB can reach up to 2x the sample data.
- `-disablePerDayIndex` (v1.112.0+) is meant for stable sets of series: faster ingestion, less disk. Turning it on after the fact makes older per-day data unsearchable.
- VictoriaMetrics keeps a cache from labels to TSID for active series. A miss means a slow read of IndexDB ("slow insert"); the docs say slow inserts above 5 % for over 10 minutes mean the cache is too small for the active series count (`vm_slow_row_inserts_total`).
- Retention (`-retentionPeriod`, default 1 month) works by partition. Index rows of a discontinued series stay until its partition is dropped; deleting a series does not free index space before that.
- Cardinality limits: `-storage.maxHourlySeries`, `-storage.maxDailySeries`. Top labels and values by series count: `/api/v1/status/tsdb` or the vmui cardinality explorer.
- Sizes by store: `vm_data_size_bytes{type="storage/*"}` for samples, `type="indexdb/*"` for the index.
- `/api/v1/series`, `/api/v1/labels` and label-values APIs default to the current day; pass explicit `start` and `end`. For latency tests disable the result cache (`nocache=1`).
