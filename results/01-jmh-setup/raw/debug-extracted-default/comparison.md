
### 1900 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 1900.0 | 1900.0 | +0.0% | 1900.0 | +0.0% | 1900.0 | +0.0% |
| Latency p50, ms | 0.791 | 0.831 | +5.1% | 0.819 | +3.5% | 0.82 | +3.7% |
| Latency p90, ms | 1.087 | 1.152 | +6.0% | 1.172 | +7.8% | 1.116 | +2.7% |
| Latency p99, ms | 1.729 | 2.17 | +25.5% | 1.906 | +10.2% | 1.67 | -3.4% |
| Latency p99.9, ms | 8.286 | 16.65 | +100.9% | 7.354 | -11.2% | 5.714 | -31.0% |
| App CPU, cores | 0.928 | 1.06 | +14.2% | 1.002 | +8.0% | 1.038 | +11.9% |
| CPU per request, ms | 0.4884 | 0.5581 | +14.3% | 0.5275 | +8.0% | 0.5464 | +11.9% |
| RSS avg, MB | 1421.1 | 1464.4 | +3.0% | 1441.4 | +1.4% | 1492.9 | +5.1% |
| Anon memory avg, MB | 1397.2 | 1431.3 | +2.4% | 1417.4 | +1.4% | 1459.5 | +4.5% |
| Metaspace used, MB | 96.7 | 120.6 | +24.7% | 98.3 | +1.7% | 122.2 | +26.4% |
| GC pauses | 34 | 39 | +14.7% | 33 | -2.9% | 36 | +5.9% |
| GC pause total, ms | 121.2 | 192.06 | +58.5% | 115.65 | -4.6% | 131.78 | +8.7% |
| Startup to ready, ms | 4215 | 5974 | +41.7% | 4265 | +1.2% | 6216 | +47.5% |
| Startup CPU, s | 10.99 | 16.65 | +51.5% | 11.53 | +4.9% | 17.49 | +59.1% |
| Classes at ready | 17697 | 22256 | +25.8% | 18037 | +1.9% | 22607 | +27.7% |

Validity: no failed or dropped requests; agent runs exported spans.

### 3800 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 3800.0 | 3800.0 | +0.0% | 3800.0 | +0.0% | 3800.0 | +0.0% |
| Latency p50, ms | 0.777 | 0.835 | +7.5% | 0.804 | +3.5% | 0.841 | +8.2% |
| Latency p90, ms | 1.185 | 1.355 | +14.3% | 1.236 | +4.3% | 1.437 | +21.3% |
| Latency p99, ms | 5.508 | 10.004 | +81.6% | 4.4 | -20.1% | 5.536 | +0.5% |
| Latency p99.9, ms | 40.925 | 42.765 | +4.5% | 22.214 | -45.7% | 32.058 | -21.7% |
| App CPU, cores | 1.571 | 1.742 | +10.9% | 1.675 | +6.6% | 1.814 | +15.5% |
| CPU per request, ms | 0.4135 | 0.4583 | +10.8% | 0.4408 | +6.6% | 0.4774 | +15.5% |
| RSS avg, MB | 1403.4 | 1482.5 | +5.6% | 1442.4 | +2.8% | 1512.2 | +7.8% |
| Anon memory avg, MB | 1379.5 | 1448.8 | +5.0% | 1418.3 | +2.8% | 1478.9 | +7.2% |
| Metaspace used, MB | 96.8 | 120.6 | +24.6% | 98.4 | +1.7% | 122.2 | +26.2% |
| GC pauses | 51 | 60 | +17.6% | 50 | -2.0% | 56 | +9.8% |
| GC pause total, ms | 142.41 | 237.98 | +67.1% | 162.46 | +14.1% | 185.62 | +30.3% |
| Startup to ready, ms | 4079 | 6339 | +55.4% | 4398 | +7.8% | 6359 | +55.9% |
| Startup CPU, s | 10.88 | 17.43 | +60.2% | 11.11 | +2.1% | 18.02 | +65.6% |
| Classes at ready | 17689 | 22268 | +25.9% | 18025 | +1.9% | 22591 | +27.7% |

Validity: baseline: failed_rate=0.21761212620941922 dropped=0; jfr: failed_rate=0.2189288643470862 dropped=0; agent: failed_rate=0.21753413362222096 dropped=0; agent+jfr: failed_rate=0.21744202876303173 dropped=0

### 5700 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 5436.2 | 5487.7 | +0.9% | 5658.1 | +4.1% | 5592.6 | +2.9% |
| Latency p50, ms | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| Latency p90, ms | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| Latency p99, ms | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| Latency p99.9, ms | 0 | 0 | n/a | 0 | n/a | 0 | n/a |
| App CPU, cores | 0.013 | 0.004 | -69.2% | 0.013 | +0.0% | 0.01 | -23.1% |
| CPU per request, ms | 0.0025 | 0.0008 | -68.0% | 0.0022 | -12.0% | 0.0018 | -28.0% |
| RSS avg, MB | 1400.8 | 1474.5 | +5.3% | 1445.4 | +3.2% | 1506.2 | +7.5% |
| Anon memory avg, MB | 1376.8 | 1441.3 | +4.7% | 1421.3 | +3.2% | 1472.8 | +7.0% |
| Metaspace used, MB | 96.8 | 120.6 | +24.6% | 98.3 | +1.5% | 122.2 | +26.2% |
| GC pauses | 0 | 0 | n/a | 0 | n/a | 1 | n/a |
| GC pause total, ms | 0 | 0 | n/a | 0 | n/a | 2.38 | n/a |
| Startup to ready, ms | 3442 | 6735 | +95.7% | 3791 | +10.1% | 5534 | +60.8% |
| Startup CPU, s | 9.59 | 18.5 | +92.9% | 10.11 | +5.4% | 15.81 | +64.9% |
| Classes at ready | 17689 | 22266 | +25.9% | 18025 | +1.9% | 22335 | +26.3% |

Validity: baseline: failed_rate=1 dropped=15831; jfr: failed_rate=1 dropped=2517; agent: failed_rate=1 dropped=12744; agent+jfr: failed_rate=1 dropped=6448