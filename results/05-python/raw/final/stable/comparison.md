
### 368 req/s

| Metric | baseline | native | Δ native | agent | Δ agent | Δ agent vs native |
|---|---|---|---|---|---|---|
| Achieved req/s | 368.0 | 368.0 | +0.0% | 368.0 | +0.0% | +0.0% |
| Latency p50, ms | 1.62 ± 0.001 | 2.115 ± 0.002 | +0.495 ms (+30.6%) | 2.176 ± 0.004 | +0.556 ms (+34.3%) | +0.061 ms (+2.9%) |
| Latency p90, ms | 1.909 ± 0.003 | 2.568 ± 0.011 | +0.659 ms (+34.5%) | 2.638 ± 0.009 | +0.729 ms (+38.2%) | +0.070 ms (+2.7%) |
| Latency p99, ms | 2.346 ± 0.013 | 8.929 ± 0.417 | +6.583 ms (+280.6%) | 9.208 ± 0.351 | +6.862 ms (+292.5%) | +0.279 ms (+3.1%) (≈ noise) |
| App CPU, cores | 0.53 ± 0.001 | 0.818 ± 0.001 | +54.3% | 0.846 ± 0.002 | +59.6% | +3.4% |
| CPU per request, ms | 1.4395 ± 0.0018 | 2.2219 ± 0.0028 | +0.782 ms (+54.4%) | 2.2995 ± 0.0065 | +0.860 ms (+59.7%) | +0.078 ms (+3.5%) |
| CPU user share | 0.791 | 0.855 | +8.1% | 0.863 | +9.1% | +0.9% |
| Memory: PSS, all processes, MB | 269.2 ± 0.0 | 315.5 ± 0.3 | +46.3 MB (+17.2%) | 303.3 ± 0.2 | +34.1 MB (+12.7%) | -12.2 MB (-3.9%) |
| Memory: RSS summed over processes (shared pages counted per process), MB | 368.7 ± 0.1 | 411.1 ± 0.3 | +42.4 MB (+11.5%) | 459.1 ± 0.3 | +90.4 MB (+24.5%) | +48.0 MB (+11.7%) |
| Memory: cgroup anonymous (heaps, stacks), MB | 248.9 | 295.0 | +46.1 MB (+18.5%) | 283.0 | +34.1 MB (+13.7%) | -12.0 MB (-4.1%) |
| Memory: anonymous PSS, MB (end of run) | 249.1 ± 3.593 | 295.0 ± 4.725 | +45.9 MB (+18.4%) | 282.7 ± 10.457 | +33.6 MB (+13.5%) | -12.3 MB (-4.2%) |
| Memory: file-backed PSS (interpreter, .so, files), MB (end of run) | 20.2 ± 0.0 | 20.5 ± 0.047 | +0.3 MB (+1.5%) | 20.2 ± 0.047 | +0.0 MB (+0.0%) (≈ noise) | -0.3 MB (-1.5%) |
| OS threads, all processes | 6.0 | 10.0 | +4.0 (+66.7%) | 11.0 | +5.0 (+83.3%) | +1.0 (+10.0%) |
| PostgreSQL CPU per request, ms (same work in every variant) | 0.2707 | 0.2671 | -1.3% | 0.2683 | -0.9% | +0.4% |
| k6 CPU, cores | 0.264 | 0.259 | -1.9% | 0.257 | -2.7% | -0.8% |
| Startup to first response, ms | 351 ± 8.957 | 555 ± 46.954 | +204.000 ms (+58.1%) | 591 ± 21.853 | +240.000 ms (+68.4%) | +36.000 ms (+6.5%) (≈ noise) |
| Startup CPU, ms | 979.8 ± 6.627 | 1462.3 ± 68.071 | +482.500 ms (+49.2%) | 744.1 ± 20.469 | -235.700 ms (-24.1%) | -718.200 ms (-49.1%) |
| Startup PSS, MB | 255.7 ± 0.047 | 284.1 ± 0.047 | +28.4 MB (+11.1%) | 212.4 ± 0.047 | -43.3 MB (-16.9%) | -71.7 MB (-25.2%) |
| Startup RSS (sum), MB | 357.0 ± 0.205 | 385.2 ± 0.125 | +28.2 MB (+7.9%) | 427.6 ± 0.17 | +70.6 MB (+19.8%) | +42.4 MB (+11.0%) |
| Spans exported per request (whole run) | 0.0 | 10.9 | n/a | 10.902 | n/a | +0.0% |

Validity: no failed or dropped requests; traced runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 736 req/s

| Metric | baseline | native | Δ native | agent | Δ agent | Δ agent vs native |
|---|---|---|---|---|---|---|
| Achieved req/s | 736.0 | 736.0 | +0.0% | 736.0 | +0.0% | +0.0% |
| Latency p50, ms | 1.678 ± 0.001 | 2.29 ± 0.004 | +0.612 ms (+36.5%) | 2.34 ± 0.002 | +0.662 ms (+39.5%) | +0.050 ms (+2.2%) |
| Latency p90, ms | 2.009 ± 0.003 | 3.069 ± 0.01 | +1.060 ms (+52.8%) | 3.111 ± 0.006 | +1.102 ms (+54.9%) | +0.042 ms (+1.4%) |
| Latency p99, ms | 2.601 ± 0.009 | 10.353 ± 0.03 | +7.752 ms (+298.0%) | 10.096 ± 0.304 | +7.495 ms (+288.2%) | -0.257 ms (-2.5%) (≈ noise) |
| App CPU, cores | 1.059 ± 0.001 | 1.64 ± 0.002 | +54.9% | 1.705 ± 0.001 | +61.0% | +4.0% |
| CPU per request, ms | 1.4395 ± 0.0013 | 2.2277 ± 0.0029 | +0.788 ms (+54.8%) | 2.3161 ± 0.0011 | +0.877 ms (+60.9%) | +0.088 ms (+4.0%) |
| CPU user share | 0.803 | 0.863 | +7.5% | 0.87 | +8.3% | +0.8% |
| Memory: PSS, all processes, MB | 273.7 ± 0.0 | 324.9 ± 0.2 | +51.2 MB (+18.7%) | 324.0 ± 0.3 | +50.3 MB (+18.4%) | -0.9 MB (-0.3%) |
| Memory: RSS summed over processes (shared pages counted per process), MB | 369.6 ± 0.2 | 417.1 ± 0.3 | +47.5 MB (+12.9%) | 464.6 ± 0.3 | +95.0 MB (+25.7%) | +47.5 MB (+11.4%) |
| Memory: cgroup anonymous (heaps, stacks), MB | 253.5 | 304.3 | +50.8 MB (+20.0%) | 303.8 | +50.3 MB (+19.8%) | -0.5 MB (-0.2%) |
| Memory: anonymous PSS, MB (end of run) | 253.5 ± 3.593 | 304.6 ± 4.725 | +51.1 MB (+20.2%) | 303.7 ± 10.457 | +50.2 MB (+19.8%) | -0.9 MB (-0.3%) (≈ noise) |
| Memory: file-backed PSS (interpreter, .so, files), MB (end of run) | 20.2 ± 0.0 | 20.6 ± 0.047 | +0.4 MB (+2.0%) | 20.1 ± 0.047 | -0.1 MB (-0.5%) | -0.5 MB (-2.4%) |
| OS threads, all processes | 6.0 | 10.0 | +4.0 (+66.7%) | 11.0 | +5.0 (+83.3%) | +1.0 (+10.0%) |
| PostgreSQL CPU per request, ms (same work in every variant) | 0.2687 | 0.266 | -1.0% | 0.2669 | -0.7% | +0.3% |
| k6 CPU, cores | 0.458 | 0.439 | -4.1% | 0.436 | -4.8% | -0.7% |
| Startup to first response, ms | 356 ± 8.957 | 440 ± 46.954 | +84.000 ms (+23.6%) | 624 ± 21.853 | +268.000 ms (+75.3%) | +184.000 ms (+41.8%) |
| Startup CPU, ms | 988.8 ± 6.627 | 1303.0 ± 68.071 | +314.200 ms (+31.8%) | 756.6 ± 20.469 | -232.200 ms (-23.5%) | -546.400 ms (-41.9%) |
| Startup PSS, MB | 255.7 ± 0.047 | 284.2 ± 0.047 | +28.5 MB (+11.1%) | 212.5 ± 0.047 | -43.2 MB (-16.9%) | -71.7 MB (-25.2%) |
| Startup RSS (sum), MB | 356.5 ± 0.205 | 385.4 ± 0.125 | +28.9 MB (+8.1%) | 427.7 ± 0.17 | +71.2 MB (+20.0%) | +42.3 MB (+11.0%) |
| Spans exported per request (whole run) | 0.0 | 10.902 | n/a | 10.901 | n/a | -0.0% |

Validity: no failed or dropped requests; traced runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.

### 1104 req/s

| Metric | baseline | native | Δ native | agent | Δ agent | Δ agent vs native |
|---|---|---|---|---|---|---|
| Achieved req/s | 1104.0 | 1104.0 | +0.0% | 1104.0 | +0.0% | +0.0% |
| Latency p50, ms | 1.671 ± 0.002 | 2.359 ± 0.004 | +0.688 ms (+41.2%) | 2.432 ± 0.001 | +0.761 ms (+45.5%) | +0.073 ms (+3.1%) |
| Latency p90, ms | 2.15 ± 0.01 | 3.473 ± 0.014 | +1.323 ms (+61.5%) | 3.644 ± 0.012 | +1.494 ms (+69.5%) | +0.171 ms (+4.9%) |
| Latency p99, ms | 2.888 ± 0.018 | 10.752 ± 0.024 | +7.864 ms (+272.3%) | 10.916 ± 0.153 | +8.028 ms (+278.0%) | +0.164 ms (+1.5%) |
| App CPU, cores | 1.548 ± 0.003 | 2.457 ± 0.003 | +58.7% | 2.554 ± 0.001 | +65.0% | +3.9% |
| CPU per request, ms | 1.4025 ± 0.0027 | 2.2251 ± 0.003 | +0.823 ms (+58.7%) | 2.3137 ± 0.0006 | +0.911 ms (+65.0%) | +0.089 ms (+4.0%) |
| CPU user share | 0.81 | 0.872 | +7.7% | 0.878 | +8.4% | +0.7% |
| Memory: PSS, all processes, MB | 278.0 ± 0.0 | 325.7 ± 0.3 | +47.7 MB (+17.2%) | 325.7 ± 0.3 | +47.7 MB (+17.2%) | +0.0 MB (+0.0%) (≈ noise) |
| Memory: RSS summed over processes (shared pages counted per process), MB | 370.5 ± 0.1 | 418.0 ± 0.4 | +47.5 MB (+12.8%) | 466.5 ± 0.4 | +96.0 MB (+25.9%) | +48.5 MB (+11.6%) |
| Memory: cgroup anonymous (heaps, stacks), MB | 257.8 | 305.0 | +47.2 MB (+18.3%) | 305.4 | +47.6 MB (+18.5%) | +0.4 MB (+0.1%) |
| Memory: anonymous PSS, MB (end of run) | 257.9 ± 3.593 | 305.4 ± 4.725 | +47.5 MB (+18.4%) | 305.9 ± 10.457 | +48.0 MB (+18.6%) | +0.5 MB (+0.2%) (≈ noise) |
| Memory: file-backed PSS (interpreter, .so, files), MB (end of run) | 20.2 ± 0.0 | 20.6 ± 0.047 | +0.4 MB (+2.0%) | 20.2 ± 0.047 | +0.0 MB (+0.0%) (≈ noise) | -0.4 MB (-1.9%) |
| OS threads, all processes | 6.0 | 10.0 | +4.0 (+66.7%) | 11.0 | +5.0 (+83.3%) | +1.0 (+10.0%) |
| PostgreSQL CPU per request, ms (same work in every variant) | 0.2601 | 0.2633 | +1.2% | 0.2634 | +1.3% | +0.0% |
| k6 CPU, cores | 0.565 | 0.57 | +0.9% | 0.566 | +0.2% | -0.7% |
| Startup to first response, ms | 335 ± 8.957 | 499 ± 46.954 | +164.000 ms (+49.0%) | 571 ± 21.853 | +236.000 ms (+70.4%) | +72.000 ms (+14.4%) |
| Startup CPU, ms | 972.6 ± 6.627 | 1340.0 ± 68.071 | +367.400 ms (+37.8%) | 708.3 ± 20.469 | -264.300 ms (-27.2%) | -631.700 ms (-47.1%) |
| Startup PSS, MB | 255.6 ± 0.047 | 284.1 ± 0.047 | +28.5 MB (+11.2%) | 212.4 ± 0.047 | -43.2 MB (-16.9%) | -71.7 MB (-25.2%) |
| Startup RSS (sum), MB | 356.7 ± 0.205 | 385.5 ± 0.125 | +28.8 MB (+8.1%) | 427.3 ± 0.17 | +70.6 MB (+19.8%) | +41.8 MB (+10.8%) |
| Spans exported per request (whole run) | 0.0 | 10.9 | n/a | 10.897 | n/a | -0.0% |

Validity: no failed or dropped requests; traced runs exported spans.

± = standard deviation inside the run: CPU over 60 s slices, RSS over 1 s samples, latency over k6 windows. "≈ noise" = difference smaller than the combined SD of the two runs.