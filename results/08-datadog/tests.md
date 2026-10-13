# Task 08 — tests (Java first)

> **Status (2026-10-10 16:02 GMT+4): Java gate running (→ ~17:01), campaign follows automatically (→ ~03:20).**
> Go, .NET, Python follow the same pattern later.

## 1. In brief

| Question | Test |
|---|---|
| Are task 03's OTel / baseline figures still valid? | **Re-test**: baseline + OTel agent at 60% (5,160 req/s), 1 run each, compared with task 03 (§3) |
| What do Datadog and Dynatrace cost vs baseline? | **Campaign**: baseline, Datadog (`dd`), Dynatrace (`dt`) at 20 / 40 / 60%, 2 repetitions (§4) |
| What does the real Datadog Agent add on the host? | `dd-real` at 60%, 2 repetitions (§4) |
| Is the trace content comparable? | Trace capture and comparison (§2, done) |

## 2. Variants and trace content (done)

| Variant | What runs | Traces go to |
|---|---|---|
| `baseline` | PetClinic, no tracing (task 03 `app03-base`) | – |
| `otel-agent` | + OTel Java agent 2.31.1, task 03 settings | collector OTLP → nop |
| `dd` | + dd-java-agent 1.67.1, equalized (below) | collector `datadog` receiver → nop |
| `dd-real` | as `dd` | **real Datadog Agent 7.84.2** → local fake intake (no data leaves the VM) |
| `dt` | + Dynatrace OneAgent 1.347.53 app-only (`LD_PRELOAD`), **as shipped** | Dynatrace tenant (internet; host VPN off) |

**Datadog settings** (`scripts/java.env`): every trace kept (`dd.trace.sample.rate=1`, rate limit raised from 100
to 1,000,000 traces/s), and everything OTel's agent does not do switched off: client stats, runtime metrics / JMXFetch,
telemetry, profiler, AppSec / IAST, remote config, data streams, crash tracking, dynamic instrumentation, code origin.
Log injection stays on (OTel's agent does it too).

**Dynatrace settings**: defaults, except the extras switched off in the tenant before the first `dt` run (CPU sampling,
allocation profiling, live debugger, JVM / extension metrics, software-component reporting;
[features.md §4](features.md#4-dynatrace)). Adaptive Traffic Management stays on: ≈ 1,000 traces / min exported.

**Trace content** (captured requests; [`raw/traces-java/semantic.md`](raw/traces-java/semantic.md), raw keys in
[`comparison.md`](raw/traces-java/comparison.md)). Attributes are matched **by meaning, not renamed** (user decision
2026-10-10): e.g. `db.statement` ↔ Datadog's resource name, `client.address` ↔ `peer.ipv4`, `url.scheme` / `server.port`
↔ `url.full`.

| | OTel agent | Datadog | Note |
|---|---|---|---|
| Spans per request (k6 mix) | 6.15 | **6.40** (+4%) | different trees (below) |
| Span attributes per request (mix) | 43 | **57** w/o Datadog internal tags, 115 with them | |
| Attribute bytes per request (mix) | 1,384 | **1,292** w/o internal tags, **3,324** with them | internal tags (`_dd.*`, sampling, ids) are sent too |
| Same meaning, matched spans: keys / values | – | **81% / 100%** | raw names: 12% / 23% |
| Same meaning, all spans (unmatched span = 0) | – | 38% | span-tree difference |
| Process / resource information | 19 keys | 10 keys; 53% / 100% | OTel adds host / OS / runtime details |

- **Span trees**: Datadog has no Hibernate ≥ 6 instrumentation; OTel has no controller / render spans. Switching
  Datadog's `spring-web` integration off would remove those two spans but also the route (span named just `GET`).
- **Missing on each side** (matched spans): OTel-only `db.connection_string`, `db.sql.table`,
  `network.protocol.version`; Datadog-only `db.client.connection.pool.name`, peer service (`service.name` = `h2`),
  `servlet.context`.
- **Volume is comparable** in meaningful content (1,384 vs 1,292 bytes); Datadog's wire volume is ~2.4× because of its
  internal tags.

## 3. Re-test of task 03 (gate)

Baseline and OTel agent at 5,160 req/s, 900 s warmup + 900 s measure, same harness as task 03 (now with the contrib
collector, which also listens for Datadog). ~1 h.

| Metric (task 03, 60%) | Value | Re-test passes if |
|---|---|---|
| CPU per request, baseline | 0.4153 ms | within ±3% |
| CPU per request, OTel agent | 0.4718 ms (+13.6%) | within ±3%; overhead within ±3 pp |
| RSS + metaspace, both | task 03 §4 | within ±20 MB |
| Spans per request, OTel agent | 6.15 | ±1% |

Pass → task 03's OTel figures (all levels, native and agent) are reused in the comparison. Fail → OTel agent joins the
campaign (+3 h).

## 4. Campaign

| Parameter | Value |
|---|---|
| Variants | `baseline`, `dd`, `dt` at every level; `dd-real` at 60% only |
| Levels | 60 → 40 → 20% of 8,600 = 5,160 / 3,440 / 1,720 req/s (task 01 / 03), heaviest first |
| Repetitions | 2, interleaved: baseline → dd → dt (→ dd-real at 60%) per level and repetition |
| Warmup / measure | 900 s / 900 s, 60 s latency windows; analysis on the most stable 5-min period per level (task 03 rule) |
| Runs / duration | 3 × 3 × 2 + 2 = **20 runs, ≈ 10.2 h** (+ 1 h re-test) |
| Metrics | app CPU per request, RSS + metaspace, latency p50 / p99, startup; `dd-real`: + Datadog Agent CPU / RSS; `dt`: + traces processed / kept per minute (Dynatrace counters) |

**Validity per run**: 0 failed requests, dropped iterations < 0.5%, clock skew ≈ 0; `dd`: spans per request ≈ 6.40
(every span at the collector); `dt`: Dynatrace `traces.processed` = requests sent.

**Before the start** (wsl-bench-env procedure B): only `Ubuntu-24.04` running, NAT, High performance, `vmmemWSL`
affinity (UAC), keep-alive; **host VPN off for the whole campaign** (`dt` runs need the tenant).

Progress: `watch -n 30 bash /mnt/d/Puzzle/jfr/JFR/results/08-datadog/scripts/progress-java.sh`.

## 5. Explaining the Java differences (plan)

> **Status (2026-10-11 23:05 GMT+4): research done (§5.3); measurements running 23:03 → ≈ 06:40 (§5.4).** Rule (task.md): a difference > 25% in CPU, RAM or latency
> must be explained. Trace model: [model.md §1](model.md#1-java-spring-petclinic-k6-mix).

### 5.1 What needs an explanation

| Java, 40% load | OTel agent | Datadog | Dynatrace | Expected |
|---|---|---|---|---|
| CPU per request vs baseline | +8.8% | **+14.9% (1.7×)** | **+29.3% (3.3×)** | Datadog ≈ OTel (same spans, +4%) |
| Memory (RSS + metaspace) | +90 MB | **+197 MB (2.2×)** | **+266 MB (3×)** | |
| Latency p50 | +0.02 ms | +0.03 ms | **+0.11 ms (5×)** | |
| Startup | +1.9 s | +1.1 s | **+5.6 s (3×)** | |

**Where the extra CPU sits already** (existing 40% runs, r1 best period, per-thread-group CPU, ms per request;
corrected 2026-10-12: `threads.csv` is cumulative, the first version summed samples):

| Thread group | baseline | OTel | Datadog | Dynatrace |
|---|---|---|---|---|
| Request threads | 0.4124 | +0.027 | **+0.040** | **+0.119** |
| Agent background threads (export, writer) | 0.0001 | +0.009 | **+0.022** | +0.002 |
| GC + JIT | 0.0017 | +0.001 | +0.001 | +0.000 |

- **Dynatrace**: almost all extra CPU is synchronous work in the request threads — which also explains the latency.
- **Datadog**: 1.5× OTel's cost in request threads and 2.5× in its background threads (serialization / writer).

### 5.2 Candidate explanations and how each is tested

| Gap | Candidate explanation | Test |
|---|---|---|
| Datadog CPU, background | Writer cost: msgpack serialization of 2.4× the bytes (internal tags, 33–36 tags on the server span vs 14) | Profile; ablation "spans created, not exported" |
| Datadog CPU, requests | 2 extra spans per request (controller, render) + more tags per span; context propagation, log injection (MDC) | Ablation ladder; single-span endpoint |
| Datadog CPU, either | A Datadog feature still on that OTel does not do (e.g. health metrics, peer-service / base-service computation, URL normalization) | Effective-config dump vs OTel; switch off and re-measure |
| Dynatrace CPU + latency | Full PurePath capture of every request (timing, per-node CPU time, SQL text) although only 4–8% is exported | Profile (native frames); ablation |
| Dynatrace CPU + latency | Real-user-monitoring script injected into HTML responses (PetClinic serves HTML) | `curl` a page with the agent on; switch injection off and re-measure |
| Datadog memory | Native memory (RSS grows more than heap + metaspace): tracer buffers, off-heap queues | Native Memory Tracking (NMT) run |
| Dynatrace memory | Native agent outside the JVM (malloc, mapped libraries) | Memory map by library (`pmap`) |
| Dynatrace startup | Agent connects to the tenant and loads configuration before the app starts | Startup runs with agent log timestamps |
| Any | Measurement artefact (one run, one period) | Every ablation step includes a fresh `full` run of the same vendor: must reproduce the campaign within 3% |

### 5.3 Research (done 2026-10-11 22:25–23:00)

| Item | Finding |
|---|---|
| Datadog effective configuration ([`dd-startup.log`](raw/research-java/dd-startup.log)) | Nothing heavy left on. Differences from OTel: extracts 3 propagation styles per request (OTel 2); **obfuscates every URL query string with a regex** (seen in the profile, 3.9% of app CPU at the single-span endpoint) |
| Dynatrace features ([`dt-agent.log`](raw/research-java/dt-agent.log), tenant) | Per request: PurePath with **CPU time per node**, SQL normalization and aggregation, request attributes, exception and threading sensors. In the process: host / disk / NIC / container metrics |
| **Dynatrace browser monitoring** | Nothing is injected (page byte-identical, 4,180 B), but **every HTML response is parsed character by character** looking for the injection point (`HtmlResponseParser.processChar`, `AutoHtmlInjectorWriter`). Switching `RUM_CAPTURING` off: Dynatrace share of app CPU 19.6% → 11.0% (15 s test profiles) |
| Dynatrace "automatic deep monitoring off" | **No effect** on the app-only agent → "agent loaded, nothing traced" = all sensors off instead |
| Profiler | async-profiler 4.5 in the VM (`/opt/perf/tools`), CPU with native frames; `profile-owners.py` splits app CPU into vendor / app / JVM (a vendor wrapper around app work does not count as vendor) |
| First profiles (15 s, 40%) | Vendor code: **Datadog 10.6%, Dynatrace 18.0%** of app CPU (campaign gap: 13% / 23% of their CPU). Datadog: handing every finished trace to the writer thread with a wake-up (`offerAndWakeup`, 2.6%), serialization, query obfuscation. Dynatrace: native agent (`liboneagentjava.so`, 5.3%), HTML parsing |
| Equal span trees | OTel without Hibernate and Datadog without spring-web: **4.41 / 4.40 spans per request** (same tree: server → repository → JDBC) |

### 5.4 Measurements (`scripts/explain-java.sh`, started 2026-10-11 23:03, ≈ 7.4 h)

40% (3,440 req/s), 10 min warmup + 5 min measure, 1 run per step, per-thread CPU on (`DIAG=1`); single-span endpoint at
3,000 req/s (task 03 point). Analysis: `scripts/explain-analyze.py`, profiles: `scripts/profile-owners.py`.

| Group | Runs |
|---|---|
| References (same night) | baseline, OTel, Datadog, Dynatrace |
| OTel ladder | agent off (`otel.javaagent.enabled=false`) → no export → no Hibernate (= Datadog's tree) → only needed instrumentations |
| Datadog ladder | tracing off (`dd.trace.enabled=false`) → no spring-web (= OTel's tree) → only needed integrations → 2 propagation styles → no query obfuscation |
| Dynatrace ladder (tenant switches, `scripts/dt-switch.sh`, defaults restored after each) | all sensors off → browser monitoring off → optional sensors off → JDBC sensor off |
| CPU profiles (120 s) | OTel, Datadog, Dynatrace |
| Single-span endpoint | baseline, OTel, Datadog, Dynatrace |
| Memory (NMT) | baseline, OTel, Datadog; Dynatrace: memory map (`smaps.txt`, every run) |

Startup: from every run's `ready_ms` and the agents' logs (no separate runs).

### 5.5 Vendor isolation (user 2026-10-11)

`scripts/isolation-check.sh`, called by every run (`isolation.txt` in the run folder, `isolation_ok` in `run.json`):

| When | Checked | On failure |
|---|---|---|
| Before the run | no Datadog / Dynatrace process, no active Datadog Agent unit, no `/etc/ld.so.preload` or global `LD_PRELOAD` / `JAVA_TOOL_OPTIONS`, no process mapping a vendor library, `:8126` free | run aborted |
| App started | the app has exactly its variant's agent (Dynatrace library / Datadog jar / OTel jar); the Datadog Agent runs only in `dd-real` | run aborted |
| After the run | as before the run | recorded; the next run aborts |

Found while building it: starting the real Datadog Agent (`dd-real`) also starts system-probe, data plane, private
action runner, process manager and installer (7 units, ~360 MB). Only 2 were pinned and measured; now **all**
Datadog Agent units are pinned to the collector vCPUs, measured and stopped after the run (`dd-agent.sh`). No
published figure is affected (`dd-real` was only in the discarded 60% runs).

## 6. What drives the agents' CPU and latency (sweep, queued 2026-10-12 00:47)

> User 2026-10-12: earlier tasks found what does **not** drive the overhead (bodies, waiting, handler CPU, rate); the
> real drivers must be measured — for OTel as much as for Datadog. Starts automatically after `explain1` (≈ 06:40),
> ≈ 4.6 h. Code: [`sweep/`](sweep/).

| Sweep | How (agent configuration only, same app code in every variant) | Points | Fixed |
|---|---|---|---|
| **Attributes per span** | k6 sends 40 headers `x-a0..39` of 64 B; the agent records 0 / 10 / 40 of them on the server span (OTel `capture-request-headers`, Datadog `dd.trace.request_header.tags`) | 0 / 10 / 40 | 1 span, same request bytes |
| **Bytes per attribute** | 10 headers, all recorded, value length varied | 16 B / 256 B / 2 KB | 10 attributes |
| **Spans per request** | new `/scen/inner?n=N` calls `InnerWork.step` (≈ 1 µs) N times; the agent traces that method (OTel `methods.include`, Datadog `dd.trace.methods`) | 1 / 5 / 20 inner spans | no headers |

- Variants per point: baseline (same headers / same N calls, untraced), OTel agent, Datadog; interleaved per point.
  Dynatrace not included (header capture / method tracing need tenant-side request attributes / custom services).
- Single-span endpoint at 3,000 req/s, 5 min warmup + 5 min measure, `DIAG=1`; Tomcat header limit raised to 64 KB
  for every variant (10 × 2 KB headers).
- **Functional check first** (`sweep/sweep-check.sh`): captured traces must show 40 header attributes on the payload
  span and 1 + 5 spans for `/scen/inner?n=5`, for both agents; otherwise the sweep does not start.
- Result: CPU and p50 / p99 per request vs the number of attributes, attribute bytes and spans → cost per attribute,
  per KB and per span for each agent (linear fit).

## 7. Essentials batch after the sweep (queued 2026-10-12 08:49, ≈ 13:00 → 20:20)

> User 2026-10-12: 12 hours in total for the sweep (§6) and the essential tests; the rest later.
> `scripts/batch2-java.sh` (unit `bench-batch2`), starts when the sweep ends.

| Block | Runs | Time |
|---|---|---|
| **60% level (5,160 req/s)**, 2 repetitions interleaved, 900 + 900 s: baseline, OTel, Datadog, Datadog + real Agent (all Agent units pinned and measured), Dynatrace, **Dynatrace with browser monitoring off** (`dt-norum`, tenant switch around its runs only) | 12 | 6.3 h |
| **Datadog native memory**, 40%, 600 + 300 s: baseline and Datadog with `MALLOC_ARENA_MAX=2` (are the ~120 MB glibc allocator arenas? anonymous 1–64 MB regions: baseline 287, OTel 350, Datadog 425 MB), Datadog with the v0.5 trace protocol (smaller payload) | 3 | 0.8 h |
| **Startup series**: 5 cold starts each of baseline, OTel, Datadog, Dynatrace | 20 | 0.2 h |

Results go to `raw/final60/` (campaign format: `stable-window-java.sh final60`, `dt-share.py`, `overview-java.py`
with the 5,160 point) and `raw/explain2/`, `raw/startup1/`. Risk: daytime host activity at 60% (it ruined the
2026-10-10 evening runs); the analysis keeps the more stable repetition per level.

## 8. Night plan after the power outage (2026-10-12 22:55 → 08:25, 9.5 h; script `scripts/batch-night.sh`)

> The outage (16:49) cost `dd-r2` and everything after it in §7. Order = time-critical first (Dynatrace trial ends
> ~10-24), then what answers open questions. Unit `bench-night`, `RuntimeMaxSec` 9.5 h ends the night; finished runs
> are skipped on a restart. Budget ≈ 9.0 h of runs + ≈ 0.5 h reserve.

| # | Block | Runs | Time | Why |
|---|---|---|---|---|
| 1 | 60% repetition 2: `dt`, `dt-norum`; Dynatrace RUM off at 40 / 20% (r1, 900 + 900 s) | 4 | 2.1 h | second Dynatrace repetition, complete the RUM-off curve |
| 2 | 60% repetition 2: `dd`, `dd-real` | 2 | 1.0 h | finish the level |
| 3 | **Rate series** on `/scen/payload`: baseline / OTel / Datadog at 1,000, 6,000, 9,000 req/s (3,000 exists), + `dd-noqobf` at 3,000; 300 + 300 s | 10 | 1.8 h | proves the wake-up-per-trace explanation: Datadog cost per request must fall with rate; checks the 6 µs query obfuscation |
| 4 | Datadog memory at 40%: base / dd with `MALLOC_ARENA_MAX=2`, dd with v0.5 protocol (600 + 300 s) | 3 | 0.8 h | are the ~110 MB native Datadog memory the glibc arenas? |
| 5 | Startup series: 5 cold starts × baseline / OTel / Datadog / Dynatrace | 20 | 0.6 h | startup mean ± SD |
| 6 | Sweep repetition 2, 16 points incl. the missing `sa-otel-0` (attrs 0 / 10 / 40, 2 KB, spans 1 / 20), 300 + 300 s | 16 | 2.9 h | repeatability of the sweep; last, cut by the time limit |
| | **Total** | 55 | **9.2 h** | |

Not tonight: Go / .NET / Python (own VM, set-up), Dynatrace sweep (needs tenant-side request attributes), 80% level.
Note: the `sa-otel-0` failure in repetition 1 was my edit of `run-one-java.next.sh` while that run was active
(bash reads a script incrementally: "line 146: .17: command not found"), not a defect; scripts must not be edited while
a unit runs.


## 9. Go

| Block | Runs | What |
|---|---|---|
| Smoke (2026-10-13 09:47–10:03) | 6 × 90 s | baseline, agent, dd at 2,000 req/s: 2 spans per request, CPU per request +7.9% / +10.8%; Dynatrace: injection fails on Go 1.27.1 (→ `baseline126`) |
| Campaign (`batch-go.sh`, 10:05–20:23) | 24 | 5 variants × 20 / 40 / 60% of 39,000 req/s, 600 s warmup + 900 s measure; repetition 1 at all levels, repetition 2 at 60% and (4 of 5) 40% |
| Explanation (`explain-go.sh`) | 7 | at 40% (15,600 req/s), 300 + 300 s: reference baseline / OTel agent / Datadog, both tracers loaded but switched off (`OTEL_SDK_DISABLED`, `DD_TRACE_ENABLED=false`), pprof CPU + allocation profiles of OTel agent and Datadog (120 s; `*-prof` binaries with a pprof endpoint, not used for the CPU figures) |

Analysis: one most-stable 5-minute period per level (`stable-window-go.sh`), the explanation runs the last 295 s of the measure phase.
