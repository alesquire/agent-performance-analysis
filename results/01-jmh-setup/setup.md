# Test environment setup

How the environment for measuring the overhead of the OpenTelemetry Java agent was built and configured.
Every step is scripted in [`scripts/`](scripts/) and can be reproduced from this document.

## 1. Hardware and host OS

| Item | Value |
|---|---|
| CPU | AMD Ryzen 9 9950X: 16 identical Zen 5 cores, SMT (32 threads), 2 CCDs × 8 cores, 32 MB L3 per CCD |
| RAM | 32 GB |
| Host OS | Windows 11 Pro 10.0.26200 |
| Virtualization | WSL 2.6.3.0, kernel 6.6.87.2-microsoft-standard-WSL2 |
| Network | Host traffic is routed through a WireGuard VPN (AmneziaVPN) |

Budget agreed for the test: at most half of the machine, i.e. 16 logical CPUs and 16 GB RAM.

## 2. WSL2 virtual machine

Distro: **Ubuntu 24.04.5 LTS** (`wsl --install -d Ubuntu-24.04`), systemd enabled, cgroup v2.

`C:\Users\Al\.wslconfig`:

```ini
[wsl2]
processors=16
memory=16GB
swap=0
networkingMode=mirrored
dnsTunneling=true
```

| Setting | Why |
|---|---|
| `processors=16`, `memory=16GB` | Limits the VM to the agreed budget (the default was 32 vCPUs and 50% of RAM). |
| `swap=0` | Swapping would distort both the memory and the latency numbers; a run that needs more memory should fail visibly. |
| `networkingMode=mirrored`, `dnsTunneling=true` | In the default NAT mode WSL had no internet access, because the VPN is the host's only route out. Mirrored mode makes WSL share the Windows network stack. It is needed only for installing software; all benchmark traffic stays on `127.0.0.1`. |

Verified after `wsl --shutdown`: `nproc` = 16, 15.6 GiB RAM visible, 0 swap.

### What the 16 vCPUs are

WSL2 runs in a Hyper-V utility VM. Its 16 vCPUs are **not pinned to specific host cores**. The Windows hypervisor schedules them on any free host thread, across both CCDs. The topology Linux reports (8 cores × 2 threads) is synthetic.
On an idle host, Windows fills idle physical cores before SMT siblings, so 16 busy vCPUs normally land on distinct physical cores.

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

[`scripts/sampler.sh`](scripts/sampler.sh) records once per second into `samples.csv`:
- app cgroup `cpu.stat` (`usage_usec`, `user_usec`, `system_usec`), which is the ground truth for CPU and works with or without JFR;
- app cgroup `memory.current`, `memory.stat` `anon` / `file`, process `VmRSS`, thread count;
- CPU of the collector and k6 cgroups, to check that neither is a bottleneck;
- whole-VM busy/total jiffies from `/proc/stat`, to detect background noise.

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
| [`sampler.sh`](scripts/sampler.sh) | 1 Hz cgroup/proc sampler |
| [`analyze.py`](scripts/analyze.py) | Builds `summary.json/csv` and comparison tables |
| [`progress.sh`](scripts/progress.sh) | Live progress of a running matrix: current run, phase, ETA, app CPU/RSS/spans |
| [`plots.py`](scripts/plots.py) | Charts for results.md |

The workflow is also captured as a Claude Code skill: [`.claude/skills/perf-bench/SKILL.md`](../../.claude/skills/perf-bench/SKILL.md).
