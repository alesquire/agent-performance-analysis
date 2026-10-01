# Status — 02-dontet (.NET port of the agent-overhead benchmark)

Last updated: 2026-10-01

**State: environment ready, app ported and smoke-tested.** Next: port the run scripts and the k6 REST mix, then debug runs.

## Decisions (user, 2026-10-01)
| Topic | Decision |
|---|---|
| App | IntentArchitect `Samples.PetClinic`, **`source/dotnet-petclinic-rest`** at commit `7ef7d12`. The repo now also has a CQRS/MediatR variant; the plain controller → service → EF Core one is closer to Spring PetClinic's layering. |
| DB | SQLite in-memory (shared cache), seeded with Spring PetClinic's `data.sql` (10 owners, 13 pets, 6 vets, 4 visits) |
| Runtime | .NET 10 (SDK 10.0.401, ASP.NET Core 10.0.12), framework-dependent Release build, JIT (no ReadyToRun/AOT) |
| Agent | opentelemetry-dotnet-instrumentation **1.17.0** |
| WSL | User allowed a reinstall, provided a restore skill came first. They then proposed a separate VM for .NET. Implemented as a **second distro** `Ubuntu-24.04-dotnet`. The Java distro `Ubuntu-24.04` was not modified. Both share one WSL VM, `.wslconfig` and the host tuning. Only one distro runs during measurements. |

## Goal (from task.md)
Repeat task 01 (Java, results in `results/01-java-agent/`) for a .NET application:
- pick a PetClinic-style .NET sample microservice;
- prepare the environment with .NET-specific tools;
- measure the same quantities (CPU, RAM, latency, startup). Rates and durations must be re-derived through calibration and pre-qualification runs, because .NET behaves differently.

Results folder: `results/02-dontet/`.

## Analysis

### 1. Candidate applications

| # | Candidate | Stack | Status | Verdict |
|---|---|---|---|---|
| A | [IntentArchitect/Samples.PetClinic](https://github.com/IntentArchitect/Samples.PetClinic), `source/dotnet5-petclinic-rest` | ASP.NET Core REST API. Its domain and API mirror `spring-petclinic-rest`. | Active repo (last commit 2026-03-06). Verified after cloning: the folder is now `dotnet-petclinic-rest`, it targets **net7.0 (EOL)** and uses the EF Core InMemory provider. | **Preferred.** Single service, same domain as task 01. Needs a retarget to .NET 10 and a DB provider check. |
| B | [SteeltoeOSS/spring-petclinic-microservices](https://github.com/SteeltoeOSS/spring-petclinic-microservices), `steeltoe-petclinic-customers-service` (also vets, visits) | ASP.NET Core 3.1, EF Core (InMemory, MySQL, SQL Server), Steeltoe 3.0 | **Archived** in 2023; last commit 2021-02 (verified by clone). | Fallback. It is a true "microservice", but needs .NET 3.1 → 10, and Eureka, Config Server and **Steeltoe tracing** must be removed (that tracing would double-instrument). |
| C | [mmennis/DotNetPetClinic](https://github.com/mmennis/DotNetPetClinic) | ASP.NET MVC 3, .NET Framework | Old | Rejected: .NET Framework does not run on Linux. |

**Difference from task 01:** task 01 ran the server-rendered Spring monolith (Thymeleaf HTML + H2). Every candidate here is a JSON REST API. Absolute latency and CPU per request are therefore **not** comparable across languages. Only the *relative overhead* of each agent is. The results must say so explicitly.

**Database:** prefer **SQLite in-memory** (a real SQL engine, like H2) over the EF Core InMemory provider. The auto-instrumentation creates DB spans for EF Core and ADO.NET, so each request produces a span tree similar to Java's (HTTP server + DB). The InMemory provider would produce few or no DB spans.

### 2. Runtime and agent
- **.NET 10 (LTS)**: the counterpart of JDK 25.
- **OTel agent:** [opentelemetry-dotnet-instrumentation](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/releases) **v1.17.0** (2026-09-22), the latest release.
  - It is not a jar. It installs to `~/.otel-dotnet-auto` and is enabled with `instrument.sh`, which sets these environment variables: `CORECLR_ENABLE_PROFILING`, `CORECLR_PROFILER(_PATH)`, `DOTNET_STARTUP_HOOKS`, `DOTNET_ADDITIONAL_DEPS`, `DOTNET_SHARED_STORE`, `OTEL_DOTNET_AUTO_HOME`.
  - Mechanism: a native CLR profiler (IL rewriting for some libraries), plus a startup hook that registers the SDK with the built-in `ActivitySource` instrumentation for ASP.NET Core, HttpClient and EF Core.
- **Same agent configuration as task 01:**
  - traces only: `OTEL_METRICS_EXPORTER=none`, `OTEL_LOGS_EXPORTER=none`;
  - OTLP over http/protobuf to `127.0.0.1:4318`;
  - BSP tuned like Java: `OTEL_BSP_MAX_QUEUE_SIZE=65536`, `OTEL_BSP_MAX_EXPORT_BATCH_SIZE=4096`, `OTEL_BSP_SCHEDULE_DELAY=200`. Verify there are 0 dropped spans.

### 3. Mapping of the Java lessons to .NET (pre-qualification checklist)

| Java finding (task 01) | .NET counterpart | Plan |
|---|---|---|
| JIT burn-in about 15 min (C2) | Tiered compilation + Dynamic PGO + OSR. Tier-up usually finishes within minutes. | Measure it: track `methods-jitted-count` and `time-in-jit` from dotnet-counters during a long debug run. Set warmup to "JIT flat + margin" instead of assuming 15 min. |
| Tomcat thread-pool ratchet caused 2-level CPU | **ThreadPool hill-climbing** injects and retires threads. This is the same class of problem. | Debug run with default settings vs a fixed pool (`DOTNET_ThreadPool_ForceMinWorkerThreads` / `System.Threading.ThreadPool.MinThreads`, or hill-climbing disabled). Compare flatness. |
| Fixed heap `-Xms=-Xmx` 1g, G1 | Server GC (ASP.NET Core default): one heap per CPU. Container-aware. | `DOTNET_GCHeapHardLimit=0x40000000` (1 GiB). Keep Server GC. Check that `Environment.ProcessorCount` = 4 under the cpuset. Optionally `DOTNET_GCHeapCount=4`. |
| Spring fat-jar lock | — | Not applicable. Use `dotnet publish -c Release` (framework-dependent). ReadyToRun/AOT stay **off**, as most real deployments run (the agent requires JIT, not NativeAOT). |
| JFR (not the source of truth) | **EventPipe**: `dotnet-counters` (GC, JIT, thread pool, lock contention, exceptions), `dotnet-trace` (profiles), `dotnet-gcdump`. | The source of truth stays cgroup `cpu.stat` + `smaps_rollup` + k6. dotnet-counters is the diagnostic channel, like jstat and JFR in task 01. Check its own overhead in one A/B probe. |
| Memory rows: heap, metaspace, code cache, NMT | GC heap size / committed, JIT code size (`il-bytes-jitted`, `methods-jitted`), loader heap (no counter; inferred from smaps), assemblies loaded, working set | Memory table rows: RSS, GC committed, GC heap after GC, JIT'd methods, loaded assemblies, threads. Absolute Δ first, as in task 01. |
| Startup = time to ready | Same. The profiler typically adds noticeable startup cost (IL rewriting, extra assemblies loaded). | Time from launch until the first HTTP 200, plus CPU seconds during startup. Pooled n≥5 per variant. |

### 4. What can be reused from task 01
Reusable mostly as-is:
- WSL VM layout and host tuning (power plan, vmmemWSL affinity, timesyncd masked, NAT mode);
- CPU sets;
- k6 (one continuous scenario, `--local-ips`);
- otelcol-nop;
- `sampler.py`, `host-sampler.ps1`;
- `flatness.py`;
- the latency, CPU and stability parts of `analyze.py`, `plots.py` and `timeline.py`;
- `run-matrix.sh`, `campaign.sh`.

Needs .NET versions:
- install script (dotnet SDK 10, agent, dotnet-counters/trace);
- app build script;
- the launcher part of `run-one.sh` (env vars instead of `-javaagent`; dotnet-counters instead of jstat);
- `petclinic.js` (REST endpoints);
- the memory rows in `analyze.py`.

Plan: copy the scripts into `results/02-dontet/scripts/` and adapt them there. Task 01's folder stays frozen and reproducible.

### 5. WSL environment
- **No reinstall needed.** .NET installs side by side with Java into `/opt/perf/dotnet` and `/opt/perf/agents`, so the Java setup stays intact.
- Downloads need internet, so they need a temporary `networkingMode=mirrored`. That requires `wsl --shutdown`, which **resets the vmmemWSL affinity**: the user must re-apply it as admin before measurements. It also stops Docker Desktop.
- The user allowed a clean reinstall if needed, provided a skill to restore the Java environment is written first. Not planned; see question Q4.

## Plan items

| # | Item | Status |
|---|---|---|
| 0 | Fix the paths after the folder rename `01-jmh-setup` → `01-java-agent` (scripts, perf-bench skill, setup.md) | ✅ done 2026-10-01 |
| 1 | Analysis + decisions (this document) | ✅ 2026-10-01 |
| 1a | Skill `wsl-bench-env`: rebuild/verify the benchmark distros + host tuning. Scripts: `host-setup.ps1` (.wslconfig NAT/mirrored, power plan), `host-affinity.ps1` (vmmemWSL affinity, self-elevating), `vm-bootstrap.sh <base\|java\|dotnet>`, `vm-verify.sh [--start]`. Verified on both distros (all checks OK). | ✅ |
| 2 | New distro `Ubuntu-24.04-dotnet` (`wsl --install --name … --no-launch`, mirrored for downloads). `vm-bootstrap.sh dotnet` → `results/02-dontet/scripts/00-install-toolchain.sh`: .NET SDK 10.0.401 in `/opt/perf/dotnet`, agent 1.17.0 in `/opt/perf/agents/otel-dotnet-auto`, dotnet-counters/trace/gcdump in `/opt/perf/tools`. Back to NAT; `vm-verify` all OK. **The affinity must be re-applied by the user (UAC) before measurements.** | ✅ (affinity pending) |
| 3 | App port = `scripts/petclinic-net10.patch`, applied by `scripts/01-build-app.sh` (fresh clone, publish to `/opt/perf/app-net`). The full bootstrap was re-run from scratch to prove the restore path. | ✅ |
| 3a | vmmemWSL affinity re-applied by the user (`host-affinity.ps1` → `0x55555555`) | ✅ 2026-10-01 |
| 4 | Port the scripts to `results/02-dontet/scripts` | ✅ written, 🔄 debug run |

Item 4 in detail:
- **`bench.env`:**
  - .NET paths;
  - `DOTNET_GCHeapHardLimit=1 GiB` (counterpart of `-Xmx1g`), Server GC;
  - `APP_ENV` for the thread-pool A/B test;
  - `AGENT_ENV` with the same BSP sizing as Java;
  - `COUNTERS=1` (dotnet-counters, 5 s).
- **`run-one.sh`:**
  - the app runs as a systemd unit with environment variables;
  - the agent variables are taken from `instrument.sh` by sourcing it;
  - content root is the app dir, so the `Warning` log level applies;
  - readiness is checked on `/api/pettypes`; assemblies mapped at ready replace classes;
  - `dotnet-counters collect --duration` replaces jstat, because the CSV is only written on a clean exit;
  - `<jfr>` must be 0.
- **`petclinic.js`:** same engine. The REST mix has the same weights as the Java page mix: pettypes 10, specialties 10, owners 20, lastname/Davis 15, owners/{id} 30, vets 15.
- **`analyze.py`:**
  - the GC log, metaspace and NMT parsers are replaced by `counters.csv` metrics: GC heap after last GC, GC committed, collections, gen2, pause, allocation rate, JIT methods during measure, thread-pool threads, lock contention, assemblies;
  - variants are baseline and agent.
- **`plots.py` / `timeline.py`:** metaspace is replaced by GC committed; the JIT panel is taken from counters.
- **The rest:** `run-matrix.sh` (default variants `0 0;1 0`), `campaign.sh` (results in `results/02-dontet/raw/`), `calibrate.sh` and `progress.sh` have new paths and labels.
| 4a | Document set required by task.md (updated by the user: "the same document set, at least setup.md, tests.md and results.md"): `results/02-dontet/setup.md` (complete for the environment, with 2 PlantUML diagrams), `tests.md` (method, variants, workload, procedure, pre-qualification plan P1–P6, debug findings, criterion), `results.md` (structure + status; debug indication marked "not a result") | ✅ 2026-10-01, updated as data arrives |
| 5 | Debug runs 1+1 min: pipeline works, spans arrive, 0 errors | ✅ debug #1 (N9) |
| 6 | Pre-qualification: calibrate max throughput; measure JIT settle time; thread-pool flatness A/B; dotnet-counters overhead probe | ⏳ |
| 7 | Final campaign: baseline vs agent at 20/40/60% (60% ×2), plus startup | ⏳ |
| 8 | Deliverables `results/02-dontet/{setup,tests,results}.md`, plus a cross-language comparison section | ⏳ |

## Findings
- **N1 — upstream sample did not compile.** `Startup.cs` called `FluentValidationFilter` (which does not exist) and the old 0-argument overloads of `ConfigureCors`, `AddApplication` and `UseSwashbuckle`. Fixed in the patch: `ExceptionFilter` plus the configuration-taking overloads.
- **N2 — `GET /api/owners/*/lastname/{lastName}` threw NotImplementedException upstream.** Implemented as a prefix match, like Spring's `findByLastNameStartingWith`.
- **N3 — The agent installer requires an authenticated `gh` for attestation checks.** Set `SKIP_RELEASE_VERIFICATION=true`. This is the same trust level as the Java agent jar: an HTTPS GitHub release download.
- **N4 — AutoMapper 12.0.1 has advisory GHSA-rvv3-g6hj-g44x** (DoS through deep object graphs). It is irrelevant for a local benchmark, and AutoMapper ≥15 needs a commercial license key, so the version is kept and NU1903 is suppressed.
- **N5 — Smoke test** (unpinned, single requests):
  - All 7 endpoints of the planned mix return 200 with the seeded data, under both variants.
  - Time to ready: 0.98 s baseline vs 1.93 s with the agent.
  - The collector accepted 210 spans with 0 refused, for 7 requests plus startup. The startup spans are the EF Core DB spans of EnsureCreated and the seeding.
- **N6 — Paths after the user's folder rename** (`01-jmh-setup` → `01-java-agent`, `plan/status.md` → `plan/01-java-agent/status.md`): fixed in the task-01 scripts, `setup.md` and the perf-bench skill. Raw data under `raw/` keeps the old paths, as history.
- **N7 — `dotnet-counters collect` writes its CSV only on a clean exit.** A SIGINT or SIGTERM through `timeout` lost the file, so `run-one.sh` uses `--duration`. In .NET 10 the System.Runtime counters are OpenTelemetry-style meters (`dotnet.gc.*`, `dotnet.jit.*`, `dotnet.thread_pool.*`, …).
- **N8 — task 01 `run-one.sh` DIAG line:** a literal `\n` in the middle of the line. Harmless (PowerShell ignored the extra argument and `host-cpus.csv` was written in every run), but fixed.
- **N9 — Debug run 1** (`/opt/perf/runs/debug-1`, 500 req/s, 1+1 min, baseline and agent):
  - The pipeline works: 0 failed and 0 dropped requests, the agent run exported spans, both runs flat (100% of buckets within ±10%), clock skew 0.
  - First indications, not results: CPU per request +12%, p50/p90/p99 +11–13%, RSS +58 MB, startup +99%.
  - JIT is still busy after 60 s: 5,827 methods compiled during the measure window. Tiered compilation needs a longer warmup, to be measured in pre-qualification.
- **N10 — Thread-pool counter:** `dotnet.thread_pool.thread.count` is an UpDownCounter, so dotnet-counters reports the per-interval change (always 0 here), not the size. `run-one.sh` now counts `.NET TP Worker` threads at the end of the load (`tp_workers_end`). The queue-length metric was dropped for the same reason.
- **N11 — DATAS (dynamic GC heap sizing, the Server GC default since .NET 9) sizes the heap per variant:**
  - Committed starts at 38 MB and shrinks to about 13 MB within 5 s.
  - The baseline then runs about 27 gen0 GCs/s (1,660 per minute, 1.08 s of pause).
  - The agent run (more allocation) settles at about 26 MB with about 10 GCs/s (746, 0.85 s).
  - GC work therefore differs structurally between the variants. It is an adaptive mechanism like Tomcat's pool ratchet in task 01.
  - **Pre-qualification A/B:** DATAS on (default, realistic) vs `DOTNET_GCDynamicAdaptationMode=0` (classic Server GC, fixed budgets, the analogue of `-Xms=-Xmx`). Compare flatness and the per-variant GC difference; the user decides.
- **Note:** `/opt/perf/runs` in the Java distro (5.7 GB of raw JFR and GC logs) exists only there. `results/01-java-agent/raw` holds the 173 MB summary. The Java distro is kept untouched, so nothing was lost.
