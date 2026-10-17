---
title: eBPF for metrics, positioning next to the OTel agent
role: desk research plus measured comparison of eBPF (Beyla / OBI) against the OTel Java agent / library instrumentation for metrics; decision guide "agent only or agent + eBPF"
task: 09-metrics-capturing
covers: [RED metrics per operation, agent vs eBPF overlap (Euler), where each clock starts (queue time), vendor positioning (Grafana, OpenTelemetry, Datadog, Dynatrace), architectures (PlantUML), eBPF roles and side effects, cost of agent / eBPF / both]
keywords: [eBPF, Beyla, OBI, OTel Java agent, RED metrics, queue time, service time, process_*, db_client_operation_duration, Java, Go, vmagent, Collector]
related: [results.md, collectors.md, contracts.md, setup.md, tests.md]
---

# eBPF for metrics: how the industry positions it, and what it costs next to the agent

Can eBPF (Grafana Beyla, OpenTelemetry eBPF Instrumentation = OBI) capture metrics for a Java service, and where does it sit next to the OTel Java agent and Micrometer? Sections 1-6 are desk research (sources at the end), section 7 uses the measurements of this task (versions: OTel Java agent 2.31.1, Beyla 3.36.0, Micrometer 1.17.0; costs in `results.md` §2, §3, contract details in `contracts.md`).

## Contents

- [Answer first](#answer-first)
- [1. The common approaches](#1-the-common-approaches)
- [2. What eBPF gives and does not give](#2-what-ebpf-gives-and-does-not-give)
  - [2.1 RED metrics: per service or per operation, and does the agent capture RED itself?](#21-red-metrics-per-service-or-per-operation-and-does-the-agent-capture-red-itself)
- [3. Contract questions it raises](#3-contract-questions-it-raises)
- [4. What it means for this task](#4-what-it-means-for-this-task)
- [5. Vendor evidence: do they recommend agent + eBPF together?](#5-vendor-evidence-do-they-recommend-agent--ebpf-together)
  - [Other domains: logs and traces](#other-domains-logs-and-traces)
  - [Takeaways](#takeaways)
- [6. Architectures: where eBPF and the agent sit (pictures)](#6-architectures-where-ebpf-and-the-agent-sit-pictures)
  - [Synthesis: who owns which signal](#synthesis-who-owns-which-signal)
  - [Grafana Labs](#grafana-labs)
  - [OpenTelemetry](#opentelemetry)
  - [Datadog](#datadog)
  - [Dynatrace](#dynatrace)
- [7. Overlap: what is captured by the agent, by OBI, by both](#7-overlap-what-is-captured-by-the-agent-by-obi-by-both)
  - [What each setup costs](#what-each-setup-costs)
  - [How the metrics reach VictoriaMetrics](#how-the-metrics-reach-victoriametrics)
  - [vmagent or OpenTelemetry Collector?](#vmagent-or-opentelemetry-collector)
  - [Metrics and traces together](#metrics-and-traces-together)
- [8. Extra option, not in scope: Beyla with its own Java agent](#8-extra-option-not-in-scope-beyla-with-its-own-java-agent)
- [9. eBPF as a technology: roles in the industry and side effects](#9-ebpf-as-a-technology-roles-in-the-industry-and-side-effects)
  - [Answer first](#answer-first-1)
  - [Roles](#roles)
  - [Side effects and limits](#side-effects-and-limits)
  - [What this means for our decision](#what-this-means-for-our-decision)
- [10. How the agent and eBPF time a request: where the clocks start and stop](#10-how-the-agent-and-ebpf-time-a-request-where-the-clocks-start-and-stop)
- [Sources](#sources)

## Answer first

**Decision: agent only, or agent + eBPF (metrics)?** The agent already captures RED, but it times a request inside the process, while eBPF times it on the network level from outside and therefore includes the queue time before the handler (Grafana: SDKs "do not include queue times", eBPF "accurately represents what clients see"; in their overload demo the Java agent's latency did not rise, [Grafana blog](https://grafana.com/blog/why-opentelemetry-instrumentation-needs-both-ebpf-and-sdks/); diagram and details: section 10). Adding eBPF therefore buys the outside view and extra metrics, not a second copy of RED, and costs the sum of both.

**Use agent + eBPF if** (each point is a reason the agent alone cannot give, at the cost shown in the table below):
- **You alert on or report the latency your clients experience.** The agent shows service time only; under overload its latency stays flat while eBPF's rises (Grafana's demo). Without eBPF such a saturation is invisible in the agent's RED.
- **You need a service graph or span metrics that do not depend on trace sampling.** eBPF produces them for every request (Grafana: "without relying on trace sampling"); SDKs "don't provide service graph metrics out of the box" and need a span-derived pipeline.
- **You need host and process metrics** (`process_*` with pid, command, owner; network flows) next to the service metrics.
- **You need SQL / database call metrics in Go**, where the library instrumentation did not give them (the Go agent-only scrape had no `db_*`).
- **Part of the fleet cannot take an agent** (vendor binaries, unsupported libraries): eBPF gives these the same RED, so one contract covers every service, agents or not.

**Use the agent only if** none of the above applies: you care about application service time, you want accurate routes and the JVM or Go runtime metrics, and you do not want to pay about twice the CPU (Java +17% against +8.4%) and +228 MB of memory for the same histogram. With a working agent OpenTelemetry sees "rarely a reason to migrate" ([OBI release post](https://opentelemetry.io/blog/2025/obi-announcing-first-release/)); the first two reasons above are the ones that justify adding eBPF anyway.

**If traces are already collected by the agent, what does eBPF's CPU buy?** Mostly insurance, little day-to-day information. Datadog's logic is the same: eBPF fills the services without a tracer. With agent traces in place (and the agent's own RED metrics) the request rate, errors and duration of every request are already known, and in normal load the eBPF histogram says the same (Java −1.8%, Go +16% to +22%, section 10). What remains for the money, with the cost measured with traces on (Java eBPF metrics +23.7% against +14.5% for the agent's traces alone; Go +48.5% against +12.6%; +228 MB of memory; [results.md](results.md) §4, §2.9):

| What eBPF still adds | Is it worth the CPU? | Cheaper way (general knowledge, not measured here) |
|---|---|---|
| Client-view latency and saturation: the queue before the handler | the only thing the agent cannot show; matters only when you run close to overload | thread-pool / queue metrics of the agent or the framework, or latency at the load balancer or ingress |
| Service graph and span metrics without sampling | only if traces are sampled; at 100% sampling the spans already give them | spans to metrics in the Collector (`spanmetrics` connector) or the trace backend |
| `process_*` (pid, command, owner) and network flows | not for a service the agent already covers | node exporter / cAdvisor, which cost a small fraction of eBPF |
| SQL call metrics in Go | duplicates the SQL spans you already collect | spans to metrics |
| Services without an agent | **yes**, this is the reason to have eBPF at all | none without touching the service |

So: with traces and an agent on every service, eBPF is justified only as protection against an unseen overload (latency your clients see) and for the services that cannot take an agent. If you do not run near saturation and the agent covers the service, the +10% (Java) or +34% (Go) CPU buys almost nothing that the traces and the agent do not already give. A cheaper test of the overload argument is an overload run on our setup (not done; it needs your approval).

**What Datadog and Dynatrace do when an agent is already in use.**

- **Datadog: yes, both, for breadth and for the network.** The tracer (APM) stays; eBPF is added as Universal Service Monitoring (system-probe in the Agent) for **services that have no tracer** (legacy, third-party, other teams'), where it gives RED "from every service in your infrastructure, irrespective of the programming language" without code changes. Datadog's own reasoning is that RED may be enough to call an incident, but for deep troubleshooting you need APM: breadth from eBPF, depth from the tracer ([USM blog](https://www.datadoghq.com/blog/universal-service-monitoring-datadog/)). The two are separate metric families (`universal.http.*` against `trace.*`), not merged; names must be matched through environment variables set at process start; there is no official precedence rule when both cover one service (our section 5). eBPF is also used for network monitoring and runtime security, which an in-process tracer cannot do.
- **Dynatrace: no, not for application metrics.** OneAgent's code modules already give code-level metrics and traces, so eBPF is used for what they do not cover: service discovery and the NetTracer (TCP connection metrics per connection: bytes, packets, retransmits, round-trip time), Linux only and included with OneAgent ([NetTracer docs](https://docs.dynatrace.com/docs/observe/infrastructure-observability/networks-classic/network-monitoring-with-nettracer)). The community post on discovery names low overhead as the reason ([community](https://community.dynatrace.com/t5/Dynatrace-tips/eBPF-Service-Discovery/m-p/256019)). Our inference, not stated by Dynatrace: kernel hooks see connections of all processes and containers without per-process instrumentation, which code modules do not. For OTel data Dynatrace recommends OTLP ingest, without OneAgent, for most cases, and warns about duplicate spans when both run.
- **Pattern across vendors:** with an agent in place the vendors do not use eBPF to measure the same request again; they use it for what the agent cannot see (uninstrumented services, network, security, discovery). Only Grafana and OpenTelemetry explicitly recommend running the eBPF RED next to an SDK, and OpenTelemetry says it is a 2026 goal, not finished (section 5). Evidence level: vendor documentation and blogs; no independent comparison.

| | Agent only | Agent + eBPF |
|---|---|---|
| RED (HTTP request duration) | yes, service time inside the process, accurate framework routes | same histogram again (the only overlap, 26% of the series) plus the client-view latency incl. queue time (vendor claim, **not measured here**: our load had no queueing) |
| Metrics only the second source has | JVM, GC, threads, DB pool (19 of 28 Java metrics); Go runtime | `process_*` with `process_pid`, `process_command`, `process_owner` (Java and Go); in Go the SQL metric `db_client_operation_duration_seconds` with `db_namespace`, `db_operation_name` |
| CPU, Java (µs per request, % of clean) | +32 (8.4%) | about +63 (16.6%, [results.md §2.9](results.md)) |
| CPU, Go | +10 (6.1%) | eBPF alone +58 (34%); with agent traces +82 (48.5%) against +22 (13%) for the agent alone |
| Memory | +64 MB (Java agent heap) | about +294 MB for both (Beyla alone +228 MB, mostly kernel memory of its BPF maps) |

**eBPF is positioned as a zero-code baseline for RED metrics and service graphs on every workload, not as a replacement for an in-process agent or SDK.** For metrics it is what eBPF does best: it sees the wire (requests, errors, latency), not business meaning.

In this task eBPF means Beyla / OBI as an eBPF filter only: it does not load anything into the service, so it has no JVM metrics. Next to the OTel Java agent the two overlap on a single metric, the HTTP request-duration histogram (measured scrapes, see section 7):

![Euler diagrams agent vs OBI](images/overlap-euler.png)

*Figure 1. What the OTel Java agent, Beyla (eBPF only) and both capture, by logical metric (circle area proportional to the number of metric names; details in section 7).*

**Attributes (label keys), Java.** Do not confuse the two counts: the Euler circles count **metrics** (Java: 19 agent only, 8 eBPF only, **1 in both**, the HTTP histogram; Go: 11, 7, 1), the table counts **attributes** (label keys). Of the attributes, only the ✔ ✔ rows are shared: **4 in Java** (the four labels of the one shared histogram) and **1 in Go** (`rpc_method`); every other row is one-sided (✔ – or – ✔) and counts as agent only or eBPF only. Source: `raw/overlap-attrs.json` (scenario 4 against scenario 7, 40% load); the metrics that carry them are in the note column.

| Attribute (label key) | Agent | eBPF | Note |
|---|---|---|---|
| `http_request_method` | ✔ | ✔ | RED histogram `http_server_request_duration_seconds`; eBPF also on the body-size histograms |
| `http_response_status_code` | ✔ | ✔ | same |
| `http_route` | ✔ | ✔ | same; agent: framework template, eBPF: `routes` config |
| `url_scheme` | ✔ | ✔ | same |
| `network_protocol_version` | ✔ | – | RED histogram (HTTP version) |
| `server_address, server_port` | – | ✔ | RED and body-size histograms |
| `service_name, service_namespace` | – | ✔ | all eBPF metrics (resource identity put into labels) |
| `job, instance` | – | ✔ | all eBPF metrics (added by the scrape, the agent's `target_info` carries identity instead) |
| `process_pid, process_parent_pid, process_command, process_owner` | – | ✔ | `process_*` only |
| `host_name` | – | ✔ | `process_*` |
| `cpu_mode, disk_io_direction, network_io_direction` | – | ✔ | `process_*` |
| `jvm_gc_name, jvm_gc_action` | ✔ | – | `jvm_gc_duration` |
| `jvm_memory_type, jvm_memory_pool_name` | ✔ | – | `jvm_memory_*` |
| `jvm_thread_state, jvm_thread_daemon` | ✔ | – | `jvm_thread` |
| `pool_name, state` | ✔ | – | `db_client_connections_*` (DB pool) |
| `otel_scope_name, otel_scope_version, otel_scope_schema_url` | ✔ | – | every agent metric (instrumentation scope; the Collector adds them to eBPF text too, [collectors.md](collectors.md) §6) |

**The same for the Go service.**

For the Go service of tasks 04 / 06 (gRPC + SQL) both sources export metrics too. Of the 19 logical metrics only the RPC server latency histogram is the same (under two names: the agent's `rpc_server_duration_milliseconds`, eBPF's `rpc_server_call_duration_seconds`); the agent adds the Go runtime (`go_*`) and RPC size metrics, eBPF adds the SQL call duration (`db_client_operation_duration`) and the process metrics. Traces: both produce 2.00 spans per request (gRPC server + SQL), so on Go eBPF traces are usable. Measured cost: [results.md §3](results.md).

![Euler diagram, Go](images/overlap-euler-go.png)

*Figure 2. Logical metrics of the agent and of eBPF for the Go service (circle area proportional to the number of metric names).*

**Attributes (label keys), Go.** Source: `raw/overlap-attrs.json`, scenario 4 against scenario 7, 40% load.

| Attribute (label key) | Agent | eBPF | Note |
|---|---|---|---|
| `rpc_method` | ✔ | ✔ | RPC duration histogram (agent `rpc_server_duration_milliseconds`, eBPF `rpc_server_call_duration_seconds`; value `GetProduct` vs `/oteldemo.ProductCatalogService/GetProduct`) |
| `rpc_system` | ✔ | – | = eBPF `rpc_system_name` (older / newer semconv) |
| `rpc_system_name` | – | ✔ | = agent `rpc_system` |
| `rpc_grpc_status_code` | ✔ | – | = eBPF `rpc_response_status_code` (`0` vs `OK`) |
| `rpc_response_status_code` | – | ✔ | = agent `rpc_grpc_status_code` |
| `rpc_service` | ✔ | – | eBPF has it inside `rpc_method` |
| `db_system_name, db_namespace, db_operation_name, db_response_status_code, error_type` | – | ✔ | `db_client_operation_duration_seconds` (the SQL calls, 18 series) |
| `server_address, server_port, service_name, service_namespace, job, instance` | – | ✔ | all eBPF metrics |
| `process_pid, process_parent_pid, process_command, process_owner, host_name, cpu_mode, disk_io_direction, network_io_direction` | – | ✔ | `process_*` |
| `go_memory_type` | ✔ | – | `go_memory_used` |
| `otel_scope_name, otel_scope_version, otel_scope_schema_url` | ✔ | – | every agent metric |

Reading: on the shared RED histogram the identity of a request (method, status, route) is the same in both for Java, and only `rpc_method` has the same key in Go (the other RPC keys exist in both under different semconv names). Everything else is source-specific: eBPF adds host and process identity and the SQL call attributes, the agent adds runtime and pool attributes and the instrumentation scope.

Beyond metrics (security, network monitoring below the process, profiling) and the side effects of the technology: section 9.

Industry view (section 5): Grafana and OpenTelemetry recommend eBPF plus SDK explicitly, Datadog partly, Dynatrace does not. Section 7 shows the overlap with Euler diagrams and the metric paths to VictoriaMetrics.

## 1. The common approaches

| Approach | Examples | Metrics it gives | Needs |
|---|---|---|---|
| Library / framework metrics | Micrometer | whatever the code or framework registers (JVM, HTTP, pools, custom) | dependency in the app; own naming |
| Language agent | OTel Java agent | semconv HTTP / JVM / DB-pool metrics, spans, custom via API | `-javaagent`, restart |
| **eBPF auto-instrumentation** | **Beyla / OBI** | RED per service (HTTP, gRPC, SQL, Redis, Kafka …), process, network flows | Linux kernel, privileges; no restart, no code |


## 2. What eBPF gives and does not give

| | eBPF (Beyla / OBI) | Agent / SDK |
|---|---|---|
| HTTP / gRPC RED metrics, DB (SQL, Redis, Mongo) and Kafka duration | **yes**, no code, any language | yes (DB only with the right instrumentation) |
| Latency as the client sees it | **yes**: includes queue time; in Grafana's overload test eBPF latency rose to ~3.3 s while the Java SDK stayed at ~800 ms | no: measured inside the app |
| Service graph | yes (Kubernetes only so far) | needs 100% of spans |
| Process metrics (CPU, memory, disk, network) | yes | agent: no `process.*` here |
| Network flow bytes | yes (`beyla.network.flow.bytes`) | no |
| JVM runtime metrics | **no** (an eBPF filter does not see the JVM runtime) | yes (memory, GC, threads, classes, CPU) |
| Internal spans, exceptions, custom / business metrics | **no** | yes |
| Distributed tracing for Java | weak: reactive frameworks, virtual threads, thread pools | yes |
| Overhead | vendor claims differ widely (Pixie +32% CPU, Beyla −24% throughput, "<2%" without method). Measured here: eBPF +10% CPU (kernel time) and +230 MB memory ([results.md §2](results.md)) | agent +8.5% (`results.md` §2) |

### 2.1 RED metrics: per service or per operation, and does the agent capture RED itself?

**eBPF computes RED per operation (HTTP method and route), not only per service. The agent captures RED itself as well.** Both produce the same histogram.

| | eBPF (Beyla / OBI) | OTel Java agent |
|---|---|---|
| RED metric | `http.server.request.duration` (rate, errors and duration in one histogram) | the same metric |
| Labels | `http_request_method`, `http_response_status_code`, `http_route`, `url_scheme` ([results.md](results.md), Euler circles) | the same four labels |
| Granularity | per operation: one series set per route × status code × bucket. The per-service view (service graph, totals) is an aggregation of these series on the metrics side | the same |
| Route quality | weaker: `http.route` only with a `routes` config; an unmatched URL puts the raw path into the label (seen: `/does-not-exist`), so every distinct unmatched path adds series; no error label for HTTP | accurate: the route template comes from the framework (Spring) |
| Other RED-related metrics | `process.*`, body sizes; HTTP, gRPC, SQL, Redis, Mongo, Kafka duration (DB metrics only with the right instrumentation; `db.client.operation.duration` did not appear in our Java scrape) | JVM, DB pool, internal metrics |

- This is the only duplicated metric between agent and eBPF: 1 of 28 metric names but 26% of the series (about 85 per source), because histograms are series-heavy.
- In the setup "agent for traces, eBPF for metrics" the agent's own metrics are switched off (`otel.metrics.exporter=none`), so the RED histogram comes from eBPF alone.
- Most accurate per-operation RED: the agent. RED without touching the application: eBPF, with `routes` configured to limit cardinality.

## 3. Contract questions it raises

| Topic | Note |
|---|---|
| Naming | Beyla follows stable semconv since v1.3.1: `http.server.request.duration` (`http_server_request_duration_seconds`), `db.client.operation.duration`, `rpc.*`, `process.*`. In the Java scrape it adds `process.*` and body-size histograms; `db.client.operation.duration` did not appear |
| Attributes | default `http.route` only with a `routes` config; `url.path`, `client.address` hidden by default; `server_port` has been seen driving series counts |
| Buckets | configurable (`buckets`), unlike the agent's fixed advice buckets |
| Identity | resource attributes (`k8s.*`, `host.*`) added only when metadata is enabled; `target_info` not documented |
| Duplicates | vendors say OBI / Beyla skip signals an SDK already exports; in our scrapes (agent + Beyla) the HTTP histogram appears in both, nothing was skipped (section 7) |

## 4. What it means for this task

| Item | Consequence |
|---|---|
| Java survey | Agent and Beyla are compared in section 7; Micrometer is covered in `contracts.md` and `results.md` §3 |
| Hybrid | The industry's hybrid (eBPF baseline plus agent for JVM, traces and custom metrics) saves cost only if each signal has one owner. With eBPF alone the only overlap is the HTTP histogram (section 7) |
| Cost | measured for agent and eBPF: [results.md §2](results.md); both together: [results.md §2.9](results.md) |
| eBPF vs vmagent | Beyla / OBI expose a Prometheus endpoint or push OTLP; they **capture, they do not scrape or ship**. With the pull model a scraper is still needed. With OTLP push, VictoriaMetrics can take OTLP directly (general knowledge, to verify), so vmagent is not essential there. Not measured yet |
| Go | the comparison library vs eBPF is where eBPF also gives traces; unchanged |

## 5. Vendor evidence: do they recommend agent + eBPF together?

| Vendor | eBPF is used for | Agent / SDK is used for | Stated relation | Evidence level |
|---|---|---|---|---|
| **Grafana Labs** (Beyla, Alloy) | RED metrics, service graph, network flows for every workload | detailed traces, JVM / runtime metrics, custom metrics, trace ids in logs | **explicit hybrid**: "eBPF for baseline, SDKs for deep insight"; assign each signal to one producer; Beyla / OBI detect an SDK and skip the overlapping signals | vendor blog + docs (strong); duplicate-handling details from a third-party article |
| **OpenTelemetry** (OBI) | same as Beyla (it is the donation) | SDKs and agents | **explicit hybrid is a 2026 goal**: epic #1140 "OBI additive to apps with OTel SDK / agents, without duplicates". Today detection is *reactive* (watches OTLP export), all-or-nothing per signal; for **Java**, discovery / additive coverage / request timing are *partial*, exemplars and metrics API *not started*. Logs and profiles out of scope | project docs (strong) |
| **Datadog** | Universal Service Monitoring (system-probe, a separate Agent process): `universal.http.server/client` golden signals for services that are not instrumented; network monitoring; security | APM tracers: `trace.*` metrics, spans | **complementary, not merged**: separate metric families (`universal.http.*` vs `trace.*`), translation tables; USM named from env vars, so a service named in code differs between the two; third parties: "APM by default, USM as stop-gap / breadth". **No official precedence rule found** | docs (medium); coexistence is inferred |
| **Dynatrace** | service discovery and the NetTracer (TCP connection metrics: bytes, retransmits, RTT); community: "not much adoption beyond discovery" | OneAgent injection (LD_PRELOAD, code modules) for code-level data, **and** OTLP ingest; "for most cases export OTLP directly, without OneAgent" | **eBPF is not a metrics source for applications**; the pair that is recommended is OneAgent *or* OTel, with duplicate-span warnings when both are on | docs + community (medium) |

### Other domains: logs and traces

| Signal | Who produces it | Evidence |
|---|---|---|
| **Traces** | agent / SDK everywhere; eBPF only for Go, Node, Python, Ruby, NGINX, PHP; weak for Java (reactive, virtual threads, pools) | OBI release blog, Grafana blog |
| **Logs** | **never eBPF**: Grafana: only SDKs add trace ids to logs; OBI epic: logs out of scope; Datadog: logs correlate by service tags; Dynatrace: OneAgent log module or OTLP | Grafana blog, epic #1140 |
| **Metrics** | the one signal where eBPF is a first-class source (RED, process, network); runtime / custom metrics stay with the agent | all of the above |

### Takeaways

1. **"Agent + eBPF together" is the explicit recommendation of Grafana and OpenTelemetry**, not of the industry in general. Datadog sells them as complementary products (breadth vs depth) and Dynatrace does not use eBPF for application metrics at all.
2. **The split is by signal and by depth**: eBPF owns the wire-level RED, process and network metrics; the agent owns JVM, internals, custom metrics, traces and log correlation.
3. **Coexistence is not free**: duplicates are suppressed by detection (OBI / Beyla) or by tagging (`span.metrics.skip`), and OBI's own epic calls the current detection coarse. Service identity must match between the two (`service.name`, `service.instance.id`; Datadog: unified service tags).
4. **For Java the evidence is the weakest**: OBI's Java coexistence is "partial" and Java tracing is a known weak spot, so measure it here (contract, duplicates, cost) instead of relying on the claim.
5. **Vendors split into two camps on the source of the eBPF data.** Grafana, Splunk, Coralogix and Odigos took part in OBI / ship it (named in the first-alpha announcement); **Datadog and Dynatrace use their own eBPF code** (Datadog: USM, network, security; Dynatrace: discovery, NetTracer) and neither documents OBI support. Datadog accepts OTLP and OTel SDK data in its Agent instead.
6. **Datadog details**: USM runs in the Agent as a separate process and reads service names from environment variables set at process start (names set in code are seen by the tracer but not by USM); its metrics are separate from `trace.*`; the service dependency map and Software Catalog endpoints still depend on APM traces.
7. **Gaps in the evidence**: no official Datadog statement on precedence when USM and APM cover the same service; no Dynatrace statement on eBPF next to OneAgent code modules; overhead numbers are vendor claims.

## 6. Architectures: where eBPF and the agent sit (pictures)

Each picture marks what the sources document in its note; elements marked as general knowledge are not from the sources. The diagrams are PlantUML blocks embedded in this text.

### Synthesis: who owns which signal

```plantuml
@startuml
title Who owns which signal when eBPF and an agent coexist (synthesis of the four vendors)
skinparam componentStyle rectangle
skinparam defaultFontSize 12

package "Signals" {
  component "RED metrics, service graph,\nnetwork flows, DB calls" as red
  component "Process metrics" as proc
  component "JVM runtime metrics\n(memory; GC, threads, classes)" as jvm
  component "Traces" as tr
  component "Logs and trace correlation" as lg
  component "Custom and business metrics" as cu
}

package "Sources" {
  component "eBPF\nBeyla / OBI, Datadog USM,\nDynatrace NetTracer" as ebpf
  component "In-process agent or SDK\nOTel, dd-trace, OneAgent code module" as agent
}

ebpf -down-> red : owns (Grafana, OTel, Datadog)
ebpf -down-> proc : owns
ebpf ..> jvm : memory only (OBI 0.13+)
agent -down-> jvm : owns the rest
agent -down-> tr : owns (weak for Java in eBPF)
agent -down-> lg : owns (eBPF never)
agent -down-> cu : owns

note bottom of red
  Dynatrace is the exception:
  it uses eBPF for discovery and network only,
  RED comes from the injected code module.
  Datadog keeps USM and APM as separate metric families.
end note
@enduml
```

### Grafana Labs

```plantuml
@startuml
title Grafana Labs: Beyla / OBI (eBPF) next to the SDK
skinparam componentStyle rectangle
skinparam defaultFontSize 12

node "Host or Kubernetes node" {
  node "Application (JVM)" as app {
    component "OTel SDK or Java agent\n(Grafana OTel Java distribution)\ntraces, JVM metrics, custom metrics,\ntrace ids in logs" as sdk
  }
  node "Linux kernel" as kern {
    component "eBPF probes" as probes
  }
  component "Beyla / OBI\nprivileged, no restart\nRED metrics, service graph,\nnetwork flows, process metrics" as beyla
  component "Grafana Alloy\n(OpenTelemetry Collector distribution)" as alloy
}

database "Mimir / Prometheus\nmetrics" as mimir
database "Tempo\ntraces" as tempo
database "Loki\nlogs" as loki

app -down-> probes : requests on the wire
probes -right-> beyla
sdk -down-> alloy : OTLP traces, metrics, logs
beyla -down-> alloy : Prometheus endpoint\nor OTLP
alloy -down-> mimir
alloy -down-> tempo
alloy ..> loki : logs

note right of beyla
  Documented (Grafana docs and blog):
  - Beyla turns off its own tracing for a service
    that already has an OTel SDK
  - span.metrics.skip=true avoids duplicate
    span-derived metrics
  - eBPF = baseline, SDK = depth
  - logs with trace ids come from the SDK only
  - Java: RED metrics recommended; traces only
    with limits (reactive code: not recommended)
  Backends (Mimir, Tempo, Loki) are general knowledge
end note
@enduml
```

### OpenTelemetry

```plantuml
@startuml
title OpenTelemetry: OBI (eBPF) next to SDKs and agents
skinparam componentStyle rectangle
skinparam defaultFontSize 12

node "Host or Kubernetes node" {
  node "Application (JVM)" as app {
    component "OTel SDK / Java agent\nspans, JVM metrics, custom telemetry" as sdk
  }
  node "Linux kernel" as kern {
    component "eBPF probes" as probes
  }
  component "OBI\n(OpenTelemetry eBPF Instrumentation)\nRED metrics, spans, service graph,\nnetwork, JVM memory metrics" as obi
  component "OpenTelemetry Collector\n(planned: OBI as a receiver)" as col
}

cloud "Any OTLP backend" as be

app -down-> probes : requests on the wire
probes -right-> obi
sdk -down-> col : OTLP
obi -down-> col : OTLP or Prometheus
col -down-> be

obi ..> sdk : watches the SDK's OTLP export\n(reactive detection today)

note right of obi
  Documented (OTel docs, OBI epic 1140, 2026 goals):
  - OBI does not duplicate what an SDK owns,
    suppression is per signal (all or nothing today)
  - goal: suppress only overlapping protocol and role,
    keep complementary OBI coverage
  - goal: wrap SDK traces, exemplars link OBI metrics to SDK traces
  - SDK resource attributes are authoritative
  - Java: discovery and additive coverage partial,
    Metrics API and exemplars not started
  - logs: out of scope
end note
@enduml
```

### Datadog

```plantuml
@startuml
title Datadog: Universal Service Monitoring (eBPF) next to the APM tracer
skinparam componentStyle rectangle
skinparam defaultFontSize 12

node "Host or Kubernetes node" {
  node "Application (JVM)" as app {
    component "dd-trace tracer (APM)\nspans, trace.* metrics" as tracer
  }
  node "Linux kernel" as kern {
    component "eBPF probes" as probes
  }
  node "Datadog Agent" as agent {
    component "Agent core\ninfrastructure metrics, log tailing,\nOTLP ingestion" as core
    component "Trace agent" as ta
    component "system-probe\nUSM: universal.http.* golden signals\nnetwork monitoring, security" as sp
  }
}

cloud "Datadog backend" as dd

tracer -down-> ta : traces
app -down-> probes : requests on the wire
probes -right-> sp
core -down-> dd
ta -down-> dd
sp -down-> dd

note right of sp
  Documented (Datadog docs, third-party comparisons):
  - USM needs no code change, runs as a separate Agent process
  - USM metrics (universal.http.*) are separate from
    APM metrics (trace.*); operation names universal.http.server / client
  - USM reads the service name from environment variables at process start,
    a name set in code is seen by the tracer, not by USM
  - service map and Software Catalog endpoints depend on APM traces
  - positioning: APM where you can instrument, USM for breadth
    and uninstrumented services
  - no official rule found for which one wins on the same service
  - no OBI integration documented; OTel data enters through OTLP ingestion
  The Trace agent and Agent core split is general knowledge
end note
@enduml
```

### Dynatrace

```plantuml
@startuml
title Dynatrace: OneAgent (injection) with eBPF only for discovery and network
skinparam componentStyle rectangle
skinparam defaultFontSize 12

node "Host or Kubernetes node" {
  node "Application (JVM)" as app {
    component "OneAgent code module\ninjected with LD_PRELOAD\ncode-level traces and metrics" as cm
    component "OpenTelemetry SDK (optional)\nspans, metrics, logs" as sdk
  }
  node "Linux kernel" as kern {
    component "eBPF probes" as probes
  }
  node "OneAgent" as oa {
    component "eBPF service discovery" as disc
    component "NetTracer\nper-connection TCP metrics:\nbytes, packets, retransmits, RTT" as nt
    component "local OTLP endpoint\ntraces only (OpenTelemetry Span Sensor)" as lep
  }
}

component "ActiveGate" as ag
cloud "Dynatrace" as dt

app -down-> probes : sockets
probes -right-> disc
probes -right-> nt
cm -down-> oa : code-level data
sdk -down-> lep : OTLP traces
sdk ..> dt : OTLP traces, metrics, logs\n(recommended for most cases)
oa -down-> ag
ag -down-> dt

note right of oa
  Documented (Dynatrace docs and community):
  - eBPF is used for service discovery and NetTracer,
    community: not much adoption beyond discovery
  - application metrics and traces come from the injected code module
  - for most cases Dynatrace recommends exporting OTLP directly
    without OneAgent
  - Span Sensor plus OTLP export creates duplicate spans
  - OneAgent endpoint takes traces only, the OTLP ingest API takes all three signals
  - no OBI support documented
  ActiveGate routing is general knowledge
end note
@enduml
```

## 7. Overlap: what is captured by the agent, by OBI, by both

Starting point: a clean microservice that produces no metrics or traces. We add either the OTel Java agent, or eBPF (Beyla / OBI), or both, each with a collector path to VictoriaMetrics. Beyla is an **eBPF filter only: it does not load a Java agent into the service**. Sources: agent 2.31.1 (20 metric names), Beyla 3.36.0 (9 names). Only captured measurements are counted: info and self-metrics (`target_info`, `beyla_build_info`, Beyla's own endpoint errors) are left out, and one metric name means all its series (a histogram's buckets, sum and count are one metric).

Figure 1 (Answer first) shows the overlap. Agent and eBPF scrapes of one 40% run each; scripts `scripts/overlap09.py`, `scripts/overlap_chart09.py`, data `raw/cost/overlap.json`.

| Region | Names | Series | What it is |
|---|---|---|---|
| **Agent only** | 19 (68%) | 109 (32%) | all `jvm.*` (12 names), `db.client.connections.*` (7 names, connection pool) |
| **Both** | 1 (4%) | agent 85 / OBI 90 (26%) | `http.server.request.duration`, the RED histogram: one metric name, but about 85 series (routes × status codes × buckets) in each source |
| **OBI only** | 8 (29%) | 142 (42%) | `http.server.request.body.size` / `response.body.size` (130 series, over half of everything OBI exports), `process.*` (6 names, 12 series) |

Takeaways:

- **Only one real metric is duplicated: the HTTP RED histogram.** It is 1 of 28 names but 26% of the series, because histograms are series-heavy (the RED histogram alone is 75 / 80 bucket series).
- **The split of work is then clean:** the agent owns JVM and DB pool, eBPF owns process counters and body sizes, and the one overlap is the HTTP histogram. Both time the same request, at different points (servlet vs socket), so labels and buckets differ slightly. One of them can be switched off.
- **Over half of OBI's series are the two body-size histograms**, low value for most services. They are a candidate to drop.

The attribute tables for Java and the Go circles, tables and traces are in Answer first, after Figure 1.

### What each setup costs

| Setup | Metric names | Series per scrape | End-to-end extra CPU per request (40% load, [results.md §2](results.md); C: [results.md §2.9](results.md)) |
|---|---|---|---|
| A. Agent only | 20 | 194 | +8.4% (VMAgent), +8.9% (Collector, scrape) |
| B. eBPF only (Beyla) | 9 | 232 | +10.1% (VMAgent), +10.0% (Collector, scrape) |
| C. Both | 28 | 426 (about 339 if the HTTP histogram is taken from one side only) | +16.6% (VMAgent), +16.8% (Collector): the sum |

### How the metrics reach VictoriaMetrics

Beyla does not assume vmagent, and the agent does not either. Both only expose data: Beyla a Prometheus endpoint (`:9400`) or OTLP push, the agent a Prometheus endpoint (`:9464`) or OTLP push. Something must pull or receive it, and that can be vmagent, an OTel Collector, or (for OTLP push only) VictoriaMetrics itself. VictoriaMetrics accepts OTLP at `/opentelemetry/v1/metrics` (single node) and `/insert/<tenant>/opentelemetry/v1/metrics` (vminsert); a collector can push there with the `otlphttp` exporter. In our measurements vmagent scraped both endpoints (Beyla needed `honor_labels` because it sets `job` / `instance` itself).

Three setups on the same clean service. Dotted lines are not data flow. Red marks what reaches VictoriaMetrics twice in setup C.

```plantuml
@startuml
title Metric paths: microservice (left) to VictoriaMetrics (right)
skinparam componentStyle rectangle
skinparam defaultFontSize 12
left to right direction

rectangle "A. OTel Java agent only" as A {
  component "Service (JVM)\n+ OTel Java agent\nHTTP RED, JVM, DB pool" as a_app #lightblue
  component "vmagent or\nOTel Collector" as a_col
}

rectangle "B. eBPF only" as B {
  component "Service (JVM)\nunchanged" as b_app
  component "Beyla / OBI + eBPF probes\nHTTP RED, body sizes, process" as b_obi #lightgreen
  component "vmagent or\nOTel Collector" as b_col
}

rectangle "C. Agent + eBPF" as C {
  component "Service (JVM)\n+ OTel Java agent\nJVM, DB pool, HTTP RED" as c_app #lightblue
  component "Beyla / OBI + eBPF probes\nHTTP RED, body sizes, process" as c_obi #lightgreen
  component "vmagent or\nOTel Collector\n(two sources)" as c_col
}

node "VictoriaMetrics cluster" as vm {
  component "vminsert" as vi
  database "vmstorage" as vs
  component "vmselect" as vsel
}

a_app -> a_col : Prometheus :9464\nor OTLP push
b_obi -> b_col : Prometheus :9400\nor OTLP push
b_app .. b_obi : observed from the kernel
c_app -[#red]-> c_col : HTTP RED + JVM + DB pool
c_obi -[#red]-> c_col : HTTP RED + body sizes + process
c_obi .. c_app : observes

a_col --> vi : remote write / OTLP
b_col --> vi : remote write / OTLP
c_col --> vi : remote write / OTLP
vi --> vs
vs --> vsel

note bottom of C
  Duplicate in C (red): http.server.request.duration
  = 85 + 90 series paid twice.
  Unique: agent JVM and DB pool; OBI body sizes and process.*
end note
@enduml
```

### vmagent or OpenTelemetry Collector?

Yes, the Collector can replace vmagent for metrics, with trade-offs. vmagent column checked against the vmagent docs; Collector column is general knowledge of the contrib distribution (not re-verified here).

| Function | vmagent | OpenTelemetry Collector (contrib) |
|---|---|---|
| Signals | metrics only | metrics, traces, logs |
| Pull (scrape) | native Prometheus scrape configs, all Prometheus service discovery | `prometheus` receiver (embedded Prometheus scraper, same discovery); a separate scrape config inside the collector YAML |
| Push in | Prometheus remote write, OTLP over HTTP, InfluxDB, Graphite, Datadog, and more | OTLP over gRPC and HTTP, and hundreds of receivers |
| Label / data editing | Prometheus relabeling, global and per destination | processors: `attributes`, `resource`, `filter`, `transform` (OTTL), `metricstransform` |
| Aggregation, dedup | built-in streaming aggregation and deduplication | limited (`interval`, `cumulativetodelta`, `deltatocumulative`) |
| Buffering when VM is down | on-disk queue, size cap per URL, on by default | in-memory queue and retry; persistent queue needs the `file_storage` extension |
| Several destinations | replicate or shard per URL, per-destination relabeling | several exporters in a pipeline (fan-out) |
| Cardinality protection | per-target limits, hourly and daily series limits | none built in |
| To VictoriaMetrics | remote write (native) | `prometheusremotewrite` or `otlphttp` exporter |
| Histogram / temporality handling | passes data as it is | can convert (delta to cumulative), needs care with OTLP delta |
| Cost | not measurable on the app side (< 1 µs/req in our runs) | not measured in this task |

- **Metrics only, Prometheus-style:** vmagent is simpler and safer (disk buffer, series limits, aggregation).
- **Traces or logs in the same design:** the Collector is needed anyway, and it can also carry the metrics, so one component instead of two.
- **Mixed designs are common:** vmagent for scraping metrics, Collector for traces.

### Metrics and traces together

The agent captures the traces (Java is where eBPF traces are weakest, see section 5); eBPF captures the metrics. The agent's own metrics are turned off (`otel.metrics.exporter=none`), so the only duplicate of setup C disappears: the HTTP RED histogram then comes from eBPF alone.

```plantuml
@startuml
title Traces + metrics: elements and flows
skinparam componentStyle rectangle
skinparam defaultFontSize 12
left to right direction

node "Host / pod" {
  node "Linux kernel" {
    component "eBPF probes" as probes
  }
  component "Service (JVM)\n+ OTel Java agent\ntraces only (metrics exporter off)" as svc #lightblue
  component "Beyla / OBI\nmetrics only: HTTP RED, body sizes,\nprocess; eBPF filter only" as obi #lightgreen
}

component "OTel Collector\ntraces pipeline: otlp receiver, batch, otlp exporter\nmetrics pipeline: prometheus receiver (or otlp),\nprometheusremotewrite or otlphttp exporter" as col #lightyellow
component "vmagent\n(option: scrapes Beyla :9400)" as vma

node "Backends" {
  component "Trace backend\n(VictoriaTraces, Jaeger or Tempo;\nnot chosen in this task)" as tb
  node "VictoriaMetrics cluster" as vm {
    component "vminsert" as vi
    database "vmstorage" as vs
    component "vmselect" as vsel
  }
}

probes ..> obi : socket and HTTP events
svc -[#blue]-> col : OTLP traces
obi -[#green]-> col : Prometheus :9400 scrape or OTLP push
col -[#blue]-> tb : traces
col -[#green]-> vi : metrics, remote write or OTLP
obi ..> vma : option 2
vma ..> vi : option 2, remote write
vi --> vs
vs --> vsel

note bottom of col
  Option 1: one Collector carries both signals (vmagent not needed).
  Option 2: Collector for traces, vmagent for metrics (dotted).
  vmagent cannot carry traces.
  No exemplars link eBPF metrics to agent traces today (OBI: not started).
end note
@enduml
```

## 8. Extra option, not in scope: Beyla with its own Java agent

By default Beyla loads its own Java agent into the JVM (log line `injecting OpenTelemetry eBPF instrumentation for Java process`; distribution `opentelemetry-ebpf-instrumentation`) and exports JVM runtime metrics from it. The setting is `OTEL_EBPF_JAVAAGENT_ENABLED` (yaml `javaagent.enabled`). This mode makes eBPF no longer agent-free and duplicates the OTel agent's JVM metrics when both run. It is **not measured and not described further**; all comparisons in this task use Beyla as an eBPF filter only.

## 9. eBPF as a technology: roles in the industry and side effects

*Added 2026-10-16 (questions of task.md). Vendor and article claims are marked as such; the measured values are ours ([results.md](results.md)).*

### Answer first

| Question | Answer |
|---|---|
| What is eBPF used for besides application metrics? | **Six roles:** packet processing and load balancing, network monitoring below the process level, runtime security (detection and enforcement), service metrics for uninstrumented services, continuous profiling, ad-hoc tracing. Metrics for a service are only one of them, and not the most mature one. |
| What does it cost? | **Kernel time in the application's own threads** (+25 to +29 µs per request on Java, +46 to +60 on Go, measured), **kernel memory** for its maps (about 230 MB on Java, 300 MB on Go, of which 50 to 60 MB is Beyla's own), a privileged process, and a dependency on kernel version and verifier. |
| What do the vendors say about the overhead? | "No overhead" in the Beyla documentation; our measurement says +9 to +10% CPU on Java and +36% on Go for metrics alone. Datadog reports the opposite experience: hooks on hot paths slowed connection acceptance and needed redesign. |
| Does it change the architecture decision? | It confirms it: eBPF for breadth, kernel and network visibility and security, agent for depth. Using eBPF as the only metrics source costs CPU in the service and gives HTTP and process metrics only. |

### Roles

| Role | How it is used | Examples | Notes for this task |
|---|---|---|---|
| **Networking** | packet processing in the driver (XDP), load balancing, replacing kube-proxy and iptables | Cilium (CNI, kube-proxy replacement); Meta Katran and Cloudflare DDoS mitigation are the usual examples of XDP | not an observability signal; shows that the same kernel hooks serve data paths, not only monitoring |
| **Network monitoring below the process level** | flows between endpoints, DNS, failed TCP connections (resets, refusals, timeouts), drop reasons, from kernel hooks, independent of any process | Datadog Cloud Network Monitoring (kernel 4.4+ or backports; failed connections on by default since Agent 7.59; DNS not supported on CentOS/RHEL 7); Cilium Hubble (flows with latency and drop reason, L7 HTTP / gRPC, DNS); Dynatrace network tracing | the one thing an agent in the process cannot give: traffic between pods, hosts and zones, and connections that never reach the application |
| **Runtime security** | process execution, file and network access, syscalls; detection, and enforcement through LSM hooks or killing the process | **Datadog Workload Protection (CWS)**: eBPF programs plus a privileged `system-probe`, kernel 4.15+, drops up to 95% of captured events in the kernel before user space (Datadog's figure), eBPF-free mode for kernels without support; Tetragon (detection and enforcement, `SIGKILL` on policy violation); Falco (detection) | the use where eBPF has no replacement by an agent; it shares the kernel hooks and the privileges with the observability use |
| **Service metrics without code** | HTTP / gRPC / SQL request metrics, optionally spans, from kernel and uprobe events | **Datadog Universal Service Monitoring** (`universal.http.server` / `client` for uninstrumented services, needs unified service tags); Grafana Beyla / OBI (our case) | breadth and zero restart; no JVM, DB-pool or runtime metrics (section 7) |
| **Continuous profiling** | timer-driven perf event, stack walk in the kernel, symbolization in user space, whole system, no restart | OpenTelemetry eBPF profiler (donated by Elastic, now a Collector receiver, Profiles signal in alpha; "about 1% CPU" is the project's claim) | the profiling signal is the one where eBPF is the primary source, not a complement |
| **Ad-hoc tracing and debugging** | one-off probes to find a problem in a running system | bpftrace, bcc | not a monitoring signal |

Dynatrace uses eBPF only for process and service discovery and for network tracing, and keeps injection for application data (section 6).

### Side effects and limits

| Area | What is known | Evidence |
|---|---|---|
| **CPU in the hot path** | probes run in the kernel on the thread that does the I/O, so the cost lands in the application's threads as kernel time; uprobes cost more than kernel hooks; a hook on every syscall slowed connection accepts on Datadog's edge nodes | ours: +25 to +29 µs (Java, kernel time, per-thread run), +46 to +60 µs (Go), plus Beyla's own process 7 to 21 µs; Datadog blog |
| **Documented vs measured overhead** | Beyla documentation: "adds no memory, CPU, I/O or locking overhead to the application" (the project's claim) | ours: Java +9 to +10% CPU, p99 +0.05 ms; Go +36% CPU, p99 +1.2 ms, at 40% load |
| **Memory** | maps and buffers are kernel memory charged to the process; Datadog avoids maps that are not preallocated because their memory depends on the workload; maps and ring buffers are finite | ours: Beyla cgroup 228 to 233 MB (Java) and 300 to 307 MB (Go), of which 50 to 60 MB its own |
| **Data loss** | perf buffers drop and reorder events; `kretprobe` `maxactive` drops silently under load; LRU maps evict entries before they are full; a program rejected by the verifier means missing telemetry (Datadog's agent refuses to start without a minimum set) | Datadog blog |
| **Kernel and portability** | helpers and program types change between releases; compiler inlining renames or removes hook points; CO-RE needs BTF; fallback chains (CO-RE, runtime offsets, hard-coded offsets) | Beyla: kernel 5.8+ with BTF, 5.17+ for HTTP header propagation, Go 1.17+; Datadog: 4.15+ for Workload Protection, 4.4+ for network monitoring, degraded on RHEL 7 |
| **Privileges and attack surface** | loading needs root or `CAP_BPF` / `CAP_PERFMON` (Beyla lists `CAP_DAC_READ_SEARCH`, `CAP_SYS_PTRACE`, `CAP_PERFMON`, `CAP_BPF`, `CAP_CHECKPOINT_RESTORE`, `CAP_NET_RAW`); verifier bugs are a recurring CVE class (CVE-2023-2163, CVE-2024-41003); eBPF can be used to build rootkits (Datadog's `ebpfkit`); mitigations are auditing `bpf` calls, flagging risky helpers (`bpf_override_return`, `bpf_probe_write_user`), kernel lockdown | Datadog blog; Beyla documentation |
| **Interference between tools** | two eBPF tools on the same hook point can break each other: in 2022 Datadog's agent took a TC handle that Cilium used and its cleanup removed Cilium's filters, cutting pod connectivity | Datadog blog |
| **Visibility gaps** | async and reactive Java is "not recommended" for traces (stand-alone spans); .NET entry services may not trace; no error label for HTTP and an unmatched path becomes the route in our scrape; 32-bit compat syscalls, `io_uring`, `openat2` and interpreters are blind spots for security rules | Beyla documentation; ours; Datadog blog |
| **Operations** | attach takes seconds; verifier or attach failures show up as warnings, not as failures of the application; debugging in the kernel is harder than in user space | ours: attach 2.4 s, 3 warnings per run |

### What this means for our decision

1. **eBPF belongs in the platform as a security and network layer first, and as a metrics source second.** The security and network roles are where no agent can replace it; the metrics role is what we measured, and there it costs CPU in the service for HTTP and process metrics only.
2. **The side effects are mostly the same whatever the signal:** kernel time in the request threads, kernel memory, privileges, kernel dependency. A second eBPF tool on the same host (security, network monitoring) shares them and can conflict with it (hook points, memory); this should be checked in the target platform before adding Beyla.
3. **For a Java service the agent stays the primary source** for JVM, DB-pool and runtime metrics and for traces; eBPF adds only what the agent cannot see (process, HTTP body sizes, network below the process).

## 10. How the agent and eBPF time a request: where the clocks start and stop

**In short:** if the host is not overloaded, agent and eBPF give almost the same RED numbers (Java: eBPF mean −1.8% against the agent; Go: +16% to +22%, 0.06 ms, a gap we did not explain); the clocks diverge only when requests wait in a queue before the handler, which is the overload case.

*Technical background for the answer first. From vendor documentation and general knowledge of a servlet container (Tomcat); the probe points were not verified in our runs, and our load never queued (40%), so the difference below was not measured here.*

```plantuml
@startuml
skinparam shadowing false
skinparam defaultFontSize 11
participant "Client" as C
participant "Kernel\n(TCP, socket buffer)" as K #lightgreen
participant "Acceptor / poller\nthread" as P
queue "Worker thread pool\nqueue" as Q #pink
participant "Worker thread\n(servlet + handler)" as W #lightblue

C -> K : request sent
note over K #lightgreen
  **eBPF clock starts**
  kernel probes on the socket
  (tcp_recvmsg / tcp_sendmsg)
end note
K -> P : request bytes read
P -> Q : handed over
note over Q #pink
  **queue wait**
  all workers busy: milliseconds
  to seconds under overload
  seen by eBPF, **not** by the agent
end note
Q -> W : worker takes the request
note over W #lightblue
  **agent clock starts**
  (bytecode hook in the servlet /
  framework, Spring DispatcherServlet)
end note
W -> W : handler: business logic, DB calls
W -> K : response written
note over W #lightblue : **agent clock stops** (span ends)
note over K #lightgreen : **eBPF clock stops** (response written to the socket)
K -> C : response received
@enduml
```

*Figure 3. The same request seen by the two clocks. The agent's duration is the handler (service time); eBPF's is from the request on the socket to the response on the socket, so the pink queue is inside eBPF's number and outside the agent's.*

| | OTel Java agent | eBPF (Beyla / OBI) |
|---|---|---|
| Where it sits | inside the JVM: bytecode instrumentation of the servlet / framework (no code change) | outside the process: probes in the kernel on the socket calls (`tcp_recvmsg`, `tcp_sendmsg`) and, for some runtimes, uprobes into the process |
| Clock starts | when the worker thread enters the instrumented framework code | when the kernel hands the request to the application on the socket |
| Clock stops | when the handler returns | when the response is written to the socket |
| Measures | **service time** | **request time as the application's socket sees it**, including waiting in the application's queues |
| Waiting in the thread pool queue | not counted | counted |
| Network between client and server, client's own queue | not counted | not counted (eBPF is on the server host; "what the client sees" is an approximation) |
| Sees | handler internals: exceptions, DB calls, route template, business attributes | bytes, method, path, status; no code context |

**Why it matters.** With free workers the two are almost equal (the queue is empty): in our scrapes under 40% load the RED histogram was present in both and the difference was not tested. Under overload the pool queue grows: the agent's histogram stays at the service time (the handler is as fast as before) while eBPF's rises with the queue. In Grafana's Spring Boot demo the agent's metrics "don't show an increase in latency" while eBPF's did ([Grafana blog](https://grafana.com/blog/why-opentelemetry-instrumentation-needs-both-ebpf-and-sdks/); [Beyla docs](https://grafana.com/docs/beyla/latest/): "These wait times are never accounted for by library level instrumentation", "Queue times may be orders of magnitude higher than the actual service times"). An SLO on response time that is checked only with the agent's histogram can stay green during a saturation.

**What the difference was in our runs (40% load, no queueing).** Mean request duration from the shared histogram of the final scrape of each run (agent run S4 against eBPF run S7, same load, 3 repetitions; the request counts agree within 0.1%, so both saw the same requests):

| Service | Agent, mean | eBPF, mean | eBPF against agent | Per route / method |
|---|---|---|---|---|
| Java (PetClinic, 5 routes) | 0.335 ms (reps 2 and 3; rep 1 0.448, its agent run has 1% fewer requests and a slow start) | 0.329 ms | **−1.8%** (−3% to +2% in reps 2 and 3) | `/owners` −3%, `/owners/{ownerId}` −4%, `/`, `/owners/find`, `/vets.html` +1% to +2% |
| Go (product-catalog, 3 gRPC methods) | 0.345 ms | 0.403 / 0.421 / 0.401 ms | **+16% to +22%** (about +0.06 ms) | `GetProduct` +17%, `ListProducts` +17%, `SearchProducts` +14% to +19% |

Reading: with no queue the two clocks agree on Java (within the noise of two separate runs, ±4% per route). On Go eBPF reads 16 to 22% higher, a constant 0.06 ms on a 0.35 ms request. This is **not queue time** (the load is 40%, nothing waits), and we did not isolate the cause; candidates are the gap between the kernel seeing the request and the handler starting on a cheap gRPC call, and the eBPF probes themselves slowing the service (+34% CPU in its threads, section "What each setup costs"). The mean from histogram sums is exact; quantiles from these buckets are too coarse to compare (p50 2.5 ms and p99 4.95 ms in both Java scrapes). The queue-time effect (a gap that grows with overload) was not produced in our tests.

**Limits of the outside view.** The exact point where eBPF's clock starts depends on the probe and on the server architecture (a request that waits in the kernel socket buffer before the application reads it, or in a proxy before the host, is seen differently); kernel probes depend on kernel internals and can break on renames or inlining ([kernel-internals.org](https://kernel-internals.org/tracing/kprobes-tracepoints/)); and it cannot say why a request was slow (no exceptions, no DB span in Java). The two numbers are complementary: **agent = how long the code took, eBPF = how long the caller waited**; the gap between them is the queue.

## Sources

- [Why OpenTelemetry instrumentation needs both eBPF and SDKs](https://grafana.com/blog/why-opentelemetry-instrumentation-needs-both-ebpf-and-sdks/) (Grafana)
- [OpenTelemetry eBPF Instrumentation Marks the First Release](https://opentelemetry.io/blog/2025/obi-announcing-first-release/)
- [Beyla exported metrics](https://grafana.com/docs/beyla/latest/metrics/); [Beyla histograms](https://grafana.com/docs/beyla/latest/configure/metrics-histograms/); [Beyla cardinality thread](https://community.grafana.com/t/understanding-beyla-cardinality/137203)
- [Grafana Beyla OSS](https://grafana.com/oss/beyla-ebpf/); [OBI 1.0 roadmap guide](https://dev.to/x4nent/opentelemetry-ebpf-instrumentation-obi-the-complete-guide-kubecon-eu-2026-beta-launch-5e2o)
- [eBPF vs traditional APM agents](https://www.groundcover.com/guides/ebpf-vs-traditional-apm-agents); [eBPF auto instrumentation](https://www.groundcover.com/guides/ebpf-auto-instrumentation-explained); [Odigos: what is eBPF](https://odigos.io/blog/what-is-ebpf); [Pixie alternatives](https://betterstack.com/community/comparisons/pixie-alternatives/)

- OBI coexistence: [Epic: OTel API/SDK Integration #1140](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/issues/1140); [OBI 2026 goals](https://opentelemetry.io/blog/2026/obi-goals/); [Beyla + OTel without duplicates](https://oneuptime.com/blog/post/2026-08-30-how-to-combine-beyla-with-opentelemetry-sdk-instrumentation-without-duplicate-spans-or-metrics/view) (third party)
- Datadog: [Universal Service Monitoring](https://docs.datadoghq.com/universal_service_monitoring/); [USM metrics vs APM metrics](https://docs.datadoghq.com/universal_service_monitoring/guide/using_usm_metrics/); [APM vs USM](https://www.nobs.tech/blog/datadog-apm-vs-usm) (third party)
- Datadog and OTel: [OpenTelemetry at Datadog](https://opensource.datadoghq.com/projects/opentelemetry/); [Setting up USM](https://docs.datadoghq.com/universal_service_monitoring/setup/); [OBI exported metrics](https://opentelemetry.io/docs/zero-code/obi/metrics/); [OBI releases](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/releases); [Beyla releases](https://github.com/grafana/beyla/releases); [Beyla docs](https://grafana.com/docs/beyla/latest/)
- Dynatrace: [eBPF Service Discovery](https://community.dynatrace.com/t5/Dynatrace-tips/eBPF-Service-Discovery/m-p/256019); [NetTracer](https://github.com/dynatrace-oss/nettracer-bpf); [OneAgent with OpenTelemetry data](https://docs.dynatrace.com/docs/ingest-from/dynatrace-oneagent/oneagent-and-opentelemetry/oneagent-otel); [Usage of eBPF within Dynatrace](https://community.dynatrace.com/t5/Open-Q-A/Usage-of-eBPF-within-Dynatrace/m-p/284855)

- Section 9: [Hardening eBPF for runtime security: lessons from Datadog Workload Protection](https://www.datadoghq.com/blog/engineering/ebpf-workload-protection-lessons/); [Datadog Cloud Network Monitoring setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/); [Datadog Workload Protection on Linux (eBPF)](https://docs.datadoghq.com/security/workload_protection/setup/linux_ebpf/); [Datadog: threat detection without eBPF](https://docs.datadoghq.com/security/cloud_security_management/guide/ebpf-free-agent/); [Datadog Universal Service Monitoring](https://docs.datadoghq.com/universal_service_monitoring/); [Grafana Beyla documentation](https://grafana.com/docs/beyla/latest/); [ebpf.io: what is eBPF](https://ebpf.io/what-is-ebpf/); [Cilium](https://cilium.io/get-started/) and [Cilium runtime security (Tetragon)](https://cilium.io/use-cases/runtime-security/); [Oligo: eBPF security challenges](https://www.oligo.security/academy/ebpf-security-top-5-use-cases-challenges-and-best-practices); [OpenTelemetry: Elastic contributes its profiling agent](https://opentelemetry.io/blog/2024/elastic-contributes-continuous-profiling-agent/); [OpenTelemetry Profiles enters public alpha](https://opentelemetry.io/blog/2026/profiles-alpha/).

Overhead figures and release numbers come from vendor or blog sources and are not verified.
