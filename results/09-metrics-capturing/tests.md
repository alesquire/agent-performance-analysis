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

## 4. Tests

| # | Test | Variants | Load | Est. time |
|---|---|---|---|---|
| T1 | Storage off vs on | `otelm` with `null` and `full`, 2 reps | 40% | 0.4 h |
| T2 | **Contract survey** (main): scrape, inventory, semconv 1.44 (name, unit, type, attributes, values), Micrometer vs agent vs bridge; extra scrapes under errors (4xx / 5xx) and at 20 / 60% | `mm`, `otelm`, `mm+otelm` | 20 / 40 / 60% | from T3 runs + 0.5 h |
| T3 | Cost matrix | §5 | 20 / 40 / 60%, 2 reps | ≈ 6.4 h |
| T4 | Volumetrics: series and bytes vs request rate | scrapes of the T3 runs with a scrape target | 20 / 40 / 60% | from T3 |
| T5 | Cost split by part: collection (agent / registry), aggregation, scrape serving, vmagent + VM | differences of T3 variants + per-thread CPU on 60% runs | 60% | 0.5 h |

T1 decides the store for T3: if the app-side cost is the same (within noise), T3 runs with the stub (`null`), as for traces.

## 5. Cost matrix (T3)

`run-matrix09.sh`, interleaved per level and repetition. 100% = 8,600 req/s (60% = 5,160 as in tasks 01 / 03). 240 s warmup + 360 s measure; one run takes about 10 min.

| Variant | App | Agent metrics | Agent traces | Scrape | Answers |
|---|---|---|---|---|---|
| `base` | clean | – | – | – | reference |
| `legacy` | legacy | – | – | – | cost of the embedded Micrometer (`legacy` − `base`); baseline of tasks 01–08 |
| `mm` | Micrometer | – | – | Micrometer | Micrometer mode |
| `otelm` | clean | yes | – | agent | agent metrics mode |
| `tr` | clean | – | yes | – | traces alone (cross-check with task 01) |
| `tr+otelm` | clean | yes | yes | agent | traces + metrics |

6 variants × 3 levels × 2 reps = 36 runs. Extra: `mm+otelm` (bridge, contract only) at 40%, 2 reps; T1 (`otelm-full`) at 40%, 2 reps. **40 runs ≈ 6.8 h.** `tr+mm+otelm` is dropped (no real mode, adds no contract).

### Corrections to the earlier proposal (2026-10-14 08:52)

| Earlier | Now | Why |
|---|---|---|
| `base` ran on the app with Micrometer inside | `base` = clean app; the old one is `legacy` | task.md: remove Micrometer |
| `otelm`, `tr`, `tr+otelm` on that app | on the clean app | same |
| 7 variants incl. `tr+mm+otelm` | 6 variants + `mm+otelm` contract run | cost, no extra information |
| T1 on `mm+otelm`, 60% | T1 on `otelm`, 40% | `otelm` is the real mode |
| Contract = a part of the work | contract = main result; performance secondary | user, 2026-10-14 |

### State of the runs started at 08:52 (40%, rep 1, all on the legacy app)

| Run | Use |
|---|---|
| `base` | = `legacy` (valid) |
| `mm`, `mm+otelm` | valid as they are (Micrometer app) |
| `otelm`, `tr`, `tr+otelm` | legacy series, kept as extra data: agent cost on top of the embedded Micrometer; must be re-run on the clean app |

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
