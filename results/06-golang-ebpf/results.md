# Results: compile-time agent vs eBPF (Grafana Beyla), Go

Task: [plan/06-golang-ebpf/task.md](../../plan/06-golang-ebpf/task.md). Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Status: [plan/06-golang-ebpf/status.md](../../plan/06-golang-ebpf/status.md).
Earlier study of the same service: [04-golang results](../04-golang/results.md) (native ≈ compile-time agent).

## 1. Summary

**Question:** a Go service can be traced from **inside** (OpenTelemetry compiled in; here the compile-time agent `otelc` of task 04) or from **outside**, with eBPF: Grafana Beyla attaches uprobes to the unchanged binary through the kernel and writes the traces itself. What does each cost, in the service and in Beyla's own process?

The service is task 04's `product-catalog` (gRPC + PostgreSQL) on 4 vCPUs, Beyla v3.36.0 runs on its own vCPU. Four variants, all on the same machine and VM:
- `baseline`: the unchanged binary;
- `agent`: the otelc-built binary (task 04's);
- `transparent`: the unchanged binary + Beyla with its probes attached but sampling **off** (nothing exported): the cost of the eBPF capture alone;
- `ebpf`: the unchanged binary + Beyla exporting traces.

**How the numbers are taken:** k6 gRPC at a constant rate, 15 min warmup + 15 min measure per run, fresh processes per run. Per load level, the best 5-minute period of repetition 1 (the repetition that contains every variant) is used for every metric (§9). The load levels are **15,600 / 11,700 / 7,800 req/s** (40 / 30 / 20% of task 04's 39,000 max): at task 04's 60% level (23,400 req/s) the Beyla variants saturate the app (§8). The run budget was 8 hours (user decision, tests.md §7.1).

| vs. baseline | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| Period used | r1, minutes 7–12 | r1, minutes 10–15 | r1, minutes 4–9 |
| **Total CPU per request, ebpf** (app + Beyla) | **+0.080 ms (+28.6%)** | **+0.069 ms (+32.7%)** | **+0.062 ms (+36.7%)** |
| … of which in the app (probes + traps) | +0.064 ms | +0.054 ms | +0.047 ms |
| … of which in Beyla's process | +0.015 ms | +0.015 ms | +0.015 ms |
| **Total CPU per request, transparent** | **+0.076 ms (+27.5%)** | **+0.065 ms (+30.9%)** | **+0.057 ms (+33.4%)** |
| **Total CPU per request, agent** | **+0.026 ms (+9.4%)** | **+0.021 ms (+10.0%)** | **+0.018 ms (+10.5%)** |
| **ebpf vs agent** (total CPU) | +0.053 ms (+17.5%) | +0.048 ms (+20.6%) | **+0.044 ms (+23.7%)** |
| **RAM: app + Beyla, ebpf** (Beyla = its cgroup: process + BPF maps in the kernel) | +314 MB (Beyla 314 MB, app +0.2) | +324 MB (Beyla 324) | +327 MB (Beyla 326, app +1.2) |
| RAM: agent (app) | +10.6 MB | +11.3 MB | +11.2 MB |
| Latency p50, ebpf / agent | +0.052 ms (+10%) / +0.021 ms (+4%) | +0.048 ms (+9%) / +0.024 ms (+4%) | +0.081 ms (+15%) / +0.029 ms (+5%) |
| Latency p95, ebpf / agent | +0.10 ms (+13%) / +0.06 ms (+8%) | +0.27 ms (+34%) / +0.22 ms (+27%) | +0.86 ms (+93%) / +0.45 ms (+48%) |
| **Max throughput** (closed loop, tests.md §5) | baseline 38,600 req/s | **ebpf 27,040 req/s (−30%)** | |

![Overhead vs request rate](images/06-overhead-vs-rate.png)

**In one sentence:** eBPF tracing needs **no change and no restart of the service**, but in this Go service it costs **about 3× the agent's CPU** (+29–37% vs +10.5%), **~320 MB more memory** (Beyla: ~245 MB of BPF maps in the kernel + its process), **twice the agent's tail latency**, and it **cuts the maximum throughput by 30%**; its traces carry the same span tree but **do not meet the attribute-similarity target** (keys 49%, values 91%).

Main findings:
- **The cost of eBPF tracing is in the service, not in Beyla.** Of the extra CPU, 75–80% is spent in the app's own threads: each request triggers ~77 uprobe hits whose eBPF programs and kernel traps run before the app can continue (§4). Beyla's process adds only 0.011–0.015 ms per request.
- **Capturing costs, exporting hardly does.** `transparent` and `ebpf` cost the app the same; exporting adds 0.004 ms per request in Beyla's process (+35% of Beyla's CPU, +1–2.5% of the total).
- **The agent's cost is user-space work (span objects, GC); eBPF's is kernel time.** The app's system-time share rises from 46% to 64% under eBPF; the Go heap and GC do not change. The agent instead adds GC (+67% GC CPU) and heap (+3 MB live).
- **Memory: Beyla takes ~310–330 MB under load and ~265 MB idle** (cgroup memory: ~245 MB of pre-allocated BPF maps in the kernel, invisible in RSS, + its process), against the agent's ~11 MB inside the app. It is per host: shared by all instrumented processes, so Beyla needs less memory than the agents from ~38 different services or ~80 replicas of one service (measured, §12.5).
- **Idle cost is small:** Beyla uses 1.5 millicores with no traffic (§7).
- **Repeatability:** baseline and agent reproduce task 04 to within 0.4% (CPU per request) at 15,600 and 7,800 req/s (§10).
- **Traces:** the same 2-span tree per request, but different span names and attribute conventions; with the best configuration, 49% of keys and 91% of values match (target 90 / 80%; setup.md §3, §11).

**Detailed analysis (steps 2–4, §12):** both techniques add a **fixed amount of tracing work per traced operation**, executed in the service's own threads: per incoming request eBPF ~43 µs of CPU in the service + 7 µs in Beyla, the agent ~18 µs; each outgoing call adds ~110 µs (eBPF) or ~17 µs (agent). **Response and request size, waiting time and the handler's CPU time do not change it.** Raw differences that seemed to change with these factors (e.g. "less overhead for larger responses") were thread wake-ups, a timing side effect of ~20–28 µs each (§12.2). **Latency** is the same fixed work on the request path (eBPF +0.04 ms, agent +0.02 ms at p50) plus queueing when the busier service runs short of CPU: at equal utilisation the tails match (§12.4). **Several processes don't share the CPU cost; they share Beyla's memory**: ~300 MB per host against the agent's 3–5 MB per process + a 10 MB larger binary per different service, equal at ~38 different services (measured, §12.5). **Beyla's configuration saves at most 2–7%** (internal metrics, batching, fewer instrumentations; BPF map size is not configurable, §12.6). Go runs can be ~4× shorter: a 2 + 4 min run reproduced step 1's 15 + 15 min result within 0.3% (§12.8).

**Data quality:** all 10 analysed runs are flat in the strict form (every 10 s CPU bucket within ±10%; worst-run CPU CV 0.18–0.38%); RSS changes ≤ 1.2 MB in the periods. No failed requests; dropped ≤ 0.07% of the requests of a run. Repetition 2 of the Beyla variants agrees with repetition 1 within 1% on CPU per request (§10). ebpf exported 2.0 spans per request, transparent 0 (by design). PostgreSQL CPU per request and k6 CPU are equal across variants (±3%), so the load was the same.

---

## 2. The variants

| Variant | Binary | In-process tracing | Beyla | What it measures |
|---|---|---|---|---|
| baseline | `pc-baseline` (task 04, `211b0fb`) | none | – | reference |
| agent | `pc-agent` (same source, `otelc` v1.1.0) | OTel Go SDK compiled in, OTLP export | – | tracing from inside |
| transparent | `pc-baseline` (identical hash) | none | probes attached, sampler `always_off` | cost of eBPF capture + Beyla's processing |
| ebpf | `pc-baseline` (identical hash) | none | probes attached, traces exported (OTLP) | full cost of eBPF tracing |

In the Beyla variants the application is byte-for-byte the baseline binary with the baseline's environment (no `OTEL_*`); Beyla attaches to the running process ~2.5 s after it starts. Details: [setup.md §2](setup.md#2-instrumentation).

## 3. What was measured

| | |
|---|---|
| Service | `product-catalog` (OpenTelemetry demo), Go 1.27.1, gRPC, `database/sql` + lib/pq, 64 DB connections; vCPUs 0–3 |
| Beyla | v3.36.0 standalone, root systemd unit on vCPU 14 with its own cgroup |
| Database / collector / load | PostgreSQL 18.6 (vCPUs 4–5), otelcol 0.162.0 nop (vCPU 6), k6 v2.3.0 gRPC (vCPUs 7–13): GetProduct 60%, ListProducts 30%, SearchProducts 10% |
| Levels | 15,600 / 11,700 / 7,800 req/s, every variant at every level |
| Runs analysed | repetition 1: baseline, transparent, ebpf and agent at each level (12 runs); repetition 2 of transparent / ebpf as a check (§10) |
| CPU | app cgroup (incl. the eBPF programs and uprobe traps, which run in the app's threads) + Beyla's cgroup, per delivered request |
| Memory | app RSS, Beyla RSS, Go heap (gctrace) |
| Latency | k6 per-minute p50 / p90 / p95 / p99 in the period |
| Extra | idle runs (no requests), eBPF program statistics (`bpf_stats_enabled`, harness check), saturation at 23,400 req/s (gate 1) |

## 4. CPU

![CPU breakdown](images/08-cpu-breakdown.png)

| CPU per request, ms | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| baseline (app) | 0.2783 | 0.2098 | 0.1695 |
| agent (app) | 0.3045 (+0.026) | 0.2308 (+0.021) | 0.1873 (+0.018) |
| transparent: app / Beyla / **total** | 0.3435 / 0.0113 / **0.3547** | 0.2638 / 0.0109 / **0.2747** | 0.2151 / 0.0109 / **0.2261** |
| ebpf: app / Beyla / **total** | 0.3427 / 0.0150 / **0.3578** | 0.2633 / 0.0150 / **0.2783** | 0.2170 / 0.0147 / **0.2317** |
| Beyla's process, cores (transparent / ebpf) | 0.088 / 0.117 | 0.127 / 0.175 | 0.170 / 0.230 |

![CPU](images/02-cpu.png)

**Where eBPF's CPU goes.** Per request, in the app (user + system time split of the app cgroup):

| µs per request | baseline user / system | transparent user / system | Δ user / Δ system |
|---|---|---|---|
| 7,800 req/s | 122.5 / 155.8 | 114.7 / 228.8 | −7.8 / **+73.0** |
| 11,700 req/s | 103.4 / 106.4 | 93.4 / 170.4 | −10.0 / **+64.0** |
| 15,600 req/s | 90.9 / 78.6 | 77.7 / 137.4 | −13.2 / **+58.8** |

- **The extra app CPU is kernel time** (+59–73 µs per request): every uprobe hit is a trap into the kernel, the eBPF program runs, and the thread returns. With ~77 program runs per request (harness check, [`11-bpf-programs.png`](images/11-bpf-programs.png)) the programs themselves take ~38 µs; the traps and returns make up the rest. Slightly less user time in the app (−8 to −13 µs) is part of the same effect: time the threads spend in the kernel instead.
- **One probe dominates:** `runtime.casgstatus` (goroutine state changes, used to follow a request across goroutines) fires 45 times per request and takes 29% of the program time; network reads/writes and HTTP/2 header parsing follow.
- **The cost per request barely depends on the rate** (+0.057–0.080 ms total), so the relative overhead grows as the baseline gets cheaper per request at higher load (Go batches more work per scheduler wake-up): +28% at 7,800, +37% at 15,600 req/s.
- **Beyla's own process** is 96–98% user time (building spans, matching goroutines, OTLP encoding). Exporting raises it from ~0.011 to ~0.015 ms per request.

**Agent vs eBPF (15,600 req/s).** The agent adds 0.018 ms per request, all in the app: span creation, attributes and the export, plus more garbage collection (GC CPU 0.125 → 0.209 cores, 63 vs 46 GC cycles per second). eBPF adds 0.062 ms, of which 0.047 in the app's kernel time and 0.015 in Beyla; the app's GC is unchanged (0.118 cores). **For the same 2-span tree, eBPF costs 3.4× the agent's CPU.**

## 5. Memory

![Memory](images/03-memory.png)

| MB | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| baseline (app RSS) | 25.8 | 28.0 | 29.9 |
| agent (app RSS) | 36.4 (+10.6) | 39.3 (+11.3) | 41.1 (+11.2) |
| transparent: app RSS / Beyla RSS / **Beyla cgroup** / **total** | 26.2 / 121 / **308** / **335** | 28.6 / 128 / **317** / **346** | 31.4 / 130 / **317** / **348** |
| ebpf: app RSS / Beyla RSS / **Beyla cgroup** / **total** | 26.0 / 128 / **314** / **340** | 28.1 / 136 / **324** / **352** | 31.1 / 139 / **326** / **357** |

Total = app RSS + Beyla's cgroup memory. **Beyla's cgroup memory includes ~245 MB of BPF maps** (hash / LRU maps that its eBPF programs share with its process, pre-allocated in the kernel and charged to the cgroup that created them); RSS shows only the process. (A first version of this report used Beyla's RSS; corrected 2026-10-07 after the memory test of §12.5.)

- **The app's memory is unchanged under eBPF** (+0.2–1.5 MB; Go live heap +0–0.7 MB within noise): nothing is allocated in the process.
- **Beyla takes 308–326 MB under load**: ~245 MB of BPF maps (fixed, allocated when its programs load), ~20 MB idle process memory, and 40–60 MB more under load (event and span buffers, growing with the rate; +7–10 MB when exporting). Its process RSS (120–140 MB) also counts its 131 MB Go binary's mapped pages.
- **The agent costs 11 MB inside the app**: a larger binary (+5.4 MB mapped) and a larger heap (+3 MB live, +5.5 MB heap goal), as in task 04.
- **Per instrumented service, eBPF costs ~29× the agent's memory here** (+327 vs +11 MB at 15,600 req/s). But Beyla's memory is per host, not per service: with up to 20 processes it grew by 0.2 MB per process (§12.5), so per service it shrinks as more services share one Beyla.

## 6. Latency

![Latency](images/01-latency.png)

| ms | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| p50 baseline / transparent / ebpf / agent | 0.543 / 0.598 / 0.595 / 0.564 | 0.540 / 0.593 / 0.588 / 0.564 | 0.534 / 0.612 / 0.615 / 0.563 |
| p90 | 0.698 / 0.778 / 0.777 / 0.739 | 0.734 / 0.884 / 0.871 / 0.833 | 0.788 / 1.268 / 1.279 / 1.026 |
| p95 | 0.749 / 0.850 / 0.850 / 0.808 | 0.807 / 1.101 / 1.079 / 1.026 | 0.925 / 1.793 / 1.788 / 1.373 |
| p99 | 0.871 / 1.083 / 1.090 / 1.032 | 1.039 / 1.832 / 1.779 / 1.731 | 1.425 / 3.030 / 2.983 / 2.169 |

- **p50 +0.05–0.08 ms** with eBPF (the probes are on the request path); the agent +0.03 ms.
- **The tail grows with load**: eBPF p95 +13% at 7,800 → +93% at 15,600 req/s (agent +8% → +48%). At 15,600 the app runs at 3.4 of 4 cores under eBPF (2.6 baseline), close to its limit, and requests queue for a free thread; at equal utilisation the tails are the same (§12.4).
- `transparent` and `ebpf` are the same within noise: the latency cost is the capture, not the export.

## 7. Idle and startup

![Idle](images/09-idle.png)

| No requests (60 s settle + 300 s measured, 1 run each) | App CPU | App RSS | Beyla CPU | Beyla RSS | Beyla cgroup memory |
|---|---|---|---|---|---|
| baseline | 0.00 millicores | 14.9 MB | – | – | – |
| agent | 0.15 millicores | 21.9 MB | – | – | – |
| transparent | 0.00 | 14.2 MB | 1.53 millicores | 81.7 MB | 342 MB (incl. page cache) |
| ebpf | 0.00 | 14.9 MB | 1.48 millicores | 77.1 MB | 267 MB |

- **Idle, Beyla costs ~1.5 millicores and ~265 MB** (cgroup; ~80 MB process RSS + ~245 MB of BPF maps; the dedicated memory test of §12.5 gives 265–267 MB in four starts); the probes don't fire without traffic, so the app is unaffected.
- **Attaching** (all Beyla runs): Beyla reports "instrumenting process" **~2.5 s** after it starts (2,463–2,571 ms), having used ~1.2 s of CPU (1,135–1,271 ms), with 96–131 MB RSS. The app keeps serving during attach (it was started before Beyla). The app's own startup is unchanged in the Beyla variants (37–79 ms to the first response, as baseline); the agent's binary starts like task 04's.

## 8. Throughput limit and saturation at 23,400 req/s

![Saturation at 23,400](images/12-saturation-23400.png)

- **Calibration** (closed loop, tests.md §5): baseline 38,600 req/s (database-side plateau, app at 3.1 cores, as task 04); **ebpf 27,040 req/s**, limited by the app's CPU (3.8–3.9 cores): **−30% maximum throughput**.
- **Gate 1 at 23,400 req/s** (task 04's 60% level, tests.md §6.1): transparent and ebpf saturate the app (3.87 cores), p50 rises from 0.6 to 23 ms, p99 to 124–134 ms, and 2.4–4.5% of the requests can't be sent; baseline and agent run normally (app 2.92 / 3.23 cores). That is why the Beyla levels are 40 / 30 / 20% of 39,000.

## 9. Analysis period and data quality

Periods chosen by [`pickwindow.py`](scripts/pickwindow.py) on repetition 1 (`--only-reps r1`) ([`raw/all/stable/windows.md`](raw/all/stable/windows.md)):

| Level | Period | Worst-run CPU CV | RSS change |
|---|---|---|---|
| 15,600 req/s | minutes 4–9 | 0.38% | 1.2 MB |
| 11,700 req/s | minutes 10–15 | 0.27% | 0.7 MB |
| 7,800 req/s | minutes 7–12 | 0.18% | 0.3 MB |

All 11 candidate periods per level had flat, normal memory; no run was an RSS outlier. Flatness (whole measure window): every run 100% of the 10 s buckets within ±10% ([`flatness.txt`](raw/all/stable/flatness.txt)). Timelines: [`timeline-40pct.png`](images/timeline-40pct.png), [`timeline-30pct.png`](images/timeline-30pct.png), [`timeline-20pct.png`](images/timeline-20pct.png).

## 10. Reproducibility

**Task 04's numbers are reproduced** in the new VM (analysis periods):

| CPU ms/req (RSS MB) | task 04 | task 06 | Δ |
|---|---|---|---|
| baseline 15,600 req/s | 0.1695 (29.6) | 0.1695 (29.9) | 0.0% |
| agent 15,600 req/s | 0.1872 (41.0) | 0.1873 (41.1) | +0.1% |
| baseline 7,800 req/s | 0.2770 (25.5) | 0.2783 (25.8) | +0.5% |
| baseline / agent 23,400 req/s (gate 1, 3-min window) | 0.1246 / 0.1386 (gate) | 0.1248 / 0.1382 | ≤ 0.3% |

**Repetition 2 of transparent / ebpf** (whole 15-min measure window; repetition 2 at 15,600 and 7,800 req/s, run last in the 8-hour plan):

![Repetitions](images/13-repetitions.png)

| Total CPU ms/req (p99 ms) | r1 | r2 | Δ |
|---|---|---|---|
| ebpf 15,600 req/s | 0.2316 (3.02) | 0.2314 (3.03) | −0.1% |
| transparent 15,600 req/s | 0.2264 (3.03) | 0.2285 (3.32) | +0.9% |
| ebpf 7,800 req/s | 0.3579 (1.09) | 0.3587 (1.07) | +0.2% |
| transparent 7,800 req/s | 0.3555 (1.09) | 0.3536 (1.08) | −0.5% |

The Beyla variants reproduce within 1% on CPU and within 0.2 MB on Beyla's RSS; p99 within 10% ([`raw/all/whole-window/comparison.md`](raw/all/whole-window/comparison.md)).

## 11. Traces: what Beyla produces vs the agent

![Trace similarity](images/10-trace-similarity.png)

- **Same structure:** one gRPC `SERVER` span with one SQL `CLIENT` child per request, in one trace; 2 spans per request in both.
- **Not the same attributes** (setup.md §3): with Beyla configured as far as possible (SQL text on, static process / OS resource attributes), **49% of the attribute keys and 91% of the values** match (target 90 / 80%). The gap is the semantic-convention generation (Beyla: `rpc.system.name`, `rpc.response.status_code`, full-path `rpc.method`; agent: `rpc.system`, `rpc.grpc.status_code`, `rpc.service` + `rpc.method`), Beyla's own resource identity (8 keys), and what Beyla can't see from outside the process (pid, client port, DB name, transport). With the renames mapped, 76–80% of keys and 92–100% of values agree.
- **Beyla-specific:** span names differ (`/service/method`, `SELECT catalog.products`); its DB span reports `server.port=0` on 2 of 3 methods; its spans start earlier (HTTP/2 header parsing) and are longer than the agent's; it exports ~15 s after the request (agent: 1 s).

## 12. Detailed analysis: what the overhead consists of and what drives it

Steps 2 and 3 of the task ask why eBPF costs so much CPU and latency, and which properties of a request or a deployment change the overhead of the agent and of eBPF. The questions:
- Is the cost split when several services are instrumented? Does Beyla's memory, which is shared, make it cheaper than the agent at some number of processes?
- Who adds the latency, the service or Beyla? Is it a fixed addition or a percentage? Do longer requests, larger requests or responses, or more traffic change it?
- Which factors influence CPU, RAM and latency, and how strongly?

**How it was measured.** A small Go `net/http` test service (`scenario-svc`, setup.md §9) with endpoints whose response size, request size, waiting time, CPU time and number of outgoing calls are set per request. Every point is a trio baseline → agent → eBPF (Beyla exporting) run back to back with the same load; the overhead is the variant minus the baseline of the same trio. Step 3: 81 runs overnight (60 s warmup + 240 s measured; the analysis uses measured minutes 0–3, which end 60 s before the load stops), two repetitions of the response-size and waiting-time series, no failed runs ([`raw/step3/step3.md`](raw/step3/step3.md)). Step 2: 17 short runs with product-catalog and the test service ([`raw/step2/step2.md`](raw/step2/step2.md)).

**How exact it is.** Between two repetitions an overhead varied by at most 2.3 µs of CPU per request (agent; eBPF 1.0 µs), 0.4 MB of memory and 0.01 ms of p50 / p95 latency. Differences smaller than that are zero; a slightly negative latency difference in the charts (e.g. −0.006 ms) means "no difference", not a faster request.

### 12.1 Where the time goes in one request

Both techniques run code **inside the service's threads, on the request path**; only Beyla's own process works asynchronously.

![One request's CPU](images/19-request-cpu-budget.png)

**eBPF**: Beyla places uprobes on functions of the unchanged binary. Every call of a probed function stops the thread: a breakpoint trap into the kernel, the eBPF program, the return. For one product-catalog request that happens **77.5 times** (the same at every load level): 22–30 µs of eBPF program time plus ~0.3 µs of trap mechanism per hit. The largest item is **goroutine tracking** (`runtime.casgstatus`, 45 hits per request, ~40% of the cost): Beyla needs it to follow a request from the connection goroutine to the handler goroutine and to the database call, so that the spans can be linked. The programs write events into a ring buffer; Beyla's process reads them later on its own vCPU, builds the spans and exports them ~15 s later.

```plantuml
@startuml
skinparam defaultFontName Segoe UI
skinparam defaultFontSize 11
skinparam shadowing false
skinparam ArrowColor #52514e
skinparam SequenceLifeLineBorderColor #a6a59f
skinparam ParticipantBorderColor #52514e
skinparam ParticipantBackgroundColor #ffffff
skinparam NoteBackgroundColor #fdf3e7
skinparam NoteBorderColor #c98900

participant "k6\n(client)" as k6
participant "kernel\n(network, uprobes,\neBPF programs)" as K #fdf3e7
participant "service: connection\ngoroutine" as R #eef5fc
participant "service: stream\ngoroutine (handler)" as H #eef5fc
participant "PostgreSQL" as PG
participant "Beyla process\n(vCPU 14, async)" as B #f7f6f3

k6 -> K : gRPC request (HTTP/2 frames)
K -> R : epoll wakes the goroutine
R -> K : read()  ⟹ uprobe netFdRead + return (×2)
note right of K #fdf3e7: every probe hit: breakpoint trap → eBPF program → return\n≈ 0.3 µs mechanism + 0.1–2.3 µs program, the thread waits
R -> K : HTTP/2 headers  ⟹ uprobe operateHeaders (2.3 µs)
R -> H : new goroutine  ⟹ uprobes newproc1 + return (×3)
note over R, H #fdf3e7: goroutine state changes ⟹ uprobe runtime.casgstatus\n×45 per request ≈ 18 µs: lets Beyla link work across goroutines
H -> K : handleStream  ⟹ uprobe (1.4 µs)
H -> K : database/sql queryDC  ⟹ uprobe (0.7 µs)
H -> PG : SELECT (the request waits ~0.1 ms)
PG --> H : rows
H -> K : queryDC returns  ⟹ uretprobe (1.4 µs)
H -> K : writeStatus, write() ⟹ uprobes (×6, 3.9 µs)
H -> K : handleStream returns  ⟹ uretprobe (1.5 µs)
K -> k6 : gRPC response
K ->> B : events in the ring buffer (no waiting)
note right of B: later, in batches: read events,\nbuild 2 spans, export ~15 s later\n(0.011–0.015 ms CPU per request,\nnot on the request path)
@enduml
```

**Agent** (otelc): the hooks are ordinary Go code compiled into the same functions: start and end a span, set attributes, put the finished span into a queue. A background goroutine exports a batch every second; the garbage collector later frees the span objects. All of it uses the service's own CPUs, but only the hooks are on the request path.

```plantuml
@startuml
skinparam defaultFontName Segoe UI
skinparam defaultFontSize 11
skinparam shadowing false
skinparam ArrowColor #52514e
skinparam SequenceLifeLineBorderColor #a6a59f
skinparam ParticipantBorderColor #52514e
skinparam ParticipantBackgroundColor #ffffff
skinparam NoteBackgroundColor #fdeee6
skinparam NoteBorderColor #eb6834

participant "k6" as k6
participant "service: connection +\nstream goroutines" as H #eef5fc
participant "PostgreSQL" as PG
participant "service: background goroutines\n(batch exporter, GC)" as BG #fdeee6
participant "collector" as C

k6 -> H : gRPC request
note right of H: otelc gRPC hook: start server span\n(allocate, attributes, context)
H -> PG : SELECT
note right of H: otelc database/sql hook: start / end SQL span
PG --> H : rows
note right of H: end server span → queue (channel)
H -> k6 : gRPC response
H ->> BG : 2 spans per request in the queue
BG -> C : every 1 s: encode + OTLP POST (same 4 vCPUs)
note over BG: GC collects the span objects\n(+67% GC CPU vs baseline)
@enduml
```

| product-catalog, per request at 15,600 req/s | baseline | agent | eBPF |
|---|---|---|---|
| CPU in the service | 170 µs | 187 µs (+18) | 217 µs (+47) |
| … of the extra, on the request path | – | span hooks (part of +18) | all +47: probes + traps |
| … of the extra, in background goroutines of the service | – | export + GC (+5 µs GC) | – |
| CPU in Beyla's process (asynchronous) | – | – | 15 µs |
| Service CPU utilisation (4 vCPUs) | 2.64 cores | 2.92 | 3.38 |
| p50 / p95 vs baseline | – | +0.029 / +0.45 ms | +0.081 / +0.86 ms |

So the **latency is added by the service's own threads**, not by Beyla: Beyla's process is never waited for (if it were too slow, events would be dropped, not requests delayed; it was not short of CPU, §12.7).

### 12.2 The extra CPU is a fixed amount of tracing work per request

The obvious way to read the overhead, variant CPU minus baseline CPU, gave results that cannot be true: the extra CPU of eBPF **fell** from 63 to 43 µs per request as the response grew from 0 to 64 KB (agent: 28 → 14 µs), although the tracing does exactly the same per request (the same probes, the same 1 or 3 spans). The two repetitions agree within 1–2 µs, so it is not noise. The cause is a side effect that the subtraction includes: **thread wake-ups**.

A Go service that is not fully busy parks its idle threads (futex sleep) and wakes one for the next request. Each park / wake-up costs CPU in the kernel: system calls, a context switch, the scheduler briefly spinning while it looks for work. The baseline already pays this 3–6 times per request at these loads. The tracing work changes the timing of the threads slightly and **can add or remove wake-ups**: with small responses eBPF adds about one per request (+1.08 voluntary context switches per request at 0 B), with 64 KB responses none (+0.05), because the baseline itself already wakes 5.7 times per request there (4.3 at 0 B). Plotting the extra CPU against the extra wake-ups puts all 16 single-process points of all factors on one line per technique:

![Fixed cost + wake-ups](images/24-cpu-fixed-plus-wakeups.png)

| Extra CPU per request in the service | fixed tracing work | per extra wake-up | largest deviation of a point |
|---|---|---|---|
| agent | 18.5 µs | 28 µs | 4 µs |
| eBPF (probes; + Beyla's process 7 µs) | 42.9 µs | 21 µs | 10 µs |

With the wake-up part taken out, the tracing work is **flat** across response size, request size, waiting time, CPU time and rate (bold lines; the thin lines are the raw differences):

![Factors: CPU](images/21-factors-cpu.png)

The same effect explains why the CPU per request of every Go variant **falls as the load rises** (product-catalog baseline: 277 → 209 → 169 µs from 7,800 to 15,600 req/s): the fall is kernel time (156 → 106 → 79 µs) and follows the voluntary context switches (4.7 → 2.8 → 1.9 per request). At a higher rate a thread finds the next request before it parks, and one network poll returns several ready connections, so the wake-up cost is shared by more requests. Because the tracing work stays the same while the baseline gets cheaper, **the overhead in percent rises with load** (eBPF +29% → +37%) although in µs per request it does not.

### 12.3 Which factors matter, and how much

Measured with the test service (one process, 2,000–20,000 req/s, ≤ 1 of 4 vCPUs busy) unless noted. CPU = tracing work per request after removing the wake-up side effect (§12.2); latency = extra p50 (p95 moves by the same amount where it moves at all, §12.4); memory = extra memory on the host.

| Factor (range tested) | CPU: agent | CPU: eBPF | Latency: agent | Latency: eBPF | Memory: agent | Memory: eBPF |
|---|---|---|---|---|---|---|
| Response body (0 B – 64 KB) | **none** (17 → 19 µs) | **none** (47 → 49 µs) | none (+0.01–0.02 ms) | none (+0.04 ms) | none | none |
| Request body, POST (0 B – 64 KB) | none (15–21 µs) | weak: +5 µs at 64 KB | none | weak: +0.01 ms at 64 KB | none | none |
| Waiting time in the handler (0 – 10 ms) | none | none | none (+0.02 ms¹) | none (+0.04–0.05 ms¹) | none | none |
| CPU time in the handler (0.1 – 1 ms) | none (14–22 µs) | weak (49–61 µs) | none | none | none | none |
| Request rate (2,000 – 20,000 req/s) | none (22 → 19 µs) | none (49 → 43 µs) | p50 none; **p95: strong, through utilisation** (§12.4) | same, stronger | +2–3 MB (buffers) | Beyla +8 MB (292 → 300 MB) |
| **Traced operations per request** (0 – 4 outgoing HTTP calls) | **strong: +17 µs per call** | **strong: +110 µs per call** | **+0.01–0.03 ms per call** | **+0.11–0.15 ms per call** | none | Beyla +6–9 MB |
| **Number of instrumented processes** (1 – 20, same total traffic) | **per request: unchanged** (23–28 µs measured in the processes) | **per request: unchanged** (51–64 µs measured in the processes) | none | none | **strong: +3–5 MB per process** (+10 MB per different executable) | **shared: Beyla ~296 MB + 0.2 MB per process** |
| Thread wake-ups (a side effect of timing, not a request property) | +28 µs each | +21 µs each | – | – | – | – |
| Service CPU utilisation (product-catalog, 2.2 – 3.4 of 4 cores, step 1) | – | – | **p95: strong** | **p95: strong** | – | – |

¹ With a 1 ms wait both techniques add 0.02–0.04 ms more at p50 than with 0 or 10 ms (agent +0.061, eBPF +0.082 ms); `time.Sleep(1 ms)` takes 1.50 ms in the baseline, so this is probably how the extra work falls against Go's timer checks. Not investigated further.

**What the strong factors have in common:** the overhead is paid **per traced operation**. A request is one operation; each outgoing call adds a client operation and, here, a whole traced server request on the receiving side. Bytes, waiting time and the handler's own CPU work are not probed, so they cost nothing extra. Per operation, eBPF costs 2.3–6.5× the agent: for the outgoing call, its probes on the client side (and Beyla's trace-context propagation into the outgoing request) plus the receiving side. Beyla also creates more spans: 3 per incoming HTTP request (server + 2 internal) against the agent's 1, and 7 / 19 against 3 / 9 with 1 / 4 outgoing calls; its own process costs 7 µs per request plus ~12 µs per outgoing call.

### 12.4 Latency: a fixed delay per operation, plus queueing when the service is busy

![Factors: latency](images/22-factors-latency.png)

**At low utilisation the added latency is a fixed delay per request**, the CPU time of the tracing work on the request path: **eBPF +0.033–0.053 ms at p50, the agent +0.004–0.026 ms** (with a 1 ms wait +0.08 / +0.06 ms, footnote of §12.3), whether the request returns 0 B or 64 KB, waits 10 ms or computes 1 ms. A 10 ms request gets +0.5%, a 0.2 ms request +20%. It is not a percentage of the request.

**p95 behaves the same at low utilisation**: it moves by about the fixed delay (eBPF +0.03–0.05 ms) or stays within the ±0.01 ms noise. "Doubling" the tail needs a busy service:

![Latency vs utilisation](images/16-latency-vs-utilisation.png)

With product-catalog, at the same request rate the eBPF variant keeps the service's 4 vCPUs busier (3.38 instead of 2.64 cores at 15,600 req/s), so requests more often wait for a free thread; the wait is what grows the tail (p95 +0.86 ms, +93%). At the **same utilisation** the tails are the same:

| At ~2.65 busy cores (product-catalog) | req/s | p50 | p95 |
|---|---|---|---|
| baseline | 15,600 | 0.534 ms | 0.925 ms |
| eBPF (transparent / exporting) | 7,800 | 0.598 / 0.595 ms | 0.850 / 0.850 ms |

![One request's latency](images/20-request-latency-budget.png)

So the latency split between the service and Beyla is: **all of it comes from the service**, directly (the fixed tracing work on the request path) and indirectly (the extra CPU raises utilisation, and at high utilisation requests queue). Beyla's process adds nothing to a request.

### 12.5 Several instrumented processes: CPU is not shared, memory is

**CPU is paid per request in every process.** With 1, 5, 10 or 20 processes sharing the same 5,000 req/s, the extra CPU per request stayed at eBPF 51–64 µs and agent 23–28 µs (product-catalog, step 2: 1 vs 3 processes at 7,800 req/s, +65.2 vs +64.4 µs). The probes are attached to the executable and run in whichever process calls the function. The per-process numbers include wake-ups (not measurable for several processes, §12.9), so they are a little higher than the tracing work. Only Beyla's own process is shared, and it grows with the work: 7 µs per request with 1 process, 10 µs with 20.

**Memory is per process for the agent and per host for Beyla:**

![RAM vs processes](images/23-ram-vs-processes.png)

| Extra memory on the host | 1 process | 5 | 10 | 20 |
|---|---|---|---|---|
| agent (private memory of the processes) | 5 MB | 18 MB | 33 MB | 59 MB |
| eBPF (Beyla's cgroup + the processes) | 296 MB | 298 MB | 299 MB | 301 MB |

- **The agent costs ~3–5 MB of private memory per process** (span buffers, exporter, a larger heap) plus a **binary ~10 MB larger**. Replicas of the same executable share the binary's pages; different services don't.
- **Beyla costs ~296 MB once per host** at this load (265 MB idle; ~245 MB of it are BPF maps, allocated when its programs load, sized by its configuration, shared by all instrumented processes), **+0.2 MB per additional process**. The same for two different executables (step 2 memory test: 265–267 MB idle for one or two services).
**Measured with different services (step 4, 2026-10-08).** The numbers above are replicas of one executable, and the page cache of the binaries was not charged to the runs. Step 4 repeated the comparison with **5, 10 and 20 different executables** (copies of the test service under different names) and dropped the page cache before every run, so each run is charged for the binaries it maps (Beyla: its own 131 MB binary too):

![RAM with different services](images/26-ram-different-services.png)

| Extra memory on the host (5,000 req/s in total) | 5 services | 10 | 20 | 10 replicas of one |
|---|---|---|---|---|
| agent | +71 MB (14 per service) | +139 MB (14) | +268 MB (13) | +46 MB (4.6 per process) |
| eBPF (Beyla's cgroup; the services themselves ±2 MB) | 383 MB | 402 MB | 440 MB | 368 MB |

- **The agent: ~13 MB per different service** (~4–5 MB of private memory + its ~9 MB larger binary, which replicas share).
- **Beyla: ~364 MB once + ~3.7 MB per additional different executable** (its probe set and the state it keeps per executable); replicas add almost nothing.
- **Break-even: ~38 different services** on one host (linear fit, 5–20 measured), **~80 replicas** of one service. For product-catalog (agent +11 MB per process) about 35–40 different services. Below that, Beyla needs more memory than the agents; above it, less.

### 12.6 Optimisation paths: what Beyla's configuration can and cannot save

Measured in step 4 (2026-10-08): product-catalog at 15,600 req/s, 2 repetitions per configuration, interleaved with the baseline ([`raw/step4/step4.md`](raw/step4/step4.md)). Beyla v3.36's effective configuration shows what is adjustable: context propagation is already off by default (no kernel TCP / traffic-control programs are attached), and **there is no setting for the size of its BPF maps**, so its ~245 MB of maps can't be reduced by configuration.

![Beyla options](images/25-beyla-options.png)

| eBPF configuration (mean of 2 runs) | extra CPU in the service | in Beyla | **total** | Δp50 / Δp95 | spans / request |
|---|---|---|---|---|---|
| reference (step 1 configuration) | +46.7 µs | 15.8 µs | **+62.5 µs** | +0.088 / +0.81 ms | 2 |
| internal metrics off (no BPF run-time statistics) | +45.9 µs | 15.6 µs | **+61.5 µs** | +0.082 / +0.80 ms | 2 |
| + ring buffer read in larger batches (wake-up after 1,000 events instead of 500) | +45.3 µs | 14.8 µs | **+60.1 µs** | +0.078 / +0.77 ms | 2 |
| internal metrics off + gRPC only (no SQL spans) | +44.8 µs | 12.9 µs | **+57.8 µs** | +0.073 / +0.71 ms | 1 |

- **Configuration saves at most 2–7%**: internal metrics off −1 µs, larger batches −1.4 µs more (in Beyla's process), and dropping the SQL spans −4.7 µs, at the price of half the trace. Repetitions differ by ≤ 2.3 µs. Much larger batches lose data: waking Beyla only every 4,000 events overflowed the ring buffer and exported ~2% of the spans (smoke test).
- **The bulk is fixed by the mechanism**: ~45 µs of probes in the service's threads per request, mostly goroutine tracking, which Beyla needs to link the spans of a request and which can't be switched off.
- **Paths outside the configuration**: a newer kernel (uprobes and return probes are markedly cheaper than on WSL's 6.6; ~half of the probe cost here is the trap mechanism), tracing fewer operations per request (each costs ~50–110 µs, §12.3), and CPU headroom (the tail cost comes from utilisation, §12.4).
- **Not helpful:** sampling or turning the export off (transparent ≈ eBPF in the service), giving Beyla more CPU (§12.7).

### 12.7 Is Beyla short of CPU?

No. Beyla's process on its one vCPU: 1-second samples p99 0.13 / 0.26 / 0.39 cores at 7,800 / 15,600 / 23,400 req/s (one ~0.85 peak per run at attach), internal queue capacity ratio 0, every span exported (2.000 per request with product-catalog, 3.000 with the test service), no lost events. A second vCPU would not change the service's CPU or latency, so it was not tested.

### 12.8 Shorter Go measurements

Tasks 04 and 06 used 15 min warmup + 15 min measured per run. The data show that a Go service needs far less:
- **Warmup.** Over all 16 step-1 runs, the app's CPU is stable once the 2-minute load ramp ends: the first 2 minutes after the ramp are within −0.9…+0.2% of the 15-minute mean (median −0.4%). Go has no JIT, and its heap and thread pool settle within seconds.
- **Measurement.** Step 3 used 60 s warmup + 4 min, analysing minutes 0–3: repetitions agree within 1% on CPU per request; a step-2 2-minute run gave 0.2152 ms/req against 0.2151 from a 15-minute period.
- **End of run.** In every step-1 run, the CPU of the last 5 s of load is within −1.6…+0.9% of the analysis period (last 10 s: −1.6…+0.7%): no fall at the end. The analysis periods at 11,700 req/s end exactly at the scheduled end of the load, so they did include those last 5 s; the result is unaffected, but the rule should exclude them.

- **Check (step 4, product-catalog at 15,600 req/s, 2 min warmup + 4 min, minutes 0–3):** baseline 169.6 / 169.1 µs per request in two repetitions against **169.5 µs** from step 1's 15 + 15 min period; eBPF's extra CPU +62.5 µs against +62 µs. The short profile reproduces the long one within 0.3%.

**Proposal for Go:** 2 min warmup (1 min ramp + 1 min steady) + 4 min measured, analysis period = minutes 0–3 of the measured window, always ending ≥ 60 s before the load stops; two repetitions instead of one 30-minute run. **7 min per run instead of 30** (≈4×), or ~2× with the second repetition, which also gives a noise estimate. For latency tails at high utilisation keep ≥ 3 one-minute windows.

### 12.9 Measurement notes

- **Beyla switches on the kernel's BPF run-time statistics itself** (`BPF_ENABLE_STATS`; `kernel.bpf_stats_enabled` stays 0) to report its internal metric `beyla_bpf_probe_latency_seconds_total`, which the benchmark's `internal_metrics` configuration enables. Every eBPF program run therefore carried two extra timestamps in all Beyla runs (expected 2–4 µs per request; measured in step 4: −1 µs total with internal metrics off, §12.6), the same in transparent and eBPF. It also gave the per-probe data of §12.1.
- **Context switches of multi-process runs** are not available: the sampler reads them from the unit's main process (a shell that starts the processes). The CPU and memory of those runs come from the cgroup and are complete.
- **The test service is not product-catalog**: HTTP instead of gRPC, no database; its tracing work per request is of the same size (eBPF probes 43 µs vs 47 µs in product-catalog, agent 19 vs 18 µs). The conclusions are about the mechanisms, which are the same.

## 13. Limitations

- **One Go service, one host, WSL2.** uprobe costs depend on the kernel, the CPU and how often the probed functions run; Go services are probed more heavily than other runtimes (goroutine tracking).
- **Levels below task 04's 60%:** the Beyla variants saturate at 23,400 req/s, so the levels are 40 / 30 / 20% of task 04's maximum (user decision).
- **One analysed run per variant and level** (repetition 1); repetition 2 of the Beyla variants is the check (§10). Idle: one 5-minute run per variant.
- **Many services:** measured with up to 20 different executables (copies of one small service); the break-even of ~38 is extrapolated linearly beyond 20. Real services differ in binary size and in what the agent keeps per process.
- **Traces differ in attributes** (§11): the comparison is for the same span tree, not identical spans.
- **eBPF program statistics** were in fact active in every Beyla run (Beyla enables them for its internal metrics, §12.9): ~2–4 µs per request included in the Beyla numbers.
- **Steps 2–3 use a small HTTP test service** and short runs (2–5 min), single runs except the response-size and waiting-time series (2 repetitions, noise ≤ 2.3 µs CPU / 0.01 ms latency per request). The test service runs at ≤ 1 of 4 vCPUs, so its latency results describe a service that is not busy; the utilisation effect comes from product-catalog (§12.4).

## 14. Recommendations

1. **Use eBPF (Beyla) where changing or rebuilding the service is not an option**, and budget for it: in a busy Go service ~+30–37% CPU in the service itself, ~265–330 MB for Beyla per host (mostly BPF maps in the kernel, not visible in its RSS), and ~30% less headroom before saturation.
2. **Where the service can be rebuilt, the compile-time agent (or native SDK) is ~3× cheaper in CPU and, for a single service, ~29× in memory**, and its traces follow the OTel SDK's conventions with in-process detail (DB name, pid, client port).
3. **Limit what Beyla probes** (`otel_traces_export.instrumentations`, discovery) and **watch the goroutine tracking cost** in Go: `runtime.casgstatus` alone is ~29% of the probe time.
4. **Expect different attribute names from Beyla than from SDK-based tracing**; plan a collector transform if dashboards rely on the older RPC conventions.
5. **Exporting is cheap, capturing is not:** sampling in Beyla doesn't reduce the probe cost (transparent ≈ ebpf).
6. **Judge the cost per traced operation, not in percent** (§12.3): eBPF ~45–50 µs of CPU and ~0.04 ms of latency per incoming request and ~110 µs / ~0.11–0.15 ms per outgoing call (agent ~18 µs / ~0.02 ms and ~17 µs / ~0.01–0.03 ms), regardless of payload size and request duration. It matters for short, frequent requests and for request paths with many calls, hardly for slow requests. Keep CPU headroom: the tail growth comes from the extra utilisation.
7. **Count CPU per instrumented process, memory per host** (§12.5): the probe cost is paid in every process; Beyla's ~300–440 MB is shared and becomes cheaper than per-process agents from ~38 different services (~80 replicas of one).
8. **Go benchmarks can be ~4× shorter** (§12.8): 2 min warmup + 4 min measured, analysis on minutes 0–3, ending ≥ 60 s before the load stops.

## 15. Data

| What | Where |
|---|---|
| Analysis used (5-min periods, r1) | [`raw/all/stable/`](raw/all/stable/): `comparison.md`, `summary.json/csv`, `windows.md/json`, `flatness.txt`, charts |
| Whole window, every run incl. r2 | [`raw/all/whole-window/`](raw/all/whole-window/) |
| Per-run files | [`raw/final/runs/`](raw/final/runs/), [`raw/final-b/runs/`](raw/final-b/runs/): `run.json`, `k6-summary.json`, `samples.csv`, Beyla log / config / internal metrics |
| Idle runs | [`raw/idle/`](raw/idle/) |
| Gate 1 (23,400 req/s) | [`raw/gate-23400/`](raw/gate-23400/) |
| Smoke, calibration | [`raw/smoke/`](raw/smoke/), [`raw/calibration/`](raw/calibration/) |
| Traces and comparison | [`raw/traces/`](raw/traces/) (stages A/B/C, mapping, snapshots, timing) |
| eBPF program statistics, mode check | [`raw/harness-check/`](raw/harness-check/), [`raw/mode-check/`](raw/mode-check/) |
| Step 2 (scenario service, scale, eBPF programs) | [`raw/step2/`](raw/step2/) (`step2.md`, `runstats.txt`, `runs/`) |
| Step 4 (Beyla options, different services, 22 runs) | [`raw/step4/`](raw/step4/) (`step4.md`, `step4.json`, `matrix.log`, `runs/`, `charts/`) |
| Step 3 (factor analysis, 81 runs) | [`raw/step3/`](raw/step3/) (`step3.md`, `step3.json`, `runstats.txt`, `matrix.log`, `runs/`, `charts/`) |
| Charts | [`images/`](images/) |
