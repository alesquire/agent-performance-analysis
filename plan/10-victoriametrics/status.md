---
role: status of task 10 (VictoriaMetrics deep dive); agent-owned
task: plan/10-victoriametrics/task.md
related: plan/09-metrics-capturing, results/09-metrics-capturing
---
# Task 10: VictoriaMetrics - status

## Summary
Q1 through Q3 have results. The env label rename experiment previously called Q4 also finished. Question 4 in task.md now covers adding client_id. The interview decisions and benchmark plan are recorded below.

## Log (GMT+4)
| Time | Event |
|---|---|
| 2026-10-19 | Task started, plan.md set to In Progress, interview opened |

## Log addendum
| Time | Event |
|---|---|
| 2026-10-19 | Docs read (FAQ, single-node, key concepts, troubleshooting). Written results/10-victoriametrics/victoria-metrics-tutorial.md (items marked [unverified] to be checked in the harness). Harness build next; no runs started. |
| 2026-10-19 | User message: "build the harness and start. I'll return in 12 hours" - taken as approval to run the Q1 campaign as agreed in the interview (6 variants x 2 reps + reference), no other runs. Tutorial fixed to the document style (front matter with title/role/covers/keywords, Contents). |
| 2026-10-19 | Harness built: VM single-node v1.154.0 in /opt/perf/vm10 (VM on CPUs 0-7, generator 8-11), scripts in results/10-victoriametrics/scripts (vmgen Go generator, run10.py, campaign10.sh). Smoke: 25M samples/s ingest, 1.3 B/sample, ~170 B index/series/day. vmmemWSL affinity not readable without admin: not verified. |
| 2026-10-19 10:04 | Campaign (re)started: 10 000 services x 144 Micrometer series = 1.44 M series, 2 days x 30 s = 8.3 G samples, DB 11.1 GB (samples 10.9 GB + index 0.26 GB, first run). One run ≈ 13 min. Order: rep 1 (A / A+B at 0.1, 1, 10 %, reference without A/B), rep 2, extras (per-day index off, 1000 services x 20 days). Results in results/10-victoriametrics/raw, scripts/analyze10.py makes charts. First attempt (q-reps 15) discarded after 1 run to use 60 query repetitions. |
| 2026-10-19 13:06 | Main Q1 matrix done: 13 runs (rep 1 and 2 of 6 variants + reference), all ok. Early reading: B adds +54/+61/+71 MB index (+21/+23/+25 %) at 0.1/1/10 %, sample data unchanged, backfill CPU about +1 %, peak RSS +10..14 %, read latency by B = by A. Extras running (per-day index off; 1000 services x 20 days), about 1 h. results.md next. |
| 2026-10-19 14:00 | Campaign done: 18 runs (13 main + 4 extras + none-reference counted in 13), all rc=0. Per-day index off: index 267 -> 92 MB; B costs +19..23 % of index in all setups. |
| 2026-10-19 14:20 | results.md, setup.md, tests.md written, 15 charts in results/10-victoriametrics/images. Scratch data dirs removed from the VM. Q1 answered; waiting for the next question from the user. |

| 2026-10-20 | User asked to answer Q2 (formula for storage/index increase of a new attribute X). Fitting from Q1 data and VM source first; any calibration runs need approval. |
| 2026-10-20 | results/10-victoriametrics/results-q2.md written (draft formula: samples + index, source-derived entry families, fit on Q1, 2 charts). Per-day coefficient inconsistent (12.8 vs 3.9 B/series/day) -> calibration series (35 runs, ~2 h) proposed, awaiting approval. |
| 2026-10-20 | User approved the Q2 calibration series ("go ahead with the tests") and asked for LaTeX formulas. vmgen extended (-step, -xmode dep/rot/indep, -xlen, -xkeylen, -xnames, -xm, -xsplit); smoke ok (72k series). Campaign scripts/campaign_q2.sh `main` (about 50 runs, index-only runs at 4 samples/series/day + E6 with real samples) started; validation batch (3 points) after the fit. |
| 2026-10-20 09:07-10:25 | Q2 calibration main batch: 49 runs ok (vmgen index-only runs at 4 samples/series/day, 1.44 M series; E0 control, E1 value size, E2 days 1-28 pdi on/off, E3 rotating values, E4 45/75 days, E5 key/names/values, E6 independent X with real samples). |
| 2026-10-20 10:30-10:55 | Found: runs whose history end was hour-aligned covered 3 calendar dates instead of 2 (floor of the tick index) - explains the 25-30 % offset between the main batch, the repeats and Q1. Fixed with --end-align 86400 (D days = D dates); extra runs redone. Validation V1-V3 (predictions recorded in raw/q2-validation-predictions.json before the runs): errors -11 / +33 / -20 % -> model too narrow (X on all series only). |
| 2026-10-20 10:58 | Started E7: X on ONE metric (fleet of http_server_requests_seconds_count only, 600 k series), D 1-28, L 8-128, U 0.1-10 %, pdi on/off, 27 runs; then refit + validation on one-metric cases. |
| 2026-10-20 11:26 | E7 done (25 runs, one-metric fleet 600 k series). Regression on E7: dI = S(5.9+7.0D+0.48L+0.62LD)+61.7UD (14 runs, 2.9 % mean, 9 % max); pdi off: S(10.0+1.01L)(1+D/30). |
| 2026-10-20 11:36 | Validation 2 (W1-W3, predictions recorded before): +1 / +7 / -18 % (-2 % with the real partition count). results-q2.md rewritten (LaTeX, fixed coefficients, bullets instead of the broken table); charts q2f-*.png. Q2 answered; waiting for the next question. Archive plan (archive-plan.md) starts next, at the user's request. |
| 2026-10-21 | User added Q3 (three OTEL attributes, 15 days/30 s and 1 year/5 min). Computed from the Q2 formula, no runs: results-q3.md, scripts/q3_calc.py, 2 charts. 1-year column is an extrapolation (calibrated to 28 days). |
| 2026-10-21 | User asked to measure Q3 ("go ahead"). Campaign `campaign_q2.sh q3`: 10 runs, one metric 100 002 series, real intervals (15 d/30 s, 365 d/300 s), ref + env/pod/deployment per case, pod case + ref repeated. First start failed (WSL default user is now al, data dir root-owned): restarted with -u root. |
| 2026-10-21 09:21 | Q3 15-day runs done (4 runs, ok). Measured data growth +0.6..1.1 %, not 0 (user pointed out). 365-day runs were invalid (VM -retentionPeriod=3M dropped history older than 90 days); run10.py got --retention, d365 runs restarted with 14M. results-q3.md rewritten for 15 days with measured data and index; 1-year pending. |
| 2026-10-21 10:00 | User asked why a 3-value label costs +16.6 MB of sample space and demanded a verified explanation, not a guess. Read v1.154.0 source (cloned to scratchpad): block header 81 B, no label text in blocks, merge rules, index rows per series and day. Tutorial section 11 rewritten with [source] / [measured] / not-established parts. run10.py now saves parts.json (BlocksCount per part) for the next runs. Sample-space cause still to be confirmed by the d15 repeats. |

**Q1 status: done.** Answer: B adds +51/+58/+70 MB index (+20..25 %), no series/sample change, CPU ±1 %, RSS +8..15 %, read latency by B = by A.

## Interview results (2026-10-19)
| Topic | Decision |
|---|---|
| Environment | Reuse the Java WSL distro (no new instance); pin CPU affinity VM vs load generator |
| VM mode | Single-node; cluster later if needed |
| Ingest | Synthetic generator via remote-write / import API, 30 s sample interval, Micrometer-like series |
| Reads | Dashboard range queries; filter/group by A vs B; /api/v1/series + label-values; instant queries |
| Cardinality meaning | distinct values of A / total series of the metric (0.1 / 1 / 10 %) |
| Volume | Calibrate series x retention so data dir ≈ 10 GB; align service count (≤10k) and report it |
| Run design | Baseline (no B) + B=A at 0.1/1/10 %; each ingested fresh; 2 reps; best 5-min window |
| Time budget | up to 12 h of test time |
| Retention / churn | not discussed; default: constant retention, churn as a separate question (to confirm) |

## Plan
1. Read VM docs (cardinality, indexdb, storage, `-search.*` flags, metrics `/metrics` self-metrics, `/api/v1/status/tsdb`) - first, answer may exist.
2. Build harness: VM single-node, generator, collector for CPU/RAM/latency, disk du + internal sizes via API.
3. Calibration of 10 GB profile (needs approval before any run).
4. Q1 matrix.

No runs started; each series needs explicit user approval.
| 2026-10-21T10:22:40+04:00 | Q3 campaign finished (all 10 runs). 1y pod repeat: index 3561.1 MB (+1861.1). results-q3.md and tutorial 11.2 updated |
| 2026-10-25T13:32:00+04:00 | Q4 started on user approval: env vs deployment_environment_name (values prod/dev/test), 100 002 series, 15 d and 1 y, ref + 2 reps each, with force_merge. 10 runs, ~1.3 h. Scripts: campaign_q2.sh q4, vmgen -envkey, run10.py --force-merge |
| 2026-10-25T14:58:00+04:00 | Q4 finished (10 runs). 1y: long key +75.6 MB index vs env (+3.9 %), 15 d: +2.2 MB (noise); samples equal. results-q4.md, q4_calc.py, raw/q4.json written |
| 2026-10-25T16:40:00+04:00 | Tutorial cut from 308 to 105 lines: structure moved to two pictures (index-map.png, index-map-alias.png); exact-bytes example moved to results-q3.md section 6; pictures assume one global index (INDEX_PARTS=1) |
| 2026-10-25T19:29:00+04:00 | Tutorial intro restored (two stores, series identity, IndexDB row tables, PlantUML diagrams) before the pictures; sections renumbered 1-8 (189 lines) |
| 2026-10-25T19:50:00+04:00 | Tutorial section 3: added byte layout of every item kind and a sorted listing of the rows of series A and B (checked in index_db.go, metric_name.go) |
| 2026-10-25T20:20:00+04:00 | Theory check against Q1-Q4 written: results-theory-check.md (partitioning ON in all runs, 13 partitions at 1 year; rows within 0.2-1.6 % of the layout; disk bytes 2-12x below logical) |
| 2026-10-25T22:37:00+04:00 | Offline encoder estimate started (approved "go"): real mergeset tables fed with the real index rows, no VictoriaMetrics process; 15-day reference 49.1 MB against measured 67.7 MB; year variants running (scripts/idxenc_test.go, start_idxenc.sh) |
| 2026-10-25T23:10:00+04:00 | Offline encoder estimate done: reference 1327 MB against 1710.5 measured; Q3 increases +11..17 %, Q4 1.9x too high (open); kind 6 is 78 % of the index on disk; section 7 in results-theory-check.md |
| 2026-10-26T09:00:00+04:00 | Tutorial section 3: byte-level listing replaced by a picture of the rows of one series (images/index-rows.png, scripts/index_rows.py) |
| 2026-10-26T09:40:00+04:00 | Tutorial section 3: added how a row is found (metaindex, index block, data block, binary search; cost per part; when a scan happens), picture images/index-lookup.png, scripts/index_lookup.py |
| 2026-10-26T22:27:00+04:00 | Tutorial published as a Claude artifact (9 lessons, kind cards, calculator for index and sample size, no monthly partitions); source saved as results/10-victoriametrics/victoria-metrics-tutorial.html and committed |
| 2026-10-26T22:50:00+04:00 | Article moved to the project root as "The Price of an Attribute.html" (images stay in results/10-victoriametrics/images); artifact retitled |

## Question 4: client_id

On 2026-11-22 the user confirmed 100,000 series per day, one stable client_id for each metric name and existing label set, a 50% share for the most common ID and a Gaussian tail, matched baseline and labeled cases, and a migration case where legacy series remain stored but receive no new samples. The comparison includes the previous dashboard workload. See the [test plan](../../results/10-victoriametrics/tests-client-id.md).

- The approved reduced-history smoke passed. Each case accepted 345,600 samples across 1,440 base series. Migration export probes verified the cutover and the absence of duplicate timestamps within each probed identity. The 100,000-series catalog passed the label count, serialized size, and client distribution checks. See the [smoke chart](../../results/10-victoriametrics/raw/client-id-smoke-mr6t0r6i/comparison.png).
- The separately approved full matrix started in the Java distro using the same WSL VM as the smoke. It runs two repeats of two controls and five migration checkpoints for both retention profiles. Each case uses its own data directory and listener. See the [campaign log](../../results/10-victoriametrics/raw/client-id-full-20261122/campaign.log).
- The full matrix finished on 2026-11-23. All 28 cases accepted their expected historical sample counts and settled before disk measurements. The annual steady state used 659–769 MiB more allocated disk and 750–836 MiB more median process RSS during reads and mixed load. The first labeled scrape added CPU in both repeats of each profile. The 15-day steady-state disk delta changed sign between repeats. The post-expiry point is modeled from the steady-state control. See the [results and paired charts](../../results/10-victoriametrics/results-client-id.md).
