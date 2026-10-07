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
| **RAM: app + Beyla, ebpf** | +128.6 MB (Beyla 128 MB, app +0.2) | +136.2 MB | +140.6 MB (Beyla 139 MB, app +1.2) |
| RAM: agent | – | – | +11.2 MB (app) |
| Latency p50, ebpf / agent | +0.052 ms (+10%) / – | +0.048 ms (+9%) / – | +0.081 ms (+15%) / +0.029 ms (+5%) |
| Latency p99, ebpf / agent | +0.22 ms (+25%) / – | +0.74 ms (+71%) / – | +1.56 ms (+109%) / +0.74 ms (+52%) |
| **Max throughput** (closed loop, tests.md §5) | baseline 38,600 req/s | **ebpf 27,040 req/s (−30%)** | |

![Overhead vs request rate](images/06-overhead-vs-rate.png)

**In one sentence:** eBPF tracing needs **no change and no restart of the service**, but in this Go service it costs **about 3× the agent's CPU** (+29–37% vs +10.5%), **~130 MB more memory** (Beyla's process), **twice the agent's tail latency**, and it **cuts the maximum throughput by 30%**; its traces carry the same span tree but **do not meet the attribute-similarity target** (keys 49%, values 91%).

Main findings:
- **The cost of eBPF tracing is in the service, not in Beyla.** Of the extra CPU, 75–80% is spent in the app's own threads: each request triggers ~77 uprobe hits whose eBPF programs and kernel traps run before the app can continue (§4). Beyla's process adds only 0.011–0.015 ms per request.
- **Capturing costs, exporting hardly does.** `transparent` and `ebpf` cost the app the same; exporting adds 0.004 ms per request in Beyla's process (+35% of Beyla's CPU, +1–2.5% of the total).
- **The agent's cost is user-space work (span objects, GC); eBPF's is kernel time.** The app's system-time share rises from 46% to 64% under eBPF; the Go heap and GC do not change. The agent instead adds GC (+67% GC CPU) and heap (+3 MB live).
- **Memory: Beyla's process is ~120–140 MB under load and ~80 MB idle**, against the agent's ~11 MB inside the app.
- **Idle cost is small:** Beyla uses 1.5 millicores with no traffic (§7).
- **Repeatability:** baseline and agent reproduce task 04 to within 0.4% (CPU per request) at 15,600 and 7,800 req/s (§10).
- **Traces:** the same 2-span tree per request, but different span names and attribute conventions; with the best configuration, 49% of keys and 91% of values match (target 90 / 80%; setup.md §3, §11).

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

| RSS, MB | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| baseline (app) | 25.8 | 28.0 | 29.9 |
| agent (app) | – | – | 41.1 (+11.2) |
| transparent: app / Beyla / total | 26.2 / 121.0 / 147.2 | 28.6 / 128.4 / 157.0 | 31.4 / 129.6 / 161.0 |
| ebpf: app / Beyla / total | 26.0 / 128.4 / 154.4 | 28.1 / 136.1 / 164.2 | 31.1 / 139.4 / 170.5 |

- **The app's memory is unchanged under eBPF** (+0.2–1.5 MB; Go live heap +0–0.7 MB within noise): nothing is allocated in the process.
- **Beyla's process holds 120–140 MB under load**, growing with the rate (span buffers, BPF ring buffer, goroutine maps), +7–10 MB when exporting. It is a 131 MB Go binary itself.
- **The agent costs 11 MB inside the app**: a larger binary (+5.4 MB mapped) and a larger heap (+3 MB live, +5.5 MB heap goal), as in task 04.
- **Per service instance, eBPF costs ~12× the agent's memory** (+140 vs +11 MB). One Beyla process can instrument several services on a host; this was not measured (one service here).

## 6. Latency

![Latency](images/01-latency.png)

| ms | 7,800 req/s | 11,700 req/s | 15,600 req/s |
|---|---|---|---|
| p50 baseline / transparent / ebpf (/ agent) | 0.543 / 0.598 / 0.595 | 0.540 / 0.593 / 0.588 | 0.534 / 0.612 / 0.615 / 0.563 |
| p90 | 0.698 / 0.778 / 0.777 | 0.734 / 0.884 / 0.871 | 0.788 / 1.268 / 1.279 / 1.026 |
| p99 | 0.871 / 1.083 / 1.090 | 1.039 / 1.832 / 1.779 | 1.425 / 3.030 / 2.983 / 2.169 |

- **p50 +0.05–0.08 ms** with eBPF (the probes are on the request path); the agent +0.03 ms.
- **The tail grows with load**: p99 +25% at 7,800 → +109% at 15,600 req/s. At 15,600 the app runs at 3.4 of 4 cores under eBPF (2.6 baseline), close to its limit, and queueing adds to the tail. The agent's p99 at the same rate: +52%.
- `transparent` and `ebpf` are the same within noise: the latency cost is the capture, not the export.

## 7. Idle and startup

![Idle](images/09-idle.png)

| No requests (60 s settle + 300 s measured, 1 run each) | App CPU | App RSS | Beyla CPU | Beyla RSS |
|---|---|---|---|---|
| baseline | 0.00 millicores | 14.9 MB | – | – |
| agent | 0.15 millicores | 21.9 MB | – | – |
| transparent | 0.00 | 14.2 MB | 1.53 millicores | 81.7 MB |
| ebpf | 0.00 | 14.9 MB | 1.48 millicores | 77.1 MB |

- **Idle, Beyla costs ~1.5 millicores and ~80 MB**: its pipeline and ring-buffer polling; the probes don't fire without traffic, so the app is unaffected.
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

## 12. Limitations

- **One Go service, one host, WSL2.** uprobe costs depend on the kernel, the CPU and how often the probed functions run; Go services are probed more heavily than other runtimes (goroutine tracking).
- **Levels below task 04's 60%:** the Beyla variants saturate at 23,400 req/s; the comparison with the agent is at 15,600 req/s only (8-hour budget, user decision).
- **One analysed run per variant and level** (repetition 1); repetition 2 of the Beyla variants is the check (§10). Idle: one 5-minute run per variant.
- **Beyla instruments only this service here;** on a host with many services, its process cost and memory would be shared, its in-process probe cost not.
- **Traces differ in attributes** (§11): the comparison is for the same span tree, not identical spans.
- **eBPF program statistics** come from a 2,000 req/s harness check with `bpf_stats_enabled=1`, not from the measured runs (the statistics add a little cost).

## 13. Recommendations

1. **Use eBPF (Beyla) where changing or rebuilding the service is not an option**, and budget for it: in a busy Go service ~+30–37% CPU in the service itself, ~130 MB for Beyla per host, and ~30% less headroom before saturation.
2. **Where the service can be rebuilt, the compile-time agent (or native SDK) is ~3× cheaper in CPU and ~12× in memory**, and its traces follow the OTel SDK's conventions with in-process detail (DB name, pid, client port).
3. **Limit what Beyla probes** (`otel_traces_export.instrumentations`, discovery) and **watch the goroutine tracking cost** in Go: `runtime.casgstatus` alone is ~29% of the probe time.
4. **Expect different attribute names from Beyla than from SDK-based tracing**; plan a collector transform if dashboards rely on the older RPC conventions.
5. **Exporting is cheap, capturing is not:** sampling in Beyla doesn't reduce the probe cost (transparent ≈ ebpf).

## 14. Data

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
| Charts | [`images/`](images/) |
