# Status — 04-golang (baseline vs native OTel vs compile-time agent, Go)

Last updated: 2026-10-06

**State (2026-10-06): results.md extended (new §2 'The variants', new §10 diagnostics D1/D2 with the period rule on diag-60, sections renumbered, limitations/recommendations updated); root `summary.md` rewritten picture-first (6 cross-task charts from summary/charts.py, user feedback: less text, more pictures). Task ready for review.**

Progress: `wsl -d Ubuntu-24.04-go -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/04-golang/scripts/progress.sh`
Do **not** stop the hidden `wsl.exe -d Ubuntu-24.04-go -u root -- sleep infinity` process until the campaign is done: it keeps the VM (and the affinity) alive.

## Goal (from task.md)
Compare three variants of a Go microservice from `../../opentelemetry-demo`:
- `baseline`: the service without tracing;
- `native`: tracing added to the source code;
- `agent`: tracing injected at compile time, without source changes.

Results folder: `results/04-golang/` (setup.md ✅, tests.md ✅, results.md ⬜).

## Decisions (user interview and later, 2026-10-03)
| Topic | Decision |
|---|---|
| Service | **product-catalog** (gRPC server + Postgres). flagd and OpAMP removed in all variants. checkout rejected: needs 6 downstream services + Kafka. |
| Compile-time agent | **OpenTelemetry Go compile-time instrumentation** `otelc` v1.1.0. |
| Signals | **Traces only.** Metrics and logs exporters off in both traced variants. |
| Load | **k6 gRPC client directly** on the service: GetProduct 60%, ListProducts 30%, SearchProducts 10%; open model, constant arrival rate. |
| Coverage alignment | **Native matches the agent** (as task 03). Acceptance: ≥90% attribute-key and ≥80% attribute-value similarity per span, every request of the mix. |
| Database | **Postgres 18.6 in the same VM on its own vCPUs** (4–5). Its CPU is reported, not counted as app overhead. |
| Campaign | **Same as task 03**: calibrate, then 3 variants × 60/40/20% × 2 reps, 15 + 15 min, interleaved; gate before the final; analysis-period rule. |
| Environment | New distro **`Ubuntu-24.04-go`**, same host tuning (NAT, affinity 0x55555555, High performance, timesyncd masked); other distros shut down. |
| Source changes | Local branches `perf-baseline` and `perf-native` in `../../opentelemetry-demo`; agent built from `perf-baseline`. |
| Docs | setup.md and tests.md ready before measurements (done); PlantUML diagrams. |
| Q1 native log correlation | User: yes. **Superseded by finding F2**: the agent adds no trace ids in this service, so native doesn't either (both write identical log records). Reversible with one commit if the user prefers. |
| Similarity fallback | If otelgrpc/otelsql can't reach the thresholds: hand-written native code emitting the agent's spans. **Used for gRPC** (F1). |
| Autonomy (2026-10-03 13:50) | Work automatically while the user is away; if smoke, calibration and gate pass, the final campaign is chained automatically. |

## Plan
| # | Item | Status |
|---|---|---|
| 0 | Interview | ✅ 10-03 |
| 1 | Research of otelc v1.1.0 (R1–R8) | ✅ 10-03 |
| 2 | Distro `Ubuntu-24.04-go`: Go 1.27.1, Postgres 18.6, otelc v1.1.0, k6 v2.3.0, otelcol 0.162.0; modules prefetched; NAT | ✅ 10-03 |
| 3 | Branches: `perf-baseline` (c1b4a68, d599eae, 211b0fb) and `perf-native` (… 3b177d3); offline builds `02-build-variants.sh` | ✅ 10-03 |
| 4 | Trace equivalence: **100% keys / 100% values**, 2 spans per request, all 3 methods; setup.md written | ✅ 10-03 |
| 5 | Harness (run-one, run-matrix, campaign, calibrate, smoke, gate, runstats, progress) and analysis scripts adapted for Go (analyze, flatness, plots, timeline; tested on smoke) | ✅ 10-03 (pickwindow/stable-window: to verify on the final data) |
| 6 | tests.md; smoke ✅; calibration ✅ max **39,000 req/s** → levels **23,400 / 15,600 / 7,800** | ✅ 10-03 |
| 7 | Gate (no affinity) ✅ 14:46; gate with affinity ✅ 21:20; **final campaign 18 runs ✅ 10-03 21:20 → 10-04 06:22** | ✅ |
| 9 | Diagnostics (user request 10-04), results in results.md §10: D1 native-otelgrpc (branch perf-native-otelgrpc 6e576c3/230f12a, otelgrpc v0.70.0 defaults; traces 2 spans, 79.5% keys vs agent as expected), D2 agent repeat at 60%; tests.md §11; diag-60 ✅ 12:43–16:45; diag-low stopped by user 16:48 (no data) | ⏸ |
| 8 | Analysis-period rule (stable-window.sh: 20% r1 0–5, 40% r2 1–6, 60% r1 7–12), charts → images/, results.md §1–§12 incl. comparison with tasks 01–03 | ✅ 10-04 13:00 |

## Log
| When | What |
|---|---|
| 10-03 13:20 | Interview; plan.md → In Progress |
| 10-03 13:40 | Research done (R1–R8) |
| 10-03 13:46–13:55 | Distro created (mirrored), bootstrap `go`, switched to NAT, verify all OK, affinity set (user approved UAC) |
| 10-03 13:49–14:01 | Branches + builds; agent traces captured; otelgrpc rejected (F1); hand-written gRPC handler → 100%/100%; log correlation removed from native (F2) |
| 10-03 13:59 | **VM shut down when idle** (systemd keep-alive unit doesn't count) → affinity lost (tests.md D5); not noticed until 14:21 |
| 10-03 14:03–14:08 | Smoke 2,000 req/s ✅ (no affinity) |
| 10-03 14:09–14:20 | Calibration ✅ (no affinity): max 39,000 req/s |
| 10-03 14:20 | First gate start failed in seconds: k6 `preAllocatedVUs` > `maxVUs` (D6) → fixed |
| 10-03 14:22 | Hidden `wsl.exe … sleep infinity` session started (holds the VM); affinity waiter `chain-after-affinity.ps1` started |
| 10-03 14:22–14:46 | Gate check without affinity ✅ |
| 10-03 14:24 | First UAC prompt timed out (user away) → waiter changed to re-ask every ~3 min |
| 10-03 20:56 | User approved UAC: affinity 0x55555555 confirmed → gate → final started |
| 10-03 21:20 | Gate with affinity ✅ → final campaign started |
| 10-04 00:02 | Final: 5 runs done, run 6 (60% agent r2) in warmup; no failures |
| 10-04 06:22 | Final campaign complete (18 runs) |
| 10-04 12:35 | Analysis started (user request); whole-window outputs moved to raw/final/whole-window/ (reference) |
| 10-04 12:45 | stable-window.sh final: periods chosen (CPU CV 0.20–0.38%, all candidates RSS-OK) |
| 10-04 13:00 | results.md written; tests.md status/§6/§7 updated |
| 10-04 13:10 | User: run native-otelgrpc variant (D1) and repeat agent at 60% (D2) |
| 10-04 12:40 (VM clock) | native-otelgrpc built, traces captured (raw/traces/native-otelgrpc/); VM not restarted since affinity (vmmemWSL 13:59:33, affinity set 20:56) |
| 10-04 12:43 | diag.sh started: diag-60 → diag-low (14 runs, ~7 h) |
| 10-04 16:45 | diag-60 complete (8 runs, no failures); diag-low started |
| 10-04 16:50 | Interim analysis of diag-60 (whole window): see "Diagnostics" below |
| 10-06 | User: add variants explanation + diagnostics to results.md; write root summary.md (tasks 02–04) |
| 10-06 | User rejected the generated charts: summary.md and summary/ deleted; new summary.md in the style of task 03 results.md: key-numbers table + the tasks' own charts (06-overhead-vs-rate, 02-cpu, 03-memory, 07-memory-breakdown, 01-latency, 04-startup); sections CPU / RAM (absolute) / latency / startup with how and why |
| 10-06 | summary.md restructured (user: primary goal = agent vs native; must contain key findings + what/how measured): key findings, 4 native-vs-agent pair charts (p1–p4) + agent-minus-native, secondary baseline charts, test environment section with PlantUML |
| 10-06 | summary.md rewritten: 6 charts (summary/images/, generated by summary/charts.py from tasks 02–04 summary.json), short text |
| 10-06 | stable-window.sh diag-60: period r2 min 4–9 (CPU CV 0.27%); results.md §2 + §10 added; summary.md written |
| 10-04 16:48 | **Stopped by user request**: bench-campaign + all bench units; diag-low run 1 (40% baseline) incomplete, discarded |

## Results so far
**Gate with affinity (10-03 20:56–21:20), 23,400 req/s, 300 s warmup + 180 s measure:**

| Variant | App cores | CPU ms/req | p99 ms | RSS MB | Spans/req |
|---|---|---|---|---|---|
| baseline | 2.91 | 0.1246 | 3.87 | 37.0 | 0 |
| native | 3.22 | 0.1378 (+10.6%) | 5.68 | 44.3 | 2.000 |
| agent | 3.24 | 0.1386 (+11.2%) | 5.13 | 45.5 | 2.000 |

**Final campaign, finished runs (whole measure window, before the analysis-period rule), 23,400 req/s:**

| Run | App cores | CPU ms/req | p50 ms | p99 ms | RSS MB | Dropped | Flat |
|---|---|---|---|---|---|---|---|
| baseline r1 | 2.94 | 0.1259 | 0.56 | 3.11 | 35.7 | 0.13% | ✅ |
| native r1 | 3.27 | 0.1397 | 0.70 | 6.13 | 48.6 | 0.07% | ✅ |
| agent r1 | 3.26 | 0.1395 | 0.70 | 6.06 | 49.7 | 0.11% | ✅ |
| baseline r2 | 2.94 | 0.1258 | 0.56 | 3.06 | 35.0 | 0.07% | ✅ |
| native r2 | 3.27 | 0.1397 | 0.69 | 5.64 | 46.3 | 0.10% | ✅ |

First reading: native and agent cost the same CPU (+11% per request, within 0.2% of each other) and 11–14 MB more RSS than baseline. The host CPU clock varies ~10% within runs; the analysis-period rule is meant to handle that.

## Findings
Research of the compile-time agent (otelc v1.1.0):

| # | Finding | Consequence |
|---|---|---|
| R1 | otelc v1.1.0 (2026-08-24), stable since v1.0.0. `otelc go build` (toolexec). | Pinned; `matched.json` kept as proof of what was injected (`raw/traces/`). |
| R2 | Instrumentation selected from the dependency graph: grpc, database/sql, log/slog, log, net/http, runtime, SDK init. | gRPC + SQL spans covered. |
| R3 | The agent **modifies the Go runtime**: GLS fields in every goroutine, context copy in `runtime.newproc1`. | Per-goroutine cost native doesn't have. |
| R4 | Own hook implementations (gRPC `stats.Handler`, `database/sql` hooks), not contrib otelgrpc/otelsql. | Native and agent run **different instrumentation code**, only the SDK is shared (unlike task 03). |
| R5 | Agent spans: server (`rpc.system/service/method`, `rpc.grpc.status_code`, `client.*`), client `SELECT` (7 db/server attributes). | Native aligned to these. |
| R6 | Agent SDK: OTel Go v1.45.0, contrib v0.70.0, autoexport, BSP 1 s / 512, resource detectors, runtime metrics. | Native pinned to the same versions and setup. |
| R7 | Go 1.27.1 (demo Dockerfile). | All builds. |
| R8 | One slog record per request in the service. | Kept in baseline (stdout → /dev/null in runs). |

Implementation and measurement findings:

| # | Finding | Consequence |
|---|---|---|
| F1 | `otelgrpc` v0.70.0 uses the newer RPC conventions; keys 79.5% → rejected. | Native: hand-written gRPC stats handler (~60 lines); `otelsql` configured matches the DB span 100%. |
| F2 | The agent's slog hook adds **no** trace ids: GLS stays empty because the SDK GLS hooks apply only when the application imports the SDK. | Native without log correlation (identical log output). Agent still pays the hook call per record. |
| F3 | The agent hooks `net/http` client calls, including its own OTLP export requests. | Small per-batch cost, agent only. |
| F4 | `database/sql` keeps 2 idle connections by default → churn. | `DB_MAX_CONNS=64` in all variants. |
| F5 | Offline builds need `GOSUMDB=off`. | 02-build-variants.sh. |
| F6 | k6's gRPC client costs ~as much CPU per request as the app. | k6 on 7 vCPUs (7–13); app 0–3, Postgres 4–5, collector 6. |
| F7 | Go's CPU per request falls with load (0.51 ms at 2k, 0.126 at 22k, 0.081 at 39k req/s). | Overhead compared only at equal rates. |
| F8 | Throughput plateaus at ~39k req/s with the app at 3.17 of 4 cores: limit is the database side (Postgres ~1.75 of 2 vCPUs + 64-connection pool). | Levels are fractions of the system's capacity; gate checks headroom. |
| F9 | **WSL shuts the VM down when no wsl.exe session is active**, even with systemd units running → affinity lost. | Hidden `wsl.exe … sleep infinity` holds the VM; worth adding to the wsl-bench-env skill. |
| F10 | An unanswered UAC prompt closes after ~2 min. | `chain-after-affinity.ps1` re-asks until approved. |

## Final results (analysis periods)
| vs baseline | 7,800 req/s | 15,600 req/s | 23,400 req/s |
|---|---|---|---|
| CPU/req native / agent | +9.3% / +9.5% | +10.5% / +10.4% | +10.8% / +10.7% |
| CPU per span native / agent | 12.9 / 13.1 µs | 8.9 / 8.9 µs | 6.8 / 6.8 µs |
| GC share of extra CPU | 19–20% | 28–29% | 52–53% |
| RSS native / agent | +9.5 / +9.7 MB | +10.1 / +11.4 MB | +12.9 / +14.0 MB |
| p99 native / agent | +12% / +12% | +56% / +56% | +94% / +82% |

F11: single-run anomaly agent 60% r2 (heap 11 → 15 MB, p99 drifting 8.7 → 15.7 ms, all spans exported, no errors); not selected by the period rule; cause unknown (results.md §8).

## Diagnostics (interim, diag-60 whole measure window, 23,400 req/s)
| Run | CPU ms/req | p99 ms | RSS MB | live heap first → last 200 GCs, MB |
|---|---|---|---|---|
| baseline r1 / r2 | 0.1252 / 0.1257 | 3.05 / 3.15 | 35.9 / 35.6 | 6.2→6.4 / 6.1→6.7 |
| native r1 / r2 | 0.1393 / 0.1393 | 5.32 / 5.69 | 46.6 / 47.2 | 9.1→9.7 / 9.3→10.2 |
| agent r1 / r2 | 0.1394 / 0.1393 | 5.56 / 5.67 | 48.2 / 49.0 | 8.9→10.6 / 9.0→10.3 |
| native-otelgrpc r1 / r2 | 0.1389 / 0.1402 | 5.92 / **7.86** | 48.1 / **57.2** | 9.3→10.0 / **12.8→13.4** |

- D1: otelgrpc (defaults) vs hand-written handler: CPU −0.3% / +0.6% → same cost; p99/RSS within run-to-run spread except r2.
- D2: the agent's final-r2 anomaly (heap 11→15 MB, p99 drift) did not reappear in 2 new agent runs. A similar high-heap / high-p99 run occurred in native-otelgrpc r2 (heap high from the start of the measure window) → a state a traced Go process sometimes settles into at 60%, not specific to the agent. 2 of 11 traced runs at 60% so far.
- Agent vs native again identical (0.1394/0.1393 vs 0.1393/0.1393 ms/req); overhead vs baseline +11.1%.

## Open items
| # | Item |
|---|---|
| O1 | ~~Analysis~~ done 10-04 13:00. |
| O2 | Smoke and calibration ran without the affinity (D5). Gate and final run with it. Mention in results.md limitations. |
| O3 | Possible diagnostics (as task 03 D14–D17), only if the user wants: pprof profiles native vs agent, `agent-off` / `*-noexport` ablations. |
| O4 | Add the VM-hold fix (F9) to the wsl-bench-env skill. |
| O5 | Optional: repeat agent at 60% to check the F11 anomaly. |
| O6 | Stop the hidden `wsl.exe … sleep infinity` session and the waiter when the user no longer needs the VM. |
