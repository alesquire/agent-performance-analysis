# Task 09 — setup: metrics capturing with VictoriaMetrics

*2026-10-14. What is measured: what metrics the Java app exposes (Micrometer, OTel agent), how big they are, and what
capturing them costs the app. Tests: [tests.md](tests.md). Status: set-up built and smoke-tested; no measurement yet.*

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
| `OBI=1` | Grafana Beyla v3.36.0 (eBPF filter only, metrics: `application`, `application_process`) attached to the app on vCPU 14; Prometheus endpoint `:9400`, scraped like the others. **The recorded `obi` runs used the default Beyla, which also injects a Java agent (out of scope); their cost data is not used in results.md. Pure eBPF needs `OTEL_EBPF_JAVAAGENT_ENABLED=false` and a rerun.** |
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
| Beyla | v3.36.0 copied from the task 06 distro (`/opt/perf/beyla`), no network change. Scope: eBPF filter only, no injected Java agent (task.md); the default Beyla injects one, see [ebpf-positioning.md §8](ebpf-positioning.md) |
| Smoke | `base`, `obi`, `obi+otelm`: 0 failed requests |
| Campaign | `scripts/campaign09.sh`: contract extras (errors), 40 / 60 / 20% levels, `legacy` and `tr` at 60%, third repetition at 40%; 240 + 360 s per run; no failed run; raw data in [`raw/`](raw), campaign log [`raw/campaign.log`](raw/campaign.log) |
| Cost split | `scripts/parts09.sh`: 8 variants at 40% with per-thread CPU (120 + 240 s) |
| Storage on / off | `mm+otelm` vs `mm+otelm-full`, 2 repetitions: [results.md §2](results.md) |
| Not covered | native image mode, Go, OTLP push straight into VictoriaMetrics, newer OBI (v0.14) |
