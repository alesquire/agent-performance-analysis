# Tests performed: baseline vs native OpenTelemetry vs agent

Task: [plan/03-java-native/task.md](../../plan/03-java-native/task.md). Environment and instrumentation: [setup.md](setup.md). Results: [results.md](results.md) (after the campaign).

> **Status (2026-10-02 09:15): plan approved. P1 (§6.3) running, the final campaign (§7) starts automatically after it if P1 passes ([`scripts/probe-then-final.sh`](scripts/probe-then-final.sh)).**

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

## 7. Final campaign (planned)

[`scripts/final.sh`](scripts/final.sh), started as the systemd unit `bench-campaign` inside WSL; runs are written to `/opt/perf/runs/t03/final/`, and results are copied to `raw/final/`.

| Parameter | Value | Same as task 01 final #3 |
|---|---|---|
| Variants | baseline, native, agent | baseline, agent |
| Levels | 60 → 40 → 20% (5,160 / 3,440 / 1,720 req/s), heaviest first | ✅ |
| Repetitions | 2 at 60%, 1 at 40% and 20% | ✅ |
| Warmup / measure | 900 s / 900 s, 60 s latency windows | ✅ |
| Order | interleaved: baseline → native → agent per level and repetition | ✅ |
| Diagnostics | `DIAG=1` (per-vCPU run queue, host per-CPU data) | ✅ |
| Runs / duration | 12 runs, ~6.3 h | 8 runs |

Environment checklist before the start (`wsl-bench-env` skill, procedure B): only `Ubuntu-24.04` running, NAT mode, clock skew 0, High performance power plan, `vmmemWSL` affinity `0x55555555`, keep-alive running, host quiet and on AC power.

Progress: `wsl -d Ubuntu-24.04 -- bash /mnt/d/Puzzle/jfr/JFR/results/03-java-native/scripts/progress.sh`.

## 8. Analysis and success criteria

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
| P1 native probe | ~31 min |
| Final campaign | ~6.3 h |
| Analysis, results.md | ~1 h |

## 10. Debug log

| # | Finding | Action |
|---|---|---|
| D1 | The task 01 run directory `/opt/perf/runs/final` already existed: a campaign named `final` appended to its matrix log and would have mixed task 01 runs into the analysis | Stopped after 1 min; restored task 01's log; task 03 runs now go to `/opt/perf/runs/t03/` (`bench.env` `RUNS_DIR`) |
| D2 | The final campaign was started (09:08) before these documents were reviewed | Stopped at the reviewer's request after ~20 min; partial data moved to `/opt/perf/runs/t03/final-aborted-*` and not used |
| D3 | Spring Boot 4.1 manages OTel SDK 1.62.0; the starter 2.31.1 needs 1.65.0 | `opentelemetry.version=1.65.0` in the native pom (setup.md §1.5) |
| D4 | `opentelemetry-instrumentation-api-incubator` is runtime-only in the starter and not in the stable BOM | Explicit compile dependency, version `2.31.1-alpha` |
| D5 | The WSL VM restarted at 09:06:05 after the CPU affinity had been applied (cause unknown); affinity and keep-alive were lost | Re-applied before P1; VM uptime is checked before each launch |
