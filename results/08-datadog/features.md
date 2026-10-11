# Datadog and Dynatrace agents: how they inject, and do our services fit

*Research for task 08, 2026-10-10. Versions checked on the registries that day.*

## 1. In brief

| | Datadog | Dynatrace |
|---|---|---|
| Verdict | **Feasible for all four services** | **Works (Java checked)**, but only the app-only agent runs in WSL2 and it **keeps ≈ 1,000 traces / min per process** (0.33% at 60% load) |
| Injection | Same mechanism as OTel in each language: Java `-javaagent`, .NET CLR profiler, Python `ddtrace-run`, Go **compile-time** (Orchestrion) | One mechanism for all: `LD_PRELOAD=liboneagentproc.so` loads the language module into the process at start, **Go included (at run time, no rebuild)** |
| Where traces go | Local Datadog Agent on `:8126` (msgpack). Our sink: collector `datadog` receiver → `nop`; real Datadog Agent with no backend once at 60% | The Dynatrace tenant (proprietary protocol, no local sink), via the Windows-host proxy |
| Main risks | Spring Boot 4 not listed as supported; .NET has no EF Core spans (span tree smaller than OTel's) | Sampling (measured, §4); Go 1.27 not yet listed; asyncpg not listed |

## 2. Our services

| Service | Stack (tasks 01–06) | OTel spans per request |
|---|---|---|
| Java | Spring PetClinic, **Spring Boot 4.1 / Spring 7**, Tomcat, JPA/Hibernate, H2, **JDK 25** | 6.15 (Tomcat, Spring MVC route, Spring Data, Hibernate, JDBC) |
| Go | OTel demo product catalog, gRPC server, `database/sql` + `lib/pq`, PostgreSQL, **Go 1.27.1**, CGO on | 2 (gRPC server + `SELECT`) |
| .NET | PetClinic REST, **.NET 10**, ASP.NET Core MVC, EF Core 10, Microsoft.Data.Sqlite | 13.7 |
| Python | PetClinic, **Python 3.14**, FastAPI, SQLAlchemy async, asyncpg, gunicorn + uvicorn workers | 10.9 (fastapi + asgi, sqlalchemy, asyncpg) |

## 3. Datadog

| | Java | Go | .NET | Python |
|---|---|---|---|---|
| Package (latest) | `dd-java-agent` **1.67.1** (Maven Central) | **Orchestrion v1.13.1** + `dd-trace-go/v2` **v2.11.1** | `Datadog.Trace.Bundle` / tracer home **3.55.1** | `ddtrace` **4.15.6** (PyPI) |
| Injection | `-javaagent:dd-java-agent.jar` (ByteBuddy rewriting at class load, like OTel) | **Build time**: `orchestrion pin`, then `orchestrion go build` (or `-toolexec`); rewrites calls to gRPC / `database/sql` and starts the tracer in `main` | CLR profiler env vars (`CORECLR_ENABLE_PROFILING=1`, `CORECLR_PROFILER`, `…_PATH`), like OTel .NET auto | `ddtrace-run gunicorn …` (sitecustomize + monkey-patching, like `opentelemetry-instrument`) |
| Runtime support | JDK 18–26 GA → **JDK 25 OK** | two latest Go releases → **1.27 expected OK** | **.NET 10 GA** (≥ 3.31.0) | **3.14 OK** (`requires_python <3.15`, classifier 3.14) |
| Our libraries | Tomcat ✅, Spring MVC ✅, JDBC ✅ (H2), Hibernate ✅. **Spring Boot listed only 1.5–3.x**; the Spring MVC instrumentation's version check is open-ended (`[6,)`), tested on Boot 3 → expected to work, **verify by trace** | gRPC ✅, `database/sql` ✅ (any driver, so `lib/pq`) | ASP.NET Core ✅, **Microsoft.Data.Sqlite ✅ (ADO.NET)**; **EF Core: no integration** (OTel had EF Core spans) | FastAPI ✅ / Starlette ✅, asyncpg ✅ (auto); **SQLAlchemy only if patched explicitly** (`DD_PATCH_MODULES=sqlalchemy:true`); gunicorn: works with `ddtrace-run` (fork-safe) |
| Expected span tree vs OTel | Extra spans possible (`spring.handler`, view render, Hibernate session / transaction) → switch off to match | Same 2 spans expected | **Fewer spans** (no EF Core layer) → report span count, can't add | No asgi `http send` spans; sqlalchemy optional → match by enabling / disabling |

**Configuration "equalized to OTel"** (user decision): `DD_TRACE_SAMPLE_RATE=1`, `DD_RUNTIME_METRICS_ENABLED=false`,
`DD_INSTRUMENTATION_TELEMETRY_ENABLED=false`, `DD_PROFILING_ENABLED=false`, `DD_APPSEC_ENABLED=false`,
`DD_DATA_STREAMS_ENABLED=false`, `DD_REMOTE_CONFIGURATION_ENABLED=false`, client-side stats off
(`DD_TRACE_STATS_COMPUTATION_ENABLED=false`), log injection off; per-integration switches
(`DD_TRACE_<INTEGRATION>_ENABLED`, `DD_INTEGRATION_<NAME>_ENABLED`) to get the same span tree as OTel.

**Export path.** Tracers send msgpack (`/v0.4/traces` or `/v0.5/traces`) to `localhost:8126` every ~1 s.

- **Main runs: otelcol-contrib 0.162.0 `datadog` receiver → nop exporter.** The receiver is alpha, but it accepts
  v0.3–v0.7 traces. It is the same dummy collector and the same vCPUs as in tasks 01–06; its spans can be dumped, which
  gives the trace comparison.
- **One level with the real Datadog Agent** (`datadog-agent` deb): fake API key, intake URLs pointing to a local
  black hole, host checks off. It shows the agent's own host CPU and RAM (trace-agent: normalization, stats,
  obfuscation).

**Alternative not used:** Datadog Single-Step Instrumentation injects the same libraries host-wide through an
`LD_PRELOAD` injector (Java / .NET / Python / Node, not Go). The tracer libraries are the same, so the per-process cost
is the same.

## 4. Dynatrace

| | Java | Go | .NET | Python |
|---|---|---|---|---|
| Runtime support | Java 25 since OneAgent 1.321 | **Go 1.24–1.26 listed (1.26 since 1.335); 1.27 not yet listed** ("newer versions via external metadata") | .NET 10 since 1.325 | Python 3.8–3.14 (3.14 since 1.329), CPython only, no free-threaded builds |
| Injection | `LD_PRELOAD` → Java code module (JVMTI agent) | `LD_PRELOAD` → **patches the Go binary at run time** (64-bit x86; static and dynamic binaries; not `CGO_ENABLED=0` + `-buildmode=pie`; ours is CGO on → OK) | `LD_PRELOAD` → CLR profiler | `LD_PRELOAD` → Python code module ("Monitor Python" switch in the tenant) |
| Our libraries | Spring, Tomcat, JDBC: standard coverage | gRPC 1.17–1.83 ✅, `database/sql` ✅ | ASP.NET Core ✅, ADO.NET ✅ | FastAPI 0.44+ ✅ (async since 1.331), SQLAlchemy 1.1+ ✅, **asyncpg not listed** |

**Deployment in our VM.**

- **Full-stack OneAgent is not supported in WSL2**: WSL2 counts as a container.
- **The app-only agent works**: download the PaaS code modules with a PaaS token
  (`/api/v1/deployment/installer/agent/unix/paas/latest`), then start each service with
  `LD_PRELOAD=/opt/dynatrace/oneagent/agent/lib64/liboneagentproc.so`.
- **Connectivity.** The agent connects to the tenant at start and keeps the connection. It goes through
  `DT_PROXY` = the proxy on the Windows host, so the VM stays in NAT mode.
- **No local sink.** The protocol is proprietary. Trace content is compared in the tenant (distributed traces UI or
  API), and export cost includes compression and TLS to the internet.

**Java feasibility check (2026-10-10, agent 1.347.53, trial tenant):**

| Check | Result |
|---|---|
| Injection | ✅ `LD_PRELOAD` app-only agent loads into the JVM, connects in FULL mode; Tomcat and H2 services detected |
| Connectivity | ✅ direct from the VM in NAT mode once the host VPN is off (the VPN captured the WSL subnet); no proxy needed |
| Every request instrumented | ✅ `traces.processed` = requests sent (1,548,000 per 5 min at 5,160 req/s) |
| **Traces kept** | **Adaptive Traffic Management (head sampling): ≈ 1,000 traces / min per process at steady state** (≈ 2,100 / min in the first ~10 min); at 5,160 req/s = **0.33%**, at 200 req/s ≈ 16%. Not raised within 25 min; "1,000" is ATM's default target, not a hard cap |
| Request metrics | estimates under sampling: +2…+5% vs requests sent per minute |
| Where traces are | classic trace store (PurePaths), not Grail: the new Distributed Tracing app and `fetch spans` are empty; the classic view shows them |
| Extras on by default | CPU sampling profiler, allocation profiling, JVM / JMX metrics, AppSec capability, live debugger |

**Consequence:** Dynatrace can only be measured "as shipped": every request instrumented, ≈ 1,000 traces per minute
exported. That is not the "every request traced" upper bound used for OTel and Datadog; the kept share must be
reported with every result.

**Extras that can be switched off** (Settings API, `builtin:oneagent.features`, environment scope; all on by default):
CPU sampling (`AMBIENT_SAMPLING_CAPTURING`, `JAVA_AMBIENT_SAMPLING_THREAD_MONITORING`), allocation profiling
(`JAVA_ALLOCATION_PROFILING_FORCIBLE`), live debugger (`JAVA_LIVEDEBUGGER`), JVM / extension metrics
(`SENSOR_JAVA_METRICS`, `JAVA_METRIC_EXTENSIONS_FORCIBLE`), software-component reporting for vulnerability analytics
(`JAVA_CASP_*`); .NET / Go / Python have their own keys.

**Open for Go / Python:** Go 1.27 (not yet in the documented list), asyncpg (not listed).

## 5. Consequences for the plan

| Language | Datadog | Dynatrace |
|---|---|---|
| Java (first) | dd-java-agent 1.67.1; confirm Spring Boot 4 spans; switch off extra spans | app-only + proxy; sampling check |
| Go | rebuild with Orchestrion (Go 1.27.1, same flags); 2 spans expected | Go 1.27 support check |
| .NET | tracer 3.55.1; fewer spans (no EF Core): reported, not equalized | app-only |
| Python | ddtrace 4.15.6; enable sqlalchemy patch to match OTel tree | asyncpg coverage check |

Before each language: the user's re-test rule. Baseline + OTel agent at 60%; if they are close to the earlier task,
reuse its figures.

## Sources
- Datadog compatibility: [Java](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/),
  [Go](https://docs.datadoghq.com/tracing/trace_collection/compatibility/go/),
  [.NET](https://docs.datadoghq.com/tracing/trace_collection/compatibility/dotnet-core/),
  [Python](https://docs.datadoghq.com/tracing/trace_collection/compatibility/python/);
  [Orchestrion setup](https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/go/);
  [dd-trace-java Spring MVC 6 module](https://github.com/DataDog/dd-trace-java/blob/master/dd-java-agent/instrumentation/spring/spring-webmvc/spring-webmvc-6.0/build.gradle);
  [ddtrace 4.x release notes](https://github.com/DataDog/dd-trace-py/releases)
- [Collector datadog receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/receiver/datadogreceiver/README.md)
- Dynatrace: [Python](https://docs.dynatrace.com/docs/ingest-from/technology-support/application-software/python),
  [Go](https://docs.dynatrace.com/docs/ingest-from/technology-support/application-software/go),
  [supported Go versions](https://docs.dynatrace.com/docs/ingest-from/technology-support/application-software/go/support/supported-go-versions),
  [Go limitations](https://docs.dynatrace.com/docs/ingest-from/technology-support/application-software/go/support/go-known-limitations),
  [JVMs](https://docs.dynatrace.com/docs/ingest-from/technology-support/application-software/java/support-for-jvms),
  [.NET](https://docs.dynatrace.com/docs/ingest-from/technology-support/application-software/dotnet),
  [new technology support](https://docs.dynatrace.com/docs/whats-new/technology),
  [app-only monitoring](https://docs.dynatrace.com/docs/ingest-from/setup-on-container-platforms/docker/set-up-oneagent-on-containers-for-application-only-monitoring),
  [PaaS download API](https://docs.dynatrace.com/docs/dynatrace-api/environment-api/deployment/oneagent/download-oneagent-latest),
  [Adaptive Traffic Management](https://docs.dynatrace.com/docs/ingest-from/dynatrace-oneagent/adaptive-traffic-management/adaptive-traffic-management-concepts),
  [WSL2 answer (community)](https://community.dynatrace.com/t5/Open-Q-A/Dynatrace-agent-on-WSL2/m-p/198930)
