# Tests performed: baseline vs native OpenTelemetry vs zero-code agent (Python)

Task: [plan/05-python/task.md](../../plan/05-python/task.md). Environment and instrumentation: [setup.md](setup.md). Results: [results.md](results.md) (after the campaign).

> **Status (2026-10-06 12:17): trace equivalence ✅, smoke ✅, calibration ✅, connection handling fixed (D4), levels 1,104 / 736 / 368 req/s (§5.2); gate ✅ (12:41), final campaign running (≈ 12:41 → 22:30).**

The method is the one of tasks 03 and 04 ([04 tests.md](../04-golang/tests.md)): an open-model load test per variant at fixed request rates, fresh processes per run, interleaved runs, and analysis on one stable 5-minute period per load level. This document repeats what a reader needs and lists what is different for Python.

## 0. Questions and sources of truth

| Question | Answered by | Source of truth |
|---|---|---|
| Do native and agent produce the same traces? | Trace capture + comparison (§2) | OTLP JSON of one request per endpoint, `tracetool.py compare` |
| CPU cost of native vs agent vs baseline | Final campaign (§7) | App cgroup `cpu.stat usage_usec` (all processes) in the analysis period ÷ delivered requests |
| Memory cost | Final campaign | **Σ PSS** of the gunicorn master + workers (primary), Σ RSS, cgroup `memory.current` / anon; end-of-run `smaps_rollup` split into file-backed and anonymous |
| Latency cost | Final campaign | k6 `http_req_duration`, per-minute windows of the measure phase |
| Startup cost | Every run | Time from process start to the first HTTP 200; cgroup CPU, Σ RSS and Σ PSS 1 s later (all workers loaded) |
| Both traced variants exported every span | Every run | Collector `otelcol_receiver_accepted_spans` ÷ all requests sent (expected ≈ 10.9) |
| Side costs | Every run | PostgreSQL and k6 CPU |

## 1. Method

As in tasks 03–04 ([04 tests.md §1](../04-golang/tests.md#1-method)):
- **k6 constant arrival rate** (open model): requests start at a fixed rate whatever the response time. Queueing shows up as latency, not as fewer requests;
- **fresh processes per run**: app, PostgreSQL and the collector are restarted for every run. Warmup (discarded) + measure, one continuous k6 scenario;
- **same request rates for all variants**, so the difference in CPU, memory and latency at that rate is the overhead;
- **interleaved runs**: baseline → native → agent at each level and repetition;
- **one analysis period per load level** (§8).

Python-specific points:
- **4 worker processes** (gunicorn + uvicorn workers), one per app vCPU: a Python process runs Python code on one core at a time (GIL). CPU is the sum over all processes (one cgroup).
- **Memory is summed over 5 processes.** After the fork the workers share pages with the master; PSS splits shared pages between them (setup.md §7). The agent loads the SDK and the instrumentation libraries in the master before the fork, native in every worker after it: PSS shows that difference, summed RSS hides it.
- CPython 3.14 has no JIT by default; the 15-minute warmup (user decision: same layout as tasks 03–04) covers PostgreSQL's caches and the processes reaching a steady heap.
- **k6 opens a new TCP connection for every request** (user decision 2026-10-06, D4). With keep-alive, almost all of k6's connections ended up on one gunicorn worker, and a Python worker can use only one core. With a connection per request, a busy worker doesn't accept new connections, so the load spreads over the 4 workers. Connect + accept cost ~0.12 ms CPU per request, the same in every variant. This differs from tasks 01–04 (keep-alive).
- **Load levels are fractions of the agent's capacity, not the baseline's** (user decision, §5.2): tracing costs ~60% CPU here, so the traced variants could not deliver 60% of the baseline's max.

## 2. Functional test: trace equivalence (done 2026-10-06)

Acceptance criterion (status.md, as tasks 03–04): native and agent must write the same traces, **≥ 90% similarity of attribute keys and ≥ 80% of attribute values** on every request of the mix.

| Step | What | Result |
|---|---|---|
| 2.1 | Capture the agent's traces for each endpoint (`capture.sh agent`), bootstrap's 13 instrumentors | spans only from fastapi (+asgi), sqlalchemy, asyncpg; 8–12 spans per request |
| 2.2 | Disable the 10 instrumentors without spans (user decision Q1) | same traces; only `AsyncPG`, `FastAPI`, `SQLAlchemy` instrumentors active |
| 2.3 | Native with the same 3 instrumentation packages applied in code | span trees identical |
| 2.4 | Compare (`tracetool.py compare`) | **Accepted: keys 91.0–91.4%, values 100%** on all 6 endpoints; the only difference is the resource attribute `telemetry.auto.version` (agent only) |

Details: [setup.md §2–§3](setup.md#3-trace-equivalence-agent-vs-native). Re-run: `traces/capture.sh <agent|native> <dir>`, then `tracetool.py compare`.

**Under load** (smoke test, §4): spans accepted by the collector ÷ requests = **10.88** for both native and agent (expected 10.9 from the mix).

## 3. Variants

| Variant | Code / venv | Environment beyond the common one (bench.env) | Measures |
|---|---|---|---|
| `baseline` | `main` / base.txt | none | Reference |
| `native` | `native` / native.txt | `OTEL_*` (same as agent) | Cost of OpenTelemetry **set up in the code** |
| `agent` | `main` / agent.txt, started by `opentelemetry-instrument` | `OTEL_*` + `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS` | Cost of OpenTelemetry **injected at start** |

Diagnostic variants: `native-noexport`, `agent-noexport` (`OTEL_TRACES_EXPORTER=none`: spans created and ended, no export thread).

## 4. Smoke test (done 2026-10-06 11:15–11:20)

[`smoke.sh`](scripts/smoke.sh) `600`: 3 variants × 600 req/s, 30 s warmup + 60 s measure, affinity on.

| Variant | Delivered req/s | App cores | CPU ms/req | p50 ms | p99 ms | Σ PSS MB | Σ RSS MB | Spans/req |
|---|---|---|---|---|---|---|---|---|
| baseline | 600 | 0.80 | 1.342 | 1.75 | 3.0 | 267 | 366 | 0 |
| native | 600 | 1.26 | 2.106 (+57%) | 24.2 | 221 | 319 | 415 | 10.881 |
| agent | 600 | 1.31 | 2.176 (+62%) | 24.7 | 223 | 277 | 453 | 10.886 |

No failures, 1 dropped request. Pipeline checked: samplers (Σ over 5 processes), host sampler, collector span count, startup probe.

**Findings:**
- the traced variants cost ~1.6× the baseline's CPU per request: far more than in Java, Go or .NET (+8–15%). 10.9 spans per request, and Python code is slow;
- **p50 latency ×14, p99 ×74 at only 1.3 of 4 cores.** Diagnosis (§10 D4): k6's keep-alive connections had landed on one worker, which saturated in the traced variants. The smoke test ran with keep-alive; the campaign uses a new connection per request;
- Σ PSS is lower for the agent than for native (277 vs 319 MB) while Σ RSS is higher: the agent loads OpenTelemetry in the master before the fork, so the workers share those pages.

## 5. Calibration: max throughput

[`calibrate.sh`](scripts/calibrate.sh): closed loop (k6 `constant-vus`), 60 s warmup + 60 s measure per step, fresh app per step. Max = the best delivered rate. The CPU of the app, PostgreSQL and k6 shows what limits the throughput.

### 5.1 Baseline (2026-10-06 11:20–11:32)

| VUs | Delivered req/s | p50 ms | p99 ms | App cores (of 4) | PostgreSQL cores (of 2) | k6 cores (of 7) |
|---|---|---|---|---|---|---|
| 8 | 3,125 | 2.50 | 4.91 | 3.84 | 0.62 | 0.66 |
| 16 | **3,481** | 4.48 | 7.66 | 4.00 | 0.64 | 0.73 |
| 32 | 3,474 | 9.21 | 13.4 | 4.00 | 0.70 | 0.77 |
| 64 | 3,288 | 16.3 | 60.0 | 4.00 | 0.90 | 0.78 |
| 128 | 3,264 | 17.1 | 227 | 4.00 | 0.89 | 0.79 |
| 256 | 3,225 | 17.3 | 533 | 4.00 | 0.88 | 0.80 |

**Baseline max ≈ 3,480 req/s**, limited by the app's 4 vCPUs (4.00 cores from 16 VUs on). PostgreSQL and k6 have plenty of headroom. Raw: [`raw/calibration/`](raw/calibration/).

### 5.2 Agent and the choice of load levels

The rule of tasks 01–04, levels = 60 / 40 / 20% of the **baseline** max, gives 2,088 / 1,392 / 696 req/s. At 2,088 req/s the traced variants would need ~2.15 ms × 2,088 ≈ 4.5 cores, more than the app's 4 vCPUs: they cannot deliver the heaviest level. So the agent's max was calibrated too ([`raw/calibration/`](raw/calibration/)):

| Agent, closed loop | 8 VUs | 16 VUs | 32 VUs | 64 VUs |
|---|---|---|---|---|
| keep-alive (11:33–11:41) | 1,873 | **1,939** | 1,888 | 1,818 |
| new connection per request (12:09–12:15, the campaign's setting) | 1,785 | **1,844** | 1,843 | – |

App at 3.9–4.0 cores in every step; PostgreSQL ≤ 0.6 and k6 ≤ 0.7 cores.

**Levels (user decision 2026-10-06): 60 / 40 / 20% of the agent's max 1,840 req/s (`scripts/max_rps`) = 1,104 / 736 / 368 req/s.** Every variant can deliver every level; the baseline runs at 32 / 21 / 11% of its own max (3,480). Agent max = 53% of the baseline max with a connection per request.

## 6. Gate (before the final campaign)

A short interleaved check at the heaviest final level, 3 variants × 1, 300 s warmup + 180 s measure ([`gate-then-final.sh`](scripts/gate-then-final.sh), [`gate.py`](scripts/gate.py)). The final campaign starts automatically only if every condition holds:

| Condition | Why |
|---|---|
| Every run delivered the load: no failed requests, dropped ≤ 0.5% | open model works, no saturation |
| Traced variants: > 10 spans per request, native and agent within 1% | every span exported, no queue drops |
| App CPU < 3.6 cores (of 4) in every variant | headroom: the heaviest level must not saturate the app |
| PostgreSQL < 1.8 cores (of 2) and k6 < 6.3 cores (of 7) | the load generator and the database are not the bottleneck |
| Every run: no 1-minute window's p99 above 3 × the run's median window p99 | no growing queue (replaces "traced p99 ≤ 3 × baseline p99" of tasks 01–04: with ~60% more CPU per request, traced p99 is legitimately a multiple of baseline's) |
| Native and agent p50 ≤ 3 × baseline p50 | the median request doesn't queue (the smoke test with one hot worker: 14×, fails) |

#### Gate (2026-10-06 12:16–12:41): ✅ pass

| 1,104 req/s | App cores | CPU ms/req | p50 ms | p99 ms | Σ PSS MB | Σ RSS MB | PG cores | k6 cores | Spans/req |
|---|---|---|---|---|---|---|---|---|---|
| baseline | 1.54 | 1.399 | 1.67 | 2.90 | 278 | 370 | 0.29 | 0.57 | 0 |
| native | 2.45 | 2.222 (+58.9%) | 2.35 | 10.75 | 325 | 418 | 0.29 | 0.57 | 10.899 |
| agent | 2.54 | 2.301 (+64.6%) | 2.42 | 10.88 | 325 | 465 | 0.29 | 0.57 | 10.897 |

No failed or dropped requests. The final campaign started automatically ([`raw/gate/`](raw/gate/)).

## 7. Final campaign

[`final.sh`](scripts/final.sh), chained after the gate (unit `bench-campaign`). Runs: `/opt/perf/runs/t05/final/`, results: `raw/final/`.

| Parameter | Value | Same as tasks 03–04 |
|---|---|---|
| Variants | baseline, native, agent | ✅ |
| Levels | 60 → 40 → 20% of the **agent's** max 1,840 = **1,104 / 736 / 368 req/s**, heaviest first | ❌ (fraction of the agent's max, §5.2) |
| Connections | a new TCP connection per request | ❌ (keep-alive before, D4) |
| Repetitions | 2 at every level | ✅ |
| Warmup / measure | 900 s / 900 s, 60 s latency windows | ✅ |
| Order | interleaved: baseline → native → agent per level and repetition | ✅ |
| Diagnostics | `DIAG=1` (host per-CPU data) | ✅ |
| Runs / duration | 3 variants × 3 levels × 2 = **18 runs, ~9.5 h** | ✅ |

Environment checklist before the start (`wsl-bench-env` skill, procedure B): only `Ubuntu-24.04-py` running; NAT mode, clock skew 0; High performance; `vmmemWSL` affinity `0x55555555` (set 11:13, VM not restarted since, hold session running); keep-alive running.

Progress: `wsl -d Ubuntu-24.04-py -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/05-python/scripts/progress.sh`.

## 8. Analysis and success criteria

**Analysis period** (rule of tasks 03–04, [04 tests.md §8](../04-golang/tests.md#8-analysis-and-success-criteria)): per load level, in each repetition, the continuous 5-minute period with the least CPU fluctuation (CV of 10 s CPU buckets in the worst run of the repetition), with flat and normal memory (Σ RSS: 10 s means within 10 MB; within 30 MB of the variant's median); the better repetition's period is kept. Only these periods are used for every metric; charts shade them and show error bars on every point.

Per run, in the analysis period:
- **CPU**: app cores, CPU per request (ms), CPU per span for the traced variants ((variant − baseline) / 10.9);
- **Memory**: Σ PSS (primary), Σ RSS, cgroup anon; end-of-run file-backed and anonymous PSS; threads;
- **Latency**: p50, p90, p99, max (mean of the per-minute k6 values);
- **Startup**: time to the first HTTP 200, CPU and Σ PSS / RSS after it;
- **Spans per request** exported;
- **PostgreSQL and k6 CPU**.

**Flatness criterion** (unchanged): in the measure window, ≥ 95% of 10 s CPU buckets lie within ±10% of the run's mean, and |trend| ≤ 5%.

**Questions the results answer:**
1. Native vs baseline: the cost of tracing set up in a Python service.
2. Agent vs baseline: the cost of zero-code instrumentation.
3. Agent vs native at identical span output and identical instrumentation libraries: the cost of the delivery (launcher, SDK set up before the fork, distro). Expected small for CPU; memory differs in its sharing between processes.
4. Comparison with Java (tasks 01, 03), .NET (task 02) and Go (task 04): the cost per span.

## 9. Time plan

| Step | Duration |
|---|---|
| Agent calibration + latency diagnostics | done |
| Gate | ~25 min |
| Final campaign | ~9.5 h |
| Analysis, charts, results.md | after the campaign |

## 10. Debug log

| # | Date | Problem | Fix |
|---|---|---|---|
| D1 | 10-06 | `opentelemetry-instrumentation-sqlalchemy` 0.66b0 requires `sqlalchemy < 2.1`; the latest SQLAlchemy is 2.1.3, which the agent would silently not instrument | SQLAlchemy pinned to 2.0.54 in every variant |
| D2 | 10-06 | **Every span exported twice** (21.7 spans per request) in both traced variants: FastAPI 0.142's built-in telemetry adds its own OTLP exporter to the existing tracer provider when `OTEL_EXPORTER_OTLP_ENDPOINT` is set (setup.md §2.4) | No endpoint variable; the SDK default `http://localhost:4318` is the collector. 10.88 spans per request afterwards |
| D3 | 10-06 | Baseline calibration finished, but `calibrate.sh` failed on its last lines (no `max_rps` line, `calibration.json` without the closing bracket): the script was edited (new `VARIANT` parameter) while bash was still reading it | Data complete in `calibration.out`; JSON closed by hand. Running scripts are not edited any more |
| D4 | 10-06 | Traced latency ×14 (p50), ×74 (p99) at only 1.3 of 4 cores (smoke) | Diagnosis at 600 req/s, native (runs in `/opt/perf/runs/t05/diag-latency/`): GIL switch interval 0.5 ms, export batch 64, export delay 100 ms, GC off: **no change** (p50 ~24 ms). py-spy: the exporter thread is idle 99.8%. A null exporter (batch processor kept, no encoding/HTTP): p50 7.4 ms; no export: 2.9 ms. Span timings under load: every DB round trip 1.4–2 ms. Per-thread / per-process CPU and `ss`: **46–47 of k6's 50 keep-alive connections were on one worker** (shared listen socket; during the ramp the idle worker wins every accept), in baseline and native alike. Baseline's hot worker (0.74 core) copes; native's (1.00 core = one Python process's limit) saturates and queues. **Fix (user decision): k6 `noConnectionReuse`**: native p50 2.26 ms, p99 10.4 ms (baseline 1.67 / 2.44); costs ~+0.12 ms CPU per request in every variant. Calibration was in a closed loop with all 4 workers busy (4.00 cores), so its max is unaffected; the agent was re-calibrated with the new setting |
| D5 | 10-06 | Gate rule "traced p99 ≤ 3 × baseline p99" does not fit Python (tracing ≈ +60% CPU per request) | Replaced by: no minute's p99 > 3 × the run's median minute (no growing queue) and traced p50 ≤ 3 × baseline p50 (§6) |
