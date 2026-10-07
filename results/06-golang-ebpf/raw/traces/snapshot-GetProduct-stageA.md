#### Request `oteldemo.ProductCatalogService/GetProduct`: key similarity 19.5%, value similarity 65.7%

| # | Span kind | Agent: name | eBPF: name | Keys | Values |
|---|---|---|---|---|---|
| 1 | SERVER | `oteldemo.ProductCatalogService/GetProduct` | `/oteldemo.ProductCatalogService/GetProduct` | 16% | 60% |
| 2 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT | `SELECT` | `SELECT catalog.products` | 23% | 71% |

**Resource attributes** (identical on every span of the process):

| Attribute | Agent | eBPF | Comparison |
|---|---|---|---|
| `host.id` |  | `b6dfea7b43684d3ba2d34b3609efa59f` | ❌ **eBPF only** |
| `host.name` | `main-pc` | `main-pc.localdomain` | ⚠️ **different value** |
| `os.description` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` |  | ❌ **agent only** |
| `os.type` | `linux` | `linux` | ✅ same |
| `otel.scope.name` |  | `github.com/grafana/beyla` | ❌ **eBPF only** |
| `process.command_args` | `/opt/perf/bin/pc-agent` |  | ❌ **agent only** |
| `process.executable.name` | `pc-agent` |  | ❌ **agent only** |
| `process.executable.path` | `/opt/perf/bin/pc-agent` |  | ❌ **agent only** |
| `process.owner` | `al` |  | ❌ **agent only** |
| `process.pid` | `13808` |  | ❌ **agent only** |
| `process.runtime.description` | `go version go1.27.1 linux/amd64` |  | ❌ **agent only** |
| `process.runtime.name` | `go` |  | ❌ **agent only** |
| `process.runtime.version` | `go1.27.1` |  | ❌ **agent only** |
| `service.instance.id` |  | `main-pc.localdomain:14323` | ❌ **eBPF only** |
| `service.name` | `product-catalog` | `product-catalog` | ✅ same |
| `telemetry.distro.name` |  | `opentelemetry-ebpf-instrumentation` | ❌ **eBPF only** |
| `telemetry.distro.version` |  | `unset` | ❌ **eBPF only** |
| `telemetry.sdk.language` |  | `go` | ❌ **eBPF only** |
| `telemetry.sdk.name` |  | `beyla` | ❌ **eBPF only** |
| `telemetry.sdk.version` |  | `v1.46.0` | ❌ **eBPF only** |

**Span 1: SERVER**: span attributes

| Attribute | Agent | eBPF | Comparison |
|---|---|---|---|
| `client.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `client.port` | `53058` |  | ❌ **agent only** |
| `network.peer.address` |  | `127.0.0.1` | ❌ **eBPF only** |
| `network.peer.port` |  | `45860` | ❌ **eBPF only** |
| `rpc.grpc.status_code` | `0` |  | ❌ **agent only** |
| `rpc.method` | `GetProduct` | `/oteldemo.ProductCatalogService/GetProduct` | ⚠️ **different value** |
| `rpc.response.status_code` |  | `OK` | ❌ **eBPF only** |
| `rpc.service` | `oteldemo.ProductCatalogService` |  | ❌ **agent only** |
| `rpc.system` | `grpc` |  | ❌ **agent only** |
| `rpc.system.name` |  | `grpc` | ❌ **eBPF only** |
| `server.address` |  | `product-catalog` | ❌ **eBPF only** |
| `server.port` |  | `3550` | ❌ **eBPF only** |

**Span 2: CLIENT**: span attributes

| Attribute | Agent | eBPF | Comparison |
|---|---|---|---|
| `db.collection.name` |  | `catalog.products` | ❌ **eBPF only** |
| `db.namespace` | `astronomy_db` |  | ❌ **agent only** |
| `db.operation.name` | `SELECT` | `SELECT` | ✅ same |
| `db.query.summary` |  | `SELECT catalog.products` | ❌ **eBPF only** |
| `db.query.text` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` |  | ❌ **agent only** |
| `db.system.name` | `postgresql` | `postgresql` | ✅ same |
| `network.transport` | `tcp` |  | ❌ **agent only** |
| `server.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `server.port` | `5432` | `0` | ⚠️ **different value** |
| `service.peer.name` |  | `127.0.0.1` | ❌ **eBPF only** |
