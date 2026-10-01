| Metric | baseline 60%: default | baseline 60%: fixed | agent+jfr 60%: default | agent+jfr 60%: fixed |
|---|---|---|---|---|
| Tomcat/JVM threads in measure window | 140–218 | 228–228 | 228–238 | 237–239 |
| CPU, cores (mean) | 2.35 | 2.22 | 2.71 | 2.52 |
| **CPU SD, 10 s buckets (% of mean)** | **5.0%** | **1.9%** | **4.8%** | **4.0%** |
| Worst 10 s bucket (deviation from mean) | 10.3% | 4.9% | 10.9% | 10.4% |
| 10 s buckets within ±10% | 97.7% | 100.0% | 96.6% | 98.8% |
| **Trend across the 15 min window** | **+4.8%** | **+2.5%** | **-3.6%** | **+2.2%** |
| CPU per request, ms (60 s slices: mean ± SD) | 0.453 ± 0.013 | 0.430 ± 0.006 | 0.526 ± 0.014 | 0.488 ± 0.014 |
| CPU per request, min..max of 60 s slices | 0.434–0.485 | 0.420–0.445 | 0.503–0.549 | 0.467–0.516 |
| Correlation threads ↔ CPU per request | +0.06 | +0.39 | -0.19 | +0.42 |

Brown–Forsythe test on the relative deviations of the 60 s slices (H0: same dispersion):

| Pair | SD ratio default / fixed | W | p |
|---|---|---|---|
| baseline 60% | 1.97 | 3.40 | 0.0767 |
| agent+jfr 60% | 0.94 | 0.04 | 0.8529 |
