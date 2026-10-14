# Task 09: metrics capturing - status

State (2026-10-13): interview done, plan drafted, waiting for approval. Nothing installed yet.

## Interview results (2026-10-13)
| Topic | Decision |
|---|---|
| Sources (step 1) | OTel Java agent metrics (JVM, HTTP, DB) + Micrometer / Spring Actuator; Go library vs eBPF later |
| Variants | Micrometer only, OTel agent only, both (agent bridges Micrometer) - compared |
| Pipeline | Agent Prometheus exporter (pull) -> vmagent scrape -> remote write -> vminsert -> vmstorage <- vmselect |
| Storage off switch | vmagent keeps scraping, remote write goes to a null target (stub, 204), as /dev/null for traces |
| Volumetrics | series count and cardinality; bytes per scrape and per second; growth with load |
| Scrape interval | 30 s |
| Semconv | inventory + table per metric: name, unit, type, attributes vs semconv 1.44 (stable / experimental / missing / extra) |
| Performance | same matrix as traces: 20/40/60 % of capacity, 2 repetitions |
| Signals | metrics alone first, then traces + metrics |
| Mode | agent mode first; native next |
| Go | later step, after the Java survey |
| Time | step 1: 10 h of tests; next step: 12 h |

## Draft plan (step 1, Java agent mode)
| # | Item | Status |
|---|---|---|
| 1 | Env verify (Java distro, affinity), install VictoriaMetrics cluster binaries + vmagent | todo |
| 2 | Null remote-write stub; check "storage off" vs full VM gives same service-side cost | todo |
| 3 | Add Actuator/Micrometer Prometheus endpoint to the PetClinic variant; OTel metrics flags (Prometheus exporter) | todo |
| 4 | Contract survey: scrape every variant, inventory vs semconv 1.44 (setup.md / results.md tables) | todo |
| 5 | Volumetrics: series, bytes per scrape, samples/s, growth with request rate | todo |
| 6 | Cost matrix 20/40/60 %, 2 reps: baseline, Micrometer, OTel metrics, both; then + traces; split the cost by profile (collection, aggregation, export/scrape handling) | todo |
| 7 | Analysis, results.md, summary.md, artifact update | todo |

Time split: roughly 1 h set-up, 1 h contract/volumetrics, 8 h runs.

## Log
- 2026-10-13: task started, interview done, plan.md set to In Progress.
- 2026-10-13: user said "continue" -> plan treated as approved. Step 1 started. Downloads need mirrored networking (`wsl --shutdown`, stops Docker Desktop and the idle `Ubuntu-24.04-go`); user OK'd.
- 2026-10-13 23:2x: .wslconfig -> mirrored (backup `.wslconfig.bak-task09`; must restore NAT before measuring). VictoriaMetrics cluster v1.154.0 + vmagent in `/opt/perf/vm`. No admin ops needed so far. Built PetClinic copy with micrometer-registry-prometheus (`/opt/perf/src09` -> `/opt/perf/app09`; Actuator already in pom).
- 2026-10-13: `.wslconfig` restored to NAT, WSL shut down. Items 1 (install) and 3 (app build) done; the agent has a built-in Prometheus exporter (`otel.metrics.exporter=prometheus`, :9464). Next: stack scripts (item 2) - needs a design for `run-one09.sh`.
- 2026-10-14: after the power outage: checked the state. No measurement run existed; only `smoke-all` (2026-10-13 23:25, all sources, STORE=full) finished cleanly: 39,300/39,300 requests OK, 8 scrapes OK, 16 remote writes, 0 errors, 528 series. Scripts `run-one09.sh`, `run-matrix09.sh`, `null-write.py`, `bench09.env` exist. Written `results/09-metrics-capturing/setup.md` and `tests.md` (matrix proposal 7 variants x 3 levels x 2 reps, 240+360 s, ~7.7 h; waiting for approval). Smoke data still only in WSL `/opt/perf/runs09/smoke-all`.
- 2026-10-14 08:52: user: start the 40% matrix + prepare `contracts.md`. Started `run-matrix09.sh 8600 240 360 /opt/perf/runs09/matrix40 40` (7 variants x 2 reps + 2 extra `mm+otelm-full` runs for the null-vs-full check, STORE=null otherwise); 16 runs x ~11 min, expected end ~11:50. Output stays in WSL until done. Contracts tooling written: `scripts/inventory09.py` (scrape parser), `scripts/semconv144.py` (semconv 1.44 reference from GitHub docs: jvm, http, db, process, system), `scripts/contracts09.py` (generates contracts.md from the mm / otelm / mm+otelm scrapes). Prototype on smoke data works; real contracts.md after the `mm+otelm` run (~09:37).
- 2026-10-14 09:40: `results/09-metrics-capturing/contracts.md` generated from the 40% r1 scrapes (copied to `raw/contracts/`). Agent alone: 21 names / 195 series / 53 KB, all 13 semconv names stable; Micrometer 76 / 144 / 20 KB; bridge 93 / 366 / 92 KB. Matrix still running.
- 2026-10-14 09:41: contracts.md extended (user: contracts are the primary task, performance secondary): metric-by-metric map Agent vs Micrometer vs semconv, label/value comparison, same-run value agreement, histogram buckets, bridge transformations, identity/label overhead. New scripts: contracts_deep09.py, scrapeval09.py. Finding: agent HTTP time +6.5% vs Micrometer; bridge turns summaries into +Inf-only histograms; agent semconv buckets put 99.99% of requests in the first bucket.
- 2026-10-14 09:55: re-read task.md / rules.md. rules.md requires `changelog.md` -> written (3 entries). New in task.md (uncommitted, 09:46): Micrometer must be removed from the sample app; agent / native / Micrometer modes comparable. Finding: the app has no Micrometer code but the actuator starter brings micrometer-core (so tasks 01-08 baselines carried it). Proposed runs corrected in tests.md: clean app as base, `legacy` variant, `mm` = Micrometer mode, `tr+mm+otelm` dropped, T1 on `otelm`; 40 runs ~6.8 h. The matrix running since 08:52 (legacy app) is NOT yet stopped - waiting for user: building the clean app would disturb a run.
- 2026-10-14 09:57: user: eBPF is useless for traces in Java but may serve metrics -> desk research on industry positioning (Beyla / OBI) written to results/09-metrics-capturing/ebpf-positioning.md. Conclusion: eBPF = zero-code RED / process / DB / network baseline, not JVM internals; fills agent gaps (db.client.operation.duration, process.*). Proposal: add OBI/Beyla for Java as a third contract source (decision pending).
- 2026-10-14 10:03: setup.md §5 added: Beyla/OBI role in the metrics-capturing domain (explanation + PlantUML, source images/beyla-role.puml; no PNG: no renderer offline).
- 2026-10-14 10:26: task.md updated (10:23, 'Tasks' 1-4). Task 2 done: ebpf-positioning.md §6 (Grafana, OTel explicit hybrid; Datadog complementary; Dynatrace eBPF only discovery/network). Task 1: contracts.md §0 contract table (agent + Micrometer measured, eBPF column documented, marked). tests.md §4-5 rewritten (obi, obi+otelm variants, 40 runs ~6.9 h). changelog.md updated. Blocked: Beyla/OBI install needs internet = mirrored networking = wsl --shutdown, which kills the running matrix; awaiting user.
- 2026-10-14 10:36: USER ORDER: terminate current run. Killed run-matrix09.sh and the running otelm-r2 (started 10:34, incomplete, discarded). Completed in /opt/perf/runs09/matrix40: base r1 r2, mm r1 r2, otelm r1, mm+otelm r1, tr r1, tr+otelm r1, mm+otelm-full r1. Nothing else running. No new runs without user approval.
- 2026-10-14 10:39: focus Tasks 1+2 (no runs). CORRECTION: OBI v0.10-0.14 exports JVM runtime metrics (jvm.memory.used/committed/limit/used_after_last_gc; class/thread/CPU since v0.13) -> earlier 'eBPF has no jvm.*' was wrong; fixed in ebpf-positioning.md, setup.md, beyla-role.puml. contracts.md §0: eBPF column now OBI v0.14.0 / Beyla 3.38.0 docs (not measured), OBI own telemetry schema 0.14.0. ebpf-positioning.md §6: added vendor camps (Grafana/Splunk/Coralogix/Odigos ship OBI; Datadog/Dynatrace own eBPF, no OBI support documented) and Datadog USM details.
- 2026-10-14 10:40: ebpf-positioning.md §7: 5 PlantUML pictures (common pattern, Grafana, OTel, Datadog, Dynatrace) in images/arch-*.puml; not rendered (no offline renderer), syntax unchecked.
- 2026-10-14 10:44: user: PlantUML must be embedded in the text, external .puml files are rudimentary -> removed images/*.puml and links; diagrams exist only as plantuml blocks in setup.md (1) and ebpf-positioning.md (5).
