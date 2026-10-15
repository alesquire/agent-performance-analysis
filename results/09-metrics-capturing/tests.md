# Task 09 — tests: what is measured and how

*2026-10-14. Environment: [setup.md](setup.md). Results: [results.md](results.md). Step 1 = Java, agent mode. **Status: all phases of §6 done on 2026-10-14 (11:00–19:15), 0 failed runs.** Changes of task.md: [changelog](../../plan/09-metrics-capturing/changelog.md).*

> **Scope (task.md):** Beyla is an eBPF filter only, without a Java agent. The eBPF cost was measured in the 2026-10-15 campaign (39 runs: base, agent / eBPF / both × VMAgent / OTel Collector, plus collector scrape; 40% and 60% × 2 reps, 20% × 1): [results.md §2](results.md).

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
| **2** | **Positioning of eBPF vs agent / vmagent** in the industry (Datadog, Dynatrace, Grafana Labs, OTel), metrics first, then logs + traces; takeaways in [ebpf-positioning.md](ebpf-positioning.md) §5 | desk research | – | done | done; the test of the hybrid is `obi+otelm` below |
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
| `obi` | clean | – | – | Beyla | eBPF | 20 / 40 / 60 | eBPF mode |
| `obi+otelm` | clean | yes | – | Beyla | both | 20 / 40 / 60 | **the hybrid the vendors recommend** (Task 2) |
| `legacy` | legacy | – | – | – | – | 40 | cost of the embedded Micrometer |
| `tr` | clean | – | yes | – | – | 40 | traces alone (cross-check with task 01) |
| `tr+otelm` | clean | yes | yes | – | agent | 40 | traces + metrics |
| `mm+otelm` | Micrometer | yes | – | – | both | 40 | bridge, contract only |
| `mm+otelm-full` | Micrometer | yes | – | – | both, store = VM | 40 | storage on vs off (pairs with `mm+otelm`) |

### Already measured (2026-10-14 08:52–10:35, 40%, legacy or Micrometer app) and kept

| Run | Reps | Use |
|---|---|---|
| `legacy` (was `base`) | 2 | complete |
| `mm` | 2 | complete |
| `mm+otelm`, `mm+otelm-full` | 1 + 1 | storage pair, rep 2 needed |
| `otelm`, `tr`, `tr+otelm` on the legacy app | 1 each | extra data only, re-run on the clean app |

Beyla v3.36.0 is already on this host (`/opt/perf/beyla` in the `Ubuntu-24.04-ebpf` distro, task 06): it is copied, **no download and no networking change** are needed.

## 6. Plan for the remaining 10 hours (proposal, nothing started)

Budget: step 1 = 10 h of tests. Used: 1.7 h (08:52–10:35). Remaining: 8.3 h. Order = priority: contracts first, then cost by level.

| # | Phase | Content | Runs | Time |
|---|---|---|---|---|
| 0 | **Preparation** (no measurement) | copy Beyla from the ebpf distro; build the **clean** app (offline Maven, no actuator, check the jar list); `run-one09.sh`: `APP=clean\|legacy\|mm`, `OBI=0\|1` (Beyla on vCPU 14, Prometheus endpoint, its CPU sampled); `run-matrix09.sh` variants; error mix for k6 | 0 | 0.8 h |
| 1 | **Smoke** of the three new variants (`base`, `obi`, `obi+otelm`), 60 + 60 s | 3 short | 0.2 h |
| 2 | **Contract extras**: errors (4xx / 5xx) traffic, scrape of `otelm`, `mm`, `obi`, 60 + 120 s | 3 short | 0.4 h |
| 3 | **40% level**, 2 reps: `base`, `otelm`, `obi`, `obi+otelm`, `tr`, `tr+otelm` (6 × 2) + `mm+otelm` rep 2 + `mm+otelm-full` rep 2 | 14 | 2.4 h |
| 4 | **60% level**, 2 reps: `base`, `mm`, `otelm`, `obi`, `obi+otelm` | 10 | 1.7 h |
| 5 | **20% level**, 2 reps: same five | 10 | 1.7 h |
| – | Analysis between phases (contracts.md refresh, costs) runs while the next phase measures; **not on the VM's cores** | – | – |
| | **Total** | 34 + 6 short | **7.2 h** (+ 1.1 h buffer) |

After phase 3, contracts and the 40% costs are complete. If time is short, phase 5 drops to one rep (saves 0.85 h), then to nothing. Optional if time is left: `legacy` and `tr` at 60% (4 runs, 0.7 h), a third rep at 40% for the five main variants (0.85 h).

### Before any run (checks, not runs)

| Check | Why |
|---|---|
| `.wslconfig` is NAT, no VPN change | measurements are in NAT mode |
| stop the stale `watch progress-java.sh` (task 08, started 09:28) | it polls every 30 s during runs |
| Docker Desktop stays stopped | as in the earlier campaigns |
| app is cold-started per run | the scripts already do this |

### Corrections to the earlier proposals

| Earlier | Now | Why |
|---|---|---|
| (08:52) `base` on the app with Micrometer inside; 7 variants | `base` = clean app, old app = `legacy`; 6 variants | task.md: remove Micrometer |
| (09:55) no eBPF in the matrix | `obi`, `obi+otelm` added; `legacy`, `tr`, `tr+otelm`, `mm+otelm` only at 40% | Task 4 "all means" |
| (09:55) storage check on `otelm` | pair `mm+otelm` / `mm+otelm-full`, 2 reps (rep 1 exists) | saves 2 runs |
| (10:35) install Beyla / OBI via mirrored networking | copy Beyla v3.36.0 from the ebpf distro | no `wsl --shutdown`, no internet |

## 7. Later steps (not in this one)

| Step | Content |
|---|---|
| Native mode (Java) | native image with OTel metrics through the SDK / starter, native Micrometer; same variants |
| OBI v0.14 vs Beyla v3.36 | the newer OBI binary (needs a download) |
| Go | library vs eBPF: cost and contracts |
| eBPF vs vmagent | can eBPF replace vmagent, or show that vmagent is essential (task.md) |

## 8. Open points (for approval)

| Point | Proposal |
|---|---|
| Run length | 240 + 360 s instead of 900 + 900 s, to fit 10 h |
| Reps | 2 per level |
| Start | phase 0 needs approval (builds and copies in WSL, no measurement); every measurement phase needs its own approval |

## 9. Plan for the next 12 hours: traces + metrics (proposal, nothing started)

**Questions.** (1) What does eBPF tracing cost on the Java service, next to the agent's tracing? (2) What does adding metrics to traces cost, for the agent and for eBPF? (3) What does the hybrid (agent traces + eBPF metrics, one owner per signal) cost? (4) One OTel Collector for traces and metrics vs the Collector for traces plus VMAgent for metrics: HW of the sources, of the eBPF process and of the collectors, split and merged end to end.

**Setups** (clean Java app; traces always go to the Collector over OTLP; the Collector exports traces to the `nop` sink as in tasks 01–08 and metrics to the remote-write stub):

| # | Variant | Traces from | Metrics from | Path |
|---|---|---|---|---|
| 0 | `base` | – | – | – |
| 1 | `a-t` | agent | – | Collector |
| 2 | `e-t` | eBPF | – | Collector |
| 3 | `a-tm-c` | agent | agent | **one Collector** (OTLP push, both signals) |
| 4 | `a-tm-v` | agent | agent | Collector for traces, **VMAgent** scrapes metrics |
| 5 | `e-tm-c` | eBPF | eBPF | one Collector |
| 6 | `e-tm-v` | eBPF | eBPF | Collector for traces, VMAgent for metrics |
| 7 | `h-c` | agent | eBPF | one Collector |
| 8 | `h-v` | agent | eBPF | Collector for traces, VMAgent for metrics |

Variants 1 and 2 split the cost of the tracing from the cost of adding metrics (3 − 1, 5 − 2); 3 vs 4, 5 vs 6, 7 vs 8 answer question 4. The existing eBPF-metrics and agent-metrics numbers (section 2 of results.md) are the metrics-only reference.

**Measured per run** (as in the 2026-10-15 campaign): app CPU per request (user / kernel), CPU and memory of Beyla, of the Collector and of VMAgent (cgroups), app RSS, latency p50 / p90 / p99, remote-write bytes; new: **spans accepted per request** (Collector's `otelcol_receiver_accepted_spans`) to see whether eBPF produces comparable traces for Java. End-to-end = app + Beyla + Collector + VMAgent, split and merged.

**Matrix and time** (about 10.3 min per run, 240 + 360 s):

| Phase | Content | Runs | Hours (cumulative) |
|---|---|---|---|
| 0 | Prepare: Beyla traces config, Collector config with traces and metrics pipelines, `TRACES=agent\|ebpf\|none` and path switches in the run script, analysis for the new variants; smoke of the 9 variants (60 + 60 s) | 9 short | 1.2 |
| 1 | 40% level, repetitions 1–2 | 18 | 4.3 |
| 2 | 40% level, repetition 3 | 9 | 5.9 |
| 3 | 60% level, repetitions 1–2 | 18 | 9.0 |
| 4 | 20% level, repetition 1 (dropped first if the time runs short) | 9 | 10.5 |
| 5 | Analysis, charts, results.md section (written alongside the runs; last 1.5 h) | – | 12.0 |
| Stretch | Sources push OTLP straight into VictoriaMetrics, no collector, no VMAgent (agent and eBPF metrics, 40% × 2): can any collector be left out? | 4 | +0.7 (only if ahead) |

**Assumptions and risks**
- Traces and metrics of one source use the same protocol per path: path "Collector" = OTLP push for both signals; path "VMAgent" = Prometheus scrape for metrics, OTLP push for traces. The source-side cost of OTLP vs Prometheus (seen for the agent and Beyla in section 2) is part of the path comparison, as before.
- Beyla's traces for Java are described as weak (thread pools, virtual threads). The cost is measured whatever the quality; span counts per request are recorded to flag a service that is traced differently.
- Beyla's BPF map memory grows with tracing; reported as kernel memory next to its own memory.
- Time: the plan has no slack beyond phase 4 and the stretch; the order of phases is the order of priority.

**Needs approval:** phase 0 (changes in the scripts, builds in WSL; no measurement) and each measurement phase separately, as agreed before.
