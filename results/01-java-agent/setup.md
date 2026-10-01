# Test environment setup

How the environment for measuring the overhead of the OpenTelemetry Java agent was built and configured.
Every step is scripted in [`scripts/`](scripts/) and can be reproduced from this document.

## 0. Architecture

The test environment has four layers, from the outside in:

1. **Windows host** (Ryzen 9 9950X, 32 GB). It only runs the WSL VM plus a small host sampler (`host-sampler.ps1`) that records the CPU clock (boost) and host load once a second. The results folder lives on the host's D: drive and is visible inside WSL as `/mnt/d/...`.
2. **WSL2 utility VM** (Hyper-V), limited to 16 vCPUs and 16 GB with no swap, NAT networking, and NTP time sync disabled (§2).
3. **Ubuntu 24.04 with systemd and cgroup v2.** Every component runs as its own systemd unit **pinned to its own vCPUs**, so the parts can't steal CPU from each other, and each has its own cgroup counters:

   | vCPUs | Unit | Role |
   |---|---|---|
   | 0–3 | `bench-app` | **Application under test**: one JVM (OpenJDK 25) running Spring PetClinic (Tomcat, Spring MVC, Thymeleaf, JPA/Hibernate, H2 in-memory) |
   | 4–5 | `bench-col` | **Trace sink**: OpenTelemetry Collector, OTLP in, spans discarded (`nop`) |
   | 6–11 | `bench-k6` | **Load generator**: k6 at a constant arrival rate (open model) |
   | 12–15 | — | **Orchestration and measurement**: run scripts, samplers, analysis |

4. **The JVM under test.** Two optional components inside it define the four test variants:
   - **OpenTelemetry Java agent** (`-javaagent`, variants *agent* and *agent+jfr*): rewrites bytecode at class load, creates ~6 spans per request and exports them over OTLP/HTTP to the collector.
   - **JFR** (`-XX:StartFlightRecording`, `settings=default`, variants *jfr* and *agent+jfr*): records JVM events to `app.jfr`.

**Where the numbers come from.** CPU and memory are read **from outside the JVM** (cgroup `cpu.stat` / `memory.stat`, `/proc`), so all four variants are measured the same way whether JFR is on or not. JFR is one of the things being measured, not the measuring tool. JIT activity comes from `jstat`, which reads the JVM's shared perf-data memory without attaching. Latency comes from k6, per 60 s window. Startup facts come from a readiness probe in `run-one.sh`.

**JMH** is shown as an optional, separate add-on. It is not part of the load test ([tests.md §1](tests.md#1-choosing-the-method-what-jmh-can-and-cannot-give-us) explains why). If used, the JMH harness forks a fresh JVM per trial (with or without `-javaagent`) and times single requests in-process. It would run on the same VM, but never at the same time as a load-test run.

The diagrams below are PlantUML (rendered by IntelliJ's Markdown preview with the PlantUML extension, or by any PlantUML renderer).

```plantuml
@startuml architecture
!pragma layout smetana
title OTel Java agent overhead benchmark — test environment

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

node "Windows 11 host — AMD Ryzen 9 9950X (16 cores / 32 threads), 32 GB" as host #f7f6f3 {

  component "host-sampler.ps1\n(WMI, 1 Hz)\nCPU clock % of base,\nutility, busy" as hostsampler
  folder "D:\\Puzzle\\jfr\\JFR\\results\\01-java-agent\n(= /mnt/d/... inside WSL)" as results {
    artifact "setup.md / tests.md /\nresults.md" as docs
    artifact "raw/<campaign>/\nsummary, flatness,\ncharts, per-run files" as raw
    artifact "scripts/" as scriptsdir
  }

  node "WSL2 utility VM (Hyper-V) — 16 vCPUs, 16 GB, swap 0\nnetworkingMode=nat, systemd-timesyncd masked" as vm #eef4fc {
    node "Ubuntu 24.04 — systemd, cgroup v2" as ubuntu #ffffff {

      rectangle "bench-app.service — vCPUs 0–3, MemoryMax 4G" as appunit #e8f1fb {
        node "JVM — OpenJDK 25\n-Xms1g -Xmx1g, G1, AlwaysPreTouch\nTomcat pool fixed at 200" as jvm #ffffff {
          component "Spring PetClinic\n(extracted jar)\nTomcat · Spring MVC · Thymeleaf\nJPA/Hibernate" as app
          database "H2\nin-memory" as h2
          component "OpenTelemetry\nJava agent 2.31.1\n<i>variants: agent, agent+jfr</i>" as agent #fdeee6
          component "JFR recorder\nsettings=default\n<i>variants: jfr, agent+jfr</i>" as jfr #e6f6ef
        }
        artifact "app.jfr" as jfrfile
        artifact "gc.log\n(GC + safepoints)" as gclog
      }

      rectangle "bench-col.service — vCPUs 4–5" as colunit #f2f2f0 {
        component "OTel Collector 0.162.0\nOTLP receiver → batch → nop\n(spans discarded)" as col
      }

      rectangle "bench-k6.service — vCPUs 6–11" as k6unit #fdf3dc {
        component "k6 v2.3.0\nopen model, constant arrival rate\n1 continuous scenario\n16 source IPs 127.0.0.2–17" as k6
      }

      rectangle "orchestration & samplers — vCPUs 12–15" as orch #f2f2f0 {
        component "campaign.sh / gated-final.sh\nrun-matrix.sh / run-one.sh" as runner
        component "sampler.py (1 Hz)\ncgroup cpu.stat / memory.stat,\nRSS, ctx switches, steal,\nk6 bytes; CLOCK_MONOTONIC_RAW" as sampler
        component "jstat -compiler\n(every 5 s)" as jstat
        component "analyze.py · flatness.py\nplots.py · timeline.py" as analysis
      }

      rectangle "JMH — optional deep dive (not part of the load test)" as jmhbox #fafafa {
        component "JMH harness\n@Benchmark, forks,\nwarmup/measurement,\n-prof gc / jfr / safepoints" as jmh
        node "forked JVM per trial\n@Fork(jvmArgsAppend = -javaagent:...)\n<i>agent on / off</i>" as jmhfork #ffffff
      }
    }
  }
}

' --- traffic ---
k6 -down-> app : HTTP GET :8080\n(read-only request mix)
app -right-> h2 : JDBC
agent .up.> app : instruments\n(bytecode)
agent -right-> col : OTLP/HTTP :4318\n(~6 spans per request)
jfr .> jfrfile : writes
jvm .> gclog : -Xlog

' --- measurement ---
runner -down-> appunit : systemd-run units\n(app, collector, k6;\nAllowedCPUs pinning)
sampler ..> appunit : reads cgroup\n& /proc
jstat ..> jvm : hsperfdata\n(no attach)
col ..> runner : :8888 accepted_spans
hostsampler ..> raw : host.csv
analysis --> raw

' --- optional JMH ---
jmh -down-> jmhfork : runs @Benchmark\nin fresh JVM

@enduml
```

**One run, step by step** ([`scripts/run-one.sh`](scripts/run-one.sh)). Every run starts from a fresh collector and a fresh JVM. Startup is measured first, then k6 runs **one continuous scenario**: a warmup that is discarded, then the measure window that is reported. The samplers record throughout.

```plantuml
@startuml run-lifecycle
!pragma teoz true
title One benchmark run (run-one.sh) — e.g. agent+jfr at 3,440 req/s, 900 s + 900 s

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
participant "PetClinic JVM\n+ agent + JFR\n(vCPUs 0–3)" as A
participant "sampler.py / jstat" as S
participant "k6\n(vCPUs 6–11)" as K

R -> H : start (1 Hz → host.csv)
R -> C : systemd-run bench-col
R -> A : systemd-run bench-app\n(java -javaagent … -XX:StartFlightRecording …)
R -> S : start sampler.py (1 Hz → samples.csv)
loop every 50 ms until HTTP 200
  R -> A : GET /owners?lastName=
end
note over R, A : startup facts: time to ready,\ncgroup CPU, RSS, loaded classes
R -> S : start jstat -compiler (5 s → jit.txt)
R -> K : systemd-run bench-k6

== warmup (900 s, discarded) ==
note over K : ramp 10 % → 100 % of rate in ≤ 120 s,\nthen constant rate; requests tagged phase=warmup
K -> A : HTTP requests (open model)
A -> C : OTLP spans
note over A : JIT compilation settles within ~60 s

== measure (900 s, reported) ==
note over K : same scenario continues (no new VUs);\nrequests tagged phase=measure, win=m000…m014
K -> A : HTTP requests (open model)
A -> C : OTLP spans
S -> S : CPU, memory, ctx switches, steal,\ndelivered bytes — every second

== teardown ==
K -> R : k6-summary.json (per-window latency)
R -> H : stop file → host sampler exits
R -> C : read accepted_spans (:8888)
R -> A : jcmd GC.heap_info, VM.metaspace
R -> A : stop (SIGTERM → JFR dump → app.jfr)
R -> R : run.json (startup facts, spans,\nclock_skew_ppm, app_props)
@enduml
```

## 1. Hardware and host OS

| Item | Value |
|---|---|
| CPU | AMD Ryzen 9 9950X: 16 identical Zen 5 cores, SMT (32 threads), 2 CCDs × 8 cores, 32 MB L3 per CCD |
| RAM | 32 GB |
| Host OS | Windows 11 Pro 10.0.26200 |
| Virtualization | WSL 2.6.3.0, kernel 6.6.87.2-microsoft-standard-WSL2 |

Budget agreed for the test: at most half of the machine, i.e. 16 logical CPUs and 16 GB RAM.

## 2. WSL2 virtual machine

Distro: **Ubuntu 24.04.5 LTS** (`wsl --install -d Ubuntu-24.04`), systemd enabled, cgroup v2.

`C:\Users\Al\.wslconfig`:

```ini
[wsl2]
processors=16
memory=16GB
swap=0
networkingMode=nat
```

| Setting | Why |
|---|---|
| `processors=16`, `memory=16GB` | Limits the VM to the agreed budget (the default was 32 vCPUs and 50% of RAM). |
| `swap=0` | Swapping would distort both the memory and the latency numbers; a run that needs more memory should fail visibly. |
| `networkingMode=nat` (default) | **Benchmarks must run in NAT mode.** Mirrored mode (`networkingMode=mirrored`, `dnsTunneling=true`) was used only to download software during installation, because NAT-mode WSL has no internet access on this host. **No benchmark traffic leaves the VM**: k6 → app, agent → collector and the metrics endpoints all run over the Linux loopback interface (verified during a run: all TCP connections on `127.0.0.x`, routes `dev lo`, 431 MiB/min on `lo` vs 0 bytes sent on `eth0`). In mirrored mode, however, (1) Linux gets only **4,096 ephemeral ports**, (2) `getifaddrs()` hangs for up to **~1.1 s** under load, which stalled JFR's periodic thread and froze the app at safepoints, and (3) loopback traffic cost the app ~40% more CPU. See [tests.md §11](tests.md#11-cpu-flatness-what-breaks-it-how-it-is-measured-success-criterion). To install something later: switch to mirrored, `wsl --shutdown`, install, switch back. |

Verified after `wsl --shutdown`: `nproc` = 16, 15.6 GiB RAM visible, 0 swap, ephemeral ports 32768–60999.

### Time synchronization

Ubuntu's `systemd-timesyncd` is **masked** (`systemctl mask --now systemd-timesyncd`). Inside WSL it fought WSL's own time sync with Windows:
- `CLOCK_MONOTONIC` ran 5.3% fast;
- the wall clock was stepped back by 1.5–2.4 s every ~32 s.

That corrupted per-second CPU rates, k6 latencies and JVM timers. With it masked, all Linux clocks agree with the Windows high-resolution counter to within 0.001%. Every run records `clock_skew_ppm` (CLOCK_MONOTONIC vs CLOCK_MONOTONIC_RAW) to catch a regression.

### What the 16 vCPUs are

WSL2 runs in a Hyper-V utility VM. Its 16 vCPUs are **not pinned to specific host cores**. The Windows hypervisor schedules them on any free host thread, across both CCDs. The topology Linux reports (8 cores × 2 threads) is synthetic.
On an idle host, Windows fills idle physical cores before SMT siblings, so 16 busy vCPUs normally land on distinct physical cores.

**Host-side tuning (applied 2026-10-01, before the final measurements):**
- **Windows power plan "High performance"** instead of "Balanced", so no core parking. Under "Balanced", runs at 60% load intermittently switched between two CPU levels (tests.md §11.9). The previous plan is saved in `raw/host-powerplan-before.txt`; restore with `powercfg /setactive 381b4222-f694-41f0-9685-ff5bb260df2e`.
- **WSL VM restricted to one logical CPU per physical core:** in an *administrator* PowerShell, `(Get-Process vmmemWSL).ProcessorAffinity = 0x55555555` (even logical CPUs 0, 2, …, 30; Windows numbers SMT siblings as 2k / 2k+1, see `raw/host-cpu-topology.txt`). Verified: with all 16 vCPUs busy, the even CPUs ran at 100% and the odd ones at 1–26% (ordinary Windows activity). So two vCPUs never share a physical core. The setting is **lost when the WSL VM restarts**: re-apply it as administrator after every `wsl --shutdown` or idle shutdown. A keep-alive unit (`systemd-run --unit=wsl-keepalive sleep infinity`) stops WSL from idling out between campaigns; stop it with `systemctl stop wsl-keepalive`.

Consequences for the measurements:
- CPU pinning inside WSL (section 5) isolates the benchmark components **from each other**. It does not fix their physical placement.
- Windows host activity adds noise, and it adds it equally to all variants. Runs are interleaved (see [tests.md](tests.md)) so that slow drift affects every variant alike.
- During long runs the host is kept quiet: on AC power, with heavy applications closed.

## 3. Software

Installed by [`scripts/00-install-toolchain.sh`](scripts/00-install-toolchain.sh) (idempotent, run as root inside WSL):

| Component | Version | Source | Role |
|---|---|---|---|
| OpenJDK | 25.0.4.1 (Ubuntu build) | apt `openjdk-25-jdk-headless` | Runtime of the application under test |
| Maven | 3.8.7 | apt | Build tooling (PetClinic uses its own `mvnw`) |
| OpenTelemetry Java agent | **2.31.1** (latest release) | GitHub release `opentelemetry-javaagent.jar` | Instrumentation under test |
| OpenTelemetry Collector | 0.162.0, core distribution | GitHub release `.deb` | Dummy trace sink |
| k6 | v2.3.0 | Grafana apt repo | Load generator |
| Python 3 + matplotlib/numpy | Ubuntu 24.04 | apt | Analysis and charts |

The collector package installs a systemd service with its own configuration. That service is disabled; the benchmark starts its own instance.

Layout inside WSL:

```
/opt/perf/
  agents/opentelemetry-javaagent.jar -> opentelemetry-javaagent-2.31.1.jar
  spring-petclinic/                     application source (git checkout + build)
  app/                                  extracted application that is actually run (jar + lib/)
  runs/<debug|final>/<matrix|calibration>/<run>/   raw output of every run
```

## 4. Application under test

**Spring PetClinic**, `https://github.com/spring-projects/spring-petclinic`, commit `500158f` (2026-09-29), Spring Boot 4.1.0, embedded Tomcat, Spring MVC + Thymeleaf, Spring Data JPA/Hibernate, **H2 in-memory** database.
This is the same application the OpenTelemetry project uses for its own overhead benchmarks.

Build and extract with [`scripts/01-build-app.sh`](scripts/01-build-app.sh), run as user `al`:
1. `./mvnw -B package -DskipTests -Dcheckstyle.skip -Dspring-javaformat.skip=true` → fat jar `target/spring-petclinic-4.0.0-SNAPSHOT.jar`
2. `java -Djarmode=tools -jar <fat jar> extract --destination /opt/perf/app` → `/opt/perf/app/spring-petclinic-4.0.0-SNAPSHOT.jar` plus `lib/` (93 jars)

**The app runs from the extracted layout** (`java -jar /opt/perf/app/spring-petclinic-4.0.0-SNAPSHOT.jar`), which is the layout Spring recommends for production.
The first debug run used the executable fat jar. There, every classpath resource lookup goes through Spring Boot's nested-jar handler, whose `UrlJarFiles$Cache` is guarded by one global lock. PetClinic triggers such a lookup for every link on every page, so near saturation that lock dominated the results. See [tests.md §9](tests.md#9-the-spring-boot-nested-jar-lock-explained) for the full explanation.

JVM options, identical for all variants:

| Option | Why |
|---|---|
| `-Xms1g -Xmx1g` | Fixed heap, so heap resizing doesn't differ between variants |
| `-XX:+AlwaysPreTouch` | Heap pages are committed at start, so RSS growth reflects non-heap memory (metaspace, code cache, agent) |
| `-Xlog:gc*,safepoint:file=gc.log` | GC pauses and safepoint time for every variant, including those without JFR |
| G1 GC (default) | Chosen by the JVM for 4 CPUs / 1 GB heap |
| `-Dserver.tomcat.threads.min-spare=200 -Dserver.tomcat.threads.max=200` | Fixed-size Tomcat worker pool (from final campaign #2). With the default pool (min-spare 10, max 200) threads ratchet up during a run and CPU per request rises with them; see [tests.md §11.7](tests.md#117-a-slow-effect-found-in-the-30-minute-runs-the-tomcat-worker-pool-ratchet) |

Variant-specific options:

| Variant | Extra options |
|---|---|
| agent | `-javaagent:/opt/perf/agents/opentelemetry-javaagent.jar -Dotel.service.name=petclinic -Dotel.exporter.otlp.protocol=http/protobuf -Dotel.exporter.otlp.endpoint=http://127.0.0.1:4318 -Dotel.metrics.exporter=none -Dotel.logs.exporter=none` |
| jfr | `-XX:StartFlightRecording=filename=app.jfr,settings=default,disk=true,dumponexit=true,maxsize=2g` |

Agent notes:
- Default sampler (`parentbased_always_on`), so **every request is traced**, which is the worst case.
- Only traces are exported. Metrics and logs exporters are off because the research target is tracing overhead.
- JFR uses `settings=default`, the built-in low-overhead configuration meant to stay on permanently, so its cost is the relevant number to report. The first debug run used `settings=profile`, whose lock-wait events (with stack traces, over 10 ms) amplified the nested-jar lock contention until the app collapsed. `default` records the same events above 20 ms; the lock itself was removed by the extracted layout ([tests.md §9](tests.md#9-the-spring-boot-nested-jar-lock-explained)).

## 5. Trace sink

[`scripts/otelcol-nop.yaml`](scripts/otelcol-nop.yaml): OTLP receiver (gRPC 4317 and HTTP 4318 on 127.0.0.1) → `batch` processor → `nop` exporter.
Spans are really serialized, sent over the loopback network and received, then discarded.
The collector's own metrics endpoint (`127.0.0.1:8888`) reports `otelcol_receiver_accepted_spans`. Each run records this value to prove that instrumentation was active and traces were written.
The collector runs in **every** variant, so the background load is the same everywhere.

## 6. Isolation and metrics collection

Every component runs as a separate systemd transient unit (`systemd-run`), which gives it its own cgroup and a fixed CPU set:

| Unit | vCPUs | Limits | Purpose |
|---|---|---|---|
| `bench-app` | 0–3 | `MemoryMax=4G`, `MemorySwapMax=0` | PetClinic JVM |
| `bench-col` | 4–5 | — | OTel Collector (nop sink) |
| `bench-k6` | 6–11 | `LimitNOFILE=65536` | Load generator |
| sampler, curl, orchestration | 12–15 | — | 1 Hz sampling, readiness probe |

The app has 4 vCPUs, so G1 and the JIT size their thread pools for 4 CPUs. There is no CPU quota, so there is no CFS throttling; only the CPU set limits the app.

[`scripts/sampler.py`](scripts/sampler.py) records once per second into `samples.csv`, on absolute 1 s deadlines timed with `CLOCK_MONOTONIC_RAW`:
- app cgroup `cpu.stat` (`usage_usec`, `user_usec`, `system_usec`), which is the ground truth for CPU and works with or without JFR;
- app cgroup `memory.current`, `memory.stat` `anon` / `file`, process `VmRSS`, thread count, context switches summed over all threads;
- CPU of the collector and k6 cgroups, to check that neither is a bottleneck, and **bytes received by k6**, which measures the load actually delivered;
- whole-VM busy/total/steal jiffies, plus **busy and steal time of the app's own vCPUs**, to detect background noise and hypervisor preemption.

Also per run:
- **`host.csv`** comes from [`scripts/host-sampler.ps1`](scripts/host-sampler.ps1), which runs on the Windows side via WMI (`Win32_PerfFormattedData_Counters_ProcessorInformation`): CPU clock as % of the 4.3 GHz base (boost), utility and busy %. WMI is used because typeperf/Get-Counter counter names are localized on this Windows.
- **`jit.txt`** is `jstat -compiler` every 5 s. It reads the JVM's shared perf-data memory without attaching, and shows when JIT compilation settles.
- k6 is started with `--local-ips 127.0.0.2-127.0.0.17`, which spreads client connections over 16 source addresses, so ephemeral ports can't run out.

## 7. Scripts

| Script | Purpose |
|---|---|
| [`00-install-toolchain.sh`](scripts/00-install-toolchain.sh) | Installs everything in section 3 |
| [`01-build-app.sh`](scripts/01-build-app.sh) | Clones PetClinic at the pinned commit, builds it, extracts the jar |
| [`bench.env`](scripts/bench.env) | Paths, CPU sets, heap and JFR settings |
| [`run-one.sh`](scripts/run-one.sh) | One run: collector → app → startup probe → k6 → final facts |
| [`calibrate.sh`](scripts/calibrate.sh) | Baseline maximum throughput (closed loop) |
| [`run-matrix.sh`](scripts/run-matrix.sh) | 4 variants × 3 load levels, interleaved |
| [`petclinic.js`](scripts/petclinic.js) | k6 workload |
| [`sampler.py`](scripts/sampler.py) | 1 Hz cgroup/proc sampler (raw clock) |
| [`host-sampler.ps1`](scripts/host-sampler.ps1) | 1 Hz Windows host sampler: CPU clock %, utility, busy |
| [`analyze.py`](scripts/analyze.py) | Builds `summary.json/csv` and comparison tables |
| [`flatness.py`](scripts/flatness.py) | Flatness check of every run (success criterion, tests.md §11) |
| [`progress.sh`](scripts/progress.sh) | Live progress of a running matrix: current run, phase, ETA, app CPU/RSS/spans |
| [`plots.py`](scripts/plots.py) | Charts for results.md |

The workflow is also captured as a Claude Code skill: [`.claude/skills/perf-bench/SKILL.md`](../../.claude/skills/perf-bench/SKILL.md).
