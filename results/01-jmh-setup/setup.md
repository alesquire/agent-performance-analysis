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
networkingMode=nat
```

| Setting | Why |
|---|---|
| `processors=16`, `memory=16GB` | Limits the VM to the agreed budget (the default was 32 vCPUs and 50% of RAM). |
| `swap=0` | Swapping would distort both the memory and the latency numbers; a run that needs more memory should fail visibly. |
| `networkingMode=nat` (default) | **Benchmarks must run in NAT mode.** Mirrored mode (`networkingMode=mirrored`, `dnsTunneling=true`) was used only to install software: the host routes all traffic through a VPN, so NAT-mode WSL has no internet. In mirrored mode, however, (1) Linux gets only **4,096 ephemeral ports**, (2) `getifaddrs()` hangs for up to **~1.1 s** under load, which stalled JFR's periodic thread and froze the app at safepoints, and (3) loopback traffic cost the app ~40% more CPU. See [tests.md §11](tests.md#11-cpu-flatness-what-breaks-it-how-it-is-measured-success-criterion). To install something later: switch to mirrored, `wsl --shutdown`, install, switch back. |

Verified after `wsl --shutdown`: `nproc` = 16, 15.6 GiB RAM visible, 0 swap, ephemeral ports 32768–60999.

### Time synchronization

Ubuntu's `systemd-timesyncd` is **masked** (`systemctl mask --now systemd-timesyncd`). Inside WSL it fought WSL's own time sync with Windows:
- `CLOCK_MONOTONIC` ran 5.3% fast;
- the wall clock was stepped back by 1.5–2.4 s every ~32 s.

That corrupted per-second CPU rates, k6 latencies and JVM timers. With it masked, all Linux clocks agree with the Windows high-resolution counter to within 0.001%. Every run records `clock_skew_ppm` (CLOCK_MONOTONIC vs CLOCK_MONOTONIC_RAW) to catch a regression.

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
