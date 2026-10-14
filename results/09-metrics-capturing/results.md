# Task 09 — results: metrics capturing in Java (agent, Micrometer, eBPF)

*Step 1 of the survey: Java, agent mode. Scope: Beyla is an eBPF filter only, without its injected Java agent (task.md); all cost numbers for eBPF are therefore pending, see section 2. Setup: [setup.md](setup.md). Tests: [tests.md](tests.md). Contract details: [contracts.md](contracts.md). eBPF positioning in the industry: [ebpf-positioning.md](ebpf-positioning.md).*

## 1. Answers

| Question | Answer |
|---|---|
| **Task 1. Contracts** | **The agent follows semconv, Micrometer does not, Beyla (eBPF only) follows semconv for HTTP and process.** Agent: 21 names, 195 series, 53 KB (13 stable semconv names). Micrometer: 76 names, 144 series, 20 KB, own naming. Beyla v3.36.0 as eBPF filter: 12 names, 236 series, 70 KB, no JVM metrics. Table: [contracts.md §0](contracts.md). |
| **Task 2. eBPF vs agent in the industry** | "Agent + eBPF together" is the explicit recommendation of **Grafana and OpenTelemetry**; Datadog keeps them as separate products; Dynatrace uses eBPF only for discovery and network. Logs are never captured by eBPF. [ebpf-positioning.md §5–6](ebpf-positioning.md). Overlap agent / eBPF: only the HTTP histogram, 1 of 28 names but 26% of the series ([§7](ebpf-positioning.md)). |
| **Task 3. Volumetrics** | **Independent of load** (same series at 20 / 40 / 60%), driven by routes and labels: agent 195 series 1.75 KB/s, Micrometer 144 / 0.67 KB/s, Beyla (eBPF only) 236 series / 70 KB per scrape. Error traffic adds series (agent +26%, Beyla +61%). Remote write is 160–520 B/s. |
| **Task 4. Cost** | Extra app CPU per request over the clean app, **mean of all repetitions** (40%: 3, else 2): **agent metrics +4 to +7%, Micrometer +6 to +8%**. Agent and Micrometer are indistinguishable; the cost is user time in the request threads. vmagent costs nothing measurable. **eBPF cost: not measured yet**: all runs were taken with Beyla's injected Java agent, which is out of scope; they need a rerun with the agent off. |
| **Side result** | The Micrometer that is **already embedded** in the app (nothing exposed) costs +4 to +5%: the baselines of tasks 01–08 carry it. |

## 2. Cost per request (Task 4)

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

*Figure 1. Extra app CPU per request over the clean app, three load levels. Bars are means over the repetitions; dots are the single repetitions.*

![CPU during the measure window, 40%](images/timeline-cpu-40pct.png)

*Figure 2. App CPU during the measure window at 40% (10 s means), one repetition per variant. The runs are flat; the grey band is the analysis period used for every number. Same charts for [20%](images/timeline-cpu-20pct.png) and [60%](images/timeline-cpu-60pct.png).*

**Takeaways**
1. **Micrometer and agent metrics cost the same**: `mm` − `otelm` is +0.8, +0.6, +1.5 pp, below the spread (sd 1–2 pp).
2. **Metrics on top of traces cost nothing extra** (`tr+otelm` +10.2 vs `tr` +11.5): the agent's fixed hook cost dominates; the signal choice matters little. Traces add about +4 pp over metrics (export threads, [parts](#cost-by-part-40-one-run-per-variant-with-per-thread-cpu)).
3. **The cost does not grow with load in percent** (20 / 40 / 60% give the same range): it is per request.
4. **Latency**: p50 +0.03 to +0.07 ms for every variant (0.45 ms base), p99 +0.1 to +1.3 ms at 60%.
5. **Memory** (Figure 5): agent +49 to +77 MB RSS, Micrometer +1 to +24 MB, traces +61 to +79 MB.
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

*Figure 3. Extra CPU per request at 40%, split into user and kernel time (mean of the repetitions).*

**Agent, Micrometer and traces cost user time only** (+19 to +42 µs per request); the kernel part does not change. The kernel part of eBPF (probes on every socket event) is not measured yet.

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

*Figure 4. Extra CPU per request by thread group at 40% (one run per variant with per-thread CPU).*

**Takeaway: all the metrics cost sits in the Tomcat request threads (the hooks that record every request).** Scraping, the Prometheus endpoint, aggregation and remote write cost less than 1 µs per request. Only traces have a visible export cost (12 µs in exporter threads). The embedded Micrometer in the legacy app pays the same hook as the exposed one.

![memory](images/memory-rss.png)

*Figure 5. Extra RSS over the clean app (three bars per variant: 20%, 40%, 60%).*

![latency](images/latency.png)

*Figure 6. Latency p50 and p99 at 40% and 60%.*

### Storage off vs on

![storage](images/storage-off-on.png)

*Figure 7. Storage off (stub) vs on (VictoriaMetrics store), 40%.*

| | `mm+otelm` (stub) | `mm+otelm-full` (VictoriaMetrics) |
|---|---|---|
| App CPU vs base, 40%, r1 / r2 | +17.5% / +15.5% | +20.7% / +17.4% |
| Remote write | 522 B/s | 521 B/s |

The full store is 2–3 pp higher in both repetitions, equal to the spread; VM runs on the other vCPUs. **The stub is a fair stand-in for storage; if anything it understates by ~2 pp.**

## 3. Volumetrics (Task 3)

Series (sample lines) in one scrape after the load; rates for the 30 s scrape interval ([raw/cost/volumetrics.md](raw/cost/volumetrics.md)).

| Source | Series | Scrape | Samples/s | Remote write (compressed) | With 404 / 500 traffic |
|---|---|---|---|---|---|
| Micrometer | 144 | 20 KB | 4.8 | 185 B/s | 153 series, 21 KB |
| Agent | 195 | 53 KB | 6.5 | 157 B/s | 246 series, 69 KB |
| Beyla (eBPF only) | 236 | 70 KB | – | – | 380 series, 112 KB |
| Micrometer + agent (bridge) | 510 | 112 KB | 17.0 | 522 B/s | – |

![volumetrics](images/volumetrics.png)

*Figure 8. Series and scrape size of one scrape per source, with and without error traffic (404 / 500). Beyla (eBPF only) is in the table, not in the chart; its series are the default Beyla scrape without the `jvm_*` series of the injected agent, rate and remote-write columns need a rerun.*

- Same numbers at 20, 40 and 60%: **volume follows the label values (routes, status codes), not the request rate.**
- 44% of the agent's series are the HTTP histogram (85 of 195: routes × 15 buckets).
- Beyla puts the **raw path** into `http_route` for an unmatched URL (seen: `/does-not-exist`): every distinct unmatched path would add series.
- Pipeline load is negligible: vmagent 0.09 s of CPU per 100 s; the VictoriaMetrics cluster (vminsert, vmstorage, vmselect) 0.35 s per 100 s; the null stub 0.02 s.

## 4. What the contract comparison found (summary)

Details and tables are in [contracts.md](contracts.md).

1. **Names**: agent = semconv names (`http_server_request_duration_seconds`, `jvm_memory_used_bytes`, `jvm_gc_duration_seconds`); Micrometer = `http_server_requests_seconds`, `jvm_gc_pause_seconds`, `hikaricp_*`; Beyla = semconv names for HTTP and `process_*`, no JVM metrics.
2. **Gaps**: the agent has no `process_*` and no `db.client.operation.duration`; Beyla (eBPF only) has no JVM, no DB-client metrics and no `db_client_connections_*`; Micrometer has Tomcat, executors, Spring Data, logback that nobody else has.
3. **Errors**: agent `error_type=500`; Micrometer exception class + `outcome`; Beyla no error label.
4. **Histograms**: the agent's default buckets put 99.99% of requests in the first bucket; Micrometer has no buckets; the bridge turns summaries into `+Inf`-only histograms.
5. **Identity**: the agent adds `target_info` (19 labels) and `otel_scope_*`; Beyla sets `job` / `instance` itself (vmagent needs `honor_labels`).
6. **Duplicates**: with eBPF and the agent together only the HTTP histogram exists twice (1 of 28 names, 26% of series, [ebpf-positioning.md §7](ebpf-positioning.md)); with the Micrometer bridge, `jvm_memory_*` has two label shapes under one name.

## 5. What this means for the architecture

| Question | Evidence here |
|---|---|
| Can eBPF replace the agent for metrics? | Not for the contract: no JVM metrics, no DB-pool, no error label, route cardinality. It gives HTTP and process metrics without a restart. Cost comparison pending. |
| Does eBPF + agent make sense? | Overlap is small (only the HTTP histogram), so the two are complementary: agent for JVM and DB pool, eBPF for HTTP and process. Cost of the combination pending; the vendor recommendation (Grafana, OTel) is about breadth for uninstrumented services. |
| Is vmagent needed? | Beyla and the agent both expose Prometheus endpoints (or push OTLP): something must scrape and ship them (vmagent: < 1 µs/request, 0.08 s CPU per 100 s). Not tested: OTLP push straight into VictoriaMetrics. |
| Cheapest source of the semconv HTTP + JVM contract | OTel agent (+6–8%), the same as Micrometer with a non-semconv contract. |

## 6. Caveats

- One application (Spring PetClinic, read-only mix), one host; 240 s warmup + 360 s measure instead of 900 + 900 s (to fit 10 h); 2 repetitions per level, 3 at 40% for the five main variants.
- Spread between repetitions is 1–5 pp, so differences below ~3 pp (agent vs Micrometer, `tr` vs `tr+otelm`, stub vs full store) are not resolved.
- **At 20% no period passed the rule** (RSS offset ≤ 30 MB): the tolerance was relaxed once to 45 MB for that level (flagged in the tables).
- eBPF is **Beyla v3.36.0**, not the newest OBI (v0.14).
- **eBPF scope:** all `obi` runs were taken with Beyla's default, which loads its own Java agent into the service. That mode is out of scope, so those cost, memory and latency numbers are removed from this document (raw data stays in `raw/runs`). Contract and volumetrics numbers use the same scrapes with the `jvm_*` series removed (`scripts/pure_ebpf09.py`); the cost of pure eBPF needs a rerun with `OTEL_EBPF_JAVAAGENT_ENABLED=false`.
- Cost by part comes from one run per variant (120 + 240 s); thread groups are by thread name, so work done in Tomcat's threads (including hooks and kernel time) is not split further.
- A `watch -n 30 progress-java.sh` of task 08 (started by someone else at ~10:53) ran on the VM during the whole campaign; it was the same for every variant and was stopped on 2026-10-14 21:40. It may inflate absolute CPU slightly, not the comparisons.
- `mm+otelm-full` is 2.6 pp above `mm+otelm` in two repetitions (user time +10 µs per request although VictoriaMetrics runs on other vCPUs): within 2 sd, not explained.
- Native image mode, Go and the eBPF-replaces-vmagent test (OTLP push) are later steps ([tests.md §7](tests.md)).
