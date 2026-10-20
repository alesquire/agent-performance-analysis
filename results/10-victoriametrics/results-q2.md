---
title: "Task 10 results: Q2, formula for the storage and index growth of a new attribute X"
role: "draft formula for the growth of VictoriaMetrics samples and indexdb when a label X is added to a metric, from documentation, the VM source and the Q1 data; list of what is still to be calibrated"
task: 10-victoriametrics
covers: [answer to Q2, formula, inputs and assumptions, index entry families, fit on Q1 data, open points, calibration plan]
keywords: [VictoriaMetrics, formula, indexdb, per-day index, retention, attribute size, unique values, series multiplication, calibration]
related: [results.md, victoria-metrics-tutorial.md, setup.md, ../../plan/10-victoriametrics/task.md]
status: DRAFT - structure is derived, coefficients are fitted on Q1 only; calibration runs wait for approval
---
# Task 10 - results: Q2, formula for adding attribute X

## Summary
**Answer.** A formula can be written, but only in two parts, and the coefficients must be measured.
1. **Samples** need one extra input that is not in your list: *what X does to the series count*. If X is a function of existing labels (alias, Q1 case) the series count is unchanged and the sample storage is unchanged (measured ±0.2 %). If X is independent and splits or multiplies series, the sample storage follows the series count: `samples = series x samples per series x bytes per sample`.
2. **Index** is linear in the series count and the distinct values, and grows with retention: `dIndex = partitions x global(S, L, V) + days x perday(S, L, U)`. Our Q1 data fit a global part of about 15 B/series and a per-day part of 4-13 B/series/day for a 6-byte key and a 6-byte value, plus about 40 B per distinct value and index copy. The per-day part is **not constant** (12.8 B in the 2-day run, 3.9 B in the 20-day run), so a fixed per-day coefficient is wrong; this has to be calibrated against the number of days before the formula is trusted.

Against your four inputs: *metrics per day* and *unique values per day* are enough for the index; *retention* enters as days and as the number of monthly partitions; *size of X* enters linearly (not yet measured, only one size tested). The series multiplier is the missing fifth input.

## Contents
- [1. Inputs and assumptions](#1-inputs-and-assumptions)
- [2. Formula](#2-formula)
- [3. Where the terms come from](#3-where-the-terms-come-from)
- [4. Fit on Q1 data](#4-fit-on-q1-data)
- [5. What is not known yet](#5-what-is-not-known-yet)
- [6. Calibration plan (needs approval)](#6-calibration-plan-needs-approval)

## 1. Inputs and assumptions

| Symbol | Meaning | Note |
|---|---|---|
| N | active series per day before X ("metrics per day") | series = name + label set; not samples |
| T | samples per series per day | 86 400 / scrape interval |
| D | retention in days | partitions P = months touched by the retained window, about D/30 + 1 |
| k, L | bytes of key name and of value of X | Q1 measured only k = 6, L = 5-7 |
| U | distinct values of X per day | for a stable fleet U_ret = U, for values that rotate daily U_ret = U x D |
| m | series multiplier: new series per old series (1 = X depends on existing labels) | **extra input**; 1 <= m <= U |
| b | bytes per compressed sample | 1.3 B in our synthetic data; take it from your own data |

## 2. Formula
$$S_{new} = N\,m,\qquad \Delta_{samples} = (S_{new}-N)\,T\,D\,b \quad(=0 \text{ for } m=1)$$

$$\Delta_{index} = \underbrace{P\,\bigl(S_{new}\,g(k,L) + U_{ret}\,v\bigr)}_{\text{global index, once per partition}} + \underbrace{D\,\bigl(S_{new}\,p(k,L) + U\,v\bigr)}_{\text{per-day index, once per day}}$$
`g`, `p`, `v` are bytes per series (global), per series per day, per distinct value and index copy. They grow roughly linearly with `k + L`. With `-disablePerDayIndex` the second line is zero.

Draft constants from Q1 (k + L about 12 B, compressed): `g` about 15, `p` 4-13, `v` about 40. Example: 10 000 services x 144 series, X with 1 % cardinality, 30 days, one partition: `dIndex` about 1.44 M x (15 + 30 x 4..13) = 0.2-0.6 GB. The spread of this range is the open point of section 5.

## 3. Where the terms come from
VM source `lib/storage/index_db.go`; the keys are `prefix + [date] + ...`.

| Family | Written | Contains X |
|---|---|---|
| 3 `MetricID -> MetricName` | once per series | key and value of X in the name (k + L + separators) |
| 2 `MetricID -> TSID` | once per series | no |
| 1 `Tag -> MetricIDs` | once per series | row `(X, v)` + 8 B ID, and a composite row `(metric name, X) + v` + 8 B ID |
| 7 `(date, MetricName) -> TSID` | per series and day | X again, inside the name |
| 5 `(date, MetricID)` | per series and day | no |
| 6 `(date, Tag) -> MetricIDs` | per series and day | the same rows as family 1 per date |
| 0 `MetricName -> TSID` | once, only with `-disablePerDayIndex` | X in the name |

Consequences:
- X is paid in the **name** (families 3 and 7) and in the **posting lists** (families 1 and 6, 8 B per ID before compression) for every series, and as a **key row** once per distinct value and index copy.
- The composite row is keyed by metric name, so the distinct value count that matters for the key rows is distinct `(metric name, value)` pairs, up to 76 times larger than V for the Micrometer profile when every name carries X.
- Per-day families are paid for every day a series receives a sample, a churned series pays one global and as many per-day sets as it lives days.
- Global rows are per monthly partition: retention crossing a month boundary pays the global part again.

## 4. Fit on Q1 data
Index growth of one label over 1.44 M series, 2 days, per-day index on, fitted as `a + b x V`:

| Label | Fixed part a | Per distinct value b |
|---|---|---|
| A over the reference without A and B | 50 MB = 35 B/series | 114 B |
| B over A | 37 MB = 26 B/series | 119 B |

![Fit](images/q2-fit-values.png)

Split of B at 1 % cardinality with `-disablePerDayIndex` and the 20-day run:

| Part | MB | B/series (per day) |
|---|---|---|
| global (pdi off run) | 21.4 | 14.9 |
| per-day, 2-day run | 36.9 | 12.8 |
| per-day, 20-day run (288 k series) | 22.3 | 3.9 |

![Per-day part](images/q2-fit-perday.png)

Reading: per distinct value the cost is the same for A and B (114-119 B for three index copies: global + 2 days, so about 40 B per copy). Per series the fixed part of A is bigger than B because A also creates the first key, the composite key and the encoding of its position in the name.

## 5. What is not known yet

| Open point | Why it matters |
|---|---|
| Per-day coefficient 12.8 vs 3.9 B/series/day | 3x difference between 2 and 20 days: probably consecutive days compress against each other in merged parts, or the 288 k fleet has denser IDs. The formula cannot use a constant until this is measured over D = 1..28 |
| Dependence on k + L | only one size tested; names and rows are compressed, so the slope can be below 1 B per byte |
| Rotating values (U_ret = U x D) | different from stable values; was not run |
| Multi-month retention | the global part per partition and the merge of partitions are not measured |
| Independent X (m > 1) | sample storage per series changes with shorter series (block overhead), series-ID cache and slow inserts grow; not measured |
| Number of metric names carrying X | composite rows scale with it |

## 6. Calibration plan (needs approval)
Small fleets, index-focused, one fresh VM per run, about 2-4 min each (the index does not depend on the sample count, so 1-4 samples per series and day suffice for index runs). Estimate: 35 runs, about 2 h, output: coefficients g, p, v with spread, a validation of the formula on 3 independent points, a chart per series.

| Series | Variation | Runs |
|---|---|---|
| E1 value size | L = 4, 8, 16, 32, 64, 128 B at k = 6, V = 1 %, D = 2 | 6 |
| E2 days | D = 1, 2, 4, 8, 16, 28 for stable series, B and A, per-day index on and off | 12 |
| E3 rotating values | U_ret = U x D, D = 2, 8, 28 | 3 |
| E4 multi-month | 45 days across a month boundary | 2 |
| E5 key size and names | k = 3, 12, 24 B; X on 1, 10, 76 metric names | 6 |
| E6 independent X | m = 2, 10, 100, with real samples; split (same total samples) and replicate | 6 |
| Validation | 3 random points not used in the fit | 3 |

No run was started. Reply "go" (or change the list) to start the series.
