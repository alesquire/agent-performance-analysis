# Tests performed: baseline vs native OpenTelemetry vs compile-time agent (Go)

Task: [plan/04-golang/task.md](../../plan/04-golang/task.md). Environment and instrumentation: [setup.md](setup.md). Results: [results.md](results.md) (after the campaign).

> **Status (2026-10-04 13:00): all measurements done. Gate with affinity ✅ (10-03 21:20), final campaign 18/18 runs valid (10-03 21:20 → 10-04 06:22), analysed on one 5-min period per level ([`raw/final/stable/`](raw/final/stable/comparison.md)); [results.md](results.md) written.**

The method is the one of tasks 01 and 03 ([03 tests.md](../03-java-native/tests.md)): an open-model load test per variant at fixed request rates, fresh processes per run, interleaved runs, and analysis on one stable 5-minute period per load level. This document repeats what a reader needs and lists what is different for Go.

## 0. Questions and sources of truth

| Question | Answered by | Source of truth |
|---|---|---|
| Do native and agent produce the same traces? | Trace capture + comparison (§2) | OTLP JSON of one request per method, `tracetool.py compare` |
| CPU cost of native vs agent vs baseline | Final campaign (§7) | App cgroup `cpu.stat usage_usec` in the analysis period ÷ delivered requests |
| Memory cost | Final campaign | RSS (`VmRSS`), cgroup `memory.current` / anon, Go heap from `gctrace` |
| Latency cost | Final campaign | k6 `grpc_req_duration`, per-minute windows of the measure phase |
| Startup cost | Every run | Time from process start to the first successful `ListProducts`, cgroup CPU and RSS at that moment |
| Both traced variants exported every span | Every run | Collector `otelcol_receiver_accepted_spans` ÷ all requests sent (expected 2.000) |
| Side costs | Every run | PostgreSQL and k6 CPU (same work in every variant; they show that the load was the same) |

## 1. Method

As in task 03 ([03 tests.md §1](../03-java-native/tests.md#1-method)):
- **k6 constant arrival rate** (open model): requests start at a fixed rate whatever the response time. Queueing shows up as latency, not as fewer requests;
- **fresh processes per run**: app, PostgreSQL and the collector are restarted for every run. Warmup (discarded) + measure, one continuous k6 scenario;
- **same request rates for all variants**, so the difference in CPU, memory and latency at that rate is the overhead;
- **interleaved runs**: baseline → native → agent at each level and repetition;
- **one analysis period per load level** (§8).

Go-specific points:
- Go compiles ahead of time, so there is no JIT warmup. The 15-minute warmup is kept anyway (user decision: same layout as task 03). It also covers PostgreSQL's caches and the Go GC reaching a steady heap size;
- CPU per request **depends strongly on the load** in Go. At low rates, idle scheduler threads spin while looking for work and add CPU per request (smoke: 0.51 ms/req at 2,000 req/s; calibration: 0.13 ms/req at 22,000 req/s). Overhead is therefore always compared at the **same** rate, never across rates.

## 2. Functional test: trace equivalence (done 2026-10-03)

Acceptance criterion (status.md, as task 03): native and agent must write the same traces, **≥ 90% similarity of attribute keys and ≥ 80% of attribute values** on every request of the mix.

| Step | What | Result |
|---|---|---|
| 2.1 | Capture the agent's traces for each method (`capture.sh agent`) | 2 spans per request: gRPC server + `SELECT` client; 6 + 7 attributes, 12 resource attributes |
| 2.2 | Native with `otelgrpc` v0.70.0 + `otelsql` v0.43.0 (configured) | DB span 100%; server span keys 59% (newer RPC conventions) → requests at **79.5% keys: rejected** |
| 2.3 | Replace `otelgrpc` with a hand-written stats handler with the agent's attributes (fallback decided by the user) | span trees identical |
| 2.4 | Compare (`tracetool.py compare`) | **Accepted: keys 100%, values 100%** on all 3 methods |

Details, code and snapshots: [setup.md §2–§3](setup.md#3-trace-equivalence-agent-vs-native). Re-run: `traces/capture.sh <agent|native> <dir>`, then `tracetool.py compare`.

**Under load** (smoke test, §4): spans accepted by the collector ÷ requests = **2.000** for both native and agent.

## 3. Variants

| Variant | Binary | Environment beyond the common one (bench.env) | Measures |
|---|---|---|---|
| `baseline` | `pc-baseline` (`perf-baseline`) | none | Reference |
| `native` | `pc-native` (`perf-native`) | `OTEL_*` (same as agent) | Cost of OpenTelemetry **written into** the source |
| `agent` | `pc-agent` (`perf-baseline` + otelc) | `OTEL_*` | Cost of OpenTelemetry **injected at compile time** |

Diagnostic variants (only if needed after the final campaign):
- `*-noexport`: spans created, export off;
- `*-off`: `OTEL_SDK_DISABLED=true`, i.e. the instrumented code without an SDK.

## 4. Smoke test (done 2026-10-03 14:03–14:08)

[`smoke.sh`](scripts/smoke.sh): 3 variants × 2,000 req/s, 30 s warmup + 60 s measure (vCPU layout of that time: k6 on 4 vCPUs).

| Variant | Delivered req/s | App cores | CPU ms/req | p50 ms | p99 ms | RSS MB | Spans/req |
|---|---|---|---|---|---|---|---|
| baseline | 2,000 | 1.03 | 0.513 | 0.54 | 0.74 | 22.7 | 0 |
| native | 2,000 | 1.11 | 0.555 | 0.57 | 0.82 | 30.4 | 2.000 |
| agent | 2,000 | 1.12 | 0.559 | 0.57 | 0.81 | 31.5 | 2.000 |

No failures and no dropped requests. GC: about 11–14 cycles per second (heap goal 5–8 MB). Pipeline checked: samplers, host sampler, collector span count, startup probe.

**Finding:** k6's gRPC client needs about as much CPU per request as the service (1.1 cores at 2,000 req/s). k6 was moved from 4 to **7 vCPUs** (7–13), PostgreSQL to 4–5 and the collector to 6 (it needs ~0.01 cores). The app keeps vCPUs 0–3 (as in tasks 01–03).

## 5. Calibration: max throughput

[`calibrate.sh`](scripts/calibrate.sh): baseline, closed loop (k6 `constant-vus`), 60 s warmup + 60 s measure per step, 16 → 256 VUs. Max = the best delivered rate. For each step the CPU of the app, PostgreSQL and k6 shows what limits the throughput: the app's 4 vCPUs should be the limit, not k6 or PostgreSQL.

### 5.1 Result (2026-10-03 14:09–14:20)

| VUs | Delivered req/s | p50 ms | p99 ms | App cores (of 4) | PostgreSQL cores (of 2) | k6 cores (of 7) |
|---|---|---|---|---|---|---|
| 16 | 22,242 | 0.56 | 1.57 | 2.80 | 1.41 | 4.43 |
| 32 | 34,629 | 0.69 | 2.34 | 3.10 | 1.60 | 5.34 |
| 64 | 38,781 | 1.32 | 4.54 | 3.15 | 1.75 | 5.82 |
| 128 | **39,240** | 2.73 | 9.46 | 3.17 | 1.76 | 6.15 |
| 256 | 38,498 | 5.25 | 21.25 | 3.17 | 1.71 | 6.43 |

**Max = 39,000 req/s** (rounded). Final levels: 60% = **23,400**, 40% = **15,600**, 20% = **7,800 req/s** (`scripts/max_rps`).

What limits the throughput: above 64 VUs only latency grows. Neither the app (3.17 of 4 cores) nor k6 is at its limit. PostgreSQL runs at ~1.75 of its 2 vCPUs, and requests wait for the 64 database connections, so the plateau is the database side, not the app's CPU. That is acceptable for setting the levels (they are fractions of the system's capacity, as in tasks 01–03), and the gate (§6) checks that the heaviest level has headroom for the traced variants.

The app's CPU per request falls as the load rises (0.126 ms at 22k, 0.081 ms at 39k req/s; 0.51 ms at 2,000 req/s in the smoke test): Go's scheduler and network poller work in larger batches when busy. Overhead is therefore compared only at equal rates.

## 6. Gate (before the final campaign)

A short interleaved check at the heaviest final level (60%), 3 variants × 1, 300 s warmup + 180 s measure ([`gate-then-final.sh`](scripts/gate-then-final.sh), [`gate.py`](scripts/gate.py)). The final campaign starts automatically only if every condition holds:

| Condition | Why |
|---|---|
| Every run delivered the load: no failed requests, dropped ≤ 0.5% | open model works, no saturation |
| Traced variants: spans per request 2.000 ± 0.005 | every span exported, no queue drops |
| App CPU < 3.6 cores (of 4) in every variant | headroom: the heaviest level must not saturate the app |
| PostgreSQL < 1.8 cores (of 2) and k6 < 6.3 cores (of 7) | the load generator and the database are not the bottleneck |
| Native and agent p99 ≤ 3 × baseline p99 | no queueing in a traced variant |

If the gate fails, the campaign is not started, and the cause is diagnosed (§10).

#### Gate with the affinity (2026-10-03 20:56–21:20): ✅ pass

| 23,400 req/s | App cores | CPU ms/req | p99 ms | RSS MB | Spans/req |
|---|---|---|---|---|---|
| baseline | 2.91 | 0.1246 | 3.87 | 37.0 | 0 |
| native | 3.22 | 0.1378 (+10.6%) | 5.68 | 44.3 | 2.000 |
| agent | 3.24 | 0.1386 (+11.2%) | 5.13 | 45.5 | 2.000 |

The final campaign started automatically after it ([`raw/gate/`](raw/gate/)).

#### Gate check without the affinity (2026-10-03 14:22–14:46): ✅ pass

Run as a check only ([`gate.sh`](scripts/gate.sh)) while the affinity was lost (D5). Raw: [`raw/gate/`](raw/gate/).

| 23,400 req/s | App cores | CPU ms/req | p50 ms | p99 ms | RSS MB | PostgreSQL cores | k6 cores | Spans/req |
|---|---|---|---|---|---|---|---|---|
| baseline | 2.91 | 0.1243 | 0.56 | 3.04 | 33.7 | 1.49 | 5.09 | 0 |
| native | 3.23 | 0.1383 (+11.3%) | 0.70 | 5.53 | 44.2 | 1.48 | 5.15 | 2.000 |
| agent | 3.24 | 0.1384 (+11.3%) | 0.67 | 5.20 | 45.5 | 1.47 | 5.15 | 2.000 |

No failed requests; dropped 0.01–0.02% of 4.2 M (limit 0.5%). The gate is repeated with the affinity on, directly before the final campaign.

## 7. Final campaign (done 2026-10-03 21:20 – 2026-10-04 06:22)

[`final.sh`](scripts/final.sh), chained after the gate. Runs are written to `/opt/perf/runs/t04/final/`, results to `raw/final/`.

| Parameter | Value | Same as task 03 |
|---|---|---|
| Variants | baseline, native, agent | ✅ |
| Levels | 60 → 40 → 20% of the calibrated max 39,000 = **23,400 / 15,600 / 7,800 req/s**, heaviest first | ✅ |
| Repetitions | 2 at every level | ✅ |
| Warmup / measure | 900 s / 900 s, 60 s latency windows | ✅ |
| Order | interleaved: baseline → native → agent per level and repetition | ✅ |
| Diagnostics | `DIAG=1` (host per-CPU data) | ✅ |
| Runs / duration | 3 variants × 3 levels × 2 = **18 runs, ~9.5 h** | ✅ |

Environment checklist before the start (`wsl-bench-env` skill, procedure B):
- only `Ubuntu-24.04-go` running;
- NAT mode, clock skew 0;
- High performance power plan, `vmmemWSL` affinity `0x55555555` (set 2026-10-03 13:55, no VM restart since);
- keep-alive running;
- WSL can start Windows programs (`/proc/sys/fs/binfmt_misc/WSLInterop`), so `host.csv` is filled.

Result: 18 of 18 runs valid: no failed requests, dropped ≤ 0.13%, 2.000 spans per request in every traced run, every run flat. Analysis periods: 20% r1 min 0–5, 40% r2 min 1–6, 60% r1 min 7–12 ([`windows.md`](raw/final/stable/windows.md)). One anomaly (agent, 60%, r2: heap and p99 grew during the run), not selected; results.md §8.

Progress: `wsl -d Ubuntu-24.04-go -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/04-golang/scripts/progress.sh`.

## 8. Analysis and success criteria

**Analysis period** (rule of task 03, [03 tests.md §8](../03-java-native/tests.md#8-analysis-and-success-criteria)):
- per load level, in each repetition, find the continuous 5-minute period with the least CPU fluctuation. Candidates start on a k6 1-minute boundary inside the measure window; the score is the coefficient of variation of 10 s CPU buckets in the worst run of the repetition;
- a candidate must have flat RSS (10 s means within 10 MB) and normal RSS (within 30 MB of the variant's median level);
- keep the better repetition's period. Only these periods, one per load level, are used for every metric, and the charts shade them;
- charts show tolerances as error bars on every point.

Per run, in the analysis period:
- **CPU**: app cores, CPU per request (ms), CPU per span for the traced variants ((variant − baseline) / 2);
- **Memory**: RSS, cgroup anon memory, Go heap (from `gctrace`: heap at GC start/end, goal), threads;
- **Latency**: p50, p90, p99, max (mean of the per-minute k6 values);
- **GC**: cycles per second, GC CPU (from `gctrace`);
- **Startup**: time to the first successful request, CPU and RSS at that moment;
- **Spans per request** exported;
- **PostgreSQL and k6 CPU** (equal across variants = equal load).

**Flatness criterion** (unchanged): in the measure window, ≥ 95% of 10 s CPU buckets lie within ±10% of the run's mean, and |trend| ≤ 5%.

**Questions the results answer:**
1. Native vs baseline: the cost of tracing written into a Go service.
2. Agent vs baseline: the cost of compile-time instrumentation.
3. Agent vs native at identical span output: the cost of the compile-time mechanism and its own instrumentation code (runtime GLS, hooks, `Instrumented()` lookups, no-op metrics). These are expected to be small per request. Binary size and memory are expected to differ.
4. Comparison with Java (tasks 01, 03) and .NET (task 02): the cost per span.

## 9. Time plan

| Step | Duration |
|---|---|
| Calibration | ~12 min |
| Gate | ~25 min |
| Final campaign | ~9.5 h |
| Analysis, charts, results.md | after the campaign |

## 10. Debug log

| # | Date | Problem | Fix |
|---|---|---|---|
| D1 | 10-03 | otelc's auto-pin runs `go mod tidy`, which fails offline on checksum-DB lookups | `GOSUMDB=off` for offline builds (modules were verified when prefetched online) |
| D2 | 10-03 | The startup probe reported ~1,070 ms: after a refused connection, a gRPC channel waits ~1 s (reconnect backoff) | `pcprobe wait` opens a fresh connection per attempt |
| D3 | 10-03 | systemd `StandardOutput=file:` appends, so a re-used log file kept old lines | `truncate:` |
| D4 | 10-03 | k6's gRPC client CPU ≈ app CPU per request (smoke) | k6 7 vCPUs, PostgreSQL 2, collector 1 (§4) |
| D5 | 10-03 | **The WSL VM shut down when idle** between commands (13:59:10; new `vmmemWSL` 13:59:33), although `wsl-keepalive` (a systemd unit) was running: systemd units don't count as activity. The affinity set at ~13:55 was lost, so the smoke test (§4) and calibration (§5) ran **without** the one-vCPU-per-core affinity | A hidden Windows-side `wsl.exe … sleep infinity` session holds the VM ([`chain-after-affinity.ps1`](scripts/chain-after-affinity.ps1)). The affinity is re-applied (UAC, user) before the gate → final chain; the final campaign starts only after the affinity is confirmed (`0x55555555`). The calibrated max is kept: the levels are fractions of it, and the gate re-checks headroom with the affinity on |
| D6 | 10-03 | First gate start: k6 refused the scenario: `preAllocatedVUs` = rate/20 = 1,170 > `maxVUs` 1,000; run-one.sh didn't notice | `preAllocatedVUs` = rate/100 (10x the ~1 ms steady state), `maxVUs` ≥ 2× that; run-one.sh fails when k6 writes no summary |

## 11. Diagnostics after the final campaign (user request 2026-10-04)

| # | Question | Variant / runs | Expected answer |
|---|---|---|---|
| D1 | How much does the choice of gRPC instrumentation matter? Native in the final uses a lean hand-written stats handler (F1); a typical developer would use `otelgrpc` with defaults | `native-otelgrpc` (branch `perf-native-otelgrpc` `6e576c3`: only the gRPC handler differs from native, `otelgrpc` v0.70.0 defaults). Traces: same 2 spans, newer RPC attribute names (79.5% keys vs agent, [`raw/traces/snapshot-GetProduct-otelgrpc.md`](raw/traces/snapshot-GetProduct-otelgrpc.md)) | CPU per request native-otelgrpc vs native at 60/40/20% |
| D2 | Is the final's agent r2 anomaly at 60% (heap 11 → 15 MB, p99 drifting to 15.7 ms) a property of the agent or chance? | agent at 60% repeated twice more, interleaved with baseline and native | does heap/p99 drift reappear in agent runs (and not in native)? |

Layout ([`scripts/diag.sh`](scripts/diag.sh)): `diag-60` = 60% × {baseline, native, agent, native-otelgrpc} × 2 (8 runs); `diag-low` = 40%, 20% × {baseline, native, native-otelgrpc} × 1 (6 runs). 15 + 15 min per run, interleaved, `DIAG=1`; ~7 h. Analysis: the analysis-period rule per campaign (`stable-window.sh`), plus the whole-window drift check of heap and p99 for D2.

### 11.1 Interim result: diag-60 (2026-10-04 12:43–16:45), whole measure window

| 23,400 req/s | CPU ms/req | p99 ms | RSS MB | Live heap, first → last 200 GCs of the measure window, MB |
|---|---|---|---|---|
| baseline r1 / r2 | 0.1252 / 0.1257 | 3.05 / 3.15 | 35.9 / 35.6 | 6.2→6.4 / 6.1→6.7 |
| native r1 / r2 | 0.1393 / 0.1393 | 5.32 / 5.69 | 46.6 / 47.2 | 9.1→9.7 / 9.3→10.2 |
| agent r1 / r2 | 0.1394 / 0.1393 | 5.56 / 5.67 | 48.2 / 49.0 | 8.9→10.6 / 9.0→10.3 |
| native-otelgrpc r1 / r2 | 0.1389 / 0.1402 | 5.92 / 7.86 | 48.1 / 57.2 | 9.3→10.0 / 12.8→13.4 |

- **D1:** `otelgrpc` with defaults costs the same CPU as the hand-written handler (−0.3% / +0.6%).
- **D2:** the final's agent anomaly did not reappear in two new agent runs. A similar high-heap, high-p99 run occurred in `native-otelgrpc` r2, so it is not specific to the agent.

No failed runs. **diag-low (40%, 20%) was stopped at the user's request (2026-10-04 16:48) during its first run; it has no data.** D1 therefore has results at 60% only.

