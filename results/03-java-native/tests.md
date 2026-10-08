# Tests performed: baseline vs native OpenTelemetry vs agent

Task: [plan/03-java-native/task.md](../../plan/03-java-native/task.md). Environment and instrumentation: [setup.md](setup.md). Results: [results.md](results.md) (after the campaign).

> **Status (2026-10-03 13:30): all measurements and diagnostics done; results.md final. Final campaign complete (18/18 runs valid; analysis on the chosen periods in [`raw/final/stable/`](raw/final/stable/comparison.md), whole-window reference in [`raw/final/whole-window/`](raw/final/whole-window/comparison.md)); [results.md](results.md) written. All metrics come from one 5-minute period per load level, chosen by the rule in §8 (D13 in §10). Next: diagnostics D12–D13 (§11).**

The method is task 01's ([01 tests.md](../01-java-agent/tests.md)), unchanged except for the variants. This document repeats what a reader needs to follow the runs and links to task 01 for the background (why an open-model load test and not JMH, the flatness analysis, the fixes to the environment).

## 0. Questions and sources of truth

| Question | Answered by | Source of truth |
|---|---|---|
| Do native and agent produce the same traces? | Trace capture + comparison (§2) | OTLP JSON of one request per page, `tracetool.py compare` |
| CPU cost of native vs agent vs baseline | Final campaign (§7) | App cgroup `cpu.stat usage_usec`, measure window only, divided by delivered requests |
| Memory cost | Final campaign | RSS (`VmRSS`), cgroup `anon`, `jcmd` heap/metaspace |
| Latency cost | Final campaign | k6 `http_req_duration`, measure phase |
| Startup cost | Every run | Time to the first successful request, cgroup CPU at that moment, loaded classes |
| Both traced variants really exported every span | Every run | Collector `otelcol_receiver_accepted_spans` / requests sent |

## 1. Method

A long open-model load test per variant, as in task 01:
- **k6 constant arrival rate**: requests start at a fixed rate regardless of response time, like real users;
- **fresh JVM per run**, 15 min warmup (discarded) + 15 min measure, one continuous k6 scenario;
- **same request rates for all variants**, so the difference in CPU, memory and latency at that rate is the overhead;
- **interleaved runs** (baseline → native → agent at each level and repetition), so slow host drift affects all variants alike;
- every run is checked for **flatness** (§8) before it is used.

Why not JMH: [01 tests.md §1](../01-java-agent/tests.md#1-choosing-the-method-what-jmh-can-and-cannot-give-us). JMH removes exactly the process-level effects (warmup, startup, GC and export threads) that make up much of the overhead.

## 2. Functional test: trace equivalence (done)

Acceptance criterion from task.md: native and agent must write the same traces, **≥ 90% similarity of attribute sets and ≥ 80% similarity of attribute values**.

| Step | What | Result |
|---|---|---|
| 2.1 | Capture the agent's traces for every page of the mix (`capture.sh agent`) | 6.15 spans per request on average; 5 instrumentations (Tomcat, Spring Data, Hibernate, JDBC; Spring MVC sets the route) |
| 2.2 | Native with the starter only (no hand-written code) | HTTP server + JDBC spans only; repository and Hibernate spans missing → `/owners/*` requests at **6–8% key similarity: rejected** |
| 2.3 | Add the hand-written repository, Hibernate and commit spans, and thread details (setup.md §1.5) | Span trees **identical** for all 7 requests |
| 2.4 | Compare (`tracetool.py compare`) | **Accepted: keys 98.2–100%, values 94.7–96.3%** on every request |

Metric, per span matched by tree position + kind + name, over span **and** resource attributes:
- key similarity = |common keys| / |all keys|;
- value similarity = equal values / common keys, excluding values that differ between any two processes (`process.pid`, `process.command_args`, `service.instance.id`, `thread.id`, `thread.name`, `network.peer.port`);
- per request = mean over spans (an unmatched span counts 0).

The remaining differences are `telemetry.distro.name` (each distribution names itself; kept) and `db.user` (agent only). Details and snapshots with highlighted differences: [setup.md §2](setup.md#2-trace-equivalence-agent-vs-native). Re-run at any time with `scripts/traces/check.sh agent native`.

**Repeated under load:** spans exported per request are recorded in every run (§7). Smoke test at 1,720 req/s: native 6.150, agent 6.158 (agent +0.1%).

## 3. Variants

| Variant | Jar | JVM arguments beyond the common ones | Measures |
|---|---|---|---|
| `baseline` | `app03-base` (unmodified, commit `500158f`) | none | Reference |
| `native` | `app03-native` (branch `native-otel`) | `-Dotel.*` (same as agent) | Cost of OpenTelemetry **compiled into** the application |
| `agent` | `app03-base` (**same jar as baseline**) | `-javaagent:…` + `-Dotel.*` | Cost of OpenTelemetry **injected** by the agent |

Common JVM arguments: `-Xms1g -Xmx1g -XX:+AlwaysPreTouch`, GC log, fixed Tomcat pool of 200 ([setup.md §5](setup.md#5-runtime-configuration)).

Derived comparisons in every table: **Δ native** and **Δ agent** (each vs baseline), and **Δ agent vs native**, which isolates the cost of the injection mechanism itself (bytecode advices, agent class loader, startup transformation) from the cost of tracing, which both variants share.

No JFR variant (decided in the interview); JFR cost is in [01 results.md §9.1](../01-java-agent/results.md#91-cost-of-jfr-campaign-2-jfr-settingsdefault).

## 4. Workload

Unchanged: [`scripts/petclinic.js`](scripts/petclinic.js), read-only mix:

| Weight | Request | Spans per request (agent = native) |
|---|---|---|
| 10% | `GET /` | 1 |
| 10% | `GET /owners/find` | 1 |
| 20% | `GET /owners?lastName=` | 8 |
| 15% | `GET /owners?lastName=Davis` | 6 |
| 30% | `GET /owners/{1..10}` | 11 |
| 15% | `GET /vets.html` (cached after the first call) | 1 |

Weighted: 0.1 + 0.1 + 1.6 + 0.9 + 3.3 + 0.15 = **6.15 spans per request**.

## 5. Run procedure

Per run, [`scripts/run-one.sh`](scripts/run-one.sh) `<variant> 0 <rate> 900 900 <dir>`:
1. Fresh collector and fresh JVM of the variant (systemd units pinned to vCPUs).
2. Startup: poll `GET /owners?lastName=` every 50 ms. At the first `200`, record the time, cgroup CPU, RSS and loaded classes.
3. Warmup 900 s at the target rate (ramp ≤ 2 min), discarded.
4. Measure 900 s at the same rate, with 60 s latency windows.
5. After the load: accepted spans, heap/metaspace/code cache, `smaps_rollup`; stop.

`run.json` records the variant, the jar path and its git commit, and the exact OTel arguments.

Validity per run: 0 failed requests; dropped iterations < 0.5%; traced variants exported spans; **spans per request ≈ 6.15 for both traced variants** (0 dropped by the exporter); k6 well below its 6 vCPUs; clock skew ≈ 0 ppm.

## 6. Pre-qualification

### 6.1 Smoke test (done)

[`scripts/smoke.sh`](scripts/smoke.sh): 30 s warmup + 30 s measure per variant at 1,720 req/s, full analysis pipeline. Raw: [`raw/smoke/`](raw/smoke/).

| Check | Result |
|---|---|
| All three variants start, serve the mix and are analysed | ✅ |
| 0 failed, 0 dropped requests | ✅ |
| Spans per request: native 6.150, agent 6.158 | ✅ same trace volume |
| Comparison table has Δ native, Δ agent and Δ agent vs native | ✅ |

The smoke test's numbers are **not results**: 30 s is far inside JIT burn-in (task 01 found ~60 s of heavy compilation), so CPU was not flat (flatness check failed for baseline and native, as expected).

### 6.2 Load levels: reused from task 01

Levels: **20 / 40 / 60% of 8,600 req/s = 1,720 / 3,440 / 5,160 req/s**, the maximum calibrated for the baseline in task 01 ([01 tests.md §5](../01-java-agent/tests.md#5-load-levels-calibration)). Reasons not to recalibrate:
- `baseline` is the same commit, Spring Boot version, JDK and environment as task 01; only the build location changed (local repository instead of a GitHub clone);
- the same rates make the results directly comparable with task 01;
- task 01 chose 60% as the top level because the heaviest variant must stay below saturation. With the agent at 60% the app used ≈ 2.5 of its effective ~3.4 cores (0.48 ms × 5,160 req/s); native is expected to cost about the same.

Consistency check (from the final campaign, no extra runs): the rebuilt baseline's CPU per request must match task 01's (0.4345 / 0.4189 / 0.4378 ms at 20 / 40 / 60%) within the run-to-run noise. A larger difference would mean the local build differs, and is reported.

### 6.3 Native burn-in and flatness probe (planned, before the final campaign)

The 15-minute warmup and the flatness criterion were qualified in task 01 for baseline and agent. Native has a different start: no class transformation, but ~2,400 more classes from the library and Spring beans. One probe checks that 15 minutes is enough for it too:

| Probe | Run | Duration | Pass if |
|---|---|---|---|
| P1 | `native` at 60% (5,160 req/s), 900 s warmup + 900 s measure, `DIAG=1` | ~31 min | JIT compilation settled before the measure window (`jit.txt`); flatness criterion met (§8); spans per request ≈ 6.15; 0 failed or dropped |

If P1 fails, the warmup is extended (for example to 20 min) before the final campaign, and the decision is recorded here.

#### P1 result (2026-10-02 09:15–09:45): ❌ native is saturated at 60%

Raw: [`raw/p1-native/`](raw/p1-native/) (comparison, flatness, `charts/timeline-60pct.png`). Compared with task 01's final #3 at the same rate (5,160 req/s, 2 runs per variant):

| Metric | Task 01 baseline | Task 01 agent | **P1 native** | Native vs task 01 agent |
|---|---|---|---|---|
| Achieved req/s | 5,160 | 5,160 | **4,774** (−7.5%, 348k requests not delivered) | not keeping up |
| App CPU, cores of 4 | 2.26 | 2.48 | **3.22** (the effective ceiling is ~3.4) | +0.74 cores |
| CPU per request, ms | 0.438 | 0.481 (+9.8%) | **0.675 (+54% vs baseline)** | **+0.19 ms (+40%)** |
| Latency p50 / p99, ms | 0.55 / 2.7 | 0.67 / 4.6 | **169 / 700** | queueing, ×250 |
| RSS, MB | 1,406 | 1,466 | 1,425 | −41 MB |
| Metaspace committed, MB | 97.5 | 121.6 | 111.7 | −10 MB |
| Live heap after GC, MB | 62 | 81 | 201 (requests queued in memory) | saturation artefact |
| GC pause total, ms | 2,570 | 4,440 | 7,680 | saturation artefact |
| Startup to ready, s / CPU s | 3.6 / 9.4 | 5.7 / 16.7 | 6.0 / 14.2 | single run |
| Classes at ready | 17,687 | 22,260 | 20,061 | −2,200 |
| Spans per request | — | 6.15 | 6.151 | same |

Observations:
- **The app was CPU-bound from ~130 s after start to the end** (CPU timeline flat at 3.2–3.3 cores, delivered load oscillating). CPU is "flat" by the criterion only because it sat at the ceiling, so the flatness gate in `probe-then-final.sh` passed; the dropped-request check (§5 validity) failed. Lesson: the gate must also check delivery. The final campaign that started at 09:45 was stopped after ~1 min (D6).
- **JIT is not the cause**: compilation settles within ~60 s, as in task 01 (one 0.4 s blip at ~1,415 s).
- **Native costs ~0.24 ms CPU more per request than baseline**, about 4× the agent's +0.043 ms, at the same 6.15 spans per request. With the same SDK and exporter, the difference must be in the native-only parts: the starter's instrumentations (servlet filter, `DataSource` wrapper, other auto-configured instrumentations) or the hand-written proxies. That is ~39 µs per span against the agent's ~7 µs.
- Memory and startup look *lower* than the agent's (fewer classes, no agent class loader), but these numbers are from a saturated, single run.

Next: a JFR CPU profile of native vs agent vs baseline at 20% (D7), to locate the extra cost before deciding how to continue.

### 6.4 D11 gate: native with the OTel library as one jar (before the final campaign)

D8–D10 (§10) showed that native's extra CPU comes from the class path, not from tracing: PetClinic does a classpath resource lookup for every page link, and a miss walks every jar. The starter brought 59 extra jars (152 vs 93). Excluding unused modules (134 jars, D9) was not enough. The final `native` build (branch commit `d9ea833`) ships the whole OTel library as **one shaded jar** (`otel-bundle`), so the class path has 94 jars: baseline's 93 plus one. The agent jar is also a single jar, but it sits outside the application class path.

- **Trace equivalence re-checked on this build** (2026-10-02 21:40, [`raw/traces-bundle/`](raw/traces-bundle/compare.md)): ALL PASS, keys 98.2–100%, values 94.7–96.3%, identical span trees. These are the same numbers as the accepted build (§2).
- **Gate run** ([`scripts/diag-bundle.sh`](scripts/diag-bundle.sh), ~25 min): baseline, native and agent at 60%, 5 min warmup + 3 min measure. To pass, all three must hold:
  - every run delivered the load (no failed requests, ≤ 0.5% dropped);
  - native CPU per request ≤ 1.10 × agent's;
  - native p99 ≤ 3 × agent's.
- If the gate fails, the final campaign does not start.

#### D11 result (2026-10-02 21:31–21:55): ✅ pass

[`raw/diag-bundle/`](raw/diag-bundle/comparison.md). CPU per request: baseline 0.398, native 0.448 (+12.7%), agent 0.475 (+19.4%) ms. p99: 1.87 / 3.03 / 3.69 ms. Every request delivered, CPU flat in all three runs. Native now sits between baseline and agent. Host samples (`host.csv`) are missing in these runs (D12 in §10). The final campaign started automatically at 21:55, was stopped at 21:58 for the user to review the gate (moved to `final-aborted3-2155`), and was restarted by hand at ~22:10 with `final.sh`.

## 7. Final campaign (done 2026-10-02 22:04 – 2026-10-03 07:06)

[`scripts/final.sh`](scripts/final.sh), chained after the D11 gate by [`scripts/gate-then-final.sh`](scripts/gate-then-final.sh) (systemd unit `bench-campaign` inside WSL); runs are written to `/opt/perf/runs/t03/final/`, and results are copied to `raw/final/`.

| Parameter | Value | Same as task 01 final #3 |
|---|---|---|
| Variants | baseline, native, agent | baseline, agent |
| Levels | 60 → 40 → 20% (5,160 / 3,440 / 1,720 req/s), heaviest first | ✅ |
| Repetitions | **2 at every level** (user decision 2026-10-02) | 2 at 60%, 1 at 40/20% |
| Warmup / measure | 900 s / 900 s, 60 s latency windows | ✅ |
| Order | interleaved: baseline → native → agent per level and repetition | ✅ |
| Diagnostics | `DIAG=1` (per-vCPU run queue, host per-CPU data) | ✅ |
| Runs / duration | 3 variants × 3 levels × 2 = **18 runs, ~9.5 h** (+ D11 gate ~25 min) | 8 runs |

Environment checklist before the start (`wsl-bench-env` skill, procedure B): only `Ubuntu-24.04` running, NAT mode, clock skew 0, High performance power plan, `vmmemWSL` affinity `0x55555555`, keep-alive running, host quiet and on AC power. **Also check that WSL can start Windows programs** (`/proc/sys/fs/binfmt_misc/WSLInterop` exists, `host-sampler.ps1` prints rows): otherwise `host.csv` stays empty (D12).

Progress: `wsl -d Ubuntu-24.04 -- bash /mnt/d/Puzzle/jfr/JFR/results/03-java-native/scripts/progress.sh`.

## 8. Analysis and success criteria

**Analysis period (rule set 2026-10-03, applied to the final campaign; D13):** per load level, in each repetition, find the continuous 5-minute period with the least CPU fluctuation: candidates start on a k6 1-minute boundary inside the measure window, and the score is the coefficient of variation of 10 s CPU buckets in the worst of the repetition's runs. A candidate must also have flat RSS (10 s means within 10 MB) and normal RSS (each run's period mean within 30 MB of its variant's median level over all runs). Keep the better repetition's period. Only these periods, one per load level, are used for every metric (CPU, memory, GC, latency), and the charts shade them. Script: [`stable-window.sh <campaign>`](scripts/stable-window.sh).

Per run ([`analyze.py`](scripts/analyze.py)), measure window only:
- **CPU**: app cores, CPU per request (ms), and CPU per span for the traced variants ((variant − baseline) / 6.15);
- **Memory**: RSS, anonymous memory, live heap after GC, metaspace (committed and used), threads;
- **Latency**: p50, p90, p99, max;
- **GC**: pauses and total pause time;
- **Startup**: time to ready, CPU to ready, loaded classes;
- **Spans per request** exported.

With repetitions (60%), values are the means of the runs, and ± is the between-run SD. A difference smaller than the combined SD is marked "≈ noise".

**Flatness criterion** (unchanged, [01 tests.md §11.5](../01-java-agent/tests.md#115-success-criterion)): in the measure window, ≥ 95% of 10 s CPU buckets lie within ±10% of the run's mean and |trend| ≤ 5%. A strict variant (every bucket within ±10%) is reported too. Runs that fail are analysed and repeated, not silently used.

**Questions the results answer:**
1. Native vs baseline: the cost of tracing when it is built into the application.
2. Agent vs baseline: the cost with the agent (and whether task 01's numbers are reproduced).
3. Agent vs native at the same span output: the cost of the injection mechanism. Startup (class transformation) and memory (agent class loader, shaded copies) are expected to differ most; steady-state CPU per span is expected to be similar, since both use the same SDK and exporter.

## 9. Time plan

| Step | Duration |
|---|---|
| P1 native probe (done, failed) | ~31 min |
| D11 gate (§6.4) | ~25 min |
| Final campaign (18 runs) | ~9.5 h (2026-10-02 ~22:10 → 10-03 ~07:45) |
| D12–D13 explanation diagnostics (§11) | ~1.5 h (2026-10-03) |
| Analysis, results.md | ~1 h |

## 10. Debug log

| # | Finding | Action |
|---|---|---|
| D1 | The task 01 run directory `/opt/perf/runs/final` already existed: a campaign named `final` appended to its matrix log and would have mixed task 01 runs into the analysis | Stopped after 1 min; restored task 01's log; task 03 runs now go to `/opt/perf/runs/t03/` (`bench.env` `RUNS_DIR`) |
| D2 | The final campaign was started (09:08) before these documents were reviewed | Stopped at the reviewer's request after ~20 min; partial data moved to `/opt/perf/runs/t03/final-aborted-*` and not used |
| D3 | Spring Boot 4.1 manages OTel SDK 1.62.0; the starter 2.31.1 needs 1.65.0 | `opentelemetry.version=1.65.0` in the native pom (setup.md §1.5) |
| D4 | `opentelemetry-instrumentation-api-incubator` is runtime-only in the starter and not in the stable BOM | Explicit compile dependency, version `2.31.1-alpha` |
| D5 | The WSL VM restarted at 09:06:05 after the CPU affinity had been applied (cause unknown); affinity and keep-alive were lost | Re-applied before P1; VM uptime is checked before each launch |
| D6 | P1 passed the CPU flatness gate while saturated (CPU at the ceiling is "flat"), so `probe-then-final.sh` started the final campaign | Final stopped at 09:46 after ~1 min (moved to `final-aborted2-*`); gate to be extended with the delivery check |
| D7 | Native CPU per request 0.675 ms vs agent 0.481 ms (task 01) at 60% | JFR CPU profile at 20%, 4 min warmup + 2 min measure, all three variants ([`scripts/diag-profile.sh`](scripts/diag-profile.sh)) |
| D8 | JFR profile at 20% (D7, [`scripts/diag-profile.sh`](scripts/diag-profile.sh)): the hottest code in all variants is the classpath resource lookup per page link (`ZipFile$Source.getEntryPos`, `URLClassPath$JarLoader`; [01 tests.md §9.3](../01-java-agent/tests.md#93-why-petclinic-hits-it-on-every-request)); its share is 20.5% of samples in native vs 16.7% baseline and 12.4% agent. A lookup miss walks every jar on the class path: native has **152 jars** (59 added by the starter, most unused: Kafka, Mongo, WebFlux/Reactor, Log4j, cloud resource detectors, ...) vs 93 for baseline and agent (the agent jar is not on the application class path). The OTel code itself is not prominent in the profile | Hypothesis test [`scripts/diag-classpath.sh`](scripts/diag-classpath.sh): baseline, `native-off` (native jar, `-Dotel.sdk.disabled=true`: same class path, no tracing), native, agent at 60%, 5 + 3 min. Fix prepared: branch commit `4a41563` excludes the starter's unused modules; the untrimmed build stays available as variant `native-full` (commit `2556a4e`) |
| D9 | Trimmed native (134 jars, commit `6810a07`) at 60%: CPU per request 0.616 ms vs baseline 0.459 and agent 0.487; p99 453 ms | Not enough ([`raw/diag-trimmed`](raw/diag-trimmed/comparison.md)) |
| D10 | JFR at 60% ([`scripts/diag-profile60.sh`](scripts/diag-profile60.sh)): classpath lookup (`ClassPathResource.resolveURL` from `PathResourceResolver`) is 41.0% of samples in native vs 28.9% in agent | OTel library shaded into one jar (`otel-bundle`, commit `d9ea833`, 94 jars) = the final `native` variant; gate D11 (§6.4) |
| D11 | Power outage ~11:25, before D11 started. The VM restarted, so the affinity and keep-alive were lost | Re-applied 21:35 (procedure B, all OK); trace equivalence re-checked on the bundle build (PASS) |
| D12 | After the 21:25 boot, the `WSLInterop` binfmt entry was missing: `powershell.exe` could not run from WSL, so `host.csv`/`host-cpus.csv` were empty in the D11 runs | Re-registered 21:58 (`echo ':WSLInterop:M::MZ::/init:PF' > /proc/sys/fs/binfmt_misc/register`), sampler verified; added to the checklist (§7) |
| D13 | Final campaign, 60% level: artefacts in the measure window (native r2 CPU bump at ~1,100–1,200 s after launch; baseline r2 host-clock dip at ~1,280 s) | **Analysis-period rule (user decision 2026-10-03, §8):** per load level, in each repetition find the best continuous 5-min period (candidates on k6 1-min boundaries inside the measure window; score = CPU coefficient of variation of 10 s buckets in the repetition's worst run); keep the better of the two repetitions. Only these three periods (one per level, one repetition's baseline/native/agent runs) are used for every metric, and they are shaded in the charts. Tools: [`pickwindow.py`](scripts/pickwindow.py), [`windows.py`](scripts/windows.py), [`stable-window.sh`](scripts/stable-window.sh); output [`raw/final/stable/`](raw/final/stable/). RSS conditions added the same day (user: the native 20% RSS outlier is unacceptable): flat RSS ≤ 10 MB and normal RSS level ≤ 30 MB from the variant's median. Chosen: **20% r2 min 0–5, 40% r2 min 2–7, 60% r1 min 0–5** |

## 11. Why native and agent differ: diagnostics D14–D17 (2026-10-03)

The final campaign gives the size of the differences (results.md). Native and agent cost the same CPU per request within ~2.5%, while native's fixed costs (memory, startup) are about half and a fifth of the agent's. These diagnostic runs, kept separate from the campaign like D7–D11, explain why. Both variants export the same spans (6.15 per request, §2). (D12 and D13 are entries in the debug log, §10, so the diagnostics are numbered from D14.)

Hypotheses:
- **H1 Always-on agent instrumentation without spans.** The agent instruments more than the span-producing code: executors (context propagation), class loaders and resource lookup (`HelperResources`), Logback MDC, Hikari's background tasks. If that cost is measurable, `agent-min` gets cheaper than the agent.
- **H2 How the code is attached.** The agent weaves advice into methods and keeps state in `VirtualField` weak maps. Native uses a servlet filter, a `DataSource` wrapper, AOP and JDK proxies. A per-request difference would show as a different "otel: instrumentation" / "native proxies" share in the profile.
- **H3 Class loading and memory.** The agent loads ~2,200 more classes in its own class loaders and maps its 20+ MB jar, which explains its extra metaspace, code cache, mapped files and startup. Its extra live heap (~15 MB) should show as agent-side allocations (caches) in the profile.
- **H4 SDK and exporter.** The same library with the same settings, so the cost should be the same in both: identical "otel: sdk" and "otel: export" shares, and the same CPU saving when export is switched off.
- **H5 Native RSS variability.** One native run had ~90 MB of extra RSS from startup (results.md §8). Native Memory Tracking shows which JVM area holds native's RSS compared with the others.

| Step | What | Runs | Answers |
|---|---|---|---|
| **D14** | JFR (`settings=profile`) of baseline, native, agent at 60%, 7 min warmup + 5 min measure, one run each. CPU samples and allocation samples in the measure window, attributed by [`scripts/diag-categories.py`](scripts/diag-categories.py) to: application, classpath lookup, otel: instrumentation, otel: sdk, otel: api/context, otel: export, native proxies (JDK frames are charged to their caller). Lock and park sites (`jfr view contention-by-site`) | 3 × 12 min | H2, H3 (allocations), H4 |
| **D15** | Ablations at 60%, interleaved, 2 repetitions: baseline, native, agent, **`agent-min`** (all instrumentations off except tomcat, servlet, spring-webmvc, spring-data, hibernate, jdbc; produces the same traces as the agent: 100% key and value similarity, [`raw/traces-agent-min/`](raw/traces-agent-min/)), **`native-noexport`** and **`agent-noexport`** (`otel.traces.exporter=none`). 7 min warmup + 5 min measure, analysed with the period rule (§8) | 12 × 12 min | H1, H4 |
| **D16** | Inventory ([`scripts/diag-inventory.sh`](scripts/diag-inventory.sh)): the agent's loaded instrumentation modules and transformed classes (debug log), the starter's active auto-configurations (condition report); startup + every page 3 times | startup only | H1, H3 (what is instrumented) |
| **D17** | Native Memory Tracking (`-XX:NativeMemoryTracking=summary`) at 20%: baseline, native, agent; 7 min warmup + 5 min measure | 3 × 12 min | H3, H5 |

Script: [`scripts/diag-d14-d17.sh`](scripts/diag-d14-d17.sh) (D14 → D15 → D17, ~3.7 h); profile categories [`scripts/diag-categories.py`](scripts/diag-categories.py), chart [`scripts/diag-plots.py`](scripts/diag-plots.py). Results go to `raw/diag-d14/`, `raw/diag-ablation/stable/`, `raw/diag-nmt/`, and the conclusions to results.md §9.

### D16 result (2026-10-03 09:25): ✅

[`raw/diag-inventory/inventory.md`](raw/diag-inventory/inventory.md):
- **Agent:** 180 instrumentation modules loaded, each matched against every class the application loads. **234 classes transformed**: 51 JDK executor/thread classes (context propagation), 39 Hibernate, 38 Tomcat/servlet, 32 other Spring, 27 Spring Web MVC, 22 Hikari/H2, plus class loaders (`ClassLoader`, `BuiltinClassLoader`), Logback (`Logger`, `LoggingEvent`) and Hikari's background tasks. Many of these produce no span in PetClinic.
- **Native:** no bytecode is transformed. 7 OpenTelemetry auto-configurations are active (SDK, Spring Web MVC filter, JDBC `DataSource` wrapper, `@WithSpan` aspect, Logback appender, runtime metrics, scheduling), plus the application's own `tracing` package.

### D14, D15, D17 results (2026-10-03 09:29–13:10): ✅

Analysis and conclusions: [results.md §9](results.md#9-why-native-and-agent-differ-where-they-do).
- **D14** ([`raw/diag-d14/`](raw/diag-d14/)): OTel code costs **34 µs per request in both** native and agent (instrumentation 13, export 11, context 5, SDK 4–5 µs). Allocations are +11% in both. A bug in the first analysis (the agent's shaded `context` classes were classified as application) was fixed in `diag-categories.py` before the results were written.
- **D15** ([`raw/diag-ablation/stable/`](raw/diag-ablation/stable/windows.md)): the period rule chose repetition 1, minutes 0–5. Repetition 2 had no period with flat, normal RSS (only 1 candidate per repetition, since the measure window is 5 min).
  - `agent-min` ≈ agent in CPU (+0.7%), but −20 MB RSS, −0.5 s and −1.7 CPU-s startup;
  - export costs 0.025 ms (native) and 0.011 ms (agent) per request in this repetition, and 0.010 / 0.031 ms in the other: ±0.01 ms between runs.
- **D17** ([`raw/diag-nmt/`](raw/diag-nmt/)): JVM-tracked memory +28 MB (native) vs +55 MB (agent) over baseline. The agent has more class metadata (+10 MB vs native), code (+8 MB), instrumentation work memory (+6 MB) and a mapped jar (+10 MB). Native has +15 MB outside the JVM's tracking.

## 12. Factor analysis (user 2026-10-08, block B of a 12-hour measurement set)

Question (as task 06 steps 2–3 for Go): which request and deployment properties drive the CPU, RAM and latency overhead of native and agent tracing, and which do not. Scripts in [`factors/`](factors/):

- **Service:** Spring PetClinic of this task + a scenario controller ([`factors/src`](factors/src)) on the class path of every variant (`java -cp app.jar:scenario-ctl.jar <main>`): `GET /scen/payload?bytes=N`, `/scen/work?ms=N` (sleep), `/scen/spin?us=N` (CPU), `POST /scen/upload`, `/scen/fanout?n=N` (N calls to itself via `java.net.http.HttpClient`), `/scen/health`. The agent traces the outgoing calls itself; the native bundle has no HTTP-client instrumentation, so `NativeClientTracing` (a bean only when the OTel API is on the class path) creates the CLIENT span and injects the trace context, as the agent does.
- **Variants:** baseline / native / agent exactly as in §2 (`app03-base`, `app03-native`, agent 2.31.1, same `otel.*` and batch settings, heap 1 GB, Tomcat 200 fixed threads).
- **Harness additions** ([`scripts/run-one.sh`](scripts/run-one.sh), backwards compatible): `SCEN_JAR`, `SCEN_PATH`, `SCEN_METHOD`, `SCEN_BODY`, `READY_PATH`, `INSTANCES` (N JVMs in the app unit, [`factors/java-multi.sh`](factors/java-multi.sh)); k6 [`factors/scenario-java.js`](factors/scenario-java.js) (petclinic.js with one endpoint, several base URLs, POST bodies); the sampler sums context switches over all processes of the app cgroup.
- **Campaign** [`factors/factors.sh`](factors/factors.sh) (unit `bench-factors`, deadline-guarded):

| Series | Values | Rate |
|---|---|---|
| B0 warm-up study (baseline, agent) | 2 min ramp-in + 18 min measured | 3,000 req/s |
| response body | 0 / 4 KB / 64 KB (0 B twice: first and last point) | 3,000 |
| request body (POST) | 0 / 64 KB | 3,000 |
| waiting time | 1 / 10 ms | 3,000 |
| CPU work | 100 / 1,000 µs | 1,000 |
| request rate | 1,000 / 9,000 (+ 3,000 = response 0 B) | – |
| outgoing calls | 1 / 4 (+ 0 = rate 1,000) | 1,000 |
| request threads | Tomcat 20 / 200 fixed / virtual threads, waiting 10 ms | 1,000 |
| JVMs | 1 / 4, heap 512 MB each, traffic spread | 3,000 in total |

Each point: baseline → native → agent, 240 s warmup + 240 s measured (analysis: measured minutes 0–3), 59 runs, ~8.7 h. Build: [`factors/build-scenario.sh`](factors/build-scenario.sh) (offline, `javac` against the native build's class path).

**Result:** 59 / 59 runs, 2026-10-08 11:38 → 20:05, no failures, no skips. Analysis [`factors/factors.py`](factors/factors.py) → [`raw/factors/factors.md`](raw/factors/factors.md), charts 11–15, results.md §14. Trace check before the start: native = agent span tree and attribute keys for every scenario endpoint ([`raw/factors-check/`](raw/factors-check/)).
