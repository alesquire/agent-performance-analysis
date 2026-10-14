# Task 09 — changelog of task.md

*Changes of [task.md](task.md) between git revisions (and the working copy), and what each means for the plan.*

| Date (GMT+4) | Revision | Change in task.md | Impact on the plan |
|---|---|---|---|
| 2026-10-13 23:12 | `8bc4f46` | Task created: Java survey step (sample app + VM stack, storage off like `/dev/null`, volumetrics); metrics vs semconv 1.44; performance split by parts, agent and native; Go library vs eBPF; contracts of agent vs eBPF | Interview and plan in [status.md](status.md) |
| 2026-10-14 09:38 | `3275cd9` | Typos fixed (`eBPU` → `eBPF`). **New bullet**: compare agent + vmagent against eBPF — can eBPF replace vmagent, or prove that vmagent is essential | Go / eBPF step only. Java step 1 unchanged. Added to the later steps in [tests.md](../../results/09-metrics-capturing/tests.md) §6 |
| 2026-10-14 09:46 | working copy (not committed) | **New bullet**: Micrometer already embedded in the sample app **must be removed from the code base**; agent, native and Micrometer modes can still be compared | **Changes the proposed runs** (below) |

## Impact of the 09:46 change

| Finding | Consequence |
|---|---|
| The sample app (`spring-petclinic`) has no Micrometer code, but `spring-boot-starter-actuator` (pom.xml, build.gradle) brings `micrometer-core`, observation and the actuator jars, and `management.endpoints.web.exposure.include=*` is set. The app measures every request even when nothing is exposed | The "clean" app has the actuator starter and the `management.*` property removed. Micrometer becomes a **separate mode** with the Prometheus registry added |
| Tasks 01–08 ran on the app with Micrometer inside; all their variants carried it | Their deltas stay valid; their absolute baselines include the Micrometer cost. Measured here as `legacy` − `base` (informational) |
| 09 `base`, `otelm`, `tr`, `tr+otelm` runs started on 2026-10-14 08:52 use that app | They are the **legacy series**, not a clean baseline (see [tests.md](../../results/09-metrics-capturing/tests.md) §4) |
| Classpath size costs CPU in PetClinic ([01 tests.md §9.3](../../results/01-java-agent/tests.md)); the clean app has fewer jars, the Micrometer mode more | Report jar counts per variant; part of the Micrometer / clean difference may be classpath, not metrics |
