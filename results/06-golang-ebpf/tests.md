# Tests performed: baseline vs compile-time agent vs eBPF (Grafana Beyla), Go

Task: [plan/06-golang-ebpf/task.md](../../plan/06-golang-ebpf/task.md). Environment and instrumentation: [setup.md](setup.md). Results: [results.md](results.md) (after the campaign).

> **Status (2026-10-06 23:12): trace comparison done (setup.md §3), smoke ✅, calibration ✅ (baseline 38,600, eBPF 27,040 req/s); gate → final campaign → idle runs started.**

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
- 23,400 req/s is 87% of eBPF's capacity. **User decision (2026-10-06): keep task 04's levels for direct comparability and relax the gate for the Beyla variants** (§6). Expect high CPU and inflated latency for transparent / ebpf at 60%.

## 6. Gate (before the final campaign)

4 variants × 1 at 23,400 req/s, 300 s warmup + 180 s measure ([`gate-then-final.sh`](scripts/gate-then-final.sh), [`gate.py`](scripts/gate.py)):

| Condition | Applies to |
|---|---|
| No failed requests, dropped ≤ 0.5% | all |
| Spans per request: agent 2.000 ± 0.005, ebpf 2.00 ± 0.02, transparent 0 exported | traced |
| App CPU < 3.6 cores | baseline, agent (**waived for transparent / ebpf**, user decision) |
| PostgreSQL < 1.8, k6 < 6.3 cores; Beyla < 0.9 cores (its single vCPU) | all |
| Agent p99 ≤ 3 × baseline p99 | agent |
| No 1-minute window's p99 above 3 × the run's median window p99 (no growing queue) | all |

## 7. Final campaign and idle runs

### 7.1 Loaded runs

[`final.sh`](scripts/final.sh), chained after the gate. Runs: `/opt/perf/runs/t06/final/`, results: `raw/final/`.

| Parameter | Value |
|---|---|
| Levels | 60 → 40 → 20% of 39,000 = **23,400 / 15,600 / 7,800 req/s** (task 04's), heaviest first |
| transparent, ebpf | **2 repetitions at every level** (full scale) |
| baseline | **1 repetition at every level** (same-VM reference; user decision) |
| agent | **1 repetition at 60% only** (repeat of task 04; user decision) |
| Order | per level: r1 = baseline → (agent) → transparent → ebpf, r2 = transparent → ebpf |
| Warmup / measure | 900 s / 900 s, 60 s latency windows; `DIAG=1` |
| Runs / duration | 16 runs, ~8.5 h |

### 7.2 Idle runs

[`idle.sh`](scripts/idle.sh), after the loaded runs: all processes started as in a loaded run, **no requests**, 60 s to settle + 900 s measured; 4 variants × 2 repetitions, interleaved; 8 runs, ~2.2 h. Output: `raw/idle/` ([`idle.py`](scripts/idle.py)).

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
| Gate | ~35 min |
| Final campaign | ~8.5 h |
| Idle runs | ~2.2 h |
| Analysis, results.md | afterwards |

## 10. Debug log

| # | Date | Problem | Fix |
|---|---|---|---|
| D1 | 10-06 | WSL doesn't mount bpffs; Beyla warns and uses process-internal maps | the harness mounts `/sys/fs/bpf` |
| D2 | 10-06 | Beyla's batch arrived after the capture's 6 s wait; a 12 s wait in the mode check showed 0 exported spans | Beyla exports ~15 s after span creation: capture waits 12 s, the mode check 20 s, run-one reads the collector 17 s after the load |
| D3 | 10-06 | `OTEL_RESOURCE_ATTRIBUTES` values with `%20` kept the escapes (Beyla doesn't percent-decode) | systemd `EnvironmentFile` with real spaces |
| D4 | 10-06 | Span names differ between the tools, so name-based matching paired nothing | `tracetool.py` `MATCH=kind` (position + kind), request key without a leading '/' |
