---
title: "Task 10 results: Q3, data and index space of an alias attribute B, 15 days"
role: "measured data space and index space of 100k series with and without an alias label B (value equal to A) for three OTEL attributes, retention 15 days at 30 s; comparison with the Q2 formula; the 1-year case is pending"
task: 10-victoriametrics
covers: [answer to Q3, deployment.environment.name, k8s.pod.name, k8s.deployment.name, 15 days, data space, index space, formula check]
keywords: [VictoriaMetrics, alias attribute, data space, index space, retention, k8s.pod.name, indexdb, measurement]
related: [results-q2.md, results.md, scripts/q3_calc.py, scripts/campaign_q2.sh, raw/q3.json, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - results: Q3, three OTEL attributes, 15 days

## Summary
Measured, not computed: one metric of 100 002 series, 15 days at 30 s (4.32 G samples), VictoriaMetrics v1.154.0, a fresh instance per run. B is a copy of A in steady state (long after B was added), so the series count is the same in all runs. Both spaces grow (increase against a run without B):

| Attribute | 15 d: data | 15 d: index | 15 d: total | 1 y: data | 1 y: index | 1 y: total |
|---|---|---|---|---|---|---|
| `deployment.environment.name`, 5 B, 3 values | +16.6 MB | +11.0 MB | **+27.7 MB** | noise | +296.5 MB | **+296.5 MB** |
| `k8s.pod.name`, 30 B, 50 000 values | +22.7 MB | +70.5 MB | **+93.2 MB** | | | |
| `k8s.deployment.name`, 15 B, 1 000 values | +12.3 MB | +27.6 MB | **+39.9 MB** | | | |

15 d is 15 days at 30 s; 1 y is 365 days at 5 min. Empty cells are not measured yet. "Noise": the difference of the data space (here -6 MB of 5.4 GB) is below the run-to-run spread of the merge state and is not a result; the total is then the index only.

Takeaways:
- Total increase is 28 / 93 / 40 MB, about 1.3 / 4.4 / 1.9 % of the 2.1 GB database; the data part is 60 % of it for the environment name and 24 % for the pod name.
- Index increase is set by the label size and the distinct values: the pod name costs 6 times the environment name.
- Data space also grows, by 12 to 23 MB; this is more than I assumed earlier (0), see section 3.
- The Q2 index formula holds within 3 to 45 %: 16 / 87 / 27 MB predicted against 11 / 71 / 28 MB measured.
- 1 year (365 days, 5 min), environment name: the index grows 27 times more than at 15 days (+296 MB), the data difference is within noise (the sign is negative, so it cannot be growth). The pod and deployment cases are still being measured.

## Contents
- [1. Setup](#1-setup)
- [2. Results](#2-results)
- [3. Data space](#3-data-space)
- [4. Formula check](#4-formula-check)
- [5. Limits](#5-limits)

## 1. Setup
- Fleet: `http_server_requests_seconds_count` only, 16 667 services x 6 series = 100 002 series, 30 s interval, 15 calendar days of history, per-day index on.
- X is a function of the series (`-xmode dep`) with the key length 6; values and lengths as in the table. Runs `q3-ref-d15`, `q3-env-d15`, `q3-pod-d15`, `q3-dep-d15`; one run each.
- Data space is the sample storage reported by VictoriaMetrics (`vm_data_size_bytes`, storage parts); index space is `indexdb`. Both match `du` of the data directory within 0.1 %. Sizes are read after the settle step (merges done).

## 2. Results
Increase against the run without B, MB:

![Increase, MB](images/q3-d15-abs.png)

Per series: B adds 110 (environment), 705 (pod) and 276 (deployment) bytes to the index, and 166, 227 and 123 bytes to the data space.

## 3. Data space
Why a label with 3 values costs megabytes at all, from the source of v1.154.0: [tutorial, section 11](victoria-metrics-tutorial.md#11-why-three-small-values-cost-megabytes).

- Index: the label text is written in the rows of every series and again for every day, so the cost is per series and day (110 bytes per series over 15 days), not per distinct value.
- Sample space: a sample block holds timestamps and values of one series, never a label. A label cannot add bytes to a block. The measured differences (+12 to +23 MB at 15 days, -6 MB at 1 year) are the merge state: the number of blocks and parts differs between runs. The block count per run was not saved; `run10.py` now saves it (`parts.json`) and the repeats will confirm it.
- Reported value: sample space increase = 0, with a run-to-run spread of about +-20 MB on 2 GB (1 %).

## 4. Formula check
$$\Delta I = S\,(5.9 + 7.0\,D + 0.48\,L + 0.62\,L\,D) + 61.7\,U\,D \qquad (S = 100\,002,\ D = 15)$$

| Attribute | Predicted, MB | Measured, MB | Error |
|---|---|---|---|
| `deployment.environment.name` | 16.0 | 11.0 | +45 % |
| `k8s.pod.name` | 86.7 | 70.5 | +23 % |
| `k8s.deployment.name` | 26.7 | 27.6 | -3 % |

The formula over-predicts the small additions. The Q2 calibration used X on 600 k series with 1 % distinct values, so a label with 3 values or 50 000 values of 30 bytes is at the edge of what it saw. For these inputs prefer the measured numbers.

## 5. Limits
- Scope is the steady state: B has existed for longer than the retention, and nothing else changed. The transition when B is first added (old series without B still in the index until they expire) is not included.
- One metric of 100 002 series, Micrometer profile; the real fleet has several metrics, the cost per series stays the same.
- One run per case so far; differences under about 1 % of data space are within what a repeat has to confirm.
- 1 year at 5 min: pending. A first attempt was invalid: the harness started VictoriaMetrics with `-retentionPeriod=3M` and dropped history older than 90 days; it is fixed (`run10.py --retention`).

Script: [`scripts/q3_calc.py`](scripts/q3_calc.py), data: [`raw/q3.json`](raw/q3.json).
