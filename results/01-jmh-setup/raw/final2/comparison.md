
### 1720 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 1720.0 | 1720.0 | +0.0% | 1720.0 | +0.0% | 1720.0 | +0.0% |
| Latency p50, ms | 0.49 ± 0.002 | 0.509 ± 0.003 | +0.019 ms (+3.9%) | 0.495 ± 0.006 | +0.005 ms (+1.0%) (≈ noise) | 0.523 ± 0.003 | +0.033 ms (+6.7%) |
| Latency p90, ms | 0.667 ± 0.004 | 0.697 ± 0.004 | +0.030 ms (+4.5%) | 0.676 ± 0.009 | +0.009 ms (+1.3%) (≈ noise) | 0.72 ± 0.006 | +0.053 ms (+7.9%) |
| Latency p99, ms | 1.041 ± 0.011 | 1.071 ± 0.009 | +0.030 ms (+2.9%) | 1.044 ± 0.009 | +0.003 ms (+0.3%) (≈ noise) | 1.093 ± 0.014 | +0.052 ms (+5.0%) |
| App CPU, cores | 0.763 ± 0.005 | 0.824 ± 0.005 | +8.0% | 0.776 ± 0.01 | +1.7% | 0.858 ± 0.006 | +12.5% |
| CPU per request, ms | 0.4433 ± 0.0027 | 0.4788 ± 0.0027 | +0.035 ms (+8.0%) | 0.4513 ± 0.0061 | +0.008 ms (+1.8%) | 0.4986 ± 0.0033 | +0.055 ms (+12.5%) |
| Memory: RSS whole process, MB | 1388.4 ± 0.9 | 1463.2 ± 0.7 | +74.8 MB (+5.4%) | 1417.8 ± 2.0 | +29.4 MB (+2.1%) | 1564.9 ± 0.9 | +176.5 MB (+12.7%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1364.5 | 1430.1 | +65.6 MB (+4.8%) | 1393.6 | +29.1 MB (+2.1%) | 1531.5 | +167.0 MB (+12.2%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 48.7 | 67.1 | +18.4 MB (+37.8%) | 49.8 | +1.1 MB (+2.3%) | 68.1 | +19.4 MB (+39.8%) |
| Memory: metaspace + class space committed, MB | 97.6 | 121.6 | +24.0 MB (+24.6%) | 99.3 | +1.7 MB (+1.7%) | 123.2 | +25.6 MB (+26.2%) |
| Memory: metaspace + class space used, MB | 96.6 | 120.8 | +24.2 MB (+25.1%) | 98.3 | +1.7 MB (+1.8%) | 122.4 | +25.8 MB (+26.7%) |
| JVM threads | 228.1 | 233.1 | +5.0 (+2.2%) | 231.1 | +3.0 (+1.3%) | 236.1 | +8.0 (+3.5%) |
| GC pauses | 484 | 533 | +10.1% | 494 | +2.1% | 535 | +10.5% |
| GC pause total, ms | 783.7 | 1187.38 | +51.5% | 858.11 | +9.5% | 1192.67 | +52.2% |
| Startup to ready, ms | 3297 | 5012 | +52.0% | 3306 | +0.3% | 5333 | +61.8% |
| Startup CPU, s | 9.43 | 14.77 | +56.6% | 9.55 | +1.3% | 15.57 | +65.1% |
| Classes at ready | 17689 | 22002 | +4,313.0 (+24.4%) | 18025 | +336.0 (+1.9%) | 22339 | +4,650.0 (+26.3%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 3440 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 3440.0 | 3440.0 | +0.0% | 3440.0 | +0.0% | 3440.0 | +0.0% |
| Latency p50, ms | 0.484 ± 0.003 | 0.514 ± 0.004 | +0.030 ms (+6.2%) | 0.486 ± 0.003 | +0.002 ms (+0.4%) (≈ noise) | 0.553 ± 0.022 | +0.069 ms (+14.3%) |
| Latency p90, ms | 0.664 ± 0.008 | 0.716 ± 0.013 | +0.052 ms (+7.8%) | 0.662 ± 0.01 | -0.002 ms (-0.3%) (≈ noise) | 0.939 ± 0.105 | +0.275 ms (+41.4%) |
| Latency p99, ms | 1.046 ± 0.042 | 1.267 ± 0.083 | +0.221 ms (+21.1%) | 1.059 ± 0.105 | +0.013 ms (+1.2%) (≈ noise) | 2.274 ± 0.318 | +1.228 ms (+117.4%) |
| App CPU, cores | 1.472 ± 0.012 | 1.617 ± 0.019 | +9.9% | 1.479 ± 0.016 | +0.5% (≈ noise) | 1.813 ± 0.08 | +23.2% |
| CPU per request, ms | 0.4279 ± 0.0036 | 0.4699 ± 0.0055 | +0.042 ms (+9.8%) | 0.43 ± 0.0048 | +0.002 ms (+0.5%) (≈ noise) | 0.527 ± 0.0233 | +0.099 ms (+23.2%) |
| Memory: RSS whole process, MB | 1389.1 ± 0.7 | 1465.7 ± 0.7 | +76.6 MB (+5.5%) | 1426.9 ± 10.6 | +37.8 MB (+2.7%) | 1607.0 ± 5.2 | +217.9 MB (+15.7%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1365.3 | 1432.5 | +67.2 MB (+4.9%) | 1402.8 | +37.5 MB (+2.7%) | 1573.6 | +208.3 MB (+15.3%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 52.2 | 70.8 | +18.6 MB (+35.6%) | 54.5 | +2.3 MB (+4.4%) | 72.1 | +19.9 MB (+38.1%) |
| Memory: metaspace + class space committed, MB | 97.6 | 121.7 | +24.1 MB (+24.7%) | 99.3 | +1.7 MB (+1.7%) | 123.2 | +25.6 MB (+26.2%) |
| Memory: metaspace + class space used, MB | 96.9 | 120.8 | +23.9 MB (+24.7%) | 98.3 | +1.4 MB (+1.4%) | 122.4 | +25.5 MB (+26.3%) |
| JVM threads | 228.1 | 234.1 | +6.0 (+2.6%) | 231.1 | +3.0 (+1.3%) | 237.1 | +9.0 (+3.9%) |
| GC pauses | 958 | 1068 | +11.5% | 984 | +2.7% | 1066 | +11.3% |
| GC pause total, ms | 1740.01 | 2671.14 | +53.5% | 1781.75 | +2.4% | 2961.18 | +70.2% |
| Startup to ready, ms | 3407 | 5561 | +63.2% | 3397 | -0.3% | 5949 | +74.6% |
| Startup CPU, s | 9.98 | 16.49 | +65.2% | 9.77 | -2.1% | 17.67 | +77.1% |
| Classes at ready | 17695 | 22003 | +4,308.0 (+24.3%) | 18029 | +334.0 (+1.9%) | 22322 | +4,627.0 (+26.1%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 5160 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 5158.6 | 5159.4 | +0.0% | 5159.8 | +0.0% | 5157.1 | -0.0% |
| Latency p50, ms | 0.644 ± 0.071 | 0.921 ± 0.229 | +0.277 ms (+43.0%) | 0.75 ± 0.127 | +0.106 ms (+16.5%) (≈ noise) | 0.796 ± 0.058 | +0.152 ms (+23.6%) |
| Latency p90, ms | 1.857 ± 0.281 | 2.604 ± 0.492 | +0.747 ms (+40.2%) | 2.058 ± 0.288 | +0.201 ms (+10.8%) (≈ noise) | 2.308 ± 0.269 | +0.451 ms (+24.3%) |
| Latency p99, ms | 5.516 ± 1.289 | 8.922 ± 1.944 | +3.406 ms (+61.7%) | 7.298 ± 1.307 | +1.782 ms (+32.3%) (≈ noise) | 10.142 ± 7.358 | +4.626 ms (+83.9%) (≈ noise) |
| App CPU, cores | 2.43 ± 0.089 | 2.715 ± 0.157 | +11.7% | 2.569 ± 0.093 | +5.7% | 2.64 ± 0.057 | +8.6% |
| CPU per request, ms | 0.471 ± 0.0173 | 0.5261 ± 0.0304 | +0.055 ms (+11.7%) | 0.4978 ± 0.018 | +0.027 ms (+5.7%) | 0.5118 ± 0.011 | +0.041 ms (+8.7%) |
| Memory: RSS whole process, MB | 1405.5 ± 7.1 | 1484.5 ± 5.6 | +79.0 MB (+5.6%) | 1423.8 ± 4.6 | +18.3 MB (+1.3%) | 1596.7 ± 1.4 | +191.2 MB (+13.6%) |
| Memory: anonymous (heap, metaspace, stacks, malloc), MB | 1381.5 | 1451.1 | +69.6 MB (+5.0%) | 1399.6 | +18.1 MB (+1.3%) | 1563.1 | +181.6 MB (+13.1%) |
| Memory: Java heap live data after GC, MB (heap committed fixed at 1,024) | 59.9 | 76.2 | +16.3 MB (+27.2%) | 63.3 | +3.4 MB (+5.7%) | 87.1 | +27.2 MB (+45.4%) |
| Memory: metaspace + class space committed, MB | 97.6 | 121.7 | +24.1 MB (+24.7%) | 99.3 | +1.7 MB (+1.7%) | 123.3 | +25.7 MB (+26.3%) |
| Memory: metaspace + class space used, MB | 96.8 | 120.8 | +24.0 MB (+24.8%) | 98.6 | +1.8 MB (+1.9%) | 122.5 | +25.7 MB (+26.5%) |
| JVM threads | 228.3 | 234.5 | +6.2 (+2.7%) | 231.2 | +2.9 (+1.3%) | 237.3 | +9.0 (+3.9%) |
| GC pauses | 1471 | 1602 | +8.9% | 1432 | -2.7% | 1601 | +8.8% |
| GC pause total, ms | 3283.57 | 5611.56 | +70.9% | 3698.5 | +12.6% | 4673.65 | +42.3% |
| Startup to ready, ms | 3977 | 6507 | +63.6% | 4279 | +7.6% | 6216 | +56.3% |
| Startup CPU, s | 11.08 | 18.52 | +67.1% | 11.64 | +5.1% | 18.23 | +64.5% |
| Classes at ready | 17689 | 22252 | +4,563.0 (+25.8%) | 18027 | +338.0 (+1.9%) | 22596 | +4,907.0 (+27.7%) |

Validity: no failed or dropped requests; agent runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.