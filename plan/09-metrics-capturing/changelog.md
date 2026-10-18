# Task 09 — changelog of task.md

*Changes of [task.md](task.md) between git revisions (and the working copy), and what each means for the plan.*

| Date (GMT+4) | Revision | Change in task.md | Impact on the plan |
|---|---|---|---|
| 2026-10-13 23:12 | `8bc4f46` | Task created: Java survey step (sample app + VM stack, storage off like `/dev/null`, volumetrics); metrics vs semconv 1.44; performance split by parts, agent and native; Go library vs eBPF; contracts of agent vs eBPF | Interview and plan in [status.md](status.md) |
| 2026-10-14 09:38 | `3275cd9` | Typos fixed (`eBPU` → `eBPF`). **New bullet**: compare agent + vmagent against eBPF — can eBPF replace vmagent, or prove that vmagent is essential | Go / eBPF step only. Java step 1 unchanged. Added to the later steps in [tests.md](../../results/09-metrics-capturing/tests.md) §6 |
| 2026-10-14 10:12 | `3e625df` | The 09:46 bullet is committed: Micrometer in the sample app must be removed from the code base; agent, native and Micrometer modes can be compared | **Changes the proposed runs** (below) |
| 2026-10-14 10:23 | working copy (not committed) | Sections regrouped: "Task" folded into the context, "Tests and measurements" renamed **"Tasks"**, numbered 1–4. **Task 1**: contract table, one row per metric, columns agent (agent = native) / Micrometer / **eBPF**, each column with name, library / eBPF version, OTel contract version. **Task 2 (new)**: architecture positioning of eBPF vs vmagent / agent; the industry seems to recommend agent + eBPF together, "I need more proofs": compare Datadog, Dynatrace, Grafana Labs, OTel for metrics first, then logs + metrics + traces; takeaways go to `ebpf-positioning.md`. Task 3: volumetrics. Task 4: HW comparison of **all means** of capturing | Task 1: eBPF becomes a column of the contract table (needs Beyla / OBI installed). Task 2: done as [ebpf-positioning.md](../../results/09-metrics-capturing/ebpf-positioning.md) §6. Task 4: eBPF variants `obi`, `obi+otelm` added to the matrix |
| 2026-10-14 10:30 | `ae72c65` | The 10:23 working copy is committed (no further change) | none |
| 2026-10-15 00:10 | `1f4747e` | **New rule**: for all measurements Beyla does not inject its own Java agent, it acts only as an eBPF filter | Beyla runs with `OTEL_EBPF_JAVAAGENT_ENABLED=false`; stated in [results.md](../../results/09-metrics-capturing/results.md) and [setup.md](../../results/09-metrics-capturing/setup.md) |
| 2026-10-15 23:14 | `fe63149` | **New**: the scenario table (who captures metrics, who collects them, who captures traces), first version | Java 10-scenario and Go 15-scenario matrix; campaigns of 2026-10-15 (Java), Go campaign |
| 2026-10-15 23:18 | `1682028` | Note: if only eBPF is in a scenario, no agent is injected | Go `e-*` variants run the baseline binary, Java `OBI` variants a clean jar without the agent |
| 2026-10-15 23:32 | `228f848` | Scenario table rewritten and renumbered (scenarios 1 to 15, Java yes / no per row) | the numbering used by every table and figure of results.md since then |
| 2026-10-17 10:20 | `4a3b98c` | **New item 5**: dedicated HW and network comparison of the Collector in push and pull mode (Java, metrics only). **Rule**: in every scenario VMAgent and the Collector collect by **scraping**, the service never pushes. **Additional questions 1 to 4** (why the volume to the store differs between VMAgent and the Collector, CPU split agent / eBPF, highlight near-zero collector CPU, research eBPF roles and side effects) | all Collector scenarios rerun in scrape mode (session 2026-10-17), push-versus-pull test with counting proxies (results.md §2.4), diagnostic D1, [ebpf-positioning.md](../../results/09-metrics-capturing/ebpf-positioning.md) §9, near-zero values highlighted in the figures |
| 2026-10-17 14:46 | `7cea0df` | **New item 6** (small request rates: traces grow with the traffic, metrics are near-constant; compare the balance at 1, 10, 100 req/s). **New section "Summary"** with the first narratives | planned in [tests.md](../../results/09-metrics-capturing/tests.md) §9 |
| 2026-10-17 15:12 | `8949f81` | Narratives rewritten (six numbered narratives, wording fixed) | verified in [summary-metrics-and-traces.md](../../summary-metrics-and-traces.md) |
| 2026-10-17 15:54 | `187a372` | **New scenarios 16 to 18** (agent + eBPF both capturing the metrics, VMAgent; 16 Java and Go without traces, 17 Go with agent traces, 18 Go with eBPF traces). Summary: three-layer architecture (extractors, collectors, storage), based on the main diagrams, list of questions | E1 runs (2026-10-17, plan A, 18 runs: [results.md](../../results/09-metrics-capturing/results.md) §2.9, §3.5), architecture figure in the summary |
| 2026-10-17 22:46 | `84586d3` | Narrative 4 extended: eBPF doubles the CPU overhead when used for metrics together with the agent and gives little extra | confirmed on Java (+70 against 32 and 38 µs), more than doubled on Go (E1) |
| 2026-10-18 14:02 | `538b868` | **Item 6 extended**: (a) split the CPU of the metrics collection into two logical blocks, **recording the primary data** (listening to method calls) and **answering `/metrics`** for the scraper; (b) **collect data also at 0 rps** to see the cost of pure scraping. **Narrative 1 extended**: in 1 to 10k rps the agent's metrics cost almost the same as its traces | E2 (Java done, Go running) covers 1, 10, 100, 1000 req/s and does **not** have 0 rps or the split; proposed as E3 in [tests.md](../../results/09-metrics-capturing/tests.md) §8, NOT approved. Narrative 1 against the data: agent metrics-only cost 39% to 63% of traces-only at 1 to 1000 req/s (S4 / S2) and 58% (Java) / 48% (Go) at 40% load: same order, not "almost the same" |

## Impact of the Micrometer change (09:46, committed 10:12)

| Finding | Consequence |
|---|---|
| The sample app (`spring-petclinic`) has no Micrometer code, but `spring-boot-starter-actuator` (pom.xml, build.gradle) brings `micrometer-core`, observation and the actuator jars, and `management.endpoints.web.exposure.include=*` is set. The app measures every request even when nothing is exposed | The "clean" app has the actuator starter and the `management.*` property removed. Micrometer becomes a **separate mode** with the Prometheus registry added |
| Tasks 01–08 ran on the app with Micrometer inside; all their variants carried it | Their deltas stay valid; their absolute baselines include the Micrometer cost. Measured here as `legacy` − `base` (informational) |
| 09 `base`, `otelm`, `tr`, `tr+otelm` runs started on 2026-10-14 08:52 use that app | They are the **legacy series**, not a clean baseline (see [tests.md](../../results/09-metrics-capturing/tests.md) §4) |
| Classpath size costs CPU in PetClinic ([01 tests.md §9.3](../../results/01-java-agent/tests.md)); the clean app has fewer jars, the Micrometer mode more | Report jar counts per variant; part of the Micrometer / clean difference may be classpath, not metrics |

## Impact of the 10:23 change

| Task | What was done | Open |
|---|---|---|
| 1 contract table | [contracts.md](../../results/09-metrics-capturing/contracts.md) §0: 89 rows; agent (2.31.1, semconv 1.41.0) and Micrometer (1.17.0, no OTel contract) measured; eBPF column from the Beyla documentation, marked ◇ | install Beyla / OBI, scrape it, record its version and OTel contract; needs internet (mirrored networking) |
| 2 positioning | four vendors checked: **explicit hybrid only at Grafana and OpenTelemetry**; Datadog complementary (USM vs APM, no precedence rule found); Dynatrace uses eBPF for discovery and network only | none for desk research; the hybrid is tested by `obi+otelm` |
| 3 volumetrics | unchanged | – |
| 4 HW comparison | `obi`, `obi+otelm` added | blocked by the Beyla / OBI install |
