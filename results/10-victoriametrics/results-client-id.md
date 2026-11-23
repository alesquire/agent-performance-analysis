---
title: "VictoriaMetrics Q4 results: adding client_id"
role: "Measured storage, compute, memory, and read costs for adding client_id to existing series"
task: 10-victoriametrics
covers: [client_id, migration, IndexDB, sample storage, CPU, RSS, query latency]
campaign: raw/client-id-full-20261122
related: [tests-client-id.md, results-q3.md, results-q4.md, victoria-metrics-tutorial.md]
---
# Q4 results for adding `client_id`

## Summary

**All 28 cases finished.** VictoriaMetrics accepted 207.648 billion historical samples. 28 of 28 cases settled before disk was measured. Each comparison was repeated twice.

- **15d.** Adding the label changed mean allocated disk from 5.709 to 5.693 GiB (-0.3%). The largest migration snapshot was 90% at 5.833 GiB (+2.2% versus baseline).
- **365d.** Adding the label changed mean allocated disk from 31.925 to 32.623 GiB (+2.2%). The largest migration snapshot was 90% at 32.583 GiB (+2.1% versus baseline).

## 15d profile

![Q4 comparison for the 15d profile](raw/client-id-full-20261122/client-id-15d.png)

Means of two runs. Backfill and scrape CPU are seconds per million samples. Mixed CPU is in cores.

| Case | IndexDB (GiB) | Samples (GiB) | Allocated (GiB) | Peak allocated (GiB) | Backfill CPU | Scrape CPU | Mixed CPU | Median RSS (MiB) | Peak RSS (MiB) | Dashboard CPU (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 0.916 | 4.793 | 5.709 | 6.859 | 0.218 | 32.600 | 0.046 | 2637.205 | 2638.393 | 0.455 |
| Labeled steady state | 0.900 | 4.793 | 5.693 | 7.148 | 0.221 | 33.000 | 0.046 | 2662.182 | 2666.338 | 0.485 |
| first | 0.992 | 4.794 | 5.786 | 6.880 | 0.216 | 97.800 | 0.049 | 2750.854 | 2769.189 | 0.615 |
| 1h | 1.009 | 4.795 | 5.805 | 6.913 | 0.218 | 39.050 | 0.048 | 2840.441 | 2843.520 | 0.625 |
| 10% | 0.999 | 4.799 | 5.798 | 7.080 | 0.221 | 33.250 | 0.048 | 2832.486 | 2908.650 | 0.590 |
| 50% | 0.995 | 4.797 | 5.792 | 7.107 | 0.221 | 34.000 | 0.048 | 2878.053 | 2894.020 | 0.575 |
| 90% | 1.030 | 4.803 | 5.833 | 7.224 | 0.222 | 36.050 | 0.051 | 2888.660 | 2937.867 | 0.520 |

| Query | Baseline p50 / p95 (ms) | Steady-state p50 / p95 (ms) | First-scrape migration p50 / p95 (ms) |
|---|---:|---:|---:|
| fleet_rate_status | 6.32 / 7.05 | 6.56 / 8.13 | 9.26 / 10.09 |
| svc_rate_uri_24h | 0.98 / 6.71 | 0.91 / 1.55 | 0.99 / 1.49 |
| jvm_heap_50svc | 2.01 / 3.33 | 1.88 / 3.38 | 2.08 / 3.28 |
| instant_topk_cpu | 2.09 / 2.50 | 2.15 / 2.65 | 2.81 / 3.25 |
| api_labels | 0.69 / 3.54 | 0.59 / 3.68 | 0.70 / 4.91 |

## 365d profile

![Q4 comparison for the 365d profile](raw/client-id-full-20261122/client-id-365d.png)

Means of two runs. Backfill and scrape CPU are seconds per million samples. Mixed CPU is in cores.

| Case | IndexDB (GiB) | Samples (GiB) | Allocated (GiB) | Peak allocated (GiB) | Backfill CPU | Scrape CPU | Mixed CPU | Median RSS (MiB) | Peak RSS (MiB) | Dashboard CPU (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 19.524 | 12.399 | 31.925 | 32.011 | 0.318 | 15.150 | 0.046 | 9061.512 | 13537.699 | 0.470 |
| Labeled steady state | 20.196 | 12.424 | 32.623 | 32.626 | 0.325 | 14.900 | 0.048 | 9854.588 | 13523.783 | 0.445 |
| first | 19.705 | 12.417 | 32.125 | 32.130 | 0.318 | 70.400 | 0.050 | 9043.357 | 13556.441 | 0.610 |
| 1h | 19.607 | 12.404 | 32.014 | 32.284 | 0.318 | 11.500 | 0.050 | 9391.465 | 13568.215 | 0.560 |
| 10% | 19.674 | 12.414 | 32.090 | 32.094 | 0.319 | 14.000 | 0.049 | 9139.818 | 13410.018 | 0.480 |
| 50% | 19.889 | 12.416 | 32.308 | 32.311 | 0.322 | 7.750 | 0.054 | 9342.971 | 13637.896 | 0.375 |
| 90% | 20.161 | 12.419 | 32.583 | 32.586 | 0.326 | 2.450 | 0.049 | 10024.779 | 13807.588 | 0.430 |

| Query | Baseline p50 / p95 (ms) | Steady-state p50 / p95 (ms) | First-scrape migration p50 / p95 (ms) |
|---|---:|---:|---:|
| fleet_rate_status | 5.54 / 7.34 | 6.76 / 8.12 | 8.67 / 10.51 |
| svc_rate_uri_24h | 0.89 / 1.39 | 0.89 / 1.35 | 1.04 / 1.36 |
| jvm_heap_50svc | 1.92 / 3.29 | 2.09 / 4.07 | 2.29 / 4.42 |
| instant_topk_cpu | 2.07 / 2.66 | 2.36 / 3.52 | 2.79 / 4.79 |
| api_labels | 0.76 / 6.25 | 0.73 / 6.92 | 0.80 / 7.15 |

## Paired repeats

Each pair below is repeat 1 / repeat 2. Each value subtracts the unlabeled control from the same repeat and profile.

![Paired workload changes](raw/client-id-full-20261122/client-id-paired-deltas.png)

| History | Case | IndexDB (MiB) | Allocated disk (MiB) | Checkpoint CPU (s) | Read and mixed RSS (MiB) | Fleet query p95 (ms) |
|---|---|---:|---:|---:|---:|---:|
| 15d | Steady state | -36.8 / +5.3 | -39.0 / +6.9 | -0.13 / +0.21 | -117 / +167 | +0.30 / +1.86 |
| 15d | First scrape | +51.6 / +104.3 | +50.8 / +106.3 | +5.96 / +7.08 | +39 / +188 | +3.43 / +2.66 |
| 15d | 1 hour | +63.1 / +128.3 | +65.7 / +130.8 | +0.49 / +0.80 | +126 / +280 | +4.41 / +4.00 |
| 15d | 10% | +60.0 / +111.0 | +64.2 / +118.6 | -0.01 / +0.14 | +94 / +297 | +1.72 / +2.06 |
| 15d | 50% | +82.9 / +79.4 | +84.5 / +86.0 | +0.11 / +0.17 | +141 / +340 | +3.99 / +1.34 |
| 15d | 90% | +106.4 / +128.5 | +114.6 / +140.5 | +0.15 / +0.54 | +220 / +283 | +1.24 / +0.80 |
| 365d | Steady state | +632.9 / +744.3 | +659.5 / +769.4 | +1.73 / -1.78 | +750 / +836 | +0.86 / +0.70 |
| 365d | First scrape | +133.2 / +238.2 | +163.6 / +245.6 | +7.51 / +3.54 | -355 / +319 | +2.35 / +3.99 |
| 365d | 1 hour | +46.2 / +124.7 | +58.9 / +123.0 | +0.31 / -1.04 | +725 / -65 | +2.26 / +11.79 |
| 365d | 10% | +128.1 / +179.2 | +154.4 / +183.8 | +0.87 / -1.10 | +280 / -124 | +1.82 / +0.79 |
| 365d | 50% | +357.2 / +390.6 | +382.2 / +401.3 | +0.77 / -2.25 | -161 / +724 | -1.05 / +0.50 |
| 365d | 90% | +560.3 / +744.5 | +579.8 / +766.5 | -0.39 / -2.15 | +707 / +1219 | -1.63 / +0.25 |

### Disk and retained identities

- At 15 days, steady-state disk changed by −39 and +7 MiB. This is within the 41 MiB spread between baseline repeats. Migration was consistently larger than both controls. At the 90% checkpoint, it added 115–141 MiB over the matching baseline.
- At 365 days, steady-state disk grew by 659–769 MiB, about 2.2% on average. IndexDB accounted for 633–744 MiB of that increase. Sample storage changed by only 25–27 MiB. The late migration snapshots converged toward the labeled control, with the 90% mean 41 MiB below it. This difference is small relative to the pair spread, and these runs establish no annual disk premium above steady state.
- The 15-day history spanned one monthly partition. Each migration snapshot had 200,000 partition–series entries versus 100,000 in either control. The annual history spanned 13 partitions. The cutover month contained both identities, giving 1.4 million partition–series entries versus 1.3 million in either control. The generator kept the same number of samples. These counts describe the global index across partitions, while per-day entries depend on which identities received data that day. [Index layout](victoria-metrics-tutorial.md)

### CPU, memory, and query latency

- The first labeled scrape was the largest repeatable compute cost. For that 100,000-series batch, VictoriaMetrics used 9.36–10.20 CPU seconds at 15 days versus 3.12–3.40 in the controls, and 5.99–8.09 seconds annually versus 0.58–2.45. The timed checkpoint includes flushing and can include background work. The annual control spread makes the absolute paired deltas more informative than a multiplier.
- Steady-state historical ingestion CPU rose about 1% at 15 days and 2% at 365 days. The five-scrape mixed phase spent roughly one CPU second per case, so it provides limited resolution for sustained CPU overhead.
- Annual steady-state median read/mixed RSS rose by 750–836 MiB, about 8.8% on average. Annual peak RSS changed by −76 and +48 MiB between controls. At 15 days the steady-state RSS delta changed sign, while the migration snapshots showed a higher median read/mixed RSS in both repeats.
- At the first scrape, fleet-rate query mean p95 rose from 7.05 to 10.09 ms for 15 days and from 7.34 to 10.51 ms for 365 days. The effect was visible in both repeats. The 365-day one-hour p95 varied from 10.47 to 18.26 ms. The grouping query on the common dashboard reads across the cutover, so both identities can contribute to index lookups. The separate `client_id` filter and grouping queries are in the raw results.

### Relation to the earlier measurements

Q3 attributed almost all label overhead to IndexDB, which the annual `client_id` comparison also shows. The earlier key-length experiment used a single metric with fewer labels and forced a merge. This study uses a wide, mixed Micrometer workload and ordinary background merges, so compare the direction and repeat spread across studies. The absolute sizes describe different workloads. [Q3 alias results](results-q3.md) · [Earlier key-length experiment](results-q4.md)

## Measurement scope

- Matched historical windows contained 100,000 active base series and used identical timestamps and values across cases. The same VictoriaMetrics version and dashboard requests were used throughout. Migration snapshots independently reconstructed the two series identities surrounding each modeled cutover.
- The configured retention period exceeded the modeled history by two days to allow complete historical ingestion. The post-expiry point uses the labeled steady-state control as an estimate once the legacy partitions are gone. The campaign did not time physical deletion by the retention scheduler.
- Mixed-load scrapes followed an accelerated five-second wall-clock schedule. The stored timestamps used the actual 30-second or five-minute sample interval. Peak values are samples at five-second intervals.
- Raw results contain [the manifest](raw/client-id-full-20261122/manifest.json), [campaign log](raw/client-id-full-20261122/campaign.log), the per-case metrics, and client-specific and cutover-spanning query timings.
