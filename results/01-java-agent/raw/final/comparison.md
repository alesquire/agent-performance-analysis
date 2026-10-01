
### 1720 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 1720.0 | 1720.0 | +0.0% | 1720.0 | +0.0% | 1719.9 | -0.0% |
| Latency p50, ms | 0.481 ± 0.003 | 0.506 ± 0.002 | +0.025 ms (+5.2%) | 0.489 ± 0.002 | +0.008 ms (+1.7%) | 0.508 ± 0.002 | +0.027 ms (+5.6%) |
| Latency p90, ms | 0.651 ± 0.002 | 0.696 ± 0.003 | +0.045 ms (+6.9%) | 0.682 ± 0.008 | +0.031 ms (+4.8%) | 0.704 ± 0.004 | +0.053 ms (+8.1%) |
| Latency p99, ms | 1.015 ± 0.008 | 1.078 ± 0.01 | +0.063 ms (+6.2%) | 1.073 ± 0.013 | +0.058 ms (+5.7%) | 1.077 ± 0.006 | +0.062 ms (+6.1%) |
| App CPU, cores | 0.746 ± 0.004 | 0.824 ± 0.003 | +10.5% | 0.778 ± 0.005 | +4.3% | 0.833 ± 0.003 | +11.7% |
| CPU per request, ms | 0.4335 ± 0.0022 | 0.4792 ± 0.0017 | +0.046 ms (+10.5%) | 0.4522 ± 0.0029 | +0.019 ms (+4.3%) | 0.4843 ± 0.0017 | +0.051 ms (+11.7%) |
| Memory: RSS whole process, MB | 1369.8 ± 0.8 | 1471.6 ± 1.6 | +101.8 MB (+7.4%) | 1422.7 ± 7.7 | +52.9 MB (+3.9%) | 1492.9 ± 3.7 | +123.1 MB (+9.0%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1345.9 | 1438.3 | +92.4 MB (+6.9%) | 1398.8 | +52.9 MB (+3.9%) | 1459.4 | +113.5 MB (+8.4%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 47.0 | 65.3 | +18.3 MB (+38.9%) | 48.6 | +1.6 MB (+3.4%) | 65.8 | +18.8 MB (+40.0%) |
| Memory: metaspace + class space committed, MB | 97.6 | 121.5 | +23.9 MB (+24.5%) | 99.2 | +1.6 MB (+1.6%) | 123.2 | +25.6 MB (+26.2%) |
| Memory: metaspace + class space used, MB | 96.9 | 120.7 | +23.8 MB (+24.6%) | 98.3 | +1.4 MB (+1.4%) | 122.4 | +25.5 MB (+26.3%) |
| JVM threads | 46.3 | 55.5 | +9.2 (+19.9%) | 51.2 | +4.9 (+10.6%) | 62.4 | +16.1 (+34.8%) |
| GC pauses | 475 | 515 | +8.4% | 489 | +2.9% | 528 | +11.2% |
| GC pause total, ms | 662.72 | 1120.33 | +69.1% | 794.34 | +19.9% | 969.02 | +46.2% |
| Startup to ready, ms | 3069 | 4749 | +54.7% | 3024 | -1.5% | 5020 | +63.6% |
| Startup CPU, s | 8.61 | 14.71 | +70.8% | 8.75 | +1.6% | 15.35 | +78.3% |
| Classes at ready | 17692 | 21990 | +4,298.0 (+24.3%) | 18033 | +341.0 (+1.9%) | 22335 | +4,643.0 (+26.2%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 3440 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 3439.6 | 3439.3 | -0.0% | 3439.4 | -0.0% | 3439.1 | -0.0% |
| Latency p50, ms | 0.486 ± 0.011 | 0.522 ± 0.008 | +0.036 ms (+7.4%) | 0.498 ± 0.016 | +0.012 ms (+2.5%) (≈ noise) | 0.545 ± 0.02 | +0.059 ms (+12.1%) |
| Latency p90, ms | 0.673 ± 0.021 | 0.735 ± 0.017 | +0.062 ms (+9.2%) | 0.699 ± 0.03 | +0.026 ms (+3.9%) (≈ noise) | 0.789 ± 0.04 | +0.116 ms (+17.2%) |
| Latency p99, ms | 1.047 ± 0.082 | 1.268 ± 0.094 | +0.221 ms (+21.1%) | 1.088 ± 0.08 | +0.041 ms (+3.9%) (≈ noise) | 1.464 ± 0.156 | +0.417 ms (+39.8%) |
| App CPU, cores | 1.485 ± 0.041 | 1.643 ± 0.028 | +10.6% | 1.535 ± 0.055 | +3.4% (≈ noise) | 1.727 ± 0.064 | +16.3% |
| CPU per request, ms | 0.4317 ± 0.0119 | 0.4778 ± 0.0081 | +0.046 ms (+10.7%) | 0.4462 ± 0.0159 | +0.015 ms (+3.4%) (≈ noise) | 0.5022 ± 0.0186 | +0.071 ms (+16.3%) |
| Memory: RSS whole process, MB | 1402.1 ± 14.9 | 1467.0 ± 3.2 | +64.9 MB (+4.6%) | 1417.3 ± 12.0 | +15.2 MB (+1.1%) (≈ noise) | 1523.6 ± 5.8 | +121.5 MB (+8.7%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1378.4 | 1433.7 | +55.3 MB (+4.0%) | 1393.3 | +14.9 MB (+1.1%) | 1490.3 | +111.9 MB (+8.1%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 51.7 | 69.9 | +18.2 MB (+35.2%) | 53.4 | +1.7 MB (+3.3%) | 74.1 | +22.4 MB (+43.3%) |
| Memory: metaspace + class space committed, MB | 97.5 | 121.6 | +24.1 MB (+24.7%) | 99.3 | +1.8 MB (+1.8%) | 123.2 | +25.7 MB (+26.4%) |
| Memory: metaspace + class space used, MB | 96.6 | 120.8 | +24.2 MB (+25.1%) | 98.6 | +2.0 MB (+2.1%) | 122.4 | +25.8 MB (+26.7%) |
| JVM threads | 86.5 | 101.0 | +14.5 (+16.8%) | 87.2 | +0.7 (+0.8%) | 108.6 | +22.1 (+25.5%) |
| GC pauses | 968 | 1061 | +9.6% | 972 | +0.4% | 1055 | +9.0% |
| GC pause total, ms | 1634.17 | 2590.1 | +58.5% | 1654.36 | +1.2% | 2628.88 | +60.9% |
| Startup to ready, ms | 3073 | 5086 | +65.5% | 3445 | +12.1% | 5388 | +75.3% |
| Startup CPU, s | 8.99 | 15.3 | +70.2% | 9.63 | +7.1% | 15.79 | +75.6% |
| Classes at ready | 17687 | 21998 | +4,311.0 (+24.4%) | 18029 | +342.0 (+1.9%) | 22344 | +4,657.0 (+26.3%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 5160 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 5157.1 | 5157.6 | +0.0% | 5157.8 | +0.0% | 5156.9 | -0.0% |
| Latency p50, ms | 0.609 ± 0.05 | 1.073 ± 0.088 | +0.464 ms (+76.2%) | 0.726 ± 0.07 | +0.117 ms (+19.2%) | 0.896 ± 0.086 | +0.287 ms (+47.1%) |
| Latency p90, ms | 1.467 ± 0.13 | 2.605 ± 0.19 | +1.138 ms (+77.6%) | 1.814 ± 0.164 | +0.347 ms (+23.7%) | 2.27 ± 0.191 | +0.803 ms (+54.7%) |
| Latency p99, ms | 3.463 ± 0.365 | 8.856 ± 1.224 | +5.393 ms (+155.7%) | 5.483 ± 0.776 | +2.020 ms (+58.3%) | 8.027 ± 2.019 | +4.564 ms (+131.8%) |
| App CPU, cores | 2.348 ± 0.067 | 2.824 ± 0.07 | +20.3% | 2.537 ± 0.066 | +8.0% | 2.709 ± 0.072 | +15.4% |
| CPU per request, ms | 0.4553 ± 0.013 | 0.5476 ± 0.0136 | +0.092 ms (+20.3%) | 0.4918 ± 0.0129 | +0.037 ms (+8.0%) | 0.5252 ± 0.014 | +0.070 ms (+15.4%) |
| Memory: RSS whole process, MB | 1402.0 ± 5.5 | 1484.4 ± 2.9 | +82.4 MB (+5.9%) | 1456.8 ± 4.8 | +54.8 MB (+3.9%) | 1535.9 ± 4.5 | +133.9 MB (+9.6%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1378.1 | 1451.1 | +73.0 MB (+5.3%) | 1432.6 | +54.5 MB (+4.0%) | 1502.4 | +124.3 MB (+9.0%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 58.5 | 87.8 | +29.3 MB (+50.1%) | 65.1 | +6.6 MB (+11.3%) | 92.5 | +34.0 MB (+58.1%) |
| Memory: metaspace + class space committed, MB | 97.6 | 121.6 | +24.0 MB (+24.6%) | 99.3 | +1.7 MB (+1.7%) | 123.2 | +25.6 MB (+26.2%) |
| Memory: metaspace + class space used, MB | 96.8 | 120.8 | +24.0 MB (+24.8%) | 98.5 | +1.7 MB (+1.8%) | 122.5 | +25.7 MB (+26.5%) |
| JVM threads | 189.7 | 233.9 | +44.2 (+23.3%) | 208.3 | +18.6 (+9.8%) | 236.0 | +46.3 (+24.4%) |
| GC pauses | 1462 | 1606 | +9.8% | 1433 | -2.0% | 1603 | +9.6% |
| GC pause total, ms | 2989.64 | 4822.71 | +61.3% | 2991.08 | +0.0% | 4736.28 | +58.4% |
| Startup to ready, ms | 3341 | 5376 | +60.9% | 3637 | +8.9% | 5998 | +79.5% |
| Startup CPU, s | 9.57 | 15.83 | +65.4% | 10.09 | +5.4% | 17.57 | +83.6% |
| Classes at ready | 17697 | 21993 | +4,296.0 (+24.3%) | 18027 | +330.0 (+1.9%) | 22605 | +4,908.0 (+27.7%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.