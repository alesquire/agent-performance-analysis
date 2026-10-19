---
role: status of task 10 (VictoriaMetrics deep dive); agent-owned
task: plan/10-victoriametrics/task.md
related: plan/09-metrics-capturing, results/09-metrics-capturing
---
# Task 10: VictoriaMetrics - status

## Summary
Not yet started on tests. Interview with the user is in progress (started 2026-10-19). No runs approved.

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
