---
title: "Task 10 results: Q4, label key env against deployment_environment_name"
role: "measured index and sample space of 100k series when the label env (3 B key) is replaced by deployment_environment_name (27 B key), values prod/dev/test, retention 15 days at 30 s and 1 year at 5 min, after a forced merge"
task: 10-victoriametrics
covers: [label key length, env, deployment_environment_name, 15 days, 1 year, index space, sample space, forced merge, noise]
keywords: [VictoriaMetrics, label key, index space, sample space, retention, forced merge, indexdb, measurement noise]
related: [results-q3.md, results-q2.md, victoria-metrics-tutorial.md, scripts/q4_calc.py, scripts/campaign_q2.sh, raw/q4.json, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - results: Q4, a longer label key

## Summary
The label `env` is replaced by `deployment_environment_name`, same three values (prod, dev, test, about 33 334 series each). One metric of 100 002 series, VictoriaMetrics v1.154.0, a fresh instance per run, sizes read after `/internal/force_merge`. Each variant was run twice.

| Retention | Index without the label | Index with `env` (mean of 2) | Index with the long key (mean of 2) | Long key against `env` |
|---|---|---|---|---|
| 15 days | 67.7 MB | 85.1 MB (+17.4) | 87.3 MB (+19.6) | **+2.2 MB**, inside the noise |
| 1 year | 1710.5 MB | 1958.6 MB (+248.1) | 2034.2 MB (+323.7) | **+75.6 MB (+3.9 % of the index)** |

Sample space is the same in all runs (2029.5 to 2029.6 MB at 15 days, 4985.2 to 4986.7 MB at 1 year).

Takeaways:
- Replacing `env` by the 27-byte key costs nothing at 15 days that can be told from noise, and about 76 MB at 1 year for 100 002 series, which is 756 bytes per series.
- That is 8 % of the logical upper bound of the extra key text (24 bytes in every per-series and per-day row, 907 MB): the index compresses the repeated key name well.
- Samples do not depend on the key length.

## Contents
- [1. Setup](#1-setup)
- [2. Measured sizes](#2-measured-sizes)
- [3. Noise](#3-noise)
- [4. Limits](#4-limits)

## 1. Setup
- Fleet: `http_server_requests_seconds_count` only, 16 667 services x 6 series = 100 002 series, per-day index on, `-retentionPeriod 14M`.
- 15 days at 30 s, and 1 year at 5 min (13 monthly partitions).
- Every series has the label; its value is a function of the series (`prod`, `dev`, `test`). The reference has no such label.
- `env` is a job-like key and sorts first; `deployment_environment_name` is an ordinary key (tutorial, section 2).
- New in this series: after the usual settle step the harness calls `/internal/force_merge`, waits until the sizes are stable and reads them again. Q3 did not do this. The tables below use the merged sizes.
- Runs `q4-ref-*`, `q4-env-*`, `q4-denn-*`, repeats `-r2`, for `d15` and `d365`. Script: [`scripts/q4_calc.py`](scripts/q4_calc.py), data: [`raw/q4.json`](raw/q4.json).

## 2. Measured sizes
All values in MB, after forced merge. Increase = run with the label minus the reference.

| Retention | Run | Sample space | Index space | Index increase |
|---|---|---|---|---|
| 15 days | reference | 2029.6 | 67.7 | |
| 15 days | `env` | 2029.5 | 82.4 | +14.7 |
| 15 days | `env`, repeat | 2029.5 | 87.8 | +20.1 |
| 15 days | `deployment_environment_name` | 2029.6 | 81.3 | +13.6 |
| 15 days | `deployment_environment_name`, repeat | 2029.6 | 93.2 | +25.5 |
| 1 year | reference | 4986.7 | 1710.5 | |
| 1 year | `env` | 4985.3 | 1941.7 | +231.3 |
| 1 year | `env`, repeat | 4985.2 | 1975.4 | +264.9 |
| 1 year | `deployment_environment_name` | 4986.7 | 2054.0 | +343.5 |
| 1 year | `deployment_environment_name`, repeat | 4986.7 | 2014.4 | +303.9 |

![Index space increase, 15 days](images/q4-d15-abs.png)

![Index space increase, 1 year](images/q4-d365-abs.png)

The same as a share of the index without the label:

![Index space increase in percent, 15 days](images/q4-d15-pct.png)

![Index space increase in percent, 1 year](images/q4-d365-pct.png)

At 1 year the two repeats of each variant do not overlap (`env` 231 and 265 MB, the long key 304 and 344 MB), so the difference of 76 MB is real; at 15 days the ranges overlap and no difference can be claimed.

## 3. Noise
- **Sample space with forced merge:** identical within 0.1 MB at 15 days and within 1.5 MB at 1 year. The two `env` runs are 1.4 MB smaller than the reference and the long-key runs at 1 year; this is 0.03 % and is not explained.
- **Sample space without forced merge** (sizes read after the settle step, as in Q3): 2066.9 to 2076.6 MB at 15 days and 5444.3 to 5455.8 MB at 1 year. The forced merge removes this noise.
- **Index space:** the forced merge does not make it reproducible. Two runs of the same variant differ by 5.4 MB (`env`) and 11.9 MB (long key) at 15 days, and by 33.7 and 39.6 MB at 1 year.

## 4. Limits
- Two runs per variant; at 1 year the difference of means (76 MB) is about twice the spread between runs of one variant (34 and 40 MB), so its size is uncertain by tens of MB.
- Steady state only: the label has existed for the whole retention.
- One metric of 100 002 series. A fleet with several metrics costs the same per series.
- Reads (latency, CPU) were not measured in this series.
- The extra key text is estimated from the row layout in the source: 24 bytes more in the kind 3 row (once per partition, 13 partitions) and in the kind 7 row (once per day, 365 days): 24 x (13 + 365) x 100 002 = 907 MB before merge and compression.
