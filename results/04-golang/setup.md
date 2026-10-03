# Test environment setup: baseline vs native OpenTelemetry vs compile-time agent (Go)

Task: [plan/04-golang/task.md](../../plan/04-golang/task.md). Status: [plan/04-golang/status.md](../../plan/04-golang/status.md).
Earlier studies: [01-java-agent](../01-java-agent/setup.md), [02-dontet](../02-dontet/setup.md), [03-java-native](../03-java-native/setup.md) (same three-variant design, Java).

Go has no runtime agent that can rewrite code after the program starts. Instead, an "agent" changes the source **while it is compiled**. This task compares three builds of the same Go microservice, `product-catalog` from the [OpenTelemetry demo](../../opentelemetry-demo):

| Variant | Binary | Source | Tracing |
|---|---|---|---|
| `baseline` | `pc-baseline` | branch `perf-baseline`: the demo service with OpenTelemetry, flagd and OpAMP removed | none |
| `native` | `pc-native` | branch `perf-native`: baseline + OpenTelemetry written into the source (§2.2) | OTel Go SDK, `otelsql`, a hand-written gRPC stats handler |
| `agent` | `pc-agent` | branch `perf-baseline`: **the same source as baseline** | the OpenTelemetry Go **compile-time instrumentation** `otelc` v1.1.0 adds the tracing during `go build` (§2.1) |

`native` and `agent` use the same OTel Go SDK version (v1.45.0), the same SDK setup and the same `OTEL_*` settings, and they produce **identical traces** (100% key and value similarity, §3). Unlike task 03, their instrumentation code differs: the agent injects its own hooks; native uses its own code (§2.3).

The test environment follows tasks 01–03: an open-model k6 load, separate vCPUs per component, the same host tuning. The differences are a new WSL distro, PostgreSQL instead of an in-process database, and a gRPC load instead of HTTP (§5–§7).

## 0. Architecture

### 0.1 How tracing gets into each binary

```plantuml
@startuml
skinparam defaultFontName Segoe UI
skinparam defaultFontSize 12
skinparam shadowing false
skinparam ArrowColor #52514e
skinparam ArrowFontSize 11
skinparam ComponentBorderColor #52514e
skinparam RectangleBorderColor #52514e
skinparam PackageBorderColor #52514e
skinparam ArtifactBorderColor #52514e
skinparam ComponentBackgroundColor #ffffff
skinparam ArtifactBackgroundColor #ffffff

package "branch perf-baseline (no OpenTelemetry)" as srcb #f7f6f3 {
  component "main.go\ngRPC server · database/sql + lib/pq · slog" as mainb
}
package "branch perf-native" as srcn #f7f6f3 {
  component "main.go (3 changed lines)" as mainn
  component "otel.go\ninitTracing: SDK setup copied from otelc\nopenDB: otelsql configured\nserverTracing: gRPC stats.Handler" as otelgo
}
package "otelc v1.1.0 (go build -toolexec)" as otelc #eef5fc {
  component "rules matched from the dependency graph\ngrpc server · database/sql · log/slog · log\nnet/http · runtime (GLS) · SDK init" as rules
  component "instrumentation packages\n(hooks, own gRPC stats.Handler,\nown database/sql spans)" as ipk
}
package "OTel Go SDK v1.45.0 · contrib v0.70.0 (same versions in native and agent)" as sdk #f7f6f3 {
  component "SDK: TracerProvider · BatchSpanProcessor (1 s / 512)\nresource detectors · autoprop" as tp
  component "autoexport → OTLP http/protobuf" as exp
}

artifact "pc-baseline" as bb
artifact "pc-native" as bn
artifact "pc-agent" as ba

mainb --> bb : go build
mainn --> bn : go build
otelgo --> bn
otelgo ..> tp : calls
mainb --> ba : otelc go build
rules --> ipk : inject trampolines\ninto grpc.NewServer,\nsql.(*DB).QueryContext, …
ipk --> ba
ipk ..> tp : calls
tp --> exp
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
  node "WSL2 VM Ubuntu-24.04-go · 16 vCPUs (vmmemWSL pinned to one thread per core) · 16 GB · NAT" as vm {
    component "k6 v2.3.0\ngRPC client, open model\nvCPU 7-13" as k6
    component "product-catalog\npc-baseline | pc-native | pc-agent\nvCPU 0-3 (GOMAXPROCS 4)" as app
    component "PostgreSQL 18.6\nastronomy_db, 10 products\nvCPU 4-5" as pg
    component "otelcol 0.162.0\nOTLP in → nop\nvCPU 6" as col
    component "sampler.py (1 Hz)\ncgroup CPU / memory, RSS\nvCPU 14-15" as smp
  }
}
k6 --> app : gRPC (HTTP/2)\nGetProduct 60% · ListProducts 30% · SearchProducts 10%
app --> pg : database/sql (pool of 64)
app --> col : OTLP http/protobuf\n(traced variants)
smp ..> app
smp ..> pg
smp ..> k6
@enduml
```

## 1. The service and the baseline

`product-catalog` is the demo's Go gRPC service for the shop's products. It has three read-only methods:
- `ListProducts`: all products;
- `GetProduct`: one product by ID;
- `SearchProducts`: products whose name or description contain a text.

Each request runs one SQL query against PostgreSQL (`catalog.products`, 10 rows from the demo's `init.sql`). The demo service is already instrumented: OTel SDK via `otelconf`, `otelgrpc`, `otelsql`, the `otelslog` log bridge, runtime metrics, custom span attributes and events.

**Baseline** (branch `perf-baseline`, commits `c1b4a68`, `d599eae`, `211b0fb`):
- removed all OpenTelemetry code and dependencies, including the custom span attributes and events;
- removed flagd / OpenFeature (feature flags, a background lock-contention loop) and OpAMP (remote management). Both talk to services that are not part of the test;
- logs: the `otelslog` bridge is replaced by the standard `slog` JSON handler to stdout. The service writes one log record per request. In the benchmark stdout goes to `/dev/null`, so records are still formatted and written, but don't fill the disk;
- **fixed database pool** `DB_MAX_CONNS` (64 in the benchmark; unset = demo behaviour). By default `database/sql` keeps only 2 idle connections, so under load connections would be opened and closed constantly (cf. the fixed Tomcat pool in task 01).

The agent is built from exactly this source.

## 2. Instrumentation: compile-time agent vs native

### 2.1 The compile-time agent: `otelc` v1.1.0

[`opentelemetry-go-compile-instrumentation`](https://github.com/open-telemetry/opentelemetry-go-compile-instrumentation) (`otelc`) is the OpenTelemetry project's compile-time instrumentation for Go, stable since v1.0.0 (July 2026). `otelc go build` runs the normal Go build with `-toolexec`:
1. **Setup:** reads the dependency graph and selects every built-in rule whose target package is used. It writes a temporary `otel.instrumentation.go` and adds the instrumentation modules to `go.mod`.
2. **Compile:** for each matched package it rewrites the source before the compiler sees it. It inserts a call ("trampoline") at the start and end of the target functions, adds fields to structs, and adds files.
3. **Link:** the hooks are linked to the instrumentation code with `//go:linkname`.

Rules applied to product-catalog (`.otelc-build/matched.json`, copied to [`raw/traces/pc-agent.otelc-matched.json`](raw/traces/pc-agent.otelc-matched.json)):

| Package | Rules | Effect |
|---|---|---|
| `main` | `init_sdk` | adds an `init()` that sets up the OTel SDK (§2.1.1) and starts Go runtime metrics |
| `google.golang.org/grpc` | `server_hook`, `client_hook_newclient`, `client_hook_dialcontext` | `grpc.NewServer` gets the agent's `stats.Handler` added to its options: **server span** per RPC |
| `database/sql` | 24 hooks on `Open`, `(*DB).QueryContext/ExecContext/PrepareContext/BeginTx/Conn/PingContext`, `Conn`, `Stmt`, `Tx`; fields added to `DB`, `Conn`, `Stmt`, `Tx` | **client span** per query, named after the operation (`SELECT`) |
| `runtime` | `add_gls_field`, `goroutine_propagate`, `gls_linker` | **changes the Go runtime**: two fields in every goroutine (`g`), and code in `runtime.newproc1` that copies them to every new goroutine (goroutine-local storage, GLS) |
| `log/slog` | `hook_slog_new_record` | after `slog.NewRecord`: add `trace_id` / `span_id` from GLS |
| `log` | `hook_log_output` | same for the standard `log` package |
| `net/http` | `client_hook`, `server_hook` | HTTP client/server spans. The service has no HTTP traffic of its own, but the agent's **own OTLP exporter** goes through the hooked client (detected and skipped per export) |

Two consequences:
- **GLS stays empty in this service.** The rules that put each span into GLS (`otel/sdk/trace`: `hook_new_recording_span`, …) are applied only when the **application** imports the SDK, which an uninstrumented source does not. So the slog hook never finds a span, and log records carry no trace IDs (status F2). The runtime changes and the per-goroutine copy are compiled in anyway.
- Every hook first calls `runtime.Instrumented(<name>)`, which reads `OTEL_GO_ENABLED_INSTRUMENTATIONS` / `OTEL_GO_DISABLED_INSTRUMENTATIONS` from the environment. That happens on every hooked call (per RPC, per query, per log record).

#### 2.1.1 The agent's SDK setup

The injected `init()` calls `pkg/runtime.SetupOTelSDK()` (otelc v1.1.0, `pkg/runtime/setup.go`):
- **resource:** `resource.New(WithProcess, WithOS, WithContainer, WithHost, WithFromEnv)`, so no `telemetry.sdk.*` attributes;
- **traces:** `autoexport.NewSpanExporter` (from `OTEL_TRACES_EXPORTER` / `OTEL_EXPORTER_OTLP_PROTOCOL`), `BatchSpanProcessor` with batch timeout 1 s and max batch 512 (fixed in code; the queue size comes from `OTEL_BSP_MAX_QUEUE_SIZE`), `TracerProvider`;
- **metrics / logs:** autoexport readers; with `OTEL_METRICS_EXPORTER=none` and `OTEL_LOGS_EXPORTER=none` no providers are built. Runtime metrics and the gRPC metrics are then recorded into the no-op global meter;
- **propagation:** `autoprop` (W3C trace context + baggage);
- **shutdown:** a signal handler flushes the SDK on SIGTERM;
- **its own logs:** JSON to stdout (startup messages only).

Library versions bundled in the agent (otelc v1.1.0): OTel Go **v1.45.0**, contrib **v0.70.0** (autoexport, autoprop, runtime).

### 2.2 Native: OpenTelemetry in the source

Branch `perf-native` (commits `919c1f3`…`3b177d3`) adds one file, [`otel.go`](../../opentelemetry-demo/src/product-catalog/otel.go), and changes 3 lines of `main.go`:

```diff
-	db, err = sql.Open("postgres", connStr)
+	db, err = openDB(connStr)
 ...
 func main() {
+	shutdownTracing := initTracing(context.Background())
+	defer func() { ... shutdownTracing(context.Background()) ... }()
 ...
-	srv := grpc.NewServer()
+	srv := grpc.NewServer(grpc.StatsHandler(newServerTracing()))
```

**Step 1: SDK setup, copied from the agent** (same versions, pinned in `go.mod`: otel v1.45.0, contrib v0.70.0):

```go
func initTracing(ctx context.Context) func(context.Context) error {
	if strings.EqualFold(os.Getenv("OTEL_SDK_DISABLED"), "true") { return noop }
	res, err := resource.New(ctx, resource.WithProcess(), resource.WithOS(), resource.WithContainer(),
		resource.WithHost(), resource.WithFromEnv())
	...
	exp, err := autoexport.NewSpanExporter(ctx)
	otel.SetTextMapPropagator(autoprop.NewTextMapPropagator())
	if autoexport.IsNoneSpanExporter(exp) { return noop }
	tp := sdktrace.NewTracerProvider(sdktrace.WithResource(res),
		sdktrace.WithSpanProcessor(sdktrace.NewBatchSpanProcessor(exp,
			sdktrace.WithBatchTimeout(time.Second), sdktrace.WithMaxExportBatchSize(512))))
	otel.SetTracerProvider(tp)
	return tp.Shutdown
}
```

Native builds no meter or logger provider, and it doesn't start runtime metrics. With metrics and logs off, the agent's providers aren't built either, so the only difference left is the agent's recording into the no-op meter.

**Step 2: database spans with `otelsql` v0.43.0** (`github.com/XSAM/otelsql`, the library the demo uses). It is configured to emit the agent's span: one client span per query, named after the operation, with the agent's attributes, and without the extra spans `otelsql` makes by default:

```go
func openDB(connStr string) (*sql.DB, error) {
	attrs := []attribute.KeyValue{semconv.DBSystemNamePostgreSQL, semconv.NetworkTransportTCP}
	// + db.namespace, server.address, server.port parsed from the connection URL
	return otelsql.Open("postgres", connStr,
		otelsql.WithAttributes(attrs...),
		otelsql.WithSpanNameFormatter(func(_ context.Context, _ otelsql.Method, query string) string {
			return operationName(query)                       // "SELECT"
		}),
		otelsql.WithAttributesGetter(func(_ context.Context, _ otelsql.Method, query string, _ []driver.NamedValue) []attribute.KeyValue {
			return []attribute.KeyValue{semconv.DBOperationName(operationName(query))}
		}),
		otelsql.WithSpanOptions(otelsql.SpanOptions{OmitConnResetSession: true, OmitConnPrepare: true,
			OmitConnectorConnect: true, OmitRows: true, DisableErrSkip: true}))
}
```

`otelsql` adds `db.query.text` itself.

**Step 3: gRPC server spans with a hand-written stats handler** (~60 lines). The contrib `otelgrpc` v0.70.0 was tried first, but it follows the newer RPC conventions (`rpc.system.name`, `rpc.response.status_code`, `server.address`). The agent uses semconv v1.37.0 (`rpc.system`, `rpc.service`, `rpc.grpc.status_code`, `client.address`). With `otelgrpc` the attribute-key similarity was 79.5%, below the 90% threshold (status F1). Per the user's fallback decision, native has its own handler with the agent's semantics:

```go
func (h serverTracing) TagRPC(ctx context.Context, info *stats.RPCTagInfo) context.Context {
	md, _ := metadata.FromIncomingContext(ctx)
	ctx = otel.GetTextMapPropagator().Extract(ctx, metadataCarrier(md))
	name := strings.TrimPrefix(info.FullMethodName, "/")
	attrs := []attribute.KeyValue{semconv.RPCSystemGRPC}
	if i := strings.LastIndex(name, "/"); i >= 0 {
		attrs = append(attrs, semconv.RPCService(name[:i]), semconv.RPCMethod(name[i+1:]))
	}
	ctx, _ = h.tracer.Start(ctx, name, trace.WithSpanKind(trace.SpanKindServer), trace.WithAttributes(attrs...))
	return ctx
}

func (h serverTracing) HandleRPC(ctx context.Context, rs stats.RPCStats) {
	span := trace.SpanFromContext(ctx)
	switch rs := rs.(type) {
	case *stats.OutHeader:   // client.address / client.port from the peer
	case *stats.End:         // rpc.grpc.status_code; error status for the same codes as the agent; span.End()
	}
}
```

**Logs: no trace correlation.** The agent's slog hook adds nothing in this service (§2.1), so native leaves the log records unchanged. Both variants write identical log records.

**What a developer would normally write.** Without the requirement to match the agent, a developer would use `otelgrpc.NewServerHandler()` and `otelsql.Open(...)` with their defaults. That is fewer lines, but produces different spans: newer conventions, extra `sql.conn.*` / `sql.rows` spans, and message events.

### 2.3 What differs between native and agent

| | native | agent |
|---|---|---|
| SDK, exporter, BSP, resource, propagator | OTel Go v1.45.0, same setup | OTel Go v1.45.0 (otelc's runtime) |
| gRPC server span | own `stats.Handler` (§2.2) | otelc's `stats.Handler`, injected into `grpc.NewServer` |
| DB span | `otelsql`: wraps the driver (`driver.Conn`) | hooks in `database/sql` itself (`(*DB).QueryContext` …), extra fields in `DB`, `Stmt`, `Tx`, `Conn` |
| Go runtime | unchanged | GLS fields in every goroutine, context copy in `newproc1` |
| Per log record | nothing | slog hook: `Instrumented()` env lookup + GLS lookup |
| Per RPC, besides the span | nothing | gRPC metrics recorded into the no-op meter (an `attribute.Set` per RPC); `Instrumented()` env lookups per hook |
| OTLP export requests | plain `net/http` client | `net/http` client hook (detects the exporter, skips) |
| Runtime metrics | not started | started on the no-op meter |

The comparison therefore measures **how** the tracing gets in, and also **which instrumentation code** runs. Both produce the same spans.

## 3. Trace equivalence: agent vs native

### 3.1 Method

The same as task 03 ([03 setup.md §2](../03-java-native/setup.md#2-trace-equivalence-agent-vs-native)):
- spans are matched by tree position + kind + name;
- each matched span is scored on span **and** resource attributes;
- key similarity = Jaccard of the attribute keys;
- value similarity = share of common keys with equal values. Values that differ by nature are excluded: `process.pid`, `process.command_args`, `client.port`, and `process.executable.name` / `process.executable.path` (`pc-agent` vs `pc-native`).

Acceptance (plan/04-golang/status.md): **≥ 90% keys and ≥ 80% values on every request of the mix.**

Capture: [`scripts/traces/capture.sh`](scripts/traces/capture.sh) starts PostgreSQL, a collector that forwards OTLP/JSON to a file sink, and the variant with the benchmark environment. It warms up with 3 rounds, then sends one `ListProducts`, one `GetProduct`, and one `SearchProducts` (`pcprobe`). The comparison is done by [`scripts/traces/tracetool.py`](scripts/traces/tracetool.py).

### 3.2 Result: accepted

| Request | Spans | Key similarity | Value similarity | Verdict |
|---|---|---|---|---|
| `oteldemo.ProductCatalogService/GetProduct` | 2 | 100.0% | 100.0% | ✅ |
| `oteldemo.ProductCatalogService/ListProducts` | 2 | 100.0% | 100.0% | ✅ |
| `oteldemo.ProductCatalogService/SearchProducts` | 2 | 100.0% | 100.0% | ✅ |

Every request has the same 2 spans: `SERVER oteldemo.ProductCatalogService/<Method>` → `CLIENT SELECT`. Under load the collector counts **2.000 spans per request** for both variants (smoke test, tests.md §4). Raw data: [`raw/traces/`](raw/traces/).

Remaining differences: none in attributes. The instrumentation scope names differ, and they are not attributes:
- agent: `go.opentelemetry.io/otelc/instrumentation/google.golang.org/grpc` and `.../database/sql`;
- native: `github.com/opentelemetry/opentelemetry-demo/src/product-catalog/grpc` and `github.com/XSAM/otelsql`.

### 3.3 Trace snapshot

Snapshot of `GetProduct` ([`raw/traces/snapshot-GetProduct.md`](raw/traces/snapshot-GetProduct.md); `ListProducts`: [`snapshot-ListProducts.md`](raw/traces/snapshot-ListProducts.md)):

| # | Span (kind, name) | Agent | Native | Keys | Values |
|---|---|---|---|---|---|
| 1 | SERVER oteldemo.ProductCatalogService/GetProduct | ✅ | ✅ | 100% | 100% |
| 2 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT | ✅ | ✅ | 100% | 100% |

| Span 1 attribute | Agent | Native | Comparison |
|---|---|---|---|
| `client.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `client.port` | `40962` | `60128` | ➖ volatile |
| `rpc.grpc.status_code` | `0` | `0` | ✅ same |
| `rpc.method` | `GetProduct` | `GetProduct` | ✅ same |
| `rpc.service` | `oteldemo.ProductCatalogService` | `oteldemo.ProductCatalogService` | ✅ same |
| `rpc.system` | `grpc` | `grpc` | ✅ same |

| Span 2 attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.namespace` | `astronomy_db` | `astronomy_db` | ✅ same |
| `db.operation.name` | `SELECT` | `SELECT` | ✅ same |
| `db.query.text` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` | same | ✅ same |
| `db.system.name` | `postgresql` | `postgresql` | ✅ same |
| `network.transport` | `tcp` | `tcp` | ✅ same |
| `server.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `server.port` | `5432` | `5432` | ✅ same |

The 12 resource attributes are the same keys in both variants:
- same values: `host.name`, `os.description`, `os.type`, `process.owner`, `process.runtime.description`, `process.runtime.name`, `process.runtime.version`, `service.name`;
- volatile values: `process.pid`, `process.command_args`, `process.executable.name`, `process.executable.path`.

## 4. Builds

All three are built offline in the VM by [`scripts/02-build-variants.sh`](scripts/02-build-variants.sh):
- the source of a branch is exported with `git archive`;
- `go mod tidy` runs with `GOPROXY=off`, `GOSUMDB=off` (the module cache was filled and verified online by [`01-build-app.sh`](scripts/01-build-app.sh));
- `go build -trimpath`.

| Binary | Source | Build | Size | OTel modules in the binary |
|---|---|---|---|---|
| `pc-baseline` | `perf-baseline` `211b0fb` | `go build` | 19.6 MB | none |
| `pc-agent` | `perf-baseline` `211b0fb` | `otelc go build` (otelc v1.1.0+449ee08) | 29.0 MB | otel v1.45.0, contrib v0.70.0 (autoexport, autoprop, runtime, prometheus bridge), otelc instrumentation |
| `pc-native` | `perf-native` `3b177d3` | `go build` | 27.2 MB | otel v1.45.0, contrib v0.70.0 (autoexport, autoprop), otelsql v0.43.0 |

Toolchain: Go 1.27.1 (the version of the demo's Dockerfile), `CGO_ENABLED` default (1), `GOAMD64=v1`. The harness client `pcprobe` (startup probe, trace capture) is built from the baseline's generated gRPC code.

## 5. Hardware, host, WSL VM, software

| Layer | Setting |
|---|---|
| Host | Ryzen 9 9950X (16 cores / 32 threads), Windows 11 Pro, power plan High performance; as tasks 01–03 |
| WSL | new distro **`Ubuntu-24.04-go`** (Ubuntu 24.04.5, kernel 6.6.87.2-microsoft-standard-WSL2), created with the `wsl-bench-env` skill, profile `go` ([`00-install-toolchain.sh`](scripts/00-install-toolchain.sh)). The Java and .NET distros are shut down |
| VM | 16 vCPUs, 16 GB, no swap, NAT networking, systemd, `systemd-timesyncd` masked, `wsl-keepalive` unit; vmmemWSL affinity `0x55555555` (one vCPU per physical core) |
| Software | Go 1.27.1 · otelc v1.1.0 · PostgreSQL 18.6 (PGDG; the demo uses `postgres:18.6`) · k6 v2.3.0 · otelcol 0.162.0 · Python 3.12 + matplotlib |

Full description of the host tuning and why each setting exists: [01 setup.md](../01-java-agent/setup.md), [01 tests.md §11](../01-java-agent/tests.md).

## 6. Runtime configuration

All in [`scripts/bench.env`](scripts/bench.env):

| Setting | Value | Variants |
|---|---|---|
| vCPUs (systemd `AllowedCPUs`) | app 0–3 (so `GOMAXPROCS`=4), PostgreSQL 4–5, collector 6, k6 7–13, samplers/OS 14–15 | all |
| App memory limit | `MemoryMax=2G`, no swap | all |
| `DB_CONNECTION_STRING` | `postgres://astronomy_user:…@127.0.0.1:5432/astronomy_db?sslmode=disable` | all |
| `DB_MAX_CONNS` | 64 (fixed pool) | all |
| `GODEBUG=gctrace=1` | one line per GC to stderr (`bench-app.log`) | all |
| Go GC | defaults (`GOGC=100`, no `GOMEMLIMIT`) | all |
| `OTEL_SERVICE_NAME` | `product-catalog` | native, agent |
| `OTEL_TRACES_EXPORTER` / `OTEL_EXPORTER_OTLP_PROTOCOL` / `_ENDPOINT` | `otlp` / `http/protobuf` / `http://127.0.0.1:4318` | native, agent |
| `OTEL_METRICS_EXPORTER`, `OTEL_LOGS_EXPORTER` | `none` (traces only, user decision) | native, agent |
| `OTEL_BSP_MAX_QUEUE_SIZE` | 65536 (as task 03, so no span is dropped); batch 512 / timeout 1 s fixed in code in both | native, agent |
| Sampler | default (parent-based always-on: every request traced) | native, agent |

PostgreSQL: its own cluster (`/opt/perf/pgdata`, created once by [`pg-init.sh`](scripts/pg-init.sh) from the demo's `init.sql`), started fresh for every run with `max_connections=200`, `shared_buffers=256MB`. The load is read-only, so the database doesn't change between runs.

## 7. Load, isolation, metrics

- **Load:** [`scripts/productcatalog.js`](scripts/productcatalog.js), k6 `k6/net/grpc` with the demo's `demo.proto`:
  - one continuous open-model scenario (ramping-arrival-rate: 10% → 100% of the rate over half the warmup, at most 120 s), as in task 03;
  - phases and 1-minute latency windows are tags;
  - each k6 VU keeps one HTTP/2 connection;
  - mix: `GetProduct` 60% (random of the 10 IDs), `ListProducts` 30%, `SearchProducts` 10% (5 search texts).
- **Isolation:** every component is a systemd unit with its own cgroup and vCPU set (§6). Postgres, the collector and the app are started fresh for each run.
- **Samplers:**
  - [`sampler.py`](scripts/sampler.py) (1 Hz, monotonic-raw clock): app cgroup CPU (user/system), memory (`memory.current`, anon, file), RSS, threads, context switches; PostgreSQL, collector and k6 CPU; host and app-vCPU jiffies;
  - [`host-sampler.ps1`](scripts/host-sampler.ps1) on Windows: CPU clock, utility;
  - `gctrace` in the app log (GC count, heap sizes, GC CPU).
- **Per run:** `run.json` (startup: time to the first successful `ListProducts` from process start, CPU and RSS at that moment; spans accepted by the collector; clock skew), `k6-summary.json`, `smaps_rollup.txt`, `proc_status.txt`.

## 8. Scripts

| Script | Purpose |
|---|---|
| [`00-install-toolchain.sh`](scripts/00-install-toolchain.sh) | Go, PostgreSQL 18, otelc (profile `go` of the `wsl-bench-env` skill) |
| [`01-build-app.sh`](scripts/01-build-app.sh) | module prefetch (online), proof that otelc builds the unmodified demo service |
| [`02-build-variants.sh`](scripts/02-build-variants.sh) | offline builds of `pc-baseline`, `pc-agent`, `pc-native`, `pcprobe` |
| [`pg-init.sh`](scripts/pg-init.sh) | benchmark PostgreSQL cluster |
| [`run-one.sh`](scripts/run-one.sh) | one run: PostgreSQL + collector + app + k6 + samplers |
| [`run-matrix.sh`](scripts/run-matrix.sh), [`campaign.sh`](scripts/campaign.sh) | interleaved matrix of variants × levels × repetitions, then analysis |
| [`calibrate.sh`](scripts/calibrate.sh), [`smoke.sh`](scripts/smoke.sh) | max throughput (closed loop), pipeline check |
| [`runstats.py`](scripts/runstats.py) | measure-window facts per run (CPU of app / PostgreSQL / k6, CPU per request, latency, spans per request) |
| [`traces/`](scripts/traces/) | trace capture and comparison (§3) |
| [`progress.sh`](scripts/progress.sh) | live progress |
