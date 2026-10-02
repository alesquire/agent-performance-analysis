#### Request `GET /owners/1`: key similarity 98.7%, value similarity 94.7%

| # | Span (kind, name) | Agent | Native | Keys | Values |
|---|---|---|---|---|---|
| 1 | SERVER GET /owners/{ownerId} | ✅ | ✅ | 100% | 96% |
| 2 | &nbsp;&nbsp;&nbsp;&nbsp;INTERNAL OwnerRepository.findById | ✅ | ✅ | 100% | 94% |
| 3 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Session.find org.springframework.samples.petclinic.owner.Owner | ✅ | ✅ | 100% | 94% |
| 4 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid> | ✅ | ✅ | 96% | 95% |
| 5 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid>.visits | ✅ | ✅ | 96% | 95% |
| 6 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Transaction.commit | ✅ | ✅ | 100% | 94% |
| 7 | &nbsp;&nbsp;&nbsp;&nbsp;INTERNAL OwnerRepository.findById | ✅ | ✅ | 100% | 94% |
| 8 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Session.find org.springframework.samples.petclinic.owner.Owner | ✅ | ✅ | 100% | 94% |
| 9 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid> | ✅ | ✅ | 96% | 95% |
| 10 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT <uuid>.visits | ✅ | ✅ | 96% | 95% |
| 11 | &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;INTERNAL Transaction.commit | ✅ | ✅ | 100% | 94% |

**Resource attributes** (identical on every span of the process):

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `host.arch` | `amd64` | `amd64` | ✅ same |
| `host.name` | `main-pc` | `main-pc` | ✅ same |
| `os.description` | `Linux 6.6.87.2-microsoft-standard-WSL2` | `Linux 6.6.87.2-microsoft-standard-WSL2` | ✅ same |
| `os.type` | `linux` | `linux` | ✅ same |
| `os.version` | `6.6.87.2-microsoft-standard-WSL2` | `6.6.87.2-microsoft-standard-WSL2` | ✅ same |
| `process.command_args` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java -Xms1g -Xmx1g -Dserver.…` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java -Xms1g -Xmx1g -Dserver.…` | ➖ volatile (value not compared) |
| `process.executable.path` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java` | `/usr/lib/jvm/java-25-openjdk-amd64/bin/java` | ✅ same |
| `process.pid` | `384` | `1558` | ➖ volatile (value not compared) |
| `process.runtime.description` | `Ubuntu OpenJDK 64-Bit Server VM 25.0.4.1+1-1-24.04.4-Ubuntu` | `Ubuntu OpenJDK 64-Bit Server VM 25.0.4.1+1-1-24.04.4-Ubuntu` | ✅ same |
| `process.runtime.name` | `OpenJDK Runtime Environment` | `OpenJDK Runtime Environment` | ✅ same |
| `process.runtime.version` | `25.0.4.1+1-1-24.04.4-Ubuntu` | `25.0.4.1+1-1-24.04.4-Ubuntu` | ✅ same |
| `service.instance.id` | `<uuid>` | `<uuid>` | ➖ volatile (value not compared) |
| `service.name` | `petclinic` | `petclinic` | ✅ same |
| `service.version` | `4.0.0-SNAPSHOT` | `4.0.0-SNAPSHOT` | ✅ same |
| `telemetry.distro.name` | `opentelemetry-java-instrumentation` | `opentelemetry-spring-boot-starter` | ⚠️ **different value** |
| `telemetry.distro.version` | `2.31.1` | `2.31.1` | ✅ same |
| `telemetry.sdk.language` | `java` | `java` | ✅ same |
| `telemetry.sdk.name` | `opentelemetry` | `opentelemetry` | ✅ same |
| `telemetry.sdk.version` | `1.65.0` | `1.65.0` | ✅ same |

**Span 1: SERVER GET /owners/{ownerId}**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `client.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `http.request.method` | `GET` | `GET` | ✅ same |
| `http.response.status_code` | `200` | `200` | ✅ same |
| `http.route` | `/owners/{ownerId}` | `/owners/{ownerId}` | ✅ same |
| `network.peer.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `network.peer.port` | `45184` | `47846` | ➖ volatile (value not compared) |
| `network.protocol.version` | `1.1` | `1.1` | ✅ same |
| `server.address` | `127.0.0.1` | `127.0.0.1` | ✅ same |
| `server.port` | `8080` | `8080` | ✅ same |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |
| `url.path` | `/owners/1` | `/owners/1` | ✅ same |
| `url.scheme` | `http` | `http` | ✅ same |
| `user_agent.original` | `trace-capture` | `trace-capture` | ✅ same |

**Span 2: INTERNAL OwnerRepository.findById**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `code.function` | `findById` | `findById` | ✅ same |
| `code.namespace` | `org.springframework.samples.petclinic.owner.OwnerRepository` | `org.springframework.samples.petclinic.owner.OwnerRepository` | ✅ same |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 3: INTERNAL Session.find org.springframework.samples.petclinic.owner.Owner**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 4: CLIENT SELECT <uuid>**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.connection_string` | `h2:mem:` | `h2:mem:` | ✅ same |
| `db.name` | `<uuid>` | `<uuid>` | ✅ same |
| `db.operation` | `SELECT` | `SELECT` | ✅ same |
| `db.statement` | `select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_nam…` | `select o1_0.id,o1_0.address,o1_0.city,o1_0.first_name,o1_0.last_nam…` | ✅ same |
| `db.system` | `h2` | `h2` | ✅ same |
| `db.user` | `sa` |  | ❌ **agent only** |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 5: CLIENT SELECT <uuid>.visits**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `db.connection_string` | `h2:mem:` | `h2:mem:` | ✅ same |
| `db.name` | `<uuid>` | `<uuid>` | ✅ same |
| `db.operation` | `SELECT` | `SELECT` | ✅ same |
| `db.sql.table` | `visits` | `visits` | ✅ same |
| `db.statement` | `select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from vi…` | `select v1_0.pet_id,v1_0.id,v1_0.visit_date,v1_0.description from vi…` | ✅ same |
| `db.system` | `h2` | `h2` | ✅ same |
| `db.user` | `sa` |  | ❌ **agent only** |
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |

**Span 6: INTERNAL Transaction.commit**: span attributes

| Attribute | Agent | Native | Comparison |
|---|---|---|---|
| `thread.id` | `111` | `114` | ➖ volatile (value not compared) |
| `thread.name` | `http-nio-8080-exec-46` | `http-nio-8080-exec-51` | ➖ volatile (value not compared) |
