
### 6450 req/s

| Metric | baseline | agent | Δ agent | jfr | Δ jfr | agent+jfr | Δ agent+jfr |
|---|---|---|---|---|---|---|---|
| Achieved req/s | 6449.2 | n/a | n/a | n/a | n/a | 6399.3 | -0.8% |
| Latency p50, ms | 1.005 | n/a | n/a | n/a | n/a | 11.51 | +1045.3% |
| Latency p90, ms | 2.614 | n/a | n/a | n/a | n/a | 130.407 | +4888.8% |
| Latency p99, ms | 10.405 | n/a | n/a | n/a | n/a | 506.54 | +4768.2% |
| Latency p99.9, ms | 36.601 | n/a | n/a | n/a | n/a | 905.593 | +2374.2% |
| App CPU, cores | 2.873 | n/a | n/a | n/a | n/a | 3.207 | +11.6% |
| CPU per request, ms | 0.4454 | n/a | n/a | n/a | n/a | 0.5011 | +12.5% |
| RSS avg, MB | 1386.4 | n/a | n/a | n/a | n/a | 1584.7 | +14.3% |
| Anon memory avg, MB | 1362.6 | n/a | n/a | n/a | n/a | 1551.7 | +13.9% |
| Metaspace used, MB | 96.8 | n/a | n/a | n/a | n/a | 122.6 | +26.7% |
| GC pauses | 616 | n/a | n/a | n/a | n/a | 669 | +8.6% |
| GC pause total, ms | 1199.59 | n/a | n/a | n/a | n/a | 2765.09 | +130.5% |
| Startup to ready, ms | 2926 | n/a | n/a | n/a | n/a | 5572 | +90.4% |
| Startup CPU, s | 8.3 | n/a | n/a | n/a | n/a | 16.3 | +96.4% |
| Classes at ready | 17700 | n/a | n/a | n/a | n/a | 22323 | +26.1% |

Validity: agent+jfr: failed_rate=0 dropped=15219