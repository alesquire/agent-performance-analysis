
### `oteldemo.ProductCatalogService/GetProduct`


**SERVER** agent `oteldemo.ProductCatalogService/GetProduct` ↔ Beyla `/oteldemo.ProductCatalogService/GetProduct`: agreed metric keys 43% / values 90%; mapped (renames applied, Beyla identity keys left out) keys 80% / values 100%

| Agent attribute | Agent value | Beyla | Class | Note |
|---|---|---|---|---|
| `resource.host.name` | `main-pc` | `main-pc` | same |  |
| `resource.os.description` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | same |  |
| `resource.os.type` | `linux` | `linux` | same |  |
| `resource.process.command_args` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.executable.name` | `pc-agent` | `pc-baseline` | volatile |  |
| `resource.process.executable.path` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.owner` | `al` | `al` | same |  |
| `resource.process.pid` | `13808` | – | missing |  |
| `resource.process.runtime.description` | `go version go1.27.1 linux/amd64` | `go version go1.27.1 linux/amd64` | same |  |
| `resource.process.runtime.name` | `go` | `go` | same |  |
| `resource.process.runtime.version` | `go1.27.1` | `go1.27.1` | same |  |
| `resource.service.name` | `product-catalog` | `product-catalog` | same |  |
| `span.client.address` | `127.0.0.1` | `127.0.0.1` | same |  |
| `span.client.port` | `53058` | – | missing |  |
| `span.rpc.grpc.status_code` | `0` | `span.rpc.response.status_code = OK` | renamed | rpc.grpc.status_code (number) → rpc.response.status_code (name) |
| `span.rpc.method` | `GetProduct` | `/oteldemo.ProductCatalogService/GetProduct` | renamed | full path vs method only |
| `span.rpc.service` | `oteldemo.ProductCatalogService` | `span.rpc.method = /oteldemo.ProductCatalogService/GetProduct` | renamed | service and method → one full path /<service>/<method> |
| `span.rpc.system` | `grpc` | `span.rpc.system.name = grpc` | renamed | RPC semconv ≥ 1.37: rpc.system → rpc.system.name |
| – | – | `span.server.address` = `product-catalog` | Beyla only | |
| – | – | `span.server.port` = `3550` | Beyla only | |
| – | – | `host.id`, `otel.scope.name`, `service.instance.id`, `telemetry.distro.name`, `telemetry.distro.version`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version` | Beyla identity (resource) | not mapped |

**CLIENT** agent `SELECT` ↔ Beyla `SELECT catalog.products`: agreed metric keys 55% / values 92%; mapped (renames applied, Beyla identity keys left out) keys 76% / values 92%

| Agent attribute | Agent value | Beyla | Class | Note |
|---|---|---|---|---|
| `resource.host.name` | `main-pc` | `main-pc` | same |  |
| `resource.os.description` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | same |  |
| `resource.os.type` | `linux` | `linux` | same |  |
| `resource.process.command_args` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.executable.name` | `pc-agent` | `pc-baseline` | volatile |  |
| `resource.process.executable.path` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.owner` | `al` | `al` | same |  |
| `resource.process.pid` | `13808` | – | missing |  |
| `resource.process.runtime.description` | `go version go1.27.1 linux/amd64` | `go version go1.27.1 linux/amd64` | same |  |
| `resource.process.runtime.name` | `go` | `go` | same |  |
| `resource.process.runtime.version` | `go1.27.1` | `go1.27.1` | same |  |
| `resource.service.name` | `product-catalog` | `product-catalog` | same |  |
| `span.db.namespace` | `astronomy_db` | – | missing |  |
| `span.db.operation.name` | `SELECT` | `SELECT` | same |  |
| `span.db.query.text` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` | same |  |
| `span.db.system.name` | `postgresql` | `postgresql` | same |  |
| `span.network.transport` | `tcp` | – | missing |  |
| `span.server.address` | `127.0.0.1` | `127.0.0.1` | same |  |
| `span.server.port` | `5432` | `0` | differs |  |
| – | – | `span.db.collection.name` = `catalog.products` | Beyla only | |
| – | – | `span.service.peer.name` = `127.0.0.1` | Beyla only | |
| – | – | `host.id`, `otel.scope.name`, `service.instance.id`, `telemetry.distro.name`, `telemetry.distro.version`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version` | Beyla identity (resource) | not mapped |

### `oteldemo.ProductCatalogService/ListProducts`


**SERVER** agent `oteldemo.ProductCatalogService/ListProducts` ↔ Beyla `/oteldemo.ProductCatalogService/ListProducts`: agreed metric keys 43% / values 90%; mapped (renames applied, Beyla identity keys left out) keys 80% / values 100%

| Agent attribute | Agent value | Beyla | Class | Note |
|---|---|---|---|---|
| `resource.host.name` | `main-pc` | `main-pc` | same |  |
| `resource.os.description` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | same |  |
| `resource.os.type` | `linux` | `linux` | same |  |
| `resource.process.command_args` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.executable.name` | `pc-agent` | `pc-baseline` | volatile |  |
| `resource.process.executable.path` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.owner` | `al` | `al` | same |  |
| `resource.process.pid` | `13808` | – | missing |  |
| `resource.process.runtime.description` | `go version go1.27.1 linux/amd64` | `go version go1.27.1 linux/amd64` | same |  |
| `resource.process.runtime.name` | `go` | `go` | same |  |
| `resource.process.runtime.version` | `go1.27.1` | `go1.27.1` | same |  |
| `resource.service.name` | `product-catalog` | `product-catalog` | same |  |
| `span.client.address` | `127.0.0.1` | `127.0.0.1` | same |  |
| `span.client.port` | `53044` | – | missing |  |
| `span.rpc.grpc.status_code` | `0` | `span.rpc.response.status_code = OK` | renamed | rpc.grpc.status_code (number) → rpc.response.status_code (name) |
| `span.rpc.method` | `ListProducts` | `/oteldemo.ProductCatalogService/ListProducts` | renamed | full path vs method only |
| `span.rpc.service` | `oteldemo.ProductCatalogService` | `span.rpc.method = /oteldemo.ProductCatalogService/ListProducts` | renamed | service and method → one full path /<service>/<method> |
| `span.rpc.system` | `grpc` | `span.rpc.system.name = grpc` | renamed | RPC semconv ≥ 1.37: rpc.system → rpc.system.name |
| – | – | `span.server.address` = `product-catalog` | Beyla only | |
| – | – | `span.server.port` = `3550` | Beyla only | |
| – | – | `host.id`, `otel.scope.name`, `service.instance.id`, `telemetry.distro.name`, `telemetry.distro.version`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version` | Beyla identity (resource) | not mapped |

**CLIENT** agent `SELECT` ↔ Beyla `SELECT catalog.products`: agreed metric keys 55% / values 100%; mapped (renames applied, Beyla identity keys left out) keys 76% / values 100%

| Agent attribute | Agent value | Beyla | Class | Note |
|---|---|---|---|---|
| `resource.host.name` | `main-pc` | `main-pc` | same |  |
| `resource.os.description` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | same |  |
| `resource.os.type` | `linux` | `linux` | same |  |
| `resource.process.command_args` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.executable.name` | `pc-agent` | `pc-baseline` | volatile |  |
| `resource.process.executable.path` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.owner` | `al` | `al` | same |  |
| `resource.process.pid` | `13808` | – | missing |  |
| `resource.process.runtime.description` | `go version go1.27.1 linux/amd64` | `go version go1.27.1 linux/amd64` | same |  |
| `resource.process.runtime.name` | `go` | `go` | same |  |
| `resource.process.runtime.version` | `go1.27.1` | `go1.27.1` | same |  |
| `resource.service.name` | `product-catalog` | `product-catalog` | same |  |
| `span.db.namespace` | `astronomy_db` | – | missing |  |
| `span.db.operation.name` | `SELECT` | `SELECT` | same |  |
| `span.db.query.text` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` | same |  |
| `span.db.system.name` | `postgresql` | `postgresql` | same |  |
| `span.network.transport` | `tcp` | – | missing |  |
| `span.server.address` | `127.0.0.1` | `127.0.0.1` | same |  |
| `span.server.port` | `5432` | `5432` | same |  |
| – | – | `span.db.collection.name` = `catalog.products` | Beyla only | |
| – | – | `span.service.peer.name` = `127.0.0.1` | Beyla only | |
| – | – | `host.id`, `otel.scope.name`, `service.instance.id`, `telemetry.distro.name`, `telemetry.distro.version`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version` | Beyla identity (resource) | not mapped |

### `oteldemo.ProductCatalogService/SearchProducts`


**SERVER** agent `oteldemo.ProductCatalogService/SearchProducts` ↔ Beyla `/oteldemo.ProductCatalogService/SearchProducts`: agreed metric keys 43% / values 90%; mapped (renames applied, Beyla identity keys left out) keys 80% / values 100%

| Agent attribute | Agent value | Beyla | Class | Note |
|---|---|---|---|---|
| `resource.host.name` | `main-pc` | `main-pc` | same |  |
| `resource.os.description` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | same |  |
| `resource.os.type` | `linux` | `linux` | same |  |
| `resource.process.command_args` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.executable.name` | `pc-agent` | `pc-baseline` | volatile |  |
| `resource.process.executable.path` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.owner` | `al` | `al` | same |  |
| `resource.process.pid` | `13808` | – | missing |  |
| `resource.process.runtime.description` | `go version go1.27.1 linux/amd64` | `go version go1.27.1 linux/amd64` | same |  |
| `resource.process.runtime.name` | `go` | `go` | same |  |
| `resource.process.runtime.version` | `go1.27.1` | `go1.27.1` | same |  |
| `resource.service.name` | `product-catalog` | `product-catalog` | same |  |
| `span.client.address` | `127.0.0.1` | `127.0.0.1` | same |  |
| `span.client.port` | `53072` | – | missing |  |
| `span.rpc.grpc.status_code` | `0` | `span.rpc.response.status_code = OK` | renamed | rpc.grpc.status_code (number) → rpc.response.status_code (name) |
| `span.rpc.method` | `SearchProducts` | `/oteldemo.ProductCatalogService/SearchProducts` | renamed | full path vs method only |
| `span.rpc.service` | `oteldemo.ProductCatalogService` | `span.rpc.method = /oteldemo.ProductCatalogService/SearchProducts` | renamed | service and method → one full path /<service>/<method> |
| `span.rpc.system` | `grpc` | `span.rpc.system.name = grpc` | renamed | RPC semconv ≥ 1.37: rpc.system → rpc.system.name |
| – | – | `span.server.address` = `product-catalog` | Beyla only | |
| – | – | `span.server.port` = `3550` | Beyla only | |
| – | – | `host.id`, `otel.scope.name`, `service.instance.id`, `telemetry.distro.name`, `telemetry.distro.version`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version` | Beyla identity (resource) | not mapped |

**CLIENT** agent `SELECT` ↔ Beyla `SELECT catalog.products`: agreed metric keys 55% / values 92%; mapped (renames applied, Beyla identity keys left out) keys 76% / values 92%

| Agent attribute | Agent value | Beyla | Class | Note |
|---|---|---|---|---|
| `resource.host.name` | `main-pc` | `main-pc` | same |  |
| `resource.os.description` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | `Ubuntu 24.04.5 LTS (Noble Numbat) (Linux main-pc 6.6.87.2-microsoft…` | same |  |
| `resource.os.type` | `linux` | `linux` | same |  |
| `resource.process.command_args` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.executable.name` | `pc-agent` | `pc-baseline` | volatile |  |
| `resource.process.executable.path` | `/opt/perf/bin/pc-agent` | `/opt/perf/bin/pc-baseline` | volatile |  |
| `resource.process.owner` | `al` | `al` | same |  |
| `resource.process.pid` | `13808` | – | missing |  |
| `resource.process.runtime.description` | `go version go1.27.1 linux/amd64` | `go version go1.27.1 linux/amd64` | same |  |
| `resource.process.runtime.name` | `go` | `go` | same |  |
| `resource.process.runtime.version` | `go1.27.1` | `go1.27.1` | same |  |
| `resource.service.name` | `product-catalog` | `product-catalog` | same |  |
| `span.db.namespace` | `astronomy_db` | – | missing |  |
| `span.db.operation.name` | `SELECT` | `SELECT` | same |  |
| `span.db.query.text` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` | `SELECT p.id, p.name, p.description, p.picture, p.price_currency_cod…` | same |  |
| `span.db.system.name` | `postgresql` | `postgresql` | same |  |
| `span.network.transport` | `tcp` | – | missing |  |
| `span.server.address` | `127.0.0.1` | `127.0.0.1` | same |  |
| `span.server.port` | `5432` | `0` | differs |  |
| – | – | `span.db.collection.name` = `catalog.products` | Beyla only | |
| – | – | `span.service.peer.name` = `127.0.0.1` | Beyla only | |
| – | – | `host.id`, `otel.scope.name`, `service.instance.id`, `telemetry.distro.name`, `telemetry.distro.version`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version` | Beyla identity (resource) | not mapped |
