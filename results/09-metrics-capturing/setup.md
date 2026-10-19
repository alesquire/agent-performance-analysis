---
title: "Task 09 setup: environment of the measurements"
role: "the benchmark environment of task 09: host, WSL distros, CPU pinning, versions of the tools, the harness scripts and how the units are started"
task: 09-metrics-capturing
covers: [host, distros, pinning, tool versions, harness, scripts]
keywords: [environment, WSL, pinning, versions, harness]
related: [tests.md, results.md]
---

# Task 09 — setup: metrics capturing with VictoriaMetrics

*2026-10-14. What is measured: what metrics the Java app exposes (Micrometer, OTel agent), how big they are, and what
capturing them costs the app. Tests: [tests.md](tests.md). Status: set-up built and smoke-tested; no measurement yet.*

## Contents

- [1. Architecture](#1-architecture)
- [2. Variant switches (`run-one09.sh`)](#2-variant-switches-run-one09sh)
- [3. What a run writes](#3-what-a-run-writes)
- [4. Smoke test (2026-10-13 23:25, `smoke-all`)](#4-smoke-test-2026-10-13-2325-smoke-all)
- [5. Beyla / OBI in the metrics-capturing domain (measured with Beyla v3.36.0)](#5-beyla--obi-in-the-metrics-capturing-domain-measured-with-beyla-v3360)
- [6. Campaign and what was checked (2026-10-14)](#6-campaign-and-what-was-checked-2026-10-14)
- [7. Go campaign: traces + metrics (2026-10-15)](#7-go-campaign-traces--metrics-2026-10-15)

## 1. Architecture

Metrics are **pulled**: the app exposes a Prometheus endpoint, `vmagent` scrapes it every 30 s and remote-writes it.
Storage is switched off the same way as for traces: the remote-write target is a stub that answers 204
(`STORE=null`, "/dev/null"); `STORE=full` sends to the real VictoriaMetrics cluster. Traces keep going to the `nop`
collector as in tasks 01–08.

```plantuml
@startuml
skinparam componentStyle rectangle
node "WSL2 VM Ubuntu-24.04 (16 vCPUs)" {
  node "unit bench-app (vCPUs 0–3, 1 GB heap)" {
    component "PetClinic 4.0.0\n+ Micrometer Prometheus registry\n/actuator/prometheus :8080" as app
    component "OTel javaagent 2.31.1\nPrometheus exporter :9464" as agent
  }
  component "otelcol nop\n:4318 (traces)\nvCPUs 4–5" as col
  component "k6\nvCPUs 6–11" as k6
  node "metrics stack (vCPUs 12–15)" {
    component "vmagent :8429\nscrape 30 s" as vma
    component "null stub :8490\n(STORE=null)" as nul
    component "vminsert :8480" as vi
    component "vmstorage :8400" as vs
    component "vmselect :8481" as vsel
  }
  component "sampler 1 Hz\nvCPUs 12–15" as smp
}
k6 --> app : HTTP load
agent ..> col : OTLP traces (TR=1)
vma --> app : scrape (MM=1)
vma --> agent : scrape (OTEL=1)
vma --> nul : remote write\nSTORE=null
vma --> vi : remote write\nSTORE=full
vi --> vs
vsel --> vs : tsdb status
smp ..> app : cgroup CPU / memory
@enduml
```

| Item | Value |
|---|---|
| VM | `Ubuntu-24.04` (Java distro), host tuning as in tasks 01 / 03; NAT network for measurements (mirrored only to download) |
| App | Spring PetClinic 4.0.0, three builds ([tests.md §3](tests.md#3-the-sample-app-three-builds)): **clean** (Actuator / Micrometer removed; to be built), **legacy** (`/opt/perf/app`, as tasks 01–08), **Micrometer** (`/opt/perf/app09` = legacy + `micrometer-registry-prometheus`) |
| Agent | OTel javaagent 2.31.1 (`otel.metrics.exporter=prometheus`, `127.0.0.1:9464`); traces via OTLP/HTTP to the nop collector |
| VM stack | VictoriaMetrics cluster v1.154.0 (`vminsert`, `vmstorage`, `vmselect`) + `vmagent`, single node, `/opt/perf/vm`, retention 1 d |
| Placement | app 0–3, collector 4–5, k6 6–11, vmagent / VM / stub / sampler 12–15 (nothing of the stack shares the app vCPUs) |
| Scrape | 30 s, `static_configs`, one job per target (`micrometer`, `otel`) |

## 2. Variant switches (`run-one09.sh`)

| Switch | Meaning |
|---|---|
| `APP=clean\|legacy\|mm` | app build: **clean** = actuator and Micrometer removed (`/opt/perf/app09c`, 85 jars), **legacy** = the app of tasks 01–08 (`/opt/perf/app`, 93 jars), **mm** = legacy + `micrometer-registry-prometheus` (`/opt/perf/app09`, 100 jars). Default: `mm` if `MM=1`, else `legacy` |
| `MM=1` | scrape `/actuator/prometheus` (needs `APP=mm`) |
| `OBI=1` | Grafana Beyla v3.36.0 (eBPF filter only, metrics: `application`, `application_process`) attached to the app on vCPU 14; Prometheus endpoint `:9400`, scraped like the others. Switches of the 2026-10-15 campaign: `COLL=vmagent|otelcol|otelcol-scrape`, Beyla without a Java agent (`OTEL_EBPF_JAVAAGENT_ENABLED=false`), `scripts/run-one09b.sh`; results in [results.md §2](results.md). |
| `K6SCRIPT` | load script; `petclinic-errors.js` adds 20% error requests (`/oups` 500, unknown owner 500, unknown path 404) |
| `DIAG=1` | per-thread-name CPU of the app (`threads09.csv`), for the cost split |
| `OTEL=1` | load the agent with the Prometheus metrics exporter, scrape `:9464` |
| `MM=1 OTEL=1` | + `otel.instrumentation.micrometer.enabled=true`: the agent **bridges** Micrometer meters |
| `TR=1` | agent traces to the nop collector (agent loaded if `OTEL` or `TR`) |
| `STORE=null\|full` | remote-write target: stub (204) or VM cluster; ignored if nothing is scraped |

The collector runs in every variant (same background). The baseline has no agent, no scrape target, no vmagent.

## 3. What a run writes

| File | Content |
|---|---|
| `samples.csv` | 1 Hz sampler: app cgroup CPU (user / sys), memory, RSS, threads, context switches, host jiffies |
| `k6-summary.json` | throughput, failures, latency per 1-min window |
| `scrape-micrometer.txt`, `scrape-otel.txt` | one full scrape after the load = the **contract** |
| `vmagent-metrics.txt` | scrape sizes, samples per scrape, remote-write bytes / requests / errors |
| `tsdb-status.json`, `vmstorage-metrics.txt` | series count and top metrics (`STORE=full`); `null-stats.json` for the stub |
| `stack-cpu-usec.txt` | CPU of vmagent / VM units / stub / collector |
| `gc.log`, `heap_info.txt`, `smaps_rollup.txt`, `run.json` | GC, heap, memory map, run facts |

## 4. Smoke test (2026-10-13 23:25, `smoke-all`)

All three sources on, `STORE=full`, 300 req/s, 40 s warmup + 100 s measure.

| Check | Result |
|---|---|
| Load | 39,300 requests, 0 failures, 0 dropped |
| Scrapes | 8 × HTTP 200 |
| Remote write | 16 requests, 0 errors, 63 KB sent |
| Series in VM | 528 |
| Scrape after load | Micrometer: 144 samples, 84 metric names, 20 KB; OTel: 370 samples, 119 names, 94 KB |
| Overlap | 66 names are in both: with the bridge on, the agent re-exports the Micrometer meters (duplicated contract) |
| Stack CPU (140 s) | vmagent 0.15 s, vminsert 0.23 s, vmstorage 0.23 s, vmselect 0.09 s |

**Takeaway: the pipeline works end to end; stack cost is small at this size.** Smoke results are in WSL
(`/opt/perf/runs09/smoke-all`), not yet copied to `raw/`.

## 5. Beyla / OBI in the metrics-capturing domain (measured with Beyla v3.36.0)

Beyla (Grafana) and its OpenTelemetry donation OBI are **eBPF auto-instrumentation**: a privileged process on the same host attaches probes to the kernel's sockets and syscalls and derives metrics from the traffic of a chosen process. The app is not touched or restarted. Research: [ebpf-positioning.md](ebpf-positioning.md).

```plantuml
@startuml
title Where Beyla / OBI sits in the metrics-capturing domain
skinparam componentStyle rectangle
skinparam defaultFontSize 12

node "WSL2 VM (Linux kernel 6.6)" {
  node "PetClinic JVM (vCPUs 0-3)" as jvm {
    component "app code\n(no Micrometer in the clean build)" as app
    component "OTel javaagent\nin-process: JVM, HTTP, DB pool" as agent
    component "Micrometer + Prometheus registry\nin-process: JVM, HTTP, Hikari, Tomcat" as mm
  }

  node "Linux kernel" as kern {
    component "sockets / syscalls\nTCP, HTTP, SQL on the wire" as sock
    component "eBPF probes\n(kprobes, uprobes, socket filter)" as probes
  }

  component "Beyla / OBI\nprivileged process, no restart\nselects the app by port or executable" as beyla
}

component "vmagent\n(scrape 30 s)" as vma
database "VictoriaMetrics\nvminsert -> vmstorage <- vmselect" as vm
component "null stub\n(204)" as nul

app -down-> sock : requests, DB calls
sock -right-> probes : events
probes -right-> beyla : RED, process,\nnetwork flows

agent -down-> vma : :9464 /metrics
mm -down-> vma : :8080 /actuator/prometheus
beyla -down-> vma : Prometheus endpoint\n(or OTLP push)

vma --> vm : remote write\nSTORE=full
vma --> nul : remote write\nSTORE=null

note bottom of beyla
  sees: http.server / client duration, rpc, db.client.operation.duration,
  process.*, network bytes - any language, no code
  no JVM runtime metrics (eBPF filter only); no internal spans, custom metrics
  captures only: it does not scrape or ship, a scraper (vmagent) is still needed
  unless the backend takes OTLP directly
end note
@enduml
```

| | In-process (agent, Micrometer) | eBPF (Beyla / OBI) |
|---|---|---|
| Sits | inside the JVM | in the kernel, outside the process |
| Sees | JVM, framework, pool, custom meters | requests, DB calls, bytes on the wire; process and network metrics |
| Misses | queue time before the app sees the request | JVM runtime metrics, internal spans, business metrics |
| Contract | agent: semconv, narrow; Micrometer: own | semconv names (`http.server.request.duration`, `db.client.operation.duration`, `process.*`) |
| Output | pull endpoint (here :9464, :8080) | Prometheus endpoint or OTLP push |
| Role in the stack | source | **source only**: vmagent still scrapes it, unless the backend accepts OTLP |

**Takeaway: Beyla replaces nothing in the JVM and nothing in the pipeline; it is a third, code-free source that adds process metrics and body sizes and overlaps the agent only on the HTTP histogram; JVM metrics stay with the agent.** Planned use: a third source in the contract comparison and one more cost variant (`obi`); see [tests.md](tests.md).

## 6. Campaign and what was checked (2026-10-14)

| Item | State |
|---|---|
| Clean app | built offline; only `micrometer-commons` and `micrometer-observation` remain (Spring Framework needs them) |
| Beyla | v3.36.0 copied from the task 06 distro (`/opt/perf/beyla`), no network change. eBPF filter only, no Java agent (task.md); the optional agent mode is noted in [ebpf-positioning.md §8](ebpf-positioning.md) |
| Smoke | `base`, `obi`, `obi+otelm`: 0 failed requests |
| Campaign | `scripts/campaign09.sh`: contract extras (errors), 40 / 60 / 20% levels, `legacy` and `tr` at 60%, third repetition at 40%; 240 + 360 s per run; no failed run; raw data in [`raw/`](raw), campaign log [`raw/campaign.log`](raw/campaign.log) |
| Cost split | `scripts/parts09.sh`: 8 variants at 40% with per-thread CPU (120 + 240 s) |
| Storage on / off | `mm+otelm` vs `mm+otelm-full`, 2 repetitions: [results.md §2.8](results.md) |
| Not covered | native image mode, OTLP push straight into VictoriaMetrics, newer OBI (v0.14) |

## 7. Go campaign: traces + metrics (2026-10-15)

Environment: WSL distro `Ubuntu-24.04-ebpf` (the Go benchmark of tasks 04 / 06: `pc-baseline` and the `otelc` build `pc-agent` of the product-catalog service, PostgreSQL 18, k6 gRPC load, Beyla v3.36.0, `otelcol` 0.162.0 contrib); VMAgent v1.154.0 copied from the Java distro. Harness: `scripts/go/` (`run-one09go.sh`, `run-matrix09go.sh`, `campaign-go09.sh`) on top of task 06's `bench.env`, with `stack-sampler09.py` for the CPU and memory of Beyla, the Collector and VMAgent. Pinning as in task 06: service vCPUs 0–3, PostgreSQL 4–5, Collector 6, k6 7–13, Beyla 14, VMAgent / stub / samplers 15.

```plantuml
@startuml
title Go campaign: sources and the two paths to the store
skinparam componentStyle rectangle
skinparam defaultFontSize 12
left to right direction

node "Linux host (WSL2), vCPUs pinned" {
  component "Go service (product-catalog)\ngRPC + PostgreSQL" as svc
  component "agent (otelc, in the service)\ntraces + metrics" as agent #lightblue
  component "Beyla (eBPF, own process)\nprobes in the kernel\ntraces + metrics" as ebpf #lightgreen
}
component "OTel Collector\ntraces: OTLP in, nop sink\n(path A: metrics OTLP in, remote write out)" as col #lightyellow
component "VMAgent\n(path B: scrapes metrics,\nremote write out)" as vma
database "remote-write stub\n(stands for VictoriaMetrics)" as st

svc *-- agent
ebpf ..> svc : observes
agent -> col : traces (OTLP)\nA: + metrics (OTLP)
ebpf -> col : traces (OTLP)\nA: + metrics (OTLP)
agent ..> vma : B: Prometheus :9464
ebpf ..> vma : B: Prometheus :9400
col --> st : A: metrics, remote write
vma --> st : B: remote write

note bottom of ebpf
  agent: traces + metrics (a-*)
  eBPF: traces + metrics (e-*)
  hybrid (h-*): agent traces, eBPF metrics only
  A (-c): one Collector for both signals
  B (-v): Collector for traces, VMAgent for metrics
end note
@enduml
```

| Item | Value |
|---|---|
| Variants | `base`, `a-t`, `e-t` (traces only), `a-c`, `a-v`, `e-c`, `e-v`, `h-c`, `h-v` (traces + metrics; `c` = one Collector, `v` = Collector + VMAgent) |
| Load | 20 / 30 / 40% of 39,000 req/s (7,800 / 11,700 / 15,600), 120 s warmup + 240 s measure, 60 s latency windows, fresh PostgreSQL / Collector / service per run |
| Agent environment | traces OTLP/HTTP to the Collector; metrics: `OTEL_METRICS_EXPORTER=otlp` every 30 s (path c) or `prometheus` on :9464 (path v); hybrid: metrics `none` |
| Beyla | config generated per run in `run-one09go.sh`: traces (gRPC + SQL, `parentbased_always_on`, SQL text attribute as in task 06 stage C) for the `e` variants, metrics (`application`, `application_process`) over OTLP every 30 s (path c) or Prometheus :9400 (path v), internal metrics on :9099 |
| Smoke | 9 variants, 60 + 60 s, 0 failed requests; 2.00 spans per request for agent and Beyla alike |
| Analysis | `scripts/analyze_go09.py` (same analysis-period rule as for Java, 240 s), `build_doc09.py` (results.md §2, §3), `overlap_go09.py`, `overlap_attrs09.py` |
