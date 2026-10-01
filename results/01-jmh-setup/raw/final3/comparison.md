
### 1720 req/s

| Metric | baseline | agent | Δ agent |
|---|---|---|---|
| Achieved req/s | 1720.0 | 1720.0 | +0.0% |
| Latency p50, ms | 0.479 ± 0.001 | 0.502 ± 0.001 | +0.023 ms (+4.8%) |
| Latency p90, ms | 0.654 ± 0.003 | 0.683 ± 0.004 | +0.029 ms (+4.4%) |
| Latency p99, ms | 1.005 ± 0.009 | 1.049 ± 0.012 | +0.044 ms (+4.4%) |
| App CPU, cores | 0.747 ± 0.003 | 0.813 ± 0.005 | +8.8% |
| CPU per request, ms | 0.4345 ± 0.0019 | 0.4728 ± 0.0027 | +0.038 ms (+8.8%) |
| Memory: RSS whole process, MB | 1386.4 ± 2.6 | 1450.3 ± 1.3 | +63.9 MB (+4.6%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1362.7 | 1417.2 | +54.5 MB (+4.0%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 49.1 | 68.4 | +19.3 MB (+39.3%) |
| Memory: metaspace + class space committed, MB | 97.6 | 121.6 | +24.0 MB (+24.6%) |
| Memory: metaspace + class space used, MB | 96.6 | 120.7 | +24.1 MB (+24.9%) |
| JVM threads | 228.1 | 233.1 | +5.0 (+2.2%) |
| GC pauses | 497 | 535 | +7.6% |
| GC pause total, ms | 780.08 | 1072.19 | +37.4% |
| Startup to ready, ms | 3062 | 5007 | +63.5% |
| Startup CPU, s | 8.7 | 14.86 | +70.8% |
| Classes at ready | 17700 | 22269 | +4,569.0 (+25.8%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 3440 req/s

| Metric | baseline | agent | Δ agent |
|---|---|---|---|
| Achieved req/s | 3440.0 | 3440.0 | +0.0% |
| Latency p50, ms | 0.472 ± 0.002 | 0.505 ± 0.003 | +0.033 ms (+7.0%) |
| Latency p90, ms | 0.65 ± 0.007 | 0.704 ± 0.008 | +0.054 ms (+8.3%) |
| Latency p99, ms | 1.041 ± 0.05 | 1.23 ± 0.068 | +0.189 ms (+18.2%) |
| App CPU, cores | 1.441 ± 0.014 | 1.595 ± 0.013 | +10.7% |
| CPU per request, ms | 0.4189 ± 0.0041 | 0.4636 ± 0.0038 | +0.045 ms (+10.7%) |
| Memory: RSS whole process, MB | 1390.6 ± 0.6 | 1448.2 ± 3.8 | +57.6 MB (+4.1%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1367.0 | 1415.3 | +48.3 MB (+3.5%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 51.5 | 74.2 | +22.7 MB (+44.1%) |
| Memory: metaspace + class space committed, MB | 97.6 | 121.6 | +24.0 MB (+24.6%) |
| Memory: metaspace + class space used, MB | 96.9 | 120.8 | +23.9 MB (+24.7%) |
| JVM threads | 228.1 | 233.1 | +5.0 (+2.2%) |
| GC pauses | 963 | 1066 | +10.7% |
| GC pause total, ms | 1559.56 | 2643.51 | +69.5% |
| Startup to ready, ms | 4985 | 5148 | +3.3% |
| Startup CPU, s | 12.01 | 15.05 | +25.3% |
| Classes at ready | 17689 | 22267 | +4,578.0 (+25.9%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 5160 req/s (2 runs per variant)

| Metric | baseline | agent | Δ agent |
|---|---|---|---|
| Achieved req/s | 5159.8 ± 0.2828 | 5159.5 ± 0.5657 | -0.0% (≈ noise) |
| Latency p50, ms | 0.55 ± 0.0269 | 0.6715 ± 0.0233 | +0.121 ms (+22.1%) |
| Latency p90, ms | 1.125 ± 0.1216 | 1.6915 ± 0.0742 | +0.567 ms (+50.4%) |
| Latency p99, ms | 2.6815 ± 0.2454 | 4.5555 ± 0.2312 | +1.874 ms (+69.9%) |
| App CPU, cores | 2.2595 ± 0.0488 | 2.48 ± 0.0255 | +9.8% |
| CPU per request, ms | 0.4378 ± 0.0095 | 0.4807 ± 0.0051 | +0.043 ms (+9.8%) |
| Memory: RSS whole process, MB | 1405.6 ± 4.5255 | 1465.5 ± 3.2527 | +59.9 MB (+4.3%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1381.85 ± 4.3134 | 1432.4 ± 3.1113 | +50.6 MB (+3.7%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 61.85 ± 7.7075 | 80.5 ± 2.5456 | +18.6 MB (+30.2%) |
| Memory: metaspace + class space committed, MB | 97.5 ± 0.1414 | 121.6 ± 0.0 | +24.1 MB (+24.7%) |
| Memory: metaspace + class space used, MB | 96.8 ± 0.0 | 120.8 ± 0.0 | +24.0 MB (+24.8%) |
| JVM threads | 228.3 ± 0.1414 | 233.4 ± 0.1414 | +5.1 (+2.2%) |
| GC pauses | 1458 ± 28.2843 | 1609.5 ± 0.7071 | +10.4% |
| GC pause total, ms | 2570.1 ± 36.3453 | 4440.305 ± 19.6081 | +72.8% |
| Startup to ready, ms | 3603 ± 663.2662 | 5655.5 ± 10.6066 | +57.0% |
| Startup CPU, s | 9.395 ± 1.0253 | 16.745 ± 0.3748 | +78.2% |
| Classes at ready | 17686.5 ± 3.5355 | 22259.5 ± 0.7071 | +4,573.0 (+25.9%) |

Validity: no failed or dropped requests; agent runs exported spans.

Values are means over the repeated runs; ± = standard deviation BETWEEN the runs (run-to-run noise). "≈ noise" = difference smaller than the combined between-run SD.