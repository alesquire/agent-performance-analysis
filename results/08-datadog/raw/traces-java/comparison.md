| Request | OTel spans | Datadog spans | Keys (all) | Values (all) | Keys (w/o DD internal) | Values (w/o DD internal) |
|---|---|---|---|---|---|---|
| `/` | 1 | 3 | 7% | 22% | 9% | 22% |
| `/owners/find` | 1 | 3 | 7% | 22% | 9% | 22% |
| `/owners` | 8 | 8 | 12% | 24% | 15% | 24% |
| `/owners` | 6 | 7 | 12% | 26% | 16% | 26% |
| `/owners/1` | 11 | 9 | 11% | 22% | 14% | 22% |
| `/owners/7` | 11 | 9 | 11% | 22% | 14% | 22% |
| `/vets.html` | 1 | 3 | 7% | 22% | 9% | 22% |
| **mean** | 5.6 | 6.0 | **9%** | **23%** | **12%** | **23%** |

Roles per request (OTel → Datadog):

- `/`: {'server': 1} → {'controller': 1, 'render': 1, 'server': 1}
- `/owners/find`: {'server': 1} → {'controller': 1, 'render': 1, 'server': 1}
- `/owners`: {'hibernate': 2, 'jdbc': 4, 'repository': 1, 'server': 1} → {'controller': 1, 'jdbc': 4, 'render': 1, 'repository': 1, 'server': 1}
- `/owners`: {'hibernate': 1, 'jdbc': 3, 'repository': 1, 'server': 1} → {'controller': 1, 'jdbc': 3, 'render': 1, 'repository': 1, 'server': 1}
- `/owners/1`: {'hibernate': 4, 'jdbc': 4, 'repository': 2, 'server': 1} → {'controller': 1, 'jdbc': 4, 'render': 1, 'repository': 2, 'server': 1}
- `/owners/7`: {'hibernate': 4, 'jdbc': 4, 'repository': 2, 'server': 1} → {'controller': 1, 'jdbc': 4, 'render': 1, 'repository': 2, 'server': 1}
- `/vets.html`: {'server': 1} → {'controller': 1, 'render': 1, 'server': 1}

Common keys per matched role (w/o DD internal), times seen:

- jdbc: `db.user`, `process.runtime.version`, `service.name`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version`, `thread.id`, `thread.name`
- repository: `process.runtime.version`, `service.name`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version`, `thread.id`, `thread.name`
- server: `http.request.method`, `http.response.status_code`, `http.route`, `process.pid`, `process.runtime.version`, `service.name`, `telemetry.sdk.language`, `telemetry.sdk.name`, `telemetry.sdk.version`, `thread.id`, `thread.name`, `user_agent.original`
