# Task 09 — tests: what is measured and how

*2026-10-14. Environment: [setup.md](setup.md). Step 1 = Java, agent mode. Plan status: proposal, not yet run.*

## 1. Questions

1. **Contract**: which metrics do Micrometer and the OTel agent expose, and how do they map to semconv 1.44?
2. **Volumetrics**: how many series, bytes per scrape, samples per second; how do they grow with load?
3. **Cost**: what does metrics capturing cost the app (CPU, RAM, latency), split by part?
4. **Storage**: does the choice null vs full VM change the app-side cost?

## 2. Criteria

| Criterion | Definition | Source |
|---|---|---|
| App CPU | app cgroup CPU / request over the analysis period, extra vs baseline | `samples.csv` |
| RAM | RSS + metaspace, mean / max | `samples.csv`, `smaps_rollup.txt` |
| Latency | k6 p50 / p95 / p99 per 1-min window | `k6-summary.json` |
| Series | series in VM; distinct metric names; labels per metric | `tsdb-status.json`, scrape files |
| Scrape size | bytes and samples per scrape | `vmagent-metrics.txt`, scrape files |
| Stack cost | CPU of vmagent / VM units per sample | `stack-cpu-usec.txt` |

Analysis period: one best 5-min period per level (better of 2 reps), same for all metrics (task 03 rule).

## 3. Tests

| # | Test | Variants | Load | Est. time |
|---|---|---|---|---|
| T1 | Storage off vs on | `mm+otelm` with `null` and `full`, 2 reps | 60% | 0.6 h |
| T2 | Contract survey: scrape, inventory, compare with semconv 1.44 (name, unit, type, attributes: stable / experimental / missing / extra) | `mm`, `otelm`, `mm+otelm` | 60%, one scrape each | 1 h (mostly analysis) |
| T3 | Volumetrics: series and bytes vs request rate | `mm`, `otelm`, `mm+otelm`, `STORE=full` | 20 / 40 / 60% | from T4 runs |
| T4 | Cost matrix | see §4 | 20 / 40 / 60%, 2 reps | ≈ 7.7 h |
| T5 | Cost split by part: collection (agent / registry), aggregation, scrape serving, vmagent + VM | derived from T4 differences + per-thread CPU on 60% runs | 60% | 0.5 h |

T1 decides the store for T4: if the app-side cost is the same (±noise), T4 runs with the stub (`null`), as for traces.

## 4. Cost matrix (T4)

`run-matrix09.sh`, runs interleaved per level and repetition. 100% = 8,600 req/s (60% = 5,160 as in tasks 01 / 03).

| Variant | MM | OTEL | TR | Answers |
|---|---|---|---|---|
| `base` | 0 | 0 | 0 | reference |
| `mm` | 1 | 0 | 0 | Micrometer endpoint + scrape |
| `otelm` | 0 | 1 | 0 | agent metrics + scrape |
| `mm+otelm` | 1 | 1 | 0 | both, Micrometer bridged into the agent |
| `tr` | 0 | 0 | 1 | traces alone (cross-check with task 01) |
| `tr+otelm` | 0 | 1 | 1 | traces + agent metrics |
| `tr+mm+otelm` | 1 | 1 | 1 | everything |

7 variants × 3 levels × 2 reps = 42 runs. **Budget**: user allows 10 h for step 1; with 4 min warmup + 6 min measure
(~11 min per run) the matrix is ≈ 7.7 h. The 15 + 15 min of tasks 01–08 would take 21 h, so the periods are shorter;
a 5-min analysis period still fits (6 aligned 1-min latency windows).

Proposed: `run-matrix09.sh 8600 240 360 raw/matrix` with `STORE` from T1.

## 5. Open points (for approval)

| Point | Proposal |
|---|---|
| Run length | 240 + 360 s instead of 900 + 900 s, to fit 10 h |
| Reps | 2 per level (as before) |
| Go (library vs eBPF) | not in this step |
| Native mode | not in this step |
