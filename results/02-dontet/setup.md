# Test environment setup (.NET)

This document describes how the environment for measuring the overhead of **OpenTelemetry .NET automatic instrumentation** was built and configured.
- It is a port of the Java setup ([../01-java-agent/setup.md](../01-java-agent/setup.md)). Host, VM, isolation and measurement are deliberately identical, so the two studies are comparable. The application, runtime and agent are the .NET counterparts.
- Every step is scripted in [`scripts/`](scripts/) and in the Claude Code skill [`wsl-bench-env`](../../.claude/skills/wsl-bench-env/SKILL.md), which can rebuild the whole environment from scratch.

## 0. Architecture

The environment has four layers, from the outside in:

1. **Windows host** (Ryzen 9 9950X, 32 GB).
   - It runs the WSL VM and a small host sampler (`host-sampler.ps1`) that records the CPU clock and host load once a second.
   - The results folder lives on the host's D: drive and is visible inside WSL as `/mnt/d/...`.
2. **WSL2 utility VM** (Hyper-V): 16 vCPUs, 16 GB, no swap, NAT networking, NTP time sync disabled (§2).
   - The Java and .NET studies use **two separate distros in the same VM**: `Ubuntu-24.04` (Java, untouched since task 01) and `Ubuntu-24.04-dotnet` (this study).
   - Only one distro runs during a measurement.
3. **Ubuntu 24.04 with systemd and cgroup v2.** Every component runs as its own systemd unit **pinned to its own vCPUs**:

   | vCPUs | Unit | Role |
   |---|---|---|
   | 0–3 | `bench-app` | **Application under test**: one .NET 10 process running the PetClinic REST API (ASP.NET Core/Kestrel, MVC controllers, EF Core, SQLite in RAM on tmpfs) |
   | 4–5 | `bench-col` | **Trace sink**: OpenTelemetry Collector, OTLP in, spans discarded (`nop`) |
   | 6–11 | `bench-k6` | **Load generator**: k6 at a constant arrival rate (open model) |
   | 12–15 | — | **Orchestration and measurement**: run scripts, samplers, `dotnet-counters`, analysis |

4. **The .NET process under test.** The **OpenTelemetry .NET automatic instrumentation** defines the two variants (*baseline* without it, *agent* with it). It loads as:
   - a CLR profiler (native library, enabled by `CORECLR_*` variables);
   - a startup hook (managed, `DOTNET_STARTUP_HOOKS`).

   It creates spans for each request and exports them over OTLP/HTTP to the collector. The spans come from:
   - ASP.NET Core and EF Core, through their built-in `ActivitySource`s;
   - the profiler's bytecode (IL) instrumentation, where a library has no built-in source.

**Where the numbers come from:**
- **CPU and memory** are read **from outside the process** (cgroup `cpu.stat` / `memory.stat`, `/proc`), exactly as for Java.
- **Runtime internals** come from `dotnet-counters` (EventPipe, every 5 s): GC, JIT, thread pool, lock contention. This is the counterpart of `jstat`/`jcmd` in the Java study.
- **Latency** comes from k6, per 60 s window.
- **Startup facts** come from a readiness probe in `run-one.sh`.

There is no JFR on .NET, so there are no JFR variants. The .NET counterpart of JMH is BenchmarkDotNet; like JMH it is not used for the headline numbers ([tests.md §1](tests.md#1-method)).

```plantuml
@startuml architecture-dotnet
!pragma layout smetana
title OTel .NET auto-instrumentation overhead benchmark — test environment

skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 12
skinparam shadowing false
skinparam roundCorner 8
skinparam ArrowColor #52514e
skinparam ArrowFontSize 11
skinparam NodeBorderColor #52514e
skinparam RectangleBorderColor #52514e
skinparam ComponentBorderColor #52514e
skinparam DatabaseBorderColor #52514e
skinparam ArtifactBorderColor #52514e
skinparam FolderBorderColor #52514e
skinparam ComponentBackgroundColor #ffffff
skinparam ArtifactBackgroundColor #ffffff
skinparam DatabaseBackgroundColor #ffffff

node "Windows 11 host — AMD Ryzen 9 9950X (16 cores / 32 threads), 32 GB\npower plan High performance; vmmemWSL affinity 0x55555555" as host #f7f6f3 {

  component "host-sampler.ps1\n(WMI, 1 Hz)\nCPU clock % of base,\nutility, busy" as hostsampler
  folder "D:\\Puzzle\\jfr\\JFR\\results\\02-dontet\n(= /mnt/d/... inside WSL)" as results {
    artifact "setup.md / tests.md /\nresults.md" as docs
    artifact "raw/<campaign>/\nsummary, flatness,\ncharts, per-run files" as raw
    artifact "scripts/\n(incl. petclinic-net10.patch)" as scriptsdir
  }

  node "WSL2 utility VM (Hyper-V) — 16 vCPUs, 16 GB, swap 0\nnetworkingMode=nat, systemd-timesyncd masked" as vm #eef4fc {
    node "distro Ubuntu-24.04\n(Java study, stopped during .NET runs)" as javadistro #f2f2f0
    node "distro Ubuntu-24.04-dotnet — systemd, cgroup v2" as ubuntu #ffffff {

      rectangle "bench-app.service — vCPUs 0–3, MemoryMax 4G" as appunit #e8f1fb {
        node ".NET 10 runtime (ASP.NET Core 10.0.12)\nServer GC, GCHeapHardLimit 1 GiB\ntiered JIT + Dynamic PGO" as clr #ffffff {
          component "PetClinic REST API\n(IntentArchitect sample, ported)\nKestrel · MVC controllers ·\nAutoMapper · EF Core 10" as app
          database "SQLite on tmpfs\n/dev/shm (WAL,\nprivate cache)" as db
          component "OpenTelemetry .NET\nauto-instrumentation 1.17.0\nCLR profiler + startup hook\n<i>variant: agent</i>" as agent #fdeee6
        }
      }

      rectangle "bench-col.service — vCPUs 4–5" as colunit #f2f2f0 {
        component "OTel Collector 0.162.0\nOTLP receiver → batch → nop\n(spans discarded)" as col
      }

      rectangle "bench-k6.service — vCPUs 6–11" as k6unit #fdf3dc {
        component "k6 v2.3.0\nopen model, constant arrival rate\n1 continuous scenario\n16 source IPs 127.0.0.2–17" as k6
      }

      rectangle "orchestration & samplers — vCPUs 12–15" as orch #f2f2f0 {
        component "campaign.sh\nrun-matrix.sh / run-one.sh" as runner
        component "sampler.py (1 Hz)\ncgroup cpu.stat / memory.stat,\nRSS, ctx switches, steal,\nk6 bytes; CLOCK_MONOTONIC_RAW" as sampler
        component "dotnet-counters\n(EventPipe, every 5 s)\nGC · JIT · thread pool · locks" as counters
        component "analyze.py · flatness.py\nplots.py · timeline.py" as analysis
      }
    }
  }
}

' --- traffic ---
k6 -down-> app : HTTP GET :8080\n(read-only REST mix)
app -right-> db : EF Core /\nMicrosoft.Data.Sqlite
agent .up.> app : instruments\n(profiler / ActivitySource)
agent -right-> col : OTLP/HTTP :4318

' --- measurement ---
runner -down-> appunit : systemd-run units\n(app, collector, k6;\nAllowedCPUs pinning)
sampler ..> appunit : reads cgroup\n& /proc
counters ..> clr : diagnostic IPC\nsocket (EventPipe)
col ..> runner : :8888 accepted_spans
hostsampler ..> raw : host.csv
analysis --> raw
@enduml
```

**One run, step by step** ([`scripts/run-one.sh`](scripts/run-one.sh)):
1. A fresh collector and a fresh .NET process start, and startup is measured.
2. k6 runs **one continuous scenario**: a warmup that is discarded, then the measure window that is reported.
3. The samplers record throughout.

```plantuml
@startuml run-lifecycle-dotnet
!pragma teoz true
title One benchmark run (run-one.sh, .NET)

skinparam defaultFontName "Segoe UI"
skinparam defaultFontSize 12
skinparam shadowing false
skinparam ParticipantBorderColor #52514e
skinparam ParticipantBackgroundColor #ffffff
skinparam SequenceLifeLineBorderColor #9a9994
skinparam ArrowColor #52514e
skinparam NoteBackgroundColor #f7f6f3
skinparam NoteBorderColor #9a9994

participant "run-one.sh\n(vCPUs 12–15)" as R
participant "host-sampler.ps1\n(Windows)" as H
participant "OTel Collector\n(vCPUs 4–5)" as C
participant "PetClinic .NET\n(+ agent)\n(vCPUs 0–3)" as A
participant "sampler.py /\ndotnet-counters" as S
participant "k6\n(vCPUs 6–11)" as K

R -> H : start (1 Hz → host.csv)
R -> C : systemd-run bench-col
R -> A : systemd-run bench-app\n(dotnet PetClinic.Api.dll;\nagent: CORECLR_* + DOTNET_STARTUP_HOOKS)
R -> S : start sampler.py (1 Hz → samples.csv)
loop every 50 ms until HTTP 200
  R -> A : GET /api/pettypes
end
note over R, A : startup facts: time to ready,\ncgroup CPU, RSS, assemblies mapped
R -> S : start dotnet-counters (5 s → counters.csv)
R -> K : systemd-run bench-k6

== warmup (discarded) ==
note over K : ramp 10 % → 100 % of rate in ≤ 120 s,\nthen constant rate; requests tagged phase=warmup
K -> A : HTTP requests (open model)
A -> C : OTLP spans
note over A : tiered JIT promotes hot methods (tier 0 → tier 1, PGO)

== measure (reported) ==
note over K : same scenario continues (no new VUs);\nrequests tagged phase=measure, win=m000…
K -> A : HTTP requests (open model)
A -> C : OTLP spans
S -> S : CPU, memory, ctx switches, steal,\ndelivered bytes (1 s); GC/JIT/locks (5 s)

== teardown ==
K -> R : k6-summary.json (per-window latency)
R -> H : stop file → host sampler exits
R -> C : read accepted_spans (:8888)
R -> A : smaps_rollup, thread-pool workers
S -> R : dotnet-counters exits (--duration) → counters.csv
R -> A : stop (SIGTERM)
R -> R : run.json (startup facts, spans,\nclock_skew_ppm, app/agent env)
@enduml
```

## 1. Hardware and host OS

Identical to the Java study:

| Item | Value |
|---|---|
| CPU | AMD Ryzen 9 9950X: 16 identical Zen 5 cores, SMT (32 threads), 2 CCDs × 8 cores, 32 MB L3 per CCD |
| RAM | 32 GB |
| Host OS | Windows 11 Pro 10.0.26200 |
| Virtualization | WSL 2.6.3.0, kernel 6.6.87.2-microsoft-standard-WSL2 |

Budget: at most half of the machine, i.e. 16 logical CPUs and 16 GB RAM.

## 2. WSL2 virtual machine

**A second distro instead of reinstalling.** The Java distro `Ubuntu-24.04` was left as it was:
- it holds task 01's environment and 5.7 GB of raw run data;
- it can be reused at any time.

A new distro was registered next to it:

```
wsl --install -d Ubuntu-24.04 --name Ubuntu-24.04-dotnet --no-launch
```

Then it was turned into a benchmark distro with the restore skill: `vm-bootstrap.sh dotnet`.
- All WSL2 distros share **one** utility VM: the same kernel, `.wslconfig`, `vmmemWSL` process and host tuning.
- So the VM-level settings below apply to both studies unchanged.
- During .NET measurements the Java distro is stopped (`wsl --terminate Ubuntu-24.04`).

Distro: **Ubuntu 24.04.5 LTS**, systemd enabled, cgroup v2, benchmark user `al`.

`C:\Users\Al\.wslconfig` (written by `host-setup.ps1 -Network nat`):

```ini
[wsl2]
processors=16
memory=16GB
swap=0
networkingMode=nat
```

The reasons for each setting are measured in the Java study ([setup.md §2](../01-java-agent/setup.md#2-wsl2-virtual-machine), [tests.md §11](../01-java-agent/tests.md#11-cpu-flatness-what-breaks-it-how-it-is-measured-success-criterion)):
- **NAT mode is mandatory.** Mirrored mode limits Linux to 4,096 ephemeral ports, makes `getifaddrs()` hang up to ~1 s under load, and costs ~40% more loopback CPU.
- **NAT mode has no internet on this host.** Software is installed with `host-setup.ps1 -Network mirrored` + `wsl --shutdown`, then switched back.
- **No benchmark traffic leaves the VM.** k6 → app, agent → collector and the metrics endpoints all use loopback.

**Time synchronization:** `systemd-timesyncd` is **masked**. Inside WSL it fought WSL's own time sync: CLOCK_MONOTONIC ran +5.3% fast and the wall clock stepped back every ~32 s. Every run records `clock_skew_ppm` to catch a regression.

**Host-side tuning** (same as the final Java campaign):
- **Windows power plan "High performance"**, so no core parking. Under "Balanced" the Java runs at 60% switched between two CPU levels ([Java tests.md §11.9](../01-java-agent/tests.md)). Restore Balanced with `powercfg /setactive 381b4222-f694-41f0-9685-ff5bb260df2e`.
- **WSL VM restricted to one logical CPU per physical core:** `vmmemWSL` affinity `0x55555555`, so two vCPUs never share an SMT core.
  - It is **lost on every VM restart**. Re-apply it with `host-affinity.ps1`, which elevates through UAC.
  - Re-applied by the user on 2026-10-01 (`0x55555555`).
- A keep-alive unit (`wsl-keepalive`, started by `vm-verify.sh --start`) stops WSL from idling out between campaigns.

**Verification** before every session: `vm-verify.sh --start`. On 2026-10-01 it reported all OK: 16 vCPUs, 16 GiB, no swap, systemd, cgroup v2, timesyncd masked, clock skew 0 ppm, NAT, k6, otelcol, dotnet, agent, app.

## 3. Software

Shared tools come from `vm-bootstrap.sh` (wsl-bench-env skill). .NET-specific tools come from [`scripts/00-install-toolchain.sh`](scripts/00-install-toolchain.sh) (idempotent, run as root with internet):

| Component | Version | Source | Role |
|---|---|---|---|
| .NET SDK | **10.0.401** | `dotnet-install.sh --channel 10.0` → `/opt/perf/dotnet` | Build |
| .NET runtime / ASP.NET Core | **10.0.12** | (part of the SDK) | Runtime of the application under test |
| OpenTelemetry .NET automatic instrumentation | **1.17.0** (latest release, 2026-09-22) | GitHub release `otel-dotnet-auto-install.sh` → `/opt/perf/agents/otel-dotnet-auto` | Instrumentation under test |
| dotnet-counters / dotnet-trace / dotnet-gcdump | 10.0.745401 | `dotnet tool install --tool-path /opt/perf/tools` | Runtime counters (every run); traces and heap dumps (diagnosis only) |
| OpenTelemetry Collector | 0.162.0, core distribution | GitHub release `.deb` | Dummy trace sink |
| k6 | v2.3.0 | Grafana apt repo | Load generator |
| Python 3 + matplotlib/numpy | Ubuntu 24.04 | apt | Analysis and charts |

**Agent download.** The agent installer can verify the GitHub release attestation, but only with an authenticated GitHub CLI (`gh`). It runs with `SKIP_RELEASE_VERIFICATION=true`, i.e. a plain HTTPS download from the GitHub release. That is the same trust level as the Java agent jar in task 01.

Layout inside the distro:

```
/opt/perf/
  dotnet/                              .NET SDK + runtimes (DOTNET_ROOT)
  agents/otel-dotnet-auto -> otel-dotnet-auto-1.17.0/   instrument.sh, native profiler, managed assemblies
  tools/                               dotnet-counters, dotnet-trace, dotnet-gcdump
  petclinic-net-src/                   upstream checkout + petclinic-net10.patch (recreated by 01-build-app.sh)
  app-net/                             published application that is actually run (PetClinic.Api.dll + deps)
  runs/<campaign>/<matrix|calibration>/<run>/   raw output of every run
```

## 4. Application under test

**PetClinic REST API for .NET**, [IntentArchitect/Samples.PetClinic](https://github.com/IntentArchitect/Samples.PetClinic), folder `source/dotnet-petclinic-rest`, commit `7ef7d12` (2026-03-06).
- It mirrors `spring-petclinic-rest`: owners, pets, pet types, vets, specialties, visits.
- Layers: ASP.NET Core MVC controllers → application services (AutoMapper DTO mapping, FluentValidation) → repositories → EF Core with lazy-loading proxies.

**Why this app.** It was chosen from the candidates in `plan/02-dontet/status.md`:
- It is a single service, close to Spring PetClinic's layering. The repo's CQRS/MediatR variant adds layers the Java app doesn't have.
- The Steeltoe PetClinic microservices are archived (.NET Core 3.1) and carry their own tracing.
- The classic DotNetPetClinic is .NET Framework, which doesn't run on Linux.

**Ported for the benchmark.** The full diff is [`scripts/petclinic-net10.patch`](scripts/petclinic-net10.patch), 9 files. [`scripts/01-build-app.sh`](scripts/01-build-app.sh) clones the pinned commit, applies the patch and publishes. The modified source is not kept in this folder: the build recreates it in `/opt/perf/petclinic-net-src` (from Windows: `\\wsl.localhost\Ubuntu-24.04-dotnet\opt\perf\petclinic-net-src`).

| Change | Why |
|---|---|
| `net7.0` → **`net10.0`**; EF Core and Microsoft.Extensions 7.0.x → **10.0.12** (pinned) | .NET 7 is out of support; .NET 10 is the current LTS, the counterpart of JDK 25 |
| EF Core InMemory / SqlServer providers → **SQLite, in RAM**. The location is set by `PETCLINIC_SQLITE`: **`/dev/shm/petclinic.db`** (benchmark default, `APP_DB` in `bench.env`) is a private-cache file DB in WAL mode on tmpfs, recreated at every start. `memory` is a shared-cache in-memory DB. | A real SQL engine in-process, like H2 in the Java app. The agent instruments DB access, so a request produces a span tree comparable to Java's (HTTP server → DB); the InMemory provider is not SQL and produces no DB spans. **Why tmpfs and not `Mode=Memory`:** in shared-cache mode all connections share one B-tree behind one mutex, which serialized the app at ~1,600 req/s with 1.3 cores idle. The tmpfs WAL DB scales to ~6,000 req/s, CPU-bound ([tests.md §9 D5](tests.md#9-debug-findings)). |
| Schema created at startup (`EnsureCreated`) and **seeded with Spring PetClinic's `data.sql`**: 10 owners, 13 pets, 6 pet types, 6 vets, 3 specialties, 4 visits | Same data as the Java study |
| `GET /api/owners/*/lastname/{lastName}` implemented (prefix match) | Upstream threw `NotImplementedException`; Spring's equivalent is `findByLastNameStartingWith` |
| `Startup.cs` repaired (`ExceptionFilter`; configuration-taking overloads of `ConfigureCors`, `AddApplication`, `UseSwashbuckle`) | Upstream `Startup.cs` was out of sync with the generated code and did not compile |

Kept as is:
- **AutoMapper 12.0.1**, despite advisory GHSA-rvv3-g6hj-g44x (a DoS through deep object graphs, irrelevant for a local benchmark). AutoMapper ≥ 15 needs a commercial license key.
- Swashbuckle (it only serves `/swagger`, which the workload doesn't call).
- The log level `Warning` from `appsettings.json`.

**Build:** `dotnet publish -c Release`, **framework-dependent, JIT** (no ReadyToRun, no NativeAOT), as most real deployments run. The agent requires JIT anyway. The output is `/opt/perf/app-net/PetClinic.Api.dll` plus 25 assemblies, 44 MB.

**Runtime settings, identical for all variants** (systemd unit environment, see [`scripts/bench.env`](scripts/bench.env)):

| Setting | Why |
|---|---|
| `ASPNETCORE_URLS=http://127.0.0.1:8080` | Same port as Java |
| `ASPNETCORE_CONTENTROOT=/opt/perf/app-net` | The unit's working directory is the run folder. Without this, `appsettings.json` is not found and ASP.NET Core logs every request at `Information`. |
| Server GC (`System.GC.Server: true`, ASP.NET Core default) | 4 CPUs under the cpuset → 4 GC heaps |
| `PETCLINIC_SQLITE=/dev/shm/petclinic.db` | The DB file (~100 KB plus WAL) is in RAM on tmpfs. Its pages are charged to the app's cgroup, and the mapped `-shm` WAL index is in RSS, the same in both variants. |
| `DOTNET_GCHeapHardLimit=0x40000000` (1 GiB) | Same heap budget as Java's `-Xmx1g`. It is a cap, not a pre-commit: .NET has no `-Xms`/`AlwaysPreTouch` equivalent. |
| `DOTNET_GCDynamicAdaptationMode=0` (**DATAS off**; `APP_ENV` default) | DATAS (dynamic GC heap sizing, Server GC default since .NET 9) sized the heap differently per variant: 21 vs 75 MB, 83 vs 21 GCs/s, plus continuous re-JIT in the baseline. That confounds the comparison ([tests.md §8.1](tests.md#81-pre-qualification-results-2026-10-02-0025-0206)). Off for the primary campaign (the counterpart of Java's fixed heap); the default is measured in a supplementary campaign. |
| Thread pool: default (hill-climbing) | Pre-qualification P3: no growth during runs (5–6 workers, constant thread count), so no fixed pool is needed, unlike Tomcat in the Java study |

**Variant `agent`, additional environment:**
- The variables that the agent's `instrument.sh` exports. `run-one.sh` sources the script and copies them, so they stay correct for any agent version:
  - `CORECLR_ENABLE_PROFILING=1`
  - `CORECLR_PROFILER={918728DD-…}`
  - `CORECLR_PROFILER_PATH=…/linux-x64/OpenTelemetry.AutoInstrumentation.Native.so`
  - `DOTNET_STARTUP_HOOKS=…/net/OpenTelemetry.AutoInstrumentation.StartupHook.dll`
  - `OTEL_DOTNET_AUTO_HOME`
- `OTEL_SERVICE_NAME=petclinic-net`, `OTEL_TRACES_EXPORTER=otlp`, `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`, `OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318`
- `OTEL_METRICS_EXPORTER=none`, `OTEL_LOGS_EXPORTER=none`. Traces only, as in the Java study.
- `OTEL_BSP_MAX_QUEUE_SIZE=65536`, `OTEL_BSP_MAX_EXPORT_BATCH_SIZE=4096`, `OTEL_BSP_SCHEDULE_DELAY=200`. In the Java study the default batch processor dropped spans above ~12,300 spans/s, so the same sizing is used here. Dropped spans are checked per run against the collector count.
- Default sampler (`parentbased_always_on`): **every request is traced**, which is the worst case.

Every run writes the exact environment of the app process to `app-env.txt`.

## 5. Trace sink

Same as Java: [`scripts/otelcol-nop.yaml`](scripts/otelcol-nop.yaml), with an OTLP receiver (gRPC 4317, HTTP 4318 on 127.0.0.1) → `batch` → `nop` exporter.
- Spans are really serialized, sent over loopback and received, then discarded.
- `otelcol_receiver_accepted_spans` (on `:8888`) is recorded in every run to prove that instrumentation is active.
- The collector runs in both variants, so the background load is the same.

## 6. Isolation and metrics collection

The units and CPU sets are the same as in Java:

| Unit | vCPUs | Limits | Purpose |
|---|---|---|---|
| `bench-app` | 0–3 | `MemoryMax=4G`, `MemorySwapMax=0` | PetClinic .NET process |
| `bench-col` | 4–5 | — | OTel Collector (nop sink) |
| `bench-k6` | 6–11 | `LimitNOFILE=65536` | Load generator |
| samplers, dotnet-counters, curl, orchestration | 12–15 | — | Measurement |

The runtime sees **4 CPUs** (`dotnet.process.cpu.count = 4`, verified): the GC heap count, thread-pool minimum and JIT background threads are sized for 4 CPUs. There is no CPU quota, so no throttling.

Per run:
- **`samples.csv`**: [`scripts/sampler.py`](scripts/sampler.py) is unchanged from Java. Every second it records:
  - app cgroup CPU, memory, RSS, threads and context switches;
  - collector and k6 CPU, and bytes received by k6;
  - VM busy and steal time.
  
  Timestamps use `CLOCK_MONOTONIC_RAW`.
- **`counters.csv`**: `dotnet-counters collect --counters System.Runtime --refresh-interval 5`. The meters are:
  - GC: heap size per generation after the last collection, committed memory, collections per generation, pause time, allocation;
  - JIT: compiled methods, IL bytes, compile time;
  - thread-pool work items, lock contentions, assembly count, working set.
  
  It reads through the runtime's diagnostic socket (EventPipe), with no stop-the-world. Its overhead is checked in pre-qualification. The CSV is written only on a clean exit, so the tool runs with `--duration` = rest of the run + 15 s.
- **`host.csv`**: [`scripts/host-sampler.ps1`](scripts/host-sampler.ps1) (Windows WMI): CPU clock % of base, utility, busy.
- **`smaps_rollup.txt`**, **`run.json`** (startup facts, spans, clock skew, environment, thread-pool workers at the end), **`app-env.txt`**.
- k6 runs with `--local-ips 127.0.0.2-127.0.0.17`.

## 7. Scripts

| Script | Purpose | Changed from Java |
|---|---|---|
| [`00-install-toolchain.sh`](scripts/00-install-toolchain.sh) | .NET SDK, agent, diagnostic tools (§3) | new |
| [`01-build-app.sh`](scripts/01-build-app.sh) + [`petclinic-net10.patch`](scripts/petclinic-net10.patch) | Clone the pinned commit, apply the port, publish | new |
| [`bench.env`](scripts/bench.env) | Paths, CPU sets, GC limit, app/agent environment, counters | .NET settings |
| [`run-one.sh`](scripts/run-one.sh) | One run: collector → app → startup probe → counters → k6 → final facts | .NET launcher, counters instead of jstat/jcmd, no JFR |
| [`calibrate.sh`](scripts/calibrate.sh) | Baseline maximum throughput (closed loop) | labels |
| [`run-matrix.sh`](scripts/run-matrix.sh) | Variants × load levels × repetitions, interleaved | default variants baseline + agent |
| [`campaign.sh`](scripts/campaign.sh) | Matrix + analysis + copy to `raw/<name>/` | paths, copied files |
| [`petclinic.js`](scripts/petclinic.js) | k6 workload | REST request mix ([tests.md §3](tests.md#3-workload)) |
| [`sampler.py`](scripts/sampler.py), [`host-sampler.ps1`](scripts/host-sampler.ps1), [`otelcol-nop.yaml`](scripts/otelcol-nop.yaml) | Samplers, sink | unchanged |
| [`analyze.py`](scripts/analyze.py) | `summary.json/csv`, comparison tables | runtime metrics from `counters.csv` instead of GC log / metaspace / NMT |
| [`flatness.py`](scripts/flatness.py) | Success criterion per run | unchanged |
| [`plots.py`](scripts/plots.py), [`timeline.py`](scripts/timeline.py) | Charts | GC committed instead of metaspace; JIT panel from counters |
| [`progress.sh`](scripts/progress.sh) | Live progress: `wsl -d Ubuntu-24.04-dotnet -- watch -n 5 bash /mnt/d/Puzzle/jfr/JFR/results/02-dontet/scripts/progress.sh` | paths |
| [`diag-sampler.py`](scripts/diag-sampler.py), [`diag-analyze.py`](scripts/diag-analyze.py), [`host-cpus.ps1`](scripts/host-cpus.ps1) | Optional per-vCPU / per-host-CPU diagnostics (`DIAG=1`) | thread-group names still Java-specific |

Environment rebuild and per-session checks: skill [`wsl-bench-env`](../../.claude/skills/wsl-bench-env/SKILL.md), with `host-setup.ps1`, `host-affinity.ps1`, `vm-bootstrap.sh <base|java|dotnet>` and `vm-verify.sh`.
