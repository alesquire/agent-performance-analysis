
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