RSS reference level per variant = median over all its runs of each run's median RSS in the measure window; runs whose median is more than 30 MB away are listed.

| Variant | median of all runs, MB | outlier runs |
|---|---|---|
| agent | 465 | none |
| baseline | 370 | none |
| native | 416 | none |

### 368 req/s

| Repetition | eligible | best period (min of measure window) | worst-run CPU CV, % | mean CV, % | max RSS change in period, MB | candidates with flat, normal RSS |
|---|---|---|---|---|---|---|
| r1 | yes | 1–6 | 0.68 | 0.63 | 1.1 | 11 of 11 |
| r2 | yes | 0–5 | 0.97 | 0.78 | 0.6 | 11 of 11 |

**Chosen: r1, minutes 1–6 of the measure window.**

### 736 req/s

| Repetition | eligible | best period (min of measure window) | worst-run CPU CV, % | mean CV, % | max RSS change in period, MB | candidates with flat, normal RSS |
|---|---|---|---|---|---|---|
| r1 | yes | 9–14 | 0.50 | 0.46 | 0.5 | 11 of 11 |
| r2 | yes | 0–5 | 0.52 | 0.50 | 0.7 | 11 of 11 |

**Chosen: r1, minutes 9–14 of the measure window.**

### 1104 req/s

| Repetition | eligible | best period (min of measure window) | worst-run CPU CV, % | mean CV, % | max RSS change in period, MB | candidates with flat, normal RSS |
|---|---|---|---|---|---|---|
| r1 | yes | 0–5 | 0.42 | 0.39 | 0.6 | 11 of 11 |
| r2 | yes | 2–7 | 0.62 | 0.51 | 0.6 | 11 of 11 |

**Chosen: r1, minutes 0–5 of the measure window.**

CPU CV = coefficient of variation (SD / mean) of app CPU in 10 s buckets inside the period; RSS change = max - min of 10 s RSS means inside the period (limit 10 MB); normal RSS = every run's mean RSS in the period within 30 MB of its variant's reference level.
