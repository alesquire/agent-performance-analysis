# Results: baseline vs native OpenTelemetry vs compile-time agent (Go)

Task: [plan/04-golang/task.md](../../plan/04-golang/task.md). Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Status: [plan/04-golang/status.md](../../plan/04-golang/status.md).

## 1. Summary

**Question:** a Go service can be traced in two ways:
- **natively**, with OpenTelemetry written into the source;
- by the **compile-time agent** `otelc` v1.1.0, which injects the tracing during `go build` without source changes.

Both variants produce **identical traces**: 2 spans per request (gRPC server + SQL `SELECT`), with 100% attribute-key and 100% attribute-value similarity ([setup.md §3](setup.md#3-trace-equivalence-agent-vs-native)). They use the same OTel Go SDK v1.45.0 and the same SDK setup. What does each cost compared with the untraced service?

The service is `product-catalog` from the OpenTelemetry demo (gRPC + PostgreSQL), on 4 vCPUs. The load is k6 gRPC at a constant rate: 20/40/60% of the 39,000 req/s system maximum.

**How the numbers are taken:** each level was run twice, baseline → native → agent back to back. In each repetition the best 5-minute period was found: CPU as steady as possible in all three runs, RSS flat and normal. The better repetition's period was kept. **Only these three periods are used for every metric** (§9; rule of task 03).

| vs. baseline | 20% load (7,800 req/s) | 40% load (15,600 req/s) | 60% load (23,400 req/s) |
|---|---|---|---|
| Period used | repetition 1, minutes 0–5 | repetition 2, minutes 1–6 | repetition 1, minutes 7–12 |
| **CPU per request, native** | **+0.026 ms (+9.3%)** | **+0.018 ms (+10.5%)** | **+0.014 ms (+10.8%)** |
| **CPU per request, agent** | **+0.026 ms (+9.5%)** | **+0.018 ms (+10.4%)** | **+0.014 ms (+10.7%)** |
| agent vs native | +0.1% | −0.1% | −0.1% |
| CPU per span (2 spans/request), native / agent | 12.9 / 13.1 µs | 8.9 / 8.9 µs | 6.8 / 6.8 µs |
| of the extra CPU: garbage collection | 19% / 20% | 28% / 29% | 52% / 53% |
| **RAM (RSS), native** | **+9.5 MB (+37%)** | **+10.1 MB (+34%)** | **+12.9 MB (+36%)** |
| **RAM (RSS), agent** | **+9.7 MB (+38%)** | **+11.4 MB (+39%)** | **+14.0 MB (+39%)** |
| of which mapped binary, native / agent | +4.2 / +5.4 MB | +4.2 / +5.4 MB | +4.2 / +5.4 MB |
| Go live heap, native / agent | +2.1 / +1.7 MB | +2.8 / +2.9 MB | +3.8 / +3.7 MB |
| Latency p50, native / agent | +0.017 / +0.021 ms (+3% / +4%) | +0.024 / +0.025 ms (+5%) | +0.130 / +0.117 ms (+23% / +21%) |
| Latency p99, native / agent | +0.098 / +0.104 ms (+12%) | +0.77 / +0.76 ms (+56%) | +2.95 / +2.58 ms (+94% / +82%) |

| Startup and size (the 3 analysed runs per variant) | baseline | native | agent |
|---|---|---|---|
| Time to first response | 65 ± 17 ms | 52 ± 5 ms | 53 ± 6 ms |
| CPU during startup | 10.5 ms | 13.4 ms (+2.9) | 14.1 ms (+3.6) |
| RSS at first response | 14.8 MB | 20.1 MB (+5.3) | 21.1 MB (+6.3) |
| Binary size | 18.7 MB | 26.0 MB (+7.3) | 27.7 MB (+9.0) |

![Overhead of native and agent vs request rate](images/06-overhead-vs-rate.png)

**In one sentence:** with the same spans exported, **the compile-time agent costs exactly what native tracing costs**:
- **CPU:** +9–11% per request (+0.014–0.026 ms, ~7–13 µs per span); the two differ by ≤ 0.2%, far below the run-to-run noise;
- **memory:** +10–14 MB RSS, the agent ~1 MB more, almost entirely its larger binary;
- **latency:** the same, growing from +3–4% (p50) at 20% load to +21–23% (p50) and +80–95% (p99) at 60%, where the extra CPU and GC push the service towards saturation;
- **startup:** a few ms of CPU and ~5–6 MB, with no measurable effect on the time to the first response.

**Unlike Java (task 03),** the agent has no fixed-cost penalty in Go: there is no class loading or bytecode transformation at runtime, and everything is compiled ahead of time. What the agent changes in the Go runtime (goroutine-local storage, a hook on every goroutine start, extra hook calls per log record) costs nothing measurable here.

**Which variants:** the main comparison is baseline / native / agent. A fourth variant, `native-otelgrpc` (native with the standard `otelgrpc` library instead of a hand-written gRPC handler), was measured afterwards at 60% load and **costs the same** (§10). §2 explains what exactly differs between the variants.

**Data quality:** in their periods all 9 analysed runs are flat in the strict form (every 10 s CPU bucket within ±10% of the mean; CPU CV 0.2–0.4%). RSS changes ≤ 2.5 MB. No request failed, dropped requests ≤ 0.07%, and every span was exported (2.000 per request in both traced variants). Postgres and k6 CPU are equal across variants (±2%), so the load was the same.

---

## 2. The variants: what exactly was compared

All variants are the same Go service, built from the same source, with the same database, load and machine. They differ only in **whether** traces are produced and **which code** produces them:

| Variant | How tracing gets in | gRPC server span made by | Database span made by | SDK / exporter | Traces vs agent | Measured in |
|---|---|---|---|---|---|---|
| **baseline** | none | – | – | – | no traces | final + diagnostics |
| **agent** | `otelc` rewrites the code **at build time**; no source changes | the agent's own gRPC handler | the agent's own `database/sql` hooks | OTel Go SDK v1.45.0 | reference | final + diagnostics |
| **native** | OpenTelemetry written **into the source** (`otel.go`, 3 changed lines in `main.go`) | a small **hand-written** handler (~60 lines) | `otelsql` (standard library, configured) | same SDK, same settings | **identical**: 100% keys, 100% values | final + diagnostics |
| **native-otelgrpc** | as native | **`otelgrpc`** (standard library, defaults) | `otelsql` (as native) | same SDK, same settings | same 2 spans, **different attribute names**: 79.5% keys | diagnostics (60% load) |

**Two kinds of equivalence.**
1. **The traces (the output)** of native and agent are identical: the same 2 spans per request with the same attribute names and values. That was the acceptance criterion.
2. **The instrumentation code (the implementation)** is not the same. The agent brings its own gRPC and database code; native uses different code that produces the same result. In Java (task 03) even the code was the same library; in Go that is not possible.

**Why two native variants.** The natural native choice for gRPC would be the standard `otelgrpc` library. It labels the span with newer attribute names than the agent: `rpc.system.name` and `rpc.method=…/GetProduct` instead of `rpc.system`, `rpc.service` and `rpc.method=GetProduct`. Same information, different names, so key similarity was only 79.5% (setup.md §2.2). Native must match the agent (interview decision), so the main comparison uses a small hand-written handler with the agent's attributes. `native-otelgrpc` then checks whether that lean handler makes native look cheaper than the standard library would: it doesn't (§10).

## 3. What was measured

| | |
|---|---|
| Service | `product-catalog` (OpenTelemetry demo), Go 1.27.1, gRPC, `database/sql` + `lib/pq`, PostgreSQL 18.6 (10 products), fixed pool of 64 connections |
| Variants | `baseline` (no OTel), `native` (OTel in the source: SDK setup copied from the agent, `otelsql`, a hand-written gRPC stats handler), `agent` (baseline source built with `otelc` v1.1.0) |
| Tracing | every request traced, 2 spans per request, OTLP http/protobuf to a local collector that discards; metrics and logs off |
| Load | k6 gRPC open model: `GetProduct` 60%, `ListProducts` 30%, `SearchProducts` 10%; 7,800 / 15,600 / 23,400 req/s = 20/40/60% of the calibrated 39,000 req/s |
| Runs | 3 variants × 3 levels × 2 repetitions = 18 runs, 15 min warmup + 15 min measure, interleaved, 2026-10-03 21:20 → 10-04 06:22 |
| Isolation | 16-vCPU WSL2 VM, one vCPU per physical core (affinity `0x55555555`): app 0–3, PostgreSQL 4–5, collector 6, k6 7–13 |
| Analysis | one 5-minute period per level (§9), all metrics from it |

Raw data and per-run files: [`raw/final/`](raw/final/). Analysis used: [`raw/final/stable/`](raw/final/stable/comparison.md). Whole-window reference: [`raw/final/whole-window/`](raw/final/whole-window/).

## 4. CPU

![App CPU and CPU per request](images/02-cpu.png)

| CPU per request, ms | 7,800 req/s | 15,600 req/s | 23,400 req/s |
|---|---|---|---|
| baseline | 0.2770 ± 0.0001 | 0.1695 ± 0.0002 | 0.1261 ± 0.0002 |
| native | 0.3028 ± 0.0003 (+9.3%) | 0.1873 ± 0.0001 (+10.5%) | 0.1397 ± 0.0002 (+10.8%) |
| agent | 0.3032 ± 0.0001 (+9.5%) | 0.1872 ± 0.0003 (+10.4%) | 0.1396 ± 0.0003 (+10.7%) |
| App CPU, cores (of 4): baseline / native / agent | 2.16 / 2.36 / 2.37 | 2.64 / 2.92 / 2.92 | 2.95 / 3.27 / 3.27 |

± = SD over 60 s slices inside the period.

- **Native and agent cost the same CPU at every level.** The differences (+0.1%, −0.1%, −0.1%) are as small as the noise inside a single run. The other repetition gives the same picture (§9): agent vs native −0.9% to +0.3%.
- **In relative terms the overhead is ~10% at every load level.** The absolute cost per request falls with the load (0.026 → 0.014 ms) because the whole service gets cheaper per request when busy. Go's scheduler and network poller work in larger batches, so baseline CPU per request is 0.277 ms at 7,800 req/s and 0.126 ms at 23,400 req/s. The tracing work scales the same way.
- **Per span** that is 13 µs at 20% load, 9 µs at 40% and 7 µs at 60%: the same range as the Java and .NET agents (§11).
- **Garbage collection is a large part of the overhead, and its share grows with the load.** Both traced variants allocate span objects, attributes and export buffers, and Go's default GC (`GOGC=100`) collects more often as allocation grows:

| GC (gctrace) | 7,800 req/s | 15,600 req/s | 23,400 req/s |
|---|---|---|---|
| GC cycles/s: baseline / native / agent | 33 / 45 / 47 | 46 / 64 / 64 | 48 / 69 / 69 |
| GC CPU, cores: baseline / native / agent | 0.057 / 0.096 / 0.099 | 0.128 / 0.205 / 0.208 | 0.189 / 0.353 / 0.355 |
| extra GC CPU ÷ extra total CPU, native / agent | 19% / 20% | 28% / 29% | 52% / 53% |

GC CPU here = the GC's own marking and stop-the-world work as reported by `gctrace`, without idle-time marking. At 60% load half of the tracing overhead is the GC.

- **The extra CPU is user-space work.** The user share of app CPU rises from 0.44–0.59 (baseline) to 0.51–0.68 in both traced variants. The kernel work (network I/O, the same requests and queries) is unchanged.

## 5. Memory

![Total memory (RSS), Go live heap, mapped binary](images/03-memory.png)

| MB | 7,800 req/s | 15,600 req/s | 23,400 req/s |
|---|---|---|---|
| **RSS**, baseline / native / agent | 25.5 / 35.0 / 35.2 | 29.6 / 39.7 / 41.0 | 36.0 / 48.9 / 50.0 |
| Δ native / Δ agent | +9.5 / +9.7 | +10.1 / +11.4 | +12.9 / +14.0 |
| Mapped binary (file-backed RSS), baseline / native / agent | 12.0 / 16.2 / 17.4 | same | same |
| Go heap goal, baseline / native / agent | 6.2 / 11.0 / 10.4 | 9.5 / 15.1 / 15.3 | 14.4 / 22.1 / 22.0 |
| Go live heap after GC, baseline / native / agent | 3.0 / 5.1 / 4.7 | 4.0 / 6.8 / 6.9 | 6.3 / 10.1 / 10.0 |

![What RSS consists of](images/07-memory-breakdown.png)

The extra memory comes from two sources:
1. **A larger binary.** The OTel SDK, OTLP exporter and instrumentation are compiled in: +7.3 MB on disk for native, +9.0 MB for the agent, of which +4.2 / +5.4 MB is resident. The agent's binary is bigger because it brings the instrumentation for every library in the dependency graph (gRPC client, `net/http`, `log`), runtime metrics and the autoexport options for metrics and logs. **This +1.2 MB is the whole memory difference between agent and native.**
2. **A larger heap.** Spans waiting for export and their attributes add 2–4 MB of live heap, and the GC lets the heap grow to twice the live size. With +4–8 MB of heap goal, that is the rest of the RSS increase. It grows with the load (more spans in flight), the same in both variants.

The memory overhead is small in absolute terms (10–14 MB), but large relative to a small Go service (+34–39%).

RSS grows slowly during every run, in all variants (~5 MB over 30 min at 60%, timeline in §9). That is the Go runtime's heap and stack growth, not a leak in one variant. Inside each 5-minute period RSS is flat (≤ 2.5 MB).

## 6. Latency

![Latency p50 / p90 / p99](images/01-latency.png)

| ms (mean of per-minute percentiles in the period) | 7,800 req/s | 15,600 req/s | 23,400 req/s |
|---|---|---|---|
| p50, baseline / native / agent | 0.536 / 0.553 / 0.557 | 0.533 / 0.557 / 0.558 | 0.563 / 0.693 / 0.680 |
| p90, baseline / native / agent | 0.688 / 0.716 / 0.723 | 0.786 / 1.004 / 1.009 | 1.35 / 2.80 / 2.66 |
| p99, baseline / native / agent | 0.855 / 0.953 / 0.959 | 1.37 / 2.14 / 2.13 | 3.13 / 6.08 / 5.71 |

- At **20% load** tracing adds ~0.02 ms to the median and ~0.1 ms to p99: the time to create two spans plus GC.
- With **load** the tail grows much faster than the CPU overhead: p99 +56% at 40% and +82–94% at 60%. The traced service runs at 3.27 instead of 2.95 cores and collects garbage ~45% more often. Close to the system's plateau (tests.md §5: the app levels off at ~3.2 cores), queueing amplifies every extra microsecond. Task 01 (Java) and task 02 (.NET) show the same pattern.
- **Native vs agent:** equal at 20% and 40%. At 60% the agent's p99 is 0.37 ms (6%) lower in the analysed repetition. In the other repetition the agent's p99 is much *higher* (§9), so there is no consistent winner.

## 7. Startup and binary size

![Startup](images/04-startup.png)

| | baseline | native | agent |
|---|---|---|---|
| Time to first response (mean of 3 runs) | 65 ± 17 ms | 52 ± 5 ms | 53 ± 6 ms |
| CPU during startup | 10.5 ± 3.5 ms | 13.4 ± 2.5 ms | 14.1 ± 2.1 ms |
| RSS at first response | 14.8 MB | 20.1 MB | 21.1 MB |
| Binary size | 18.7 MB | 26.0 MB | 27.7 MB |

- **Startup time is not affected.** All three variants answer the first request after ~50–65 ms. The differences are smaller than the spread between runs, which comes mostly from connecting to PostgreSQL and the probe's polling interval.
- The SDK setup (resource detection, exporter) costs ~3–4 ms of CPU and ~5–6 MB of RSS.
- **Compare Java (task 03):** the agent added +1.9 s and +6 CPU-s to the startup there, and native +0.4 s / +1.2 CPU-s. In Go the agent's work happens at **build** time; there is no runtime class loading or bytecode transformation.
- The build itself takes longer with `otelc` (its own `go mod tidy` and the source rewriting), which matters for CI pipelines but not at runtime.

## 8. Why the agent costs the same as native here

In task 03 (Java) native and agent ran the same library code, but the agent had large fixed costs (its class loader, bytecode transformation, its own copies of libraries). In Go the picture is different:

1. **No runtime machinery.** `otelc` rewrites source during the build. At runtime the binary is an ordinary Go program: no agent to load, no classes to transform, no JIT. The fixed costs that dominate in Java are absent, apart from a slightly larger binary (+1.7 MB on disk vs native).
2. **The same SDK and the same export path.** Both variants use OTel Go SDK v1.45.0, the same batch processor (1 s / 512), the same exporter and resource. Span creation, attributes and export are the same code. Export and its GC pressure are the largest part of the overhead (§4).
3. **Different instrumentation code, equal cost.** The agent injects its own gRPC stats handler and `database/sql` hooks. Native uses `otelsql` and a small hand-written gRPC handler (status F1: `otelgrpc` emits different attribute names). Both do the same per request: extract the context, start and end two spans, set 6 + 7 attributes. The measurements can't tell the two implementations apart, and the standard `otelgrpc` in place of the hand-written handler costs the same too (§10).
4. **The agent's extras cost nothing measurable.** Compiled into the agent only:
   - goroutine-local storage fields and a context copy on every goroutine start;
   - a hook on every `slog` record (it finds no span and adds nothing, F2);
   - an environment-variable lookup per hooked call;
   - gRPC metrics recorded into a no-op meter;
   - an `net/http` client hook on its own export requests.

   Together these stay below the ±0.2% resolution of the CPU comparison.

This doesn't make the two the same for every service. The agent instruments **every** supported library in the dependency graph. A service that also makes outgoing HTTP or gRPC calls, or uses Redis or Kafka, gets those spans automatically, and pays for them. A native developer would add them one by one.

## 9. Analysis period and reproducibility

The rule (tests.md §8): per level, in each repetition, the continuous 5-minute period (on k6 1-minute boundaries) with the lowest CPU coefficient of variation in the worst of the three runs, among periods with flat and normal RSS. The better repetition is kept. [`raw/final/stable/windows.md`](raw/final/stable/windows.md):

| Level | Repetition | Period (minutes of the measure window) | Worst-run CPU CV | Candidates with flat, normal RSS |
|---|---|---|---|---|
| 7,800 req/s | **r1** (r2: 0.21%) | 0–5 | 0.20% | 11 of 11 |
| 15,600 req/s | **r2** (r1: 0.29%) | 1–6 | 0.24% | 11 of 11 |
| 23,400 req/s | **r1** (r2: 0.43%) | 7–12 | 0.38% | 11 of 11 |

The runs are very stable (CV < 0.5% in every candidate period), so the choice of period hardly matters for CPU.

![Timeline at 60% load, analysis period shaded](images/timeline-60pct.png)

Timelines at 20% and 40%: [timeline-20pct.png](images/timeline-20pct.png), [timeline-40pct.png](images/timeline-40pct.png).

**Both repetitions, whole 15-minute measure window** (reference, [`raw/final/whole-window/`](raw/final/whole-window/)):

| Level, repetition | CPU/req native | CPU/req agent | RSS native / agent | p99 native / agent |
|---|---|---|---|---|
| 7,800 r1 | +9.2% | +9.4% | +9.5 / +9.7 MB | +0.10 / +0.11 ms |
| 7,800 r2 | +9.2% | +9.1% | +8.1 / +8.8 MB | +0.09 / +0.09 ms |
| 15,600 r1 | +10.3% | +9.4% | +5.5 / +6.7 MB | +0.57 / +0.41 ms |
| 15,600 r2 | +10.4% | +10.3% | +10.2 / +11.4 MB | +0.79 / +0.77 ms |
| 23,400 r1 | +11.0% | +10.8% | +12.9 / +14.0 MB | +3.02 / +2.95 ms |
| 23,400 r2 | +11.0% | +11.3% | +11.3 / **+29.1** MB | +2.57 / **+8.81** ms |

- **CPU reproduces within ~1%** in both repetitions, and agent and native stay within −0.9% … +0.3% of each other.
- **One anomaly: agent, 60%, repetition 2.** In that run the agent's heap grew more:
  - live heap 15 MB at the end vs 11 MB in r1;
  - RSS 58 → 69 MB over the measure window;
  - p99 rose from 8.7 to 15.7 ms.

  Every span was exported (2.000 per request), the app logged no errors, and the host clock was normal. It did not happen in agent r1 or in either native run, and the period rule did not select that repetition. The diagnostics (§10) answer whether it belongs to the agent: it **did not come back** in two new agent runs, but a similar run appeared in `native-otelgrpc`. It is a state a traced Go process sometimes settles into at 60% load, not a property of the agent.

## 10. Diagnostics: `native-otelgrpc` and the agent repeated (D1, D2)

Run after the final campaign at the user's request ([tests.md §11](tests.md#11-diagnostics-after-the-final-campaign-user-request-2026-10-04), [`scripts/diag.sh`](scripts/diag.sh)):
- 60% load (23,400 req/s), baseline / native / agent / native-otelgrpc, 2 repetitions, interleaved, 15 + 15 min (`diag-60`, 8 runs, 2026-10-04 12:43–16:45);
- the planned 40% / 20% part was stopped by the user in its first run, so **D1 has results at 60% only**.

**Analysis period** (same rule as §9): repetition 2, minutes 4–9 ([`raw/diag-60/stable/windows.md`](raw/diag-60/stable/windows.md)).

| 23,400 req/s, analysis period | baseline | native | native-otelgrpc | agent |
|---|---|---|---|---|
| CPU per request, ms | 0.1258 | 0.1389 (+10.4%) | 0.1403 (+11.5%) | 0.1392 (+10.7%) |
| GC CPU, cores | 0.189 | 0.337 | 0.366 | 0.355 |
| RSS, MB | 35.4 | 47.0 (+11.6) | **56.8 (+21.4)** | 48.9 (+13.5) |
| Go live heap, MB | 6.2 | 9.5 | **12.7** | 9.7 |
| Latency p50, ms | 0.558 | 0.690 | 0.694 | 0.684 |
| Latency p99, ms | 3.09 | 5.72 | **7.35** | 5.55 |

**Both repetitions, whole 15-minute measure window** (reference, [`raw/diag-60/`](raw/diag-60/comparison.md)):

| Run | CPU ms/req | p99 ms | RSS MB | Live heap, first → last 200 GCs, MB |
|---|---|---|---|---|
| baseline r1 / r2 | 0.1252 / 0.1257 | 3.05 / 3.15 | 35.9 / 35.6 | 6.2→6.4 / 6.1→6.7 |
| native r1 / r2 | 0.1393 / 0.1393 | 5.32 / 5.69 | 46.6 / 47.2 | 9.1→9.7 / 9.3→10.2 |
| native-otelgrpc r1 / r2 | 0.1389 / 0.1402 | 5.92 / **7.86** | 48.1 / **57.2** | 9.3→10.0 / **12.8→13.4** |
| agent r1 / r2 | 0.1394 / 0.1393 | 5.56 / 5.67 | 48.2 / 49.0 | 8.9→10.6 / 9.0→10.3 |

![Diagnostics at 60%: CPU](images/diag60-cpu.png)

![Diagnostics at 60%: memory](images/diag60-memory.png)

**D1: does the choice of gRPC library matter?** No.
- In repetition 1, `native-otelgrpc` costs the same CPU as native (0.1389 vs 0.1393 ms per request), with the same memory and latency.
- In repetition 2 (the analysed period) it costs +1% more CPU, 10 MB more RSS and a higher p99. That run settled into a larger heap from the start of its measure window (12.8 MB live instead of ~9–10 MB, see D2). The extra GC CPU (+0.03 cores) accounts for the CPU difference.
- So the hand-written handler in native is not cheaper than the standard library. Native costs the same with either.

**D2: is the final's agent anomaly a property of the agent?** No.
- The two new agent runs look like native: p99 5.6–5.7 ms, live heap ~10 MB, RSS 48–49 MB. The heap growth and p99 drift of the final's agent r2 (§9) did not come back.
- The same kind of run appeared in `native-otelgrpc` r2: higher live heap, RSS and p99 throughout the run.
- So at 60% load a traced Go process sometimes settles into a larger heap with a worse tail: 2 of 11 traced runs at 60% (one agent, one native-otelgrpc), none of the 4 baseline runs. The cause is likely Go's GC pacing with the extra allocation of tracing; it was not investigated further.

**Agent vs native, third time:** 0.1392 vs 0.1389 ms per request (+0.2%) in the period, 0.1394 / 0.1393 vs 0.1393 / 0.1393 over the whole window. The overhead vs baseline (+10.4–11.3%) reproduces the final campaign (+10.7–10.8% at 60%).

## 11. Comparison with tasks 01–03

Same machine, VM, method and relative load levels (20/40/60% of each application's maximum):

| vs. baseline | Java agent (task 01) | .NET agent (task 02) | Java native / agent (task 03) | **Go native / agent (this task)** |
|---|---|---|---|---|
| Spans per request | 6.15 | 13.66 | 6.15 | **2** |
| CPU per request | +8.8 … +10.7% | +12.2 … +15.1% | +9.5 … +11.0% / +7.9 … +13.6% | **+9.3 … +10.8% / +9.5 … +10.7%** |
| CPU per span | ~7–8 µs | ~7–9 µs | ~6–9 µs | **~7–13 µs** (falls with load) |
| RSS | +58 … +64 MB | +42 … +59 MB | +17 … +37 / +45 … +73 MB | **+10 … +13 / +10 … +14 MB** |
| Latency p99, 20% → 60% load | +4% → +70% | +27% → +61% | +3% → +29% / +2% → +38% | **+12% → +94% / +12% → +82%** |
| Startup | +1.5 s (+41%) | +0.9 s (+92%) | +0.4 s / +1.9 s | **no measurable change (~50 ms)** |
| Agent vs native | – | – | same CPU; agent ~2× memory, ~5× startup | **same CPU, memory +1 MB, same startup** |

- **The relative CPU overhead is ~10% everywhere**, and the cost per span is in the same few-µs range in all three runtimes. Tracing costs about the same per span whatever the language; the relative overhead depends on how much work a request does besides tracing. In Go a request costs only 0.13–0.28 ms of CPU, so two spans are already ~10%.
- **Memory in absolute terms is far smaller in Go** (10–14 MB vs 40–70 MB): no JVM metaspace, no agent class loader, no JIT code. Relative to the small Go process it is still +35–39%.
- **The agent-vs-native question has a different answer in Go.** In Java the agent's runtime machinery costs memory and startup; in Go a compile-time agent has no runtime machinery, so the choice is about convenience and build process, not cost.
- **Latency near capacity grows more in Go** (p99 +82–94% at 60%) than in Java task 03. The Go service runs much closer to its plateau at 60% (the plateau comes from the database side, tests.md §5), and the extra GC cycles add pauses on top of the CPU.

## 12. Limitations

- **One service, one machine.** product-catalog does very little per request (one simple query, 2 spans). Services with more work per request will see a smaller relative overhead; services with more spans per request a larger one. The per-span figure (~7–13 µs) is the more portable number.
- **Two spans per request.** The agent instrumented only what the service uses (gRPC server, `database/sql`). Its extra instrumentations (HTTP client, `log`, runtime metrics) ran without producing spans; with outbound calls they would add spans and cost.
- **Native gRPC handler is hand-written** (status F1) so that its spans match the agent's. The standard `otelgrpc` costs the same CPU (§10), measured at 60% load only (the 40% / 20% diagnostics were stopped).
- **The maximum is limited by the database side** (PostgreSQL on 2 vCPUs + a 64-connection pool), not by the app's 4 vCPUs. At 60% the app runs at ~3.3 cores, close to where it levelled off in calibration, which amplifies the latency effects.
- **Smoke test and calibration ran without the CPU affinity** (tests.md D5: the VM shut down when idle and lost it). The gate and the whole final campaign ran with it. The calibrated maximum only sets the levels.
- **Single runs per level in the analysis** (the better repetition). The other repetition agrees on CPU within ~1%. For memory and latency, 2 of 11 traced runs at 60% (final + diagnostics) settled into a larger heap with a worse tail (§9, §10), independent of the variant.
- **Go GC at defaults** (`GOGC=100`, no `GOMEMLIMIT`). A larger `GOGC` or a memory limit would trade memory for less GC CPU and change the CPU/memory split of the overhead.
- **All spans sampled and exported.** With sampling, export and much of the GC pressure drop.

## 13. Recommendations

1. **For Go services, choose between `otelc` and native tracing by convenience, not by cost.** With the same spans, their CPU, memory, latency and startup are the same. `otelc` needs no code changes and instruments every supported library; native gives control over which spans exist and their attributes. For native, the standard `otelgrpc` / `otelsql` libraries cost no more than hand-written code (§10).
2. **Check what the agent emits.** It follows its own (older) attribute conventions and instruments everything it finds in the dependency graph. Use `OTEL_GO_ENABLED_INSTRUMENTATIONS` / `OTEL_GO_DISABLED_INSTRUMENTATIONS` to limit it, and `.otelc-build/matched.json` to see what was injected.
3. **Budget ~10% CPU and ~10–15 MB for full tracing of a small Go service**, more on the tail latency near capacity.
4. **The GC is half of the overhead at high load.** Sampling (fewer spans to allocate and export) or a higher `GOGC` / `GOMEMLIMIT` reduces it.
5. **Don't rely on the agent's log correlation** without an instrumented SDK in the application: in this service the `slog` hook added no trace IDs (status F2).

## 14. Data

| What | Where |
|---|---|
| Analysis used (5-min periods) | [`raw/final/stable/`](raw/final/stable/): `comparison.md`, `summary.json/csv`, `windows.md/json`, `flatness.txt`, charts |
| Whole-window reference | [`raw/final/whole-window/`](raw/final/whole-window/) |
| Per-run files (18 runs) | [`raw/final/runs/`](raw/final/runs/): `run.json`, `k6-summary.json`, `samples.csv`, `host.csv`, `host-cpus.csv`, `gctrace.txt`, `smaps_rollup.txt`, `proc_status.txt` |
| Campaign log | [`raw/final/matrix.log`](raw/final/matrix.log) |
| Diagnostics D1/D2 (60%) | [`raw/diag-60/stable/`](raw/diag-60/stable/comparison.md) (analysis period), [`raw/diag-60/`](raw/diag-60/comparison.md) (whole window), runs in [`raw/diag-60/runs/`](raw/diag-60/runs/) |
| Gate, calibration | [`raw/gate/`](raw/gate/), [`raw/calibration/`](raw/calibration/) |
| Traces and comparison | [`raw/traces/`](raw/traces/) (incl. `native-otelgrpc/`, `snapshot-GetProduct-otelgrpc.md`) |
| Charts used here | [`images/`](images/) |
| Scripts | [`scripts/`](scripts/) (setup.md §8) |
