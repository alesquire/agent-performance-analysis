---
title: "Task 10 results: Q3, space cost of an alias attribute B for three OTEL attributes"
role: "measured index and sample space of 100k series with and without an alias label B (value equal to A) for three OTEL attributes, retention 15 days at 30 s and 1 year at 5 min; run-to-run noise; comparison with the Q2 formula"
task: 10-victoriametrics
covers: [answer to Q3, logical row sizes of the 3-value example, deployment.environment.name, k8s.pod.name, k8s.deployment.name, 15 days, 1 year, index space, sample space, noise, formula check]
keywords: [VictoriaMetrics, alias attribute, index space, sample space, retention, k8s.pod.name, indexdb, measurement noise]
related: [results-q2.md, results.md, victoria-metrics-tutorial.md, scripts/q3_calc.py, scripts/campaign_q2.sh, raw/q3.json, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - results: Q3, three OTEL attributes

## Summary
Measured on one metric of 100 002 series, VictoriaMetrics v1.154.0, a fresh instance per run, steady state (B has existed longer than the retention). B is a copy of A, so series and samples are the same with and without B.

Increase against the run without B, MB:

| Attribute | 15 d: data | 15 d: index | 15 d: total | 1 y: data | 1 y: index | 1 y: total |
|---|---|---|---|---|---|---|
| `deployment.environment.name`, 5 B, 3 values | 0 | +11.0 | **+11.0** | 0 | +296.5 | **+296.5** |
| `k8s.pod.name`, 30 B, 50 000 values | 0 | +70.5 | **+70.5** | 0 | +1799.2 | **+1799.2** |
| `k8s.deployment.name`, 15 B, 1 000 values | 0 | +27.6 | **+27.6** | 0 | +749.6 | **+749.6** |

15 d is 15 days at 30 s; 1 y is 365 days at 5 min. Data (sample space) is 0: a label is not stored in sample blocks, so it cannot add or remove a byte there (tutorial, section 1). The differences between the raw sample sizes of runs (-6 to +23 MB, section 2) are the merge state of the harness: identical reference runs differ by 16.4 MB (section 3).

Takeaways:
- Data is 0 by design of the storage (tutorial, section 1); the index is the whole cost.
- The index increase scales with retention: for the same label it is 25 to 27 times larger for a year than for 15 days.
- The pod name costs 6 times the environment name, because of its 50 000 values.
- The 1-year pod case was run twice: +1799.2 and +1861.1 MB.
- The index size also fluctuates between identical runs (a repeated reference run differs by 12 MB at 15 days), so +11 MB cannot be told from zero, and the other 15-day values carry about +-12 MB of uncertainty.
- The Q2 formula is within 3 to 45 % of the measurement (section 4).

## Contents
- [1. Setup](#1-setup)
- [2. Measured sizes](#2-measured-sizes)
- [3. Noise](#3-noise)
- [4. Formula check](#4-formula-check)
- [5. Limits](#5-limits)
- [6. Logical size of the new rows, 3 values](#6-logical-size-of-the-new-rows-3-values)

## 1. Setup
- Fleet: `http_server_requests_seconds_count` only, 16 667 services x 6 series = 100 002 series, per-day index on.
- 15 days at 30 s: 4.32 G samples. 1 year at 5 min: 10.5 G samples, 13 monthly partitions.
- B is a function of A (`-xmode dep`), key length 6; values and lengths as in the table. Runs `q3-ref-*`, `q3-env-*`, `q3-pod-*`, `q3-dep-*` for `d15` and `d365`; reference and pod runs are repeated (`-r2`) to measure the noise.
- Sizes are read from VictoriaMetrics after the settle step (`vm_data_size_bytes`: sample parts and `indexdb`); they match `du` of the data directory within 0.1 %.
- A first attempt at 1 year was invalid: the harness started VictoriaMetrics with a 3-month retention and dropped older history. Fixed (`run10.py --retention`); those runs were deleted.

## 2. Measured sizes
All values in MB. Increase = run with B minus the reference of the same retention.

| Retention | Run | Sample space (raw) | Index space | Index increase |
|---|---|---|---|---|
| 15 days | reference | 2049.3 | 80.5 | |
| 15 days | reference, repeat | 2065.7 | 68.7 | |
| 15 days | environment | 2066.0 | 91.6 | +11.0 |
| 15 days | pod | 2072.0 | 151.1 | +70.5 |
| 15 days | pod, repeat | 2061.6 | 153.3 | +72.6 |
| 15 days | deployment | 2061.6 | 108.1 | +27.6 |
| 1 year | reference | 5441.2 | 1700.0 | |
| 1 year | reference, repeat | 5437.2 | 1707.0 | |
| 1 year | environment | 5435.0 | 1996.5 | +296.5 |
| 1 year | pod | 5454.1 | 3499.2 | +1799.2 |
| 1 year | pod, repeat | 5454.6 | 3561.1 | +1861.1 |
| 1 year | deployment | 5456.5 | 2449.7 | +749.6 |

All planned runs are finished.

![Index space increase, 15 days](images/q3-d15-abs.png)

![Index space increase, 1 year](images/q3-d365-abs.png)

Per series, the index increase over 15 days is 110 (environment), 705 (pod) and 276 (deployment) bytes; over a year 3.0, 18.0 and 7.5 KB.

## 3. Noise
Two runs of the same configuration (reference, 15 days) gave:

- sample space 2049.3 and 2065.7 MB: **16.4 MB apart**, with the same 4.32 G samples and the same series;
- index space 80.5 and 68.7 MB: **11.8 MB apart**.

So differences of about 17 MB in the sample space and 12 MB in the index at 15 days are not a label effect. The sample space differences between the runs with B and the reference (-6 to +23 MB) are all inside this band, so the sample space increase of B is reported as 0. The cause is the merge state at the moment of measurement: VictoriaMetrics writes data in parts and merges them in the background, and the result depends on timing. The runs end with about 1.1 million blocks in 8 to 9 parts, while a fully merged state would have about 600 000 (see the [tutorial](victoria-metrics-tutorial.md#6-insert-and-merge)). The index is also written in parts and merged, which explains the spread of the reference index.

The pod repeat shows the other side: its index is reproducible (151.1 and 153.3 MB, 2 MB apart), its sample space again moves by 10 MB (2072.0 and 2061.6). The block counts explain the sample space: the pod repeat ended with 1 083 979 blocks in 8 parts, the reference repeat with 1 125 018 blocks in 9 parts. The difference of 41 039 blocks matches the difference of 4.1 MB in sample space (2061.6 against 2065.7) at about 100 bytes per block, close to the 81-byte block header plus the restart of compression. So the sample space follows the number of blocks, not the label.

Consequence: an index increase below about 12 MB (the environment name at 15 days) cannot be separated from zero. The 1-year reference repeat confirms it: sample space 5441.2 and 5437.2 MB (4.0 MB apart), index 1700.0 and 1707.0 MB (7.0 MB apart). The 1-year pod repeat gives an index of 3561.1 MB against 3499.2 MB (62 MB, 3.4 % apart; increase +1861.1 against +1799.2). The 1-year increases (297 to 1799 MB) are 5 to 40 times larger than the largest noise seen (7 MB for the reference, 62 MB for the pod).

A way to remove the merge noise is a forced merge before the measurement (`/internal/force_merge`); these runs did not use it.

## 4. Formula check
$$\Delta I = S\,(5.9 + 7.0\,D + 0.48\,L + 0.62\,L\,D) + 61.7\,U\,D \qquad (S = 100\,002)$$

| Attribute | Retention | Predicted, MB | Measured, MB | Error |
|---|---|---|---|---|
| environment | 15 days | 16.0 | 11.0 | +45 % |
| pod | 15 days | 86.7 | 70.5 | +23 % |
| deployment | 15 days | 26.7 | 27.6 | -3 % |
| environment | 1 year | 369.6 | 296.5 | +25 % |
| pod | 1 year | 2062.5 | 1799.2 | +15 % |
| deployment | 1 year | 618.8 | 749.6 | -17 % |

The formula holds within 25 % at 1 year, although the Q2 calibration (up to 28 days, validated at 60) is extrapolated 6 times, and within the 12 MB noise at 15 days. It over-predicts the label with few values and under-predicts the 1 000-value label at 1 year, where the value term of the Q2 model is the weakest.

## 5. Limits
- Scope is the steady state: B has existed for longer than the retention and nothing else changed. The transition when B is first added is not included.
- One metric of 100 002 series, Micrometer profile. A fleet with several metrics costs the same per series.
- One run per case so far; only the references and the pod case are repeated. The 15-day increases carry about +-12 MB of noise; the 1-year pod increase about +-60 MB (3 %), the environment and deployment ones are not repeated.
- The generator gives all series identical timestamps, which makes the absolute sample space smaller than with real scrape jitter; the increase caused by a label is not affected.

Script: [`scripts/q3_calc.py`](scripts/q3_calc.py), data: [`raw/q3.json`](raw/q3.json).

## 6. Logical size of the new rows, 3 values
Calculated from the row layout in the source (not measured; moved here from the tutorial, which now shows the layout in pictures). The example: the label `deployment.environment.name` (key 27 B) with 3 values of 5 B on 100 002 series of the metric `http_server_requests_seconds_count` (34 B), 15 days in one partition. Every series is active on all 15 days; the 3 values are split evenly, 33 334 series each. Sizes are the logical bytes of the rows as the code builds them (`index_db.go`): a kind byte (1 B), 8 B per date, 8 B per MetricID, and every key or value part followed by a 1-byte separator.

The six new row shapes:

| Row | What is in the key | Header bytes | Plus per MetricID |
|---|---|---|---|
| Kind 1, label | 1 kind + 28 (`deployment.environment.name` + separator) + 6 (value + separator) | 35 | 8 |
| Kind 1, label with metric group | 1 kind + 64 (marker 1, length 1, `http_server_requests_seconds_count` 34, key 27, separator 1) + 6 | 71 | 8 |
| Kind 6, label | 1 kind + 8 date + 28 + 6 | 43 | 8 |
| Kind 6, label with metric group | 1 kind + 8 date + 64 + 6 | 79 | 8 |
| Kind 3, MetricName of the series | the MetricName in the value grows by 27 + 5 + 2 separators | +34 per series | |
| Kind 7, MetricName of the series | the MetricName in the key grows by the same | +34 per series per day | |

Kinds 2 and 5 do not change. The TSID does not change, because `deployment.environment.name` is not a job-like or instance-like key.

Per series, rows just written (each entry is its own row):

| Where | Bytes |
|---|---|
| Global: kind 1 label 35 + 8, kind 1 composite 71 + 8, kind 3 growth 34 | 156 |
| One day: kind 6 label 43 + 8, kind 6 composite 79 + 8, kind 7 growth 34 | 172 |
| 15 days: 156 + 15 x 172 | 2 736 |

For 100 002 series that is **273 605 472 bytes**, the largest the new rows can be before background merges.

After merging (the settled index), the entries of one key are folded into rows of 64 MetricIDs, so the key header is paid once per 64 series. 33 334 series per value make 520 rows of 64 and one of 54: 521 rows per value, 1 563 rows per row shape.

| Row shape | Calculation | Bytes |
|---|---|---|
| Kind 1, label | 1 563 x 35 + 100 002 x 8 | 854 721 |
| Kind 1, label with metric group | 1 563 x 71 + 100 002 x 8 | 910 989 |
| Kind 3 growth | 100 002 x 34 | 3 400 068 |
| Kind 6, label, 15 days | 15 x (1 563 x 43 + 100 002 x 8) | 13 008 375 |
| Kind 6, label with metric group, 15 days | 15 x (1 563 x 79 + 100 002 x 8) | 13 852 395 |
| Kind 7 growth, 15 days | 100 002 x 15 x 34 | 51 001 020 |
| **Total** | | **83 027 568** |

- The 5 bytes of the values are not the cost. The largest item is the growth of the MetricName in kind 7 (51 001 020 B, 61 % of the total), because that key is rewritten for every series on every day.
- The MetricIDs alone are 100 002 x 8 B in each of 2 label rows x (1 global + 15 days) = 25 600 512 B.
- The per-day rows (kinds 6 and 7) are 77 861 790 B, 94 % of the total; the global rows are 5 165 778 B.
- This is the size before compression. IndexDB stores rows in blocks with a common key prefix and zstd, so the size on disk is smaller.
