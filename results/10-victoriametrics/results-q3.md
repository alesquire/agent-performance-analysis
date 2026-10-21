---
title: "Task 10 results: Q3, index cost of an alias attribute B for three OTEL attributes"
role: "numbers from the Q2 regression for adding an alias label B (value equal to A) to 100k series, three attributes, two retention cases; limits of the extrapolation"
task: 10-victoriametrics
covers: [answer to Q3, deployment.environment.name, k8s.pod.name, k8s.deployment.name, 15 days, 1 year, per-day index on and off, share of sample storage]
keywords: [VictoriaMetrics, alias attribute, formula, retention, k8s.pod.name, indexdb, per-day index]
related: [results-q2.md, results.md, scripts/q3_calc.py, raw/q3.json, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - results: Q3, three OTEL attributes

## Summary
No new runs: the numbers are the Q2 formula applied to the task inputs ($S = 100\,000$ series, B equal to A, so the series count and the samples do not change and the sample interval does not matter for the growth).

| Attribute, $L$ and $U$ | Retention | Data space growth | Index space growth | Data space without B (reference) |
|---|---|---|---|---|
| `deployment.environment.name`, 5 B, 3 values | 15 days, 30 s | **0** | **16 MB** | 5.6 GB |
| `deployment.environment.name`, 5 B, 3 values | 1 year, 5 min | **0** | **370 MB** | 13.7 GB |
| `k8s.pod.name`, 30 B, 50 000 values | 15 days, 30 s | **0** | **87 MB** | 5.6 GB |
| `k8s.pod.name`, 30 B, 50 000 values | 1 year, 5 min | **0** | **2.06 GB** | 13.7 GB |
| `k8s.deployment.name`, 15 B, 1 000 values | 15 days, 30 s | **0** | **27 MB** | 5.6 GB |
| `k8s.deployment.name`, 15 B, 1 000 values | 1 year, 5 min | **0** | **619 MB** | 13.7 GB |

Data space (samples) does not change: samples are stored per series ID and carry no labels (Q2: +-0.2 %). The reference column is an estimate, 100k series x samples per day x days x 1.3 B.

Index growth with the default per-day index. The 1-year column is an extrapolation (calibrated up to 28 days, validated at 60): treat it as +-20 %. With `-disablePerDayIndex` the same cases cost 2 to 53 MB (section 3).

## Contents
- [1. Formula and inputs](#1-formula-and-inputs)
- [2. Results](#2-results)
- [3. Per-day index off](#3-per-day-index-off)
- [4. Limits](#4-limits)

## 1. Formula and inputs
From [results-q2.md](results-q2.md), index growth in bytes:

$$\Delta I = S\,(5.9 + 7.0\,D + 0.48\,L + 0.62\,L\,D) + 61.7\,U\,D$$

with $S = 100\,000$, $D = 15$ or $365$, $L$ and $U$ of the attribute. $\Delta_{samples}=0$ because B is a function of A.

Example, `k8s.pod.name`, 15 days:

$$\Delta I = 100\,000\,(5.9 + 105 + 14.4 + 279) + 61.7 \cdot 50\,000 \cdot 15 = 40.4\ \text{MB} + 46.3\ \text{MB} = 87\ \text{MB}$$

## 2. Results
Data (samples) and index growth; the share is index growth over the estimated data space (about 1.3 B per sample, $S$ x samples per day x $D$: 5.6 GB at 30 s over 15 days, 13.7 GB at 5 min over a year).

| Attribute | Retention | Data growth, MB | Index growth, MB | Index growth, share of data |
|---|---|---|---|---|
| `deployment.environment.name` | 15 days, 30 s | 0 | 16 | 0.3 % |
| `deployment.environment.name` | 1 year, 5 min | 0 | 370 | 2.7 % |
| `k8s.pod.name` | 15 days, 30 s | 0 | 87 | 1.5 % |
| `k8s.pod.name` | 1 year, 5 min | 0 | 2063 | 15.1 % |
| `k8s.deployment.name` | 15 days, 30 s | 0 | 27 | 0.5 % |
| `k8s.deployment.name` | 1 year, 5 min | 0 | 619 | 4.5 % |

![Index growth, MB](images/q3-abs.png)

![Index growth, % of samples](images/q3-pct.png)

Takeaways:
- The cost is set by retention days and value size, not by the interval: a year at 5 min costs 23 times more than 15 days at 30 s because $D$ is 24 times larger.
- Pod name is the expensive one: 30 bytes and 50k values per day. Half of its 15-day cost is the $U$ term (46 of 87 MB).
- Environment name costs almost only the label itself ($7\,D$ and $0.62\,L\,D$ per series).

## 3. Per-day index off
$\Delta I_{off} = S\,(10.0 + 1.01\,L)(1 + D/30)$, in MB:

| Attribute | 15 days | 1 year |
|---|---|---|
| `deployment.environment.name` | 2.3 | 19.8 |
| `k8s.pod.name` | 6.0 | 53.1 |
| `k8s.deployment.name` | 3.8 | 33.1 |

This is 7 to 40 times less. The price is slower queries on short time ranges over a large database (see the tutorial); Q3 does not measure it.

## 4. Limits
- 365 days is 13 times beyond the calibration range (1 to 28 days) and 6 times beyond the validation (60 days). The formula is linear in $D$ and held at 60 days (+7 %), but nothing was measured at a year.
- $U$ is the distinct values per day within the metric that gets B. If `k8s.pod.name` rotates (pods restart), the old series churn: that cost belongs to the existing label A and is not added by B.
- One metric of 100k series, Micrometer profile, VictoriaMetrics v1.154.0 single-node. The key name of B is ignored (weak effect, under 15 %).
- Sample storage in section 2 is an estimate (1.3 B per sample); the real compression depends on the values.

Script: [`scripts/q3_calc.py`](scripts/q3_calc.py), data: [`raw/q3.json`](raw/q3.json).
