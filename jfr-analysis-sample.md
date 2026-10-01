# JFR CPU analysis — `app.jfr`

Source: `D:\Puzzle\jfr\app.jfr` (20.2 MB, JFR v2.1, 2 chunks)
Recording window: 2026-09-25 13:58:11 → 14:09:41 UTC, **689 s**
Tooling: `jfr` CLI + `jdk.jfr.consumer` streaming API (JDK 25); figures rendered with matplotlib.

**Interactive version of this report:** https://claude.ai/code/artifact/bf7ef911-877a-4f88-ae1e-1e1c8f902795

---

## Contents

1. [Environment](#1-environment)
2. [Normalisation — what each CPU number is a fraction of](#2-normalisation--what-each-cpu-number-is-a-fraction-of)
3. [Q1 · Was node CPU load small?](#3-q1--was-node-cpu-load-small-yes-proven)
4. [Q2 · Why does CPU start high and decrease?](#4-q2--why-does-cpu-start-high-and-decrease)
5. [Q3 · What is CPU throttling?](#5-q3--what-is-cpu-throttling)
6. [**Why 0.61 cores of 1.00 still gets throttled 20.5 % of the time**](#6-why-061-cores-of-a-100-core-limit-still-gets-throttled-205--of-the-time)
7. [What the throttling cost](#7-what-the-throttling-cost)
8. [Summary answers](#8-summary-answers)
9. [Recommendations](#9-recommendations-highest-leverage-first)
10. [Appendix — reading these fields correctly](#10-appendix--reading-these-fields-correctly)

---

## 1. Environment

From `jdk.ContainerConfiguration`, `jdk.CPUInformation`, `jdk.JVMInformation`, `jdk.OSInformation`, `jdk.GCConfiguration`.

| Property | Value |
|---|---|
| JVM | OpenJDK 64-Bit Server VM **21.0.12+8-LTS**, linux-amd64, pid 7 |
| Java args | `/app/meta-app.jar` |
| JVM args | `-javaagent:/opt/agents/opentelemetry-javaagent.jar`, `-Djava.io.tmpdir=/profile-tmp`, `-XX:StartFlightRecording=filename=/profile-tmp/app.jfr,settings=profile,disk=true,dumponexit=true,maxsize=512m`, `-XX:NativeMemoryTracking=summary`, `-XX:+DisableAttachMechanism` |
| Container runtime | **cgroup v2** |
| `cpuSlicePeriod` / `cpuQuota` | 100 ms / 100 ms → **CPU limit = 1.000 core** |
| `cpuShares` | 305 → **CPU request ≈ 300 m** (k8s `cpu.weight` round-trip) |
| `effectiveCpuCount` | **1** |
| Memory limit | 2.0 GB (host total 15.6 GB) |
| Heap | max 512 MB (= 1/4 of the 2 GB limit), initial 32 MB, compressed oops 32-bit |
| GC | **SerialGC** (`DefNew` + `SerialOld`) — chosen *because* `effectiveCpuCount == 1` |
| Node CPU | Intel Xeon Gold 6230 @ 2.10 GHz — **4 vCPU**, 1 socket, 4 hw threads |
| Node OS | Ubuntu 26.04.1, kernel 6.17.0-35-generic, **VMware** guest |
| JVM start | 13:57:44.076 — **27.8 s before the first recorded event** |

**Caveat carried through this whole report:** the recording's first event is ~28 s after the JVM process start timestamp, so the earliest part of startup is *not* captured. Everything below is measured from JVM age ≈ 28 s onward.

---

## 2. Normalisation — what each CPU number is a fraction *of*

This is the single biggest source of misreading JFR CPU data in containers, so it was verified empirically rather than assumed:

- **`jdk.ContainerCPUUsage.cpuTime`** — cumulative cgroup CPU seconds. Ground truth. Divide by wall-clock delta to get **cores consumed**.
- **`jdk.CPULoad.jvmUser` / `jvmSystem` / `machineTotal`** — normalised over the **4 host CPUs**, *not* over the 1-core quota. Proof: in t = 0–180 s the container provably used 1.00 core (container counters) while `jvmUser+jvmSystem` read 27 % — and 1.00 / 4 = 25 %. So **multiply `jdk.CPULoad` by 4 to get cores.**
- **`jdk.ThreadCPULoad.user` / `system`** — normalised over the **1 effective (container) CPU**, and clamped to 1.0. Verified: `sum(ThreadCPULoad) / (jvmUser+jvmSystem) = 3.977 ≈ 4` across 68 matched sample ticks.
- **`machineTotal` is node-wide**: computed from `/proc/stat`, which is not namespaced, so inside a container it still reports the whole host. That makes it the one field in the file that sees past the pod boundary.

One measurement artifact worth recording: `jdk.ThreadCPULoad` reports a thread named `DestroyJavaVM` (tid 47) at 0.8–1.0 cores between t ≈ 51 s and t ≈ 85 s, several samples pegged at exactly 1.0 (the clamp value). That thread produced **zero** `ExecutionSample` and **zero** `NativeMethodSample` hits. It is JFR's first-sample normalisation inflating accumulated startup CPU over one 10 s interval, not real work. It is excluded from the attribution below.

---

## 3. Q1 — Was node CPU load small? **Yes. Proven.**

![Node capacity: this JVM, everything else, and idle headroom across the recording](charts/06-node-capacity.png)

From `jdk.CPULoad.machineTotal` (661 samples at 1 Hz), expressed against the node's 4 vCPUs:

| Statistic | % of node | cores of 4 |
|---|---|---|
| mean | **24.3 %** | 0.97 |
| median | 22.7 % | 0.91 |
| p95 | 43.9 % | 1.76 |
| max | 72.2 % | 2.89 |
| mean idle | — | **3.03 cores idle** |

Split by phase — and this is the decisive part:

| Phase | Our JVM | Whole node | Everything else on the node | Node idle |
|---|---|---|---|---|
| t = 0–180 s (throttled 97 % of periods) | 1.07 c | 1.41 c (35.3 %) | **0.34 c** | **2.59 c** |
| t = 180–390 s (decay) | 0.65 c | 1.05 c (26.4 %) | 0.41 c | 2.95 c |
| t = 420–660 s (steady) | 0.36 c | 0.71 c (17.6 %) | 0.35 c | 3.29 c |

**Conclusion:** the node was never close to saturated. During the worst throttling our own container *was* 76 % of all node CPU activity, everything else on the node totalled ~0.34 cores, and **~2.6 of 4 cores sat idle while the application was frozen 97 % of every 100 ms period.** Node CPU pressure is ruled out as a cause. The throttling is entirely self-inflicted by the pod's own `limits.cpu`.

---

## 4. Q2 — Why does CPU start high and decrease?

### 4a. It is *not* decreasing traffic — load was flat

![Indexed comparison: bytes out and allocation rate stay flat while CPU falls to 34 % of its t=90 s value](charts/07-load-vs-cpu.png)

All three series indexed to 100 at t = 90 s, the first fully-loaded sample. Traffic starts at t ≈ 60 s (JVM age ≈ 88 s) and is then **dead flat to the end**: ~73 KB/s in, ~124 KB/s out, 4.2–4.6 MB/s allocation, ~51 thrown `Throwable`/s.

> **Read the first 120 seconds of the CPU line with care.** Between t = 60 s and t = 180 s the CPU series is *flat at index 91–101* — but that is the quota, not the workload. The container was pinned at 0.98–1.00 cores and throttled in 96.8 % of periods, so in that window the measurement reports the ceiling and says nothing about demand. It is marked on the chart for exactly that reason.
>
> **The warm-up argument therefore rests on t ≥ 180 s**, where CPU is no longer clipped: from t = 180 s to t = 630 s the CPU index falls **100 → 34** while bytes-out holds at 97 and allocation at 91. Same work, a third of the cost. Before t = 180 s the evidence for excess demand is not the CPU curve at all — it is the throttle counters (1.96–2.69 CPU-seconds of *waiting* per wall second), which imply a true demand of roughly 2–3 cores that the 1-core quota was clipping.

| t (s) | net in KB/s | net out KB/s | alloc MB/s | slow socket reads / 30 s |
|---|---|---|---|---|
| 0–60 | ~0 (no traffic yet) | ~0 | 18.9 → 8.6 | 0–20 |
| 60 | 60.7 | 88.3 | 4.50 | **1152** |
| 90 | 75.1 | 127.9 | 4.64 | 830 |
| 180 | 73.2 | 122.5 | 4.41 | 145 |
| 300 | 73.7 | 128.9 | 4.26 | 150 |
| 450 | 73.1 | 124.8 | 4.30 | 64 |
| 630 | 72.6 | 124.1 | 4.23 | 84 |

### 4b. The "high" start is partly an artifact of the ceiling

Between t = 30 s and t = 180 s the container consumed **0.978 cores against a 1.000-core limit** while 96.8 % of CFS periods were throttled. That flat-topped plateau is not demand — it is the limit. Actual demand was higher and is not directly measurable from inside; `cpuThrottledTime` accrued ~1.96–2.69 CPU-seconds of *waiting* per wall second, consistent with a demand of roughly 2–3 cores.

### 4c. Driver #1 — JIT compilation

![JIT compilation: compiler-thread CPU, methods compiled per tier, and code cache growth](charts/04-jit-compilation.png)

| | compiles | cumulative compile time | code cache |
|---|---|---|---|
| at recording start (JVM age 28 s) | 5,011 | **36.9 s** | 8.2 MB |
| at recording end (JVM age 717 s) | 14,966 | **322.3 s** | 31.1 MB |

Per-30 s compile time *exceeded wall clock* during warm-up — 35 s, 54 s, 49 s, 37 s of compile time per 30 s window (118 %, 180 %, 164 %, 124 %). Compiler-thread CPU from `jdk.ThreadCPULoad`:

| t (s) | C1+C2 cores | share of all Java-thread CPU |
|---|---|---|
| 0 | **0.548** | **56.9 %** |
| 30 | 0.321 | 44.1 % |
| 120 | 0.366 | 37.9 % |
| 150 | 0.401 | 42.7 % |
| 240 | 0.090 | 17.7 % |
| 390 | 0.007 | 2.3 % |
| 420–660 | ~0.005 | ~1.5 % |

Tier-4 (C2) compilations: ~54 per 30 s early → **0 from t = 390 s onward**. JIT is the dominant single cause of the decaying curve.

> `totalTimeSpent` is *elapsed* compile time, which is inflated while the cgroup is throttled. The `ThreadCPULoad` figures above are true CPU and are the ones to trust for attribution.

### 4d. Driver #2 — the OpenTelemetry javaagent instrumenting classes

![CPU by library: warm-up dominated by ByteBuddy/ASM/OTel tooling, steady state dominated by OpenTelemetry](charts/08-libraries.png)

In the t = 0–60 s window, **ByteBuddy (22.9 %) + the OpenTelemetry agent tooling (13.4 %) + ASM (3.5 %) come to roughly 40 % of Java CPU** — the agent rewriting bytecode as classes load. Hottest single frame: `net.bytebuddy.matcher.ElementMatcher$Junction$Disjunction.matches` (6.6 %). Hottest stack (5.8 %): `AgentBuilder$Default$ExecutingTransformer.transform`. It is a one-off cost that vanishes once transformation completes.

### 4e. Driver #3 — one-off startup work

- Spring Boot executable-jar resource scanning: `JarUrlConnection` / `JarFileUrlKey.get` / `Handler.indexOfSeparator` stacks.
- **PBKDF2 / SHA-256 key derivation 9.5 %** (`PBKDF2KeyImpl.deriveKey`, `SHA2.implCompress0`) — HikariCP filling the Postgres pool, each connection doing a SCRAM-SHA-256 handshake. The `benchmark-postgres connection adder` thread is 10.7 % of samples in t = 0–60 s.
- `main` thread = 74.6 % of samples in t = 0–60 s, dropping to **zero** after t ≈ 51 s — Spring context initialisation finishing.
- Threads grow 34 → 76 as the Tomcat pool (51 `http-nio-8080-exec-*`) spins up. Classes are essentially all loaded by t = 0 (12,801) and only +16 more appear over the following 11 minutes, so class loading is *not* a driver inside the recorded window.

### 4f. Putting it together — who burned the CPU

![Stacked CPU attribution by thread role, with the measured container total overlaid](charts/05-cpu-attribution.png)

The orange JIT band is the shape of the whole problem: it dominates startup, still costs 0.28–0.40 cores as late as t = 180 s, and is gone by t = 400 s — precisely when throttling stops. Request-serving work (the Tomcat bands) is roughly constant from t = 60 s onward, matching the flat traffic above.

> **Why the coloured stack does not reach 1.00 on its own.** `jdk.ThreadCPULoad` only accounts for *Java* threads. It cannot see the VM thread, the GC thread, native work inside the JVM, or any thread that starts and dies between its 10-second sampling ticks. Summed, it therefore **undercounts the container's measured CPU by 3–49 %**, and the shortfall is worst precisely where the JVM is doing the most VM-internal work:
>
> | t (s) | stack sum | measured container | shortfall |
> |---|---|---|---|
> | 30 | 0.727 c | 0.907 c | 20 % |
> | 60 | 0.651 c | 0.907 c | 28 % |
> | **90** | **0.496 c** | **0.977 c** | **49 %** |
> | 120 | 0.967 c | 1.003 c | 4 % |
> | 240 | 0.506 c | 0.717 c | 29 % |
> | 420–660 | 0.26–0.33 c | 0.30–0.37 c | 7–19 % |
>
> The t = 30–90 s hole is partly self-inflicted: it is where the phantom `DestroyJavaVM` samples were removed (see [§2](#2-normalisation--what-each-cpu-number-is-a-fraction-of)). That CPU was real startup work; JFR merely time-stamped it wrongly, so dropping it left a gap rather than correcting one.
>
> The chart now closes that gap explicitly: the **black line is the measured container CPU** (`jdk.ContainerCPUUsage`, ground truth) and the **hatched band is the residual** — measured total minus everything `ThreadCPULoad` can attribute. With it, the total sits on the 1.00-core limit from t ≈ 120 s to t ≈ 150 s, which is what the throttling counters say should happen. The hatched band is a *residual*, not a measurement: read it as "VM/GC/native work plus sampling loss", not as a named category. (At t = 0 and t = 300 s the attribution slightly *exceeds* the measured total — sampling noise of a few percent — and is clamped to zero there.)

Steady state (`jdk.ExecutionSample`, t = 420–689 s, 1,286 samples, 91.5 % on Tomcat worker threads): **OpenTelemetry totals 27.2 %** of Java CPU across agent, SDK and exporter; the application's own package is **0.8 %**. The two hottest self frames — `String.hashCode` 9.1 % and `ThreadLocalMap.getEntry` 5.3 % — are the signature of span-attribute building and context propagation. `jdk.NativeMethodSample` (26,205 samples) is 97 % `Net.poll` / `Net.accept` / `EPoll.wait`, so there is no hidden native hotspot. GC is negligible: 3.66 s total = **0.86 %** of the container's 424 s.

---

## 5. Q3 — What is CPU throttling?

![CPU consumed, percentage of CFS periods throttled, and accumulated freeze time](charts/01-cpu-and-throttling.png)

### 5a. The mechanism

Linux **CFS bandwidth control**. cgroup v2 writes `cpu.max = <quota> <period>`; here `100000 100000` µs — in every **100 ms period** the container may consume **100 ms of CPU time summed across all of its threads**. When that budget is gone, the kernel dequeues *every* thread in the container and leaves them off-CPU until the next period begins. Threads are not slowed down — they are **stopped**.

Two knobs, two different things:

- `limits.cpu: 1` → the **quota**. A hard ceiling, enforced even on a completely idle machine. This is what caused everything below.
- `requests.cpu: 300m` → `cpu.weight` (reported by JFR as `cpuShares = 305`). Only a *relative* priority, and only when the CPU is contended. There was no contention, so it did nothing here.

### 5b. Measured throttling

Cumulative, since container start, at the last sample:

| | |
|---|---|
| elapsed periods | 7,153 |
| **throttled periods** | **2,526 → 35.3 %** |
| **accumulated throttled time** | **402.9 s** |
| container CPU used | 424.2 s (user 349.4 s, sys 74.8 s) |

Per-interval (deltas between the 22 samples):

| t (s) | cores used | % of limit | % periods throttled | throttle-wait s per wall s |
|---|---|---|---|---|
| 30 (cum. first 59 s) | — | — | **99.3 %** (586/590) | — |
| 62 | 0.907 | 90.7 % | 88.8 % | 1.34 |
| **99** | **0.999** | **99.9 %** | **100.3 %** | **2.69** |
| 133 | 1.005 | 100.5 % | 99.7 % | 2.31 |
| 166 | 1.000 | 100.0 % | 98.5 % | 1.50 |
| 197 | 0.880 | 88.0 % | 60.0 % | 0.64 |
| 228 | 0.785 | 78.5 % | 49.7 % | 0.52 |
| **259** | **0.611** | **61.1 %** | **20.5 %** | **0.19** |
| 290 | 0.575 | 57.5 % | 16.8 % | 0.14 |
| 321 | 0.633 | 63.3 % | 29.9 % | 0.26 |
| 351 | 0.447 | 44.7 % | 5.9 % | 0.03 |
| 412 | 0.361 | 36.1 % | **0.7 %** | 0.00 |
| 443–655 | 0.29–0.37 | 29–37 % | **0.0–1.3 %** | ~0.00 |

Phase averages: **t = 30–180 s → 96.8 % of periods throttled**; t = 180–400 s → 27.9 %; t = 400–660 s → **0.5 %**.

> `cpuThrottledTime` (`throttled_usec`) is accumulated per per-CPU run queue, so on a 4-CPU node it can legitimately exceed wall-clock time by up to 4×. That is why 402.9 s of throttling fits inside a 717 s container lifetime. Likewise "% periods throttled" can read a hair over 100 % because the usage and throttling events are sampled a few milliseconds apart.

---

## 6. Why 0.61 cores of a 1.00-core limit still gets throttled 20.5 % of the time

This is the most counter-intuitive row in the table above, and it is worth understanding properly because it is the reason "just look at average CPU utilisation" never diagnoses a throttling problem.

![Decomposition of the average into throttled and un-throttled periods, plus the burst mechanism](charts/02-why-average-deceives.png)

### The one-sentence answer

**The kernel never looks at your average.** It makes an independent decision in every single 100 ms period: *has this cgroup already used 100 ms of CPU inside this period?* An average of 0.61 cores over 30 seconds is the *outcome* of 307 of those decisions — it is not an input to any of them.

### The arithmetic, taken straight from the counters

A period is marked throttled precisely because the cgroup exhausted its quota inside it. So a throttled period consumed the **full 100 ms** of budget, by definition. That lets the interval at t = 259 s be decomposed exactly:

| | |
|---|---|
| interval length | 30.6 s → **307 periods** |
| CPU consumed (`ΔcpuTime`) | **18.70 s** → 0.611 cores average |
| periods throttled (`ΔcpuThrottledSlices`) | **63** → 20.5 % |
| CPU spent in those 63 throttled periods | 63 × 100 ms = **6.30 s** |
| CPU spent in the other 244 periods | 18.70 − 6.30 = **12.40 s** |
| → cores used in a typical un-throttled period | 12.40 / (244 × 0.1) = **0.508 cores** |

Check it back: `0.205 × 1.000 + 0.795 × 0.508 = 0.609` against a measured 0.611. The decomposition closes.

So the real picture at t = 259 s is **not** "the app steadily used 0.61 of its 1.0 core". It is:

> **In 63 periods the app wanted more than a full core and was cut off at 1.00.
> In the other 244 periods it used about half a core.
> 0.61 is just the blend.**

### Why the demand is bursty rather than smooth

Three things make a JVM's CPU demand spiky at the 100 ms timescale:

1. **Parallelism converts the quota into a deadline.** The budget is CPU-time summed across *all* threads. With *N* threads runnable simultaneously, the 100 ms budget drains *N* times faster. Four runnable threads exhaust it in 25 ms and the container then sleeps for 75 ms. This pod runs **76 threads** (51 of them Tomcat workers) against one core of quota — it only takes a handful of concurrent requests to blow the period.
2. **Work arrives in clumps.** Requests are not evenly spaced; several can land in the same 100 ms window and be dispatched to different workers at once.
3. **Background work lands on top.** At t = 259 s the C2 compiler thread was still consuming ~0.09–0.18 cores on its own, and a SerialGC pause or an OTel export flush can coincide with a request burst. Each of those adds a runnable thread to the same period.

The lower panel of the figure draws this to the measured numbers: four quiet periods using ~51 ms of the 100 ms budget, and one burst period where five threads go runnable together, drain the whole budget in 20 ms, and are then frozen for the remaining 80 ms. Average across the five: `(4 × 51 + 100) / 500 = 0.61 cores` — with one period in five throttled.

### The corollaries worth remembering

- **Throttling starts well below 100 % average utilisation.** In this recording it is still measurable at an average of 0.36 cores (t = 412 s, 0.7 % of periods). There is no average below which you are safe; there is only a distribution.
- **Freeze depth stays roughly constant even as the rate falls.** At t = 259 s the accumulated wait per throttled period is **94 ms** — barely less than the 100 ms at peak. Fewer periods are hit, but the ones that are hit are hit just as hard. That is why p99 latency stays ugly long after average CPU looks fine.
- **More threads make it worse, not better.** Raising a thread pool to "handle more load" under a fractional quota increases the burn rate and deepens the freeze.
- **The fix is headroom, not efficiency.** Going from 0.61 average to 0.50 average would not remove the throttling, because the bursts would still reach 1.00. Raising the quota does.

---

## 7. What the throttling cost

![Safepoint synchronisation time on a log scale, with the one-CFS-period reference line](charts/03-safepoint-stall.png)

The cleanest detector in the whole file is `jdk.SafepointBegin`: the time it takes to bring every Java thread to a safepoint. It does almost no CPU work of its own, so when it inflates, something is preventing threads from being *scheduled*.

| t (s) | count | mean ms | p50 ms | p95 ms | max ms |
|---|---|---|---|---|---|
| 0 | 40 | 3.50 | 0.33 | 26.6 | 50.7 |
| **60** | **30** | **125.95** | **96.23** | **384.2** | **690.2** |
| 90 | 28 | 43.27 | 9.21 | 186.7 | 211.7 |
| 120 | 34 | 14.79 | 1.39 | 103.3 | 191.6 |
| 390 | 14 | 0.11 | 0.08 | 0.20 | 0.49 |
| 630 | 8 | **0.05** | 0.05 | 0.08 | 0.08 |

**p50 = 96 ms ≈ exactly one 100 ms CFS period.** That is the fingerprint: the VM asks threads to halt, the quota is already spent, and nothing moves until the period rolls over. Mean inflated **~1,200×** versus steady state.

The same shape repeats wherever a thread waits for another thread:

- **Lock contention** (`jdk.JavaMonitorEnter`): 3 blocked entries in the first minute, then **177 at t = 60–90 s averaging 267 ms** (max 902 ms), then essentially none. A lock holder frozen mid-critical-section stalls everyone queued behind it.
- **Request latency** (`jdk.SocketRead`): with provably identical traffic, reads over the event threshold jump from ~70 per 30 s to **1,152**, clustered at p50 ≈ 80 ms and p95 ≈ 112 ms — about one CFS period again. Steady-state p50 is 15 ms.
- **JIT compilation itself was slowed.** Individual compilations averaged **324–600 ms and peaked at 5.5 s** while throttled. The compiler threads were frozen along with everything else, so throttling *prolonged the very warm-up whose completion would have stopped the throttling*.
- **The profiler was starved too.** JFR captured 7.5 execution samples per second against a configured 10 ms period, so early windows are sampled more sparsely than late ones.
- **GC is not the story.** Total GC CPU is 3.66 s — 0.86 % of the container's 424 s. Pauses averaged 48 ms early against 6–11 ms once warm, but with SerialGC doing this little work it is a passenger, not a driver.

---

## 8. Summary answers

1. **Node CPU load was small — proven.** Mean 24.3 % of 4 vCPUs, p95 43.9 %, max 72.2 %; ~3 of 4 cores idle on average. During the worst throttling the node was 35 % busy and our own container was 76 % of that. Node contention played no role.
2. **CPU starts high and decreases because of JVM warm-up, not falling load.** Traffic, allocation rate and exception rate are flat from t = 60 s to t = 650 s while CPU falls 1.00 → 0.30 cores. The decay is JIT compilation (0.55 → 0.005 cores; 322 s of compile time; C2 output stops at t = 390 s), the OpenTelemetry javaagent's ByteBuddy/ASM class transformation (~40 % of early CPU), Spring Boot jar scanning, and HikariCP's SCRAM/PBKDF2 connection setup. The flat top at 1.00 cores is the limit clipping a real demand of roughly 2–3 cores.
3. **CPU throttling is CFS bandwidth control freezing every thread in the container once its 100 ms-per-100 ms budget is spent.** Severe and self-inflicted: 99.3 % of periods throttled in the first minute, 96.8 % over t = 30–180 s, 35.3 % over the container's whole life, 402.9 s of accumulated freeze. It inflated safepoint sync from 0.05 ms to 126 ms (p50 = 96 ms ≈ one period), lock waits to 267 ms mean / 902 ms max, and request latency to ~80–110 ms — all on a node with 2.6 idle cores.
4. **Average utilisation cannot tell you whether you are throttled.** At an average of 0.61 cores the container still hit the 1.00-core ceiling in 20.5 % of periods, because the quota is spent in bursts and the kernel judges each 100 ms period on its own. See [section 6](#6-why-061-cores-of-a-100-core-limit-still-gets-throttled-205--of-the-time).

---

## 9. Recommendations, highest leverage first

1. **Raise or remove `limits.cpu`.** It is 1 core on a 4-core node with ~3 idle cores. Either drop the limit and let `requests.cpu` drive scheduling, or set `limits.cpu: 3`. It costs nothing in practice — the app settles at 0.30 cores anyway — and it is the only change that addresses the burst behaviour in section 6. Raise `requests.cpu` from 300 m toward the real steady-state figure (~350–400 m) so the scheduler places the pod honestly.
2. **Pin the GC and heap before you change the limit.** `effectiveCpuCount = 1` is *why* this JVM chose **SerialGC** and a 512 MB heap. Raising the limit to 2 or more will silently switch it to G1 and may resize the heap. Set `-XX:+UseG1GC` (or `-XX:+UseSerialGC`) and `-XX:MaxRAMPercentage` explicitly so a limit change is not also an unreviewed GC change.
3. **Trim the OpenTelemetry agent** — 27 % of steady-state CPU and ~40 % of warm-up CPU, against 0.8 % for your own code. Disable the instrumentations you don't use (`-Dotel.instrumentation.<id>.enabled=false`, or `otel.instrumentation.common.default-enabled=false` plus an allow-list) and apply trace sampling. Largest steady-state win available.
4. **Shorten warm-up with AppCDS** (`-XX:SharedArchiveFile`, built from a training run) to cut class loading and part of the compilation work. On JDK 21 that is the available mechanism; from 24 onward the AOT cache supersedes it.
5. **Cut the thread count if the limit has to stay.** 76 threads (51 Tomcat workers) against a 1-core quota is what drains the 100 ms budget in tens of milliseconds and maximises freeze depth. Lower `server.tomcat.threads.max` — 0.30 cores of real work does not need 51 workers, and fewer runnable threads means the budget drains more slowly.
6. **Give it a generous `startupProbe`.** First traffic was served at JVM age ≈ 88 s *while throttled*. A tight liveness probe restarts the pod straight back into the same cliff.
7. **Look at the exception rate.** 35,748 `Throwable`s constructed — a steady **51 per second**, perfectly correlated with request rate. That pattern means exceptions on a normal control-flow path. Not a top-three CPU item, but pure waste.
8. **Observability note.** The recording begins 28 s after JVM start, so the very worst of startup is missing. If startup is the subject of a future investigation, capture a short dedicated recording from process start.

### If you want to monitor this going forward

Alert on **`container_cpu_cfs_throttled_periods_total / container_cpu_cfs_periods_total`**, never on average CPU utilisation. Section 6 is the reason: the two are only loosely related, and the ratio is the thing that actually correlates with latency.

---

## 10. Appendix — reading these fields correctly

| Field | Normalised over | To get cores | How it was verified |
|---|---|---|---|
| `ContainerCPUUsage.cpuTime` | nothing — raw cgroup CPU-seconds | Δcpu ÷ Δwall | Ground truth; everything else was checked against it |
| `CPULoad.jvmUser + jvmSystem` | the **4 host CPUs** | × 4 | Read 27 % while the container counters showed 1.00 core; 1 ÷ 4 = 25 % |
| `CPULoad.machineTotal` | the **4 host CPUs**, whole node | × 4 | From non-namespaced `/proc/stat` — the only host-wide view in the file |
| `ThreadCPULoad.user + system` | the **1 effective (container) CPU**, clamped at 1.0 | × 1 | sum ÷ CPULoad = 3.977 across 68 matched ticks |

### Event types that carried the answer

| Event | Why it mattered |
|---|---|
| `jdk.ContainerConfiguration` | revealed quota/period/shares → the 1-core limit and 300 m request |
| `jdk.ContainerCPUThrottling` | the throttling itself: periods, throttled periods, throttled time |
| `jdk.ContainerCPUUsage` | ground-truth cores consumed; with the above, the section-6 decomposition |
| `jdk.CPULoad` (`machineTotal`) | node-wide load from non-namespaced `/proc/stat` → proved the node was idle |
| `jdk.ThreadCPULoad` | per-thread attribution → JIT vs Tomcat vs startup |
| `jdk.CompilerStatistics` / `jdk.Compilation` | the warm-up curve and its end at t ≈ 390 s |
| `jdk.ExecutionSample` | the hot libraries: ByteBuddy early, OpenTelemetry throughout |
| `jdk.SafepointBegin` | the cleanest proof of throttling (p50 = 96 ms ≈ one CFS period) |
| `jdk.NetworkUtilization` | proved the load was constant, so the decay had to be warm-up |

### Reproducing

```bash
JFR=<jdk21+>/bin/jfr
$JFR summary app.jfr
$JFR print --events jdk.ContainerConfiguration,jdk.CPUInformation,jdk.GCConfiguration app.jfr
$JFR print --events jdk.ContainerCPUThrottling,jdk.ContainerCPUUsage app.jfr
$JFR print --json --events jdk.CPULoad,jdk.ThreadCPULoad,jdk.CompilerStatistics app.jfr
```

Do **not** use `jfr print --json` for `jdk.ExecutionSample` / `jdk.NativeMethodSample` — the per-frame JSON expansion produced ~1.3 GB for 31k samples here. Use the `jdk.jfr.consumer` streaming API instead.

The figures in this document are generated by `charts/plots.py` (matplotlib) from data extracted with those commands; re-run it to regenerate `charts/*.png`.
