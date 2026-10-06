#### Request `GET /api/owners/{owner_id}`: key similarity 91.4%, value similarity 100.0%

| # | Span (kind, name) | Agent | Native | Keys | Values |
|---|---|---|---|---|---|
| 1 | SERVER GET /api/owners/{owner_id} | ✅ | ✅ | 95% | 100% |
| 2 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT connect | ✅ | ✅ | 91% | 100% |
| 3 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT | ✅ | ✅ | 92% | 100% |
| 4 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT BEGIN; | ✅ | ✅ | 92% | 100% |
| 5 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT | ✅ | ✅ | 92% | 100% |
| 6 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT | ✅ | ✅ | 92% | 100% |
| 7 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT | ✅ | ✅ | 92% | 100% |
| 8 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT | ✅ | ✅ | 92% | 100% |
| 9 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT | ✅ | ✅ | 92% | 100% |
| 10 | &nbsp;&nbsp;&nbsp;&nbsp;INTERNAL GET /api/owners/{owner_id} http send | ✅ | ✅ | 88% | 100% |
| 11 | &nbsp;&nbsp;&nbsp;&nbsp;INTERNAL GET /api/owners/{owner_id} http send | ✅ | ✅ | 86% | 100% |
| 12 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT ROLLBACK; | ✅ | ✅ | 92% | 100% |

**Resource attributes** (identical on every span of the process):

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `service.instance.id` | `<uuid>` | `<uuid>` | ➖ volatile (value not compared) |
| `service.name` | `petclinic-py` | `petclinic-py` | ✅ same |
| `telemetry.auto.version` | `0.66b0` |  | ❌ **agent only** |
| `telemetry.sdk.language` | `python` | `python` | ✅ same |
| `telemetry.sdk.name` | `opentelemetry` | `opentelemetry` | ✅ same |
| `telemetry.sdk.version` | `1.45.0` | `1.45.0` | ✅ same |

**Span 1: SERVER GET /api/owners/{owner_id}**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `http.flavor` | `1.1` | `1.1` | ✅ same |
| `http.host` | `127.0.0.1:8080` | `127.0.0.1:8080` | ✅ same |
| `http.method` | `GET` | `GET` | ✅ same |
| `http.route` | `/api/owners/{owner_id}` | `/api/owners/{owner_id}` | ✅ same |
| `http.scheme` | `http` | `http` | ✅ same |
| `http.server_name` | `127.0.0.1:8080` | `127.0.0.1:8080` | ✅ same |
| `http.status_code` | `200` | `200` | ✅ same |
| `http.target` | `/api/owners/1` | `/api/owners/1` | ✅ same |
| `http.url` | `http://127.0.0.1:8080/api/owners/1` | `http://127.0.0.1:8080/api/owners/1` | ✅ same |
| `http.user_agent` | `trace-capture` | `trace-capture` | ✅ same |
| `net.host.port` | `8080` | `8080` | ➖ volatile (value not compared) |
| `net.peer.ip` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `net.peer.port` | `47968` | `47878` | ➖ volatile (value not compared) |

**Span 2: CLIENT connect**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.name` | `petclinic` | `petclinic` | ✅ same |
| `db.system` | `postgresql` | `postgresql` | ✅ same |
| `db.user` | `petclinic` | `petclinic` | ✅ same |
| `net.peer.name` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `net.peer.port` | `5432` | `5432` | ➖ volatile (value not compared) |

**Span 3: CLIENT SELECT**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.name` | `petclinic` | `petclinic` | ✅ same |
| `db.operation` | `SELECT` | `SELECT` | ✅ same |
| `db.statement` | `SELECT owners.id AS owners_id, owners.first_name AS owners_first_na…` | `SELECT owners.id AS owners_id, owners.first_name AS owners_first_na…` | ✅ same |
| `db.system` | `postgresql` | `postgresql` | ✅ same |
| `db.user` | `petclinic` | `petclinic` | ✅ same |
| `net.peer.name` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `net.peer.port` | `5432` | `5432` | ➖ volatile (value not compared) |

**Span 4: CLIENT BEGIN;**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.name` | `petclinic` | `petclinic` | ✅ same |
| `db.statement` | `BEGIN;` | `BEGIN;` | ✅ same |
| `db.system` | `postgresql` | `postgresql` | ✅ same |
| `db.user` | `petclinic` | `petclinic` | ✅ same |
| `net.peer.name` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `net.peer.port` | `5432` | `5432` | ➖ volatile (value not compared) |
| `net.transport` | `ip_tcp` | `ip_tcp` | ✅ same |

**Span 10: INTERNAL GET /api/owners/{owner_id} http send**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `asgi.event.type` | `http.response.start` | `http.response.start` | ✅ same |
| `http.status_code` | `200` | `200` | ✅ same |

**Span 12: CLIENT ROLLBACK;**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.name` | `petclinic` | `petclinic` | ✅ same |
| `db.statement` | `ROLLBACK;` | `ROLLBACK;` | ✅ same |
| `db.system` | `postgresql` | `postgresql` | ✅ same |
| `db.user` | `petclinic` | `petclinic` | ✅ same |
| `net.peer.name` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `net.peer.port` | `5432` | `5432` | ➖ volatile (value not compared) |
| `net.transport` | `ip_tcp` | `ip_tcp` | ✅ same |
