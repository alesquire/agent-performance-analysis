# Tests performed

Goal: quantify how much **CPU, RAM and latency** the OpenTelemetry Java agent adds to a Spring Boot application, and separately how much JFR recording adds.
The environment is described in [setup.md](setup.md), and the results are in [results.md](results.md).

Contents:
0. [How the measurement works (at a glance)](#0-how-the-measurement-works-at-a-glance)
1. [Choosing the method: what JMH can and cannot give us](#1-choosing-the-method-what-jmh-can-and-cannot-give-us)
2. [Variants](#2-variants)
3. [Workload](#3-workload)
4. [Run procedure](#4-run-procedure)
5. [Load levels (calibration)](#5-load-levels-calibration)
6. [Test campaigns](#6-test-campaigns)
7. [Analysis](#7-analysis)
8. [Debug findings](#8-debug-findings)
9. [The Spring Boot nested-jar lock explained](#9-the-spring-boot-nested-jar-lock-explained)
10. [Possible follow-ups](#10-possible-follow-ups)
11. [CPU flatness: what breaks it, how it is measured, success criterion](#11-cpu-flatness-what-breaks-it-how-it-is-measured-success-criterion)

---

## 0. How the measurement works (at a glance)

**One run** = one variant at one fixed request rate:
1. A fresh collector and a fresh JVM start.
2. Startup is measured.
3. k6 sends requests at a **constant arrival rate** (open model): 15 min warmup (discarded), then a **15 min measure window** (reported).
4. Several samplers record the whole time.

Variants are compared **at the same request rate**, so any difference in CPU, memory or latency is the cost of what the variant adds.

**Where every number comes from:**

| Reported metric | Source of truth | How |
|---|---|---|
| **CPU** (cores, CPU ms per request) | **Linux cgroup counter** `cpu.stat usage_usec` of the app's systemd unit | The kernel's exact accounting of CPU time used by *every* thread of the app process: request threads, GC, JIT compiler, agent exporter, JFR threads. Sampled every second with a hardware-clock timestamp (`sampler.py`). CPU per request = cores ÷ request rate. |
| **Memory**: RSS, anonymous memory | `/proc/<pid>/status`, cgroup `memory.stat` | Every second during the measure window |
| Memory: metaspace, code cache | `jcmd VM.metaspace`, `jcmd Compiler.codecache` | Snapshot at the end of the run |
| Memory: live Java heap | GC log (`-Xlog:gc`) | Heap occupancy right after each young GC |
| **Latency** p50 / p90 / p99 | **k6, client side** | Time from sending a request to receiving the full response, per 60 s window and for the whole window; includes queueing |
| Startup | Readiness probe in `run-one.sh` | Time and cgroup CPU until the first HTTP 200 |
| Traces written | Collector's counter `otelcol_receiver_accepted_spans` | Proves the agent really exported spans |
| JIT activity, host clock, scheduling | `jstat`, Windows WMI, `/proc/schedstat` | Explaining non-flat runs (§11) |

**JFR is not the source of truth for any reported number.** Four reasons:
1. **JFR is absent in half of the variants.** `baseline` and `agent` run without JFR, so all four variants need a ruler that works the same way in each. The cgroup counter does; JFR doesn't.
2. **JFR is one of the things being measured.** It costs CPU and memory itself (the `jfr` variant quantifies exactly that), so it can't also be the ruler.
3. **JFR's CPU events need careful interpretation.** `jdk.CPULoad` is a fraction of *all* CPUs the OS reports, not of the app's own 4 vCPUs, and `jdk.ThreadCPULoad` is clamped. Cross-check on the diagnostic run (agent + JFR, 60%): `jdk.CPULoad` jvmUser + jvmSystem = 0.1615 → × 16 VM vCPUs = **2.58 cores**, versus **2.50 cores** from the cgroup counter. They agree within 3% once the normalization is known, which confirms the cgroup numbers, but the cgroup counter needs no such interpretation.
4. **The cgroup counter is exact and complete.** It is kernel accounting of every thread, not a sample.

**What JFR *is* used for:**
- **As a test variant:** what does always-on JFR (`settings=default`) cost, and how does it interact with the agent? See §2.
- **As a diagnostic tool:** the recordings (`app.jfr`, kept for every JFR run) found the Spring Boot nested-jar lock (§9) and the `JFR Periodic Tasks` safepoint stall (§11). For root-cause work JFR remains the main instrument; for the headline numbers it is not used.

---

## 1. Choosing the method: what JMH can and cannot give us

The plan suggested JMH (plan task 1: *"check if JMH is suitable for our needs"*). This section is that evaluation.
Sources: the JMH checkout in [`../../jmh`](../../jmh) (version 1.38-SNAPSHOT, profilers in `jmh-core/src/main/java/org/openjdk/jmh/profile`).

### 1.1 What effects an instrumented JVM shows

To judge a measurement tool we need to know which effects it must capture. [jfr-analysis.md](../../jfr-analysis-sample.md) catalogued them for an agent-instrumented Spring Boot service.

> **Scope note.** jfr-analysis.md examined a **different application**, not PetClinic. Its numbers are **not a baseline** for this research and are not compared with our results. It is used here only as a list of the *kinds* of effects (P1–P6) an instrumented JVM shows.

| # | Effect | Mechanism |
|---|---|---|
| P1 | CPU is high after start and decays over minutes | **JIT compilation** of hot code |
| P2 | Extra CPU in the same early window | **The agent rewriting bytecode** (ByteBuddy/ASM) as classes load |
| P3 | CPU pinned at a container limit | A **CFS quota** clipping the real demand |
| P4 | Throttling although average CPU is well below the limit | **Bursty demand** within 100 ms scheduler periods |
| P5 | Latency, lock and safepoint spikes | **Freezes** while throttled |
| P6 | Steady-state CPU | **Per-request agent work**: span creation, attributes, context propagation (`String.hashCode`, `ThreadLocalMap.getEntry` among the hottest frames) |

The research question, *what does the instrumentation cost in CPU, RAM and latency?*, is about **P2 and P6**, and how they show up as P1 and P3–P5 at the process level.

### 1.2 What JMH is, mechanically

JMH (Java Microbenchmark Harness, from the OpenJDK project) turns a method annotated with `@Benchmark` into a measured experiment. At build time an annotation processor generates harness code around the method. At run time JMH does the following:

| Mechanism | What it does | Why it matters |
|---|---|---|
| **Forks** (`@Fork(n, jvmArgsAppend = ...)`) | Each trial runs in a **fresh JVM**. Any JVM flags can be passed, including `-javaagent:...`, `-XX:StartFlightRecording`, GC flags. | Clean A/B comparison of *agent vs no agent* in otherwise identical JVMs. |
| **Warmup iterations** (`@Warmup`) | Runs the code until JIT compilation settles, then discards those numbers. | Steady-state numbers are not mixed with compilation cost. **Warmup cost itself (P1, P2) is thrown away by design.** |
| **Measurement iterations** (`@Measurement`) | Timed iterations, aggregated across iterations and forks with a **99.9% confidence interval**. | A mean *with an error bar*, so a 2% difference can be told apart from noise. |
| **Modes** (`@BenchmarkMode`) | `Throughput` (ops/s), `AverageTime` (time/op), `SampleTime` (per-op time distribution), `SingleShotTime` (one cold call per iteration, no warmup). | `SingleShotTime` is the only mode that measures **cold** behaviour, e.g. startup. |
| **Anti-optimization tools** | `Blackhole`, `@State`, `@CompilerControl`. | Keep the JIT from optimizing away the code under test. Crucial for small methods, irrelevant for an HTTP request. |
| **Parameters** (`@Param`) | Runs the benchmark for each parameter value. | e.g. `agent = off/on`, or one value per endpoint. |
| **Threads** (`@Threads`, `@Group`) | N benchmark threads calling the method concurrently. | Can show contention, but always as a **closed loop**: each thread waits for its call to finish before starting the next. |

### 1.3 Profilers (`-prof <name>`) available in our checkout

| Profiler | Reports | Relevance |
|---|---|---|
| `gc` | Allocation rate, **bytes allocated per operation** (`gc.alloc.rate.norm`), GC count/time | P6: extra bytes the agent allocates per request |
| `mempool` | Peak used size of each memory pool: heap, **Metaspace**, **CodeHeap** | RAM: extra metaspace and code cache. JVM pools only, not process RSS. |
| `cl` | Classes loaded/unloaded per iteration | P2: extra classes the agent loads and defines |
| `comp` | JIT compilation time per iteration | P1: how long compilation continues, with/without the agent |
| `safepoints` | Safepoint count, pause and **time-to-safepoint** percentiles (from `-Xlog:safepoint`) | P5: the classic freeze fingerprint |
| `pauses` | A high-priority thread wakes every 50 µs and records how late it was: **any stall** of the process (GC, safepoint, OS scheduling, CFS throttling) | P3/P5: detects freezes whatever their cause |
| `stack` | Naive sampling of thread states and top frames | P6: rough hot-frame view |
| `jfr` | A JFR recording per fork | P6: full attribution with standard JFR tooling |
| `async` | async-profiler flame graphs (needs the native library) | P6: most accurate hot-frame attribution |
| `perf`, `perfnorm`, `perfasm`, `perfc2c` | Linux `perf` hardware counters per operation, annotated assembly | CPU cycles per request. **Probably unavailable under WSL2**: the Hyper-V VM normally exposes no hardware counters to the guest. |
| `xperfasm`, `dtraceasm`, `xctrace*` | Windows/macOS equivalents | Not applicable |

### 1.4 Mapping each effect to JMH

| # | Question | Can JMH answer it? | How, or why not |
|---|---|---|---|
| **P6** | How much CPU time does the agent add **per request** at steady state? | ✅ **Yes, JMH's strongest contribution** | `AverageTime`/`SampleTime`, `@Param agent on/off`, forks with/without `-javaagent`. Output: **µs/op difference with a confidence interval**, `-prof gc` bytes/op, and `-prof jfr`/`async` for the frames the agent adds. A fixed amount of work per op makes it **immune to load-level noise**. |
| **P2** | How expensive is the agent's class transformation at startup? | ⚠️ **Partly** | `SingleShotTime`, no warmup, many forks. Gives a **startup time distribution** and, with `-prof cl` / `-prof comp`, classes and compile time. Not the *CPU consumed* (wall time hides parallel work); the load test measures that from the cgroup. |
| **P1** | How long does JIT warmup last, and does the agent prolong it? | ⚠️ **Indirectly** | `-prof comp` over many short iterations shows compile time decaying. JMH normally hides warmup, so this needs a deliberately configured run. |
| **RAM** | How much memory does the agent add? | ⚠️ **Partly** | `-prof mempool` shows heap, Metaspace and CodeHeap. It **cannot** see process RSS, thread stacks, native/direct buffers, or exporter queues. |
| **P3** | How much CPU does the process use at a given traffic level? | ❌ **No** | JMH measures time **per operation**, not the CPU% of a server receiving traffic. JMH's own threads run in the same JVM as well. |
| **P4** | Is the demand bursty within 100 ms periods? | ❌ **No** | Burstiness comes from uncoordinated request arrivals across many worker threads. JMH threads issue calls back to back. |
| **P5** | What is the latency under load, including freezes? | ❌ **Not for the server** / ⚠️ freeze detection only | `SampleTime` percentiles come from a **closed loop**: when the server stalls, the benchmark thread stops issuing calls, so the stall is recorded once instead of for every request that would have arrived (**coordinated omission**). Tail latency comes out optimistic. `-prof pauses` / `safepoints` do detect the freezes themselves. |
| **P3 + quota** | How does the agent's overhead interact with a CPU limit? | ❌ **No** (not by itself) | A fork can run in a cgroup with a quota, but without realistic concurrent arrivals the throttling pattern is not representative. |

**The key point about "noise".** The noisy CPU of an instrumented service is **not measurement error**. It is real behaviour: warmup (P1, P2), then a quota clipping bursts (P3, P4), causing freezes (P5).
JMH is built to **remove exactly those effects**: it discards warmup, keeps the load closed-loop and smooth, and averages over forks. That makes it excellent for a **clean per-request number** (P6), and blind to the dynamics that make the process-level picture noisy.
JMH answers *"how much does the agent cost per request, all else equal?"*. It cannot answer *"what will the agent do to my service's CPU and latency?"*.

### 1.5 JMH benchmarks worth adding later (optional)

Output format for B1 (**placeholders, not measurements**):

```
Benchmark                     (endpoint)  (agent)  Mode  Cnt    Score    Error  Units
Req.call                     /owners/1      off  avgt   25   <a>   ± <e>  us/op
Req.call                     /owners/1       on  avgt   25   <b>   ± <e>  us/op
Req.call:gc.alloc.rate.norm  /owners/1      off  avgt   25   <c>   ± <e>   B/op
Req.call:gc.alloc.rate.norm  /owners/1       on  avgt   25   <d>   ± <e>   B/op
```

| Benchmark | Setup | Gives |
|---|---|---|
| **B1: per-request overhead** (P6) | `@Fork(5, jvmArgsAppend = "-javaagent:...")` vs `@Fork(5)`; `@Param` over the 6 endpoints; `@Setup(Level.Trial)` boots PetClinic on a random port inside the fork; one HTTP request over loopback per op; `-prof gc -prof jfr` | Agent cost per request = `b − a` µs and `d − c` bytes, with error bars, per endpoint type |
| **B2: cold start** (P2, partly P1) | `SingleShotTime`, `@Warmup(iterations = 0)`, `@Measurement(iterations = 1)`, `@Fork(20)`; start the app + first request; `-prof cl -prof comp` | Distribution of time to first response and classes loaded, agent on/off |
| **B3: freeze detection** (P3/P5) | B1 with `-prof pauses -prof safepoints`, fork JVM in a cgroup with a CPU quota | Whether the agent's extra work increases stalls. Only valid as a comparison between variants. |
| **B4: instrumentation internals** | The OpenTelemetry project's own JMH benchmarks (span creation, context propagation). `../opentelemetry-java-instrumentation` is only an empty `.git` today, so it needs a real clone first. | *Why* span/context code is hot; measures the library, not our app |

Pitfalls for B1:
- The benchmark's HTTP **client** runs in the same JVM and would be instrumented too, adding client spans. Disable that (e.g. `-Dotel.instrumentation.java-http-client.enabled=false` for `java.net.http`).
- Use a real HTTP call, **not MockMvc**. MockMvc bypasses Tomcat, so the HTTP server span would not be created.

### 1.6 Decision

| Need from the plan | Tool |
|---|---|
| CPU usage increase at realistic traffic | **Load test**: cgroup `cpu.stat` at fixed k6 open-model rates |
| RAM usage increase | **Load test**: RSS, anonymous memory, plus `jcmd VM.metaspace` |
| Latency increase | **Load test**: k6 constant-arrival-rate (no coordinated omission) |
| Startup cost of the agent | **Load test** startup probe (JMH B2 optional for a tighter distribution) |
| Per-request cost, clean and attributable | **JMH B1** (optional deep dive) |

**JMH is suitable as a secondary instrument, not the primary one.** The primary measurement (sections 2–7) is k6 + cgroup counters + JFR.

---

## 2. Variants

A 2 × 2 matrix, so the cost of the agent and the cost of JFR can be separated:

| Variant | Agent | JFR | Answers |
|---|---|---|---|
| `baseline` | – | – | Reference |
| `agent` | ✓ | – | **Cost of the agent** (primary result) |
| `jfr` | – | ✓ | Cost of continuous JFR recording itself (`settings=default`) |
| `agent+jfr` | ✓ | ✓ | Agent plus continuous JFR (the usual setup when diagnosing such an app) |

CPU and memory come from cgroup and `/proc` counters, not from JFR, so they are measured the same way in all four variants.

## 3. Workload

[`scripts/petclinic.js`](scripts/petclinic.js): k6 `constant-arrival-rate` executor. Requests start at a fixed rate whether or not earlier ones have finished, like real users.
The request mix is read-only, because writes would grow the H2 database over a 30-minute run and make runs drift:

| Weight | Request | Exercises |
|---|---|---|
| 10% | `GET /` | MVC + template |
| 10% | `GET /owners/find` | MVC + template |
| 20% | `GET /owners?lastName=` | JPA query (paged list) + template |
| 15% | `GET /owners?lastName=Davis` | JPA query with filter |
| 30% | `GET /owners/{1..10}` | JPA entity with pets and visits |
| 15% | `GET /vets.html` | JPA + paging + template |

Each request produces about 6 spans with the agent: HTTP server, Spring MVC controller, Hibernate/JDBC, template rendering and so on.

## 4. Run procedure

For every run, [`scripts/run-one.sh`](scripts/run-one.sh) does the following:

1. Starts a fresh collector and a **fresh JVM**. Nothing is reused between runs.
2. **Startup measurement:** polls `GET /owners?lastName=` every 50 ms. At the first `200` it records the elapsed time, the app cgroup's CPU time, RSS and the loaded class count (`jcmd PerfCounter.print`).
3. **Warmup phase** (k6 scenario `warmup`) at the target rate. It is discarded and lets JIT compilation settle.
4. **Measure phase** (k6 scenario `measure`) at the same rate. This is the only window that gets reported.
5. After the load: collector span count, `jcmd GC.heap_info` and `VM.metaspace`, then stop (JFR is dumped on exit).

Validity checks for every run: 0 failed requests, 0 dropped iterations (k6 kept up with the target rate), accepted spans > 0 for agent variants, and k6 CPU well below its 6 vCPUs.

## 5. Load levels (calibration)

[`scripts/calibrate.sh`](scripts/calibrate.sh) finds the baseline's maximum throughput using a closed loop with 4 → 64 VUs, a fresh JVM for each step, 120 s warmup and 60 s measure.

**Final configuration** (extracted jar, NAT networking, clock fixed; raw data in [`raw/probe/calibration.txt`](raw/probe/calibration.txt)):

| VUs | req/s | p50, ms | p99, ms | App CPU, cores of 4 | CPU per request, ms | k6 CPU, cores |
|---|---|---|---|---|---|---|
| 4 | 5,928 | 0.55 | 1.47 | 2.41 | 0.41 | 1.20 |
| 8 | 7,889 | 0.82 | 4.46 | 3.08 | 0.39 | 1.49 |
| 16 | **8,627** | 1.30 | 10.96 | 3.38 | 0.39 | 1.58 |
| 32 | 8,078 | 1.67 | 34.95 | 3.37 | 0.42 | 1.52 |
| 64 | 7,965 | 1.50 | 86.17 | 3.39 | 0.43 | 1.51 |

Throughput peaks at about **8,600 req/s** at 16 VUs. With more concurrency throughput drops slightly while p99 keeps rising, which marks saturation. The app never uses more than **~3.4 of its 4 vCPUs**: the rest is lost to contention and waiting, so ~3.4 cores is its *effective* capacity.
k6 needs at most 1.6 of its 6 vCPUs, so it has ample headroom.

**Test levels: 20 / 40 / 60 % of the maximum = 1,720, 3,440 and 5,160 req/s.**
The plan originally said 25 / 50 / 75 %. A 20-minute probe at 75% (6,450 req/s) showed that the heaviest variant (agent + JFR) is then **saturated**: 3.21 cores (≈ 94% of the effective 3.4), p50 11.5 ms, p99 507 ms, 0.8% of requests not delivered. Its latency then measures queueing rather than agent overhead. At 60% the heaviest variant needs ≈ 2.6 cores (≈ 76%). Raw probe data: [`raw/probe/`](raw/probe/).

History: debug #2 (extracted jar, *mirrored* networking) calibrated at ~7,600 req/s. Mirrored-mode loopback cost extra app CPU (§11, N4). Debug #1 (fat jar) saturated at **~2,500 req/s** with **1.2–1.3 ms CPU per request**; [§9](#9-the-spring-boot-nested-jar-lock-explained) explains why.

## 6. Test campaigns

| Campaign | App layout | JFR settings | Warmup | Measure | Runs | Duration | Purpose |
|---|---|---|---|---|---|---|---|
| Debug #1 | fat jar | `profile` | 60 s | 60 s | 12 | ~25 min | Validate the pipeline. Found the jar lock ([§8](#8-debug-findings)). |
| Debug #2 | extracted | `default` | 60 s | 60 s | 12 | ~25 min | Validate the configuration. Exposed the load-generator and networking problems (§11). |
| Smoke / diagnosis | extracted | `default` | 30 s | 30 s | ~10 | — | Clock, networking and safepoint diagnosis (§11) |
| Burn-in probes | extracted | `default` | 15 min | 5 min | 2 (baseline, agent+jfr at 75%) | 40 min | How long burn-in lasts; flatness over 20 min; found saturation at 75% |
| **Final** | extracted | `default` | 15 min (ramp ≤ 2 min) | 15 min (60 s latency windows) | 12 (4 variants × 20/40/60%) | ~6.2 h | Reported results |

The final campaign runs as a systemd service (`bench-campaign`) inside WSL via [`scripts/campaign.sh`](scripts/campaign.sh), which runs the matrix and then all analysis.

Runs are **interleaved**: at each load level the four variants run back to back (baseline → agent → jfr → agent+jfr) before moving to the next level. This way slow drift of the host affects all variants roughly equally.

## 7. Analysis

[`scripts/analyze.py`](scripts/analyze.py) computes per run, over the measure window only:
- **latency:** p50 / p90 / p99 / p99.9 / max from k6;
- **CPU:** average app cores = Δ`usage_usec` / Δt, and **CPU ms per request**;
- **memory:** average and maximum RSS, anonymous memory, metaspace used, class count;
- **GC:** number of pauses, total and maximum pause time, total safepoint time (from `gc.log`);
- **startup:** time to ready, CPU seconds and classes loaded at ready.

Each variant is then compared with `baseline` at the same load level (Δ %). [`scripts/plots.py`](scripts/plots.py) draws the charts.

**Noise is shown with every number**, so differences can be judged against it:

| Metric | Value | Noise shown (tables: `± SD`; charts: whiskers) |
|---|---|---|
| CPU (cores, ms per request) | mean over the measure window | ±1 SD over 60 s slices |
| RSS | mean over the measure window | ±1 SD over 1 s samples |
| Latency percentiles | percentile over the whole measure window | tables: SD over 60 s k6 windows; charts: best .. worst window (latency is skewed, so ±SD would go below zero) |
| Startup (time, CPU, classes) | mean of the 3 runs per variant | ±1 SD across those runs |

In the tables a Δ smaller than the combined SD of the two runs is marked "(≈ noise)".
**Limitation:** with one run per variant and load level, these are *within-run* deviations. They don't capture *between-run* variation (two runs of the same variant can differ, e.g. by thread-pool history in campaign #1), so they are a lower bound on the real uncertainty. Repetitions are needed to measure the between-run part.

## 8. Debug findings

The first debug campaign (fat jar, JFR `settings=profile`, 60 s + 60 s runs) validated the pipeline. It also exposed a problem that decided the final configuration. Raw data: [`raw/debug-fatjar-profile/`](raw/debug-fatjar-profile/).

**Symptom.** At 1,875 req/s both JFR variants collapsed. Throughput halved (935 and 1,043 req/s delivered instead of 1,875), p50 latency went to about 2 s, and k6 dropped about 50,000 requests. Yet the app used only 2.3 of its 4 vCPUs. Even the baseline already had p99 = 90 ms at that rate.

**Cause.** The JFR recording of the collapsed run contained **1.4 million `jdk.JavaMonitorEnter` events**. Almost all were on one lock, `UrlJarFiles$Cache` in Spring Boot's nested-jar loader, with an average wait of 16 ms and a maximum of 384 ms. [§9](#9-the-spring-boot-nested-jar-lock-explained) explains the mechanism.

**Decisions:**
1. **Run the app from the extracted layout** (`java -Djarmode=tools -jar app.jar extract`).
2. **Use JFR `settings=default`** for the JFR variants. That is the configuration meant to stay on permanently.

Other observations from debug run #1 that carried over:
- The agent adds **~24 MB metaspace** and **~4,550 classes (+25%)** at every load level, and **+37% to +96% time to first request**.
- About 6 spans per request reached the sink, and none were refused. The collector used ≤ 0.04 cores, so the sink was never a bottleneck.
- k6 used ≤ 0.67 of its 6 vCPUs, so the load generator was never a bottleneck either.
- One-minute warmup is visibly too short. At 625 req/s the agent variant came out 1.6% *cheaper* than baseline, which is run-to-run noise. The final campaign's 15-minute windows address this.

---

## 9. The Spring Boot nested-jar lock explained

Everything below was verified against the source code of the versions we run: `spring-boot-loader` 4.1.0 and `spring-webmvc` 7.0.8. The stack trace comes from the debug run #1 JFR recording.

### 9.1 What a Spring Boot "fat jar" is

`mvn package` for a Spring Boot app produces one **executable jar** (also called a fat jar or uber jar) that contains the application's own classes *and all its dependency jars inside it*:

```
spring-petclinic-4.0.0-SNAPSHOT.jar
├── META-INF/MANIFEST.MF        Main-Class: org.springframework.boot.loader.launch.JarLauncher
│                               Start-Class: org.springframework.samples.petclinic.PetClinicApplication
├── org/springframework/boot/loader/...   Spring Boot's own class loader code
├── BOOT-INF/classes/           the application's classes and resources (templates, static files)
└── BOOT-INF/lib/*.jar          93 dependency jars, stored *inside* the outer jar
```

The JDK cannot load classes from a jar that sits inside another jar. So `java -jar` starts Spring Boot's `JarLauncher`, which:
- installs its **own URL protocol handler** for `jar:` URLs and a `nested:` scheme, e.g. `jar:nested:/opt/perf/spring-petclinic/target/app.jar/!BOOT-INF/lib/thymeleaf-3.x.jar!/some/resource`;
- creates a class loader whose classpath is **94 such URLs**: `BOOT-INF/classes` plus the 93 nested jars.

### 9.2 How a classpath resource lookup works there

A call such as `ClassLoader.getResource("static/owners/7")` runs as follows:

1. The JDK's `URLClassPath.findResource` **walks the classpath entries one by one** and asks each entry for the resource until one has it. A resource that **does not exist** is looked for in **all 94 entries**.
2. For every entry it builds a `jar:nested:…!/name` URL and calls `URL.openConnection()`. That goes to Spring Boot's `Handler.openConnection` → `JarUrlConnection.open(url)`.
3. `JarUrlConnection.open` needs the `JarFile` object for that nested jar. It asks `UrlJarFiles.getOrCreate(true, jarFileUrl)` → `getCached(jarFileUrl)` → **`Cache.get(url)`**.
4. `UrlJarFiles.Cache` is a pair of plain `HashMap`s. Every access is wrapped in **`synchronized (this)`**, and there is **one cache instance for the whole JVM**, held in a static field of `JarUrlConnection`:

   ```java
   // spring-boot-loader 4.1.0, UrlJarFiles.java
   private static final class Cache {
       private final Map<JarFileUrlKey, JarFile> jarFileUrlToJarFile = new HashMap<>();
       JarFile get(URL jarFileUrl) {
           JarFileUrlKey urlKey = new JarFileUrlKey(jarFileUrl);
           synchronized (this) {
               return this.jarFileUrlToJarFile.get(urlKey);
           }
       }
       ...
   ```

5. The key, `JarFileUrlKey`, is built from the URL string and compared **case-insensitively**. This matches the hot methods in the fat-jar profile: `String.equalsIgnoreCase`, `StringLatin1.regionMatchesCI`, `StringLatin1.toLowerCase`, `StringLatin1.hashCode`, `URL.<init>`.

So each **missing** resource costs about **94 URL constructions, 94 case-insensitive key computations and 94 acquisitions of the same global lock**. The JDK's `URLClassPath.getLoader(int)`, which hands out the classpath entries, is synchronized as well and also showed up in the profile.

Each critical section is tiny, a single `HashMap.get`. The problem is **frequency**: every Tomcat worker thread goes through the same lock thousands of times per second. When a monitor is contended, HotSpot inflates it, and waiting threads spin and then **park and unpark**, which costs context switches and CPU while doing no useful work.

### 9.3 Why PetClinic hits it on every request

Resource lookups normally happen at startup. PetClinic does them **on every page render**, through this chain (stack from the recording):

```
Thymeleaf  th:href="@{/owners/7}"                      every link in every rendered page
 → StandardLinkBuilder.processLink
 → JakartaServletWebExchange.transformURL
 → HttpServletResponse.encodeURL
 → ResourceUrlEncodingFilter (response wrapper)        registered because the resource chain is active (webjars)
 → ResourceUrlProvider.getForLookupPath                does this link belong to a static-resource handler?
     static handler pattern is "/**" → yes, every link matches
 → CachingResourceResolver → LiteWebJarsResourceResolver → PathResourceResolver
 → ClassPathResource.isReadable()                      one lookup per configured static location
 → ClassLoader.getResource()                           → §9.2, 94 nested jars, global lock
```

- **Every link counts.** `ResourceUrlEncodingFilter` lets Thymeleaf rewrite resource links to versioned URLs. To know whether a link is a static resource, Spring has to try to resolve it. Because the static handler is mapped to `/**`, *all* links are candidates, including `/owners/7`, `/owners/new` and paging links, not just CSS/JS.
- **Misses are never cached.** `CachingResourceResolver` stores only successful resolutions (`spring-webmvc` 7.0.8, `CachingResourceResolver.resolveUrlPathInternal`: `if (resolvedUrlPath != null) { this.cache.put(key, resolvedUrlPath); }`). A real CSS file is resolved once and cached. A page link is not a file, so it is **looked up again on every render**.
- A page such as the owners list has dozens of links. Each link is checked against every static location, and each check walks all 94 nested jars under the global lock. That adds up to thousands of lock acquisitions per HTTP request.

### 9.4 How it affected performance (measured)

Baseline (no agent, no JFR), same machine, same 4 vCPUs, same workload:

| | Fat jar (`java -jar app.jar`) | Extracted (`java -jar /opt/perf/app/app.jar`) | Change |
|---|---|---|---|
| Max throughput | ~2,500 req/s | **~7,600 req/s** | **×3** |
| CPU per request | 1.2–1.3 ms | **0.45–0.5 ms** | **−60%** |
| p99 at 4 VUs | 4.70 ms | **1.93 ms** | −59% |
| CPU in use at saturation | 3.3 of 4 cores | 3.45 of 4 cores | |

Roughly **60% of each request's CPU time went to this lookup path**: URL objects, key hashing, spinning and parking on the lock. At saturation the app could not use all its CPUs because threads were **waiting for the lock** instead of running.

### 9.5 Why JFR `profile` turned it into a collapse

JFR's `profile` configuration enables `jdk.JavaMonitorEnter` with a 10 ms threshold and a stack trace. HotSpot writes that event **after the thread has acquired the monitor, while it still holds it**. So every recorded long wait adds stack-walking and event-writing time *inside* the critical section, which makes the next waiter wait even longer.
Near saturation this is a positive feedback loop. The debug run recorded 1.4 million such events, and throughput dropped by half.

JFR `default` records the same event, also with a stack trace, but only for waits over **20 ms** (checked in the JDK 25 `default.jfc`). With the waits seen here (16 ms average, up to 384 ms), `default` would have recorded fewer events but would not have removed the problem.
**The real fix is removing the lock (the extracted layout). Switching to `default` does not fix it.** `default` was chosen because it is the configuration meant for always-on use, so its overhead is the relevant number to report.

### 9.6 Why it matters for this research

- **It would distort the overhead figures.** With 60% of the request cost spent in a class-loader lock, the agent's extra work would be divided by an inflated baseline and look smaller in percent. Contention also makes cost non-linear, so small additions (the agent, JFR) can push the app into a much worse state than their own cost justifies.
- **It is an application/packaging artifact, not agent overhead.** We want to measure the agent, so we remove it (extracted layout).
- **It is still a real finding** for anyone running Spring Boot fat jars (Spring Boot 3.2 or newer uses this loader). Frequent runtime lookups of *missing* classpath resources from many threads can hit it. Examples are the resource chain with `encodeURL`, as here, and repeated `getResource`/`ServiceLoader`/bundle lookups that miss.

### 9.7 Ways to avoid it in a real application

| Option | Effect | Status |
|---|---|---|
| **Run the extracted layout** (`java -Djarmode=tools -jar app.jar extract`, then `java -jar extracted/app.jar`) | Dependencies become ordinary jars on the classpath. The JDK's own jar loader looks entries up in each jar's central directory with no Spring global lock. Spring recommends this layout for production; it is also the prerequisite for CDS / AOT caching. | **Used in this research** |
| Narrow the static-resource pattern, e.g. `spring.mvc.static-path-pattern=/resources/**` | Page links no longer match a resource handler, so they are not resolved as files | Not tested here |
| Disable the resource chain / `ResourceUrlEncodingFilter` if versioned resource URLs are not needed | No resource resolution during link rendering | Not tested here |

Note that the extracted layout removes the **lock**, not the **lookups**. The misses still walk 94 jars; each check is just cheap and uncontended. The remaining cost of those lookups can be read from the JFR recordings of debug run #2 and the final campaign.

---

## 10. Possible follow-ups

Not part of the agreed plan; listed for discussion.
- **CPU-limited scenario.** The app currently gets 4 vCPUs with no quota, which measures pure overhead. One extra scenario with `CPUQuota=100%` (1 core) would show how the agent's startup cost (P2) and per-request cost (P6) turn into throttling and latency (P3–P5).
- **JMH B1** (§1.5) for a clean per-request cost with error bars, if the load-test numbers need a finer breakdown.

---

## 11. CPU flatness: what breaks it, how it is measured, success criterion

**Expectation.** After burn-in the load is constant, so app CPU and latency should be **flat**. Earlier attempts at similar measurements showed CPU graphs with up to **5× dispersion**.
Flatness is therefore both a **success criterion** and a **validity check**: an overhead number taken from a non-flat window measures noise or drift, not the agent.

### 11.1 What we saw in the debug runs

Applying the flatness analysis ([`scripts/flatness.py`](scripts/flatness.py)) to the first debug campaigns showed two very different pictures of the *same* data:

| Resolution | Typical worst deviation from the mean | Worst max/min ratio |
|---|---|---|
| 1 s samples | 30–90%, up to 331% | **up to 11.5×** |
| 10 s buckets | 1–12% (except JFR `profile` runs) | 1.0–1.3× |

Looking at the raw series explained the 1-second chaos: **the sampler's clock jumped backwards by 0.6–2.4 s about every 30 s**. It was a measurement artifact, not CPU behaviour (§11.2, source A1).

It also showed one **real** effect: burn-in. At 3,800 req/s the app ran at 3.7–3.8 cores (its 4-vCPU ceiling) for the first ~35 s while the JIT compiled, then fell to ~2.3 and was still at 1.4–1.8 after one minute. A 60 s warmup is far too short; the trend inside the measure window reached −15%.

### 11.2 What can prevent CPU from being flat, and what actually did

Every candidate cause was checked against the data. Status legend:
- ✅ **Confirmed cause**: shown by data to make CPU (or its measurement) non-flat here. Fixed, unless stated otherwise.
- ❌ **Ruled out**: measured, and not a cause in this setup.
- 🛡️ **Prevented by design**: the setup excludes it, so it couldn't occur and wasn't tested.
- ❔ **Not observable / not proven**: can't be measured from inside WSL, or the evidence is inconclusive.

Evidence comes from the debug runs, the diagnosis runs, final campaign #1 (default Tomcat pool, 12 runs × 15 + 15 min) and the two fixed-pool probes at 60%.

| # | Candidate cause (how it would show) | Status | Evidence and explanation | Mitigation |
|---|---|---|---|---|
| **A1** | **WSL clock stepping and slewing**: fake spikes and dips at 1 s resolution | ✅ **Confirmed: the main source of the "up to 5–11×" dispersion** | NTP inside WSL fought the host time sync: CLOCK_MONOTONIC +5.33%, wall clock stepped back 1.5–2.4 s every ~32 s. 1 s CPU max/min ratio reached **11.5×** in debug runs; worst 1 s deviation **2.5–3.2%** after the fix (§11.3, §11.6). `clock_skew_ppm` = 0 in every run since. | `systemd-timesyncd` masked; sampler on `CLOCK_MONOTONIC_RAW` |
| A2 | Too-fine resolution: every GC, scheduler slice or export becomes a spike | ✅ **Confirmed, at 1 s only** | The worst single 1 s sample in a 15 min window deviates 17–65% from the mean, while the 10 s buckets have SD 1–5%. These are real short events (GC pauses, k6/exporter batches), but they average out within seconds and don't change the mean. | Criterion uses 10 s buckets; 1 s reported for information |
| A3 | Wrong normalisation (JFR `jdk.CPULoad` per *host* CPU, `ThreadCPULoad` clamped) | 🛡️ **Prevented by design** | CPU is never taken from JFR: it comes from the app's cgroup `cpu.stat`. | cgroup counters |
| A4 | Idle tail inside the measure window | ✅ **Confirmed artifact** | Load end was recorded 1–2 s late, so the last seconds (~0 CPU) were inside the window: "1 s deviation ≈ 100%" at the window edge, mean CPU low by up to 3% on 60 s windows. | Window ends at the *scheduled* end of the load |
| B1 | Load not constant: CPU follows the load | ❌ **Ruled out** (after N1/N2 were fixed) | Delivered load (k6 bytes/s, 10 s buckets) flat within **0.0–2.3%** in every final run; at most 0.05% of requests not delivered. In debug #2 the load did wobble, but only as a consequence of N1/N2. | Open-model k6, one continuous scenario |
| B2 | Closed-loop load generator: throughput follows latency | 🛡️ **Prevented by design** | k6 constant-arrival-rate executor (closed loop only for calibration). | Open model |
| B3 | Starved load generator: load dips when k6 pauses | ❌ **Ruled out** | k6 used at most **2.0 of its 6 vCPUs** (10 s peaks); its periodic Go GC spikes (~every 7 s) don't show in the delivered load (B1). | 6 dedicated vCPUs |
| **C1** | **JIT burn-in**: high CPU after start, decaying; downward trend | ✅ **Confirmed in short runs**, ❌ **ruled out for the final runs** | Debug #2 (60 s warmup): CPU at the 4-vCPU ceiling for ~35 s, −15% trend in the measure window. Final runs: compile activity drops to ~0 within **~60 s** of start; compile time *inside* the 15-min measure window is only **0.4–2.2 s** (≤ 0.25% of one core). | 15 min warmup |
| C2 | Deoptimization / recompilation: humps after warmup | ❌ **Ruled out** | `Invalid` = **0** in all 14 long runs; the few compile blips in `jit.txt` are far too small (C1). | — |
| C3 | GC cycles (G1 concurrent / mixed collections) | ❌ **Ruled out** | Old gen flat at **~50 MB** for 30 min; G1 concurrent-start and mixed GCs only in the first ~2 s (startup); young GCs (1–2 per second) average out within a 10 s bucket. | Fixed heap, `AlwaysPreTouch` |
| **C4** | **Pools and caches still filling**: slow drift | ✅ **Confirmed: the Tomcat worker-pool ratchet** (§11.7) | In all four 40% default-pool runs the pool was **still growing during the measure window** (65→98, 70→103, 81→125, 81→125 threads). CPU per request rose with it (**correlation +0.70 … +0.93** inside the window) and the window trended **+5.2 … +12.4%**, failing the criterion. RSS grew **+33–34 MB** in the runs whose pool grew by ~33 threads (≈ 1 MB stack per thread); with the fixed pool RSS grows only +3–6 MB. No other cache growth was found. | Fixed pool `min-spare = max = 200` (verification: §11.8) |
| C5 | Periodic background work (span export batches, JFR periodic events, pool housekeeping) | ❔ **Not isolated; at most a 1 s effect** | Not separated from other 1 s noise (A2). At 20% load the 10 s buckets of the JFR and agent runs are as flat as baseline (SD 1.1–1.7%), so any periodic work averages out at that resolution. | 10 s buckets |
| **D1** | **Lock contention**: CPU not proportional to load; possible collapse | ✅ **Confirmed in debug #1** (fat jar), ❌ **absent in the final setup** | Fat jar: global `UrlJarFiles$Cache` lock, 1.4 M contended monitor events, collapse with JFR `profile` (§9). Extracted layout: throughput ×3, no collapse. | Extracted jar layout |
| D2 | Near saturation: queueing makes CPU and latency unstable | ✅ **Confirmed at 75%** (mainly latency) | 75% probe: agent + JFR at ~94% of the effective capacity, p50 11.5 ms, p99 507 ms, 0.8% of requests not delivered; CPU itself still within ±7.5%. At 60% latency per window still varies more (p50 spread ±15–25%) than at 20–40%. | Top level lowered to 60% |
| **E1** | **CPU frequency boost**: CPU time per request follows the clock | ❌ **Ruled out** | Host clock **120–125% of base** (SD 0.6–0.9%) in all 40/60% runs; 112–125% (SD 3.6–4.0%) in the 20% runs, which were nonetheless the flattest (SD 1.0–1.7%). | Recorded per run (`host.csv`) |
| **E2** | **SMT siblings / vCPU placement by the hypervisor, core parking by the Windows power plan** | ✅ **Likely cause of the remaining 60% drift under the "Balanced" plan** (supported, not proven) | Under "Balanced", 4 of 5 afternoon runs switched between two CPU levels: +12% CPU for the same work, k6 slower too, 4× preemption, no change in JVM signals. One identical run under "High performance" (no core parking; per-CPU host data recorded) was flat: SD 1.7% vs 3.9–4.4%, worst bucket 5.1% vs 11–14%, 0 parked CPUs (§11.9). Steal time stays 0% (Hyper-V doesn't report it to WSL). | **Windows power plan "High performance"**; per-CPU host data recorded (`DIAG=1`) |
| E3 | Windows background activity | ❔ **No evidence found, not proven absent** | Host busy 8–20% on average (mostly WSL itself), peaks 29–50%. The host was low on memory during final #1 (4 GB free at 07:05), but no CPU step lines up with it. Not systematically correlated. | Keep the host quiet |
| E4 | CPU quota throttling | 🛡️ **Prevented by design** | No CPU quota on the app unit (`throttled_usec` empty). | Only `AllowedCPUs` |
| **N1** | **Ephemeral port exhaustion** | ✅ **Confirmed** (debug #2) | `cannot assign requested address`: 22% of requests failed at 3,800 req/s, 100% at 5,700 req/s; mirrored networking allowed only 4,096 ports. | NAT (28k ports), `--local-ips` ×16, `maxVUs` ≤ 1000 |
| **N2** | **Connection bursts** from new k6 scenarios | ✅ **Confirmed** (diagnosis runs) | Stalls of 1–6 s with app *and* k6 idle, starting exactly at each new window scenario (accept-queue overflow → SYN drop → 1 s retry). | One continuous k6 scenario |
| **N3** | **`getifaddrs()` hanging in mirrored networking**, blocking JFR's periodic thread | ✅ **Confirmed** (diagnosis runs) | Time-to-safepoint up to **7.6 s**; the straggler named by `-XX:+SafepointTimeout` was `JFR Periodic Tasks`. `getifaddrs` under load: up to **1,140 ms** in mirrored mode, **0.1 ms** in NAT. | NAT networking |
| N4 | Mirrored-mode loopback cost | ✅ **Confirmed, a level shift rather than noise** | Same load: **3.35 vs 2.38 cores** (mirrored vs NAT). | NAT networking |

**Summary.**
- **Seven confirmed causes made CPU look or be non-flat:** A1 and A4 (measurement), N1–N4 (environment), and C4 (thread-pool growth).
- **Two more appeared only in special conditions:** C1 in short runs, D2 near saturation.
- **Three are prevented by design** (A3, B2, E4), and **six are ruled out by data** (B1, B3, C2, C3, E1, plus C1 for the final runs).
- **Three can't be fully excluded** (C5, E2, E3), but at 10 s resolution they amount to a few percent at most.

### 11.3 The WSL clock problem (A1) in detail

Measured over 60 s against the Windows host's performance counter (QPC):

| WSL clock | Error vs host | Who uses it |
|---|---|---|
| `CLOCK_MONOTONIC_RAW` (TSC) | **+0.01%** | cgroup CPU accounting |
| `CLOCK_MONOTONIC` | **+5.33%**, varying | k6 latency timers, JVM `System.nanoTime`, `sleep` |
| `CLOCK_REALTIME` (wall clock) | **+2.55%**, plus backward steps of 1.5–2.4 s every ~32 s | `date`, the old sampler |

Cause: Ubuntu's `systemd-timesyncd` (NTP) was active inside WSL. It fought WSL's own host time sync: the NTP client slewed the kernel clock while the host periodically stepped it back.
Consequences if left unfixed:
- CPU rates computed per wall-clock second were wrong by up to ±100% for single samples.
- k6 latencies and JVM timers were inflated by ~5%, **by an amount that changes over time**. That is itself a source of non-flat latency.

Fix:
- `systemd-timesyncd` disabled (WSL syncs the clock from Windows).
- WSL restarted to clear the kernel's frequency correction.
- The sampler now timestamps with `CLOCK_MONOTONIC_RAW`.
- Every run records `clock_skew_ppm` (MONOTONIC vs RAW), so a regression shows up in the data.

### 11.4 Measurements taken for the flatness check

Per run (all at 1 Hz unless stated):

| File | Content | Used for |
|---|---|---|
| `samples.csv` | App cgroup CPU (user/system), memory, RSS, threads, **voluntary/involuntary context switches**; collector and k6 CPU; **k6 bytes received** (`k6_rchar`); whole-VM busy time; raw-clock timestamp | CPU series (primary), load series (B1), contention (D1), noise (E3) |
| `host.csv` | Windows host: **`% Processor Performance`** (clock speed relative to base), `% Processor Utility`, `% Processor Time` | Frequency (E1), host noise (E3) |
| `jit.txt` | `jstat -compiler` every 5 s: methods compiled, invalidated, total compile time | Burn-in (C1), deoptimization (C2) |
| `gc.log` | GC pauses, concurrent cycles, safepoints | C3 |
| `k6-summary.json` | Latency percentiles per measure window (`m000`, `m001`, …; 60 s in the final campaign) | Latency flatness |
| `run.json` | `clock_skew_ppm` | A1 regression check |

### 11.5 Success criterion

A run passes when, **over its measure window**:

| Check | Rule | Role |
|---|---|---|
| **CPU flat** | At least **95% of the 10 s buckets** of app CPU are within **±10%** of the window mean, **and** the linear trend across the window is within **±5%**. The strict form (every bucket within ±10%) is reported alongside. | **Primary success criterion** |
| Load flat | k6 bytes received per 10 s within ±2% of the mean; 0 dropped iterations | Prerequisite: if the load wobbles, the CPU check is not meaningful |
| Latency flat | Per-window p50 within ±10% of the mean; p99 reported | Secondary; p99 naturally varies more |
| Burn-in over | Compile time in `jit.txt` grows by < 1% of its total during the measure window | Explains a failing trend |
| Clock healthy | \|`clock_skew_ppm`\| < 100 | Measurement validity |

Why 10 s buckets rather than 1 s: at 1 s, real but irrelevant events (a mixed GC, a span export batch, a scheduler hiccup) move single samples by 10–30%. They don't change the average overhead, which is what this research measures. 1 s statistics are still reported, so any large short-term effect stays visible.

Why "95% of buckets" rather than "every bucket": a 15-minute window has ~90 buckets. With the strict rule a single 10 s blip fails an otherwise flat run. That happened in the gate probe for final #2: agent + JFR had SD 3.9% and trend 2.2%, but one bucket of 89 was at +11.2%. The 95% rule allows at most ~4 outlying buckets, and the trend limit still catches real drift: under it the ratcheting 40% runs of final #1 (trends 5–12%) still fail.

If a run fails the criterion, the signals above tell why (trend + compile time → burn-in; frequency change → host; context switches → contention). The run is then repeated or the finding reported, rather than averaged over.

### 11.6 Result of the fixes: before and after

The same 5,700 req/s test (30 s warmup + 30 s measure), before and after fixing A1, A4, N1–N4:

| | Before (mirrored networking, NTP active, per-window scenarios) | After (NAT, NTP masked, one scenario) |
|---|---|---|
| Worst **1 s** CPU deviation from the mean | 96–3,105% (max/min up to **11.5×**) | **2.5–3.2%** |
| Worst **10 s** CPU deviation | 9–54% | **0.9–1.0%** |
| Delivered load deviation (10 s) | 11–46% | **0.0–0.1%** |
| Requests not delivered (shortfall) | 3,000–94,000 | 0–1 |
| Latency p50 deviation per window | 25–179% | 1.7–3.1% |
| Time-to-safepoint stalls (JFR run) | up to 7.6 s | none |
| App CPU for the same load (baseline) | 3.35 cores | 2.38 cores |

**The "up to 5× dispersion" seen in earlier measurement attempts is reproduced and fully explained by environment and measurement artifacts, not by the JVM or the agent.** With constant load and after JIT compilation settles (under 30 s at this rate; see `jit.txt`), app CPU is flat within a few percent even at 1-second resolution.
Long burn-in probes (15 min warmup) check whether slower effects (cache filling, G1 adaptation, late recompilation) appear over longer periods; results are in [results.md](results.md).

### 11.7 A slow effect found in the 30-minute runs: the Tomcat worker-pool ratchet

The first final campaign ([`raw/final/`](raw/final/), default Tomcat settings) passed the criterion at 20% load (4/4 runs, ±2.7–7.7%), but **failed it at 40% and 60% (8/8 runs, ±6–15%, trends up to +12%)**, although the delivered load was flat within 2.3%.

[`timeline.py`](scripts/timeline.py) charts showed CPU stepping up during the runs, at different moments in each run. Candidate causes were checked one by one:

| Candidate | Evidence | Verdict |
|---|---|---|
| G1 old-gen growth → concurrent/mixed cycles | Old gen flat at ~50 MB for 30 min; concurrent start and mixed GCs only during the first 2 s | ✗ |
| Late JIT recompilation | Compile activity ~0 after the first minute; a few tiny blips | ✗ |
| Host clock / host load / steal | Clock flat at ~123% of base; steal 0; host busy unchanged | ✗ |
| Load change | k6 bytes/s flat within 2.3% | ✗ |
| **Tomcat worker threads** | Thread count grows during the run (48 → 97, 74 → 217, 79 → 236) and never shrinks. **At 40% the pool is still growing inside the measure window, and CPU per request correlates with it at +0.70 … +0.93 there** (all 4 runs, trends +5 … +12%). At 60% most growth happens before the measure window, so the in-window correlation is weak (−0.19 … +0.22). *Correction: an earlier figure of "+0.69 … +0.94 in 7 of 8 runs" was computed from 200 s on, i.e. including warmup.* At 20% the pool barely grows (43 → 51) and CPU is flat | ✓ (at 40%) |

Mechanism:
- A short burst of concurrency (a GC pause, a scheduling hiccup) makes Tomcat's executor create extra workers, up to `server.tomcat.threads.max` (200).
- The executor hands tasks to whichever worker is waiting, so the work is spread over *all* of them, and none ever idles for the 60 s it needs to be retired. The pool only grows.
- With more threads cycling through the same 4 vCPUs, caches are colder and each request costs more CPU (+5–15% here).
- How far the pool has grown depends on the run's random history. CPU per request therefore drifts within a run and differs between runs.

**Fix for the benchmark:** a fixed-size pool, `-Dserver.tomcat.threads.min-spare=200 -Dserver.tomcat.threads.max=200`, for all variants (`APP_PROPS` in `bench.env`). 200 is Spring Boot's default maximum, i.e. the state a long-running server ratchets towards. With it the JVM has 228–230 threads from start to end.
The final campaign was repeated with the fixed pool ([`raw/final2/`](raw/final2/)), after a gate: two 30-minute probes at 60% load had to pass the flatness criterion first ([`scripts/gated-final.sh`](scripts/gated-final.sh)).

**Relevance beyond the benchmark:** the ratchet means a long-running Spring Boot/Tomcat service's CPU per request depends on its thread-pool history. Combined with an agent that adds per-request work (thread-local context, span objects), this is one more source of "CPU is different from run to run" in production measurements.

### 11.8 Verification: does a fixed thread pool reduce CPU deviation?

**Hypothesis.** A fixed-size Tomcat pool (`min-spare = max = 200`) removes the ratchet (§11.7) and therefore reduces the CPU deviation inside the measure window.

**What the mechanism predicts.** A fixed pool can only help where the default pool is **still growing during the measure window**. Where the default pool has already reached its final size before measuring starts, a fixed pool should make little difference.

**Test design.** Matched pairs: same variant, same load (5,160 req/s = 60%), same schedule (15 min warmup + 15 min measure), same machine and scripts. The only change is the pool setting. Default-pool runs come from final campaign #1, fixed-pool runs from the gate probes of campaign #2. Produced by [`scripts/compare_pool.py`](scripts/compare_pool.py); data in [`raw/pool-comparison/`](raw/pool-comparison/).

| Metric | baseline 60%: default | baseline 60%: **fixed** | agent+jfr 60%: default | agent+jfr 60%: **fixed** |
|---|---|---|---|---|
| JVM threads during the measure window | 140–218 (growing) | 228 (constant) | 228–238 (already at max) | 237–239 (constant) |
| **CPU SD, 10 s buckets (% of mean)** | **5.0%** | **1.9%** | **4.8%** | **4.0%** |
| Worst 10 s bucket | 10.3% | 4.9% | 10.9% | 10.4% |
| 10 s buckets within ±10% | 97.7% | 100% | 96.6% | 98.8% |
| **Trend across the 15-min window** | **+4.8%** | **+2.5%** | **−3.6%** | **+2.2%** |
| CPU per request, 60 s slices (mean ± SD) | 0.453 ± 0.013 ms | 0.430 ± 0.006 ms | 0.526 ± 0.014 ms | 0.488 ± 0.014 ms |
| RSS growth during the window | +16 MB | +3 MB | +13 MB | +6 MB |
| Brown–Forsythe test on 60 s slices (H0: same dispersion) | SD ratio 1.97, **p = 0.08** | | SD ratio 0.94, p = 0.85 | |

![CPU during the measure window, default vs fixed pool](raw/pool-comparison/pool-timeline.png)

![CPU dispersion and trend, default vs fixed pool](raw/pool-comparison/pool-dispersion.png)

**Reading the evidence:**
1. **Baseline at 60%, where the default pool was still growing (140 → 218): dispersion fell 2.6× (SD 5.0% → 1.9%), the worst bucket halved (10.3% → 4.9%) and the trend halved.** This is what the hypothesis predicts. The formal test gives p = 0.08: suggestive, not significant at 5%. With 15 slices per run and one run per side the test has little power.
2. **Agent + JFR at 60%, where the default pool was already at its maximum: no meaningful change** (SD 4.8% → 4.0%, p = 0.85). This is also what the mechanism predicts: there was no ratchet left to remove.
3. **The trend criterion improved in both pairs** (all |trend| ≤ 2.5% with the fixed pool).
4. Both fixed-pool runs also used **5–7% less CPU per request**. For the baseline this fits "pool growth costs CPU". For agent + JFR both runs had ~230 threads, so this gap must partly be **between-run variation**, which a single run per side can't separate (§7, limitation).

**Verdict so far: supported, not yet proven.**
- The mechanism is confirmed at 40% (in-window correlation +0.70 … +0.93, §11.7).
- The one matched pair where the pool was still growing shows the predicted 2.6× reduction, and the pair where it wasn't shows none.
- The statistical evidence is still weak (n = 1 run per side).

**Decisive test, pending.** Final campaign #2 (fixed pool, all 12 runs) repeats the **40% level, where all four default-pool runs failed** on +5 … +12% trends. If the fixed-pool 40% runs are flat (trend ≤ 5%, SD clearly below the default runs'), the hypothesis is confirmed exactly where the effect was measured.

**Result of the decisive test (final campaign #2, 40% level):**

| 40% run | Default pool (final #1): trend / SD / flat | Fixed pool (final #2): trend / SD / flat |
|---|---|---|
| baseline | +5.2% / 3.5% / no | **+1.3% / 2.4% / yes** |
| jfr | +10.3% / 4.3% / no | **−0.4% / 2.8% / yes** |
| agent | +5.2% / 3.1% / no | **+0.8% / 3.1% / yes** |
| agent + jfr | +11.6% / 5.0% / no | +12.2% / 7.2% / no |

**Three of four runs went from failing to flat**, and their drifts (+5 … +10%) disappeared, at the level where the default pool was still growing during measurement. **The hypothesis is confirmed for the ratchet-driven drift.** The fourth run (agent + jfr) started at 12:55, the first of a series of afternoon runs that drifted for a *different* reason, which affected the fixed-pool runs too. See §11.9.

### 11.9 The remaining instability at 60%: Windows power plan

**Observation (final campaign #2, fixed pool, Windows "Balanced" power plan):**
- From 12:55 on, 4 of 5 runs drifted upward by 7–13% at constant thread count, constant load, constant JIT/GC activity and a constant host clock: 40% agent + jfr, and 60% baseline / jfr / agent.
- CPU switched between **two levels** (e.g. baseline 2.22 vs 2.48 cores). In the high state the app needed +12% CPU for the same work, **k6 also needed more CPU**, and the app's threads were preempted **4× more often** (124 → 527 involuntary context switches/s).
- Something outside the JVM was intermittently slowing the vCPUs down.

**Hypothesis:** core parking / core packing by the Windows "Balanced" power plan. Windows parks idle cores and packs busy threads (here: the WSL VM's vCPU threads) onto fewer physical cores, so vCPUs end up sharing a core with an SMT sibling and run slower.

**Diagnostic test** ([`raw/diag-60pct/`](raw/diag-60pct/)): one agent + JFR run at 60% (5,160 req/s), 5 min warmup + 15 min measure, **identical configuration except the power plan switched to "High performance"** (no core parking). Additional data per run (`DIAG=1`):
- per vCPU: run-queue wait (`/proc/schedstat`), busy and steal time, network softirqs;
- app CPU per thread group (Tomcat workers, GC, JIT, JFR, agent exporter);
- **per Windows logical CPU:** parking status, clock and utilization, plus which physical cores had both SMT threads busy (`host-cpus.ps1`; topology from the Windows API: logical CPUs 2k and 2k+1 share core k).

| Same variant, same load (agent + jfr, 60%) | Balanced (gate probe) | Balanced (final #2) | **High performance (diag)** |
|---|---|---|---|
| CPU SD over 10 s buckets | 3.9% | 4.4% | **1.7%** |
| Worst 10 s bucket | 11.2% | 13.9% | **5.1%** |
| Buckets within ±10% | 98.9% | 98.9% | **100%** (strict rule also passes) |
| Trend | +2.2% | −1.1% | +3.0% |
| Parked logical CPUs | (not recorded) | (not recorded) | **0 throughout** |
| Host clock, % of base | ~123% | ~122% | ~103% (more cores awake, less single-core boost) |

![Diagnostic run: CPU per request and candidate causes](raw/diag-60pct/diag-timeline.png)

**Result:**
- **The instability did not appear.** CPU per request stayed within 0.47–0.51 ms, with no two-level switching, and core parking was 0 throughout.
- The remaining ±2% wobble correlates with run-queue wait (+0.44), involuntary context switches (+0.53) and host busy (+0.68): ordinary scheduling interference of harmless size.
- Side observation: k6's own CPU creeps up from 1.29 to 1.40 cores over 15 min (accumulating latency samples), while the delivered load stays flat (±0.2%).

**Verdict: the power-plan hypothesis is supported, not proven.** In "Balanced" the drift was intermittent (some runs at 60% were flat even then), so one flat run under "High performance" is consistent with the hypothesis but could also be luck. A proof needs an A/B series alternating the two plans (e.g. 2 × 2 runs at 60%, ~80 min). Either way, **all further runs use "High performance"** and record the per-CPU host data, so a recurrence would be visible and attributable. In §11.2 this resolves row E2/E3 ("not observable") towards **"✅ likely cause under the Balanced plan; prevented by the High performance plan"**.
