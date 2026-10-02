# Status — 03-java-native (baseline vs native OTel vs agent)

Last updated: 2026-10-02

**State (2026-10-02 09:15): docs approved by the user ("go ahead"); P1 native probe running (09:15–~09:45), final campaign chained after it if P1 is flat (~09:45–~16:05).**

## Goal (from task.md)
Compare three variants of Spring PetClinic (task 01 app, built from `../spring-petclinic`):
- `baseline`: the app as is, no tracing;
- `native`: tracing added to the source code with the same OTel Java library the agent uses;
- `agent`: the same jar as baseline, plus the OTel Java agent.

The native and agent traces must cover the same scope. Acceptance: ≥90% attribute-key similarity and ≥80% attribute-value similarity, proven by two compared trace snapshots in `setup.md`.

Results folder: `results/03-java-native/`.

## Decisions (user interview, 2026-10-02)
| Topic | Decision |
|---|---|
| Native library | **OTel Spring Boot starter** `io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter` **2.31.1** (same version as the agent). It brings the same SDK and the same instrumentation library modules the agent embeds. Gaps are filled with `@WithSpan` and manual spans. |
| Coverage alignment | **Native matches the agent.** The agent stays at its defaults, so task 01 results stay comparable. The spans the starter does not create (Spring Data repository, Hibernate session/transaction, …) are added in the native code. |
| Jars | All jars are **built locally from source**. `baseline` and `agent` run **the same jar**, which has no OTel classes. `native` is a separate jar. The OTel library is pulled **as binary jars from Maven Central**, not built from `../opentelemetry-java-instrumentation`. |
| Source changes | A **local git branch** in `../spring-petclinic` (`native-otel`). Baseline/agent are built from the original commit `500158f`. |
| Similarity metric | **Per span, then averaged.** The same request is sent to both modes, and spans are matched by tree position + kind + name. Keys: Jaccard(agent keys, native keys) ≥ 90%. Values: share of common keys with equal values ≥ 80%, excluding volatile values (ids, timestamps, durations, thread ids, peer ports). Every endpoint of the k6 mix must pass. |
| Attribute scope | **All attributes count: span attributes and resource attributes.** |
| Export config | **Mirror the agent:** OTLP http/protobuf to the same discard collector, BSP 65536/4096/200, metrics and logs exporters off, every request sampled. Agent and native differ only in how the library is injected. |
| Performance scope | **Same as task 01:** same rates (20/40/60% of task 01's calibrated max), 30-minute runs, 60% ×2. All three variants are re-run in one interleaved campaign. No JFR variant. |
| Environment | The saved Java distro `Ubuntu-24.04`; the .NET distro is shut down (task.md). |
| Process (2026-10-02, mid-task) | setup.md (with an explanation of the native instrumentation and code snippets) and tests.md must be ready **before** real measurements. Keep `raw/smoke/`. |

## Plan
| # | Item | Status |
|---|---|---|
| 0 | Interview | ✅ |
| 1 | Java distro restored (.NET distro terminated, mirrored for downloads → NAT, verified, affinity re-applied 09:05); base jar built from local repo (`/opt/perf/app03-base`, 93 libs, 0 OTel) | ✅ |
| 2 | Research: agent span inventory (5 instrumentations, 6.15 spans/req) vs starter coverage (server + JDBC); setup.md §0.1 diagram + §1 comparison | ✅ |
| 3 | Branch `native-otel` (4 commits): starter + `tracing` package (repository interceptor, EntityManager/Query proxy, commit span), thread details | ✅ |
| 4 | Trace comparison tool + capture; **accepted: keys 98.2–100%, values 94.7–96.3%, identical span trees**; snapshots in setup.md §2.3 | ✅ |
| 5 | Scripts made variant-aware (baseline/native/agent), Δ agent vs native, spans/request; smoke test passed | ✅ |
| 6 | setup.md (incl. §1.5 step-by-step with code) and tests.md | ✅ approved 2026-10-02 |
| 7 | P1: native burn-in/flatness probe at 60% (~31 min), `probe-then-final.sh` | 🔄 started 09:15 |
| 8 | Final campaign: baseline/native/agent at 60/40/20%, 60% ×2 (~6.3 h) | ⏳ chained after P1 |
| 9 | results.md | ⏳ |

## Findings so far
- **F1** The agent's 6.15 spans/request come from Tomcat (server span), Spring Data (repository spans), Hibernate (`Session.find`, `SELECT <entity>`, `Transaction.commit`) and JDBC. Controller/view spans are off by default in 2.31.1.
- **F2** The starter alone covers only the server and JDBC spans: 6–8% key similarity on `/owners/*`, rejected.
- **F3** Remaining differences after alignment: `telemetry.distro.name` (kept on purpose) and `db.user` (the starter's DataSource wrapper doesn't see the user). Instrumentation scope names differ but are not attributes.
- **F4** `Transaction.commit` appears only under `findById`: derived query methods are not transactional in Spring Data JPA (same in both variants).
- **F5** Smoke (30 s, not a result): the agent's startup was ~+50% vs baseline and native's was not slower; the agent has ~+2,200 more loaded classes than native.

## Timeline
- 2026-10-02 (times approximate) interview; ~08:45 distro switch, base build; 08:50 agent capture; 08:55–09:00 native code, accepted; 09:00 smoke; 09:08 campaign started, stopped (D1 wrong run dir, then D2 docs-first request); docs written.

## Environment state
- `Ubuntu-24.04` running in NAT mode with `wsl-keepalive`; `Ubuntu-24.04-dotnet` stopped. Affinity 0x55555555 applied 09:05 (lost on any `wsl --shutdown`). High performance power plan active.
- **E1** The WSL VM restarted at 09:06:05 (cause unknown, after the affinity had been applied at ~09:05): affinity lost and keep-alive gone. The aborted runs ran without affinity (unused anyway). Re-applied at 09:14; VM uptime checked before launching P1. Check `/proc/uptime` before every launch.
