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
