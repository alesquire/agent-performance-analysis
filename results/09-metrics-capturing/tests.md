# Task 09 — tests: what is measured and how

*2026-10-14 (revised 09:55 after the Micrometer requirement in task.md, see [changelog](../../plan/09-metrics-capturing/changelog.md)). Environment: [setup.md](setup.md). Step 1 = Java, agent mode. Status: contracts done for 40%; cost matrix to be re-run on the clean app.*

## 1. Questions

1. **Contract** (main question): which metrics do Micrometer and the OTel agent expose, and how do they map to semconv 1.44? Result: [contracts.md](contracts.md)
2. **Volumetrics**: how many series, bytes per scrape, samples per second; how do they grow with load?
3. **Cost** (secondary): what does metrics capturing cost the app (CPU, RAM, latency), split by part?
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

## 3. The sample app: three builds

Task 09 requires that Micrometer is removed from the sample app. The app has no Micrometer code, but `spring-boot-starter-actuator` brings `micrometer-core` and observation, and measures every request even if nothing is exposed.

| App | Content | Used for |
|---|---|---|
| **clean** | actuator starter and `management.*` property removed; no Micrometer jars | `base`, agent variants |
| **legacy** | the app of tasks 01–08 (actuator + Micrometer, nothing exposed) | `legacy`: what the earlier baselines contained |
| **Micrometer** | legacy + `micrometer-registry-prometheus`, `/actuator/prometheus` | `mm` (Micrometer mode), bridge |

Jar counts per build are reported next to the results (classpath size costs CPU in PetClinic, [01 tests.md §9.3](../01-java-agent/tests.md)).

## 4. Tests (numbering follows task.md, Tasks 1–4, revised 2026-10-14 10:23)

| Task | Test | Variants | Load | Est. time | State |
|---|---|---|---|---|---|
| **1** | **Contract table**: one row per metric, columns agent / Micrometer / eBPF, each with name, version, OTel contract version ([contracts.md](contracts.md) §0) | `otelm`, `mm`, `obi` (+ `mm+otelm`) | scrapes at 20 / 40 / 60%, plus errors (4xx / 5xx) | 1.5 h + install | agent and Micrometer columns measured; **eBPF column from documentation only** until Beyla / OBI is installed |
| **2** | **Positioning of eBPF vs agent / vmagent** in the industry (Datadog, Dynatrace, Grafana Labs, OTel), metrics first, then logs + traces; takeaways in [ebpf-positioning.md](ebpf-positioning.md) §6 | desk research | – | done | done; the test of the hybrid is `obi+otelm` below |
| 3 | Volumetrics: series, bytes per scrape, samples per second, growth with load | scrapes of the matrix runs that have a target | 20 / 40 / 60% | from matrix | – |
| 4 | Cost of all means of capturing: CPU, RAM, latency, split by part | §5 | 20 / 40 / 60%, 2 reps | ≈ 6.9 h | legacy series at 40% rep 1 done |
| – | Storage off vs on (decides the store of the matrix) | `otelm` with `null` and `full` | 40%, 2 reps | 0.4 h | `mm+otelm-full` rep 1 done |

## 5. Cost matrix (Task 4)

`run-matrix09.sh`, interleaved per level and repetition. 100% = 8,600 req/s (60% = 5,160 as in tasks 01 / 03). 240 s warmup + 360 s measure; one run takes about 10 min.

| Variant | App | Agent metrics | Agent traces | eBPF | Scrape | Levels | Answers |
|---|---|---|---|---|---|---|---|
| `base` | clean | – | – | – | – | 20 / 40 / 60 | reference |
| `mm` | Micrometer | – | – | – | Micrometer | 20 / 40 / 60 | Micrometer mode |
| `otelm` | clean | yes | – | – | agent | 20 / 40 / 60 | agent metrics mode |
| `obi` | clean | – | – | Beyla / OBI | eBPF | 20 / 40 / 60 | eBPF mode |
| `obi+otelm` | clean | yes | – | Beyla / OBI | both | 20 / 40 / 60 | **the hybrid the vendors recommend** (Task 2) |
| `legacy` | legacy | – | – | – | – | 40 | cost of the embedded Micrometer (`legacy` − `base`) |
| `tr` | clean | – | yes | – | – | 40 | traces alone (cross-check with task 01) |
| `tr+otelm` | clean | yes | yes | – | agent | 40 | traces + metrics |
| `mm+otelm` | Micrometer | yes | – | – | both | 40 | bridge, contract only |

5 variants × 3 levels × 2 reps = 30 runs, 4 variants × 40% × 2 reps = 8 runs, plus the storage check `otelm-full` 2 runs: **40 runs ≈ 6.9 h.**

### Corrections to the earlier proposals

| Earlier | Now | Why |
|---|---|---|
| (08:52) `base` on the app with Micrometer inside; 7 variants | `base` = clean app, old app = `legacy`; 6 variants | task.md: remove Micrometer |
| (09:55) matrix without eBPF | `obi` and `obi+otelm` added; `legacy`, `tr`, `tr+otelm`, `mm+otelm` only at 40% | Task 4 "all means"; keeps the total at ~7 h |
| (09:55) storage check at 40% | unchanged | – |

### State of the runs started at 08:52 (40%, rep 1, all on the legacy app)

| Run | Use |
|---|---|
| `base` | = `legacy` (valid) |
| `mm`, `mm+otelm`, `mm+otelm-full` | valid as they are (Micrometer app) |
| `otelm`, `tr`, `tr+otelm` | legacy series, extra data: agent cost on top of the embedded Micrometer; to be re-run on the clean app |

Not yet possible: `obi`, `obi+otelm` (Beyla / OBI not installed; downloading needs mirrored networking, which means `wsl --shutdown` and stops a running matrix).

## 6. Later steps (not in this one)

| Step | Content |
|---|---|
| Native mode (Java) | native image with OTel metrics through the SDK / starter, native Micrometer; same variants |
| Go | library vs eBPF: cost and contracts |
| eBPF vs vmagent | can eBPF replace vmagent, or show that vmagent is essential (new in task.md, 2026-10-14) |

## 7. Open points

| Point | Proposal |
|---|---|
| Run length | 240 + 360 s instead of 900 + 900 s, to fit 10 h |
| Reps | 2 per level (as before) |
| Running matrix | stop it after the current run, build the clean app, re-run the clean variants (building during a run would disturb it) |
