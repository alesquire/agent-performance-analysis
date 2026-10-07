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
| **Total CPU per request, agent** | – | – | **+0.018 ms (+10.5%)** |
| **ebpf vs agent** (total CPU) | – | – | **+0.044 ms (+23.7%)** |
| **RAM: app + Beyla, ebpf** (Beyla = its cgroup: process + BPF maps in the kernel) | +314 MB (Beyla 314 MB, app +0.2) | +324 MB (Beyla 324) | +327 MB (Beyla 326, app +1.2) |
| RAM: agent | – | – | +11.2 MB (app) |
| Latency p50, ebpf / agent | +0.052 ms (+10%) / – | +0.048 ms (+9%) / – | +0.081 ms (+15%) / +0.029 ms (+5%) |
| Latency p99, ebpf / agent | +0.22 ms (+25%) / – | +0.74 ms (+71%) / – | +1.56 ms (+109%) / +0.74 ms (+52%) |
| **Max throughput** (closed loop, tests.md §5) | baseline 38,600 req/s | **ebpf 27,040 req/s (−30%)** | |

![Overhead vs request rate](images/06-overhead-vs-rate.png)

**In one sentence:** eBPF tracing needs **no change and no restart of the service**, but in this Go service it costs **about 3× the agent's CPU** (+29–37% vs +10.5%), **~320 MB more memory** (Beyla: ~245 MB of BPF maps in the kernel + its process), **twice the agent's tail latency**, and it **cuts the maximum throughput by 30%**; its traces carry the same span tree but **do not meet the attribute-similarity target** (keys 49%, values 91%).

Main findings:
- **The cost of eBPF tracing is in the service, not in Beyla.** Of the extra CPU, 75–80% is spent in the app's own threads: each request triggers ~77 uprobe hits whose eBPF programs and kernel traps run before the app can continue (§4). Beyla's process adds only 0.011–0.015 ms per request.
- **Capturing costs, exporting hardly does.** `transparent` and `ebpf` cost the app the same; exporting adds 0.004 ms per request in Beyla's process (+35% of Beyla's CPU, +1–2.5% of the total).
- **The agent's cost is user-space work (span objects, GC); eBPF's is kernel time.** The app's system-time share rises from 46% to 64% under eBPF; the Go heap and GC do not change. The agent instead adds GC (+67% GC CPU) and heap (+3 MB live).
- **Memory: Beyla takes ~310–330 MB under load and ~265 MB idle** (cgroup memory: ~245 MB of pre-allocated BPF maps in the kernel, invisible in RSS, + its process), against the agent's ~11 MB inside the app. It is per host: the same for one or two instrumented services (§12.9).
- **Idle cost is small:** Beyla uses 1.5 millicores with no traffic (§7).
- **Repeatability:** baseline and agent reproduce task 04 to within 0.4% (CPU per request) at 15,600 and 7,800 req/s (§10).
- **Traces:** the same 2-span tree per request, but different span names and attribute conventions; with the best configuration, 49% of keys and 91% of values match (target 90 / 80%; setup.md §3, §11).

**Step 2 (detailed analysis, §12; user questions §12.5, §12.7–§12.9):** the eBPF overhead is a **fixed cost per request** (~+0.04–0.07 ms of CPU, half in the eBPF programs, half in the uprobe trap mechanism), **independent of the response size (0 B–64 KB) and of the request's duration** (+0.036–0.074 ms at p50 whether the request takes 0.2 ms or 10.5 ms); **every instrumented service pays it** (3 services: same cost per request; only Beyla's process and memory are shared); the **p95 / p99 growth is a utilisation effect**: at equal app CPU the Beyla variants have no worse tail than the baseline. Goroutine tracking (`runtime.casgstatus`, 45 hits per request) is the largest single item.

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
| Levels | 15,600 / 11,700 / 7,800 req/s; agent at 15,600 only |
| Runs analysed | repetition 1: baseline, transparent, ebpf at each level + agent at 15,600 (10 runs); repetition 2 of transparent / ebpf as a check (§10) |
| CPU | app cgroup (incl. the eBPF programs and uprobe traps, which run in the app's threads) + Beyla's cgroup, per delivered request |
| Memory | app RSS, Beyla RSS, Go heap (gctrace) |
| Latency | k6 per-minute p50 / p90 / p99 in the period |
| Extra | idle runs (no requests), eBPF program statistics (`bpf_stats_enabled`, harness check), saturation at 23,400 req/s (gate 1) |

## 4. CPU

![CPU breakdown](images/08-cpu-breakdown.png)

| CPU per request, ms | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| baseline (app) | 0.2783 | 0.2098 | 0.1695 |
| agent (app) | – | – | 0.1873 (+0.018) |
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
| agent (app RSS) | – | – | 41.1 (+11.2) |
| transparent: app RSS / Beyla RSS / **Beyla cgroup** / **total** | 26.2 / 121 / **308** / **335** | 28.6 / 128 / **317** / **346** | 31.4 / 130 / **317** / **348** |
| ebpf: app RSS / Beyla RSS / **Beyla cgroup** / **total** | 26.0 / 128 / **314** / **340** | 28.1 / 136 / **324** / **352** | 31.1 / 139 / **326** / **357** |

Total = app RSS + Beyla's cgroup memory. **Beyla's cgroup memory includes ~245 MB of BPF maps** (hash / LRU maps that its eBPF programs share with its process, pre-allocated in the kernel and charged to the cgroup that created them); RSS shows only the process. (A first version of this report used Beyla's RSS; corrected 2026-10-07 after the memory test of §12.9.)

- **The app's memory is unchanged under eBPF** (+0.2–1.5 MB; Go live heap +0–0.7 MB within noise): nothing is allocated in the process.
- **Beyla takes 308–326 MB under load**: ~245 MB of BPF maps (fixed, allocated when its programs load), ~20 MB idle process memory, and 40–60 MB more under load (event and span buffers, growing with the rate; +7–10 MB when exporting). Its process RSS (120–140 MB) also counts its 131 MB Go binary's mapped pages.
- **The agent costs 11 MB inside the app**: a larger binary (+5.4 MB mapped) and a larger heap (+3 MB live, +5.5 MB heap goal), as in task 04.
- **Per instrumented service, eBPF costs ~29× the agent's memory here** (+327 vs +11 MB at 15,600 req/s). But Beyla's memory is per host, not per service: with two different services or three processes it stayed the same (§12.9), so per service it shrinks as more services share one Beyla.

## 6. Latency

![Latency](images/01-latency.png)

| ms | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| p50 baseline / transparent / ebpf (/ agent) | 0.543 / 0.598 / 0.595 | 0.540 / 0.593 / 0.588 | 0.534 / 0.612 / 0.615 / 0.563 |
| p90 | 0.698 / 0.778 / 0.777 | 0.734 / 0.884 / 0.871 | 0.788 / 1.268 / 1.279 / 1.026 |
| p95 | 0.749 / 0.850 / 0.850 | 0.807 / 1.101 / 1.079 | 0.925 / 1.793 / 1.788 / 1.373 |
| p99 | 0.871 / 1.083 / 1.090 | 1.039 / 1.832 / 1.779 | 1.425 / 3.030 / 2.983 / 2.169 |

- **p50 +0.05–0.08 ms** with eBPF (the probes are on the request path); the agent +0.03 ms.
- **The tail grows with load**: p99 +25% at 7,800 → +109% at 15,600 req/s. At 15,600 the app runs at 3.4 of 4 cores under eBPF (2.6 baseline), close to its limit, and queueing adds to the tail. The agent's p99 at the same rate: +52%.
- `transparent` and `ebpf` are the same within noise: the latency cost is the capture, not the export.

## 7. Idle and startup

![Idle](images/09-idle.png)

| No requests (60 s settle + 300 s measured, 1 run each) | App CPU | App RSS | Beyla CPU | Beyla RSS | Beyla cgroup memory |
|---|---|---|---|---|---|
| baseline | 0.00 millicores | 14.9 MB | – | – | – |
| agent | 0.15 millicores | 21.9 MB | – | – | – |
| transparent | 0.00 | 14.2 MB | 1.53 millicores | 81.7 MB | 342 MB (incl. page cache) |
| ebpf | 0.00 | 14.9 MB | 1.48 millicores | 77.1 MB | 267 MB |

- **Idle, Beyla costs ~1.5 millicores and ~265 MB** (cgroup; ~80 MB process RSS + ~245 MB of BPF maps; the dedicated memory test of §12.9 gives 265–267 MB in four starts); the probes don't fire without traffic, so the app is unaffected.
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

## 12. Step 2: why eBPF costs what it costs (detailed analysis)

Task step 2 (added 2026-10-07) asks why Beyla affects CPU and latency so much and whether there is an optimisation path, with four ideas: (H1) one service pays all the taxes, (H2) the latency split between app and Beyla is hidden, (H3) p99 doubles even in transparent mode: report p95, check whether the addition is static or proportional (longer requests), and how the response size matters. A test service with configurable response size and request duration was added for it (setup.md §9); tests.md §11 lists the runs: **17 short runs (30 s + 120 s) in 46 minutes**, baseline → transparent pairs, one run per point, plus re-analysis of step 1. Data: [`raw/step2/step2.md`](raw/step2/step2.md).

### 12.1 H3: static, not proportional; independent of the response size

![Request duration](images/15-step2-duration.png)

| scenario-svc `/work?ms=N`, 5,000 req/s | p50 baseline | Δ p50 transparent | Δ p50 relative | Δ p95 | Δ p99 |
|---|---|---|---|---|---|
| 0 ms (`/payload` 0 B) | 0.179 ms | **+0.036 ms** | +20.0% | −0.006 ms | −0.007 ms |
| 1 ms | 1.505 ms | **+0.074 ms** | +4.9% | +0.061 ms | +0.079 ms |
| 10 ms | 10.530 ms | **+0.058 ms** | +0.6% | +0.042 ms | +0.042 ms |

**The latency added by the probes is a fixed amount per request** (+0.04–0.07 ms here), not a percentage: a 10 ms request gets +0.6%, a 0.2 ms request +20%. The extra CPU per request is also fixed (+36 µs for `/work`, +65 µs for the shortest request, see below); a request that waits (I/O, a database, another service) doesn't trigger more probes while it waits.

![Payload](images/14-step2-payload.png)

| scenario-svc `/payload?bytes=N`, 5,000 req/s | app CPU/req baseline | Δ app CPU/req | Beyla CPU/req | Δ p50 | Δ p95 | Δ p99 |
|---|---|---|---|---|---|---|
| 0 B | 122.5 µs | **+65.0 µs** | 4.2 µs | +0.036 ms | −0.006 | −0.007 |
| 200 B | 124.5 µs | +64.2 µs | 4.0 µs | +0.038 ms | −0.005 | −0.007 |
| 4 KB | 142.1 µs | +51.8 µs | 4.1 µs | +0.037 ms | +0.018 | +0.010 |
| 64 KB | 156.6 µs | +44.2 µs | 4.1 µs | +0.036 ms | +0.034 | +0.016 |

**The response size doesn't increase the overhead**: Beyla probes the read / write calls and the HTTP handler, not the bytes; the median latency gets the same +0.036 ms for 0 B and 64 KB. The extra CPU even falls slightly with bigger responses (44 vs 65 µs; not investigated: the probe hits per request stay the same, so the per-hit cost likely varies with what else the thread does). At this load (0.6–1.0 of 4 cores) p95 / p99 change by at most +0.03 ms.

**Rate:** at 15,000 instead of 5,000 req/s the extra CPU per request falls from 65 to 30 µs (scenario-svc 0 B) and the eBPF program time per request in product-catalog from 30 µs (7,800 req/s) to 23 µs (15,600 req/s) at the same 77.5 probe hits per request (§12.3); the likely reason is that busier threads keep the probe code and BPF maps in the CPU caches (not measured). Δ p50 stays +0.036 ms.

### 12.2 H2 / H3: the tail growth is a utilisation effect

![Latency vs utilisation](images/16-latency-vs-utilisation.png)

The probes run synchronously in the app's threads; Beyla's own process reads the ring buffer asynchronously on its own vCPU and can't delay a request (§12.5). So the latency split is: **all the added latency comes from the probe work in the app**, directly (the fixed +0.04–0.08 ms at p50) and indirectly through **higher CPU utilisation**, which makes requests queue. Plotted against the app's CPU, every variant follows the same tail curve:

| At ~2.65 app cores | req/s | p50 | p95 | p99 |
|---|---|---|---|---|
| baseline | 15,600 | 0.534 ms | 0.925 ms | 1.425 ms |
| transparent | 7,800 | 0.598 ms | 0.850 ms | 1.083 ms |
| ebpf | 7,800 | 0.595 ms | 0.850 ms | 1.090 ms |

At equal utilisation the Beyla variants have the **same or a better tail** than the baseline (at half the rate); only their median carries the fixed probe delay. The "p99 doubles" of §6 is the app running at 3.36 instead of 2.64 cores at the same rate. Under Beyla the service reaches a given tail at ~30% lower throughput, the same as its 30% lower maximum (§8).

### 12.3 Where the in-app CPU goes (E2)

![eBPF programs at 15,600 req/s](images/18-bpf-programs-15600.png)

At 15,600 req/s (product-catalog, transparent; per-program statistics):
- **77.5 probe hits per request**, **22.4 µs of eBPF program time**; the extra app CPU vs baseline is 45.7 µs, so **~23 µs (~300 ns per hit) is the uprobe mechanism itself**: the breakpoint trap into the kernel, the dispatch, and the return trampolines of the ~20 return probes per request. Half the cost is the probing, not the eBPF code.
- **Goroutine tracking is the largest item**: `runtime.casgstatus` fires 45 times per request (4.5 µs of program time + ~13.5 µs of trap overhead ≈ 40% of the extra CPU). Beyla needs it to follow a request across goroutines (gRPC hands each stream to a new goroutine, `database/sql` uses more) and to link the SQL span to the server span.
- Then the network (`netFdWrite` 3.5 µs, `netFdRead` 2.6 µs), HTTP/2 header parsing (2.3 µs), goroutine creation and the gRPC / SQL entry and exit probes (~1–1.5 µs each).
- The same 77.5 hits per request at every load level; the program time per request is 30.3 / 25.9 / 22.6 µs at 7,800 / 11,700 / 15,600 req/s (Beyla's internal metrics, every step-1 run, r1 and r2 within 0.4 µs).

**Optimisation paths** (not measured, user decision: no configuration changes in step 2): fewer probe hits per request (goroutine tracking is the expensive part; it is what links spans across goroutines), and a cheaper probe mechanism (newer kernels make uprobes and return probes markedly cheaper than WSL's 6.6). Sampling and the export settings don't help: transparent costs the app the same as ebpf.

### 12.4 H1: every instrumented service pays its own tax

![Scale](images/17-step2-scale.png)

| product-catalog, 7,800 req/s in total | app CPU/req baseline | transparent | **Δ in the app(s)** | Beyla CPU/req | Beyla RSS |
|---|---|---|---|---|---|
| 1 instance (step 1 period) | 0.2783 ms | 0.3435 ms | **+0.0652 ms** | 0.0113 ms | 121 MB |
| 3 instances on the same 4 vCPUs (step 2) | 0.3208 ms | 0.3851 ms | **+0.0644 ms** | 0.0112 ms | 110 MB |

**The tax is not split**: three instrumented processes pay the same probe cost per request as one (the uprobes are per executable, the work per call). What is shared: Beyla's own process (its CPU per request is the same; its memory did not grow with three processes, RSS 110 vs 121 MB) and its fixed ~265 MB / 1.5 millicores (§7, §12.9). On a host with many services, Beyla's process becomes cheaper per service; the in-service cost (75–80% of the CPU) does not.

### 12.5 Is Beyla short of CPU? (user question)

No. Beyla's process on its one vCPU: 1-second samples p99 0.13 / 0.26 / 0.39 cores at 7,800 / 15,600 / 23,400 req/s (one ~0.85 peak per run at attach), internal queue capacity ratio 0, every span exported (2.000 per request in ebpf), no lost events. Beyla reads the kernel ring buffer asynchronously: a slower Beyla would lose spans, not delay requests. A second vCPU wouldn't change the service's CPU or latency, so it was not tested.

### 12.6 Measurement note found in step 2

Beyla switches on the kernel's BPF run-time statistics itself (`BPF_ENABLE_STATS`; `kernel.bpf_stats_enabled` stays 0) to report its internal metric `beyla_bpf_probe_latency_seconds_total`, which the benchmark's `internal_metrics` configuration enables. Every eBPF program run therefore carried two extra timestamps in all Beyla runs of steps 1 and 2 (about 2–4 µs per request, i.e. some 5–8% of the probe overhead), the same in transparent and ebpf. Without internal metrics the overhead would be slightly lower.

### 12.7 Anatomy of one request: where the agent and eBPF add time (user question)

"Beyla's processing is asynchronous, yet eBPF adds up to +100% to the tail": both are true, because Beyla has two halves. **The eBPF probes run synchronously inside the service's threads**; only **Beyla's own process** (building spans from the events, exporting) is asynchronous. Measured at 15,600 req/s:

![One request's CPU](images/19-request-cpu-budget.png)

**eBPF mode** (transparent and ebpf alike): every probed function call stops the thread for a kernel trap and an eBPF program before it continues.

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

**Agent mode** (otelc): the hooks run inside the same calls as ordinary Go code; the export and the GC work happen in background goroutines of the service.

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

| Per request at 15,600 req/s | baseline | agent | eBPF (transparent) |
|---|---|---|---|
| Service CPU | 170 µs (91 user + 79 kernel) | 187 µs | 215 µs |
| … added **inline** in the request's threads | – | part of +12 µs (span hooks; the rest is the export goroutine) | **+46 µs**: probes in 4 phases (below) |
| … added in background goroutines of the service | – | export (part of +12 µs) + GC +5 µs | – |
| Beyla's process (asynchronous, own vCPU) | – | – | 11 µs |
| Δ p50 vs baseline | – | +0.029 ms | +0.078 ms |
| App CPU utilisation (4 vCPUs) | 2.64 cores | 2.92 | 3.36 |
| Δ p99 vs baseline | – | +0.74 ms | +1.61 ms |

**The same for latency** (each percentile split into the baseline's latency, the inline tracing work, and the rest = waiting / queueing):

![One request's latency](images/20-request-latency-budget.png)

At 15,600 req/s the inline probe work is only ~0.05 ms of eBPF's +0.08 ms at p50 and of its +0.86 / +1.56 ms at p95 / p99; the rest of the tail is waiting, because the service's CPUs are busier (3.36 vs 2.64 cores). At 7,800 req/s (2.68 cores) the same probes add +0.06–0.07 ms inline and only +0.01–0.15 ms of waiting. The agent's tail at 15,600 (+0.44 / +0.73 ms at p95 / p99) is waiting too, at 2.92 cores.

eBPF's inline probe cost by phase (program time + ~0.3 µs mechanism per hit): **goroutine tracking 24 µs** (54 hits), sending the response 10 µs (16 hits), receiving the request 8 µs (6 hits), `database/sql` 3 µs (2 hits).

**So where the latency comes from:**
1. **Inline work on the request path** raises every request's latency by its own CPU: eBPF ~+0.05–0.08 ms (all 46 µs are inline, plus the thread switches they add), the agent ~+0.03 ms. This is the p50 difference and the static part of §12.1.
2. **Utilisation** raises the tail: the service's 4 vCPUs are 84% busy under eBPF vs 66% in baseline at the same rate, so requests queue more often behind each other. The p99 difference is mostly this (§12.2: at equal utilisation the tails match).
3. **Beyla's own processing adds nothing to the request**: it reads the ring buffer after the fact on its own vCPU; if it were too slow, events would be dropped, not requests delayed (§12.5).

### 12.8 Why the CPU per request falls as the load rises (user question)

Baseline product-catalog, analysis periods (from the app cgroup's user / system time and the sampler's context switch counters):

| baseline | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| CPU per request | 277 µs | 209 µs | 169 µs |
| … user time | 122 µs | 103 µs | 91 µs |
| … **kernel time** | **156 µs** | **106 µs** | **79 µs** |
| **voluntary context switches per request** | **4.7** | **2.8** | **1.9** |

The fall is mostly kernel time, and it follows the context switches. At a low rate Go's worker threads run out of work after each request and park (futex sleep, epoll wait); the next request must wake them again: system calls, context switches, and the scheduler spinning briefly while it looks for work, all paid per request. At a higher rate a thread finds the next request before it parks, and one network poll returns several ready connections, so these fixed costs are shared by more requests. It is the same in task 04 (calibration: 0.51 ms at 2,000 req/s, 0.08 ms at 39,000 req/s, task 04 tests.md §5) and in every Go variant here.

What rises with the load in the summary's charts is the overhead **in percent** ("Go: native vs agent", "Overhead vs rate"): a roughly constant extra cost per request divided by a baseline that gets cheaper per request. In absolute terms the extra cost per request is flat or falls (eBPF +0.064 → +0.047 ms in the app from 7,800 to 15,600 req/s; the probes also get cheaper per hit when the threads are busy, §12.1).

### 12.9 Beyla's memory with more services (user question)

Idle test (2026-10-07, [`raw/step2/memory/`](raw/step2/memory/)): one Beyla started with product-catalog only, scenario-svc only, and both (two different Go executables), 60 s after start, two rounds:

| Beyla instruments | instrumented processes | cgroup memory | of which kernel (BPF maps etc.) | process RSS | BPF maps / programs |
|---|---|---|---|---|---|
| product-catalog | 1 | 265 MB | 245 MB | 79 MB | 138 / 148 (244 MB memlock) |
| scenario-svc | 1 | 265 MB | 245 MB | 79 MB | 138 / 148 |
| both (2 different services) | 2 | 266–267 MB | 246 MB | 77 MB | 138 / 148 |

Under load the 3-instance run (§12.4: three processes of one executable) also kept Beyla at the single-instance level (RSS 110 vs 121 MB).

**Beyla's memory is per host, not per service.** Its BPF maps (~245 MB) are created once, sized by Beyla's configuration rather than by the number of services, and shared by all instrumented processes; its process adds per instrumented executable only what it learns about the binary (offsets of the probed functions: too small to see here) and buffers that grow with the total event rate. **So the more services one Beyla instruments, the smaller its memory share per service** (~265 MB / N plus the traffic-dependent part). The CPU cost inside each service (§12.4) does not shrink that way.

## 13. Limitations

- **One Go service, one host, WSL2.** uprobe costs depend on the kernel, the CPU and how often the probed functions run; Go services are probed more heavily than other runtimes (goroutine tracking).
- **Levels below task 04's 60%:** the Beyla variants saturate at 23,400 req/s; the comparison with the agent is at 15,600 req/s only (8-hour budget, user decision).
- **One analysed run per variant and level** (repetition 1); repetition 2 of the Beyla variants is the check (§10). Idle: one 5-minute run per variant.
- **Beyla instruments only this service here;** on a host with many services, its process cost and memory would be shared, its in-process probe cost not.
- **Traces differ in attributes** (§11): the comparison is for the same span tree, not identical spans.
- **eBPF program statistics** were in fact active in every Beyla run (Beyla enables them for its internal metrics, §12.6): ~2–4 µs per request included in the Beyla numbers.
- **Step 2 runs are short** (30 s + 120 s) and single; the scale comparison (§12.4) mixes a 15-min step-1 period with a 2-min step-2 run.

## 14. Recommendations

1. **Use eBPF (Beyla) where changing or rebuilding the service is not an option**, and budget for it: in a busy Go service ~+30–37% CPU in the service itself, ~265–330 MB for Beyla per host (mostly BPF maps in the kernel, not visible in its RSS), and ~30% less headroom before saturation.
2. **Where the service can be rebuilt, the compile-time agent (or native SDK) is ~3× cheaper in CPU and, for a single service, ~29× in memory**, and its traces follow the OTel SDK's conventions with in-process detail (DB name, pid, client port).
3. **Limit what Beyla probes** (`otel_traces_export.instrumentations`, discovery) and **watch the goroutine tracking cost** in Go: `runtime.casgstatus` alone is ~29% of the probe time.
4. **Expect different attribute names from Beyla than from SDK-based tracing**; plan a collector transform if dashboards rely on the older RPC conventions.
5. **Exporting is cheap, capturing is not:** sampling in Beyla doesn't reduce the probe cost (transparent ≈ ebpf).
6. **Judge the eBPF cost per request, not in percent** (step 2): ~+0.05 ms of CPU and latency per request regardless of payload and duration; it matters for short, frequent requests (+20–37%) and hardly for slow ones (+0.6% at 10 ms). Keep CPU headroom: the tail growth comes from the extra utilisation.
7. **Count the cost per instrumented service**, not per host: only Beyla's own process is shared.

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
| Charts | [`images/`](images/) |
