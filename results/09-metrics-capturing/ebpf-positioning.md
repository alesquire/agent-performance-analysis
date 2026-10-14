# Task 09 — eBPF for metrics: how the industry positions it

*2026-10-14. Desk research (sources at the end), no measurements. Question: can eBPF (Grafana Beyla, OpenTelemetry eBPF Instrumentation = OBI) capture metrics for Java, and where does it sit next to the agent and Micrometer?*

## Answer first

**eBPF is positioned as a zero-code baseline for RED metrics and service graphs on every workload, not as a replacement for an in-process agent or SDK.** Your supposition holds for metrics: it is the signal eBPF does best. It sees the wire (requests, errors, latency, DB calls, bytes), not the JVM (heap, GC, threads) and not business meaning.

## 1. The common approaches

| Approach | Examples | Metrics it gives | Needs |
|---|---|---|---|
| Library / framework metrics | Micrometer, Prometheus client | whatever the code or framework registers (JVM, HTTP, pools, custom) | dependency in the app; own naming |
| Language agent | OTel Java agent, vendor APM agents | semconv HTTP / JVM / DB-pool metrics, spans, custom via API | `-javaagent`, restart |
| SDK in code | OTel SDK + API | anything, incl. business metrics | code changes |
| **eBPF auto-instrumentation** | **Beyla / OBI**, Odigos (eBPF fallback), Pixie, Coroot, Datadog USM | RED per service (HTTP, gRPC, SQL, Redis, Kafka …), process, network flows | Linux kernel, privileges; no restart, no code |
| Mesh / proxy | Envoy, Istio | RED at the proxy | sidecar or ambient mesh |
| Spans to metrics | collector `spanmetrics`, Tempo generator | RED from traces | 100% of spans |

*The last two rows are general knowledge, not from the sources below.*

## 2. What eBPF gives and does not give

| | eBPF (Beyla / OBI) | Agent / SDK |
|---|---|---|
| HTTP / gRPC RED metrics, DB (SQL, Redis, Mongo) and Kafka duration | **yes**, no code, any language | yes (DB only with the right instrumentation) |
| Latency as the client sees it | **yes**: includes queue time; in Grafana's overload test eBPF latency rose to ~3.3 s while the Java SDK stayed at ~800 ms | no: measured inside the app |
| Service graph | yes (Kubernetes only so far) | needs 100% of spans |
| Process metrics (CPU, memory, disk, network) | yes | agent: no `process.*` here |
| Network flow bytes | yes (`beyla.network.flow.bytes`) | no |
| JVM internals (heap, GC, threads, classes) | **no** | yes |
| Internal spans, exceptions, custom / business metrics | **no** | yes |
| Distributed tracing for Java | weak: reactive frameworks, virtual threads, thread pools | yes |
| Overhead | vendor claims differ widely (one test: Pixie +32% CPU; one: Beyla −24% throughput; "<2%" has no method). **Unverified, to measure here** | measured in tasks 01–08 |

## 3. Contract questions it raises

| Topic | Note |
|---|---|
| Naming | Beyla follows stable semconv since v1.3.1: `http.server.request.duration` (`http_server_request_duration_seconds`), `db.client.operation.duration`, `rpc.*`, `process.*`. It fills the **gaps of the Java agent in `contracts.md`**: `db.client.operation.duration` (stable) and `process.*` |
| Attributes | default `http.route` only with a `routes` config; `url.path`, `client.address` hidden by default; `server_port` has been seen driving series counts |
| Buckets | configurable (`buckets`), unlike the agent's fixed advice buckets |
| Identity | resource attributes (`k8s.*`, `host.*`) added only when metadata is enabled; `target_info` not documented |
| Duplicates | with an SDK present OBI / Beyla disable the overlapping signals; with spans-to-metrics also on, `span.metrics.skip=true` avoids double counting |

## 4. Maturity

OBI is the donation of Beyla to OpenTelemetry. The first alpha was announced in November 2025, a beta around KubeCon EU 2026, and 1.0 is on the 2026 roadmap. Release numbers in the sources disagree, so check the repository before citing a version. Beyla stays as Grafana's distribution. Kernel 5.8+ with BTF is required for Beyla; this WSL kernel is 6.6.

## 5. What it means for this task

| Item | Consequence |
|---|---|
| Java survey (now) | Keep agent vs Micrometer; **add OBI / Beyla for Java as a third source** in the contract comparison: it is a metrics-only, zero-code option and fills the agent's `db.client.operation.duration` / `process.*` gaps. JVM metrics will be missing, which the comparison should show |
| Hypothesis to test | The best combination is eBPF (RED, process, DB, network) + agent / Micrometer for JVM internals — the "hybrid" the industry recommends — and then the agent's HTTP metrics become redundant |
| Cost | measure OBI like the agent: base vs OBI at 20 / 40 / 60% |
| eBPF vs vmagent (task.md, 2026-10-14) | Beyla / OBI expose a Prometheus endpoint or push OTLP; they **capture, they do not scrape or ship**. With the pull model a scraper is still needed. With OTLP push, VictoriaMetrics can take OTLP directly (general knowledge, to verify), so vmagent is not essential there. This is a test for the later step |
| Go | the comparison library vs eBPF is where eBPF also gives traces; unchanged |

## Sources

- [Why OpenTelemetry instrumentation needs both eBPF and SDKs](https://grafana.com/blog/why-opentelemetry-instrumentation-needs-both-ebpf-and-sdks/) (Grafana)
- [OpenTelemetry eBPF Instrumentation Marks the First Release](https://opentelemetry.io/blog/2025/obi-announcing-first-release/)
- [Beyla exported metrics](https://grafana.com/docs/beyla/latest/metrics/); [Beyla histograms](https://grafana.com/docs/beyla/latest/configure/metrics-histograms/); [Beyla cardinality thread](https://community.grafana.com/t/understanding-beyla-cardinality/137203)
- [Grafana Beyla OSS](https://grafana.com/oss/beyla-ebpf/); [OBI 1.0 roadmap guide](https://dev.to/x4nent/opentelemetry-ebpf-instrumentation-obi-the-complete-guide-kubecon-eu-2026-beta-launch-5e2o)
- [eBPF vs traditional APM agents](https://www.groundcover.com/guides/ebpf-vs-traditional-apm-agents); [eBPF auto instrumentation](https://www.groundcover.com/guides/ebpf-auto-instrumentation-explained); [Odigos: what is eBPF](https://odigos.io/blog/what-is-ebpf); [Pixie alternatives](https://betterstack.com/community/comparisons/pixie-alternatives/)

Overhead figures and release numbers come from vendor or blog sources and are not verified.
