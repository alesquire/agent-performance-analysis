# Tests performed: baseline vs compile-time agent vs eBPF (Grafana Beyla), Go

Task: [plan/06-golang-ebpf/task.md](../../plan/06-golang-ebpf/task.md). Environment and instrumentation: [setup.md](setup.md). Results: [results.md](results.md) (after the campaign).

> **Status (2026-10-07 07:30): all measurements done. Gate 1 (23,400) ❌ → Beyla levels 15,600 / 11,700 / 7,800; re-planned 8-hour campaign 23:54 → 07:23: 17 of 17 runs + 4 idle runs valid, nothing skipped; analysed on one 5-min period per level (repetition 1, [`raw/all/stable/`](raw/all/stable/comparison.md)); [results.md](results.md) written.**

The method is task 04's ([04 tests.md](../04-golang/tests.md)): open-model load at fixed request rates, fresh processes per run, interleaved runs, analysis on one stable 5-minute period per load level. This document lists what is new for eBPF.

## 0. Questions and sources of truth

| Question | Answered by | Source of truth |
|---|---|---|
| Does Beyla produce the agent's traces? | Trace capture + comparison (setup.md §3) | OTLP JSON of one call per method, `tracetool.py compare` (`MATCH=kind`), `mapping.py` |
| CPU cost of the probes in the service | Final campaign: `transparent` vs `baseline` | App cgroup `cpu.stat` (eBPF programs and uprobe traps run in the app's threads) ÷ delivered requests |
| CPU cost of Beyla itself | Final campaign: Beyla cgroup | `bench-beyla` `cpu.stat` ÷ delivered requests |
| Cost of exporting the traces | `ebpf` vs `transparent` | App and Beyla CPU |
| Total cost vs the agent | `ebpf` (app + Beyla) vs `agent` at 23,400 req/s | Total CPU / memory per request |
| Memory | Final campaign, idle runs | App RSS, Beyla RSS, cgroup memory |
| Latency | Final campaign | k6 `grpc_req_duration`, per-minute windows |
| Idle cost | Idle runs (§7.2) | App and Beyla CPU / RSS without requests |
| Where the probe time goes | Diagnostic runs with `BPF_STATS=1` | `bpftool prog show` `run_cnt` / `run_time_ns` per eBPF program |
| Repeatability of task 04 | `baseline` and `agent` at 23,400 req/s | Compared with task 04's final campaign |

## 1. Method

As task 04 ([04 tests.md §1](../04-golang/tests.md#1-method)): k6 constant arrival rate (open model); app, PostgreSQL, collector **and Beyla** restarted for every run; the same rates for all variants; interleaved order; one analysis period per level.

eBPF-specific points:
- **Beyla starts after the app** (as it would attach to a running service), and the load starts 5 s after Beyla reports "instrumenting process". Beyla's attach time is recorded per run.
- **The probes' cost is in the app's CPU**, not in Beyla's: uprobes trap in the app's threads, which run the eBPF programs (kernel time). The CPU system share of the app is reported to show it.
- **Beyla exports ~15 s after span creation** (its batch delay); the harness reads the collector's span count 17 s after the load.
- **BPF statistics are off in the measured runs** (they add a timestamp per program run); `BPF_STATS=1` only in diagnostic runs.

## 2. Functional test: trace equivalence (done 2026-10-06)

Acceptance criterion (status.md, as tasks 03–05): **≥ 90% attribute keys and ≥ 80% attribute values** on every request of the mix.

| Step | What | Result |
|---|---|---|
| 2.1 | Capture the agent's traces (`capture.sh agent`) | 2 spans per request (gRPC server + SQL `SELECT`), as task 04 |
| 2.2 | Capture Beyla's traces as installed (stage A) | the same 2-span tree; different names and attributes: keys 19%, values 66–73% |
| 2.3 | + `db.query.text` (stage B) | keys 22%, values 68–74% |
| 2.4 | + static process / OS resource attributes (stage C, used for the benchmark) | **keys 49%, values 91%** |
| 2.5 | Attribute mapping analysis | the gap is mostly naming (RPC conventions) and Beyla's own identity; mapped: keys 76–80%, values 92–100% |

**Not accepted on keys** (user decision: measure anyway, document the gap). Details: [setup.md §3](setup.md#3-trace-equivalence-agent-vs-ebpf).

**Transparent mode check** ([setup.md §2.3](setup.md#23-the-two-beyla-modes)): the same eBPF programs fire, Beyla reads the events, 0 spans exported.

## 3. Variants

| Variant | Binary | Beyla | Measures |
|---|---|---|---|
| `baseline` | `pc-baseline` | – | Reference (repeat of task 04) |
| `agent` | `pc-agent` | – | Compile-time agent (repeat of task 04) |
| `transparent` | `pc-baseline` | attached, sampler `always_off` | Cost of the eBPF probes + Beyla's event processing, without export |
| `ebpf` | `pc-baseline` | attached, exports traces | Full cost of eBPF tracing |

## 4. Smoke test (done 2026-10-06 22:37–22:44)

[`smoke.sh`](scripts/smoke.sh) `2000`: 4 variants × 2,000 req/s, 30 s warmup + 60 s measure, affinity on ([`raw/smoke/`](raw/smoke/)).

| Variant | App CPU ms/req | Beyla ms/req | Total vs baseline | p50 ms | p99 ms | App RSS MB | Beyla RSS MB | Spans/req |
|---|---|---|---|---|---|---|---|---|
| baseline | 0.543 | – | – | 0.55 | 0.84 | 21.1 | – | 0 |
| agent | 0.582 | – | +7.3% | 0.58 | 0.89 | 29.7 | – | 2 |
| transparent | 0.660 | 0.012 | +23.8% | 0.63 | 0.96 | 21.3 | 101.9 | 0 |
| ebpf | 0.659 | 0.017 | +24.4% | 0.63 | 0.95 | 21.2 | 106.8 | 2 |

No failures, no drops. The probes cost the app the same with and without export (+0.12 ms per request); exporting shows only in Beyla's process. The app's system-time share rises from 69% (baseline) to 74–75%.

## 5. Calibration: max throughput (2026-10-06 22:44–23:08)

[`calibrate.sh`](scripts/calibrate.sh), closed loop, 60 s + 60 s per step ([`raw/calibration/`](raw/calibration/)):

| VUs | baseline req/s | app cores | eBPF req/s | app cores | Beyla cores |
|---|---|---|---|---|---|
| 16 | 21,817 | 2.79 | 18,452 | 3.39 | |
| 32 | 34,341 | 3.07 | 24,389 | 3.70 | |
| 64 | **38,600** | 3.13 | 27,004 | 3.78 | |
| 128 | 38,359 | 3.14 | **27,039** | 3.83 | |
| 256 | 37,902 | 3.15 | 26,246 | 3.86 | |

- **Baseline max 38,600 req/s**, 1.6% below task 04 (39,240): the same plateau (database side, app at ~3.1 cores). By the agreed rule, task 04's levels are kept: **23,400 / 15,600 / 7,800 req/s** (`scripts/max_rps` = 39,000).
- **eBPF max 27,040 req/s = 70% of the baseline's**, limited by the app's CPU (3.8–3.9 cores): the probe overhead per request.
- 23,400 req/s is 87% of eBPF's capacity. First user decision: keep task 04's levels and relax the gate for the Beyla variants. **Gate 1 failed** (§6.1): at 23,400 req/s the Beyla variants saturate.
- **User decision (2026-10-06 23:45): Beyla levels 40 / 30 / 20% of 39,000 = 15,600 / 11,700 / 7,800 req/s.** 15,600 and 7,800 are task 04's own rates (direct comparison); 15,600 = 58% of eBPF's max. Baseline and agent are repeated at 23,400 req/s (task 04's 60%) as the repeatability check.

## 6. Gate (before the final campaign)

### 6.1 Gate 1 at 23,400 req/s (2026-10-06 23:12–23:45): ❌ failed

4 variants × 1, 300 s warmup + 180 s measure, relaxed rules for the Beyla variants (no app-CPU headroom, no p99 ≤ 3 × baseline). Raw: [`raw/gate-23400/`](raw/gate-23400/).

| 23,400 req/s | Delivered req/s | Dropped | App cores | CPU ms/req | Beyla cores | p50 ms | p99 ms | Spans/req |
|---|---|---|---|---|---|---|---|---|
| baseline | 23,385 | 4,106 | 2.92 | 0.1248 | – | 0.59 | 3.8 | 0 |
| agent | 23,383 | 4,341 | 3.23 | 0.1382 (+10.7%) | – | 0.77 | 6.5 | 2.000 |
| transparent | **22,344** | **701,272 (4.5%)** | **3.87** | 0.1733 (+39%) | 0.28 | **23.4** | **134** | 0 |
| ebpf | **22,846** | **217,111 (2.4%)** | **3.87** | 0.1692 (+36%) | 0.37 | **22.7** | **124** | 2.000 |

- **The Beyla variants saturate the app** (3.87 of 4 cores): requests queue (p50 ×40) and k6 drops 2.4–4.5% → not valid measurements at this rate.
- **Baseline and agent reproduce task 04** (0.1248 / 0.1382 ms per request vs task 04's gate 0.1246 / 0.1386: within 0.3%).

### 6.2 Gate 2 at 15,600 req/s: stopped (re-plan, §7.1)

Started 23:48, **stopped at 23:53 before a result** when the user limited the runs to 8 hours. The rules below were prepared for it; the final campaign's runs at 15,600 req/s are checked against them in the analysis instead.

baseline / transparent / ebpf × 1 at 15,600 req/s (the heaviest Beyla level), 300 s warmup + 180 s measure ([`gate-then-final.sh`](scripts/gate-then-final.sh), [`gate.py`](scripts/gate.py)), **task 04's full rules for every variant**:

| Condition | Why |
|---|---|
| No failed requests, dropped ≤ 0.5% | load delivered |
| ebpf 2.00 ± 0.02 spans per request, transparent 0 exported | every span exported / none |
| App CPU < 3.6 cores; PostgreSQL < 1.8, k6 < 6.3, Beyla < 0.9 cores | headroom |
| Traced p99 ≤ 3 × baseline p99; no minute's p99 > 3 × the run's median minute | no queueing |

## 7. Final campaign and idle runs

### 7.1 Re-planned order (8-hour budget, user 2026-10-06 23:50)

[`final.sh`](scripts/final.sh) runs the most important measurements first; [`run-matrix.sh`](scripts/run-matrix.sh) skips any run that could not finish before the deadline (start + 8 h − 15 min). 15 min warmup + 15 min measure per loaded run, `DIAG=1`.

| # | Runs | Purpose |
|---|---|---|
| 1 | 15,600 req/s: baseline, transparent, ebpf (r1) | core comparison: probe cost, export cost |
| 2 | 15,600 req/s: agent (r1) | ebpf vs agent at the same rate; repeat of task 04's 40% level |
| 3 | 7,800 req/s: baseline, transparent, ebpf (r1) | low load (task 04's 20% level) |
| 4 | idle: 4 variants × 1, 60 s + 300 s ([`idle.sh`](scripts/idle.sh)) | Beyla's cost without requests |
| 5 | 11,700 req/s: baseline, transparent, ebpf (r1) | middle level |
| 6 | r2: transparent, ebpf at 15,600, then 7,800 | reproducibility |

Dropped from the earlier plan: gate 2 (the configuration is validated by the smoke test and gate 1; 15,600 req/s leaves headroom), the full-length 23,400 req/s repeat of baseline / agent (gate 1 already matches task 04 within 0.3%), and the 2nd idle repetition.

Matrices: `/opt/perf/runs/t06/final/` (steps 1–3), `/opt/perf/runs/t06/idle/`, `/opt/perf/runs/t06/final-b/` (steps 5–6); results: `raw/final/`, `raw/idle/`, `raw/final-b/`.

### 7.2 Result (2026-10-06 23:54 → 2026-10-07 07:23)

All 17 runs (13 loaded + 4 idle) completed before the deadline; none skipped. No failed requests, dropped ≤ 0.07% per run, ebpf 2.0 spans per request, transparent 0; every loaded run flat (strict). Analysis periods (repetition 1): 15,600 min 4–9, 11,700 min 10–15, 7,800 min 7–12 ([`windows.md`](raw/all/stable/windows.md)). Repetition 2 of transparent / ebpf agrees within 1% on CPU per request. Results: [results.md](results.md).

### 7.3 Environment checklist

Only `Ubuntu-24.04-ebpf` running; NAT, clock skew 0; High performance; `vmmemWSL` affinity `0x55555555` (set 22:36, VM held by a hidden `wsl.exe … sleep infinity` session); keep-alive running.

Progress: `wsl -d Ubuntu-24.04-ebpf -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/06-golang-ebpf/scripts/progress.sh`.

## 8. Analysis and success criteria

**Analysis period:** task 04's rule (one best 5-minute period per level, CPU steadiest in the worst run, RSS flat and normal) **applied to repetition 1**, the only one with all variants of the level (baseline in r1 only). Repetition 2 of transparent / ebpf is reported as a reproducibility check (whole measure window and the same period).

Per run, in the analysis period:
- **CPU:** app cores and CPU per request (incl. the probes), CPU system share, **Beyla's cores and CPU per request, total (app + Beyla) per request**;
- **memory:** app RSS, **Beyla RSS, total**, Go heap (gctrace);
- **latency:** p50, p90, p99;
- **startup:** app startup (as task 04), **Beyla attach time, CPU and RSS after attach**;
- **spans per request**, PostgreSQL and k6 CPU.

**Questions the results answer:**
1. transparent vs baseline: the cost of the eBPF probes in the service (and of Beyla's processing).
2. ebpf vs transparent: the cost of exporting.
3. ebpf vs agent: total cost of tracing from outside vs from inside, for the same span tree (different attributes, setup.md §3).
4. baseline / agent vs task 04: repeatability.
5. Idle: what Beyla costs when nothing happens.

## 9. Time plan

| Step | Duration |
|---|---|
| Gate 2 | ~25 min |
| Final campaign | ~9 h |
| Idle runs | ~2.2 h |
| Analysis, results.md | afterwards |

## 10. Debug log

| # | Date | Problem | Fix |
|---|---|---|---|
| D1 | 10-06 | WSL doesn't mount bpffs; Beyla warns and uses process-internal maps | the harness mounts `/sys/fs/bpf` |
| D2 | 10-06 | Beyla's batch arrived after the capture's 6 s wait; a 12 s wait in the mode check showed 0 exported spans | Beyla exports ~15 s after span creation: capture waits 12 s, the mode check 20 s, run-one reads the collector 17 s after the load |
| D3 | 10-06 | `OTEL_RESOURCE_ATTRIBUTES` values with `%20` kept the escapes (Beyla doesn't percent-decode) | systemd `EnvironmentFile` with real spaces |
| D4 | 10-06 | Span names differ between the tools, so name-based matching paired nothing | `tracetool.py` `MATCH=kind` (position + kind), request key without a leading '/' |
| D6 | 10-07 | progress.sh printed a jq error for folders without matrix.log whose runs use `reqs` / `grpc_req_duration` (step 2 check) | jq reads `reqs` / `grpc_req_duration` with fallbacks (cosmetic) |
| D5 | 10-06 | Gate 1 at 23,400 req/s: transparent / ebpf saturate (app 3.87 cores, 2.4–4.5% dropped) | Beyla levels 15,600 / 11,700 / 7,800 req/s (user decision); gate 2 at 15,600 |

## 11. Step 2: detailed analysis (2026-10-07)

Task.md step 2 asks why Beyla affects CPU and latency so much and whether there is an optimisation path, with four ideas: (H1) one service pays all the taxes, (H2) no latency split between app and Beyla, (H3) p99 doubles even in transparent mode: report p90 / p95, check whether the addition is static or proportional (longer requests), and how the response size matters.

**Plan (user decisions 2026-10-07):** no configuration ablations (E5 "dangerous", dropped); a test-application extension first (setup.md §9); **≤ 60 minutes of test runs**. Short runs (30 s + 120 s), baseline → transparent pairs back to back, one run per point; transparent only (step 1: transparent ≈ ebpf for the app). [`step2.sh`](scripts/step2.sh), unit `bench-step2`, started 09:18, deadline 10:18.

| # | Test | Answers | Runs |
|---|---|---|---|
| E0 / E1 | Re-analysis of step 1: p95 added everywhere; latency vs app utilisation, incl. the equal-utilisation pair baseline 15,600 req/s (2.64 cores) vs transparent 7,800 req/s (2.68 cores) and gate 1. The planned baseline at "3.36 cores" is impossible (the baseline plateaus at ~3.1 cores, tests.md §5), so E1 needs no new run | H2 / H3 | 0 |
| E2 | product-catalog transparent 15,600 req/s with BPF statistics: per-program runs and time per request, program time vs uprobe mechanism | H2 | 1 |
| E3a | scenario-svc `/payload` 0 / 200 / 4,096 / 65,536 bytes, 5,000 req/s | H3 traffic | 8 |
| E3b | scenario-svc `/work` 1 / 10 ms, 5,000 req/s (0 ms = E3a 0 B) | H3 static vs proportional | 4 |
| E3c | scenario-svc `/payload` 0 B at 15,000 req/s | rate dependence | 2 |
| E4 | 3 product-catalog instances under one Beyla, 7,800 req/s in total, vs step 1's single instance | H1 | 2 |
| | **Total** | | **17 runs, ~51 min** |

Harness check (09:15, 20 s + 30 s runs, not results): scenario-svc baseline / transparent and the 3-instance mode work; Beyla instruments scenario-svc (`http`) and all three product-catalog processes.

**Result (2026-10-07 09:18 → 10:04): 17 of 17 runs valid, nothing skipped** (no failed requests; dropped ≤ 258 per run). Analysis: [`step2.py`](scripts/step2.py) → [`raw/step2/step2.md`](raw/step2/step2.md), charts 14–18; [results.md §12](results.md#12-step-2-why-ebpf-costs-what-it-costs-detailed-analysis).

User question during the runs: is Beyla short of CPU on one vCPU (try 2)? Checked from the data instead of a run (results.md §12.5): no. Found while checking: Beyla enables BPF run-time statistics itself for its internal metrics (results.md §12.6).

## 12. Step 3: factor analysis (2026-10-07 23:27 → 2026-10-08 07:11)

Script [`step3.sh`](scripts/step3.sh) (systemd unit `bench-step3`, deadline 8.5 h), user budget 9 h overnight. Service `scenario-svc` (setup.md §9), extended for step 3: `/spin?us=N` (CPU work in the handler), `POST /upload` (request body), `/fanout?n=N` (N outgoing HTTP calls to itself); agent variant = otelc build of the same source (`03-build-scenario.sh`, offline, product-catalog's module versions pinned); several processes via `multi-instance.sh` in one unit / cgroup.

| Series | Values | Rate | Runs |
|---|---|---|---|
| 1 response body (`/payload`) | 0 / 200 / 4,096 / 65,536 B, 2 repetitions | 5,000 req/s | 24 |
| 2 waiting time (`/work`) | 1 / 10 ms, 2 repetitions | 5,000 req/s | 12 |
| 3 processes (`/payload` 0 B) | 1 / 5 / 10 / 20, traffic spread over them | 5,000 req/s in total | 12 |
| 4 CPU time (`/spin`) | 100 / 1,000 µs | 2,000 req/s | 6 |
| 5 request rate (`/payload` 0 B) | 2,000 / 10,000 / 20,000 | – | 9 |
| 6 request body (`POST /upload`) | 0 / 200 / 4,096 / 65,536 B | 5,000 req/s | 12 |
| 7 outgoing calls (`/fanout`) | 1 / 4 | 2,000 req/s | 6 |

Each point: baseline → agent → eBPF (Beyla exporting) back to back; 60 s warmup + 240 s measured; analysis = measured minutes 0–3 (ends 60 s before the end of the load). Harness check before the start (2026-10-07 23:20): Beyla instruments all 5 processes; spans per request agent 1 / Beyla 3 (plain HTTP), fan-out 4: 9 / 19.

**Result:** 81 / 81 runs, no failures, no skips; failed requests 0; dropped ≤ 0.02% except rate 20,000 (agent / eBPF ≤ 0.08%). Analysis [`step3.py`](scripts/step3.py) → [`raw/step3/step3.md`](raw/step3/step3.md), charts 21–24, results.md §12. Noise between repetitions: ≤ 2.3 µs CPU per request, ≤ 0.01 ms p50 / p95, ≤ 0.5 MB.

Debug: the background progress waiter of the Claude session was stopped by the host's low-memory guard at ~05:15 (the benchmark unit was not affected; checked 06:26 and 08:36).

## 13. Step 4: Beyla optimisation options and different services (user 2026-10-08, block A of a 12-hour set)

Script [`step4.sh`](scripts/step4.sh) (unit `bench-step4`, started 2026-10-08 09:14, deadline 11:54); block B (Java factor analysis) follows in task 03 (tests.md §12 there).

- **A1 Beyla optimisation options** (product-catalog, 15,600 req/s, 120 s warmup + 240 s measure, 2 repetitions, interleaved): baseline; eBPF reference (step 1 config); `nostats` (no internal metrics → Beyla does not enable the kernel's BPF run-time statistics); `grpconly` (nostats + instrumentations `[grpc]`, no SQL spans); `batch` (nostats + `wakeup_len` 1000, `batch_length` 300 instead of 500 / 100). Beyla v3.36 has no setting for the size of its BPF maps (effective configuration dump, 2026-10-08), so memory can't be tuned by configuration. Context propagation is already `disabled` by default (no TC / kprobe programs attached). Smoke test: `wakeup_len` 4000 / `batch_length` 1000 exported only ~2% of the spans (ring buffer overflow), so the milder values are used. The 2 + 4 min profile also checks the short-run proposal (results.md §12.8) against step 1.
- **A2 different services:** scenario-svc `/payload` 0 B, 5,000 req/s in total, 60 s + 240 s, baseline / agent / eBPF with 5 / 10 / 20 **different executables** (copies `scenario-svc-NN`, [`04-distinct-copies.sh`](scripts/04-distinct-copies.sh); `DISTINCT=1`) + 10 replicas of one executable in the same session; page cache dropped before every run, so each run's cgroup is charged for the binaries it maps. The sampler now sums context switches over every process of the app cgroup. Smoke: Beyla instruments all 5 different executables, 3 spans per request.

**Result:** 22 / 22 runs, 09:14 → 11:27, no failures; analysis [`step4.py`](scripts/step4.py) → [`raw/step4/step4.md`](raw/step4/step4.md), charts 25–26, results.md §12.5, §12.6, §12.8.
