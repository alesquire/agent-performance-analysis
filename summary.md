# OpenTelemetry tracing: hardware overhead of agent, native and eBPF instrumentation

*2026-10-13. Full reports: [.NET agent (task 02)](results/02-dontet/results.md) · [Java agent vs native (task 03)](results/03-java-native/results.md) · [Go agent vs native (task 04)](results/04-golang/results.md) · [Python agent vs native (task 05)](results/05-python/results.md) · [Go agent vs eBPF / Grafana Beyla (task 06)](results/06-golang-ebpf/results.md) · [Datadog and Dynatrace vs OTel, Java (task 08)](results/08-datadog/results.md).*

**Question:** what does tracing cost in CPU, RAM, latency and startup, compared with no tracing, when it is added by an **agent** (no code change), **natively** (OpenTelemetry in the code), or, for Go, by **eBPF** (Grafana Beyla traces the unchanged binary from outside)? One service per runtime, constant request rate at 20 / 40 / 60% of its capacity, every request traced and exported (upper bounds). Native and agent produce the same traces; Beyla the same span tree with different attribute names (49% / 91% identical keys / values).

## Key numbers

Variant minus baseline at the same request rate; ranges = 20% → 60% load (Go eBPF 20% → 40%: it saturates at 60%). Java and Go Datadog / Dynatrace: task 08 (Datadog 1.67.1 / Orchestrion, Dynatrace OneAgent 1.347 as shipped, the same services; Java Dynatrace exports only 4–8% of traces, adaptive sampling; Go Dynatrace is compared with a Go 1.26.3 baseline, the newest it supports).

| | Java native | Java agent | **Java Datadog** | **Java Dynatrace** | Go native | Go agent | **Go Datadog** | **Go Dynatrace** | **Go eBPF (Beyla)** | .NET agent | Python native | Python agent |
|---|---|---|---|---|---|---| --- | --- |---|---|---|---|
| Spans per request | 6.2 | 6.2 | 6.4 | own model | 2 | 2 | 2 | own model | 2 | 13.7 | 10.9 | 10.9 |
| **CPU per request** | +9.5 … +11.0% | +7.9 … +13.6% | **+10 … +15%** | **+29 … +31%** | +9.3 … +10.8% | +9.5 … +10.7% | +12 … +13% | **+17 … +23%** | **+28.6 … +36.7%** | +12.2 … +15.1% | **+54 … +59%** | **+60 … +65%** |
| CPU per span | 7–8 µs | 6–9 µs | 7–10 µs | – | 7–13 µs | 7–13 µs | 8–17 µs | – | **31–40 µs** | 7–9 µs | **72–75 µs** | **79–84 µs** |
| **RAM** | +17 … +37 MB | +45 … +73 MB | **+143 … +197 MB** | **+241 … +266 MB** | +10 … +13 MB | +10 … +14 MB | **+38 … +44 MB** | **+40 … +57 MB** | **+314 … +327 MB** per host | +42 … +59 MB | +46 … +51 MB | +34 … +50 MB |
| Latency p50 | +4 … +8% | +4 … +14% | +4 … +10% | **+22 … +97%** | +3 … +23% | +4 … +21% | +5 … +6% | **+2 … +102%** | +10 … +15% | +11 … +49% | +31 … +41% | +34 … +46% |
| Latency p99 | +3 … +29% | +2 … +38% | +1 … +49% | +12 … +194% | +12 … +94% | +12 … +82% | +8 … +76% | +54 … +513% | +25 … +109% | +27 … +61% | ×3.7 … ×4.0 | ×3.8 … ×3.9 |
| **Startup** | +0.38 s | **+1.93 s** | +1.2 s | **+4.8 s** | none | none | none | **+3.6 … +4.6 s** | none (Beyla attaches in 2.5 s) | +0.91 s | +0.15 s | +0.25 s |
| Max throughput | – | – | – | – | as baseline | as baseline | – | – | **−30%** | – | – | **−47%** |

![Overhead vs load, all runtimes](results/summary/overhead-all-runtimes.png)

*All traced variants on one chart ([`results/summary/summary_chart.py`](results/summary/summary_chart.py)). Per-runtime detail, from each report:*

| Java: native vs agent | Go: native vs agent | Go: agent vs eBPF (Beyla) |
|---|---|---|
| ![Java](results/03-java-native/images/06-overhead-vs-rate.png) | ![Go](results/04-golang/images/06-overhead-vs-rate.png) | ![Go eBPF](results/06-golang-ebpf/images/06-overhead-vs-rate.png) |

| .NET: agent | Python: native vs agent |
|---|---|
| ![.NET](results/02-dontet/images/06-overhead-vs-rate.png) | ![Python](results/05-python/images/06-overhead-vs-rate.png) |

## Answer: what drives the hardware overhead (Java)

**CPU overhead = traced requests × the tracer's fixed cost per request, plus a little per span and attribute.** The fixed cost is set by *which tracer runs* (and the work it does on every request), not by what the request does.

![What drives the overhead, ranked (Java)](results/summary/what-drives-overhead.png)

*Left: µs of CPU per request each driver adds (blue) or removes (green) over its realistic range. Right: what one Java request (PetClinic, 6 spans) pays per vendor ([`chart_drivers.py`](results/summary/chart_drivers.py)).*

| # | Driver (ranked by influence) | Effect on CPU per request | Evidence |
|---|---|---|---|
| 1 | **Which tracer: fixed cost per traced request** (span, context, default attributes, hand-off to the exporter) | One-span request: **OTel agent 16, Java native 20, Datadog 56, Dynatrace 85 µs** | task 03, task 08 §5b |
| 2 | **Dynatrace: browser-monitoring parsing of every HTML response** (nothing is injected) | **60 µs = half of its cost and of its latency cost**; switchable | task 08 §6.3 |
| 3 | **Attribute value size** | 12–31 µs per KB (10 attributes); Datadog 2.5× OTel | task 08 sweep |
| 4 | **Datadog: writer-thread wake-up per trace** | 21 µs; falls to 17 µs at high request rates | task 08 §5b–§5c |
| 5 | **Dynatrace: JDBC sensor** | 18 µs; switchable | task 08 §6.3 |
| 6 | **Request rate (a negative driver: more traffic = less CPU per request)** (1,000 → 9,000 req/s) | **−15 µs (Datadog 60 → 45) and −6 µs (OTel 22 → 16)** per request: the writer / exporter threads wake up less often per trace, thread wake-ups are shared | task 08 §5c, task 03 |
| 7 | **Spans per request** | ~1 µs per tiny span, both agents; the 5–10 µs per span seen in PetClinic is the fixed cost spread over its spans | task 08 sweep |
| 8 | **Datadog: URL query obfuscation** | 6 µs; switchable | task 08 §5b |
| 9 | **Attributes per span** | 0.3–0.6 µs each | task 08 sweep |
| – | **Traced requests per second** | The total CPU is requests × cost per request (which falls slightly with the rate, row 6); sampling does not remove the work (Dynatrace keeps 4–8% of traces and still costs +29% CPU) | task 08 |

**It predicts the measurement:** per request = fixed + extra spans × 1 µs + extra attributes × per-attribute cost: OTel 16 + 5 × 1 + 28 × 0.6 ≈ 38 µs (measured 33–37); Datadog 56 + 4 × 1 + 11…69 attributes × 0.3 ≈ 65–80 µs (measured 63–65; the range depends on whether its internal tags are counted): within ~20%. The percentage differs per service only because the same extra µs are divided by a different base (0.15 ms for a one-span endpoint, 0.42 ms for PetClinic): **short requests pay a large percentage, slow ones almost nothing.**

**Memory and startup are a different driver: the per-process footprint of the tracer, not the traffic.** OTel agent +90…115 MB and +1.8 s (bytecode-rewriting toolkit, ~4,600 more classes loaded); Datadog +143…197 MB (mostly glibc malloc arenas: `MALLOC_ARENA_MAX=2` removes 96 of 158 MB) and +1.2 s; Dynatrace +240 MB and +4.8 s (native agent, even with every sensor off).

**What does *not* drive it** (varied on its own, no effect): response and request size (0–64 KB), request duration and waiting (0–10 ms), handler CPU time, thread model; **agent vs native instrumentation** (same work, same cost).

**So, in practice:** cost ≈ (traced requests/s) × (fixed cost of the chosen tracer + its spans and attributes). To lower it: trace fewer operations (not fewer *kept* traces), keep attribute values short, switch off vendor extras that act on every request (Dynatrace browser monitoring and sensors, Datadog query obfuscation), and expect the cheapest fixed path from the OTel agent (16 µs) or native instrumentation (20 µs).

## Answer: what drives the latency overhead (Java)

**With headroom, tracing adds tens of microseconds to the median request; near saturation the same tracer adds milliseconds to the tail.** The tracer's extra CPU is the cause, the load level decides how much of it turns into waiting: extra p99 latency per point of extra CPU is **~3 µs at 20% load, ~18 µs at 40%, ~100 µs at 60%** (queueing: requests wait for a busy CPU, not for the tracer).

![What drives the latency overhead, ranked (Java)](results/summary/what-drives-latency.png)

*Left: µs added to the median request by each driver over its realistic range. Right: extra p99 latency per load level and variant ([`chart_latency.py`](results/summary/chart_latency.py)).*

| # | Driver (ranked by influence on the median) | Effect on latency | Evidence |
|---|---|---|---|
| 1 | **CPU utilisation of the service (load level)** | Median 20% → 60% load: Dynatrace +105 → +477 µs, OTel +17 → +78, Datadog +21 → +50. **Tail (p99): OTel +35 → +1,348 µs, Datadog +6 → +849, Dynatrace +129 → +3,386** | task 08 §1, §5 |
| 2 | **Dynatrace: browser-monitoring parsing of every page** | ~75 µs of its ~110 µs median cost; with it off Dynatrace's median cost is +34…37 µs; at 60% load p99 +3.4 → +1.2 ms | task 08 §6.3 |
| 3 | **Attribute value size** | 10 attributes × 2 KB: Datadog +48 µs, OTel +10 µs on the median (p99 Datadog +75 µs) | task 08 sweep |
| 4 | **Dynatrace: everything else** (sensors, capture) | +34…37 µs | task 08 §6.3 |
| 5 | **Which tracer: cost per request** | Median +21…29 µs Datadog, +17…24 µs OTel (20 / 40% load); one-span endpoint +11 / +8 µs | task 08 §5b |
| 6 | **Attributes per span** (+40) | +6 µs OTel, +8 µs Datadog | task 08 sweep |
| 7 | **Spans per request** (+19 tiny spans) | +2…3 µs | task 08 sweep |
| – | Agent vs native, payload size, duration, handler CPU | no effect | tasks 03, 08 |

- **Less CPU = less latency:** the vendor ranking by tail latency follows the ranking by extra CPU (60% load: Dynatrace +30% CPU → p99 +3.4 ms, OTel +12% → +1.3 ms, Datadog +10% → +0.85 ms; RUM off cuts Dynatrace's p99 by 63%).
- **Below ~40% load the p99 differences are within noise (±0.1 ms);** only the median shows the tracer's own cost, and it is small next to the service's own 0.5 ms.
- **In practice:** keep the service away from saturation (what the tracer costs in CPU is multiplied by the queue), switch off per-request vendor extras (Dynatrace browser monitoring), keep attribute values short.

## Conclusions

1. **CPU: agent ≈ native.** About +10% per request in Java, Go and .NET, ~7–13 µs per span; the Python agent is a steady 4% above native. The cost is the same OpenTelemetry work in both modes (spans, attributes, context, export) plus ~10% more garbage collection; the total scales with spans per request.
2. **RAM and startup depend on the runtime, not on agent vs native in general.** The **Java agent** needs 2× native's extra memory (+28…+36 MB more) and 5× its startup time (+1.5 s): it carries a bytecode-rewriting toolkit at runtime. The **Go agent** costs the same as native (all work done at build time). .NET agent: +42…+59 MB, +0.9 s.
3. **Latency follows CPU.** With headroom tracing adds a few hundredths of a millisecond; near capacity the same extra CPU makes requests queue and the tail grows by 30–95%. Agent and native follow the same curve.
4. **Python is expensive in both modes** (+55…+65% CPU, ~80 µs per span, p99 ×4): span work is interpreted Python on the request path, and the exporter holds the GIL.
5. **eBPF (Go, Beyla) is the costliest way to trace, but the only one without touching the service:**
   - **CPU ~3× the Go agent's** (+29…+37% vs +10%), 75–80% of it inside the service's own threads: every request triggers ~77 uprobe traps into the kernel. Exporting adds almost nothing.
   - **RAM: ~300–440 MB once per host** (Beyla: BPF maps in the kernel + its process and binary) instead of the agent's ~13 MB per service. Measured with up to 20 different services, Beyla becomes cheaper than per-process agents from **~38 different services** (~80 replicas of one) on a host.
   - **Latency:** about twice the agent's tail at the same rate, because the service is busier; at equal CPU utilisation the tails are the same.
   - **Throughput −30%.**
6. **The overhead is a fixed cost per traced operation**, in every mode measured (Java native / agent, Go agent / eBPF): ~18–20 µs per incoming request with one span in the compiled-in tracers (~50 µs with eBPF), more per outgoing call; response and request size, request duration and thread model don't change it. That is why it is large in percent for short requests and negligible for slow ones. Extra processes add memory per process (agents) and, for the Java agent, background CPU per JVM.

## What drives the overhead (Java: task 03 §14; Go: task 06 §12)

Measured with small test endpoints inside the same services, every factor varied on its own; CPU = tracing work per request (thread wake-ups the tracing adds, ~20 µs each, removed).

| Factor | Java native | Java agent | Go agent | Go eBPF (Beyla) |
|---|---|---|---|---|
| Per incoming request (1 span) | ~20 µs, +0.01 ms p50 | ~18 µs, +0.01 ms | ~18 µs, +0.02 ms | **~50 µs** (43 service + 7 Beyla), +0.04 ms |
| Per outgoing call | +21 µs | +32 µs | +17 µs | **+110 µs** |
| Response / request size (0–64 KB), waiting (0–10 ms), handler CPU time, thread model | no effect | no effect | no effect | no effect |
| Request rate | cost per request falls ~40% (1k → 9k req/s) | falls ~40% | none | none |
| More processes, same traffic | CPU unchanged; **RAM per JVM** (~37 MB) | **RAM per JVM** (40–140 MB) **+ ~37 millicores background CPU per JVM** | CPU unchanged; **~13 MB per different service** | CPU unchanged; **RAM shared**: ~364 MB + 3.7 MB per service → cheaper than agents from **~38 services** |
| Tool configuration | – | – | – | Beyla options save ≤ 2–7%; BPF map size not configurable |
| CPU utilisation of the service | tail latency grows near capacity | same | same | same, reached at ~30% less traffic |

| Extra CPU = fixed tracing work + thread wake-ups (Go) | RAM vs number of different services (Go) |
|---|---|
| ![CPU model](results/06-golang-ebpf/images/24-cpu-fixed-plus-wakeups.png) | ![RAM](results/06-golang-ebpf/images/26-ram-different-services.png) |

## Collector-side contract transformation (task 07)

Renaming span attributes in the OpenTelemetry Collector (otelcol-contrib 0.162.0, 2 vCPUs) on replayed PetClinic agent
spans; cost = collector CPU per span vs the same collector without rules, at 100,000 spans/s
([results](results/07-collector/results.md), [features](results/07-collector/features.md)).

**CPU overhead of renames: increase in % · extra µs per span** (columns: attributes per span; rows: renamed attributes per span)

| renamed | transform: ≈ 11 attr. | 20 attr. | 50 attr. | attributes processor: ≈ 11 attr. | 20 attr. | 50 attr. |
|---|---|---|---|---|---|---|
| 1 | +14% · 0.38 µs | | | +7% · 0.18 µs | | |
| 2 | +25% · 0.66 µs | +20% · 0.84 µs | | +8% · 0.22 µs | +8% · 0.33 µs | |
| 5 | +56% · 1.5 µs | +48% · 2.0 µs | +32% · 2.5 µs | +14% · 0.37 µs | +19% · 0.77 µs | +18% · 1.4 µs |
| 10 | | +98% · 4.0 µs | | | +40% · 1.6 µs | |
| 13 | | | +83% · 6.6 µs | | | +45% · 3.6 µs |
| 15 | | +146% · 6.0 µs | | | +64% · 2.6 µs | |
| 20 (all of 20) | | +198% · 8.1 µs | | | +88% · 3.6 µs | |
| 25 | | | +170% · 13.6 µs | | | +92% · 7.3 µs |
| 38 | | | +288% · 22.9 µs | | | +146% · 11.7 µs |
| 50 (all of 50) | | | +406% · 32.4 µs | | | +206% · 16.4 µs |
| base (no rules) | 2.7 µs | 4.1 µs | 8.0 µs | 2.7 µs | 4.1 µs | 8.0 µs |

≈ 11 attributes: the real PetClinic spans (set 1); 20 / 50: spans with exactly that many attributes (set 2). Empty
cells: not measured. At 50 attributes, transform from 25 renamed and attributes at 50 saturate the 2 vCPUs below
100k spans/s (CPU per span still valid).

1. **The cost grows linearly with the number of renamed keys, and each rename costs more on wider spans**: per rename 0.27–0.4 µs
   (transform) / 0.05–0.17 µs (attributes) on 11–20 attributes, 0.55–0.67 / 0.30–0.35 µs on 50. Receiving costs
   0.13 µs per attribute even when no rule touches it.
2. **In %, renames look small for a real service** (one rename of ~11 attributes: +14% / +7% of a cheap 2.7 µs base,
   +0.012 cores at one PetClinic's 30k spans/s) **and large for a busy collector** (−18% / −10% maximum throughput).
3. **Use the attributes processor for renames**: same output, 2–4× cheaper than the transform processor (OTTL
   interpreter ≈ 0.22 µs per rename). In OTTL, a rename needs `where old != nil`, or it writes empty keys.
4. **Avoid the schema processor for semconv upgrades**: 1.24 → 1.41 costs 24 µs per span (−93% throughput, 29× the
   same renames in transform), because it rebuilds every span's attribute list once per schema change block.
5. **Every statement runs on every span**: cost per statement from 0.06 µs (`set`) to 0.9 µs (regex over all keys);
   conditions do not make skipped spans free (≈ 0.03 µs each), group conditions and resource-level rules help;
   memory does not change (except the routing connector, +50–100 MB).

## Vendor agents: Datadog and Dynatrace vs the OTel agent (task 08: Java, Go)

Same PetClinic service, same load, same span tree (Datadog integrations matched to OTel; Datadog traces to the same dummy
collector, Dynatrace OneAgent app-only, as shipped). Variant minus baseline at the same rate
([results](results/08-datadog/results.md)); Go, .NET and Python follow.

| Java, 20% → 40% → 60% load | OTel agent | **Datadog** | **Dynatrace** | Dynatrace, browser monitoring off |
|---|---|---|---|---|
| **CPU per request** | +7.6 → +8.8 → +12.0% | +15.1 → +14.9 → **+10.1%** | **+28.6 → +29.3 → +30.5%** | +9.6 → +10.5 → +19.7% |
| Latency p50 | +4 → +5 → +16% | +4 → +6 → +10% | **+22 → +24 → +97%** | +7 → +8 → +32% |
| **RAM** (RSS + metaspace) | +90 … +115 MB | +143 … +197 MB | +241 … +266 MB | +217 … +239 MB |
| **Startup** (baseline 2.8 s) | +1.8 s | +1.2 s | **+4.8 s** | – |
| Traces exported | every request | every request | **3.5 … 7.7%** (adaptive sampling) | same |

![Java vendors: overhead vs load](results/08-datadog/images/07-java-overhead-vs-rate.png)

1. **Datadog costs ~2× the OTel agent's CPU at 20 / 40% and the same at 60% (within ±3 points).** The cause is a fixed cost per traced request (one-span endpoint: ~55 µs vs ~16 µs), not the number of spans or attributes (≈ 1 µs per span and 0.3–0.6 µs per attribute in both). Profile of the extra 48 µs vs OTel's 14: one writer-thread wake-up per trace 21 µs (falls with the request rate: 27 → 17 µs from 1,000 to 9,000 req/s), URL query obfuscation 6 µs, the rest tags / serialization; the second span costs ~7 µs.
2. **Dynatrace costs ~3.5× the OTel agent's CPU** (+29…+31%) although it exports only 4–8% of the traces: it instruments every request in full and decides afterwards. **Half of the cost is browser-monitoring HTML parsing** of every response (nothing injected): switching it off saves 11–20 points of CPU and half of the p50 latency cost. Its p50 latency cost is ~5× the others'.
3. **Memory:** Datadog's extra RAM is mostly glibc malloc arenas (`MALLOC_ARENA_MAX=2` removes 96 of 158 MB); Dynatrace carries a 24 MB native agent plus ~120 MB just by being loaded. Startup: Datadog +1.2 s, Dynatrace +4.8 s even with all sensors off.
4. **Large attribute values hit Datadog 2.5× harder** (10 × 2 KB: +117 vs +46 µs per request). The OTel agent's Java figures reproduce task 03 (20 / 40%: +7.6 / +8.8% vs +7.9 / +9.7%).

### Go (product-catalog, 2 spans per request; [results §8](results/08-datadog/results.md))

![Go vendors: overhead vs load](results/08-datadog/images/02-go-overhead-vs-rate.png)

| Go, 20% → 40% → 60% load | OTel agent (otelc) | **Datadog (Orchestrion)** | **Dynatrace** |
|---|---|---|---|
| **CPU per request** | +8.9 → +10.4 → +10.2% | +12.4 → +13.4 → +12.2% | **+17.4 → +20.2 → +22.5%** |
| Latency p50 | +2 → +5 → +17% | +6 → +5 → +6% | +2 → +4 → **+102%** |
| Latency p99 | +8 → +53 → +69% | +8 → +67 → +76% | +54 → +158 → **+513%** |
| **RAM** | +10 … +12 MB | **+38 … +44 MB** | **+40 … +57 MB** |
| **Startup** | none | none | **+3.6 … +4.6 s** |

1. **Datadog costs ~1.3× the OTel agent's CPU** (Java: ~2×) and **4× its memory**: its tracing work is 2× the OTel SDK's (25 vs 12 µs per request) but the OTel agent's build-time hooks already cost +10 µs with the SDK switched off (Datadog +5); its tracer keeps ~12 MB more live data, which halves the GC rate.
2. **Dynatrace costs ~2× the OTel agent's CPU** and runs out of headroom at 60% load (3.6 of 4 vCPUs): p50 ×2, p99 ×6. It is the only one with a startup cost (+3.6…4.6 s) and needs **Go ≤ 1.26.3**: on Go 1.27.1 (and 1.26.9) the OneAgent starts but traces nothing.
3. Orchestrion and `otelc` both rewrite the source at build time (binary +16 / +9 MB); Dynatrace patches the running binary.

## What was measured

| | |
|---|---|
| Machine | AMD Ryzen 9 9950X, WSL2 VM with 16 vCPUs pinned one per physical core; service on 4 dedicated vCPUs, load generator, database, collector and Beyla on their own |
| Load | Constant request rate (k6, open model), the same for every variant; fresh processes per run |
| Runs | 10–15 min warmup + 15 min measured; baseline → native / agent (→ eBPF) back to back; most stable 5-minute period per level |
| Metrics | CPU from the service's cgroup per delivered request (+ Beyla's cgroup); RSS (Python: Σ PSS; Beyla: cgroup incl. BPF maps); latency from k6; startup to first successful request |

**Collector (task 07):** the collector alone on 2 vCPUs, replayed spans at a fixed rate and as fast as it accepts, `nop` exporter; 30 s warmup + 120 s measured, 2 repetitions; every rule set checked for correct output first.

**Vendors (task 08):** as above, plus Datadog Agent 7.84 / dd-java-agent 1.67.1, Dynatrace OneAgent 1.347 (trial tenant, app-only injection); 60% level in 2 repetitions (OTel vs Datadog not separable there), sweeps of attributes / bytes / spans, CPU profiles (async-profiler).

**Limits:** one service per runtime (compare relative overheads, not absolute numbers); vendor agents measured on Java and Go so far; no sampling (Dynatrace samples by itself), no CPU quotas; .NET agent only; Go eBPF traces miss the attribute-similarity target, and its many-services break-even is extrapolated from up to 20 different services.
