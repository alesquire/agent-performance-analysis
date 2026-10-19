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
