# Task 09 — results: metrics capturing in Java (agent, Micrometer, eBPF)

*Step 1 of the survey: clean applications; sections 2–6 Java (metrics only), section 7 Go (traces + metrics). eBPF = Beyla v3.36.0 as an eBPF filter only (no Java agent), Java agent = OTel Java agent 2.31.1, Go agent = `otelc` v1.1.0. Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Contract details: [contracts.md](contracts.md). eBPF positioning in the industry: [ebpf-positioning.md](ebpf-positioning.md).*

## 1. Answers

| Question | Answer |
|---|---|
| **Task 1. Contracts** | **The agent follows semconv, Micrometer does not, Beyla (eBPF) follows semconv for HTTP and process.** Agent: 21 names, 195 series, 53 KB (13 stable semconv names). Micrometer: 76 names, 144 series, 20 KB, own naming. Beyla: 12 names, 236 series, 70 KB, no JVM metrics. Table: [contracts.md §0](contracts.md). |
| **Task 2. eBPF vs agent in the industry** | "Agent + eBPF together" is the explicit recommendation of **Grafana and OpenTelemetry**; Datadog keeps them as separate products; Dynatrace uses eBPF only for discovery and network. Logs are never captured by eBPF. [ebpf-positioning.md §5–6](ebpf-positioning.md). Overlap agent / eBPF: only the HTTP histogram, 1 of 28 names but 26% of the series ([§7](ebpf-positioning.md)). |
| **Task 3. Volumetrics** | **Independent of load**, driven by routes and labels: agent 195 series, Micrometer 144, Beyla 236 per scrape; remote write 140–160 B/s per source with vmagent, about twice that with the Collector. Error traffic adds series (agent +26%). Section 4. |
| **Task 4. Cost, end to end, Java (consistent session, 40% load, 3 repetitions, clean service 383 µs per request)** | **Agent metrics +8.4% (VMAgent) / +8.5% (Collector); eBPF metrics +9.4% (VMAgent) / +10.2% (Collector); agent traces +14.1%.** Metrics on top of agent traces are almost free (+1.4 µs: scenario 8 +55.4 vs scenario 2 +53.9). eBPF metrics on top of agent traces cost the full amount again (+84.8 / +92.2 µs, +22 / +24%). VMAgent vs Collector changes the CPU by 0 to 7 µs, below the spread; the source decides, not the path. Memory: agent +62–69 MB, eBPF 228–232 MB (50–54 MB its own, the rest kernel memory). Latency p50 +0.03 ms for any single source, +0.06 ms for eBPF metrics + agent traces; p99 +0.05–0.07 ms (metrics only), +0.15–0.21 ms (with agent traces). All 10 scenarios: [results-java.md](results-java.md); the older two-campaign numbers are in section 2. |
| **Task 4. Cost, Go service, all 15 scenarios (40% load, 15,600 req/s, clean service 169 µs per request)** | **eBPF costs about three times the agent for traces** (+65 vs +21 µs, +39% vs +13%). Agent metrics add about 10 µs alone and 1.6 µs on top of traces; eBPF metrics alone cost +58–60 µs (the probes, whatever is exported). Agent metrics with eBPF traces cost +87 µs, eBPF metrics with agent traces +84–86 µs, and p99 grows by +4 to +4.5 ms there. **VMAgent vs Collector: within 0.1–2 µs.** The one Collector sends about 2.5× the remote-write bytes. Memory: Beyla 300–307 MB (mostly kernel), agent +7–12 MB. All 15 scenarios: [results-go.md](results-go.md); the earlier 30% campaign is in section 7. |
| **Cost of Micrometer and traces (Java)** | Micrometer +6–8%, the same as the agent; traces +9–11%. Section 3. |
| **Side result** | The Micrometer that is **already embedded** in the app (nothing exposed) costs +4 to +5%: the baselines of tasks 01–08 carry it. |

## 2. Java: hardware cost of the capture paths, agent / eBPF / both × VMAgent / OTel Collector (Task 4)

> **Update 2026-10-16:** the numbers below come from two older Java campaigns (2026-10-14 / 15, 2 repetitions). The consistent session with all Java scenarios of task.md at 40% (3 repetitions, interleaved) is in [results-java.md](results-java.md); it gives agent +8.4%, eBPF +9.4–10.2% and supersedes these 40% numbers. The agent + eBPF metrics setup (+16.6% here) was not repeated, because it is not a scenario of task.md.

Paths to the store: **VMAgent** (sources expose Prometheus endpoints, vmagent scrapes every 30 s) or **OTel Collector** 0.162.0 contrib (sources push OTLP every 30 s, `prometheusremotewrite` exporter). Both end in the same remote-write stub. Clean application as the base; CPU is measured per request, extra over the mean of the base runs of the same level.

**Merged end-to-end cost at 40% load (3,440 req/s), mean of 2 repetitions:**

| Setup | CPU µs per request (E2E) | % of the clean app | CPU cores at 3,440 req/s | Memory, MB (app + processes) | Remote write, B/s |
|---|---|---|---|---|---|
| Agent + VMAgent | 26.8 | 7.0% | 0.09 | 62 | 156 |
| Agent + Collector (OTLP push) | 29.0 | 7.6% | 0.10 | 104 | 281 |
| eBPF + VMAgent | 30.1 | 7.9% | 0.10 | 239 | 142 |
| eBPF + Collector (OTLP push) | 35.7 | 9.4% | 0.12 | 260 | 380 |
| Agent + eBPF + VMAgent | 63.1 | 16.6% | 0.22 | 294 | 310 |
| Agent + eBPF + Collector (OTLP push) | 64.1 | 16.8% | 0.22 | 334 | 668 |

1. **Agent and eBPF cost about the same CPU (+7–8%); together they cost the sum (+17%).** The two do not share work, although their metrics overlap on one histogram. Mean over the three levels (20 / 40 / 60%): agent 25–29, eBPF 31–32, both 58–60 µs per request.
2. **They cost it in different places.** The agent costs user time in the Tomcat request threads (+24 to +29 µs). eBPF costs **kernel time in the same threads (+27 to +28 µs, probes on every socket event)** plus its own process (+7 µs, +10 with OTLP push). Figure 1.
3. **VMAgent and the Collector are not a CPU question.** At 40% the collector process costs 0.2 µs per request with OTLP push and 0.5 with scraping, vmagent 0.2 (0.0007–0.0017 cores at 3,440 req/s). The difference between the two paths in the app is below the run-to-run spread (1–10 µs). What differs is memory (vmagent 9–13 MB, Collector 19–24 MB) and the bytes on the wire (the Collector's remote write is about 2× vmagent's).
4. **Push has a price on the source side.** Beyla's process costs +3 µs per request more with OTLP push than with Prometheus (9.4–10.6 vs 6.4–7.5, at all three levels). The agent's heap grows by about +30 MB (RSS +85 vs +53–59 MB at 40%, +100 vs +73 at 20%).
5. **eBPF memory is mostly kernel memory.** Beyla's cgroup shows 228 MB, of which about 50 MB is its own (anon) memory; the rest is kernel memory charged to it (eBPF maps and buffers). The app itself does not grow (RSS ±5 MB). The agent grows the app by 53–85 MB.
6. **Latency rises a little, and by the same rule: agent ≈ eBPF at the median, both = the sum** (see the latency table below).

![CPU split](images/pipeline-cpu-split.png)

*Figure 1. Extra CPU per request over the clean app, split into: in the app (agent hooks, eBPF kernel work in the app's threads), the eBPF process, and the collector (orange, too thin to see: 0.1–0.5 µs). Three load levels; whisker = sd of the total over the repetitions (n=1 at 20%).*

Split at 40%, CPU µs per request ([raw/cost-pure/pipeline.md](raw/cost-pure/pipeline.md)):

| Setup | In the app (user / kernel) | eBPF process | Collector | **E2E** |
|---|---|---|---|---|
| Agent + VMAgent | 26.6 (+24 / +2) | – | 0.2 | **26.8 ± 6.5** |
| Agent + Collector, push | 28.8 (+27 / +2) | – | 0.2 | **29.0 ± 1.0** |
| Agent + Collector, scrape | 29.8 (+29 / +1) | – | 0.5 | **30.3 ± 2.9** |
| eBPF + VMAgent | 23.1 (−4 / +27) | 6.8 | 0.2 | **30.1 ± 0.3** |
| eBPF + Collector, push | 25.7 (−2 / +28) | 9.7 | 0.2 | **35.7 ± 5.1** |
| eBPF + Collector, scrape | 24.2 (−4 / +28) | 6.7 | 0.5 | **31.5 ± 1.0** |
| Agent + eBPF + VMAgent | 56.0 (+29 / +27) | 6.8 | 0.3 | **63.1 ± 1.2** |
| Agent + eBPF + Collector, push | 59.3 (+32 / +28) | 4.6 | 0.2 | **64.1 ± 0.5** |

("Collector, scrape" is the like-for-like variant: the Collector scrapes the same Prometheus endpoints as vmagent, so only the collector differs.)

![Collector CPU](images/pipeline-collector-cpu.png)

*Figure 2. CPU of the collector process itself (vmagent or OTel Collector) per request.*

![Memory](images/pipeline-memory.png)

*Figure 3. Extra memory at 40%: app RSS over the clean app, the eBPF process (cgroup memory, about 50 MB of it its own), vmagent / Collector (cgroup memory).*

### Latency

Request latency seen by the load generator (k6), same analysis period; extra over the mean of the base runs of the same level ([raw/cost-pure/pipeline.md](raw/cost-pure/pipeline.md)).

| Setup | p50 40%, ms | extra | p99 40%, ms | extra | p50 60% | extra | p99 60% | extra |
|---|---|---|---|---|---|---|---|---|
| base (clean app) | 0.444 | – | 0.779 | – | 0.473 | – | 1.449 | – |
| Agent + VMAgent | 0.469 | +0.025 | 0.833 | +0.054 | 0.491 | +0.019 | 1.717 | +0.268 |
| Agent + Collector | 0.470 | +0.026 | 0.851 | +0.071 | 0.502 | +0.029 | 1.797 | +0.348 |
| eBPF + VMAgent | 0.474 | +0.030 | 0.793 | +0.014 | 0.501 | +0.028 | 1.643 | +0.194 |
| eBPF + Collector | 0.476 | +0.032 | 0.799 | +0.020 | 0.495 | +0.022 | 1.533 | +0.084 |
| Agent + eBPF + VMAgent | 0.501 | +0.058 | 0.862 | +0.083 | 0.539 | +0.067 | 2.133 | +0.684 |
| Agent + eBPF + Collector | 0.504 | +0.060 | 0.871 | +0.091 | 0.532 | +0.059 | 1.983 | +0.534 |

![Latency](images/pipeline-latency.png)

*Figure 4. p50 and p99 latency at 20 / 40 / 60% for every setup (mean of the repetitions, whisker = sd; hatched = Collector path).*

1. **Median:** each source adds +0.02–0.03 ms (+5–7%) at every level; both add +0.04–0.06 ms (+10–13%). Agent and eBPF are alike; VMAgent vs Collector makes no difference (≤ 0.01 ms).
2. **Tail:** at 40% the agent adds more to p99 (+0.05–0.07 ms) than eBPF (+0.015–0.02 ms, within the spread of the base); both add +0.08–0.09 ms. Under load the p99 grows for every setup (60%: agent +0.27–0.35, eBPF +0.08–0.19, both +0.53–0.68 ms), but the spread is large there (sd up to 0.3 ms).
3. **Averages and p90** follow the p50: average +0.02–0.03 ms (single source), +0.06 (both) at 40%.

### eBPF for metrics (this task) vs eBPF for traces (task 06)

Two different services and signals, so this is a comparison of orders of magnitude, not a controlled one. Task 06: a Go service, Beyla creating traces ([06 results](../06-golang-ebpf/results.md), middle load level, 11,700 req/s). Task 09: the Java PetClinic, Beyla creating metrics (40% level, 3,440 req/s).

| | Task 06: eBPF **traces**, Go | Task 09: eBPF **metrics**, Java |
|---|---|---|
| CPU per request in the service | +54 µs | +23 to +26 µs (kernel time only) |
| CPU per request in Beyla's process | +15 µs | +6.8 µs |
| **Total over the clean service** | **+69 µs (+33%)** | **+30 µs (+8%)** |
| The agent on the same service | +21 µs (+10%) | +27 µs (+7%) |
| eBPF vs agent, total CPU | 3.3× | 1.1× |
| Median latency, eBPF / agent | +0.048 / +0.024 ms (+9% / +4%) | +0.030 / +0.025 ms (+7% / +6%) |
| p95 / p99, eBPF / agent | p95 +0.27 / +0.22 ms | p99 +0.014 / +0.054 ms (40%), +0.19 / +0.27 ms (60%) |
| Beyla memory (cgroup) | 324 MB (about 245 MB BPF maps in the kernel) | 228 MB (about 50 MB its own, the rest kernel) |
| Maximum throughput | −30% (closed loop) | not measured |

![eBPF traces vs metrics](images/ebpf-traces-vs-metrics.png)

*Figure 5. Extra CPU per request (service and Beyla process) and extra median latency: eBPF traces on the Go service of task 06 (11,700 req/s) and eBPF metrics on the Java service of this task (40% level), each with the agent of the same service. Script `scripts/charts_compare09.py`.*

**Reading:**
1. **eBPF adds latency in both cases**: +0.03 ms at the median for metrics, +0.05 ms for traces. It is a fixed amount of probe work in the service's own threads, so latency follows the CPU per request.
2. **eBPF costs less in the Java metrics case (+30 µs) than in the Go traces case (+69 µs), and the gap to the agent is smaller (1.1× vs 3.3×).** Part of that is the agent itself: the Java agent is heavier (27 µs) than the Go agent (21 µs).
3. **The export is not what costs.** In task 06 the `transparent` variant (capture without export) costs +30.9% against +32.7% for the full eBPF traces (middle load level). The probes dominate. Metrics and traces both need the same capture, so a large difference between the two signals is not expected from the export side; whether trace creation (span tree, context handling) adds probes beyond metrics was not measured.
4. **Kernel memory is about the same** (245 MB there, about 180 MB here): the BPF maps are allocated whatever the signal.
5. **The tail differs because of utilisation.** Task 06's eBPF used +33% CPU and saturated the service at the highest rate (−30% throughput; its own analysis: at equal utilisation the tails match the agent's). Here eBPF costs +8%, so at 40% there is no tail penalty; at 60% the p99 grows for every setup.
6. **Not separated by these two tasks:** signal (traces vs metrics) and language / runtime (Go vs Java) change together. A run of Beyla with traces on and off on this Java service would separate them.

### VMAgent vs OTel Collector, measured

| | VMAgent | OTel Collector |
|---|---|---|
| CPU per request | 0.2 µs | 0.2 µs (OTLP in), 0.5 µs (Prometheus scrape) |
| Memory | 9–13 MB | 19–24 MB |
| Remote write bytes (same metrics) | 142–156 B/s (310 for both sources) | 258–380 B/s (668 for both): about 2× |
| Effect on the sources | none (they only expose) | OTLP push: Beyla +3 µs per request, agent +30 MB heap |
| Functions | [ebpf-positioning.md §7](ebpf-positioning.md) | |

**Can the Collector replace VMAgent for metrics? Yes, at a small cost:** a few MB of memory, doubled remote-write bytes, and (if the sources push) more work in the sources. VMAgent keeps its advantages that this test does not exercise (disk buffer, series limits, aggregation). With traces in the design the Collector is needed anyway.

## 3. Cost of the in-process sources: Micrometer, agent, traces (Task 4)

CPU = app cgroup CPU per request in one 5-minute period per level, extra over the `base` run of the same repetition, **mean ± sd over the repetitions** ([raw/cost/stats.md](raw/cost/stats.md)). The period is the best one of the better repetition (same for every metric and variant); tables with RSS, latency and the chosen windows: [raw/cost/all/comparison.md](raw/cost/all/comparison.md). `base` = clean app (no actuator, no Micrometer, no agent): 403 µs per request at 20%, 381–388 at 40%, 405 at 60%.

| Variant | What it is | 20% (1,720 req/s, n=2) | 40% (3,440 req/s, n=3) | 60% (5,160 req/s, n=2) |
|---|---|---|---|---|
| `legacy` | embedded Micrometer, nothing exposed | – | +5.1 ± 1.5 (n=2) | +4.1 ± 2.4 |
| `mm` | Micrometer + Prometheus endpoint, scraped | +7.1 ± 0.3 | +7.6 ± 1.7 | +6.0 ± 2.0 |
| `otelm` | OTel agent, metrics only, scraped | +6.4 ± 0.1 | +7.0 ± 1.0 | +4.4 ± 2.0 |
| `tr` | agent, traces only | – | +11.5 ± 0.8 (n=2) | +8.3 ± 0.6 |
| `tr+otelm` | agent, traces + metrics | – | +10.2 ± 1.1 (n=2) | – |
| `mm+otelm` | Micrometer bridged into the agent | – | +16.5 ± 1.4 (n=2) | – |

![extra CPU per request](images/cost-extra-cpu.png)

*Figure 6. Extra app CPU per request over the clean app, three load levels. Bars are means over the repetitions; dots are the single repetitions.*

![CPU during the measure window, 40%](images/timeline-cpu-40pct.png)

*Figure 7. App CPU during the measure window at 40% (10 s means), one repetition per variant. The runs are flat; the grey band is the analysis period used for every number. Same charts for [20%](images/timeline-cpu-20pct.png) and [60%](images/timeline-cpu-60pct.png).*

**Takeaways**
1. **Micrometer and agent metrics cost the same**: `mm` − `otelm` is +0.8, +0.6, +1.5 pp, below the spread (sd 1–2 pp).
2. **Metrics on top of traces cost nothing extra** (`tr+otelm` +10.2 vs `tr` +11.5): the agent's fixed hook cost dominates; the signal choice matters little. Traces add about +4 pp over metrics (export threads, [parts](#cost-by-part-40-one-run-per-variant-with-per-thread-cpu)).
3. **The cost does not grow with load in percent** (20 / 40 / 60% give the same range): it is per request.
4. **Latency**: p50 +0.03 to +0.07 ms for every variant (0.45 ms base), p99 +0.1 to +1.3 ms at 60%.
5. **Memory** (Figure 10): agent +49 to +77 MB RSS, Micrometer +1 to +24 MB, traces +61 to +79 MB.
6. **Context switches are not affected** (2.5 voluntary per request in every variant).

### Where the CPU goes: user vs kernel time (40%, mean of the repetitions)

| Variant | User µs/req | System (kernel) µs/req | Extra user | Extra system |
|---|---|---|---|---|
| `base` | 305 | 82 | – | – |
| `legacy` | 323 | 83 | +19 | +1 |
| `mm` | 334 | 82 | +29 | 0 |
| `otelm` | 332 | 82 | +27 | 0 |
| `tr` | 347 | 84 | +42 | +2 |

![user vs kernel time](images/cost-user-system.png)

*Figure 8. Extra CPU per request at 40%, split into user and kernel time (mean of the repetitions).*

**Agent, Micrometer and traces cost user time only** (+19 to +42 µs per request); the kernel part does not change. eBPF costs kernel time instead (section 2).

### Cost by part (40%, one run per variant with per-thread CPU)

CPU µs per request by thread group, difference to `base` in brackets ([raw/cost/parts.md](raw/cost/parts.md)).

| Variant | Tomcat request threads | Tomcat poller | GC + JIT + JVM | Agent / exporter threads | Total | Outside the app |
|---|---|---|---|---|---|---|
| `base` | 346 | 32 | 1 | 0 | 379 | – |
| `legacy` | 371 (**+26**) | 31 | 1 | 0 | 405 (+6.8%) | – |
| `mm` | 366 (**+20**) | 32 | 1 | 0 | 400 (+5.4%) | vmagent < 1 µs |
| `otelm` | 371 (**+26**) | 32 | 1 | 0 | 405 (+6.9%) | vmagent < 1 µs |
| `tr` | 368 (+22) | 32 | 3 | **12** (OkHttp export, batch processor) | 415 (+9.5%) | – |
| `tr+otelm` | 371 (+25) | 32 | 3 | 11 | 418 (+10.2%) | vmagent < 1 µs |

![cost by thread group](images/cost-by-thread-group.png)

*Figure 9. Extra CPU per request by thread group at 40% (one run per variant with per-thread CPU).*

**Takeaway: all the metrics cost sits in the Tomcat request threads (the hooks that record every request).** Scraping, the Prometheus endpoint, aggregation and remote write cost less than 1 µs per request. Only traces have a visible export cost (12 µs in exporter threads). The embedded Micrometer in the legacy app pays the same hook as the exposed one.

![memory](images/memory-rss.png)

*Figure 10. Extra RSS over the clean app (three bars per variant: 20%, 40%, 60%).*

![latency](images/latency.png)

*Figure 11. Latency p50 and p99 at 40% and 60%.*

### Storage off vs on

![storage](images/storage-off-on.png)

*Figure 12. Storage off (stub) vs on (VictoriaMetrics store), 40%.*

| | `mm+otelm` (stub) | `mm+otelm-full` (VictoriaMetrics) |
|---|---|---|
| App CPU vs base, 40%, r1 / r2 | +17.5% / +15.5% | +20.7% / +17.4% |
| Remote write | 522 B/s | 521 B/s |

The full store is 2–3 pp higher in both repetitions, equal to the spread; VM runs on the other vCPUs. **The stub is a fair stand-in for storage; if anything it understates by ~2 pp.**

## 4. Volumetrics (Task 3)

Series (sample lines) in one scrape after the load; remote write (compressed) from the 40% runs ([raw/cost/volumetrics.md](raw/cost/volumetrics.md), [raw/cost-pure/pipeline.md](raw/cost-pure/pipeline.md)).

| Source | Series | Scrape | Remote write via vmagent | With 404 / 500 traffic |
|---|---|---|---|---|
| Micrometer | 144 | 20 KB | 185 B/s | 153 series, 21 KB |
| Agent | 195 | 53 KB | 156 B/s | 246 series, 69 KB |
| Beyla (eBPF) | 236 | 70 KB | 142 B/s | – |
| Agent + Beyla | 475 | – | 310 B/s | – |
| Micrometer + agent (bridge) | 510 | 112 KB | 522 B/s | – |

![volumetrics](images/volumetrics.png)

*Figure 13. Series and scrape size of one scrape per source, with and without error traffic (404 / 500).*

- Same numbers at 20, 40 and 60%: **volume follows the label values (routes, status codes), not the request rate.**
- 44% of the agent's series are the HTTP histogram (85 of 195: routes × 15 buckets).
- Beyla puts the **raw path** into `http_route` for an unmatched URL (seen: `/does-not-exist`): every distinct unmatched path would add series.
- With the agent present, Beyla also reports the agent's own Prometheus endpoint (`/metrics` on port 9464, scraped by vmagent) as an HTTP server: +44 series.
- Pipeline load is negligible: vmagent 0.09 s of CPU per 100 s; the VictoriaMetrics cluster (vminsert, vmstorage, vmselect) 0.35 s per 100 s; the null stub 0.02 s.

## 5. What the contract comparison found (summary)

Details and tables are in [contracts.md](contracts.md).

1. **Names**: agent = semconv names (`http_server_request_duration_seconds`, `jvm_memory_used_bytes`, `jvm_gc_duration_seconds`); Micrometer = `http_server_requests_seconds`, `jvm_gc_pause_seconds`, `hikaricp_*`; Beyla = semconv names for HTTP and `process_*`, no JVM metrics.
2. **Gaps**: the agent has no `process_*` and no `db.client.operation.duration`; Beyla (eBPF only) has no JVM, no DB-client metrics and no `db_client_connections_*`; Micrometer has Tomcat, executors, Spring Data, logback that nobody else has.
3. **Errors**: agent `error_type=500`; Micrometer exception class + `outcome`; Beyla no error label.
4. **Histograms**: the agent's default buckets put 99.99% of requests in the first bucket; Micrometer has no buckets; the bridge turns summaries into `+Inf`-only histograms.
5. **Identity**: the agent adds `target_info` (19 labels) and `otel_scope_*`; Beyla sets `job` / `instance` itself (vmagent needs `honor_labels`).
6. **Duplicates**: with eBPF and the agent together only the HTTP histogram exists twice (1 of 28 names, 26% of series, [ebpf-positioning.md §7](ebpf-positioning.md)); with the Micrometer bridge, `jvm_memory_*` has two label shapes under one name.

## 6. What this means for the architecture

| Question | Evidence here |
|---|---|
| Can eBPF replace the agent for metrics? | Not for the contract: no JVM metrics, no DB-pool, no error label, route cardinality. It gives HTTP and process metrics without a restart. Cost: about the same CPU (+8% vs +7%) but as kernel time, and +230 MB of memory (section 2). On the Go service eBPF costs about three times the agent (section 7). |
| Does eBPF + agent make sense? | Overlap is small (only the HTTP histogram), so the two are complementary: agent for JVM and DB pool, eBPF for HTTP and process. Cost of the combination: +17% CPU and +0.06 ms median latency, the sum; the vendor recommendation (Grafana, OTel) is about breadth for uninstrumented services. |
| Is vmagent needed? | No: the OTel Collector does the same job for metrics at 0.2–0.5 µs per request and about 10 MB more memory, and it is needed anyway for traces. vmagent is lighter and keeps disk buffering, series limits and aggregation. On the Go service with traces + metrics (section 7) one Collector for both signals costs 0–3 µs per request more than Collector + VMAgent, so the Collector alone is enough. Not tested: OTLP push straight into VictoriaMetrics. |
| Cheapest source of the semconv HTTP + JVM contract | OTel agent (+6–8%), the same as Micrometer with a non-semconv contract. |

<!-- GO-BEGIN -->
## 7. Traces + metrics on the Go service: agent / eBPF / hybrid × one Collector / Collector + VMAgent (Task 4, second part)

> **Update 2026-10-16:** this section is the 30% campaign of 2026-10-15 (8 variants). All 15 Go scenarios at 40% load, including agent / eBPF metrics alone (4–7) and agent metrics with eBPF traces (12, 13), are in [results-go.md](results-go.md). The conclusions hold there: eBPF traces +65 µs vs agent +21 µs, metrics on top of traces +1.6 µs (agent), VMAgent vs Collector within 2 µs; scenario 8 repeated in the new session agrees (22.5 vs 22.9 µs).

eBPF traces are not useful for Java (reactive frameworks, thread pools, [ebpf-positioning.md §5](ebpf-positioning.md)), so the traces + metrics comparison runs on the Go service of tasks 04 / 06 (product-catalog: gRPC server, PostgreSQL), with that harness: the compile-time agent `otelc` v1.1.0 (OTel Go SDK compiled in), Beyla v3.36.0 as the eBPF source, load 20 / 30 / 40% of 39,000 req/s (the levels of task 06's eBPF runs), runs of 120 s warmup + 240 s measure, 20% × 3 repetitions, 30% × 4 repetitions, 40% × 4 repetitions. Traces always go over OTLP to the Collector, which exports them to a `nop` sink as in tasks 04 / 06; metrics go to the remote-write stub. CPU is per request, extra over the mean of the clean-service runs of the same level; end to end = service + Beyla + Collector + VMAgent.

| Variant | Traces from | Metrics from | Path |
|---|---|---|---|
| `a-t` / `e-t` | agent / eBPF | – | Collector |
| `a-c` / `e-c` / `h-c` | agent / eBPF / agent | agent / eBPF / eBPF | **A. one Collector** for both signals (OTLP push) |
| `a-v` / `e-v` / `h-v` | agent / eBPF / agent | agent / eBPF / eBPF | **B. Collector for traces, VMAgent for metrics** (Prometheus scrape) |

`h` is the hybrid, one owner per signal (agent traces, eBPF metrics).

**Answers**

1. **eBPF costs about three times the agent for traces:** +35% vs +12% at 30% load (73 vs 25 µs per request, end to end). The agent's cost is in-process work (21 µs); eBPF's is in the service's own threads, **+54 µs net (+65 µs of kernel time, the probes on every socket event, and −11 µs of user time)**, plus the Beyla process (15 µs). The same ratio holds at 20% and 40% (+30% / +39% vs +11% / +13%).
2. **Metrics on top of traces are cheap, and the signal is not what costs.** The agent adds 1.6 to 2.9 µs; eBPF adds 3.1 to 6.0 µs (Beyla's export). The eBPF probes cost the same whatever is exported.
3. **The hybrid is the most expensive setup (+45% at 30%), not a saving:** agent traces (21 µs) + the eBPF probes that eBPF needs even for metrics only (54 µs in the service) + Beyla (12–14 µs) + Collector. Letting eBPF do only the metrics saves nothing on the eBPF side.
4. **One Collector vs Collector + VMAgent is a small difference** (Figure 14, "Collector path" table): no CPU difference for the agent (within 0.5 µs); for eBPF and the hybrid the one-Collector path costs 1.5 to 3 µs more per request, in Beyla's process (OTLP push instead of a Prometheus endpoint). The Collector process itself costs 3–4 µs per request (the spans), VMAgent's own share is below 1 µs and adds about 5 MB of memory; **the one Collector sends 2.6× the remote-write bytes of VMAgent** (agent: 344 vs 134 B/s).
5. **Memory:** Beyla's cgroup holds about 305 MB (57 MB its own, the rest kernel memory of the BPF maps; 324 MB for the whole eBPF setup with the Collector), the agent adds 10 to 12 MB in the service, Collector + VMAgent 10–30 MB (Figure 15).
6. **Latency:** at the median the agent adds +0.02 ms, eBPF +0.05, the hybrid +0.12 (30% load). The tail follows the service's CPU use: the clean service uses 2.4 of its 4 cores at 30% (2.6 at 40%), the agent 2.7 (2.9), eBPF 3.1 (3.4), the hybrid 3.3 (**3.7**), and the hybrid's p99 grows to +4 ms at 40% (Figure 16).
7. **Contracts:** of the 19 logical metrics the two export for this service only the **RPC server latency histogram** is the same (under two names and two semconv versions); the agent adds the Go runtime and RPC size metrics, eBPF adds the SQL call duration and the process metrics (Figure 17).
8. **Against the Java result (section 2):** eBPF's work in the service threads costs 47 to 64 µs net per request in this Go service (+59 to +65 µs of kernel time) against 27 µs in the Java service, and the agent costs about the same in both (21 vs 27 µs): eBPF is relatively three times as expensive here as there.

### Headline: 30% load (11,700 req/s), mean of 4 repetitions

| Setup | CPU µs per request (E2E) | % of the clean service | CPU cores | Memory, MB (service + Beyla + collectors) | Remote write, B/s | p50 extra, ms | p99 extra, ms |
|---|---|---|---|---|---|---|---|
| Agent, traces | 25.1 | 12.1% | 0.29 | 20 | – | +0.017 | +0.326 |
| eBPF, traces | 73.0 | 35.1% | 0.85 | 324 | – | +0.048 | +0.602 |
| Agent, traces + metrics, one Collector | 27.3 | 13.2% | 0.32 | 22 | 343 | +0.019 | +0.364 |
| Agent, traces + metrics, Collector (traces) + VMAgent (metrics) | 27.6 | 13.3% | 0.32 | 28 | 134 | +0.023 | +0.594 |
| eBPF, traces + metrics, one Collector | 77.6 | 37.4% | 0.91 | 325 | 214 | +0.047 | +0.612 |
| eBPF, traces + metrics, Collector + VMAgent | 76.1 | 36.6% | 0.89 | 332 | 98 | +0.049 | +0.631 |
| Hybrid (agent traces, eBPF metrics), one Collector | 95.7 | 46.1% | 1.12 | 324 | 262 | +0.119 | +1.817 |
| Hybrid, Collector + VMAgent | 93.5 | 45.0% | 1.09 | 328 | 115 | +0.115 | +1.784 |

### Split by part, 30% load (CPU µs per request)

| Setup | In the service (user / kernel) | eBPF process | Collector + VMAgent | **E2E** |
|---|---|---|---|---|
| Agent, traces | 21.3 (+29 / -7) | 0.0 | 3.8 | **25.1 ± 0.3** |
| eBPF, traces | 54.4 (-11 / +65) | 15.5 | 3.1 | **73.0 ± 1.0** |
| Agent, traces + metrics, one Collector | 23.5 (+32 / -8) | 0.0 | 3.8 | **27.3 ± 0.4** |
| Agent, traces + metrics, Collector (traces) + VMAgent (metrics) | 23.8 (+32 / -8) | 0.0 | 3.8 | **27.6 ± 1.0** |
| eBPF, traces + metrics, one Collector | 53.7 (-10 / +64) | 20.6 | 3.2 | **77.6 ± 0.6** |
| eBPF, traces + metrics, Collector + VMAgent | 54.6 (-11 / +65) | 18.4 | 3.1 | **76.1 ± 0.8** |
| Hybrid (agent traces, eBPF metrics), one Collector | 77.5 (+12 / +65) | 14.3 | 3.9 | **95.7 ± 1.1** |
| Hybrid, Collector + VMAgent | 77.6 (+13 / +65) | 12.0 | 3.8 | **93.5 ± 0.4** |

### E2E extra CPU, % of the clean service, by load

| Setup | 20% (7,800 req/s, n=3) | 30% (11,700 req/s, n=4) | 40% (15,600 req/s, n=4) |
|---|---|---|---|
| Agent, traces | 10.6 ± 0.1 | 12.1 ± 0.1 | 12.6 ± 0.1 |
| eBPF, traces | 30.0 ± 0.2 | 35.1 ± 0.5 | 38.8 ± 0.3 |
| Agent, traces + metrics, one Collector | 11.6 ± 0.0 | 13.2 ± 0.2 | 13.6 ± 0.1 |
| Agent, traces + metrics, Collector (traces) + VMAgent (metrics) | 11.7 ± 0.1 | 13.3 ± 0.5 | 13.6 ± 0.1 |
| eBPF, traces + metrics, one Collector | 32.1 ± 0.1 | 37.4 ± 0.3 | 42.3 ± 0.2 |
| eBPF, traces + metrics, Collector + VMAgent | 31.3 ± 0.3 | 36.6 ± 0.4 | 40.6 ± 0.2 |
| Hybrid (agent traces, eBPF metrics), one Collector | 41.2 ± 0.3 | 46.1 ± 0.5 | 50.8 ± 0.7 |
| Hybrid, Collector + VMAgent | 40.2 ± 0.2 | 45.0 ± 0.2 | 49.8 ± 0.4 |

### What adding metrics to traces costs, and what the path changes (E2E µs per request, difference)

| Difference | 20% | 30% | 40% |
|---|---|---|---|
| Agent: metrics on top of traces (`a-c` − `a-t`) | +2.9 | +2.2 | +1.6 |
| eBPF: metrics on top of traces, one Collector (`e-c` − `e-t`) | +5.8 | +4.6 | +6.0 |
| eBPF: metrics on top of traces, VMAgent (`e-v` − `e-t`) | +3.6 | +3.1 | +3.1 |
| Agent: one Collector vs Collector + VMAgent (`a-c` − `a-v`) | -0.2 | -0.3 | -0.0 |
| eBPF: one Collector vs Collector + VMAgent (`e-c` − `e-v`) | +2.2 | +1.5 | +2.9 |
| Hybrid: one Collector vs Collector + VMAgent (`h-c` − `h-v`) | +2.8 | +2.3 | +1.7 |
| eBPF vs agent, traces + metrics, one Collector (`e-c` − `a-c`) | +56.4 | +50.3 | +48.4 |
| Hybrid vs agent, one Collector (`h-c` − `a-c`) | +81.7 | +68.4 | +62.7 |

### Service CPU use (cores of the 4 available to the service)

| Setup | 20% (7,800 req/s) | 30% (11,700 req/s) | 40% (15,600 req/s) |
|---|---|---|---|
| Clean service | 2.15 | 2.43 | 2.63 |
| Agent, traces | 2.35 | 2.68 | 2.90 |
| eBPF, traces | 2.66 | 3.07 | 3.35 |
| Agent, traces + metrics, one Collector | 2.38 | 2.70 | 2.92 |
| Agent, traces + metrics, Collector (traces) + VMAgent (metrics) | 2.38 | 2.71 | 2.93 |
| eBPF, traces + metrics, one Collector | 2.66 | 3.06 | 3.37 |
| eBPF, traces + metrics, Collector + VMAgent | 2.66 | 3.07 | 3.35 |
| Hybrid (agent traces, eBPF metrics), one Collector | 2.90 | 3.34 | 3.67 |
| Hybrid, Collector + VMAgent | 2.90 | 3.34 | 3.68 |

### Latency, extra over the clean service (ms)

| Setup | p50 20% | p99 20% | p50 30% | p99 30% | p50 40% | p99 40% |
|---|---|---|---|---|---|---|
| Agent, traces | +0.015 | +0.100 | +0.017 | +0.326 | +0.028 | +0.702 |
| eBPF, traces | +0.051 | +0.221 | +0.048 | +0.602 | +0.075 | +1.292 |
| Agent, traces + metrics, one Collector | +0.017 | +0.096 | +0.019 | +0.364 | +0.031 | +0.749 |
| Agent, traces + metrics, Collector (traces) + VMAgent (metrics) | +0.018 | +0.108 | +0.023 | +0.594 | +0.033 | +0.786 |
| eBPF, traces + metrics, one Collector | +0.052 | +0.226 | +0.047 | +0.612 | +0.076 | +1.235 |
| eBPF, traces + metrics, Collector + VMAgent | +0.052 | +0.221 | +0.049 | +0.631 | +0.072 | +1.221 |
| Hybrid (agent traces, eBPF metrics), one Collector | +0.089 | +0.658 | +0.119 | +1.817 | +0.409 | +4.118 |
| Hybrid, Collector + VMAgent | +0.088 | +0.627 | +0.115 | +1.784 | +0.386 | +3.813 |

### Collector path: one Collector for both signals (c) vs Collector for traces + VMAgent for metrics (v), 30% load

| Source | E2E CPU c / v, µs | Collector(s) CPU c / v, µs | eBPF process c / v, µs | Collector(s) memory c / v, MB | Remote write c / v, B/s |
|---|---|---|---|---|---|
| Agent | 27.3 / 27.6 | 3.8 / 3.8 | 0.0 / 0.0 | 11 / 16 | 343 / 134 |
| eBPF | 77.6 / 76.1 | 3.2 / 3.1 | 20.6 / 18.4 | 19 / 26 | 214 / 98 |
| Hybrid | 95.7 / 93.5 | 3.9 / 3.8 | 14.3 / 12.0 | 11 / 16 | 262 / 115 |

### Contracts: what the agent and eBPF export for this service

| Region | Logical metrics (19 in the union) | Series | What it is |
|---|---|---|---|
| **Agent only** | 11 (58%) | 224 | Go runtime metrics (`go_*`: goroutines, heap, allocations, GC goal, GOGC, processors) and the RPC size / per-RPC histograms (`rpc_server_request_size`, `response_size`, `requests_per_rpc`, `responses_per_rpc`) |
| **Both** | 1 (5%) | agent 54 / eBPF 54 | the RPC server latency histogram, under two names: agent `rpc_server_duration_milliseconds` (older semconv, ms), eBPF `rpc_server_call_duration_seconds` (newer semconv, s) |
| **eBPF only** | 7 (37%) | 30 | `db_client_operation_duration` (the SQL calls), `process_*` (CPU, memory, disk, network) |

![Euler diagram, Go](images/overlap-euler-go.png)

*Figure 17. Logical metrics of the agent and of eBPF for the Go service (circle area proportional to the number of metric names; info and self-metrics left out).*


![Go: CPU split](images/go-cpu-split.png)

*Figure 14. Go service: extra CPU per request over the clean service, split into the service, the eBPF process and the Collector + VMAgent; T = traces only, T+M = traces + metrics, (c) one Collector for both signals, (v) Collector for traces + VMAgent for metrics; whisker = sd over the repetitions.*

![Go: memory](images/go-memory.png)

*Figure 15. Go service: extra memory at 30% load: service RSS, Beyla (own and kernel memory), Collector + VMAgent.*

![Go: latency](images/go-latency.png)

*Figure 16. Go service: p50 and p99 latency at 20 / 30 / 40% load for every setup (mean of the repetitions, whisker = sd).*

### Caveats of the Go measurements

- One service, one host (WSL2); 120 + 240 s runs (task 06: this length reproduced its 15 + 15 min result within 0.3%). The repetitions agree within about 1 µs of CPU per request for most setups; the p99 is noisier (a single run can move the mean by 0.3 ms at 30%).
- Both collectors' work for the traces (3–4 µs per request) is in every traced setup; the traces go to a `nop` sink, so the cost of a real trace backend is not included. The metrics go to the remote-write stub.
- Per-request cost falls as the load grows (for example the agent: 26 → 21 → 17 µs in the service at 20 / 30 / 40%), as in task 06.
- Beyla runs with its task 06 settings (stage C: SQL text attribute for the traces); its BPF map memory is not configurable.
- In the hybrid Beyla also reports the agent's own OTLP export (outgoing HTTP calls) as `http_client_*` metrics: 44 extra series (88 → 132 in the Prometheus scrape).
- The analysis period (RSS-flat rule) needed the relaxed tolerance of 45 MB at all levels.
<!-- GO-END -->

## 8. Caveats

- One application (Spring PetClinic, read-only mix), one host (WSL2); 240 s warmup + 360 s measure (900 + 900 s would not fit the time). Section 2: 40% and 60% two repetitions, 20% one; section 3: 2 repetitions per level, 3 at 40% for the main variants.
- **Spread:** in section 2 at 40% the repetitions agree within 1–6 µs for most setups; at 60% single setups have sd up to 19 µs (agent + VMAgent 17.5 ± 10.6, eBPF + VMAgent 18.7 ± 14.4) and the p99 sd reaches 0.3 ms. Differences below about 5 µs (agent vs eBPF, VMAgent vs Collector in the app) are not resolved; the stable observations are the groups (agent ≈ eBPF ≈ 25–35, both ≈ 58–64 µs), the user / kernel split, the median latency and the process / memory figures. Section 3: differences below ~3 pp (agent vs Micrometer, `tr` vs `tr+otelm`, stub vs full store) are not resolved.
- The analysis period (RSS-flat rule) needed a relaxed tolerance: 45 MB at 40% / 60% and 67 MB at 20% (section 2), 45 MB at 20% (section 3).
- OTLP push and Prometheus scrape both run every 30 s; the store is the remote-write stub (VictoriaMetrics' own cost: section 3, storage off vs on).
- **Unexplained:** Beyla's own process costs less in "agent + eBPF + Collector" (4.2–5.4 µs) than in "eBPF + Collector" (9.4–10.6), at all three levels; the number of exported points is the sum of both sources, so nothing is suppressed.
- Beyla memory is the cgroup's `memory.current`; its own part comes from `memory.stat` (`anon`) for runs from 20% / 60% on; the kernel part is the remainder (inferred, not measured separately).
- eBPF is **Beyla v3.36.0**, not the newest OBI (v0.14).
- Cost by part comes from one run per variant (120 + 240 s); thread groups are by thread name, so work done in Tomcat's threads (including hooks and kernel time) is not split further.
- A `watch -n 30 progress-java.sh` of task 08 ran in the VM during the first campaign (stopped 2026-10-14 21:40) and again during the second one (2026-10-15); it is the same for every variant and may inflate absolute CPU slightly, not the comparisons.
- `mm+otelm-full` is 2.6 pp above `mm+otelm` in two repetitions (user time +10 µs per request although VictoriaMetrics runs on other vCPUs): within 2 sd, not explained.
- Native image mode, Go and OTLP push straight into VictoriaMetrics are later steps ([tests.md §7](tests.md)).

Raw runs: `raw/runs-pure/` (section 2), `raw/runs/` (section 3); scripts: `scripts/run-one09b.sh`, `run-matrix09b.sh`, `campaign-pure09.sh`, `campaign2-pure09.sh`, `analyze_pipeline09.py`, `charts_pipeline09.py`.
