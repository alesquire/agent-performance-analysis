# Tests performed

Goal: quantify how much **CPU, RAM and latency** the OpenTelemetry Java agent adds to a Spring Boot application, and separately how much JFR recording adds.
The environment is described in [setup.md](setup.md), and the results are in [results.md](results.md).

Contents:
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

## 1. Choosing the method: what JMH can and cannot give us

The plan suggested JMH (plan task 1: *"check if JMH is suitable for our needs"*). This section is that evaluation.
Sources: the JMH checkout in [`../../jmh`](../../jmh) (version 1.38-SNAPSHOT, profilers in `jmh-core/src/main/java/org/openjdk/jmh/profile`).

### 1.1 What effects an instrumented JVM shows

To judge a measurement tool we need to know which effects it must capture. [jfr-analysis.md](../../jfr-analysis.md) catalogued them for an agent-instrumented Spring Boot service.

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

[`scripts/calibrate.sh`](scripts/calibrate.sh) finds the baseline's maximum throughput using a closed loop with 4 → 64 VUs, a fresh JVM for each step, 60 s warmup and 60 s measure.

**Current configuration** (extracted jar, see [§9](#9-the-spring-boot-nested-jar-lock-explained)):

| VUs | req/s | p50, ms | p99, ms | App CPU, cores of 4 | CPU per request, ms | k6 CPU, cores |
|---|---|---|---|---|---|---|
| 4 | 4,417 | 0.78 | 1.93 | 2.24 | 0.51 | 0.99 |
| 8 | 6,107 | 1.12 | 3.50 | 2.84 | 0.46 | 1.35 |
| 16 | 7,072 | 1.58 | 11.62 | 3.38 | 0.48 | 1.55 |
| 32 | 7,597 | 1.97 | 32.37 | 3.39 | 0.45 | 1.63 |
| 64 | 7,645 | 2.22 | 85.94 | 3.45 | 0.45 | 1.66 |

Throughput levels off at about **7,600 req/s** from 32 VUs on, while p99 keeps rising, which marks saturation. The test levels are **25 / 50 / 75 %** of it: **1,900, 3,800 and 5,700 req/s**.
k6 needs at most 1.7 of its 6 vCPUs, so it has ample headroom.

For comparison, with the fat jar (debug run #1) the same calibration saturated at **~2,500 req/s** with 3.3 cores busy and **1.2–1.3 ms CPU per request**. [§9](#9-the-spring-boot-nested-jar-lock-explained) explains why.

## 6. Test campaigns

| Campaign | App layout | JFR settings | Warmup | Measure | Runs | Duration | Purpose |
|---|---|---|---|---|---|---|---|
| Debug #1 | fat jar | `profile` | 60 s | 60 s | 12 | ~25 min | Validate the pipeline. Found the jar lock ([§8](#8-debug-findings)). |
| Debug #2 | extracted | `default` | 60 s | 60 s | 12 | ~25 min | Validate the final configuration |
| Final | extracted | `default` | 15 min | 15 min | 12 | ~6 h | Reported results; 15 min warmup lets JIT compilation finish |

Runs are **interleaved**: at each load level the four variants run back to back (baseline → agent → jfr → agent+jfr) before moving to the next level. This way slow drift of the host affects all variants roughly equally.

## 7. Analysis

[`scripts/analyze.py`](scripts/analyze.py) computes per run, over the measure window only:
- **latency:** p50 / p90 / p99 / p99.9 / max from k6;
- **CPU:** average app cores = Δ`usage_usec` / Δt, and **CPU ms per request**;
- **memory:** average and maximum RSS, anonymous memory, metaspace used, class count;
- **GC:** number of pauses, total and maximum pause time, total safepoint time (from `gc.log`);
- **startup:** time to ready, CPU seconds and classes loaded at ready.

Each variant is then compared with `baseline` at the same load level (Δ %). [`scripts/plots.py`](scripts/plots.py) draws the charts.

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

### 11.2 What can prevent CPU from being flat

| # | Source | Type | How it shows | How we detect it | Mitigation in this setup |
|---|---|---|---|---|---|
| **A1** | **WSL clock stepping and slewing** | Measurement artifact | Fake spikes and dips at 1 s resolution, ratios of 5–11× | Negative or uneven `dt` between samples; `clock_skew_ppm` in `run.json` | `systemd-timesyncd` disabled; sampler timestamps with `CLOCK_MONOTONIC_RAW` (§11.3) |
| A2 | Too-fine resolution | Measurement artifact | Every GC, scheduler slice or batch export becomes a spike | Compare 1 s with 10 s statistics | Criterion is judged on 10 s buckets; 1 s is reported for information |
| A3 | Wrong normalisation | Measurement artifact | JFR `jdk.CPULoad` is normalised by *host* CPUs, and `ThreadCPULoad` is clamped at 1.0 (see jfr-analysis §2) | — | CPU comes from cgroup `cpu.stat`, not from JFR |
| B1 | Load not constant | Load | CPU follows the load | k6 bytes received per second (`k6_rchar`), dropped iterations | Open-model k6 (constant arrival rate) |
| B2 | Closed-loop generator | Load | Throughput follows latency, so CPU and latency drift together | — | Not used: k6 open model |
| B3 | Starved load generator | Load | Load dips when k6 itself pauses (k6 CPU spikes about every 7 s were observed) | k6 CPU vs its 6 vCPUs, dropped iterations | k6 has 6 dedicated vCPUs and uses ≤ 1.7 |
| **C1** | **JIT burn-in** | JVM | High CPU after start, decaying for minutes; downward trend | `jstat -compiler` timeline (`jit.txt`): compile time should stop growing before the measure window | 15 min warmup in the final campaign |
| C2 | Deoptimization and recompilation | JVM | Occasional humps after warmup | `Invalid` count in `jit.txt` | — |
| C3 | GC cycles | JVM | Young GCs (several per second) average out; G1 concurrent/mixed cycles give periodic humps | `gc.log` | Fixed heap, `AlwaysPreTouch` |
| C4 | Caches and pools still filling | JVM/app | Slow drift (Hibernate/Thymeleaf caches, thread pools growing) | Thread count and RSS in `samples.csv` | Part of burn-in |
| C5 | Periodic background work | JVM/agent | Regular small humps: span exports (every ≤ 5 s or 512 spans), JFR periodic events and chunk rotation, pool housekeeping | Periodicity in 1 s data | Averaged out by 10 s buckets |
| D1 | Lock contention | App | CPU not proportional to load: spinning and parking; can tip into collapse | Context switches in `samples.csv`; JFR `JavaMonitorEnter` | Fat-jar lock removed (§9) |
| D2 | Near saturation | App | Queueing makes CPU and latency unstable | Latency per window, p99 | Top level is 75% of the maximum |
| **E1** | **CPU frequency boost** | Host | CPU time per request changes with the clock speed. A Ryzen boosts differently depending on how many cores are busy and on temperature | Host `% Processor Performance` (`host.csv`) | Recorded per run; host kept quiet |
| E2 | SMT siblings and vCPU placement | Host | A vCPU sharing a physical core with another busy vCPU runs ~30–40% slower | Not visible from WSL | Only 16 of 32 threads used; quiet host |
| E3 | Windows background activity | Host | Random humps (Defender scans, updates, browser) | Host `% Processor Time` vs WSL busy | Keep the host quiet during runs |
| E4 | CPU quota throttling | Container | CPU clipped at the limit, bursty freezes (jfr-analysis §5–6) | `throttled_usec` in `samples.csv` | No quota in this setup |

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
| **CPU flat** | Every **10 s bucket** of app CPU is within **±10%** of the window mean, **and** the linear trend across the window is within **±5%** | **Primary success criterion** |
| Load flat | k6 bytes received per 10 s within ±2% of the mean; 0 dropped iterations | Prerequisite: if the load wobbles, the CPU check is not meaningful |
| Latency flat | Per-window p50 within ±10% of the mean; p99 reported | Secondary; p99 naturally varies more |
| Burn-in over | Compile time in `jit.txt` grows by < 1% of its total during the measure window | Explains a failing trend |
| Clock healthy | \|`clock_skew_ppm`\| < 100 | Measurement validity |

Why 10 s buckets rather than 1 s: at 1 s, real but irrelevant events (a mixed GC, a span export batch, a scheduler hiccup) move single samples by 10–30%. They don't change the average overhead, which is what this research measures. 1 s statistics are still reported, so any large short-term effect stays visible.

If a run fails the criterion, the signals above tell why (trend + compile time → burn-in; frequency change → host; context switches → contention). The run is then repeated or the finding reported, rather than averaged over.
