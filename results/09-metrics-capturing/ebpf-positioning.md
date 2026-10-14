# Task 09 — eBPF for metrics: how the industry positions it

*2026-10-14. Desk research (sources at the end), no measurements. Question: can eBPF (Grafana Beyla, OpenTelemetry eBPF Instrumentation = OBI) capture metrics for Java, and where does it sit next to the agent and Micrometer?*

## Answer first

> **Correction 2026-10-14 (read first).** Newer OBI releases do export **HotSpot JVM runtime metrics**: `jvm.memory.used`, `jvm.memory.committed`, `jvm.memory.limit`, `jvm.memory.used_after_last_gc` with the semconv attributes `jvm.memory.type` / `jvm.memory.pool.name` (OBI exported-metrics page), and since v0.13.0 also JVM class, thread and CPU metrics (names not listed in the docs). My first version said eBPF has no `jvm.*` metrics; that came from an older Grafana article and is wrong for OBI v0.13+. Also, for Java the OBI release notes mention **injecting a Java agent** (e.g. "report incompatible preloaded agents", "limit Java TLS buffer allocation"), so for Java it is not purely out-of-process (inference from the titles, not verified).

*Update 2026-10-14: §6 tests the "industry recommends both" claim against Grafana, OpenTelemetry, Datadog and Dynatrace. It holds for Grafana and OpenTelemetry, partly for Datadog, not for Dynatrace.*

**eBPF is positioned as a zero-code baseline for RED metrics and service graphs on every workload, not as a replacement for an in-process agent or SDK.** Your supposition holds for metrics: it is the signal eBPF does best. It sees the wire (requests, errors, latency, DB calls, bytes), not business meaning, and only a subset of the JVM (memory, since v0.13 class / thread / CPU; GC durations and buffer pools are not documented).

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
| JVM runtime metrics | **partial** (OBI: 4 memory metrics, class / thread / CPU since v0.13; GC duration, buffers not documented) | yes (agent: memory, GC, threads, classes, CPU) |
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
| Java survey (now) | Keep agent vs Micrometer; **add OBI / Beyla for Java as a third source** in the contract comparison: it is a metrics-only, zero-code option and fills the agent's `db.client.operation.duration` / `process.*` gaps. JVM coverage is partial (memory, class, thread, CPU); the comparison should show exactly which |
| Hypothesis to test | The best combination is eBPF (RED, DB, network, JVM memory) + agent / Micrometer for the rest of the JVM (GC, buffers), traces and custom metrics — the "hybrid" the industry recommends — and then the agent's HTTP metrics become redundant |
| Cost | measure OBI like the agent: base vs OBI at 20 / 40 / 60% |
| eBPF vs vmagent (task.md, 2026-10-14) | Beyla / OBI expose a Prometheus endpoint or push OTLP; they **capture, they do not scrape or ship**. With the pull model a scraper is still needed. With OTLP push, VictoriaMetrics can take OTLP directly (general knowledge, to verify), so vmagent is not essential there. This is a test for the later step |
| Go | the comparison library vs eBPF is where eBPF also gives traces; unchanged |

## 6. Vendor evidence: do they recommend agent + eBPF together? (task item 2, 2026-10-14)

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

## 7. Architectures: where eBPF and the agent sit (pictures)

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

Overhead figures and release numbers come from vendor or blog sources and are not verified.
