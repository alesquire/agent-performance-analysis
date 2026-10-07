# Test environment setup: compile-time agent vs eBPF (Grafana Beyla), Go

Task: [plan/06-golang-ebpf/task.md](../../plan/06-golang-ebpf/task.md). Status: [plan/06-golang-ebpf/status.md](../../plan/06-golang-ebpf/status.md).
Earlier study of the same service: [04-golang](../04-golang/setup.md) (baseline vs native vs compile-time agent; native ≈ agent).

Task 04 measured two ways of tracing a Go service from **inside** the executable: OpenTelemetry in the source (native) and the compile-time agent `otelc`. This task adds the way that needs no change to the executable at all: **eBPF**. Grafana Beyla attaches probes to the running process from outside, through the Linux kernel, and writes the traces itself.

| Variant | Executable | Tracing | Measured |
|---|---|---|---|
| `baseline` | `pc-baseline` (task 04, branch `perf-baseline`) | none | repeat of task 04, 60% load only (user decision) |
| `agent` | `pc-agent` (task 04: `pc-baseline`'s source built by `otelc` v1.1.0) | in the process, SDK + OTLP export | repeat of task 04, 60% load only |
| `transparent` | **`pc-baseline`, unchanged** | Beyla attached with the same probes as `ebpf`, **sampler `always_off`**: events captured and processed, nothing exported | full scale |
| `ebpf` | **`pc-baseline`, unchanged** | Beyla attached, traces exported over OTLP to the same collector as the agent | full scale |

The service, database, load and host are those of task 04 (§1, §5–§7); only the instrumentation and the measurement of Beyla's own process are new. **Native is not repeated** (task 04: native ≈ agent).

## 0. Architecture

### 0.1 How tracing gets into each variant

```plantuml
@startuml
skinparam defaultFontName Segoe UI
skinparam defaultFontSize 12
skinparam shadowing false
skinparam ArrowColor #52514e
skinparam ArrowFontSize 11
skinparam ComponentBorderColor #52514e
skinparam PackageBorderColor #52514e
skinparam ArtifactBorderColor #52514e
skinparam ComponentBackgroundColor #ffffff
skinparam ArtifactBackgroundColor #ffffff

package "branch perf-baseline (task 04, no OpenTelemetry)" as src #f7f6f3 {
  component "main.go\ngRPC server · database/sql + lib/pq" as main
}
package "otelc v1.1.0 (go build -toolexec)" as otelc #eef5fc {
  component "hooks + OTel Go SDK v1.45.0\ncompiled into the binary" as hooks
}
artifact "pc-baseline\n(19.6 MB)" as bb
artifact "pc-agent\n(29.0 MB)" as ba
main --> bb : go build
main --> ba : otelc go build
hooks --> ba

package "Linux kernel (WSL2 6.6, BTF)" as kernel #fdf3e7 {
  component "uprobes on Go functions of pc-baseline\n(gRPC server, http2, net.FD read/write,\ndatabase/sql queryDC, runtime goroutines)" as up
  component "eBPF programs (OBI)\n→ ring buffer / maps" as prog
}
package "Grafana Beyla v3.36.0 (own process, vCPU 14)" as beyla #eef5fc {
  component "discovery: exe *pc-baseline, port 3550\nattach probes, read events" as disc
  component "spans → sampler → OTLP exporter\ntransparent: sampler always_off\nebpf: parentbased_always_on" as pipe
}
bb ..> up : probed at runtime\n(binary unchanged)
up --> prog
prog --> disc : events
disc --> pipe
@enduml
```

### 0.2 Test environment

```plantuml
@startuml
skinparam defaultFontName Segoe UI
skinparam defaultFontSize 12
skinparam shadowing false
skinparam ArrowColor #52514e
skinparam ArrowFontSize 11
skinparam NodeBorderColor #52514e
skinparam RectangleBorderColor #52514e
skinparam ComponentBorderColor #52514e
skinparam ComponentBackgroundColor #ffffff

node "Windows 11 host · Ryzen 9 9950X (16 cores / 32 threads) · High performance power plan" as host {
  rectangle "host-sampler.ps1\nCPU clock, utility (1 Hz)" as hs
  node "WSL2 VM Ubuntu-24.04-ebpf · 16 vCPUs (vmmemWSL pinned to one thread per core) · 16 GB · NAT" as vm {
    component "k6 v2.3.0\ngRPC client, open model\nvCPU 7-13" as k6
    component "product-catalog\npc-baseline | pc-agent\nvCPU 0-3 (GOMAXPROCS 4)\n(+ eBPF programs running in its threads)" as app
    component "PostgreSQL 18.6\nvCPU 4-5" as pg
    component "otelcol 0.162.0\nOTLP in → nop\nvCPU 6" as col
    component "Grafana Beyla v3.36.0\n(transparent / ebpf)\nvCPU 14" as beyla
    component "sampler.py (1 Hz)\napp, Beyla, PG, k6, collector\nvCPU 15" as smp
  }
}
k6 --> app : gRPC (HTTP/2)\nGetProduct 60% · ListProducts 30% · SearchProducts 10%
app --> pg : database/sql (pool of 64)
app --> col : OTLP (agent)
beyla ..> app : uprobes
beyla --> col : OTLP (ebpf)
smp ..> app
smp ..> beyla
@enduml
```

## 1. The service and the baseline

Exactly task 04's ([04 setup.md §1](../04-golang/setup.md#1-the-service-and-the-baseline)): `product-catalog` from the OpenTelemetry demo, a Go gRPC server with three read-only methods (`ListProducts`, `GetProduct`, `SearchProducts`), one SQL query each against PostgreSQL (`catalog.products`, 10 rows). Branch `perf-baseline` (`211b0fb`): OpenTelemetry, flagd and OpAMP removed, a fixed pool of 64 DB connections, logs as JSON to stdout (`/dev/null` in the benchmark).

The `transparent` and `ebpf` variants run **the same `pc-baseline` binary** with the same environment as `baseline`: the eBPF instrumentation needs no rebuild, no restart and no configuration of the service.

## 2. Instrumentation

### 2.1 The compile-time agent (repeat of task 04)

`otelc` v1.1.0 builds `pc-baseline`'s source with hooks on `grpc.NewServer`, `database/sql`, `log/slog` and the Go runtime, and the OTel Go SDK v1.45.0 inside the binary; traces go over OTLP http/protobuf to the local collector (batch 1 s / 512). Unchanged from task 04 ([04 setup.md §2.1](../04-golang/setup.md#21-the-compile-time-agent-otelc-v110)).

### 2.2 eBPF: Grafana Beyla v3.36.0

**What it is.** Beyla (Grafana Labs) is a standalone Go program built on OpenTelemetry eBPF Instrumentation (OBI). It finds the service's process, loads eBPF programs into the kernel and attaches them as **uprobes** to functions of the service's binary (for Go: functions of `net/http`, `google.golang.org/grpc`, `golang.org/x/net/http2`, `database/sql`, `net` and the Go runtime, located through the binary's symbols). When the service runs such a function, the CPU traps into the kernel, the eBPF program records what it needs (timestamps, method, query text, goroutine ids) in BPF maps and a ring buffer, and returns. Beyla's own process reads the ring buffer, builds spans, links them by goroutine ancestry, samples and exports them.

**Deployment** (latest stable release, user decision):
- the release binary `beyla-linux-amd64-v3.36.0` (131 MB), installed by [`00-install-toolchain.sh`](scripts/00-install-toolchain.sh) into `/opt/perf/beyla/`;
- a root systemd unit `bench-beyla` on **vCPU 14** with its own cgroup, so its CPU and memory are measured like the app's (user decision); started by [`run-one.sh`](scripts/run-one.sh) after the app is up, and the load starts only once Beyla reports "instrumenting process" (~2.4 s) plus 5 s;
- bpffs (`/sys/fs/bpf`) is mounted by the harness (WSL doesn't mount it; without it Beyla warns and uses process-internal maps).

**Configuration** ([`scripts/beyla/beyla.yaml.tmpl`](scripts/beyla/beyla.yaml.tmpl), rendered per mode by [`beyla-config.sh`](scripts/beyla-config.sh); environment by [`beyla-env.sh`](scripts/beyla-env.sh)):

```yaml
discovery:
  instrument:
    - exe_path: "*/pc-baseline"
      open_ports: 3550
      name: product-catalog
otel_traces_export:
  endpoint: http://127.0.0.1:4318
  protocol: http/protobuf
  instrumentations: ["grpc", "sql"]        # what the agent traces in this service
  sampler:
    name: "parentbased_always_on"           # ebpf (Beyla's default = the agent's)
                                            # transparent: "always_off"
attributes:
  select:
    traces:
      include: ["db.query.text"]            # stage B/C: the SQL text is opt-in in Beyla
internal_metrics:                            # Beyla's own counters, for the measurement
  exporter: prometheus
  prometheus: { port: 9099, path: /internal/metrics }
```
plus, as `OTEL_RESOURCE_ATTRIBUTES` in the unit's environment file (stage C, §3.3), the static process and OS attributes that the agent's SDK detects inside the process. No metrics exporter is configured (traces only, user decision).

### 2.3 The two Beyla modes

| | `transparent` | `ebpf` |
|---|---|---|
| Discovery, uprobes, eBPF programs | the same | the same |
| Events read by Beyla | yes | yes |
| Spans built | yes (sampled out) | yes |
| Spans exported | **no** (sampler `always_off`) | yes, OTLP http/protobuf, ~15 s batch delay |

**Verified** ([`raw/mode-check/`](raw/mode-check/)), 100 `GetProduct` calls each:

| | BPF programs that ran | Program runs | Events read by Beyla (`beyla_ebpf_tracer_flushes_sum`) | Spans exported (`beyla_otel_trace_exports_total`) | Spans received by the collector |
|---|---|---|---|---|---|
| transparent | 19 | 10,716 | 156 (rest still in the ring buffer) | 0 | 0 |
| ebpf | 18 | 13,527 | 200 | 200 | 200 |

Beyla exports a batch ~15 s after the spans are created (the agent: 1 s). The harness reads the collector's span count 17 s after the load ends.

### 2.4 Where the eBPF cost appears

| Cost | Where it is measured |
|---|---|
| uprobe trap + eBPF program execution | **in the app's threads**, so in the app's cgroup CPU (`baseline` vs `transparent` at the same rate) |
| eBPF program execution alone | kernel BPF statistics (`kernel.bpf_stats_enabled=1`, `bpftool prog show`: `run_cnt`, `run_time_ns`), diagnostic runs only (`BPF_STATS=1`), because the statistics add a timestamp per run |
| Beyla's processing and export | Beyla's own cgroup (`bench-beyla`, vCPU 14): CPU, `memory.current`, RSS, threads |
| export cost difference | `transparent` vs `ebpf` (Beyla process) |

Harness check at 2,000 req/s ([`raw/harness-check/`](raw/harness-check/), BPF statistics on): **77.5 eBPF program runs per request, 37.9 µs of program time per request** (0.076 cores). The goroutine-state probe `runtime.casgstatus` alone runs 45 times per request (11 µs); `netFdWrite` 6 µs, `netFdRead` 4 µs, `http2Server.operateHeaders` 3 µs, `queryDC` return 2.6 µs ([`bpf-programs.txt`](raw/harness-check/ebpf/bpf-programs.txt)). Beyla's process: 0.025 (transparent) / 0.033 cores (ebpf), RSS 100–130 MB; idle 0.002 cores.

## 3. Trace equivalence: agent vs eBPF

### 3.1 Method

The metric of tasks 03–04 ([04 setup.md §3](../04-golang/setup.md#3-trace-equivalence-agent-vs-native)), with one change in how spans are paired:
- spans are matched by **tree position + kind** (task 04: + name), because the two tools name the same operation differently (§3.2); names are reported, not scored;
- each matched span is scored on span **and** resource attributes; key similarity = Jaccard of the keys; value similarity = share of common keys with equal values, volatile values excluded (pid, ports, executable name/path, command line, instance ids);
- acceptance (status.md): **≥ 90% keys and ≥ 80% values on every request of the mix**.

Capture: [`scripts/traces/capture.sh`](scripts/traces/capture.sh) `agent|ebpf` starts PostgreSQL, a collector that forwards OTLP/JSON to a file sink, the binary and (ebpf) Beyla with the benchmark's configuration; 3 warm-up rounds, a 12 s pause (Beyla's batch delay), one call of each method, 12 s. Comparison: [`tracetool.py`](scripts/traces/tracetool.py) (`MATCH=kind`); attribute mapping: [`mapping.py`](scripts/traces/mapping.py).

### 3.2 Span trees and names

Both produce **the same tree**: one `SERVER` span per gRPC call with one `CLIENT` SQL span as its child, in the same trace. Beyla links the two through its goroutine tracking in the Go runtime, without any code in the service. Under load both export 2 spans per request.

| | Agent (otelc) | eBPF (Beyla) |
|---|---|---|
| Server span name | `oteldemo.ProductCatalogService/GetProduct` | `/oteldemo.ProductCatalogService/GetProduct` |
| DB span name | `SELECT` | `SELECT catalog.products` (= `db.query.summary`) |
| Instrumentation scope | `go.opentelemetry.io/otelc/instrumentation/...` | none (`otel.scope.name=github.com/grafana/beyla` as a resource attribute) |

### 3.3 Result: target NOT reached; three configuration stages

Beyla was configured as far as its configuration allows (user decision: then measure anyway and document the gap):

| Stage | Beyla configuration | Keys | Values | Verdict |
|---|---|---|---|---|
| A | as installed | 18.8–19.5% | 65.7–72.9% | ❌ |
| B | A + `attributes.select.traces.include: [db.query.text]` | 22.1% | 67.5–73.8% | ❌ |
| **C (used for the benchmark)** | B + static process / OS resource attributes in `OTEL_RESOURCE_ATTRIBUTES` | **49.3%** | **91.2%** (values ✅) | ❌ keys |

Per request and span: [`raw/traces/comparison-stageA/B/C.md`](raw/traces/comparison-stageC.md); side by side: [`snapshot-GetProduct-stageC.md`](raw/traces/snapshot-GetProduct-stageC.md).

Stage C's resource attributes are truthful constants of this deployment, formatted like the Go SDK's detectors (`host.name`, `os.description`, `process.owner`, `process.executable.*`, `process.command_args`, `process.runtime.*`); `process.pid` can't be static and is left out. They are passed through a systemd `EnvironmentFile`: Beyla does not percent-decode `OTEL_RESOURCE_ATTRIBUTES` (a first try with `%20` kept the escapes in the values).

### 3.4 Attribute-level analysis (stage C, `GetProduct`)

Every agent attribute, classified ([`mapping-stageC.md`](raw/traces/mapping-stageC.md); `ListProducts` / `SearchProducts` the same):

**SERVER span** (agreed metric: keys 43%, values 90%):

| Agent attribute | Agent | Beyla | Class |
|---|---|---|---|
| resource: `host.name`, `os.type`, `os.description`, `process.owner`, `process.runtime.{name,version,description}`, `service.name` | | same values (stage C) | same |
| resource: `process.executable.{name,path}`, `process.command_args` | `pc-agent` | `pc-baseline` | volatile (different binaries by construction) |
| resource: `process.pid` | `13808` | – | **missing** (not set statically) |
| `client.address` | `127.0.0.1` | `127.0.0.1` | same |
| `client.port` | `53058` | – (`network.peer.port` on some requests) | **missing** |
| `rpc.system` | `grpc` | `rpc.system.name` = `grpc` | renamed (RPC semconv ≥ 1.37) |
| `rpc.grpc.status_code` | `0` | `rpc.response.status_code` = `OK` | renamed (number → name) |
| `rpc.service` + `rpc.method` | `oteldemo.ProductCatalogService` + `GetProduct` | `rpc.method` = `/oteldemo.ProductCatalogService/GetProduct` | renamed (one full path) |
| – | | `server.address` = `product-catalog`, `server.port` = `3550` | Beyla only |
| – | | resource `telemetry.sdk.{name,language,version}`, `telemetry.distro.{name,version}`, `host.id`, `service.instance.id`, `otel.scope.name` | Beyla's own identity |

**CLIENT (SQL) span** (agreed metric: keys 55%, values 92%):

| Agent attribute | Agent | Beyla | Class |
|---|---|---|---|
| `db.system.name`, `db.operation.name`, `server.address` | `postgresql`, `SELECT`, `127.0.0.1` | same | same |
| `db.query.text` | the full SQL | the same text (stage B/C) | same |
| `server.port` | `5432` | **`0`** on GetProduct / SearchProducts (5432 on ListProducts) | differs (Beyla) |
| `db.namespace` | `astronomy_db` | – | **missing** (the DB name is in the connection string, not in the query path Beyla probes) |
| `network.transport` | `tcp` | – | **missing** |
| – | | `db.collection.name` = `catalog.products`, `service.peer.name` = `127.0.0.1` | Beyla only |

**Why the key target can't be reached by configuration:**
1. **Semantic-convention generation** (3 server keys): Beyla follows the newer RPC conventions, the agent the older ones. Neither tool can switch.
2. **Beyla's own resource identity** (8 keys on every span): can be extended but not removed.
3. **Information visible only inside the process** (`process.pid`, `client.port`, `db.namespace`, `network.transport`): Beyla observes the process from outside.
4. Excluding every Beyla-only span attribute would gain at most ~3 points (~46% → ~50%).

**The information content is close.** With the renames applied and Beyla's identity keys set aside, the spans agree on **76–80% of the keys and 92–100% of the values** ([`mapping.py`](scripts/traces/mapping.py), "mapped" score; reported next to the agreed metric, not instead of it). A collector `transform` processor could rename the RPC attributes; that would change the pipeline, not Beyla, and was not done.

### 3.5 Span timing (single cold requests)

[`raw/traces/timing.md`](raw/traces/timing.md):

| | Server span, ms | DB span, ms | DB starts after server start, ms |
|---|---|---|---|
| agent | 0.68–0.86 | 0.37–0.54 | 0.04 |
| eBPF | 1.30–1.70 | 0.82–1.11 | 0.14–0.22 |

Beyla's server span starts when HTTP/2 headers are parsed (`http2Server.operateHeaders`) and ends when the status is written; the agent's span covers the handler as seen by gRPC's stats handler. Single requests in different processes; durations under load come from the campaign.

## 4. Builds

The same scripts as task 04, offline in the VM ([`02-build-variants.sh`](scripts/02-build-variants.sh); modules prefetched online by [`01-build-app.sh`](scripts/01-build-app.sh)):

| Binary | Source | Build | Size |
|---|---|---|---|
| `pc-baseline` | `perf-baseline` `211b0fb` | `go build -trimpath` (symbols kept: Beyla needs them) | 19,640,396 B (= task 04) |
| `pc-agent` | `perf-baseline` `211b0fb` | `otelc go build -trimpath` (otelc v1.1.0) | 29,048,991 B (= task 04) |

Toolchain: Go 1.27.1, `GOAMD64=v1`, `CGO_ENABLED` default.

## 5. Hardware, host, WSL VM, software

| Layer | Setting |
|---|---|
| Host | Ryzen 9 9950X (16 cores / 32 threads), Windows 11 Pro, power plan High performance; as tasks 01–05 |
| WSL | new distro **`Ubuntu-24.04-ebpf`** (Ubuntu 24.04.5, kernel 6.6.87.2-microsoft-standard-WSL2), created with the `wsl-bench-env` skill, profile `ebpf` ([`00-install-toolchain.sh`](scripts/00-install-toolchain.sh) = task 04's [`00-install-go.sh`](scripts/00-install-go.sh) + Beyla + bpftool). Other distros shut down |
| Kernel eBPF support | `CONFIG_DEBUG_INFO_BTF=y` (`/sys/kernel/btf/vmlinux`), BPF syscall + JIT, uprobes, kprobes, cgroup BPF; no kernel lockdown (Beyla's `bpf_probe_write_user` allowed) |
| VM | 16 vCPUs, 16 GB, no swap, NAT networking, systemd, `systemd-timesyncd` masked, `wsl-keepalive` unit + a hidden `wsl.exe … sleep infinity` session; vmmemWSL affinity `0x55555555` (one vCPU per physical core) |
| Software | Go 1.27.1 · otelc v1.1.0 · **Grafana Beyla v3.36.0** · bpftool v7.7.0 (libbpf 1.7) · PostgreSQL 18.6 · k6 v2.3.0 · otelcol 0.162.0 · Python 3.12 + matplotlib |

## 6. Runtime configuration

All in [`scripts/bench.env`](scripts/bench.env):

| Setting | Value | Variants |
|---|---|---|
| vCPUs (systemd `AllowedCPUs`) | app 0–3, PostgreSQL 4–5, collector 6, k6 7–13, **Beyla 14**, samplers/OS 15 (task 04: samplers 14–15) | all |
| App | as task 04: `MemoryMax=2G`, `DB_MAX_CONNS=64`, `GODEBUG=gctrace=1`, GC defaults | all |
| `OTEL_*` of the app | as task 04 (`product-catalog`, OTLP http/protobuf to 127.0.0.1:4318, traces only, queue 65536) | agent |
| App environment | the baseline's (no `OTEL_*`) | baseline, transparent, ebpf |
| Beyla | config §2.2, stage C (`BEYLA_STAGE=C`); sampler `always_off` (transparent) / `parentbased_always_on` (ebpf) | transparent, ebpf |
| Beyla unit | root, vCPU 14, own cgroup, no memory limit, started after the app, load after attach + 5 s | transparent, ebpf |

PostgreSQL: its own cluster (`/opt/perf/pgdata`, [`pg-init.sh`](scripts/pg-init.sh), the demo's `init.sql`), started fresh for every run (`max_connections=200`, `shared_buffers=256MB`).

## 7. Load, isolation, metrics

- **Load:** task 04's [`productcatalog.js`](scripts/productcatalog.js): k6 gRPC, open model (ramping arrival rate 10% → 100% over half the warmup), `GetProduct` 60%, `ListProducts` 30%, `SearchProducts` 10%, 1-minute latency windows.
- **Idle runs** (`IDLE=1`, user decision): all processes started as in a loaded run, **no requests** for the warmup + measure time; CPU and memory of the app and Beyla.
- **Isolation:** every component is a systemd unit with its own cgroup and vCPU set; PostgreSQL, the collector, the app and Beyla are started fresh for each run.
- **Samplers:**
  - [`sampler.py`](scripts/sampler.py) (1 Hz, monotonic-raw clock): app cgroup CPU (user/system), memory, RSS, threads, context switches; **Beyla cgroup CPU (user/system), `memory.current`, RSS, threads**; PostgreSQL, collector and k6 CPU; host and app-vCPU jiffies;
  - [`host-sampler.ps1`](scripts/host-sampler.ps1) on Windows: CPU clock, utility;
  - `gctrace` in the app log.
- **Per run:** `run.json` (startup of the app; **Beyla attach time, Beyla CPU and RSS after attach**; spans accepted by the collector; clock skew), `k6-summary.json`, `smaps_rollup.txt`, `proc_status.txt`, Beyla's `beyla.log`, config, environment and internal metrics at measure start and end; with `BPF_STATS=1` `bpftool` snapshots at measure start and end ([`bpf-programs.py`](scripts/bpf-programs.py) evaluates them).

## 8. Scripts

| Script | Purpose |
|---|---|
| [`00-install-toolchain.sh`](scripts/00-install-toolchain.sh), [`00-install-go.sh`](scripts/00-install-go.sh) | Go, PostgreSQL, otelc (task 04) + Beyla v3.36.0 + bpftool v7.7.0 (profile `ebpf`) |
| [`01-build-app.sh`](scripts/01-build-app.sh), [`02-build-variants.sh`](scripts/02-build-variants.sh), [`pg-init.sh`](scripts/pg-init.sh) | task 04's: module prefetch, offline builds, PostgreSQL cluster |
| [`beyla-config.sh`](scripts/beyla-config.sh), [`beyla/beyla.yaml.tmpl`](scripts/beyla/beyla.yaml.tmpl), [`beyla-env.sh`](scripts/beyla-env.sh) | Beyla configuration per mode and stage |
| [`run-one.sh`](scripts/run-one.sh) | one run: PostgreSQL + collector + app (+ Beyla) + k6 (or idle) + samplers |
| [`run-matrix.sh`](scripts/run-matrix.sh), [`campaign.sh`](scripts/campaign.sh), [`calibrate.sh`](scripts/calibrate.sh), [`smoke.sh`](scripts/smoke.sh), [`gate.py`](scripts/gate.py), [`gate-then-final.sh`](scripts/gate-then-final.sh), [`final.sh`](scripts/final.sh) | matrix and campaign (adapted to the 4 variants in tests.md) |
| [`runstats.py`](scripts/runstats.py), [`analyze.py`](scripts/analyze.py), [`flatness.py`](scripts/flatness.py), [`plots.py`](scripts/plots.py), [`timeline.py`](scripts/timeline.py), [`pickwindow.py`](scripts/pickwindow.py), [`stable-window.sh`](scripts/stable-window.sh) | analysis (task 04's, + Beyla's CPU / RSS) |
| [`bpf-programs.py`](scripts/bpf-programs.py) | per-program eBPF run counts and time per request (`BPF_STATS=1` runs) |
| [`traces/`](scripts/traces/) | capture, comparison (`tracetool.py`, `MATCH=kind`), attribute mapping (`mapping.py`) |
| [`progress.sh`](scripts/progress.sh) | live progress |

## 9. Step 2: scenario service and harness additions (2026-10-07)

Step 2 of the task (detailed analysis: why Beyla costs so much CPU and latency, and what it depends on) needed scenarios that product-catalog can't provide. Prepared before the test hour (tests.md §11):

| Addition | What | Why |
|---|---|---|
| [`scenario-svc/`](scenario-svc/main.go) | Minimal Go 1.27.1 service, standard library `net/http` only, no database, no tracing: `GET /payload?bytes=N` (a pre-built body of N bytes), `GET /work?ms=N` (responds after `time.Sleep(N ms)`: a longer request without extra CPU), `GET /health`. Built offline by [`03-build-scenario.sh`](scripts/03-build-scenario.sh) (`go build -trimpath`, symbols kept) → `/opt/perf/bin/scenario-svc` (8.7 MB), listens on 127.0.0.1:8090, runs on the app vCPUs 0–3 | Vary the response size and the request duration independently of any application work. Plain HTTP: adding gRPC methods to product-catalog would need proto regeneration (no `protoc` offline); Beyla instruments Go HTTP servers with the same kind of uprobes |
| [`scenario.js`](scripts/scenario.js) | k6 HTTP load on one endpoint per run (`SPATH`), same open-model engine and tags as productcatalog.js; HTTP/1.1 keep-alive; the request duration is recorded under the metric name `grpc_req_duration` so the analysis scripts work unchanged | – |
| `run-one.sh` `APP=scenario` | scenario-svc instead of product-catalog, no PostgreSQL; Beyla targets `*/scenario-svc` on port 8090 with `instrumentations: ["http"]` | Beyla config via `BEYLA_EXE` / `BEYLA_PORTS` / `BEYLA_NAME` / `BEYLA_INSTR` in [`beyla-config.sh`](scripts/beyla-config.sh) |
| `run-one.sh` `INSTANCES=3` | three product-catalog processes (ports 3550–3552) in the one app unit / cgroup ([`multi-instance.sh`](scripts/multi-instance.sh)); k6 spreads its VUs over the three addresses (`ADDRS` in productcatalog.js); one Beyla with `open_ports: 3550-3552` | E4: does the cost split when one Beyla serves several services? Beyla attaches its uprobes per executable file and logs "instrumenting process" once; its internal metric `beyla_instrumented_processes` shows 3 |
| Short run profile | 30 s warmup + 120 s measure (~3 min per run) | 1-hour test budget (user); Go has no JIT warmup and step 1's runs were very stable (CV < 0.4%) |
| [`step2.sh`](scripts/step2.sh), [`step2.py`](scripts/step2.py) | run list with a hard 60-minute deadline; analysis and charts 14–18 | – |
