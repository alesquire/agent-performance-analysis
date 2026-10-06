# Test environment setup: baseline vs native OpenTelemetry vs zero-code agent (Python)

Task: [plan/05-python/task.md](../../plan/05-python/task.md). Status: [plan/05-python/status.md](../../plan/05-python/status.md).
Earlier studies: [01-java-agent](../01-java-agent/setup.md), [02-dontet](../02-dontet/setup.md), [03-java-native](../03-java-native/setup.md), [04-golang](../04-golang/setup.md) (same three-variant design).

Python's "agent" is `opentelemetry-instrument`: a launcher that loads the OpenTelemetry SDK and **monkey-patches** the libraries at interpreter start, without code changes. This task compares three variants of the same Python service, a PetClinic REST API written for this study (§1):

| Variant | Code | Virtual environment | Tracing |
|---|---|---|---|
| `baseline` | branch `main` of [`petclinic-py`](../../petclinic-py) | `requirements/base.txt` | none |
| `native` | branch `native`: baseline + `petclinic/otel.py` (§2.2) | `requirements/native.txt` | SDK set up in the code, instrumentation libraries applied explicitly |
| `agent` | branch `main`: **the same code as baseline** | `requirements/agent.txt` | `opentelemetry-instrument gunicorn …`: SDK + instrumentations loaded by the launcher (§2.1) |

`native` and `agent` use the **same instrumentation libraries** (FastAPI, SQLAlchemy, asyncpg from opentelemetry-python-contrib 0.66b0), the same SDK (1.45.0) and the same `OTEL_*` settings. Their traces are identical except for one resource attribute (§3). This is the Java situation of task 03 (same library, different delivery), not the Go one of task 04 (different code).

The test environment follows tasks 03–04: an open-model k6 load, separate vCPUs per component, PostgreSQL in the VM on its own vCPUs, the same host tuning, a new WSL distro (§5–§7).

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
skinparam ComponentBackgroundColor #ffffff

package "branch main (no OpenTelemetry)" as srcb #f7f6f3 {
  component "petclinic/main.py · models.py · schemas.py · db.py\nFastAPI routes · SQLAlchemy 2.0 async · asyncpg" as mainb
}
package "branch native" as srcn #f7f6f3 {
  component "main.py (+2 lines)" as mainn
  component "otel.py: init_tracing()\nTracerProvider + BatchSpanProcessor + OTLP exporter\nFastAPIInstrumentor.instrument_app(app)\nSQLAlchemyInstrumentor().instrument(engine)\nAsyncPGInstrumentor().instrument()" as otelpy
}
package "opentelemetry-instrument (opentelemetry-distro 0.66b0)" as agent #eef5fc {
  component "sitecustomize (runs at interpreter start\nin the gunicorn master, before the fork)\nSDK from OTEL_* · entry points 'opentelemetry_instrumentor'" as sc
  component "13 instrumentors installed by opentelemetry-bootstrap\n3 enabled: fastapi · sqlalchemy · asyncpg\n10 disabled (OTEL_PYTHON_DISABLED_INSTRUMENTATIONS)" as inst
}
package "same libraries in native and agent" as libs #f7f6f3 {
  component "opentelemetry-sdk 1.45.0\nBatchSpanProcessor (5 s / 512)\nOTLP http/protobuf exporter" as sdk
  component "contrib 0.66b0: instrumentation-fastapi (+asgi)\ninstrumentation-sqlalchemy · instrumentation-asyncpg" as contrib
}
mainn --> otelpy
otelpy ..> sdk
otelpy ..> contrib
sc --> inst
inst ..> contrib
sc ..> sdk
mainb ..> sc : agent: same code,\nlauncher in front of gunicorn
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
  node "WSL2 VM Ubuntu-24.04-py · 16 vCPUs (vmmemWSL pinned to one thread per core) · 16 GB · NAT" as vm {
    component "k6 v2.3.0\nHTTP/1.1, open model\nvCPU 7-13" as k6
    component "PetClinic (Python 3.14.8)\ngunicorn master + 4 uvicorn workers\nbaseline | native | agent\nvCPU 0-3" as app
    component "PostgreSQL 18.6\npetclinic DB (spring-petclinic-rest data)\nvCPU 4-5" as pg
    component "otelcol 0.162.0\nOTLP in → nop\nvCPU 6" as col
    component "sampler.py (1 Hz)\ncgroup CPU / memory,\nΣ RSS, Σ PSS of all app processes\nvCPU 14-15" as smp
  }
}
k6 --> app : HTTP GET, 6 read endpoints\n(task 02 mix)
k6 -[hidden]-> app
app --> pg : asyncpg, SQLAlchemy pool\n(5 + 10 per worker)
app --> col : OTLP http/protobuf\n(traced variants)
smp ..> app
smp ..> pg
smp ..> k6
@enduml
```

## 1. The service and the baseline

There is no maintained Python PetClinic (interview, status.md): [python-petclinic-microservices](https://github.com/abhishek70/python-petclinic-microservices) is a small FastAPI demo, and [DjangoPetClinic](https://github.com/mmennis/DjangoPetClinic) is from the Django 1.x era and renders HTML. The service is therefore a **port of [spring-petclinic-rest](https://github.com/spring-petclinic/spring-petclinic-rest)** (commit `afc8fc1`, 2026-10-04), written for this study in the local repository [`petclinic-py`](../../petclinic-py):

- **API:** the read endpoints of spring-petclinic-rest's `openapi.yml` under `/api`: owners (all, by id, `?lastName=`), pets, pet types, vets, specialties, visits; plus `/api/owners/*/lastname/{lastName}` of the older API, which the task 02 k6 mix uses. JSON bodies follow the OpenAPI schemas (camelCase, nested pets → type + visits, vets → specialties). Unknown ids return 404.
- **Database:** spring-petclinic-rest's `db/postgres/schema.sql` + `data.sql` (10 owners, 13 pets, 4 visits, 6 vets, 3 specialties, 6 pet types: the data of tasks 01–02) in PostgreSQL 18.6.
- **Stack:** FastAPI 0.142.2 (Pydantic 2.13 response models), SQLAlchemy 2.0.54 ORM with the async engine and the asyncpg 0.31 driver, gunicorn 26.2 with 4 `uvicorn_worker.UvicornWorker` workers (uvicorn 0.54, uvloop + httptools from `uvicorn[standard]`).
- **Per request:** a session from the pool (`BEGIN`), 1–3 SELECTs, `ROLLBACK` at the end of the read-only session. Relations are loaded eagerly like the JPA mapping of spring-petclinic-rest: owner → pets (`selectinload`) → type (`joinedload`) + visits (`selectinload`); vet → specialties (`selectinload`).
- **No access log** (gunicorn's default); warnings and errors go to `bench-app.log`.

Why 4 worker processes: a Python process executes Python code on one core at a time (GIL). With 4 workers the app can use its 4 vCPUs (user decision). Each worker imports the app itself after the fork (no `--preload`), has its own event loop, connection pool and, in the traced variants, its own exporter thread.

Built in the VM by [`01-build-app.sh`](scripts/01-build-app.sh): `git archive` of the branch into `/opt/perf/app-<variant>`, a uv-made virtual environment `/opt/perf/venv-<variant>` from the locked requirements, byte-compiled.

| Variant | Code | Requirements | Venv size | Distributions |
|---|---|---|---|---|
| baseline | `main` `59800c2` | `base.txt` | 77 MB | 25 |
| native | `native` `645a599` | `native.txt` | 87 MB | 44 |
| agent | `main` `59800c2` | `agent.txt` | 90 MB | 57 |

## 2. Instrumentation: agent vs native

### 2.1 The agent: `opentelemetry-instrument`

How users install it ([OTel docs, zero-code Python](https://opentelemetry.io/docs/zero-code/python/)): `pip install opentelemetry-distro opentelemetry-exporter-otlp`, then `opentelemetry-bootstrap -a install`, which installs an instrumentation package for every supported library it finds, plus a default set. Here that is **13 instrumentors** ([`requirements/bootstrap.txt`](../../petclinic-py/requirements/bootstrap.txt)): fastapi, starlette, sqlalchemy, asyncpg, click, tortoiseorm, urllib3 (found), and asyncio, exceptions, logging, sqlite3, threading, urllib (defaults); dbapi and wsgi come as libraries.

Start: `opentelemetry-instrument gunicorn petclinic.main:app -k uvicorn_worker.UvicornWorker -w 4 …`. The launcher puts its `sitecustomize` on `PYTHONPATH` and execs gunicorn. In the gunicorn **master**, before any worker is forked:
1. the distro sets defaults (`OTEL_TRACES_EXPORTER=otlp`, `OTEL_EXPORTER_OTLP_PROTOCOL=grpc`; both overridden by our environment, §6);
2. the SDK is configured from `OTEL_*`: `TracerProvider` (resource with `telemetry.auto.version`), `BatchSpanProcessor`, OTLP exporter;
3. every instrumentor not listed in `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS` patches its library (wrapt), e.g. `FastAPI.__init__` / `build_middleware_stack`, `sqlalchemy.create_engine` / `create_async_engine`, asyncpg's `Connection` / `PreparedStatement` methods.

The workers are forked from the master and inherit the patched libraries and the SDK. The batch processor registers `os.register_at_fork` and starts a fresh export thread in each worker.

**Only the span-producing instrumentors are enabled** (user decision Q1, status.md): fastapi, sqlalchemy, asyncpg. The other 10 produce no spans in this app and are disabled with `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS=asyncio,click,exceptions,logging,sqlite3,starlette,threading,tortoiseorm,urllib,urllib3`. Checked: only `AsyncPGInstrumentor`, `FastAPIInstrumentor`, `SQLAlchemyInstrumentor` are active (status.md F1). So agent and native patch the same libraries.

Pitfall avoided: `opentelemetry-instrumentation-sqlalchemy` 0.66b0 requires `sqlalchemy < 2.1`. With SQLAlchemy 2.1.3 (latest) the agent silently skips it (dependency check, debug log only). All variants therefore pin SQLAlchemy 2.0.54 (status.md R3).

### 2.2 Native: OpenTelemetry in the code

Branch `native` (commits `948fb06`, `645a599`): new module [`petclinic/otel.py`](../../petclinic-py/petclinic/otel.py) and 2 lines in `main.py` (`from .otel import init_tracing`, `init_tracing(app, engine)` after `app = FastAPI(…)`).

```python
def init_tracing(app, engine) -> None:
    provider = TracerProvider(resource=Resource.create())
    # OTEL_TRACES_EXPORTER=otlp (default) or none, as the agent reads it
    if os.environ.get("OTEL_TRACES_EXPORTER", "otlp").strip().lower() != "none":
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)
    SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)
    AsyncPGInstrumentor().instrument()
```

- The SDK reads the same `OTEL_*` variables as the agent (service name, sampler, batch settings, protocol).
- `init_tracing` runs when a worker imports the app, i.e. in each worker after the fork: each worker has its own provider and export thread from the start.
- Same instrumentation packages and versions as the agent (`requirements/native.txt`), without the distro, bootstrap and the 10 unused instrumentors.

### 2.3 What differs between native and agent

| | agent | native |
|---|---|---|
| Code change | none | `otel.py` (~30 lines) + 2 lines |
| Where the SDK starts | gunicorn master, inherited by fork | each worker, after the fork |
| Patching | at interpreter start, of the libraries (every engine, every app) | explicitly, of the one app and engine |
| Instrumentation code per request | contrib 0.66b0 fastapi/asgi, sqlalchemy, asyncpg | **the same** |
| Packages installed | distro + 13 instrumentors (10 disabled) | 3 instrumentors |
| Resource | + `telemetry.auto.version=0.66b0` | – |

### 2.4 FastAPI's built-in telemetry (found during the harness test)

FastAPI 0.142 ships its own OpenTelemetry support (`fastapi.telemetry`, `FastAPI(telemetry={...})`, on by default; status.md F6). It matters here in two ways:
- **Spans:** once an SDK tracer provider is set, FastAPI's own middleware is active. It sees the contrib `OpenTelemetryMiddleware` in the stack and leaves the HTTP spans to it, so the traces contain only contrib spans. Its middleware still runs per request in both traced variants (same cost); in baseline it is off (no SDK provider).
- **Export:** its `auto_configure` (default on; switched off only in code) adds **another OTLP exporter to the existing provider** whenever `OTEL_EXPORTER_OTLP_ENDPOINT` or `…_TRACES_ENDPOINT` is set. With the endpoint variable of tasks 03–04 every span was exported twice in both variants (21.7 instead of 10.9 spans per request). The benchmark therefore sets **no endpoint variable**: the SDK's default `http://localhost:4318` is the collector (`localhost` resolves only to 127.0.0.1 in the VM). Neither variant needs a code change for this.

## 3. Trace equivalence: agent vs native

### 3.1 Method

The same as tasks 03–04 ([04 setup.md §3](../04-golang/setup.md#3-trace-equivalence-agent-vs-native)): spans matched by tree position + kind + name; scored on span and resource attributes; key similarity = Jaccard of the keys; value similarity = share of common keys with equal values, volatile values excluded (`service.instance.id`, ports). Acceptance (status.md): **≥ 90% keys and ≥ 80% values on every request of the mix.**

Capture: [`scripts/traces/capture.sh`](scripts/traces/capture.sh) starts PostgreSQL, a collector that forwards OTLP/JSON to a file sink, and the variant with the benchmark command and environment (one worker, so all requests are in one process). It warms up with 3 rounds of the 6 mix endpoints, waits for the 5 s batch delay, then requests each endpoint once. Comparison: [`scripts/traces/tracetool.py`](scripts/traces/tracetool.py).

### 3.2 Result: accepted

| Request | Spans | Key similarity | Value similarity | Verdict |
|---|---|---|---|---|
| `GET /api/owners` | 12 | 91.4% | 100.0% | ✅ |
| `GET /api/owners/*/lastname/{last_name}` | 12 | 91.4% | 100.0% | ✅ |
| `GET /api/owners/{owner_id}` | 12 | 91.4% | 100.0% | ✅ |
| `GET /api/pettypes` | 8 | 91.0% | 100.0% | ✅ |
| `GET /api/specialties` | 8 | 91.0% | 100.0% | ✅ |
| `GET /api/vets` | 10 | 91.3% | 100.0% | ✅ |

Raw data: [`raw/traces/`](raw/traces/) ([`comparison.md`](raw/traces/comparison.md)).

- **The only difference** is the resource attribute `telemetry.auto.version` (agent only). Every span carries the resource, so every span scores 86–95% on keys. It costs nothing per span (the resource is encoded once per export batch). Native does not fake it: it marks auto-instrumentation.
- **Span tree:** `SERVER GET <route>` (fastapi) with children: `CLIENT connect` (sqlalchemy, pool checkout), per SQL statement one `CLIENT SELECT` from sqlalchemy **and** one from asyncpg, asyncpg's `BEGIN;` / `ROLLBACK;`, and 2 `INTERNAL … http send` (asgi: response start and body).
- **Spans per request in the mix:** 0.1 × 8 + 0.1 × 8 + 0.2 × 12 + 0.15 × 12 + 0.3 × 12 + 0.15 × 10 = **10.9** (Java 6.2, Go 2, .NET 13.7). Under load the collector counts 10.87 for both variants.

### 3.3 Trace snapshot

`GET /api/owners/{owner_id}`, all attributes side by side: [`raw/traces/snapshot-owner.md`](raw/traces/snapshot-owner.md). Excerpt:

| # | Span (kind, name) | Agent | Native | Keys | Values |
|---|---|---|---|---|---|
| 1 | SERVER GET /api/owners/{owner_id} | ✅ | ✅ | 95% | 100% |
| 2 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT connect | ✅ | ✅ | 91% | 100% |
| 3–9 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT SELECT ×3 (sqlalchemy) + BEGIN; + SELECT ×3 (asyncpg) | ✅ | ✅ | 92% | 100% |
| 10–11 | &nbsp;&nbsp;&nbsp;&nbsp;INTERNAL GET /api/owners/{owner_id} http send ×2 | ✅ | ✅ | 86–88% | 100% |
| 12 | &nbsp;&nbsp;&nbsp;&nbsp;CLIENT ROLLBACK; | ✅ | ✅ | 92% | 100% |

Span attributes use the old experimental HTTP / DB semantic conventions (`http.method`, `db.statement`, …), the contrib default when `OTEL_SEMCONV_STABILITY_OPT_IN` is not set; the same in both.

## 4. Builds and versions

All locked in [`petclinic-py/requirements/`](../../petclinic-py/requirements/) by `lock.sh` (`uv pip compile`, CPython 3.14.8), installed offline from the uv cache afterwards.

| Component | Version |
|---|---|
| CPython | 3.14.8 (python-build-standalone via uv 0.12.23), default build (GIL), no JIT |
| FastAPI / Starlette / Pydantic | 0.142.2 / 1.7.0 / 2.13.5 |
| SQLAlchemy / asyncpg | 2.0.54 / 0.31.0 |
| gunicorn / uvicorn / uvicorn-worker | 26.2.0 / 0.54.0 (`[standard]`: uvloop, httptools) / 0.4.0 |
| OpenTelemetry API / SDK / OTLP exporter | 1.45.0 |
| opentelemetry-instrumentation-* , distro | 0.66b0 |

## 5. Hardware, host, WSL VM, software

| Layer | Setting |
|---|---|
| Host | Ryzen 9 9950X (16 cores / 32 threads), Windows 11 Pro, power plan High performance; as tasks 01–04 |
| WSL | new distro **`Ubuntu-24.04-py`** (Ubuntu 24.04.5, kernel 6.6.87.2-microsoft-standard-WSL2), created with the `wsl-bench-env` skill, profile `py` ([`00-install-toolchain.sh`](scripts/00-install-toolchain.sh)). Other distros shut down |
| VM | 16 vCPUs, 16 GB, no swap, NAT networking, systemd, `systemd-timesyncd` masked, `wsl-keepalive` unit + a hidden `wsl.exe … sleep infinity` session (task 04: the idle VM was shut down and lost the affinity); vmmemWSL affinity `0x55555555` (one vCPU per physical core) |
| Software | CPython 3.14.8 · PostgreSQL 18.6 (PGDG) · k6 v2.3.0 · otelcol 0.162.0 · system Python 3.12 + matplotlib (analysis) |

Full description of the host tuning and why each setting exists: [01 setup.md](../01-java-agent/setup.md), [01 tests.md §11](../01-java-agent/tests.md).

## 6. Runtime configuration

All in [`scripts/bench.env`](scripts/bench.env):

| Setting | Value | Variants |
|---|---|---|
| vCPUs (systemd `AllowedCPUs`) | app 0–3, PostgreSQL 4–5, collector 6, k6 7–13, samplers/OS 14–15 | all |
| App processes | gunicorn master + **4** `UvicornWorker` workers, `127.0.0.1:8080`, no `--preload`, no access log | all |
| Client connections | k6: a new TCP connection per request (§7) | all |
| App memory limit | `MemoryMax=4G`, no swap | all |
| `DATABASE_URL` | `postgresql+asyncpg://petclinic:…@127.0.0.1:5432/petclinic` | all |
| DB pool | SQLAlchemy defaults: 5 + 10 overflow **per worker** | all |
| `OTEL_SERVICE_NAME` | `petclinic-py` | native, agent |
| `OTEL_TRACES_EXPORTER` / `OTEL_EXPORTER_OTLP_PROTOCOL` | `otlp` / `http/protobuf` | native, agent |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | **not set**: SDK default `http://localhost:4318` (§2.4) | native, agent |
| `OTEL_METRICS_EXPORTER`, `OTEL_LOGS_EXPORTER` | `none` (traces only, user decision) | native, agent |
| `OTEL_BSP_MAX_QUEUE_SIZE` | 65536 (as tasks 03–04, so no span is dropped); batch 512 and delay **5 s** are the Python SDK defaults (Go: 1 s) | native, agent |
| `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS` | the 10 instrumentors without spans (§2.1) | agent |
| Sampler | default (parent-based always-on: every request traced) | native, agent |

PostgreSQL: its own cluster (`/opt/perf/pgdata`, created once by [`pg-init.sh`](scripts/pg-init.sh)), started fresh for every run with `max_connections=200`, `shared_buffers=256MB`. The load is read-only, so the database doesn't change between runs.

## 7. Load, isolation, metrics

- **Load:** [`scripts/petclinic.js`](scripts/petclinic.js), the task 02 (.NET) script: the Java page mix of tasks 01/03 mapped to REST endpoints with the equivalent DB work:

  | Weight | Endpoint | Work |
  |---|---|---|
  | 10% | `/api/pettypes` | 1 query |
  | 10% | `/api/specialties` | 1 query |
  | 20% | `/api/owners` | all owners + pets + types + visits, 3 queries |
  | 15% | `/api/owners/*/lastname/Davis` | 2 owners, 3 queries |
  | 30% | `/api/owners/{1..10}` | one owner, 3 queries |
  | 15% | `/api/vets` | vets + specialties, 2 queries |

  One continuous open-model scenario (ramping-arrival-rate: 10% → 100% over half the warmup, at most 120 s); phases and 1-minute latency windows are tags. Changes vs task 02: `maxVUs = max(1000, 2 × preAllocatedVUs)` (task 04 D6), and **a new TCP connection per request** (`noConnectionReuse`, `NOREUSE=1` in bench.env). With keep-alive, ~47 of k6's 50 connections landed on one gunicorn worker (one shared listen socket), which saturated at one core in the traced variants ([tests.md D4](tests.md#10-debug-log)). With a connection per request a busy worker doesn't accept, so the load spreads over the workers. Connect + accept cost ~0.12 ms CPU per request in every variant; loopback `TIME_WAIT` reuse (`tcp_tw_reuse=2`, kernel default) keeps k6's ports from running out.
- **Isolation:** every component is a systemd unit with its own cgroup and vCPU set (§6). PostgreSQL, the collector and the app are started fresh for each run.
- **Samplers:**
  - [`sampler.py`](scripts/sampler.py) (1 Hz, monotonic-raw clock): app cgroup CPU (user/system, all processes), memory (`memory.current`, anon, file), **RSS summed over the app's processes**, **PSS summed** (every 5 s, from `smaps_rollup`), process and thread counts, context switches; PostgreSQL, collector and k6 CPU; host and app-vCPU jiffies;
  - [`host-sampler.ps1`](scripts/host-sampler.ps1) on Windows: CPU clock, utility.
- **Memory of a multi-process app:** the workers share pages with the master after the fork (interpreter, modules imported before the fork). Summed RSS counts a shared page once per process; **PSS** splits it between the processes that map it, so Σ PSS is the app's real footprint. PSS is the primary memory figure; RSS sum and cgroup anon are reported too.
- **Per run:** `run.json` (startup: time from process start to the first HTTP 200 on `/api/pettypes`; CPU, Σ RSS and Σ PSS 1 s later, when all workers have imported the app; spans accepted by the collector; clock skew), `k6-summary.json`, `smaps_rollup.txt` and `proc_status.txt` of every process.

## 8. Scripts

| Script | Purpose |
|---|---|
| [`00-install-toolchain.sh`](scripts/00-install-toolchain.sh) | PostgreSQL 18, uv, CPython 3.14 (profile `py` of the `wsl-bench-env` skill) |
| [`01-build-app.sh`](scripts/01-build-app.sh) | code copies + virtual environments of the 3 variants (`OFFLINE=1`: from the uv cache) |
| [`pg-init.sh`](scripts/pg-init.sh) | benchmark PostgreSQL cluster with the spring-petclinic-rest schema + data |
| [`run-one.sh`](scripts/run-one.sh) | one run: PostgreSQL + collector + app + k6 + samplers |
| [`run-matrix.sh`](scripts/run-matrix.sh), [`campaign.sh`](scripts/campaign.sh) | interleaved matrix of variants × levels × repetitions, then analysis |
| [`calibrate.sh`](scripts/calibrate.sh), [`smoke.sh`](scripts/smoke.sh), [`gate.py`](scripts/gate.py), [`gate-then-final.sh`](scripts/gate-then-final.sh), [`final.sh`](scripts/final.sh) | max throughput (closed loop), pipeline check, gate, final campaign |
| [`runstats.py`](scripts/runstats.py), [`analyze.py`](scripts/analyze.py), [`flatness.py`](scripts/flatness.py), [`plots.py`](scripts/plots.py), [`timeline.py`](scripts/timeline.py), [`pickwindow.py`](scripts/pickwindow.py), [`stable-window.sh`](scripts/stable-window.sh) | analysis (ported from task 04: HTTP metrics, Σ PSS / RSS instead of Go GC data) |
| [`traces/`](scripts/traces/) | trace capture and comparison (§3) |
| [`progress.sh`](scripts/progress.sh) | live progress |
