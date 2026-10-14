# Task 09 — changelog of task.md

*Changes of [task.md](task.md) between git revisions (and the working copy), and what each means for the plan.*

| Date (GMT+4) | Revision | Change in task.md | Impact on the plan |
|---|---|---|---|
| 2026-10-13 23:12 | `8bc4f46` | Task created: Java survey step (sample app + VM stack, storage off like `/dev/null`, volumetrics); metrics vs semconv 1.44; performance split by parts, agent and native; Go library vs eBPF; contracts of agent vs eBPF | Interview and plan in [status.md](status.md) |
| 2026-10-14 09:38 | `3275cd9` | Typos fixed (`eBPU` → `eBPF`). **New bullet**: compare agent + vmagent against eBPF — can eBPF replace vmagent, or prove that vmagent is essential | Go / eBPF step only. Java step 1 unchanged. Added to the later steps in [tests.md](../../results/09-metrics-capturing/tests.md) §6 |
| 2026-10-14 10:12 | `3e625df` | The 09:46 bullet is committed: Micrometer in the sample app must be removed from the code base; agent, native and Micrometer modes can be compared | **Changes the proposed runs** (below) |
| 2026-10-14 10:23 | working copy (not committed) | Sections regrouped: "Task" folded into the context, "Tests and measurements" renamed **"Tasks"**, numbered 1–4. **Task 1**: contract table, one row per metric, columns agent (agent = native) / Micrometer / **eBPF**, each column with name, library / eBPF version, OTel contract version. **Task 2 (new)**: architecture positioning of eBPF vs vmagent / agent; the industry seems to recommend agent + eBPF together, "I need more proofs": compare Datadog, Dynatrace, Grafana Labs, OTel for metrics first, then logs + metrics + traces; takeaways go to `ebpf-positioning.md`. Task 3: volumetrics. Task 4: HW comparison of **all means** of capturing | Task 1: eBPF becomes a column of the contract table (needs Beyla / OBI installed). Task 2: done as [ebpf-positioning.md](../../results/09-metrics-capturing/ebpf-positioning.md) §6. Task 4: eBPF variants `obi`, `obi+otelm` added to the matrix |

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
