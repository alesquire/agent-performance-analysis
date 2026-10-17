# eBPF for metrics: how the industry positions it, and what it costs next to the agent

Can eBPF (Grafana Beyla, OpenTelemetry eBPF Instrumentation = OBI) capture metrics for a Java service, and where does it sit next to the OTel Java agent and Micrometer? Sections 1-6 are desk research (sources at the end), section 7 uses the measurements of this task (versions: OTel Java agent 2.31.1, Beyla 3.36.0, Micrometer 1.17.0; costs in `results.md` §2, §3, contract details in `contracts.md`).

## Answer first

**eBPF is positioned as a zero-code baseline for RED metrics and service graphs on every workload, not as a replacement for an in-process agent or SDK.** For metrics it is what eBPF does best: it sees the wire (requests, errors, latency), not business meaning.

In this task eBPF means Beyla / OBI as an eBPF filter only: it does not load anything into the service, so it has no JVM metrics. Next to the OTel Java agent the two overlap on a single metric, the HTTP request-duration histogram (measured scrapes, see section 7):

![Euler diagrams agent vs OBI](images/overlap-euler.png)

*Figure 1. What the OTel Java agent, Beyla (eBPF only) and both capture, by logical metric (circle area proportional to the number of metric names; details in section 7).*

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

### The same for the Go service

For the Go service of tasks 04 / 06 (gRPC + SQL) both sources export metrics too. Of the 19 logical metrics only the RPC server latency histogram is the same (under two names: the agent's `rpc_server_duration_milliseconds`, eBPF's `rpc_server_call_duration_seconds`); the agent adds the Go runtime (`go_*`) and RPC size metrics, eBPF adds the SQL call duration (`db_client_operation_duration`) and the process metrics. Traces: both produce 2.00 spans per request (gRPC server + SQL), so on Go eBPF traces are usable. Measured cost: [results.md §3](results.md).

![Euler diagram, Go](images/overlap-euler-go.png)

*Logical metrics of the agent and of eBPF for the Go service (circle area proportional to the number of metric names).*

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
