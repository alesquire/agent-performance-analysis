### Similarity by meaning (no renaming; equal meaning = equal key)

| Request | Spans OTel / DD | Keys, matched spans | Values, matched spans | Keys, all spans (unmatched = 0) |
|---|---|---|---|---|
| `/` | 1 / 3 | 87% | 100% | 29% |
| `/owners/find` | 1 / 3 | 87% | 100% | 29% |
| `/owners` | 8 / 8 | 75% | 100% | 45% |
| `/owners` | 6 / 7 | 77% | 100% | 48% |
| `/owners/1` | 11 / 9 | 79% | 100% | 43% |
| `/owners/7` | 11 / 9 | 79% | 100% | 43% |
| `/vets.html` | 1 / 3 | 87% | 100% | 29% |
| **mean** | 5.6 / 6.0 | **81%** | **100%** | **38%** |

**Process level (once per process)**: keys 53%, values 100% (OTel resource 19 keys vs Datadog process information 10 keys).

### Volume per request (span attributes; process information per export batch)

| Request | Spans OTel / DD | Attributes OTel / DD / DD w/o internal | Bytes OTel / DD / DD w/o internal |
|---|---|---|---|
| `/` | 1 / 3 | 14 / 58 / 28 | 298 / 1,478 / 566 |
| `/owners/find` | 1 / 3 | 14 / 58 / 28 | 320 / 1,544 / 609 |
| `/owners` | 8 / 8 | 58 / 146 / 73 | 1,815 / 4,173 / 1,696 |
| `/owners` | 6 / 7 | 47 / 128 / 63 | 1,521 / 3,830 / 1,459 |
| `/owners/1` | 11 / 9 | 64 / 155 / 76 | 2,280 / 4,613 / 1,754 |
| `/owners/7` | 11 / 9 | 64 / 157 / 76 | 2,280 / 4,828 / 1,754 |
| `/vets.html` | 1 / 3 | 14 / 56 / 28 | 316 / 1,308 / 598 |
| **mean** | 5.6 / 6.0 | 39 / 108 / 53 | 1,261 / 3,111 / 1,205 |
| process info per batch | – | 19 / 10 | 756 / 436 |

### Equivalents used (OTel key → Datadog key, values agree?)

- **jdbc**: `db.name` → `db.namespace` ✅; `db.operation` → `db.operation.name` ✅; `db.statement` → `dd.span.Resource` ✅; `db.system` → `db.system.name` ✅; `db.user` → `db.user` ✅; `thread.id` → `thread.id`; `thread.name` → `thread.name`
- **repository**: `code.function` → `dd.span.Resource` ✅; `code.namespace` → `dd.span.Resource` ✅; `thread.id` → `thread.id`; `thread.name` → `thread.name`
- **server**: `client.address` → `peer.ipv4` ✅; `http.request.method` → `http.request.method` ✅; `http.response.status_code` → `http.response.status_code` ✅; `http.route` → `http.route` ✅; `network.peer.address` → `peer.ipv4` ✅; `network.peer.port` → `peer.port`; `server.address` → `http.hostname` ✅; `server.port` → `url.full` ✅; `thread.id` → `thread.id`; `thread.name` → `thread.name`; `url.path` → `servlet.path` ✅; `url.query` → `http.query.string` ✅; `url.scheme` → `url.full` ✅; `user_agent.original` → `user_agent.original` ✅
- **process**: `host.name` → `_dd.tracer_host` ✅; `process.command_args` → `_dd.tags.process`; `process.executable.path` → `_dd.tags.process`; `process.pid` → `process.pid`; `process.runtime.version` → `process.runtime.version` ✅; `service.instance.id` → `runtime-id`; `service.name` → `service.name` ✅; `telemetry.sdk.language` → `telemetry.sdk.language` ✅; `telemetry.sdk.name` → `telemetry.sdk.name`; `telemetry.sdk.version` → `telemetry.sdk.version`

### OTel keys without a Datadog equivalent

- **jdbc**: `db.connection_string`, `db.sql.table`
- **process**: `host.arch`, `os.description`, `os.type`, `os.version`, `process.runtime.description`, `process.runtime.name`, `service.version`, `telemetry.distro.name`, `telemetry.distro.version`
- **server**: `network.protocol.version`

### Datadog keys without an OTel equivalent (internal tags excluded)

- **jdbc**: `db.client.connection.pool.name`, `service.name`
- **process**: 
- **server**: `servlet.context`
