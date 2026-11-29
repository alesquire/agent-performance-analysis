---
title: "Task 10 results: Q2, how much storage does a new attribute X cost"
role: "regression formulas with fixed coefficients for the growth of the VictoriaMetrics index and samples when a label X is added to a metric; calibration, validation and limits"
task: 10-victoriametrics
covers: [answer to Q2, formula, worked example, accuracy and validation, where the terms come from, rotating values, independent X, caveats, calibration runs]
keywords: [VictoriaMetrics, formula, regression, indexdb, per-day index, retention, attribute size, unique values, cardinality, one metric]
related: [results.md, victoria-metrics-tutorial.md, setup.md, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - results: Q2, storage cost of a new attribute X

## Summary
**Answer.** Yes, such a formula exists. It is linear, all coefficients are fixed numbers, and you only enter your four values. For a label X that is a function of existing labels (series count does not change), with the default per-day index, the growth of the **index** is

$$\Delta I \;=\; S\,\bigl(5.9 + 7.0\,D + 0.48\,L + 0.62\,L\,D\bigr) \;+\; 61.7\,U\,D \qquad [\text{bytes}]$$

with $S$ the series of the metric that gets X ("metrics per day"), $D$ the retention in days, $L$ the size of the value of X in bytes, $U$ the distinct values of X per day. The **samples do not grow**: $\Delta_{samples}=0$ (measured: +-0.2 %).

With `-disablePerDayIndex` the retention matters only through the monthly partitions:

$$\Delta I_{off} \;=\; S\,\bigl(10.0 + 1.01\,L\bigr)\,\Bigl(1+\frac{D}{30}\Bigr) \qquad [\text{bytes}]$$

Example: $S = 500\,000$, $D = 30$, $L = 16$, $U = 10\,000$ gives $\Delta I = 280$ MB (per-day index off: 26 MB). Accuracy: 2.9 % mean and 9 % maximum error on the 14 calibration runs; on three independent runs (new sizes, 60 days over 3 partitions) the error was +1 %, +7 % and -18 % (-2 % with the real partition count). The formula holds for the Micrometer profile of this task, VictoriaMetrics v1.154.0 single-node, one metric with X.

## Contents
- [1. Formula and inputs](#1-formula-and-inputs)
- [2. Accuracy](#2-accuracy)
- [3. Where the terms come from](#3-where-the-terms-come-from)
- [4. Calibration charts](#4-calibration-charts)
- [5. Other cases](#5-other-cases)
- [6. Caveats](#6-caveats)
- [7. Runs](#7-runs)

## 1. Formula and inputs
Your inputs and how they map:
- *Number of metrics per day* is $S$, the number of series (metric name plus label set) that get X.
- *Retention period* is $D$, in days.
- *Attribute X size* is $L$, bytes of the value (the key name has a weak effect: 3 to 24 bytes change the result by under 15 %, so it is ignored).
- *Number of unique values per day* is $U$.

Default per-day index (the VictoriaMetrics default):

$$\Delta I \;=\; S\,\bigl(5.9 + 7.0\,D + 0.48\,L + 0.62\,L\,D\bigr) \;+\; 61.7\,U\,D$$

Per-day index off:

$$\Delta I_{off} \;=\; S\,\bigl(10.0 + 1.01\,L\bigr)\,\Bigl(1+\frac{D}{30}\Bigr)$$

Samples, when X is a function of existing labels:

$$\Delta_{samples} = 0$$

Reading the numbers (one metric, 600 k series):
- Without the value the label still costs $7.0\,D$ bytes per series: one copy of the label in the per-day index for every retained day, plus 5.9 bytes once.
- Each byte of the value costs $0.48 + 0.62\,D$ bytes per series: about 0.6 bytes per day, so a 16-byte value costs 10 bytes per series per day.
- Each distinct value per day costs about 62 bytes per retained day (the per-value rows in the per-day index).
- Per-day index off: cost grows only with the number of monthly partitions, $1 + D/30$ on average (use the real number of months your retention window touches if you know it).

Worked example, $S = 500\,000$, $D = 30$, $L = 16$, $U = 10\,000$:

$$\Delta I = 500\,000\,(5.9 + 210 + 7.7 + 300) + 61.7 \cdot 10\,000 \cdot 30 = 261\ \text{MB} + 19\ \text{MB} = 280\ \text{MB}$$

## 2. Accuracy
Three independent runs, X on one other metric each, predictions written down before the runs ([`raw/q2-validation2-predictions.json`](raw/q2-validation2-predictions.json)):

| Case | Predicted, MB | Measured, MB | Error |
|---|---|---|---|
| W1: 12 days, L = 20, 320 k series | 86.9 | 85.7 | +1 % |
| W2: 60 days (3 partitions), L = 60, 480 k series | 1306 | 1220 | +7 % |
| W3: 20 days, L = 16, per-day index off | 20.9 | 25.5 | -18 % |

W3 touched 2 monthly partitions, the formula uses the average 1.67; with 2 the prediction is 25.1 MB (-1.5 %). W2 is outside the calibration range (28 days): the formula extrapolates well.

![Validation](images/q2f-validation.png)

![Model against measurement](images/q2f-model.png)

![Model error](images/q2f-model-error.png)

## 3. Where the terms come from
The cost is in the **index**, in VictoriaMetrics' `indexdb` (rows of the sorted key-value store, source `lib/storage/index_db.go`). Per series with X:
- Once per partition (global index): the name of the series with X inside it, the posting row of the value with the series ID, and a composite row keyed by metric name and X.
- Once per day (per-day index): the name with X inside it again, the posting row and the composite row again, one copy for every day the series receives a sample.
- Once per distinct value and day: the key row of the value (this is the $U$ term).

So: the value size multiplies with the number of copies (that is $L\,D$), the label itself multiplies with the retention ($D$), the distinct values add rows ($U\,D$). Samples are stored per series ID and do not contain labels.

The composite row is keyed by metric name: $U$ is counted per metric, not per label. If X is put on several metrics, count distinct pairs (metric, value).

## 4. Calibration charts
Calibration set: one metric, 600 k series, 14 runs with the per-day index on, 3 with it off, 8 references (section 7).

![Retention](images/q2f-days.png)

![Value size](images/q2f-size.png)

![Distinct values](images/q2f-values.png)

Takeaways:
- Index growth is linear in the retention: 14 MB after 1 day, 226 MB after 28 days (L = 8, 1 % distinct values).
- A 128-byte value makes the label 7 times more expensive than an 8-byte one (146 MB against 21 MB at 2 days).
- Distinct values matter less than size and retention: 100 times more values (0.1 % to 10 %) cost +29 % at 2 days and +66 % at 8 days.

## 5. Other cases
- **X on all metrics of the service** (not one): the cost per series is 1.5 to 1.7 times higher than in the formula (52.7 against 34.3 bytes per series at 2 days, L = 8). Measured on 1.44 M series; use the factor as an estimate.
- **X rotates daily** (new value every day, so new series every day): every day adds $S$ new series at about 80 bytes of index each (75 to 86 in 3 runs). Add $80\,S\,(D-1)$ bytes to the formula.
- **X splits or multiplies series** ($m$ new series per old one): every new series costs the index of a normal series, about $40 + 31\,D$ bytes for the Micrometer profile (measured 139 to 151 bytes at 3 days for $m$ = 2 to 100). Samples: replicating gives $\Delta_{samples} = (m-1)\,S\,T\,D\,b$ with $T$ samples per series per day and $b \approx 1.3$ bytes (measured 2.00 and 9.97 times for $m$ = 2 and 10). If the same samples are split over more series the sample data grows about 150 bytes per extra series per day (120 to 215).

![Rotating X](images/q2-churn.png)

![Independent X](images/q2-indep.png)

## 6. Caveats
- Coefficients are for the Micrometer profile of this task (names, labels, 14 label keys of Spring PetClinic), v1.154.0, one node. A different label profile shifts the constant parts ($5.9$ and $7.0\,D$), the value-size terms should transfer.
- Index runs were done with 4 samples per series and day; the sample count does not change the index (the same labels at 2 880 samples per day gave the same sizes within 3 %: reference 190 against 189 MB, A 271 against 267, A+B 332 against 325 in the Q1 runs).
- $U$ term: only 3 values of $U$ per retention were measured (0.1, 1, 10 % of the series); it is the least certain part.
- The history was loaded in one go; index size does not depend on the speed of ingestion (checked on repeats and a variant with one line per tick).
- Partitions: monthly. For per-day index on the partition count is absorbed in the coefficients; for off use $1 + D/30$ or the exact number of months.
- Index sizes are VictoriaMetrics' own (`vm_data_size_bytes{type=indexdb/*}`) after merges settle; absolute disk usage also includes samples and cached files.
- One run per point (the spread of the repeated points is below 3 %).

## 7. Runs
Raw data: `raw/q2-*` (one directory per run), table in [`raw/q2-table.md`](raw/q2-table.md), fits in `raw/q2-final.json`, scripts in `scripts/` (`q2_final.py` fits the formula, `campaign_q2.sh` runs the campaigns).
- Calibration (formula): 25 runs on a fleet of one metric (`q2-e7-*`): retention 1 to 28 days, value size 8, 32, 128 bytes, distinct values 0.1, 1, 10 %, per-day index on and off.
- Validation: 6 runs (`q2-w1..w3`), predictions in `raw/q2-validation2-predictions.json`.
- Whole service fleet (1.44 M series, 49 runs, `q2-ref-*`, `q2-e0..e6`): value size 8 to 256 bytes, retention 1 to 75 days, key size, subset of metrics, rotating values, independent X with real samples; basis of section 5. Its first validation (X on subsets of a different fleet) was off by -11 %, +33 %, -20 % and led to the one-metric calibration.
- Repeats and controls (`q2-rep2-*`, `q2-ctl-*`), extras for value size by retention.
- A measurement flaw found on the way: a history end that is not a multiple of the 6-hour tick covers one calendar date more or less. The runs of the formula use an end at UTC midnight (`--end-align 86400`), so that $D$ days are $D$ dates.
