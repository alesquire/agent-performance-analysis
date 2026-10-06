# Results: baseline vs native OpenTelemetry vs zero-code agent (Python)

Task: [plan/05-python/task.md](../../plan/05-python/task.md). Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Status: [plan/05-python/status.md](../../plan/05-python/status.md).

## 1. Summary

**Question:** a Python service can be traced in two ways:
- **natively**, with the OpenTelemetry SDK set up in the code and the instrumentation libraries applied explicitly;
- by the **zero-code agent** `opentelemetry-instrument`, which loads the SDK and patches the libraries when the interpreter starts, without code changes.

Both use **the same instrumentation libraries** (FastAPI, SQLAlchemy, asyncpg from opentelemetry-python-contrib 0.66b0) and the same SDK 1.45.0. They produce the same traces: 10.9 spans per request, 100% value similarity; the only difference is the agent's resource attribute `telemetry.auto.version` ([setup.md §3](setup.md#3-trace-equivalence-agent-vs-native)). What does each cost compared with the untraced service?

The service is a PetClinic REST API written for this study (FastAPI + SQLAlchemy async + asyncpg + PostgreSQL), served by gunicorn with 4 worker processes on 4 vCPUs. The load is k6 at a constant rate with a new connection per request: **20/40/60% of the agent's maximum** (1,840 req/s), i.e. 368 / 736 / 1,104 req/s; the baseline alone could do 3,480 req/s ([tests.md §5](tests.md#5-calibration-max-throughput)).

**How the numbers are taken:** each level was run twice, baseline → native → agent back to back. In each repetition the best 5-minute period was found (CPU as steady as possible in all three runs, memory flat and normal); the better repetition's period was kept. **Only these three periods are used for every metric** (§9; rule of tasks 03–04).

| vs. baseline | 20% load (368 req/s) | 40% load (736 req/s) | 60% load (1,104 req/s) |
|---|---|---|---|
| Period used | repetition 1, minutes 1–6 | repetition 1, minutes 9–14 | repetition 1, minutes 0–5 |
| **CPU per request, native** | **+0.78 ms (+54.4%)** | **+0.79 ms (+54.8%)** | **+0.82 ms (+58.7%)** |
| **CPU per request, agent** | **+0.86 ms (+59.7%)** | **+0.88 ms (+60.9%)** | **+0.91 ms (+65.0%)** |
| agent vs native | **+3.5%** | **+4.0%** | **+4.0%** |
| CPU per span (10.9 spans/request), native / agent | 72 / 79 µs | 72 / 80 µs | 75 / 84 µs |
| **RAM (Σ PSS, 5 processes), native** | **+46 MB (+17%)** | **+51 MB (+19%)** | **+48 MB (+17%)** |
| **RAM (Σ PSS), agent** | **+34 MB (+13%)** | **+50 MB (+18%)** | **+48 MB (+17%)** |
| Σ RSS (shared pages counted per process), native / agent | +42 / +90 MB | +48 / +95 MB | +48 / +96 MB |
| Latency p50, native / agent | +0.50 / +0.56 ms (+31% / +34%) | +0.61 / +0.66 ms (+37% / +40%) | +0.69 / +0.76 ms (+41% / +46%) |
| Latency p99, native / agent | +6.6 / +6.9 ms (×3.8 / ×3.9) | +7.8 / +7.5 ms (×4.0 / ×3.9) | +7.9 / +8.0 ms (×3.7 / ×3.8) |

| Startup (the 3 analysed runs per variant) | baseline | native | agent |
|---|---|---|---|
| Time to first response | 347 ± 9 ms | 498 ± 47 ms (+151) | 595 ± 22 ms (+248) |
| CPU during startup (all processes) | 980 ms | 1,368 ms (+388) | **736 ms (−244)** |
| Σ PSS after startup | 256 MB | 284 MB (+28) | **212 MB (−43)** |

![Overhead of native and agent vs request rate](images/06-overhead-vs-rate.png)

**In one sentence:** with the same spans and the same instrumentation libraries, **the agent costs about what native tracing costs, plus ~4% CPU**, and **tracing a Python service is expensive**:
- **CPU:** native +54–59% per request, agent +60–65%; the agent needs a steady **+0.08–0.09 ms per request (+3.5–4.0%) more than native**, in every level and both repetitions (§4). About **72–84 µs per span**, roughly 10× Java, .NET and Go;
- **memory:** +46–51 MB (native) and +34–50 MB (agent) for the 5 processes. Where the memory sits differs: the agent's gunicorn master holds the SDK and the libraries (+37 MB) and the workers share them, so the totals end up equal (§5);
- **latency:** p50 +0.5–0.8 ms (+31–46%), p99 ×4 (+7–8 ms), the same for both;
- **startup:** the agent starts later (+0.25 s) but uses **less** CPU and memory than even the baseline, because it imports the libraries once in the master before the fork (§7).

**Two harness lessons** (§10): FastAPI 0.142's built-in telemetry doubles every export when an OTLP endpoint variable is set, and k6's keep-alive connections all landed on one gunicorn worker. Both were found before the campaign and fixed without code changes.

**Data quality:** in their periods all 9 analysed runs are flat in the strict form (every 10 s CPU bucket within ±10% of the mean; worst-run CPU CV 0.42–0.68%); memory changes ≤ 1.1 MB. No request failed; 0–2 dropped requests per run; every span was exported (10.897–10.902 per request in every traced run). PostgreSQL CPU per request and k6 CPU are equal across variants (±5%), so the load was the same.

---

## 2. The variants: what exactly was compared

All variants are the same Python code with the same database, load and machine. They differ only in **whether** traces are produced and **how** the tracing gets into the process:

| Variant | How tracing gets in | Spans made by | SDK | Traces vs agent |
|---|---|---|---|---|
| **baseline** | none | – | – (FastAPI's built-in telemetry is off without an SDK provider) | no traces |
| **agent** | `opentelemetry-instrument gunicorn …`: `sitecustomize` sets up the SDK from `OTEL_*` and patches the libraries **in the gunicorn master, before the workers are forked**. 13 instrumentors installed by `opentelemetry-bootstrap`, the 10 that produce no spans here disabled (user decision) | contrib fastapi (+asgi), sqlalchemy, asyncpg | SDK 1.45.0, OTLP http/protobuf, batch 512 / 5 s | reference |
| **native** | `petclinic/otel.py` (~30 lines) + 2 lines in `main.py`: SDK set up and the same 3 instrumentors applied **in each worker** when it imports the app | the same 3 libraries, same versions | the same | **same spans and values**; keys 91% (one resource attribute) |

**Equivalence:** the traces (output) are the same, and so is the instrumentation code that runs per request. This is the situation of Java in task 03 (same library, different delivery), not that of Go in task 04 (different code). What remains different is only the delivery: where the SDK starts (master vs worker), how the libraries are patched (class-level at interpreter start vs on the one app and engine), and the launcher and distro.

## 3. What was measured

| | |
|---|---|
| Service | PetClinic REST API (read endpoints of spring-petclinic-rest) on FastAPI 0.142, SQLAlchemy 2.0 async, asyncpg; CPython 3.14.8; gunicorn + 4 uvicorn workers |
| Database | PostgreSQL 18.6 in the same VM on vCPUs 4–5, spring-petclinic-rest data |
| Load | k6, open model, 6 read endpoints (task 02 mix), new TCP connection per request; 368 / 736 / 1,104 req/s; 15 min warmup + 15 min measure per run |
| Runs | 3 variants × 3 levels × 2 repetitions = 18, interleaved, fresh processes per run |
| CPU | app cgroup (all 5 processes) ÷ delivered requests |
| Memory | **Σ PSS** over the master and 4 workers (shared pages split between the processes that map them), Σ RSS, cgroup anonymous memory |
| Latency | k6 `http_req_duration`, mean of the per-minute p50 / p99 in the period |
| Startup | process start → first HTTP 200; CPU and Σ PSS 1 s later (all workers loaded) |

## 4. CPU

![CPU](images/02-cpu.png)

| CPU per request, ms | 368 req/s | 736 req/s | 1,104 req/s |
|---|---|---|---|
| baseline | 1.440 | 1.440 | 1.403 |
| native | 2.222 (+0.782) | 2.228 (+0.788) | 2.225 (+0.823) |
| agent | 2.300 (+0.860) | 2.316 (+0.877) | 2.314 (+0.911) |
| agent − native | +0.078 (+3.5%) | +0.088 (+4.0%) | +0.089 (+4.0%) |
| repetition 2 (not analysed): agent − native | +0.098 (+4.4%) | +0.076 (+3.4%) | +0.077 (+3.4%) |

**How the two differ:** the agent is consistently 3.4–4.5% more expensive per request than native, at every level and in both repetitions; the run-to-run noise is < 1%. Latency follows (p50 +0.05–0.07 ms). The CPU user share is the same (86–88%), so the difference is in Python code, not in the kernel.

**Why the agent costs more, although the per-request instrumentation code is the same** (not measured further; candidates, each plausible at ~8 µs per span):
- **Class-level patching:** the agent patches `FastAPI` itself and SQLAlchemy's `create_engine` / asyncpg's classes at interpreter start, so the app class is the instrumentor's subclass and every engine is wrapped; native instruments the one app object and one engine. The wrapper chains per call can differ slightly.
- **State inherited through fork:** the agent's TracerProvider, batch processor and patched modules are created in the master; in the workers they live in copy-on-write pages, which reference counting keeps dirtying (§5 shows those pages being copied). Native creates everything in the worker.
- **Distro configuration:** the agent's SDK is configured by the distro's configurator (resource, id generator, sampler from the environment), native's by explicit constructors. Equal output, but not necessarily identical objects.

**Why Python tracing costs so much more than in other runtimes:** ~75–84 µs per span vs 6–13 µs in Java, .NET and Go (§11). Each span is created, filled with 2–13 attributes, ended, queued, encoded to protobuf and sent, all in interpreted Python code (the protobuf serialisation itself is C). The baseline request costs only ~1.4 ms, of which most is FastAPI, Pydantic and SQLAlchemy work; 10.9 spans add ~0.8 ms on top. The exporter thread's share is small: with spans created but not exported (diagnostic at 600 req/s, tests.md D4) the overhead was ~60% of the full one (1.77 vs 2.09 ms per request, baseline 1.34 ms); export adds the other ~40%.

The overhead grows slightly with load (+54% → +59% native): the baseline itself gets cheaper per request at higher load (1.44 → 1.40 ms, more work per event-loop wake-up), the span cost does not.

## 5. Memory

![Memory](images/03-memory.png)

| Σ over 5 processes, MB | 368 req/s | 736 req/s | 1,104 req/s |
|---|---|---|---|
| PSS baseline | 269 | 274 | 278 |
| PSS native | 316 (+46) | 325 (+51) | 326 (+48) |
| PSS agent | 303 (+34) | 324 (+50) | 326 (+48) |
| RSS summed: baseline / native / agent | 369 / 411 / 459 | 370 / 417 / 465 | 371 / 418 / 467 |
| cgroup anonymous: baseline / native / agent | 249 / 295 / 283 | 254 / 304 / 304 | 258 / 305 / 305 |

**Where the memory sits** (end of the 1,104 req/s run, per process, MB):

| | master RSS / PSS | each worker RSS / PSS | Σ PSS |
|---|---|---|---|
| baseline | 30 / 19 | 85 / 65 | 279 |
| native | 30 / 19 | 97 / 77 (+12) | 327 |
| agent | **82 / 56 (+37)** | 97 / **68** (+3) | 328 |

![Memory breakdown](images/07-memory-breakdown.png)

**How the two differ:**
- **native** adds ~12 MB to each worker (SDK, exporter, 3 instrumentation packages, the span queue) and nothing to the master: +46–51 MB in total.
- **the agent** loads the SDK, the instrumentors **and the libraries they patch** (FastAPI, Starlette, Pydantic, SQLAlchemy, asyncpg) into the master before the fork. The master grows from 30 to 82 MB RSS, although it never serves a request. The workers inherit these pages, so each worker's own share is smaller (PSS 68 MB). Summed PSS ends up the same as native's at 736 and 1,104 req/s.
- **Σ RSS is misleading for a pre-fork server:** it counts the shared pages once per process and shows the agent +48 MB above native, while PSS shows them equal.
- **Shared pages turn private over time.** At 368 req/s the agent's PSS is 12 MB below native's; at 736 and 1,104 req/s the difference is gone. Python writes reference counts into every object it touches, so each page the workers use gets copied (copy-on-write). The busier the workers, the more of the inherited memory becomes private. The agent's memory advantage at low load is therefore temporary.
- File-backed memory (interpreter, `.so` modules) is 20 MB in every variant: the extra memory is all heap.

## 6. Latency

![Latency](images/01-latency.png)

| ms | 368 req/s | 736 req/s | 1,104 req/s |
|---|---|---|---|
| p50 baseline / native / agent | 1.62 / 2.12 / 2.18 | 1.68 / 2.29 / 2.34 | 1.67 / 2.36 / 2.43 |
| p90 baseline / native / agent | 1.91 / 2.57 / 2.64 | 2.01 / 3.07 / 3.11 | 2.15 / 3.47 / 3.64 |
| p99 baseline / native / agent | 2.35 / 8.93 / 9.21 | 2.60 / 10.35 / 10.10 | 2.89 / 10.75 / 10.92 |

- **p50:** +0.5–0.8 ms, the extra CPU of the request itself (each worker handles its requests one at a time between awaits, so the span work is on the request's path).
- **p99:** ×4 (+7–8 ms), **already at the lowest load**, and nearly flat with load: not queueing from CPU saturation (the app uses 0.8–2.6 of 4 cores) but pauses inside a worker. The most likely cause is the export: every ~512 spans the worker's export thread encodes a batch to protobuf and sends it; while it holds the GIL, the worker's event loop waits, and so do the requests in flight on that worker.
- **Agent vs native:** the same within noise at p99; p50 +0.05–0.07 ms (the agent's +4% CPU).

## 7. Startup

![Startup](images/04-startup.png)

| (3 analysed runs; all 18 runs in brackets) | baseline | native | agent |
|---|---|---|---|
| Time to first response, ms | 347 ± 9 (382 ± 41) | 498 ± 47 (507 ± 35) | 595 ± 22 (556 ± 50) |
| CPU, all processes, ms | 980 ± 7 (1,025) | 1,368 ± 68 (1,393) | **736 ± 20 (705)** |
| Σ PSS, MB | 256 | 284 | **212** |
| Σ RSS, MB | 357 | 385 | 428 |

- **native:** each of the 4 workers imports the SDK, exporter and instrumentation packages itself: +0.4 s CPU, +0.15 s to the first response, +28 MB.
- **agent:** the master imports the SDK, the instrumentors and the patched libraries **once**, before the fork; the workers inherit them and import only the app's own modules. Total CPU is therefore **lower than the baseline's** (the baseline's 4 workers each import FastAPI, SQLAlchemy and Pydantic), and so is PSS (shared pages). The first response comes later (+0.25 s), because that import runs serially in the master before any worker exists. This is the effect of gunicorn's `--preload`, which the agent gets as a side effect.

## 8. Why the agent costs (almost) the same as native here

1. **Same code per request.** Both use the same contrib instrumentation packages in the same versions; the agent is only a different way to load them. The spans and their attributes are identical.
2. **The agent was limited to what produces spans** (user decision): the 10 other instrumentors installed by `opentelemetry-bootstrap` (asyncio, threading, logging, …) were disabled. With them, the agent would patch more of the runtime than native does.
3. **What remains is delivery:** ~4% CPU (§4), a larger master and a different split of memory between master and workers (§5), a later but cheaper startup (§7).

## 9. Analysis period and reproducibility

Periods chosen by [`pickwindow.py`](scripts/pickwindow.py) ([`raw/final/stable/windows.md`](raw/final/stable/windows.md)):

| Level | Chosen | Worst-run CPU CV | Memory change in period | Other repetition |
|---|---|---|---|---|
| 368 req/s | r1, min 1–6 | 0.68% | 1.1 MB | r2, min 0–5, CV 0.97% |
| 736 req/s | r1, min 9–14 | 0.50% | 0.5 MB | r2, min 0–5, CV 0.52% |
| 1,104 req/s | r1, min 0–5 | 0.42% | 0.6 MB | r2, min 2–7, CV 0.62% |

All 11 candidate periods in every repetition had flat and normal memory; no run was an outlier (every run's Σ RSS within 30 MB of its variant's median). The two repetitions agree within 1% on CPU per request (whole measure window, tests.md §7) and within 0.1 ms on p50. The timelines of the analysed runs: [`timeline-20pct.png`](images/timeline-20pct.png), [`timeline-40pct.png`](images/timeline-40pct.png), [`timeline-60pct.png`](images/timeline-60pct.png).

## 10. Harness findings (before the campaign)

Two effects would have distorted the comparison; both were found in the short tests and fixed before the gate (tests.md D2, D4):

- **FastAPI's built-in OpenTelemetry doubles the export.** FastAPI 0.142 ships its own telemetry (`FastAPI(telemetry=...)`, on by default). When `OTEL_EXPORTER_OTLP_ENDPOINT` is set, it adds a second OTLP exporter to the tracer provider that native or the agent already configured: every span was exported twice (21.7 instead of 10.9 per request) in both variants. It can be switched off only in code (`telemetry={"auto_configure": False}`). The benchmark leaves the endpoint variable unset (the SDK default is the local collector). **For users: with FastAPI ≥ 0.142, check that spans are not exported twice.**
- **Keep-alive connections all landed on one gunicorn worker.** With one shared listen socket, the idle worker wins every accept during k6's ramp-up: 46–47 of 50 connections ended on one worker, whatever the variant. A Python worker can use one core, so the traced variants' hot worker saturated (p50 24 ms, p99 ~290 ms at 600 req/s, with 1.3 of 4 cores in use). With a new connection per request, a busy worker doesn't accept, and the load spreads (+0.12 ms CPU per request for connect/accept, in every variant). **For users: a pre-fork Python server behind few long-lived connections (e.g. a proxy's keep-alive pool) can run on one worker; tracing makes that visible.**

## 11. Comparison with tasks 01–04

Same machine, VM and method. Load levels are fractions of each application's maximum; here of the **agent's** maximum, because the traced variants could not reach 60% of the baseline's.

| vs. baseline | Java agent (01) | .NET agent (02) | Java native / agent (03) | Go native / agent (04) | **Python native / agent (this task)** |
|---|---|---|---|---|---|
| Spans per request | 6.15 | 13.66 | 6.15 | 2 | **10.9** |
| CPU per request | +8.8 … +10.7% | +12.2 … +15.1% | +9.5 … +11.0% / +7.9 … +13.6% | +9.3 … +10.8% / +9.5 … +10.7% | **+54 … +59% / +60 … +65%** |
| CPU per span | ~7–8 µs | ~7–9 µs | ~6–9 µs | ~7–13 µs | **~72–84 µs** |
| Memory | +58 … +64 MB RSS | +42 … +59 MB RSS | +17 … +37 / +45 … +73 MB RSS | +10 … +13 / +10 … +14 MB RSS | **+46 … +51 / +34 … +50 MB PSS** (5 processes) |
| Latency p99, 20% → 60% load | +4% → +70% | +27% → +61% | +3% → +29% / +2% → +38% | +12% → +94% / +12% → +82% | **×3.8 → ×3.7 / ×3.9 → ×3.8** |
| Startup | +1.5 s | +0.9 s | +0.4 s / +1.9 s | none | **+0.15 s / +0.25 s** (agent: −0.24 s CPU) |
| Agent vs native | – | – | same CPU; agent ~2× memory, ~5× startup | same | **agent +4% CPU; same memory (more in the master); later but cheaper startup** |

- **Python's span cost is ~10× the other runtimes'.** Span creation, attributes and export run as interpreted Python. With 10.9 spans on a 1.4 ms request, that is +55–65% CPU, where Java, .NET and Go stay near +10%.
- **The agent-vs-native answer sits between Java and Go.** As in Java, both use the same instrumentation library, so the per-request cost is nearly the same (Java: the same; Python: +4%). Unlike Java, the Python agent has no expensive start-up machinery: it patches a few classes instead of rewriting bytecode, and its memory and startup costs are reshuffled between master and workers rather than added.
- **The tail latency cost is higher and appears at any load** (×4 at p99), where the JVM and Go tails grew only near capacity: the export work shares the GIL with the request-handling event loop.

## 12. Limitations

- **One service, one machine, written for this study.** The PetClinic port is small and read-only; its request cost (1.4 ms) is mostly framework work. Services with more own work per request see a smaller relative overhead; the per-span cost (~75–84 µs) is the more portable number.
- **Load levels relative to the agent's maximum** (user decision): the baseline ran at 11–32% of its own capacity. Relative overheads are compared at the same request rate, so this doesn't bias them, but the levels are not the same fraction of capacity as in tasks 01–04.
- **A new TCP connection per request** (user decision, §10): adds ~0.12 ms CPU per request to every variant (included in the baseline), so relative overheads are slightly lower than they would be with balanced keep-alive.
- **Agent limited to the span-producing instrumentors** (user decision). The default `opentelemetry-bootstrap` set also patches asyncio, threading and logging, which would add cost that native doesn't have; not measured.
- **The cause of the agent's +4% CPU is not isolated** (§4 lists candidates); diagnostic runs could separate them.
- **The p99 cause is inferred**, not traced to the instant (§6).
- **Single runs per level in the analysis** (the better repetition); the other repetition agrees within 1% on CPU.
- **All spans sampled and exported**, Python SDK defaults (batch 512, delay 5 s). With sampling, most of the span cost disappears for unsampled requests.

## 13. Recommendations

1. **Choose the Python agent or native tracing by convenience; the cost difference is small** (~4% CPU per request, same memory and latency) as long as both load the same instrumentation libraries. Limit the agent to the instrumentations you need (`OTEL_PYTHON_DISABLED_INSTRUMENTATIONS`); `opentelemetry-bootstrap` installs many more than produce spans.
2. **Budget for tracing in Python much more generously than in Java, .NET or Go:** ~75–85 µs CPU per span, here +55–65% CPU and ×4 p99 for full tracing of a light service. **Sampling** is the main lever; fewer spans per request (e.g. without the per-statement asyncpg spans when SQLAlchemy already traces each statement, or without the ASGI `http send` spans) is the second.
3. **With gunicorn, measure memory as PSS, not summed RSS.** The agent moves memory into the master; summed RSS shows it ~50 MB larger than native, PSS shows them equal.
4. **With FastAPI ≥ 0.142, check that spans are exported once** (§10): set `telemetry={"auto_configure": False}` when another component configures the export, or don't set `OTEL_EXPORTER_OTLP_ENDPOINT`.
5. **Check how connections reach the workers of a pre-fork server** (§10): with few long-lived client connections, one worker can carry almost all the load.

## 14. Data

| What | Where |
|---|---|
| Analysis used (5-min periods) | [`raw/final/stable/`](raw/final/stable/): `comparison.md`, `summary.json/csv`, `windows.md/json`, `flatness.txt`, charts |
| Whole-window reference | [`raw/final/whole-window/`](raw/final/whole-window/) |
| Per-run files (18 runs) | [`raw/final/runs/`](raw/final/runs/): `run.json`, `k6-summary.json`, `samples.csv`, `host.csv`, `host-cpus.csv`, `smaps_rollup.txt` and `proc_status.txt` (every process) |
| Campaign log | [`raw/final/matrix.log`](raw/final/matrix.log) |
| Gate, smoke, calibration | [`raw/gate/`](raw/gate/), [`raw/smoke/`](raw/smoke/), [`raw/calibration/`](raw/calibration/) |
| Traces and comparison | [`raw/traces/`](raw/traces/) (`comparison.md`, `snapshot-owner.md`) |
| Charts used here | [`images/`](images/) |
