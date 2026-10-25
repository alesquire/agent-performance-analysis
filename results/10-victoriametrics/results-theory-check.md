---
title: "Task 10: the tutorial theory against the measurements (Q1 to Q4)"
role: "check of the row-layout theory in victoria-metrics-tutorial.md against the measured index and sample sizes of Q1, Q2, Q3, Q4; confirms the partitioned index of the test storage; lists what the theory predicts and what it does not"
task: 10-victoriametrics
covers: [partitioning check, rows per partition, logical against measured size, compression ratio, samples independent of labels, TSID effect, per-day share, Q1, Q2, Q3, Q4, disagreements]
keywords: [VictoriaMetrics, indexdb, partition, logical size, compression, theory check, TSID, per-day index]
related: [victoria-metrics-tutorial.md, results.md, results-q2.md, results-q3.md, results-q4.md, scripts/theory_check.py, raw/theory-check.json, ../../plan/10-victoriametrics/task.md]
---
# Task 10 - the theory against the measurements

## Summary
**Partitioning was ON** in every measured run: VictoriaMetrics v1.154.0 single-node, one IndexDB per monthly partition. The 1-year runs have 13 partitions (`indexdb/2025_10` to `indexdb/2026_10`), the 15-day runs and the Q1 runs one (`2026_10`). The row layout from the source predicts the **number** of index items per partition within 0.4 to 1.6 % (measured 98.25 M items against 97.07 M predicted for one year), which confirms that the global rows are written again in every partition. It predicts the **order of magnitude and the ranking** of label costs, but not the bytes on disk: the index is 8 times smaller than the logical size, and the label increases are 2 to 6 times smaller, depending on how repetitive the label text is. Samples do not depend on labels, as predicted. The compression can be estimated by feeding the real rows to the real encoder offline (section 7): the reference index comes out 22 % below the measurement and the Q3 increases 11 to 17 % above it. The tutorial and the measurements agree; one older estimate (Q1, 2.8 B per day) does not fit and is flagged.

## Contents
- [1. Was partitioning on](#1-was-partitioning-on)
- [2. Rows: theory against measurement](#2-rows-theory-against-measurement)
- [3. Bytes: logical against measured](#3-bytes-logical-against-measured)
- [4. Other predictions](#4-other-predictions)
- [5. Where theory and measurement disagree](#5-where-theory-and-measurement-disagree)
- [6. What this means for a non-partitioned database](#6-what-this-means-for-a-non-partitioned-database)
- [7. Estimating the compression ratio](#7-estimating-the-compression-ratio)

## 1. Was partitioning on
- Build `victoria-metrics-20261009-125748-tags-v1.154.0` (first line of `raw/q4-ref-d365/vm.log`); the flags in the log are only retention (`14M`) and search limits; none concerns partitioning.
- `raw/q4-ref-d365/parts.json` lists index parts as `indexdb/2025_10/...` to `indexdb/2026_10/...`: 13 directories, each with its own parts and items.
- The 15-day runs (history 10 to 24 October) have only `indexdb/2026_10`; Q1 and Q2 runs of 2 to 28 days sit in one or two partitions (`setup.md`: single partition 2026_10 for Q1).

## 2. Rows: theory against measurement
Rule from the source: after merge a series writes the same number of rows once per partition (global kinds 3, 2, 1) and once per day (kinds 5, 7, 6). For the reference fleet (100 002 series, 8 labels) that is 256 789 rows per set, so a partition with $d$ days holds $(d + 1) \cdot 256\,789$ items.

![Items per partition](images/theory-rows.png)

| Check | Predicted | Measured | Difference |
|---|---|---|---|
| 1 year, all 13 partitions | 97 066 242 | 98 250 257 | +1.2 % |
| 15 days, one partition | 4 108 624 | 4 116 519 | +0.2 % |
| Partition 2025_10 (7 days) | 2 054 312 | 2 063 138 | +0.4 % |
| Partition 2025_12 (31 days) | 8 217 248 | 8 260 546 | +0.5 % |
| Partition 2026_02 (28 days) | 7 446 881 | 7 532 458 | +1.1 % |

The partition of 7 days holds 2.06 M items, 8 sets: the global set is there. Without partitioning (one global set) the year would hold 3.1 M items fewer, and the first partition could not have more than 1.8 M. The small excess is rows not yet folded to 64 MetricIDs.

## 3. Bytes: logical against measured
Logical size is computed from the layout, merged, before compression ([`scripts/theory_check.py`](scripts/theory_check.py), data [`raw/theory-check.json`](raw/theory-check.json)).

| Case, 1 year | Logical, MB | Measured, MB | Logical / measured |
|---|---|---|---|
| Reference index (8 labels) | 13 808 | 1 710.5 | 8.1 |
| Q3 env, 3 values, 5 B | +1 143 | +296.5 | 3.9 |
| Q3 deployment, 1 000 values, 15 B | +1 549 | +749.6 | 2.1 |
| Q3 pod, 50 000 values, 30 B | +4 488 | +1 830.2 (mean of 2) | 2.5 |
| Q4 env, key 3 B | +987 | +248.1 | 4.0 |
| Q4 long key, 27 B | +1 923 | +323.7 | 5.9 |
| Q4 long key against env | +936 | +75.6 | 12 |

![Logical against measured increase](images/theory-increase.png)

- The **ranking** is the same: pod > deployment > env in logical and measured size; long key > env.
- The **ratio is not constant**: the more repetitive the text (3 values, a repeated key name), the better it compresses; unique texts (pod names) compress least. The code gives the structure and an upper bound, not the disk size (tutorial, section 6).
- 15 days: the reference is 584 MB logical against 67.7 measured (8.6); the label increases there are inside the run noise of about 12 MB (`results-q3.md`), so they are not used.

## 4. Other predictions
| Prediction from the tutorial | Measurement | Result |
|---|---|---|
| A label is not in the sample blocks, samples do not change | Q1 +-0.2 %, Q3 0 (merge noise), Q4 identical after forced merge | holds |
| Per-day index is about two thirds of the index after 2 days | Q1: 175 of 267 MB (66 %); theory for 2 days: 67 % (similar fleet, not the same) | holds |
| Index grows linearly with days: the same rows per day | Q2: linear in $D$ (14 MB at 1 day, 226 MB at 28 days) | holds |
| Cost is linear in value size times days | Q2: $0.62\,L\,D$ per series (theory: 1 byte per byte of value per day before compression) | holds, 62 % of logical |
| Cost per series is the same on any metric | Q2: X on all metrics of the service costs 1.5 to 1.7 times more per series than X on one metric | does not hold, not explained by the layout |
| `env` is job-like and becomes the first label in the TSID, `deployment_environment_name` does not | Q4 sample space: runs with `env` are 1.4 MB smaller than the reference, runs with the long key equal the reference (4986.7 MB) | consistent, not proven |
| An alias label (ordinary key) does not change the TSID | Q1, Q3: sample space unchanged | holds |

## 5. Where theory and measurement disagree
- **Disk bytes are not predicted.** Ratios 2.1 to 12 between logical and measured size; the tutorial states that sizes are before compression. A formula for bytes needs the measured coefficients of Q2, not the layout.
- **Long key.** Logical +936 MB, measured +75.6 MB (12 times less): a repeated key name inside neighbouring rows costs almost nothing after prefix and zstd compression. The logical figure is not a usable estimate for a longer key.
- **Q1, 2.8 B per series per day** (`results.md`, section 5, from the 2-day and 20-day runs on different fleets) does not fit Q2 (at least 7 B per day even for an empty value) and the layout (at least 24 B logical). The Q2 calibration is controlled and supersedes it; the Q1 line should not be quoted.
- **Index noise.** Identical runs differ by 5 to 40 MB even after a forced merge; this is merge state, not a theory error (`results-q4.md`, section 3).

## 6. What this means for a non-partitioned database
- All measured sizes include the global rows once per partition (13 times for a year). In a database with one index for the whole retention these rows exist once.
- The logical effect is small: global kinds 3, 2, 1 are 3 % of the index (459 of 13 808 MB at 13 partitions, 35 MB at one), and an alias label costs 4 794 MB logical with one global index against 4 941 MB with 13 (3 % less). The measured year figures therefore transfer to such a database within a few percent; the per-day part (kinds 5, 6, 7) is identical.
- The version of the user's database is not known; the claim that it is not partitioned is not verified here.

## 7. Estimating the compression ratio
No constant ratio exists, so the encoder is run on the real rows. [`scripts/idxenc_test.go`](scripts/idxenc_test.go) is a test inside the v1.154.0 source: it builds the index rows of the fleet with the code of `createGlobalIndexes` and `createPerDayIndexes`, adds them to real mergeset tables (one table per row kind), waits until the background merges settle and reads the file size. No VictoriaMetrics process and no ingestion; a year is simulated as the five partition sizes (7, 24, 28, 30, 31 days) with the real count of each. Data: `raw/idxenc-*.json`, [`scripts/idxenc_calc.py`](scripts/idxenc_calc.py).

**Validation against the measurement**

| Case | Offline | Measured | Offline / measured |
|---|---|---|---|
| Reference, 15 days | 49.1 MB | 67.7 MB | 0.73 |
| Reference, 1 year | 1 327 MB | 1 710.5 MB | 0.78 |
| Items, 15 days | 4 123 749 | 4 116 519 | 1.00 |
| Q3 env, +1 year | +347 MB | +296.5 MB | 1.17 |
| Q3 deployment, +1 year | +831 MB | +749.6 MB | 1.11 |
| Q3 pod, +1 year | +2 142 MB | +1 830.2 MB | 1.17 |
| Q4 env, +1 year | +480 MB | +248.1 MB | 1.94 |
| Q4 long key, +1 year | +620 MB | +323.7 MB | 1.91 |

![Offline encoder against measurement](images/idxenc-increase.png)

- The whole index is about 22 % too small offline: the real parts come from many partial merges and are compressed less than one clean merge.
- The three Q3 labels are within +11 to +17 %, with the right order (pod > deployment > env). For this the value assignment must match the generator (random value per series, `mix(g*7+1) % values`); a first run with consecutive series sharing a value, which gives sorted ID lists, was 33 % low for deployment (506 against 750 MB).
- **Q4 is not reproduced**: offline gives +480 and +620 MB against +248 and +324 MB measured, 1.9 times too much, and the long key against env +139 MB against +75.6 MB. The cause is not found; the noise of the measured index (5 to 40 MB) is too small to explain it.

**Where the bytes go**, reference index, 1 year:

| Kind | Logical, MB | Offline, MB | Ratio | Share on disk |
|---|---|---|---|---|
| 3, MetricID to MetricName | 211 | 12.8 | 16 | 1.0 % |
| 2, MetricID to TSID | 43 | 3.9 | 11 | 0.3 % |
| 1, label to MetricIDs | 205 | 49.2 | 4.2 | 3.7 % |
| 7, date and MetricName to TSID | 6 795 | 218.8 | 31 | 16.5 % |
| 5, date and MetricID | 621 | 3.9 | 158 | 0.3 % |
| 6, date and label to MetricIDs | 5 934 | 1 038.8 | 5.7 | 78.3 % |
| All | 13 808 | 1 327 | 10.4 | |

![Size of every row kind](images/idxenc-kinds.png)

- Kind 7 is the largest kind in the logical size (49 %) but only 16 % on disk: its keys are whole names that differ in a few bytes from the previous row, so prefix sharing and zstd remove most of it.
- Kind 6 is 78 % on disk. Its rows are mostly lists of MetricIDs (8 bytes each, 17 per series and day), and an ID list does not compress like text: about 1.7 bytes per ID remain, 4.8 times less than 8.
- So the cost of a label on disk is mainly **its MetricID entries per series and day**, not its text. This is why a 27-byte key costs little more than a 3-byte one, and why a label with few values still costs megabytes.
- Use: for a label like those in Q3 the offline encoder predicts the increase within about 20 %; for a new case, add the label to the generator in `idxenc_test.go` and run it. The ratio of Q4 type cases (a longer key) is not reliable.

Not done: the per-kind ratios were not measured in VictoriaMetrics itself (the process does not report size per kind); they come from the offline encoder.
