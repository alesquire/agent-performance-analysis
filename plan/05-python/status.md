# Status — 05-python (baseline vs native OTel vs agent, Python)

Last updated: 2026-10-06

**State (2026-10-06 12:41): gate ✅ (12:16–12:41); final campaign running (unit `bench-campaign`, ~10 h, ends ≈ 22:30). Levels 1,104 / 736 / 368 req/s, new connection per request.**

## Goal (from task.md)
Same measurement as tasks 03 (Java) and 04 (Go), for a Python PetClinic service:
- `baseline`: the service without tracing;
- `native`: tracing added in the source code;
- `agent`: zero-code auto-instrumentation (`opentelemetry-instrument`).

New WSL distro; validation runs first, then the final campaign.
Results folder: `results/05-python/` (setup.md ⬜, tests.md ⬜, results.md ⬜).

## Candidates found (2026-10-06)
| Candidate | Notes |
|---|---|
| [abhishek70/python-petclinic-microservices](https://github.com/abhishek70/python-petclinic-microservices) | FastAPI + React, 22 commits, 2 stars; small |
| [mmennis/DjangoPetClinic](https://github.com/mmennis/DjangoPetClinic) | Django port, legacy (`syncdb`, mod_wsgi era); would need porting to current Django |
| Own FastAPI port of spring-petclinic-rest | Same REST API and DB schema as tasks 01–03; most comparable, but written by us |

## Decisions (user interview)
| Topic | Decision |
|---|---|
| Service | **Own FastAPI port of spring-petclinic-rest**: FastAPI + SQLAlchemy + Postgres, same REST API, schema and k6 scenario as tasks 01–03 |
| App server | **Gunicorn + uvicorn workers, 4 workers** (one per app vCPU 0–3); RAM = sum over all workers |
| Agent | `opentelemetry-instrument` (zero-code, monkey-patching) |
| Native | **Programmatic, matches the agent**: SDK set up in code, instrumentors called explicitly (FastAPIInstrumentor, SQLAlchemy/DB-driver instrumentor); same spans as the agent (acceptance as task 04: ≥90% keys, ≥80% values) |
| Agent scope (Q1, 10-06) | **Only span-producing instrumentations**: the agent's non-span ones (asyncio, threading, logging, dbapi, sqlite3, urllib, wsgi, exceptions…) disabled with `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS`, so agent and native patch the same libraries |
| WSL restart | User OK (10-06) to `wsl --shutdown` for distro creation |
| Connections (10-06) | **k6 new TCP connection per request** (F11) |
| Load levels (10-06) | **60/40/20% of the agent's max**: agent re-calibrated with new connections = 1,844 → max_rps 1,840 → **1,104 / 736 / 368 req/s** |
| Gate (10-06) | p99 rule replaced: no minute's p99 > 3× the run's median minute + traced p50 ≤ 3× baseline p50 (tests.md D5) |
| Rest of setup | **Same as task 04**: traces only; Postgres in the same VM on its own vCPUs; new distro `Ubuntu-24.04-py` with the same host tuning; calibrate → smoke → gate → final 3 variants × 60/40/20% × 2 reps, 15 + 15 min, interleaved; analysis-period rule; auto-chain to final |

## Research (2026-10-06)
| # | Finding | Consequence |
|---|---|---|
| R1 | OTel Python SDK **1.45.0**, contrib **0.66b0** (both 2026-09-25); support Python 3.10–3.14 | **Python 3.14** (newest the instrumentations support), installed with `uv` (python-build-standalone) |
| R2 | FastAPI 0.142.2; `uvicorn-worker` 0.4.0 (`gunicorn -k uvicorn_worker.UvicornWorker`; `uvicorn.workers` is deprecated); asyncpg 0.31.0 (PG ≤ 18) | Stack: FastAPI + SQLAlchemy async + asyncpg, gunicorn 4 workers |
| R3 | **SQLAlchemy latest is 2.1.3, but `opentelemetry-instrumentation-sqlalchemy` declares `sqlalchemy < 2.1.0`**. `opentelemetry-instrument` skips an instrumentation whose library version conflicts (silently, debug log only) | **Pin SQLAlchemy 2.0.x**, otherwise the agent would produce no SQLAlchemy spans |
| R4 | Gunicorn pre-fork: the SDK's batch processor registers `os.register_at_fork` and restarts its export thread in each worker. OTel docs recommend gunicorn + `UvicornWorker` for `opentelemetry-instrument`; the multi-worker caveat concerns metrics only (we export traces only) | Agent: `opentelemetry-instrument gunicorn …` (initialized in the master, inherited by fork). Native: SDK initialized in the app module, no `--preload`, so each worker initializes after the fork. Verify: every worker exports spans |
| R5 | `opentelemetry-bootstrap -a install` installs instrumentations for detected libraries (fastapi, starlette, asgi, sqlalchemy, asyncpg) **plus defaults** (asyncio, dbapi, exceptions, logging, sqlite3, threading, urllib, wsgi). asyncio / threading / logging patch the runtime without emitting spans here | Agent = what bootstrap installs (as users get it). Native instruments only what produces the agent's spans. The extra patching is an agent-only cost (cf. task 03); to be quantified if it matters (decision Q1) |
| R6 | Expected agent spans per request: FastAPI SERVER span + ASGI INTERNAL `http send` spans (response start + body); per SQL statement possibly **two** nested CLIENT spans: SQLAlchemy (`cursor_execute` event) and asyncpg (`PreparedStatement.fetch`, which SQLAlchemy's asyncpg dialect uses) | Verify by trace capture; native reproduces the same tree |
| R7 | Defaults emit the old experimental HTTP/DB semconv unless `OTEL_SEMCONV_STABILITY_OPT_IN` is set | Not set in either variant |
| R8 | API + data: `spring-petclinic-rest` `src/main/resources/openapi.yml`, `db/postgres/schema.sql` + `data.sql` (same data as tasks 01–02). k6 mix = task 02 REST mix (`/api/pettypes`, `/api/specialties`, `/api/owners`, `/api/owners/*/lastname/Davis`, `/api/owners/{id}`, `/api/vets`) | Port only the read endpoints of the mix (+ health); responses follow openapi.yml |
| R9 | 5 processes (master + 4 workers) share pages after fork: summed RSS double-counts | Memory = cgroup `memory.current` / anon, plus Σ PSS (`smaps_rollup`); Σ RSS as reference. CPU = cgroup `cpu.stat` (all workers). Startup = start → first HTTP 200 with all 4 workers up |

## Findings
| # | Finding |
|---|---|
| F1 | Agent spans come only from 3 instrumentors: fastapi (SERVER + 2 INTERNAL `http send`), sqlalchemy (CLIENT `connect` + one per statement), asyncpg (CLIENT per statement incl. `BEGIN;`/`ROLLBACK;`). Bootstrap installs 13 instrumentors (asyncio, click, exceptions, logging, sqlite3, starlette, threading, tortoiseorm, urllib, urllib3 + the 3) → the other 10 disabled (`AGENT_DISABLED` in bench.env); verified: only AsyncPG/FastAPI/SQLAlchemy instrumentors active |
| F2 | Spans per request: pettypes 8, specialties 8, owners / lastname / owner 12, vets 10 → **10.9 spans per request** in the mix (Java 6.2, Go 2, .NET 13.7). Each SQL statement gives 2 spans (SQLAlchemy + asyncpg) |
| F3 | Only difference agent vs native: resource attribute `telemetry.auto.version` (agent only) → key similarity 91% (threshold 90%), values 100%. Not added to native (it marks auto-instrumentation); no per-span cost |
| F4 | The SDK's default batch delay is **5 s** (Go agent: 1 s); same default in both variants. Capture waits 6.5 s |
| F5 | ~~Trace sink without `Content-Length` → collector retried~~ Wrong diagnosis, see F6. sink.py sends Content-Length anyway; tracetool dedups by span id |
| F6 | **FastAPI 0.142 has built-in OpenTelemetry** (`fastapi/telemetry`, `FastAPI(telemetry=...)`, on by default): HTTP + operation spans, metrics, logs once an SDK provider is set; its spans step aside when the contrib OpenTelemetryMiddleware is present (`_legacy_otel`). Its `auto_configure` (default on, no env switch, only `telemetry={"auto_configure": False}` in code) **adds a second OTLP exporter to the existing provider when `OTEL_EXPORTER_OTLP_(TRACES_)ENDPOINT` is set** → every span exported twice (21.7 spans/req in the first test, both variants). Fix without code change: no endpoint variable; the SDK default `http://localhost:4318` is the collector (localhost = 127.0.0.1 only). After the fix 10.87 spans/req. In baseline (no SDK) FastAPI's telemetry is disabled (`enabled()` checks for an SDK provider) |
| F7 | opentelemetry-distro defaults `OTEL_EXPORTER_OTLP_PROTOCOL=grpc`: the variable stays set to http/protobuf in both variants |
| F9 | Smoke 600 req/s (30 + 60 s, affinity on): CPU/req baseline 1.34, native 2.11 (+57%), agent 2.18 ms (+62%); p50 1.75 / 24.2 / 24.7 ms, p99 3.0 / 221 / 223 ms; app only 1.3 of 4 cores; spans/req 10.881 / 10.886; PSS 267 / 319 / 277 MB. Latency: exporter thread vs event loop on the GIL (to be explained in results). **Levels:** traced CPU ≈ 1.6× baseline, so 60% of the *baseline* max would need ~96% of the app's CPU in the traced variants |
| F10 | Calibration (closed loop, 60 + 60 s): **baseline max 3,481 req/s** (16 VUs, app 4.00 cores), **agent max 1,939 req/s** (16 VUs, 56% of baseline). PG ≤ 0.9, k6 ≤ 0.8 cores |
| F11 | **Latency explosion = connection imbalance (harness artifact), not OTel itself.** Diagnostics at 600 req/s (raw diag-latency): GIL switch interval 0.5 ms, batch 64, delay 100 ms, GC off: no change (p50 ~24 ms); py-spy: exporter thread idle 99.8%. Per-worker view: **46–47 of k6's 50 keep-alive connections land on ONE gunicorn worker** (all variants; shared listen socket, the idle worker in epoll wins every accept during the ramp). Baseline's hot worker at 0.74 core copes; native's at 1.00 core (GIL limit) saturates → queueing. With k6 `noConnectionReuse` (new connection per request): native p50 2.26 ms, p99 10.4 (baseline 1.67 / 2.44), busy workers stop accepting; +0.12 ms CPU/req for connect/accept in all variants. **User decision: new connection per request** |
| F8 | Short test, 500 req/s (20 s + 30 s): CPU/req baseline 1.31 ms, native-noexport 1.81, agent-noexport 1.87, native 2.15, agent 2.25 ms. p50 1.65 / 2.30 / 2.50 / **8.7 / 14.6 ms**, p99 2.6 / 5.2 / 9.3 / 51 / 75 ms. Span creation ≈ +0.5 ms/req; export ≈ +0.35 ms/req and the big latency jump (exporter thread vs event loop on the GIL, 5 ms switch interval). PG CPU doubles with export (0.13 → 0.28 cores, same SQL per request, checked with log_statement): more concurrent connections because requests take longer. Native also honours OTEL_TRACES_EXPORTER=none now (`645a599`), diagnostic variants `*-noexport` |

## Plan
| # | Item | Status |
|---|---|---|
| 0 | Interview | ✅ 10-06 |
| 1 | ✅ Research: OTel Python SDK/contrib versions, agent behaviour under gunicorn (fork, BatchSpanProcessor per worker), petclinic-rest API + schema + k6 scenario from tasks 01–03 | ✅ 10-06 |
| 2 | Distro `Ubuntu-24.04-py` (mirrored): CPython 3.14.8 (uv 0.12.23), PostgreSQL 18.6, k6, otelcol 0.162.0; venvs built (uv cache for offline rebuilds). NAT + affinity pending | 🔄 |
| 3 | Repo `petclinic-py` (local): `main` 7124489/59800c2 (FastAPI port, 13 read endpoints, schema + data of spring-petclinic-rest afc8fc1), `native` 948fb06 (`petclinic/otel.py`); locked requirements (SQLAlchemy 2.0.54, FastAPI 0.142.2, gunicorn 26.2.0, uvicorn 0.54.0, asyncpg 0.31.0, OTel 1.45.0 / 0.66b0); 01-build-app.sh, pg-init.sh; functional check OK (10 owners, 13 pets, 4 visits, camelCase JSON as openapi.yml) | ✅ 10-06 |
| 4 | Trace equivalence native vs agent: **PASS**, keys 91.0–91.4%, values 100% (raw/traces/comparison.md); setup.md ✅ | ✅ 10-06 |
| 5 | Harness ported from task 04: run-one (gunicorn, curl readiness, Σ RSS/PSS over processes), sampler (Σ over cgroup procs, PSS every 5 s), petclinic.js (task 02 mix), runstats/analyze/plots/flatness (HTTP, PSS), gate (spans >10, native≈agent ±1%); short test OK. tests.md ⬜ | 🔄 |
| 6 | Smoke ✅ (600 req/s); calibration ✅ (baseline 3,481, agent 1,939 keep-alive / 1,844 new conn.); tests.md ✅; gate ✅ 12:41 | ✅ 10-06 |
| 7 | Final campaign (chained after the gate) | 🔄 |
| 8 | Analysis-period rule, charts, results.md | ⬜ |

## Log
| When | What |
|---|---|
| 10-06 | Task started; plan.md → In Progress; candidate services researched |
| 10-06 | Interview done (decisions above) |
| 10-06 | Research R1–R9 done |
| 10-06 | Q1: agent limited to span-producing instrumentations; WSL restart approved |
| 10-06 | Mirrored + `wsl --shutdown`; distro `Ubuntu-24.04-py` installed, bootstrap `py` OK (systemd already PID 1) |
| 10-06 | App written (repo petclinic-py), requirements locked, pg cluster created, 3 variants built; functional check OK |
| 10-06 | Trace capture agent/native: PASS (F1–F5) |
| 10-06 | Harness ported; NAT + `wsl --shutdown`; vm-verify all OK; VM hold session (hidden `wsl.exe … sleep infinity`) started |
| 10-06 | Short test: 21.7 spans/req → F6 (FastAPI built-in telemetry double export) fixed via env; F7, F8 |
| 10-06 11:13 | Affinity 0x55555555 set (UAC approved by user) |
| 10-06 11:15–11:20 | Smoke 600 req/s ✅ (F9); calibration started 11:20 |
| 10-06 | setup.md written |
| 10-06 11:20–11:41 | Baseline calibration done (D3: script edited while running, JSON closed by hand); agent calibration (keep-alive) done |
| 10-06 12:05 | User decisions: new connection per request; levels = % of agent max |
| 10-06 12:09–12:15 | Agent re-calibrated with new connection per request: 1,844 req/s |
| 10-06 12:16 | tests.md / setup.md updated; **gate → final started** (bench-campaign) |
| 10-06 12:41 | **Gate ✅** at 1,104 req/s: CPU/req baseline 1.399, native 2.222 (+58.9%), agent 2.301 ms (+64.6%); p50 1.67 / 2.35 / 2.42, p99 2.90 / 10.75 / 10.88 ms; spans/req 10.899 / 10.897; app cores 1.54 / 2.45 / 2.54; Σ PSS 278 / 325 / 325 MB. Final campaign started automatically |
| 10-06 11:41–12:05 | Latency diagnostics (switch interval, batch, delay, GC, py-spy, span timings, per-thread CPU, connections per worker) → F11; py-spy 0.4.2 wheel downloaded on Windows to results/05-python/tools |
| 10-07 | User: task 05 results added to root summary.md (Python native / agent columns, rows and charts in §1–§4, In short, measured/limits) |
