# Status — 06-golang-ebpf (baseline vs otelc agent vs Beyla transparent vs Beyla eBPF, Go)

Last updated: 2026-10-06

**State (2026-10-07 07:30): campaign complete (17 runs, 23:54 → 07:23, nothing skipped), analysis + 16 charts in images/, results.md written. Task ready for review.**

## Goal (from task.md)
Same Go service as task 04 (product-catalog, gRPC + PostgreSQL). Variants:
- `baseline`: as task 04 (repeat, reduced scope if it matches);
- `agent`: otelc compile-time agent as task 04 (repeat, reduced scope if it matches);
- `transparent`: Beyla installed and attached, captures but writes no telemetry (overhead of the eBPF probes);
- `eBPF`: Beyla produces the same traces as the agent (≥ 90% keys, ≥ 80% values).
HW overhead of the service **and of Beyla itself**, idle and under load. Dedicated WSL VM.
Results folder: `results/06-golang-ebpf/` (setup.md ✅, tests.md ✅, results.md ✅).

## Pre-interview checks (2026-10-06)
| # | Finding |
|---|---|
| P1 | WSL2 kernel 6.6.87.2: `CONFIG_DEBUG_INFO_BTF=y` (`/sys/kernel/btf/vmlinux` present), BPF syscall/JIT, uprobes, kprobes, cgroup BPF, tracefs/debugfs mounted → Beyla's requirements met |
| P2 | Beyla is built on OpenTelemetry eBPF Instrumentation (OBI, `grafana/opentelemetry-ebpf-instrumentation` as submodule) |

## Decisions (user interview)
| Topic | Decision |
|---|---|
| Transparent mode | **Beyla running with the same discovery and probes as eBPF mode, sampler off** (`always_off`): probes fire, events read by Beyla, every trace dropped, nothing exported |
| Similarity fallback | **Configure Beyla as far as its config allows; if still below 90/80, measure anyway and document the exact gap** |
| Load levels (final, 23:45) | **baseline + agent at 23,400 req/s (repeat of task 04); Beyla levels 15,600 / 11,700 / 7,800 req/s** (40/30/20% of 39,000), after gate 1 failed (F12) |
| Load levels | **Re-calibrate the baseline in the new VM, same rule**; if close to task 04's 39,000 req/s, keep 23,400 / 15,600 / 7,800 req/s. Calibration: baseline 38,600 (task 04 39,240) → **task 04 levels kept**; eBPF max 27,040 (70%) → **user (10-06 23:10): keep task 04 levels, relax the gate for transparent / ebpf** (no app-headroom, no p99 ≤ 3× baseline; delivered + stable p99 instead) |
| Baseline / agent repeat | **60% level only** (1 rep each, full length); transparent and eBPF full scale (3 levels × 2 reps). **Revised (user 10-06 23:10): baseline at all levels, 1 rep** (same-VM reference); agent 60% only. Final = 16 runs (PLAN in final.sh) |
| Beyla placement | **vCPU 14, own systemd unit / cgroup** (CPU, RSS measured like the app); samplers/OS on vCPU 15; rest as task 04 (app 0–3, PG 4–5, collector 6, k6 7–13). Kernel-probe time runs in the app's threads (counted as app CPU) |
| Idle | **No load, 15 min**: app + PG + collector (+ Beyla) started, no requests; CPU / RAM of app and Beyla; transparent and eBPF (baseline / agent for reference), 2 reps |
| Beyla distribution | **Grafana Beyla release binary, latest**, root systemd unit, config file, OTLP to the local collector |
| Environment | **Same as task 04**: new distro `Ubuntu-24.04-ebpf`, same host tuning, PostgreSQL 18.6, k6 gRPC mix, traces only, 15 + 15 min interleaved runs, analysis-period rule, gate then final auto-chained |

## Research (2026-10-06)
| # | Finding | Consequence |
|---|---|---|
| R1 | Beyla releases: **v3.36.0 latest stable (2026-09-16)**; v3.37.0 / v3.38.0 pre-releases. Asset `beyla-linux-amd64-v3.36.0.tar.gz`. Built on OpenTelemetry eBPF Instrumentation (OBI) | Use **v3.36.0** ("latest" = latest stable) |
| R2 | Requirements: kernel ≥ 5.8 with BTF; Go context propagation via headers needs ≥ 5.17 and `bpf_probe_write_user` (no kernel lockdown). WSL 6.6 has BTF (P1) | Run as root systemd unit; verify lockdown / probe_write_user in WSL |
| R3 | Discovery: `discovery.instrument: [{exe_path: …, open_ports: …}]`; service name from the executable unless set | Select `pc-*` binary on port 3550; set the service name `product-catalog` like the agent |
| R4 | Traces: `otel_traces_export.endpoint/protocol` (http/protobuf to the local collector), `instrumentations` list (default all except dns/genai/gpu; here `grpc`, `sql`) | Same collector and protocol as the agent; limit to grpc + sql |
| R5 | Sampler: `otel_traces_export.sampler.name` = `always_on` / `always_off` / ratio / parentbased_* (default parentbased_always_on) | **transparent = `always_off`**. Docs don't say where sampling happens: verify that probes still fire and events are still read (Beyla internal metrics, BPF program stats) |
| R6 | Beyla's gRPC server span: `rpc.method`, `rpc.system`, `rpc.grpc.status_code` (+ server/client address); SQL client span: `db.operation.name`, `server.address/port`; **`db.query.text` and `db.collection.name` hidden by default** (configurable) | Agent's spans (task 04 snapshot): server `client.address/port, rpc.grpc.status_code, rpc.method, rpc.service, rpc.system`; DB `db.namespace, db.operation.name, db.query.text, db.system.name, network.transport, server.address/port`; 12 resource attributes. Enable query text; compare empirically; resource attributes will differ |
| R7 | Go context propagation is library-level (uprobes, goroutine tracking). Parent-child of the Go `database/sql` span under the gRPC server span is not documented | Verify in the trace capture (must be 2 spans in one trace, like the agent) |
| R8 | Beyla needs symbols in the binary: task 04 builds use `go build -trimpath` without `-s -w` (symbols kept) | Same build scripts as task 04 |
| R9 | Measurement means: Beyla process CPU/RSS via its own cgroup (vCPU 14); probe time inside the app's threads (app cgroup); **eBPF program run time via `kernel.bpf_stats_enabled=1` + `bpftool prog show` (`run_time_ns`, `run_cnt`)**; Beyla internal metrics (Prometheus endpoint) for events / exported spans | Add bpftool (static release binary) + BPF stats + Beyla internal metrics to the sampler |

## Findings
| # | Finding |
|---|---|
| F1 | Beyla v3.36.0 runs in WSL2 as a root unit; attaches to `pc-baseline` in ~2.4 s ("instrumenting process … type=go"). bpffs not mounted by WSL → mounted by the harness (else a warning, process-internal maps). Cloud metadata detectors (Azure/EC2) time out at start (warning only) |
| F2 | **Trace tree identical**: SERVER gRPC span with one CLIENT SQL child in the same trace (Beyla's Go goroutine tracking links them), 2 spans per request like the agent; ~2.0 spans/request under load |
| F3 | **Span names differ**: Beyla `/oteldemo.ProductCatalogService/<M>` (leading slash) and `SELECT catalog.products` (db.query.summary) vs agent `oteldemo.ProductCatalogService/<M>`, `SELECT` → tracetool matches by tree position + kind (MATCH=kind), request key without leading '/' |
| F4 | **Similarity (agreed metric) by Beyla config stage**: A as installed keys 19–20% / values 66–73%; B + `attributes.select.traces.include: [db.query.text]` 22% / 68–74%; C + static process/OS resource attributes via `OTEL_RESOURCE_ATTRIBUTES` (systemd EnvironmentFile; Beyla does not percent-decode %20) **49% / 91%** (values target met, keys not) |
| F5 | Remaining key gap (not configurable): RPC semconv generation (`rpc.system.name`, `rpc.response.status_code`, full-path `rpc.method` vs `rpc.system`, `rpc.grpc.status_code`, `rpc.service` + short `rpc.method`); Beyla's own resource identity (8 keys: telemetry.sdk.*, telemetry.distro.*, host.id, service.instance.id, otel.scope.name); information Beyla can't see from outside: `process.pid`, `client.port` (only sometimes as network.peer.port), `db.namespace`, `network.transport`. Mapped analysis (renames applied, identity left out): keys 76–80%, values 92–100% |
| F6 | Beyla DB span `server.port=0` on GetProduct / SearchProducts (5432 on ListProducts): value differs |
| F7 | **Transparent mode verified**: same 17–19 BPF programs fire, Beyla reads the events (flush counters), 0 spans exported (collector 0, beyla_otel_trace_exports_total 0). Beyla exports traces ~15 s after creation (batch timeout; agent 1 s) → harness waits 17 s before reading the collector |
| F8 | eBPF cost (harness check, 2,000 req/s, BPF stats on): **77.5 BPF program runs per request, 37.9 µs/request program time** (0.076 cores), top: `runtime.casgstatus` 45 runs/req (goroutine state tracking) 11 µs, `netFdWrite` 6 µs, `netFdRead` 4 µs; uprobe trap cost comes on top (not in BPF stats; visible as app CPU). Beyla process 0.025–0.033 cores at 2,000 req/s, RSS 100–130 MB; idle 0.002 cores, 131 MB |
| F10 | **Smoke 2,000 req/s** (30 + 60 s, affinity on): CPU/req baseline 0.543, agent 0.582 (+7.3%), transparent 0.660 (+21.5%), ebpf 0.659 ms (+21.3%) app; Beyla process 0.012 / 0.017 ms/req → total +23.8% / +24.4%; p50 0.55 / 0.58 / 0.63 / 0.63 ms; app system-time share 69% / 66% / 75% / 74%; RSS app 21 / 30 / 21 / 21 MB, Beyla 102 / 107 MB; 2.000 spans/req agent and ebpf, 0 transparent; no failures |
| F11 | **Calibration**: baseline max 38,600 req/s (app 3.13 cores, DB-side plateau as task 04); **eBPF max 27,040 req/s = 70%** (app 3.8–3.9 cores: probe overhead limits throughput). 23,400 req/s = 87% of eBPF's capacity |
| F12 | **Gate 1 at 23,400 req/s failed**: transparent / ebpf saturate (app 3.87 cores, CPU/req 0.173 / 0.169 ms = +39% / +36%, Beyla 0.28 / 0.37 cores, p50 23 ms, p99 124–134 ms, 2.4–4.5% dropped). Baseline 0.1248 / agent 0.1382 ms/req = task 04 within 0.3% |
| F9 | Span timing (single cold requests): Beyla server 1.3–1.7 ms vs agent 0.7–0.9 ms; Beyla's server span starts at HTTP/2 header parsing, DB span starts +0.14–0.22 ms (agent +0.04) |

## Plan
| # | Item | Status |
|---|---|---|
| 0 | Interview | ✅ 10-06 |
| 1 | ✅ Research: Beyla version, config (discovery, sampler, attributes, OTLP), Go gRPC server + database/sql (lib/pq) probes, span names/attributes vs otelc, context propagation, BPF permissions in WSL | ✅ 10-06 |
| 2 | Distro `Ubuntu-24.04-ebpf` (bootstrap profile `ebpf`): Go 1.27.1, PG 18.6, otelc v1.1.0, k6, otelcol 0.162.0, Beyla v3.36.0, bpftool v7.7.0; builds pc-baseline 211b0fb (19,640,396 B) / pc-agent (29,048,991 B) = task 04; NAT, verify OK | ✅ 10-06 |
| 3 | Beyla deployment (bench-beyla unit, vCPU 14, beyla-config.sh / beyla-env.sh, stage C), harness (run-one: Beyla attach, IDLE=1, BPF_STATS=1; sampler: Beyla cgroup; runstats: Beyla cores/RSS); harness check ✅ | ✅ 10-06 |
| 4 | Trace equivalence: stages A/B/C, mapping analysis, timing (raw/traces); target not reached (F4/F5); setup.md ✅ | ✅ 10-06 |
| 5 | tests.md ✅; smoke ✅ (F10); calibration ✅ (F11); gate 1 ❌ (F12), gate 2 stopped (re-plan) | ✅ 10-06 |
| 6 | Final re-planned (8 h): 13 loaded + 4 idle runs, 23:54 → 07:23, all valid | ✅ 10-07 07:23 |
| 7 | Analysis (analysis-all.sh + charts06.py) incl. r2, results.md §1–§14 | ✅ 10-07 07:30 |

## Log
| When | What |
|---|---|
| 10-06 | Task started; plan.md → In Progress; kernel eBPF support checked |
| 10-06 | Interview done (decisions above) |
| 10-06 | Research R1–R9 |
| 10-06 22:00 | Mirrored + `wsl --shutdown` (task 05 VM hold session ended with it); distro created, bootstrap `ebpf` OK; NAT + verify OK; builds; pg-init |
| 10-06 22:13–22:18 | Trace capture agent + Beyla stages A/B/C; tracetool MATCH=kind; mapping.py analysis (F2–F6, F9) |
| 10-06 22:25 | Mode check transparent vs ebpf (F7); export delay 15 s |
| 10-06 22:35 | Harness extended and checked (F8); user: write setup.md before the tests |
| 10-06 22:44–23:08 | Calibration baseline + ebpf (F11) |
| 10-06 23:10 | User: task 04 levels + relaxed gate; baseline at all levels |
| 10-06 23:45 | Gate 1 ❌ (F12); user: Beyla levels 15,600 / 11,700 / 7,800, baseline + agent repeat at 23,400 |
| 10-06 23:50 | **User: only 8 h for all runs, most important first, then results.md** → gate 2 stopped (no result), re-plan: 15,600 baseline/transparent/ebpf/agent → 7,800 baseline/transparent/ebpf → idle (4 × 60+300 s) → 11,700 baseline/transparent/ebpf → r2 transparent/ebpf at 15,600 and 7,800; DEADLINE in run-matrix skips runs that can't finish; no 23,400 full-length repeat (gate 1 shows task 04 within 0.3%) |
| 10-06 23:54 | Re-planned final started |
| 10-07 | User: task 06 results added to root summary.md (column Go eBPF in the key table, In short bullet, new §5 with 4 task 06 charts, measured/limits updated) |
| 10-07 07:23 | Campaign final-b complete (r2 of transparent / ebpf: within 1% of r1); analysis re-run incl. r2; results.md §10 completed; tests.md §7.2 |
| 10-07 05:45 | All r1 runs + idle done; analysis-all.sh run on r1 (periods 15,600 min 4–9, 11,700 min 10–15, 7,800 min 7–12; all flat strict); charts 01–13 generated → images/; results.md drafted (r2 section pending). Key: ebpf total CPU +28.6 / +32.7 / +36.7%, transparent +27.5 / +30.9 / +33.4%, agent +10.5% (15,600); extra app CPU = kernel time (+59–73 µs/req); Beyla 0.011–0.015 ms/req, 121–139 MB; idle Beyla 1.5 millicores, ~80 MB; task 04 reproduced within 0.5% |
| 10-07 03:47 | final (steps 1–3, 7 runs) complete 03:26; idle 3 of 4 done; next final-b (11,700 + r2) |
| 10-07 01:52 | Campaign on schedule: 15,600 baseline / transparent / ebpf done (CPU/req 0.170 / 0.215 / 0.217 ms; Beyla 0.17 / 0.23 cores; p99 1.4 / 3.0 / 3.0 ms; ≤ 0.07% dropped), agent running |
| 10-07 00:05 | User: automatic mode; after the runs all charts + results.md. Prepared: analysis-all.sh (combined matrices, analysis period on r1 via pickwindow --only-reps, whole window incl. r2), charts06.py (08 CPU breakdown, 09 idle, 10 trace similarity, 11 BPF programs, 12 saturation 23,400, 13 repetitions); 10/11/12 already generated |
| 10-06 23:48 | gate.py (full rules, variants optional), gate at 40%, final.sh PLAN (17 runs); gate 1 archived (raw/gate-23400); **gate 2 → final → idle started** |
| 10-06 23:12 | gate.py (4 variants, relaxed), final.sh (PLAN), idle.sh, run-matrix PLAN, analysis (Beyla CPU/RSS, totals), progress (Beyla line); tests.md; **gate → final → idle started** |
| 10-06 22:36 | User: tests.md + tests. Affinity 0x55555555 set (UAC), VM hold session started; smoke 22:37–22:44 ✅ |
| 10-06 | setup.md written (architecture, Beyla deployment and modes, trace comparison stages A/B/C with attribute analysis and timing, measurement means) |
