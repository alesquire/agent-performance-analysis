# OpenTelemetry tracing: agent vs native: summary of tasks 02–04

*2026-10-06. Full reports: [.NET agent (task 02)](results/02-dontet/results.md) · [Java agent vs native (task 03)](results/03-java-native/results.md) · [Go agent vs native (task 04)](results/04-golang/results.md).*

**Question:** a service can be traced by an **agent**, which adds OpenTelemetry without code changes, or **natively**, with OpenTelemetry written into the code. With the same traces, how do the two differ in CPU, RAM, latency and startup? And what does tracing cost compared with no tracing (baseline)?

**How:**
- one service per runtime, under a constant request rate at 20 / 40 / 60% of its capacity;
- baseline, native and agent run back to back, each level twice;
- every request traced and every span exported, so these are upper bounds.

Native and agent were configured to produce the same traces: Java ≥ 98% / 94% identical attribute names / values, Go 100% / 100%. **.NET was measured with the agent only** (no native variant).

## Key numbers

All values: variant minus baseline (no tracing), at the same request rate. Ranges: 20% → 60% load.

| | Java native | Java agent | Go native | Go agent (`otelc`) | .NET agent |
|---|---|---|---|---|---|
| Service | Spring PetClinic (JDK 25) | same | OTel demo product-catalog (Go 1.27, gRPC + PostgreSQL) | same | PetClinic REST API (.NET 10) |
| How tracing is added | OTel Spring Boot starter + hand-written spans | `-javaagent`, bytecode rewriting at startup | OTel SDK in the source (`otelsql`, small gRPC handler) | code rewritten during `go build` | CLR profiler + startup hook |
| Spans per request | 6.2 | 6.2 | 2 | 2 | 13.7 |
| **CPU per request** | **+9.5 … +11.0%** | **+7.9 … +13.6%** | **+9.3 … +10.8%** | **+9.5 … +10.7%** | **+12.2 … +15.1%** |
| CPU per span | 7–8 µs | 6–9 µs | 7–13 µs | 7–13 µs | 7–9 µs |
| **RAM (RSS)** | **+17 … +37 MB** | **+45 … +73 MB** | **+10 … +13 MB** | **+10 … +14 MB** | **+42 … +59 MB** |
| of which fixed (classes, code, mapped files) | +20 MB | +43 MB | +4 MB (binary) | +5 MB (binary) | ~+20 MB (JIT code) |
| **Latency p50** | +4 … +8% | +4 … +14% | +3 … +23% | +4 … +21% | +11 … +49% |
| **Latency p99** | +3 … +29% | +2 … +38% | +12 … +94% | +12 … +82% | +27 … +61% |
| **Startup** | **+0.38 s** (+1.2 CPU-s) | **+1.93 s** (+6.0 CPU-s) | **none** (+3 ms CPU) | **none** (+4 ms CPU) | **+0.91 s** (+1.0 CPU-s) |

**In short:**
- **CPU: agent = native.** Both runtimes measured both modes, and in both the CPU cost is the same within noise: about +10% per request, a few µs per span.
- **RAM and startup: it depends on the runtime.**
  - The **Java agent** costs **2× the memory** of native (+28…+36 MB more) and **5× the startup** (+1.5 s more).
  - The **Go agent** costs **the same as native** (+1 MB, no startup cost).
- **Latency: no consistent winner.** Both modes follow the same curve: small with headroom, the tail grows sharply near capacity.

| Java: native vs agent | Go: native vs agent |
|---|---|
| ![Java](results/03-java-native/images/06-overhead-vs-rate.png) | ![Go](results/04-golang/images/06-overhead-vs-rate.png) |

| .NET: agent |
|---|
| ![.NET](results/02-dontet/images/06-overhead-vs-rate.png) |

*Java memory panel: RSS + metaspace (counts metaspace twice, see the task 03 report). Go memory panel: RSS.*

---

## 1. CPU

| CPU per request, ms (baseline → native / agent) | 20% load | 40% load | 60% load |
|---|---|---|---|
| Java (1,720 / 3,440 / 5,160 req/s) | 0.428 → 0.468 / 0.461 | 0.412 → 0.455 / 0.452 | 0.415 → 0.461 / 0.472 |
| Go (7,800 / 15,600 / 23,400 req/s) | 0.277 → 0.303 / 0.303 | 0.170 → 0.187 / 0.187 | 0.126 → 0.140 / 0.140 |
| .NET (1,200 / 2,400 / 3,600 req/s), agent only | 0.800 → 0.921 | 0.778 → 0.876 | 0.733 → 0.823 |

| Java | Go |
|---|---|
| ![Java CPU](results/03-java-native/images/02-cpu.png) | ![Go CPU](results/04-golang/images/02-cpu.png) |

**How they differ:**
- **Agent vs native: no difference.**
  - Java: agent −1.5%, −0.6%, +2.4% vs native at 20 / 40 / 60%, no consistent winner.
  - Go: ±0.1%, reproduced in a third campaign.
- **vs baseline:** about +10% in every runtime. .NET is higher per request (+12…+15%) only because it creates more spans.

**Why:**
- **Both modes run the same OpenTelemetry work per request:** create the spans, fill in attributes, propagate context, export. In Java they even run the same library code. A JFR profile measured **34 µs of OpenTelemetry code per request in both** (instrumentation 13, export 11, context 5, SDK 5 µs). In Go the agent and native use different instrumentation code but the same SDK, and the cost is the same.
- **About 10% of the cost is garbage collection.** Tracing allocates ~11% more (span objects, attributes, export buffers), so the GC runs ~10% more often in Java and .NET, and 37–45% more often in Go. In Go the GC is 20–50% of the whole overhead.
- **Export** (batching and sending spans) is a quarter to a half of the per-request cost. Sampling reduces it.
- **Per span it is ~7–13 µs everywhere.** The total depends on spans per request: .NET traces every lazily loaded database query (13.7 spans per request), Go's service makes only 2.
- What is **not** expensive: the agent's machinery doesn't cost CPU per request. In Java the agent's ~250 extra instrumentations, and in Go its runtime hooks (goroutine-local storage, hooks per log record), cost nothing measurable.

---

## 2. RAM

| RSS, MB (baseline → native / agent) | 20% load | 40% load | 60% load |
|---|---|---|---|
| Java (heap fixed at 1,024 MB) | 1,387 → 1,424 / 1,461 | 1,390 → 1,424 / 1,453 | 1,413 → 1,430 / 1,458 |
| **Java increase** | **+37 / +73** | **+34 / +62** | **+17 / +45** |
| Go | 25.5 → 35.0 / 35.2 | 29.6 → 39.7 / 41.0 | 36.0 → 48.9 / 50.0 |
| **Go increase** | **+9.5 / +9.7** | **+10.1 / +11.4** | **+12.9 / +14.0** |
| .NET, agent only (DATAS off) | 260 → 319 (**+59**) | 262 → 308 (**+46**) | 264 → 306 (**+42**) |

| Java: what RSS consists of | Go: what RSS consists of |
|---|---|
| ![Java memory breakdown](results/03-java-native/images/07-memory-breakdown.png) | ![Go memory breakdown](results/04-golang/images/07-memory-breakdown.png) |

**How they differ:**
- **Java: the agent needs about twice native's extra memory** (+45…+73 vs +17…+37 MB, i.e. +28…+36 MB more).
- **Go: agent and native are equal** (+10…+14 MB). The agent is +0.2…+1.3 MB higher, which is its larger binary.
- **.NET agent: +42…+59 MB**, in the same range as the Java agent. Under .NET's default GC mode (DATAS on) it is +72…+99 MB.

**Why:**

| Where the extra memory goes | Java native | Java agent | Go native / agent | .NET agent |
|---|---|---|---|---|
| Classes / metadata | +14 MB (~2,500 classes: SDK, exporter, starter) | +24 MB (~4,900 classes: same library + ByteBuddy, muzzle, helpers for ~250 instrumentations) | – (compiled in) | 36 extra assemblies |
| Compiled code | +5…+7 MB JIT code | +9…+11 MB JIT code | binary +4.2 / +5.4 MB resident | ~+20 MB JIT code (shared memory) |
| Mapped files | 0 | +9 MB (the 20+ MB agent jar) | (in the binary row) | ~0 |
| Live heap (spans waiting for export, caches) | +6…+7 MB | +20…+24 MB | +2…+4 MB (heap goal +4…+8 MB) | +1…+12 MB |

- **The Java agent carries its whole toolkit at runtime:** the bytecode-transformation engine, safety checks and helpers for every instrumentation that matched, its own class loaders, and its jar. Native loads only the library code the application uses. That is the +23 MB difference in fixed memory, plus ~15 MB more live heap (agent caches).
- **Go compiles everything ahead of time.** There are no class metadata, JIT code or agent class loader at runtime. The extra memory is the larger binary and a larger heap: spans in flight, and the Go GC letting the heap grow to twice the live size.
- **.NET:** the agent's profiler, 36 extra assemblies and more JIT-compiled code. The GC heap itself grows little with fixed GC budgets.

| Java | Go | .NET |
|---|---|---|
| ![Java memory](results/03-java-native/images/03-memory.png) | ![Go memory](results/04-golang/images/03-memory.png) | ![.NET memory](results/02-dontet/images/03-memory.png) |

---

## 3. Latency

| Latency at 60% load, ms (baseline → native / agent) | p50 | p99 |
|---|---|---|
| Java (5,160 req/s) | 0.50 → 0.55 / 0.57 | 2.26 → 2.92 / 3.11 |
| Go (23,400 req/s) | 0.56 → 0.69 / 0.68 | 3.13 → 6.08 / 5.71 |
| .NET (3,600 req/s), agent only | 0.74 → 1.10 | 4.16 → 6.71 |

| Java | Go |
|---|---|
| ![Java latency](results/03-java-native/images/01-latency.png) | ![Go latency](results/04-golang/images/01-latency.png) |

**How they differ:**
- **Agent vs native: no consistent winner.**
  - Java: equal at 20% and 40%; native slightly better at 60% (p99 +0.66 vs +0.85 ms).
  - Go: equal at 20% and 40%; the agent slightly better at 60% in one repetition, worse in the other.
- **vs baseline:** with headroom, a few hundredths of a millisecond (+3…+12%). At 60% load the tail rises by 30–95%.

**Why:** tracing adds CPU and GC work to every request. With headroom that is just the few µs of span work. Closer to capacity the same extra work makes requests queue, and queueing multiplies the delay in the tail (p99). The Go service ran closest to its limit at 60% (its database side saturates at ~39,000 req/s), so its tail grows most. Since agent and native add the same CPU, their latency follows the same curve.

---

## 4. Startup

| Time to first request (CPU used until ready) | baseline | native | agent |
|---|---|---|---|
| Java | 3.04 s (8.8 CPU-s) | 3.42 s (10.0) → **+0.38 s** | 4.97 s (14.8) → **+1.93 s** |
| Go | 0.065 s (10 ms CPU) | 0.052 s (13 ms) → **no change** | 0.053 s (14 ms) → **no change** |
| .NET, agent only | 0.99 s (0.91 CPU-s) | – | 1.90 s (1.95) → **+0.91 s** |

| Java | Go | .NET |
|---|---|---|
| ![Java startup](results/03-java-native/images/04-startup.png) | ![Go startup](results/04-golang/images/04-startup.png) | ![.NET startup](results/02-dontet/images/04-startup.png) |

**How they differ:**
- **Java: native adds a fifth of what the agent adds** (+0.4 s / +1.2 CPU-s vs +1.9 s / +6.0 CPU-s).
- **Go: neither adds anything measurable.**
- **.NET agent:** +0.9 s, which doubles this fast-starting app's startup.

**Why:**
- **The Java agent rewrites bytecode while the application starts.** Every loaded class is matched against ~250 instrumentations and transformed where one matches, and the agent loads ~2,200 more classes of its own. Native only creates a few dozen extra Spring beans (SDK, filter, `DataSource` wrapper).
- **The .NET agent** loads a native profiler and a startup hook, initializes the SDK, loads 36 assemblies and rewrites the IL of instrumented methods as they are compiled.
- **The Go agent did all its work at build time.** At runtime the binary only initializes the SDK (a few ms of CPU).
- Under a CPU limit the startup cost grows: ~5 CPU-s for the Java agent is ~5 s at a 1-core limit.

---

## What was measured

| | |
|---|---|
| Machine | AMD Ryzen 9 9950X, Windows 11, WSL2 VM with 16 vCPUs pinned one per physical core, 16 GB, High performance power plan |
| Isolation | Service on 4 dedicated vCPUs; load generator (k6), database, trace collector and samplers on their own vCPUs; fresh processes for every run |
| Load | Constant request rate (open model) at 20 / 40 / 60% of the untraced service's maximum; same rate for every variant |
| Runs | 10–15 min warmup + 15 min measure per run; baseline → native → agent back to back; every level twice (Java, Go) |
| Metrics | CPU from the service's cgroup (per request = CPU ÷ delivered requests); RSS of the process; latency from k6 (client side, incl. queueing); startup = process start to first successful request |
| Analysis | Java, Go: each level's most stable 5-minute period (better of 2 repetitions) for all metrics; whiskers = ±1 SD |
| Tracing | Every request traced, every span exported to a local collector (no sampling); export queues raised so that no span is dropped |

**Limits:**
- one service per runtime, so compare relative overheads and per-span costs, not absolute numbers;
- no sampling;
- no CPU quotas;
- .NET with no native variant, and DATAS off.
