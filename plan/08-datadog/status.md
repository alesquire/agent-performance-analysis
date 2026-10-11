# Status — 08-datadog (Datadog / Dynatrace agents vs OpenTelemetry)

Last updated: 2026-10-10

**State (2026-10-11): Java 20 / 40% analysed (results.md, setup.md written); 60% level to be re-run later (user decision).**

## Resume (saved 2026-10-11, PC powered off)

**Where we are:** Java done at 20 / 40% (results.md §1–4, setup.md, tests.md); Java 60% level (+ `dd-real`) to be
re-run; then Go → .NET → Python (Datadog + Dynatrace each).

**Next step: Java 60% re-run** (5 variants × 2 = 10 runs, ~5.1 h; best overnight):
`VARIANTS="baseline;otel-agent;dd;dd-real;dt" REPS=2 DIAG=1 WINDOW=60 bash scripts/campaign-java.sh final60 8600 900 900 "60"`
(start as systemd unit `bench-campaign` like `gate-then-campaign-java.sh`), then `stable-window-java.sh final60`,
`dt-share.py raw/final60`, merge into results.md (§1 table, §5) and the chart.

**After power-on, before any measurement (wsl-bench-env procedure B):**
1. Host VPN (AmneziaVPN) **off** — otherwise the VM has no internet and `dt` runs fail.
2. Only `Ubuntu-24.04` running; `vm-verify.sh --start` (keep-alive, clock skew 0; "internet reachable" warning is
   expected with the VPN off, mode is still NAT).
3. `host-affinity.ps1` (UAC) → vmmemWSL 0x55555555; power plan High performance.
4. Dynatrace: tenant reachable (`dynatrace/dql.sh 'fetch dt.system.buckets | limit 1'`); extras still off
   (`scripts/dt-features.sh show` → all `enabled=False`). **Trial started 2026-10-10 → expires ~2026-10-24**:
   finish all Dynatrace runs (Java 60%, Go, .NET, Python) before then.
5. Datadog Agent stays disabled outside `dd-real` runs (`systemctl is-enabled datadog-agent` → disabled).

**State kept on disk:** VM `/opt/perf/runs/t08/` (all runs), `/opt/perf/agents/` (dd-java-agent), `/opt/dynatrace/oneagent`,
`/opt/perf/otelcol-contrib`; repo `results/08-datadog/` (scripts, raw, images, docs), `dynatrace/` (git-ignored
credentials + `dql.sh`), `D:\Puzzle\tools\dynatrace\` (agent zip). Nothing committed to git yet for task 08.

## Goal (from task.md)
Compare baseline, OTel native, OTel agent, Datadog agent and (if feasible) Dynatrace OneAgent on the existing test
services (Java → Go → .NET → Python): CPU, RAM, latency, startup. Agent injection mode only; dummy collector; trace
content equalized with OTel as far as possible. Results folder: `results/08-datadog/`.

## Plan
| Step | Item | Status |
|---|---|---|
| 1 | Interview the user | ✅ Done |
| 2 | Research: how Datadog / Dynatrace inject per language (Go compile time?), backend needs, suitability of our apps → `results/08-datadog/features.md` | ✅ Done |
| 3 | Per language (Java, Go, .NET, Python), Datadog first, Dynatrace second: environment, trace-format comparison and equalization, performance tests | ⏳ Java |
| 3.1 | Java: Datadog components (dd-java-agent 1.67.1, Datadog Agent 7.84.2 + fake intake), collector with datadog receiver | ✅ |
| 3.2 | Java: trace comparison OTel agent vs Datadog (`raw/traces-java/`) | ✅ |
| 3.3 | Java: harness (`run-one-java.sh`, matrix, campaign, progress, analysis) + pipeline test (5 variants, 20%, 30 + 60 s; `raw/pipetest/`) | ✅ |
| 3.4 | Java: gate + campaign done (26 runs); 20 / 40% analysed → results.md, setup.md; **60% re-run pending** | ⏳ |

## Decisions (user)
| Topic | Decision |
|---|---|
| Datadog trace sink (10-10) | **Both**: main runs → otelcol-contrib 0.162.0 `datadog` receiver → nop (same dummy collector as before); plus the real Datadog Agent (no backend) at 60% to show its host cost |
| Dynatrace (10-10) | User will get a **trial tenant**; tests must fit its 15-day window; OneAgent reaches the tenant via an **HTTP proxy on the Windows host** (VM stays in NAT mode) |
| Datadog configuration (10-10) | **Equalized to OTel**: tracing defaults, extras OTel does not do switched off (runtime metrics, telemetry, AppSec, profiler, data streams), 100% sampling |
| OTel / baseline numbers (10-10) | **Re-test baseline and OTel agent at 60% (Java: 5,160 req/s)**; if close to the earlier measurements, reuse all earlier figures (tasks 01–06) |
| Go (10-10) | Datadog's Go "agent" = **Orchestrion** (compile-time rewrite), equivalent of the OTel Go compile-time agent |
| Trace equalization (10-10) | **Same span tree per request** (Datadog integrations enabled/disabled to match OTel); attributes not renamed, compared as % identical keys / values |
| Dynatrace sampling (10-10 13:30) | **Measure Dynatrace as shipped**: every request instrumented, Adaptive Traffic Management keeps ≈ 1,000 traces / min; extras off where the tenant allows; kept share reported with every result |
| Trace similarity (10-10 16:00) | **Nominal equalization**: attributes matched by MEANING (equal meaning = equal key), not renamed; goal: comparable volume between Datadog and OTel |
| 60% level (10-11) | **Analyse 20 / 40% now; re-run 60% later** |
| Schedule (10-10) | **As tasks 01–06**: levels 20 / 40 / 60%, 10–15 min warmup + 15 min measure, 2 repetitions, ≤ 12 h measuring per language; real Datadog Agent at 60%; startup runs |

## Research (step 2)
| # | Finding |
|---|---|
| R1 | Datadog feasible for all 4: dd-java-agent 1.67.1 (JDK 25 GA; Spring Boot 4 not listed, MVC instrumentation open-ended → verify), Orchestrion v1.13.1 + dd-trace-go v2.11.1 (compile time), .NET tracer 3.55.1 (.NET 10 GA; no EF Core spans), ddtrace 4.15.6 (Python 3.14; sqlalchemy needs explicit patch) |
| R2 | Datadog sink: otelcol-contrib `datadog` receiver (alpha, /v0.3–v0.7 traces) → nop |
| R3 | Dynatrace full-stack OneAgent **not supported in WSL2** → app-only code modules via `LD_PRELOAD=liboneagentproc.so` (Java, Go, .NET, Python), PaaS token, `DT_PROXY` |
| R5 | Host networking: AmneziaVPN claims the WSL subnet (metric 0) → no VM↔host traffic and no internet in NAT mode. **With the VPN off, NAT mode has direct internet** (no proxy, no mirrored switch needed) |
| R6 | Dynatrace Java smoke (app-only agent 1.347.53, 200 req/s, 3 min): agent connects (FULL mode), services Tomcat + H2 detected, request metrics count every request (36,980); startup 9.4 s; Adaptive Traffic Management on; the 1,000 RootPathThreshold in the log is the agent's local default, reset by the server 2 s later (user's article: ATM target, not a hard cap) |
| R8 | Traces are stored in the **classic** trace store (`server.service_calls.persisted` 15.7k calls / 28.7 MB), not Grail: OpenPipeline has no span records, `fetch spans` = 0 and the new Distributed Tracing app is empty. Logs: none (app-only agent). Counting works via `dt.sfm.oneagent.code_module.traces.processed / .sampled` (reported per 5 min) |
| R9 | **5,160 req/s, 25 min (12:52–13:18 GMT+4): every request processed (1,548,000 per 5 min = 5,160/s), traces kept ≈ 2,100/min in the first ~10 min, then 1,010–1,040/min = 0.33%**; ATM did not raise it within 25 min although the included volume is large. 200 req/s: 5,593 of 35,910 kept (15.6%). Request metrics are estimates (+2…+5% per minute). 0 failed requests, startup ≈ 9 s |
| R10 | Datadog Java span tree (7 captured requests): 42 spans vs OTel 39; mix-weighted **6.40 vs 6.15 spans per request** (load test: 6.41 / 6.14). Datadog adds a controller span + view-render span per request (`spring-web` integration; switching it off also drops the route → kept on); OTel adds Hibernate spans (Datadog has no Hibernate ≥ 6 instrumentation); repository and JDBC spans match 1:1 |
| R11 | Attributes without renaming: key similarity 12% (9% incl. Datadog internal tags), value similarity 23%; common keys mostly HTTP method / status / route, thread, service, SDK (`raw/traces-java/comparison.md`) |
| R12 | Datadog extras found and switched off beyond the plan: code origin for spans (stack frames per entry span), rate limiter 100 traces/s with a sampling rate set (`dd.trace.rate.limit` raised: otherwise the real agent drops ~97% of traces) |
| R13 | Real Datadog Agent at 1,720 req/s: trace-agent ~0.1 core, core agent ~0.015 core, ~130 + 50 MB; forwards all traces with the raised rate limit; intake to a local fake intake |
| R14 | **Trace similarity threshold (task 03: ≥ 90% keys, ≥ 80% values) not met by Datadog**: 12% / 23% via the collector's datadog receiver (which already maps some keys to OTel names). Tried: undocumented `dd.trace.otel.semantics.enabled` (no effect via the Datadog protocol); Datadog's OTLP export (preview, `dd.trace.otel.enabled` + `otel.traces.exporter=otlp`): **worse, 2% / 11%** (raw Datadog tags: `http.status_code`, `db.type`, …). Saved in `raw/traces-java/dd-otelsem*`, `dd-otlp` |
| R15 | By meaning (`semantic.py`): matched spans **81% keys / 100% values**; all spans 38% (tree difference); process level 53% / 100%. Volume per request (mix): OTel 43 attributes / 1,384 B vs Datadog 57 / 1,292 B without internal tags, 115 / 3,324 B with them. `dd.env` removed (OTel sets no environment) |
| R16 | **Gate failed** (16:01–17:01): baseline 0.5032 ms (+21% vs task 03), OTel agent 0.5027 (+6.5%), overhead −0.1%. The whole 60% level (gate + campaign 17:01–22:04) is unstable: CPU SD 2.8–4.6% (vs ≤ 1.6% at 20 / 40%), 0 / 12 strictly flat, up to 2,640 dropped iterations, baseline 0.4423–0.5032 between runs, tracking host busy % (evening host activity). Host CPU clock steady (perf ≈ 123%) |
| R17 | **20 / 40% (night) reproduce task 03**: baseline +1.5 / +2.2%, OTel agent +1…+3%, overhead +8.5 / +9.3% (task 03: +7.9 / +9.7%). Most-stable-5-min rule: no eligible 60% period with RSS outlier 30 MB (Datadog / Dynatrace RSS differ 30–50 MB between repetitions); diagnostic with 80 MB: 60% baseline 0.4347, OTel +8.5%, dd +13.8%, dd-real +9.5%, dt +27.0% |
| R18 | Java 20 / 40% (stable 5-min rule, r1 at both): CPU per request vs baseline OTel +7.6 / +8.8%, **Datadog +15.1 / +14.9%, Dynatrace +28.6 / +29.3%**; RSS + metaspace +90 / +197 / +266 MB (20%); startup +1.9 / +1.1 / +5.6 s; p50 +0.02 / +0.02 / +0.11 ms. Dynatrace kept 3.5–7.7% of traces (6–8k/min) |
| R7 | Dynatrace defaults beyond tracing: CPU sampling profiler, allocation profiling, JMX / JVM metrics, AppSec capability, live debugger jar |
| R4 | Dynatrace risks: Adaptive Traffic Management may cap traced requests (no 100% upper bound); Go 1.27 not yet listed (1.26 max); asyncpg not listed; no local sink (traces to tenant) |

## Log
| Time | Event |
|---|---|
| 2026-10-11 10:20 | Session state saved (Resume section); user powers off the PC |
| 2026-10-11 10:10 | 20 / 40% analysed; results.md, setup.md, chart 01, diagram 02 |
| 2026-10-11 09:40 | Campaign complete 06:06 (26 runs, OTel agent included after the failed gate); analysis: R16, R17 |
| 2026-10-10 17:01 | Gate FAILED (R16) → campaign started with otel-agent |
| 2026-10-10 16:01 | User approved; Dynatrace extras switched off (`dt-features.sh off`, 9 keys); env checked (NAT, VPN off, skew 0, affinity 0x55555555, High performance); gate + campaign chain started |
| 2026-10-10 16:05 | Semantic (by-meaning) trace comparison done (R15) |
| 2026-10-10 15:50 | User asked about the 90 / 80% threshold: not met (R14); OTel-semantics and OTLP-export modes tried, no improvement |
| 2026-10-10 14:05 | Pipeline test 13:51–14:00 OK (all 5 variants run and analysed); tests.md drafted for review |
| 2026-10-10 13:50 | Java prep: Datadog installed, trace comparison done (R10–R12), real agent checked (R13), task 08 harness built; pipeline test (5 variants, 20%) started |
| 2026-10-10 13:30 | Decision: Dynatrace measured as shipped |
| 2026-10-10 13:25 | Dynatrace 5,160 req/s × 25 min run done (R9); traces in classic store (R8) |
| 2026-10-10 | Dynatrace: tokens OK (stored outside docs, `dynatrace/` git-ignored); agent 1.347.53 downloaded; VPN found blocking VM traffic, user turned it off; Java smoke run done (R6) |
| 2026-10-10 | Research done → features.md (R1–R4) |
| 2026-10-10 | Interview done (7 decisions) |
| 2026-10-10 | Task started; plan.md set to [In Progress] |
