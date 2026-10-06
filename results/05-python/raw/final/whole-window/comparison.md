
### 368 req/s (2 runs per variant)

| Metric | baseline | native | Δ native | agent | Δ agent | Δ agent vs native |
|---|---|---|---|---|---|---|
| Achieved req/s | 368.0 ± 0.0 | 368.0 ± 0.0 | +0.0% | 368.0 ± 0.0 | +0.0% | +0.0% |
| Latency p50, ms | 1.6165 ± 0.0049 | 2.109 ± 0.0099 | +0.492 ms (+30.5%) | 2.1755 ± 0.0007 | +0.559 ms (+34.6%) | +0.067 ms (+3.2%) |
| Latency p90, ms | 1.906 ± 0.0014 | 2.5635 ± 0.0106 | +0.657 ms (+34.5%) | 2.664 ± 0.0113 | +0.758 ms (+39.8%) | +0.101 ms (+3.9%) |
| Latency p99, ms | 2.352 ± 0.0226 | 9.2675 ± 0.0926 | +6.915 ms (+294.0%) | 9.23 ± 0.0622 | +6.878 ms (+292.4%) | -0.037 ms (-0.4%) (≈ noise) |
| App CPU, cores | 0.53 ± 0.0 | 0.815 ± 0.0042 | +53.8% | 0.8485 ± 0.0007 | +60.1% | +4.1% |
| CPU per request, ms | 1.4399 ± 0.0011 | 2.2157 ± 0.0115 | +0.776 ms (+53.9%) | 2.3056 ± 0.0004 | +0.866 ms (+60.1%) | +0.090 ms (+4.1%) |
| CPU user share | 0.7905 ± 0.0007 | 0.8555 ± 0.0007 | +8.2% | 0.8625 ± 0.0007 | +9.1% | +0.8% |
| Memory: PSS, all processes, MB | 269.25 ± 0.0707 | 315.7 ± 0.1414 | +46.4 MB (+17.3%) | 303.3 ± 0.1414 | +34.1 MB (+12.6%) | -12.4 MB (-3.9%) |
| Memory: RSS summed over processes (shared pages counted per process), MB | 368.75 ± 0.0707 | 411.35 ± 0.2121 | +42.6 MB (+11.6%) | 459.35 ± 0.0707 | +90.6 MB (+24.6%) | +48.0 MB (+11.7%) |
| Memory: cgroup anonymous (heaps, stacks), MB | 249.05 ± 0.0707 | 295.1 ± 0.0 | +46.1 MB (+18.5%) | 283.0 ± 0.1414 | +33.9 MB (+13.6%) | -12.1 MB (-4.1%) |
| Memory: anonymous PSS, MB (end of run) | 249.1 ± 0.0 | 295.15 ± 0.2121 | +46.0 MB (+18.5%) | 282.8 ± 0.1414 | +33.7 MB (+13.5%) | -12.3 MB (-4.2%) |
| Memory: file-backed PSS (interpreter, .so, files), MB (end of run) | 20.2 ± 0.0 | 20.55 ± 0.0707 | +0.4 MB (+1.7%) | 20.2 ± 0.0 | +0.0 MB (+0.0%) | -0.4 MB (-1.7%) |
| OS threads, all processes | 6.0 ± 0.0 | 10.0 ± 0.0 | +4.0 (+66.7%) | 11.0 ± 0.0 | +5.0 (+83.3%) | +1.0 (+10.0%) |
| PostgreSQL CPU per request, ms (same work in every variant) | 0.2701 ± 0.0003 | 0.2669 ± 0.0011 | -1.2% | 0.2697 ± 0.0004 | -0.1% (≈ noise) | +1.0% |
| k6 CPU, cores | 0.2665 ± 0.0007 | 0.2595 ± 0.0007 | -2.6% | 0.2595 ± 0.0007 | -2.6% | +0.0% (≈ noise) |
| Startup to first response, ms | 403.5 ± 74.2462 | 531 ± 33.9411 | +127.500 ms (+31.6%) | 540.5 ± 71.4178 | +137.000 ms (+34.0%) | +9.500 ms (+1.8%) (≈ noise) |
| Startup CPU, ms | 1043.4 ± 89.944 | 1435.9 ± 37.3352 | +392.500 ms (+37.6%) | 709.1 ± 49.4975 | -334.300 ms (-32.0%) | -726.800 ms (-50.6%) |
| Startup PSS, MB | 255.75 ± 0.0707 | 284.15 ± 0.0707 | +28.4 MB (+11.1%) | 212.45 ± 0.0707 | -43.3 MB (-16.9%) | -71.7 MB (-25.2%) |
| Startup RSS (sum), MB | 356.75 ± 0.3536 | 385.35 ± 0.2121 | +28.6 MB (+8.0%) | 427.6 ± 0.0 | +70.9 MB (+19.9%) | +42.2 MB (+11.0%) |
| Spans exported per request (whole run) | 0.0 ± 0.0 | 10.8995 ± 0.0007 | n/a | 10.9015 ± 0.0007 | n/a | +0.0% |

Validity: no failed or dropped requests; traced runs exported spans.

Values are means over the repeated runs; ± = standard deviation BETWEEN the runs (run-to-run noise). "≈ noise" = difference smaller than the combined between-run SD.

### 736 req/s (2 runs per variant)

| Metric | baseline | native | Δ native | agent | Δ agent | Δ agent vs native |
|---|---|---|---|---|---|---|
| Achieved req/s | 736.0 ± 0.0 | 736.0 ± 0.0 | +0.0% | 736.0 ± 0.0 | +0.0% | +0.0% |
| Latency p50, ms | 1.677 ± 0.0028 | 2.284 ± 0.0085 | +0.607 ms (+36.2%) | 2.339 ± 0.0057 | +0.662 ms (+39.5%) | +0.055 ms (+2.4%) |
| Latency p90, ms | 2.012 ± 0.0 | 3.0625 ± 0.0148 | +1.050 ms (+52.2%) | 3.118 ± 0.0014 | +1.106 ms (+55.0%) | +0.055 ms (+1.8%) |
| Latency p99, ms | 2.604 ± 0.0028 | 10.323 ± 0.0622 | +7.719 ms (+296.4%) | 10.2865 ± 0.1252 | +7.683 ms (+295.0%) | -0.037 ms (-0.4%) (≈ noise) |
| App CPU, cores | 1.058 ± 0.0028 | 1.6385 ± 0.0035 | +54.9% | 1.6995 ± 0.012 | +60.6% | +3.7% |
| CPU per request, ms | 1.4377 ± 0.0042 | 2.226 ± 0.0053 | +0.788 ms (+54.8%) | 2.3094 ± 0.0164 | +0.872 ms (+60.6%) | +0.083 ms (+3.7%) |
| CPU user share | 0.803 ± 0.0 | 0.863 ± 0.0 | +7.5% | 0.8695 ± 0.0007 | +8.3% | +0.8% |
| Memory: PSS, all processes, MB | 273.75 ± 0.0707 | 324.25 ± 0.495 | +50.5 MB (+18.4%) | 323.7 ± 0.1414 | +49.9 MB (+18.2%) | -0.6 MB (-0.2%) |
| Memory: RSS summed over processes (shared pages counted per process), MB | 369.6 ± 0.0 | 416.35 ± 0.495 | +46.8 MB (+12.6%) | 464.6 ± 0.1414 | +95.0 MB (+25.7%) | +48.2 MB (+11.6%) |
| Memory: cgroup anonymous (heaps, stacks), MB | 253.55 ± 0.0707 | 303.7 ± 0.4243 | +50.1 MB (+19.8%) | 303.55 ± 0.2121 | +50.0 MB (+19.7%) | -0.1 MB (-0.0%) (≈ noise) |
| Memory: anonymous PSS, MB (end of run) | 253.6 ± 0.1414 | 304.15 ± 0.6364 | +50.5 MB (+19.9%) | 303.65 ± 0.0707 | +50.0 MB (+19.7%) | -0.5 MB (-0.2%) (≈ noise) |
| Memory: file-backed PSS (interpreter, .so, files), MB (end of run) | 20.2 ± 0.0 | 20.55 ± 0.0707 | +0.4 MB (+1.7%) | 20.15 ± 0.0707 | -0.1 MB (-0.2%) (≈ noise) | -0.4 MB (-1.9%) |
| OS threads, all processes | 6.0 ± 0.0 | 10.0 ± 0.0 | +4.0 (+66.7%) | 11.0 ± 0.0 | +5.0 (+83.3%) | +1.0 (+10.0%) |
| PostgreSQL CPU per request, ms (same work in every variant) | 0.2696 ± 0.0008 | 0.2648 ± 0.0011 | -1.8% | 0.2668 ± 0.0012 | -1.0% | +0.8% |
| k6 CPU, cores | 0.4555 ± 0.0007 | 0.4365 ± 0.0007 | -4.2% | 0.434 ± 0.0 | -4.7% | -0.6% |
| Startup to first response, ms | 369.5 ± 19.0919 | 484.5 ± 62.9325 | +115.000 ms (+31.1%) | 557.5 ± 94.0452 | +188.000 ms (+50.9%) | +73.000 ms (+15.1%) (≈ noise) |
| Startup CPU, ms | 1011.7 ± 32.3855 | 1365.6 ± 88.5298 | +353.900 ms (+35.0%) | 691.55 ± 91.9946 | -320.150 ms (-31.6%) | -674.050 ms (-49.4%) |
| Startup PSS, MB | 255.65 ± 0.0707 | 284.15 ± 0.0707 | +28.5 MB (+11.1%) | 212.25 ± 0.3536 | -43.4 MB (-17.0%) | -71.9 MB (-25.3%) |
| Startup RSS (sum), MB | 356.35 ± 0.2121 | 385.4 ± 0.0 | +29.0 MB (+8.2%) | 427.65 ± 0.0707 | +71.3 MB (+20.0%) | +42.2 MB (+11.0%) |
| Spans exported per request (whole run) | 0.0 ± 0.0 | 10.901 ± 0.0014 | n/a | 10.9005 ± 0.0007 | n/a | -0.0% (≈ noise) |

Validity: no failed or dropped requests; traced runs exported spans.

Values are means over the repeated runs; ± = standard deviation BETWEEN the runs (run-to-run noise). "≈ noise" = difference smaller than the combined between-run SD.

### 1104 req/s (2 runs per variant)

| Metric | baseline | native | Δ native | agent | Δ agent | Δ agent vs native |
|---|---|---|---|---|---|---|
| Achieved req/s | 1104.0 ± 0.0 | 1104.0 ± 0.0 | +0.0% | 1104.0 ± 0.0 | +0.0% | +0.0% |
| Latency p50, ms | 1.674 ± 0.0 | 2.367 ± 0.0113 | +0.693 ms (+41.4%) | 2.4335 ± 0.0007 | +0.760 ms (+45.4%) | +0.067 ms (+2.8%) |
| Latency p90, ms | 2.1565 ± 0.0035 | 3.4895 ± 0.012 | +1.333 ms (+61.8%) | 3.648 ± 0.0042 | +1.492 ms (+69.2%) | +0.159 ms (+4.5%) |
| Latency p99, ms | 2.904 ± 0.0099 | 10.802 ± 0.0438 | +7.898 ms (+272.0%) | 10.9065 ± 0.0219 | +8.002 ms (+275.6%) | +0.104 ms (+1.0%) |
| App CPU, cores | 1.5495 ± 0.0007 | 2.463 ± 0.0071 | +59.0% | 2.555 ± 0.0014 | +64.9% | +3.7% |
| CPU per request, ms | 1.4036 ± 0.0004 | 2.2308 ± 0.0064 | +0.827 ms (+58.9%) | 2.3144 ± 0.0013 | +0.911 ms (+64.9%) | +0.084 ms (+3.7%) |
| CPU user share | 0.81 ± 0.0 | 0.872 ± 0.0 | +7.7% | 0.8775 ± 0.0007 | +8.3% | +0.6% |
| Memory: PSS, all processes, MB | 278.1 ± 0.1414 | 325.75 ± 0.0707 | +47.6 MB (+17.1%) | 325.75 ± 0.0707 | +47.6 MB (+17.1%) | +0.0 MB (+0.0%) (≈ noise) |
| Memory: RSS summed over processes (shared pages counted per process), MB | 370.55 ± 0.0707 | 418.2 ± 0.1414 | +47.6 MB (+12.9%) | 466.45 ± 0.2121 | +95.9 MB (+25.9%) | +48.2 MB (+11.5%) |
| Memory: cgroup anonymous (heaps, stacks), MB | 257.9 ± 0.1414 | 305.1 ± 0.0 | +47.2 MB (+18.3%) | 305.45 ± 0.0707 | +47.6 MB (+18.4%) | +0.3 MB (+0.1%) |
| Memory: anonymous PSS, MB (end of run) | 257.95 ± 0.0707 | 305.5 ± 0.1414 | +47.6 MB (+18.4%) | 305.6 ± 0.4243 | +47.7 MB (+18.5%) | +0.1 MB (+0.0%) (≈ noise) |
| Memory: file-backed PSS (interpreter, .so, files), MB (end of run) | 20.2 ± 0.0 | 20.6 ± 0.0 | +0.4 MB (+2.0%) | 20.25 ± 0.0707 | +0.1 MB (+0.2%) (≈ noise) | -0.4 MB (-1.7%) |
| OS threads, all processes | 6.0 ± 0.0 | 10.0 ± 0.0 | +4.0 (+66.7%) | 11.0 ± 0.0 | +5.0 (+83.3%) | +1.0 (+10.0%) |
| PostgreSQL CPU per request, ms (same work in every variant) | 0.2615 ± 0.0013 | 0.264 ± 0.0011 | +1.0% | 0.2633 ± 0.0001 | +0.7% | -0.3% (≈ noise) |
| k6 CPU, cores | 0.573 ± 0.0 | 0.5765 ± 0.0007 | +0.6% | 0.5725 ± 0.0007 | -0.1% (≈ noise) | -0.7% |
| Startup to first response, ms | 373 ± 53.7401 | 504.5 ± 7.7782 | +131.500 ms (+35.3%) | 569 ± 2.8284 | +196.000 ms (+52.5%) | +64.500 ms (+12.8%) |
| Startup CPU, ms | 1019.75 ± 66.6802 | 1377.3 ± 52.7502 | +357.550 ms (+35.1%) | 713.2 ± 6.9296 | -306.550 ms (-30.1%) | -664.100 ms (-48.2%) |
| Startup PSS, MB | 255.8 ± 0.2828 | 284.1 ± 0.0 | +28.3 MB (+11.1%) | 212.3 ± 0.1414 | -43.5 MB (-17.0%) | -71.8 MB (-25.3%) |
| Startup RSS (sum), MB | 356.65 ± 0.0707 | 385.65 ± 0.2121 | +29.0 MB (+8.1%) | 427.35 ± 0.0707 | +70.7 MB (+19.8%) | +41.7 MB (+10.8%) |
| Spans exported per request (whole run) | 0.0 ± 0.0 | 10.8995 ± 0.0007 | n/a | 10.898 ± 0.0014 | n/a | -0.0% (≈ noise) |

Validity: no failed or dropped requests; traced runs exported spans.

Values are means over the repeated runs; ± = standard deviation BETWEEN the runs (run-to-run noise). "≈ noise" = difference smaller than the combined between-run SD.