# OpenTelemetry tracing: agent vs native vs eBPF: summary of tasks 02–06

*2026-10-07. Full reports: [.NET agent (task 02)](results/02-dontet/results.md) · [Java agent vs native (task 03)](results/03-java-native/results.md) · [Go agent vs native (task 04)](results/04-golang/results.md) · [Python agent vs native (task 05)](results/05-python/results.md) · [Go agent vs eBPF / Grafana Beyla (task 06)](results/06-golang-ebpf/results.md).*

**Question:** a service can be traced by an **agent**, which adds OpenTelemetry without code changes, or **natively**, with OpenTelemetry written into the code. With the same traces, how do the two differ in CPU, RAM, latency and startup? And what does tracing cost compared with no tracing (baseline)? **Task 06** adds a third way for Go: **eBPF** (Grafana Beyla), which traces the unchanged, running binary from outside through the Linux kernel (§5).

**How:**
- one service per runtime, under a constant request rate at 20 / 40 / 60% of its capacity;
- baseline, native and agent run back to back, each level twice;
- every request traced and every span exported, so these are upper bounds.

Native and agent were configured to produce the same traces: Java ≥ 98% / 94% identical attribute names / values, Go 100% / 100%, Python 91% / 100% (one resource attribute). **.NET was measured with the agent only** (no native variant). **Go eBPF (Beyla)** produces the same span tree but only 49% / 91% identical attribute names / values (target 90 / 80%): different naming conventions and less in-process detail (§5).

## Key numbers

All values: variant minus baseline (no tracing), at the same request rate. Ranges: 20% → 60% load (Go eBPF: 20% → 40%, it saturates at 60%; Python: of the agent's capacity, §1).

| | Java native | Java agent | Go native | Go agent (`otelc`) | **Go eBPF (Beyla)** | .NET agent | Python native | Python agent |
|---|---|---|---|---|---|---|---|---|
| Service | Spring PetClinic (JDK 25) | same | OTel demo product-catalog (Go 1.27, gRPC + PostgreSQL) | same | same | PetClinic REST API (.NET 10) | PetClinic REST API port (Python 3.14, FastAPI, gunicorn 4 workers, PostgreSQL) | same |
| How tracing is added | OTel Spring Boot starter + hand-written spans | `-javaagent`, bytecode rewriting at startup | OTel SDK in the source (`otelsql`, small gRPC handler) | code rewritten during `go build` | **eBPF uprobes on the unchanged binary, attached from a separate process** | CLR profiler + startup hook | OTel SDK set up in the code, contrib instrumentors applied explicitly | `opentelemetry-instrument`: SDK + the same instrumentors, monkey-patching at start |
| Spans per request | 6.2 | 6.2 | 2 | 2 | 2 | 13.7 | 10.9 | 10.9 |
| **CPU per request** (service + Beyla) | **+9.5 … +11.0%** | **+7.9 … +13.6%** | **+9.3 … +10.8%** | **+9.5 … +10.7%** | **+28.6 … +36.7%** | **+12.2 … +15.1%** | **+54.4 … +58.7%** | **+59.7 … +65.0%** |
| CPU per span | 7–8 µs | 6–9 µs | 7–13 µs | 7–13 µs | **31–40 µs** | 7–9 µs | **72–75 µs** | **79–84 µs** |
| **RAM (RSS)** (service + Beyla) | **+17 … +37 MB** | **+45 … +73 MB** | **+10 … +13 MB** | **+10 … +14 MB** | **+314 … +327 MB** (Beyla's cgroup incl. ~245 MB BPF maps) | **+42 … +59 MB** | **+46 … +51 MB** (PSS, 5 processes) | **+34 … +50 MB** (PSS) |
| of which fixed (classes, code, mapped files) | +20 MB | +43 MB | +4 MB (binary) | +5 MB (binary) | ~+265 MB (Beyla idle: ~245 MB BPF maps in the kernel + process; per host, shared by all services) | ~+20 MB (JIT code) | +28 MB after startup (modules in every worker) | −43 MB after startup (modules shared from the master) |
| **Latency p50** | +4 … +8% | +4 … +14% | +3 … +23% | +4 … +21% | +10 … +15% | +11 … +49% | +31 … +41% | +34 … +46% |
| **Latency p99** | +3 … +29% | +2 … +38% | +12 … +94% | +12 … +82% | +25 … +109% | +27 … +61% | ×3.7 … ×4.0 | ×3.8 … ×3.9 |
| **Startup** | **+0.38 s** (+1.2 CPU-s) | **+1.93 s** (+6.0 CPU-s) | **none** (+3 ms CPU) | **none** (+4 ms CPU) | **none** for the service; Beyla attaches in ~2.5 s (1.2 CPU-s) | **+0.91 s** (+1.0 CPU-s) | **+0.15 s** (+0.39 CPU-s) | **+0.25 s** (−0.24 CPU-s) |
| **Max throughput** | – | – | as baseline | as baseline | **−30%** | – | – | **−47%** (1,840 vs 3,480 req/s) |

**In short:**
- **CPU: agent ≈ native.** In the three runtimes measured in both modes, Java and Go show the same CPU cost within noise (about +10% per request, a few µs per span); the Python agent is a steady ~4% above native.
- **RAM and startup: it depends on the runtime.**
  - The **Java agent** costs **2× the memory** of native (+28…+36 MB more) and **5× the startup** (+1.5 s more).
  - The **Go agent** costs **the same as native** (+1 MB, no startup cost).
- **Latency: no consistent winner.** Both modes follow the same curve: small with headroom, the tail grows sharply near capacity.
- **Python: agent ≈ native, but tracing itself is expensive.** The agent costs ~4% more CPU than native (same instrumentation libraries, different loading); both cost +55…+65% CPU per request, ~75–84 µs per span (~10× the other runtimes), and ×4 p99.
- **eBPF (Go, Beyla) is the most expensive way to trace**, but the only one without any change to the service: **3.4× the Go agent's CPU** (+29…+37%), **~29× its memory for one service** (Beyla ~320 MB, mostly BPF maps in the kernel; per host, so shared by all instrumented services), twice its tail latency, and **30% less maximum throughput**. The cost is mostly kernel time inside the service's threads, from ~77 probe hits per request; exporting adds almost nothing.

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
| Python (368 / 736 / 1,104 req/s)\* | 1.440 → 2.222 / 2.300 | 1.440 → 2.228 / 2.316 | 1.403 → 2.225 / 2.314 |

*Why Go's CPU per request falls as the load rises (0.277 → 0.126 ms): mostly kernel time for waking parked threads. At a low rate the worker threads sleep after each request and must be woken (4.7 voluntary context switches per request at 7,800 req/s); at higher rates they find the next request before sleeping (1.9 at 15,600 req/s) and one network poll returns several requests (task 06 results §12.8). The overhead charts rise in percent because a roughly constant extra cost is divided by this falling baseline.*

\* Python levels are 20 / 40 / 60% of the **agent's** maximum (1,840 req/s); the traced variants could not reach 60% of the baseline's (3,480 req/s).

| Java | Go | Python |
|---|---|---|
| ![Java CPU](results/03-java-native/images/02-cpu.png) | ![Go CPU](results/04-golang/images/02-cpu.png) | ![Python CPU](results/05-python/images/02-cpu.png) |

**How they differ:**
- **Agent vs native: no difference in Java and Go, a small one in Python.**
  - Java: agent −1.5%, −0.6%, +2.4% vs native at 20 / 40 / 60%, no consistent winner.
  - Go: ±0.1%, reproduced in a third campaign.
  - Python: the agent +3.5…+4.0% above native at every level, in both repetitions (run-to-run noise < 1%).
- **vs baseline:** about +10% in Java, Go and .NET. .NET is higher per request (+12…+15%) only because it creates more spans. **Python +55…+65%**: 10.9 spans per request at ~75–84 µs each.

**Why:**
- **Both modes run the same OpenTelemetry work per request:** create the spans, fill in attributes, propagate context, export. In Java they even run the same library code. A JFR profile measured **34 µs of OpenTelemetry code per request in both** (instrumentation 13, export 11, context 5, SDK 5 µs). In Go the agent and native use different instrumentation code but the same SDK, and the cost is the same.
- **About 10% of the cost is garbage collection.** Tracing allocates ~11% more (span objects, attributes, export buffers), so the GC runs ~10% more often in Java and .NET, and 37–45% more often in Go. In Go the GC is 20–50% of the whole overhead.
- **Export** (batching and sending spans) is a quarter to a half of the per-request cost. Sampling reduces it.
- **Per span it is ~7–13 µs everywhere.** The total depends on spans per request: .NET traces every lazily loaded database query (13.7 spans per request), Go's service makes only 2.
- **Python is the exception:** span creation, attributes and export run as interpreted Python, ~75–84 µs per span, about 10× the compiled / JIT runtimes. Its agent uses the very same instrumentation packages as native; the +4% comes from how they are loaded (class-level patching and SDK set up in the gunicorn master before the workers are forked), not isolated further.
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
| Python, Σ PSS of master + 4 workers | 269 → 316 / 303 | 274 → 325 / 324 | 278 → 326 / 326 |
| **Python increase** | **+46 / +34** | **+51 / +50** | **+48 / +48** |

| Java: what RSS consists of | Go: what RSS consists of | Python: what PSS consists of |
|---|---|---|
| ![Java memory breakdown](results/03-java-native/images/07-memory-breakdown.png) | ![Go memory breakdown](results/04-golang/images/07-memory-breakdown.png) | ![Python memory breakdown](results/05-python/images/07-memory-breakdown.png) |

**How they differ:**
- **Java: the agent needs about twice native's extra memory** (+45…+73 vs +17…+37 MB, i.e. +28…+36 MB more).
- **Go: agent and native are equal** (+10…+14 MB). The agent is +0.2…+1.3 MB higher, which is its larger binary.
- **.NET agent: +42…+59 MB**, in the same range as the Java agent. Under .NET's default GC mode (DATAS on) it is +72…+99 MB.
- **Python: agent and native equal in total (+48…+51 MB) at 40% and 60%**, but placed differently: the agent's gunicorn master grows from 30 to 82 MB RSS (it imports the libraries before forking) and each worker is ~9 MB smaller. Summed RSS would wrongly show the agent ~50 MB heavier.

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
- **Python:** native adds ~12 MB per worker (SDK, exporter, instrumentation modules, the span queue). The agent loads the same into the master before the fork, so the workers share it; Python's reference counting writes to those shared pages, which then get copied, so the sharing advantage fades with load (agent −12 MB at 20%, equal at 40–60%).

| Java | Go | .NET | Python |
|---|---|---|---|
| ![Java memory](results/03-java-native/images/03-memory.png) | ![Go memory](results/04-golang/images/03-memory.png) | ![.NET memory](results/02-dontet/images/03-memory.png) | ![Python memory](results/05-python/images/03-memory.png) |

---

## 3. Latency

| Latency at 60% load, ms (baseline → native / agent) | p50 | p99 |
|---|---|---|
| Java (5,160 req/s) | 0.50 → 0.55 / 0.57 | 2.26 → 2.92 / 3.11 |
| Go (23,400 req/s) | 0.56 → 0.69 / 0.68 | 3.13 → 6.08 / 5.71 |
| .NET (3,600 req/s), agent only | 0.74 → 1.10 | 4.16 → 6.71 |
| Python (1,104 req/s) | 1.67 → 2.36 / 2.43 | 2.89 → 10.75 / 10.92 |

| Java | Go | Python |
|---|---|---|
| ![Java latency](results/03-java-native/images/01-latency.png) | ![Go latency](results/04-golang/images/01-latency.png) | ![Python latency](results/05-python/images/01-latency.png) |

**How they differ:**
- **Agent vs native: no consistent winner.**
  - Java: equal at 20% and 40%; native slightly better at 60% (p99 +0.66 vs +0.85 ms).
  - Go: equal at 20% and 40%; the agent slightly better at 60% in one repetition, worse in the other.
  - Python: equal within noise at p99; the agent's p50 +0.05–0.07 ms (its +4% CPU).
- **vs baseline:** with headroom, a few hundredths of a millisecond (+3…+12%). At 60% load the tail rises by 30–95%. **Python: p50 +0.5–0.8 ms and p99 ×4 already at the lowest load.**

**Why:** tracing adds CPU and GC work to every request. With headroom that is just the few µs of span work. Closer to capacity the same extra work makes requests queue, and queueing multiplies the delay in the tail (p99). The Go service ran closest to its limit at 60% (its database side saturates at ~39,000 req/s), so its tail grows most. Since agent and native add the same CPU, their latency follows the same curve. **Python** is different: each worker serves its requests on one event loop, so the ~0.8 ms of span work per request is directly on the request path, and the export thread's protobuf encoding of each 512-span batch holds the GIL while requests wait on that worker, which multiplies the tail even with plenty of CPU left.

---

## 4. Startup

| Time to first request (CPU used until ready) | baseline | native | agent |
|---|---|---|---|
| Java | 3.04 s (8.8 CPU-s) | 3.42 s (10.0) → **+0.38 s** | 4.97 s (14.8) → **+1.93 s** |
| Go | 0.065 s (10 ms CPU) | 0.052 s (13 ms) → **no change** | 0.053 s (14 ms) → **no change** |
| .NET, agent only | 0.99 s (0.91 CPU-s) | – | 1.90 s (1.95) → **+0.91 s** |
| Python (master + 4 workers) | 0.35 s (0.98 CPU-s) | 0.50 s (1.37) → **+0.15 s** | 0.60 s (0.74) → **+0.25 s**, but **−0.24 CPU-s** |

| Java | Go | .NET | Python |
|---|---|---|---|
| ![Java startup](results/03-java-native/images/04-startup.png) | ![Go startup](results/04-golang/images/04-startup.png) | ![.NET startup](results/02-dontet/images/04-startup.png) | ![Python startup](results/05-python/images/04-startup.png) |

**How they differ:**
- **Java: native adds a fifth of what the agent adds** (+0.4 s / +1.2 CPU-s vs +1.9 s / +6.0 CPU-s).
- **Go: neither adds anything measurable.**
- **.NET agent:** +0.9 s, which doubles this fast-starting app's startup.
- **Python:** native +0.15 s; the agent +0.25 s to the first response but uses **less** CPU and memory than even the baseline.

**Why:**
- **The Java agent rewrites bytecode while the application starts.** Every loaded class is matched against ~250 instrumentations and transformed where one matches, and the agent loads ~2,200 more classes of its own. Native only creates a few dozen extra Spring beans (SDK, filter, `DataSource` wrapper).
- **The .NET agent** loads a native profiler and a startup hook, initializes the SDK, loads 36 assemblies and rewrites the IL of instrumented methods as they are compiled.
- **The Go agent did all its work at build time.** At runtime the binary only initializes the SDK (a few ms of CPU).
- **The Python agent imports the SDK, the instrumentors and the libraries they patch once, in the gunicorn master, before forking**; the 4 workers inherit them instead of importing them each (an accidental `--preload`). That costs time before the first worker exists but saves CPU and memory in total. Native imports everything in each worker.
- Under a CPU limit the startup cost grows: ~5 CPU-s for the Java agent is ~5 s at a 1-core limit.

---

## 5. Go: eBPF (Grafana Beyla) vs the compile-time agent (task 06)

**What eBPF does:** Grafana Beyla (v3.36.0, built on OpenTelemetry eBPF Instrumentation) runs as its own process, attaches **uprobes** to functions of the unchanged, running Go binary (gRPC, HTTP/2, network reads/writes, `database/sql`, the Go scheduler) and builds the spans from what the kernel probes record. No rebuild, no restart, no configuration of the service. Two Beyla modes were measured: **transparent** (probes on, sampling off, nothing exported: the cost of capturing) and **eBPF** (traces exported).

Same service, machine and method as task 04; Beyla on its own vCPU and cgroup, so its process is measured separately. Rates: 7,800 / 11,700 / 15,600 req/s (20 / 30 / 40% of the baseline's capacity); the agent was repeated at 15,600 req/s. At task 04's 60% level (23,400 req/s) the eBPF variants saturate the service.

| vs baseline | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| CPU per request, ms: baseline | 0.278 | 0.210 | 0.170 |
| **Total CPU per request, eBPF** (service + Beyla) | **0.358 (+28.6%)** | **0.278 (+32.7%)** | **0.232 (+36.7%)** |
| … of which in the service (probes, kernel traps) / in Beyla | +0.064 / +0.015 ms | +0.054 / +0.015 ms | +0.047 / +0.015 ms |
| **Total CPU per request, transparent** (no export) | 0.355 (+27.5%) | 0.275 (+30.9%) | 0.226 (+33.4%) |
| **CPU per request, agent** | – | – | **0.187 (+10.5%)** |
| **RAM: eBPF** (service + Beyla cgroup) / agent | +314 MB (Beyla 314) / – | +324 MB (Beyla 324) / – | **+327 MB (Beyla 326) / +11 MB** |
| Latency p99: eBPF / agent | +25% / – | +71% / – | **+109% / +52%** |

| Overhead vs rate (agent, transparent, eBPF) | CPU per request: where it goes |
|---|---|
| ![Go eBPF overhead](results/06-golang-ebpf/images/06-overhead-vs-rate.png) | ![Go eBPF CPU breakdown](results/06-golang-ebpf/images/08-cpu-breakdown.png) |

| Idle cost (no requests) | Trace similarity Beyla vs agent |
|---|---|
| ![Idle](results/06-golang-ebpf/images/09-idle.png) | ![Trace similarity](results/06-golang-ebpf/images/10-trace-similarity.png) |

**How eBPF differs from the agent:**
- **CPU: 3.4× the agent's** (+0.062 vs +0.018 ms per request at 15,600 req/s). **75–80% of it is in the service itself**, as kernel time (the service's system-time share rises from 46% to 64%); Beyla's own process adds only 0.011–0.015 ms per request.
- **RAM: ~29× the agent's for one service**, almost all of it Beyla's: ~310–330 MB under load, ~265 MB idle, of which ~245 MB are BPF maps that Beyla pre-allocates in the kernel (not visible in its RSS). It is per host: the same with two different services under one Beyla. The service's own heap and GC are unchanged; the agent instead adds GC work (+67% GC CPU) and +11 MB inside the service.
- **Latency: about twice the agent's tail** (p99 +109% vs +52% at 15,600 req/s); the median +0.05–0.08 ms.
- **Throughput: −30%.** The probes' fixed cost per request caps the service at 27,040 req/s (baseline 38,600).
- **Startup: none for the service.** Beyla attaches to the running process in ~2.5 s; idle it uses 1.5 millicores.
- **Traces:** same tree (gRPC server span with a SQL child), but newer RPC attribute names, Beyla's own resource identity, and no pid, client port or database name (not visible from outside the process): 49% / 91% key / value similarity.

**Why:**
- **Every probe hit is a trap into the kernel.** Each request triggers ~77 eBPF program runs (~38 µs of program time) plus the traps and returns, on the service's own threads, before it can continue. That is several times the cost of creating two spans in process.
- **Following a request across goroutines is the expensive part in Go:** the probe on the scheduler's goroutine state changes (`runtime.casgstatus`) fires 45 times per request and takes 29% of the probe time.
- **Capturing costs, exporting doesn't:** transparent and eBPF cost the service the same; sampling in Beyla does not reduce the probe cost.
- **Beyla is a separate program** with its own pipeline and ~245 MB of BPF maps in the kernel: a fixed ~265 MB that grows a little with traffic. On a host with many services it is shared, so its memory per service falls with the number of services; the probe cost inside each service does not.
- **Why the probes hurt latency although Beyla is asynchronous:** the eBPF programs run inline, in the service's own threads, at ~77 points of every request (≈ 46 µs at 15,600 req/s); only Beyla's span building and export are asynchronous. The inline part is the fixed +0.05–0.08 ms at the median; the tail grows because the service's CPUs are busier (3.36 vs 2.64 cores), so requests wait longer for each other.

| One request's CPU (15,600 req/s) | One request's latency (p50 / p95 / p99) |
|---|---|
| ![CPU budget](results/06-golang-ebpf/images/19-request-cpu-budget.png) | ![Latency budget](results/06-golang-ebpf/images/20-request-latency-budget.png) |

**Detailed analysis (task 06 step 2):**
- **A fixed cost per request, not a percentage:** the probes add ~+0.04–0.07 ms of latency at the median whether the request takes 0.2 ms (+20%) or 10.5 ms (+0.6%), and the same for 0 B or 64 KB responses.
- **Half of it is the uprobe mechanism itself** (~300 ns per probe hit, 77 hits per request), half the eBPF programs; goroutine tracking alone is ~40%.
- **The tail growth is a utilisation effect:** at the same app CPU the eBPF variants have no worse p95 / p99 than the baseline; they just reach that CPU at ~30% less traffic.
- **Each instrumented service pays its own tax:** with 3 services under one Beyla, the cost per request is unchanged; only Beyla's process (and its memory) is shared.

| Static per-request overhead | Tail vs utilisation |
|---|---|
| ![Duration](results/06-golang-ebpf/images/15-step2-duration.png) | ![Utilisation](results/06-golang-ebpf/images/16-latency-vs-utilisation.png) |

---

## What was measured

| | |
|---|---|
| Machine | AMD Ryzen 9 9950X, Windows 11, WSL2 VM with 16 vCPUs pinned one per physical core, 16 GB, High performance power plan |
| Isolation | Service on 4 dedicated vCPUs; load generator (k6), database, trace collector and samplers on their own vCPUs; fresh processes for every run |
| Load | Constant request rate (open model) at 20 / 40 / 60% of the untraced service's maximum; same rate for every variant (Go eBPF: 20 / 30 / 40%; Python: 20 / 40 / 60% of the agent's maximum, a new TCP connection per request so that the load spreads over the gunicorn workers) |
| Runs | 10–15 min warmup + 15 min measure per run; baseline → native → agent back to back; every level twice (Java, Go) |
| Metrics | CPU from the service's cgroup (per request = CPU ÷ delivered requests); RSS of the process (Python: Σ PSS of master + workers); latency from k6 (client side, incl. queueing); startup = process start to first successful request. eBPF: Beyla's own process measured the same way in its own cgroup and added to the service's |
| Analysis | Java, Go, Python: each level's most stable 5-minute period (better of 2 repetitions) for all metrics; whiskers = ±1 SD. Go eBPF: the period from repetition 1 (8-hour run budget); repetition 2 agrees within 1% |
| Tracing | Every request traced, every span exported to a local collector (no sampling); export queues raised so that no span is dropped |

**Limits:**
- one service per runtime, so compare relative overheads and per-span costs, not absolute numbers;
- no sampling;
- no CPU quotas;
- .NET with no native variant, and DATAS off;
- Go eBPF: one Beyla per service measured (on a shared host its process cost would be split), and its traces don't meet the attribute-similarity target;
- Python: the service is a PetClinic port written for the study; FastAPI's own telemetry and gunicorn's connection handling needed harness fixes (task 05 results §10).
