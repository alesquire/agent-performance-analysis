# Status — 06-golang-ebpf (baseline vs otelc agent vs Beyla transparent vs Beyla eBPF, Go)

Last updated: 2026-10-08

**State (2026-10-08 20:30): 12-hour set done: block A (task 06 step 4, 22 runs) and block B (task 03 factor analysis, 59 runs) measured, analysed and written up (06 results §12.5/12.6/12.8, 03 results §14, summary.md). Waiting for user review.**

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

## Step 2 (task.md: detailed analysis) — proposed plan (2026-10-07, pending user decision)
| Hypothesis (task.md) | Existing data says |
|---|---|
| H1 one service pays all the taxes | Only Beyla's process part (20–25% of extra CPU, 0.011–0.015 ms/req) and its fixed ~80 MB / 1.5 millicores are per host; 75–80% (uprobe traps + programs in the app's threads) is per instrumented process |
| H2 no latency split app vs Beyla | Beyla's userspace is off the request path (ring buffer, own vCPU): added latency = in-app probes + queueing from higher app utilisation |
| H3 p99 ×2, static or proportional; p90/p95 | Δp50 ≈ +0.05–0.08 ms ≈ in-app probe CPU per request (static); Δp95 +0.10 / +0.27 / +0.88 ms, Δp99 +0.22 / +0.74 / +1.59 ms grow with app utilisation (2.68 / 3.09 / 3.36 cores); baseline at 23,400 (2.92 cores) already p99 3.8 ms → tail ≈ utilisation. p95 exists in k6 summaries (not yet reported) |

| # | Experiment | Answers | Runs / time |
|---|---|---|---|
| E0 | Re-analysis: p95 in tables/charts, Δlatency vs utilisation | H3 | 0 |
| E1 | Baseline at equal app utilisation (~21,000 req/s ≈ 3.36 cores) vs transparent 15,600: p95/p99 | H2/H3 | 2 runs, ~25 min |
| E2 | BPF stats under load (7,800, 15,600): per-program µs/req, program time vs trap overhead | H2 | 2 runs, ~25 min |
| E3 | Go test server (gRPC + HTTP): 0 B / 200 B / 4 KB / 64 KB responses; 1 ms / 10 ms server work; baseline vs transparent | H3 static vs proportional, payload | ~16 runs, ~3 h |
| E4 | 3 product-catalog instances under one Beyla vs 1, same total rate | H1 | 4 runs, ~45 min |
| E5 | Ablations: grpc-only, sql-only, goroutine tracking / context propagation off, Beyla 3.38 | optimisation path | 4–5 runs, ~1 h |
| E6 | (optional) custom WSL kernel ≥ 6.12 (uretprobe syscall, faster uprobes) | kernel dependence | ~0.5 day + 3 runs |

Recommended order E0 → E1 → E2 → E5 → E4 → E3 (→ E6); diagnostic runs 300 s + 300 s.

**Revised (user 2026-10-07): E5 dropped (dangerous); add a preparation step extending the test application; tests ≤ 60 min.**
| # | Step | Runs / time |
|---|---|---|
| P1 | Scenario test app `scenario-svc` (Go 1.27.1 net/http, no DB): `/payload?bytes=N`, `/work?ms=N`; vCPUs 0–3 | prep |
| P2 | Harness: k6 scenario script, Beyla HTTP config, variants baseline / transparent for scenario-svc; 3-instance product-catalog for E4 | prep |
| P3 | Short run profile 30 s warmup + 120 s measure (~3 min/run) | prep |
| E0 | Re-analysis: p95, Δlatency vs utilisation | 0 |
| E3a | Payload 0 B / 200 B / 4 KB / 64 KB at 5,000 req/s, baseline vs transparent | 8 runs, 24 min |
| E3b | Server work 1 ms / 10 ms at 5,000 req/s, baseline vs transparent | 4 runs, 12 min |
| E1 | product-catalog baseline ~21,000 req/s vs transparent 15,600 (equal utilisation), p95/p99 | 2 runs, 6 min |
| E2 | transparent 15,600 with BPF stats: per-program µs/req | 1 run, 3 min |
| E4 | 3 product-catalog instances under one Beyla vs 1, 7,800 req/s total | 2 runs, 6 min |
| | Total | 17 runs, ~51 min (+ margin) |
**User 09:10: go ahead, work autonomously (~12 h).** Admin check: VM up since 10-06 22:11, affinity set 22:36 → still valid, nothing needs admin. E1 replaced by existing data (baseline can't reach 3.36 cores); freed time → E3c (rate). Final run list in tests.md §11.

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
| 10-08 21:10 | User: keep the charts, only linear scales → summary_chart.py RAM and p99 panels linear (no log scale left in the summary pictures) |
| 10-08 21:05 | User: the grid version rejected → restored the previous summary pictures (combined 4-panel chart + per-runtime table) with only longer legend lines: summary_chart.py legend handlelength 6; "legend.handlelength": 5 in plots.py of tasks 02–06; the five 06-overhead-vs-rate.png regenerated with fig_overhead only (same data and ANALYSIS_WINDOWS as before) |
| 10-08 20:50 | User: summary.md pictures: linear scales only, measurement units, readable legends. summary_chart.py rewritten: grid rows extra CPU µs/req, RAM MB, p50 ms, p99 ms × columns Java / Go (native, agent, eBPF) / .NET / Python, linear, own scale per panel, request rate ascending, shared legend with long line samples (handlelength 5, distinct markers), last-point labels; the five copied per-runtime % charts removed from summary.md (task reports unchanged); charts 24 / 26 legends handlelength 4 |
| 10-08 20:30 | Block B (task 03) complete 20:05, analysed (task 03 status); summary.md factor table extended with Java; 12-hour set finished 09:14 → 20:05 (10.9 h) |
| 10-08 11:45 | Step 4 analysed (step4.py, charts 25 Beyla options, 26 RAM with different services); results.md §12.5 (measured break-even ~38 different services, ~80 replicas), §12.6 (configuration saves ≤ 2–7%, map size not configurable), §12.8 (short profile validated within 0.3%), §1, §13–15; summary.md updated; tests.md §13 result |
| 10-08 11:40 | Block A complete 11:27 (22/22, no failures). Interim: short profile (2+4 min) baseline 169.6 / 169.1 µs/req vs step 1 169.5 → short runs validated; Beyla options change the total extra CPU by ≤ 4.7 µs of 62.5 (internal metrics off −1.0, larger batches −2.4, gRPC only −4.7 = fewer spans); different executables: agent ~13–14 MB per service (incl. its binary in page cache), Beyla 383 → 440 MB (+3.7 MB per service; its own 131 MB binary now in its cgroup after drop_caches) → equal at ~38 different services. Switched to distro Ubuntu-24.04 (VM uptime 37 h: affinity kept), ebpf distro terminated |
| 10-08 09:20 | Beyla v3.36 effective config dumped (BEYLA_LOG_CONFIG=yaml): defaults wakeup_len 500, batch_length 100, context_propagation disabled, export batch_timeout 15 s (= the ~15 s export delay), no BPF map size setting. beyla-config.sh BEYLA_TUNE (nostats, batch); smoke: wakeup_len 4000 / batch 1000 exported ~2% of spans (ring buffer overflow) → batch = 1000 / 300; nostats and batch alone export all spans. Distinct executables (04-distinct-copies.sh, DISTINCT=1, multi-instance scenario-distinct): Beyla instruments all 5; sampler sums ctx switches over all cgroup processes. step4.sh started 09:14 (unit bench-step4); step4.py written; Java block B prepared (task 03 status) |
| 10-08 09:00 | User: 12 h of measurements, approved set (100% autonomous): A1 Go Beyla optimisation (product-catalog 15,600, 2+4 min, ×2), A2 Go different services (5/10/20 distinct executables, sampler counts wake-ups of all processes), B0 Java warm-up study, B1 Java factor analysis (PetClinic + scenario controller, baseline/native/agent, ~54 runs). Preparation started |
| 10-08 08:55 | User: summary.md pictures obsolete / no Python and .NET. Added results/summary/summary_chart.py → overhead-all-runtimes.png (CPU %, RAM MB, p50 %, p99 % vs load for all 8 traced variants of tasks 02–06, from each task's analysis periods; values match the key table); summary.md: this chart first, then per-runtime charts incl. .NET and Python. Task 06 06-overhead-vs-rate.png checked: current (agent at all levels, p95) |
| 10-08 08:45 | step3 complete 07:11 (81/81, no failures). Final analysis: tracing work per request agent 18.5 µs, eBPF 42.9 µs + Beyla 7 µs, flat across response/request size, waiting, CPU time, rate once thread wake-ups (~21-28 µs each) are removed; per outgoing call agent +17 µs / eBPF +110 µs; RAM: agent 3-5 MB per process + 9.8 MB larger binary per distinct executable, Beyla ~296 MB + 0.2 MB/process → equal at ~24 distinct services / ~114 replicas. End-of-run check: last 5 s of every step-1 run within −1.6…+0.9% of the period (11,700 periods end at scheduled load end). results.md §12 rewritten (12.1 anatomy, 12.2 fixed work + wake-ups, 12.3 factor table, 12.4 latency, 12.5 processes/RAM, 12.6 optimisation, 12.7 Beyla CPU, 12.8 shorter Go runs, 12.9 notes); §1 etc. updated with agent at all levels and p95; summary.md rewritten short; charts06 08/13 ascending; tests.md §12 |
| 10-08 06:26 | Claude Code stopped the background progress waiter because the Windows host was low on memory (the waiter itself was not at fault; not restarted). The benchmark unit is unaffected: 74/81 runs started, no failures, expected end ≈ 07:05 |
| 10-08 05:30 | step3.py chart 24: extra app CPU vs extra wake-ups per request over all 11 single-process points: agent 20 µs fixed + 22 µs per wake-up (max deviation 4 µs), eBPF 43 µs fixed + 20 µs per wake-up (max deviation 10 µs) → the "factor effects" on CPU are wake-up effects, the tracing work itself is constant |
| 10-08 05:15 | 61/81 runs done, no failures. **RAM vs processes (series 3)**: agent extra 5.3 / 17.7 / 33.4 / 58.6 MB at 1 / 5 / 10 / 20 processes (≈3 MB per process; anon memory, cgroup), eBPF 296 / 298 / 298 / 301 MB (Beyla cgroup + ≤ 2 MB in the apps); linear fit: equal at ≈114 processes for this small HTTP service (product-catalog agent +11 MB/process → ≈27). CPU spin 100 / 1000 µs: eBPF +87 / +55, agent +34 / +29 µs; rate 2k / 5k / 10k: eBPF +52 / +70 / +45 µs — every eBPF point fits fixed ≈ 41–43 µs + ≈ 19 µs × Δ wake-ups. Note: context switches are read from the MainPID only → no data for multi-process points |
| 10-08 03:20 | 41/81 runs done, no failures. Series 2 (sleep 1 / 10 ms, 2 reps): extra CPU the same for 1 and 10 ms (eBPF +44, agent +20 µs/req), Δp50 eBPF +0.08 / +0.05 ms, agent +0.06 / +0.02 ms (fixed, not proportional). step3.py point-name parsing fixed; charts render |
| 10-08 01:25 | 21/81 runs done, no failures. Series 1 (2 reps): noise of an overhead between repetitions eBPF 0.7 µs, agent 2.3 µs CPU/req, ≤ 0.006 ms latency. **The fall of the extra CPU with response size is reproducible (eBPF +62.8 → +43.3, agent +27.6 → +13.9 µs) and fully explained by extra thread wake-ups**: Δ voluntary context switches/req eBPF +1.08 → +0.03, agent +0.38 → −0.21; ΔCPU = fixed work + ~19–23 µs per extra wake-up (eBPF fixed ≈ 43 µs, agent ≈ 19 µs, fit within 1 µs on the 4 points). Baseline wake-ups rise with size (4.26 → 5.69/req) and absorb the ones the tracing would add |
| 10-07 23:50 | First trio done (s1 0 B, ~5.7 min per run → all 81 runs ≈ 07:15); step3.py tested on it: baseline 124 µs/req (step 2: 122.5), eBPF +62 µs app + 7 µs Beyla, agent +27 µs; spans/req agent 1 / Beyla 3; Beyla cgroup 297 MB |
| 10-07 23:50 | "Extra CPU falls with response size" (step 2, transparent, 1 run per point) re-checked from the cgroup counters: the whole probe overhead is kernel time (+63 / +61 / +46 / +49 µs sys at 0 / 200 / 4 K / 64 K); baseline voluntary context switches per request rise with the body (4.20 → 5.65) while transparent is already at 5.33–5.74, so the Δ shrinks because the **baseline** gains wake-ups the probes had already caused, not because probes get cheaper (≈15–20 µs per extra wake-up). step3.py written (factor grid charts 21 CPU / 22 latency, 23 RAM vs processes, noise from repetitions, context switches + user time per request); to be confirmed with step 3 repetitions |
| 10-07 23:35 | Go duration check (all 16 step-1 runs, 15 + 15 min): app CPU settles by the end of a 2-min ramp; the first 2 min after the ramp are within −0.9…+0.2% of the 15-min measure mean (median −0.4%). Proposal for Go: 2-min warmup + 3-min measurement, analysis period = measure minutes 0–3 ending ≥ 10 s before load end (step 3 already uses 60 + 240 s) |
| 10-07 23:27 | User: 9 h overnight for Step 3 experiments. scenario-svc extended (/spin CPU work, POST /upload, /fanout outgoing calls), agent build via otelc offline (03-build-scenario.sh), run-one APP=scenario: agent variant + INSTANCES (multi-instance.sh scenario), scenario.js BASES / METHOD / BODY. Harness check OK: Beyla instruments 5 processes; **spans per request: agent 1 (HTTP server), Beyla 3 (server + 2 internal child spans) for plain HTTP; fan-out 4: agent 9, Beyla 19**. step3.sh started: series 1 response body ×2 reps, 2 sleep duration ×2, 3 processes 1/5/10/20, 4 CPU spin 100/1000 µs, 5 rate 2k/10k/20k, 6 request body POST, 7 fan-out 1/4; profile 60 + 240 s (analysis minutes 0–3, last minute excluded) |
| 10-07 23:25 | User: p99 looks strange → p95 instead in charts 01 (p50/p90/p95), 06 (overhead: p95 panel), 16 and 20 (p50/p95); p95 vs baseline monotonic (agent +8 / +27 / +48%, eBPF +13 / +34 / +93%). Step 3 checks: otelc builds scenario-svc offline with product-catalog's module versions pinned (26.7 MB, no network / admin needed); periods end 4.3–4.5 s before load end, CPU flat there (no end-of-run fall). Step 3 plan (~2.2 h tests) proposed |
| 10-07 23:07–23:15 | Agent runs done (11,700: 0.2308 ms/req +10.0%, p99 1.73 ms; 7,800: 0.3045 +9.4%, p99 1.03; task 04 7,800: 0.3032); analysis re-run with KEEP_WINDOWS; 06-overhead-vs-rate with the agent at all levels; user: chart 20 over-engineered → 19 and 20 back to one level (15,600; baseline / agent / eBPF), 20 = p50 / p95 / p99 split into baseline + inline + waiting. User added Step 3 to task.md (RAM crossover, factor analysis, shorter Go runs + end-of-run check, rewrite §12, impossible / negative values, summary.md short, throughput axis ascending, no H1/H2 abbreviations) |
| 10-07 22:07 | User: charts lack agent at 7,800 / 11,700 → agent runs added (final-c.sh: 11,700 + 7,800, 900 + 900 s, ~62 min, VM up since 10-06 22:11 → affinity valid); request_budget.py rewritten for all levels (eBPF phases per level from Beyla internal metrics; per-hit mechanism 0.45 / 0.36 / 0.30 µs at 7,800 / 11,700 / 15,600); analysis-all KEEP_WINDOWS (existing periods kept, applied to the added runs) |
| 10-07 | User questions: (1) CPU/req falls with load: explained with kernel time + voluntary context switches per request (4.7 → 2.8 → 1.9; kernel 156 → 106 → 79 µs), results §12.8; (2) profiler-like explanation: PlantUML sequence diagrams (eBPF vs agent request path) + 19-request-cpu-budget.png + 20-request-latency-budget.png (user: latency like 19), results §12.7; (3) Beyla memory test 1 vs 2 distinct services (raw/step2/memory): **Beyla cgroup 265–267 MB idle, of which ~245 MB BPF maps (kernel, not in RSS), same for 1 or 2 services** → Beyla memory per host; **correction**: Beyla memory = cgroup memory 308–326 MB under load (was RSS 120–140) → eBPF +314…+327 MB, ~29× agent; analyze/plots/idle/charts06 switched to cgroup memory; results.md §1/§5/§7/§12.4/§12.9/§14 and summary.md corrected |
| 10-07 10:04–10:30 | Step 2 runs complete (17/17); analysis-all re-run (p95), step2.py; results.md §12: overhead is a fixed cost per request (Δp50 +0.036–0.074 ms at 0.2–10.5 ms requests; payload 0 B–64 KB no effect), half eBPF programs (22.4 µs) half uprobe mechanism (~23 µs, ~300 ns/hit) at 15,600; casgstatus ≈ 40%; tail = utilisation (at ~2.65 cores Beyla tail ≤ baseline); 3 instances: same per-request cost (+0.0644 vs +0.0652 ms), Beyla process shared |
| 10-07 09:25 | User: check whether Beyla starves on 1 vCPU (maybe 2). Evidence: Beyla 1-s CPU p99 0.13 / 0.26 / 0.39 cores (7,800 / 15,600 / 23,400), max ~0.85 once per run (start), queue_capacity_ratio 0, 2.000 spans/req exported → **not starving**; Beyla reads the ring buffer asynchronously, so it can't add app latency (only lose spans; none lost) → no 2-vCPU run. **Found: Beyla enables BPF run-time statistics itself** (BPF_ENABLE_STATS; sysctl stays 0) for its internal metric beyla_bpf_probe_latency_seconds_total (we configured internal_metrics) → all Beyla runs carry the stats' timestamp per program run (~2–4 µs/req, same in transparent and ebpf; caveat); per-probe executions / time per request available for every step-1 run (step2.py E2b) |
| 10-07 09:10–09:18 | P1 scenario-svc (Go net/http, /payload, /work) built; P2 scenario.js, run-one APP=scenario / INSTANCES=3 (multi-instance.sh), Beyla target parameters; harness check OK (Beyla instruments 3 processes: one log line per executable, metric = 3); progress.sh jq fix (user-reported console error, cosmetic); step2.sh started 09:18 |
| 10-07 | User: E5 dangerous → dropped; add a test-app extension step; 1 h for tests → plan revised (17 short runs) |
| 10-07 | User added Step 2 to task.md (detailed analysis); analysed against existing data, experiment plan E0–E6 proposed |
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
