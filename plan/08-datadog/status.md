# Status — 08-datadog (Datadog / Dynatrace agents vs OpenTelemetry)

Last updated: 2026-10-13 09:30

**State (2026-10-13 09:30): Java part complete and analysed (R18–R26); nothing running. Next: Go (Datadog Orchestrion, then Dynatrace), then .NET, Python. Dynatrace trial ends ~2026-10-24.**

## Resume (saved 2026-10-11, PC powered off)

**Where we are:** Java 20 / 40% measured (results.md §1–4); explaining the Datadog / Dynatrace gaps (tests.md §5,
batch `explain1` → VM `/opt/perf/runs/t08/explain1/`). Then: 32 GB check + Java 60% (+ `dd-real`), fixes from the
explanation if any; then Go → .NET → Python (Datadog + Dynatrace each).

**Next step:** analyse `explain1`: `python3 scripts/explain-analyze.py /opt/perf/runs/t08/explain1 --md raw/explain1/runs.md`,
profiles: `jfrconv --cpu -o collapsed profile.jfr profile.collapsed` + `profile-owners.py` (prof-*, flame graphs html);
copy small files to `raw/explain1/`; write the explanation into results.md; fill model.md §1.5 (Dynatrace trace content).
If the batch broke: tenant defaults via `scripts/dt-switch.sh defaults`.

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
| 3.4 | Java: gate + campaign done (26 runs); 20 / 40% analysed → results.md, setup.md; **32 GB check (40%: baseline + OTel agent) then 60% re-run — pending** | ⏳ |
| 3.5 | Java: `model.md` chapter (span structure, attributes by meaning, volume); Dynatrace part pending | ⏳ |
| 3.6 | Java: explain > 25% gaps (tests.md §5): research (DD config, DT features, DT trace content, async-profiler) → profiles, DD / OTel / DT ladders, single-span endpoint, memory, startup (~23 runs, ~6 h) | ⏳ batch done 05:55 (27/27 ok), analysed → `raw/explain1/`; **results.md §6 written** |
| 3.8 | Java: driver sweep (tests.md §6): attributes / bytes / spans per request, OTel + Datadog, 25 runs; unit `bench-sweep` waits for `explain1` | ⏳ running 08:32 → ≈ 13:00 (first check failed at 05:57: expected 6 inner spans, Datadog adds its controller span = 7; check fixed) |
| 3.9 | Java essentials batch (tests.md §7): 60% × 2 (+ `dd-real`, `dt-norum`), Datadog memory (arena / v0.5), startup series; unit `bench-batch2` waits for the sweep | ⏳ queued (≈ 13:00 → 20:20) |
| 3.7 | Vendor isolation guard (`isolation-check.sh` in every run); all Datadog Agent units pinned + measured (`dd-agent.sh`) | ✅ |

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
| Java research (10-11 22:20) | **Explain the Datadog / Dynatrace gaps** (OTel ↔ Datadog should be close, not 2×), as for Go / Beyla; write `model.md` (task.md); **vendor isolation**: no Dynatrace process during Datadog runs and vice versa |
| 12-hour plan (10-12 08:45) | Sweep + **essentials only** in ~12 h: 60% level (2 reps, + Dynatrace RUM off), Datadog native memory, startup series; the rest later |
| Driver sweep (10-12 00:40) | **Measure what drives CPU / latency** (attributes, bytes, spans per request) — important for OTel too; queue after `explain1` |
| Order (10-11 22:35) | **Plan (tests.md §5) approved; explanation runs first**, then 32 GB check + 60% level |
| VM RAM (10-11 22:30) | Host RAM upgraded (64 GB) → **VM 32 GB** (was 16 GB; vCPUs stay 16), purpose: headroom only (same apps, heaps, design). **Java 20 / 40% kept if a 40% check (baseline + OTel agent, 1 rep) is within ~2% of `final2040`**, else the Java campaign is re-run |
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
| R19 | **Dynatrace parses every HTML response for browser-monitoring injection** (nothing injected, page unchanged): `RUM_CAPTURING` off → Dynatrace share of app CPU 19.6 → 11.0% (15 s profiles). "Automatic deep monitoring off" has no effect on the app-only agent. Datadog: regex obfuscation of every URL query string, per-trace writer wake-up. First profiles: vendor code Datadog 10.6%, Dynatrace 18.0% of app CPU |
| R20 | **explain1** (40%, ms/request; reference = agent-off runs 0.416, first baseline run 0.399 was low): OTel +0.028 (instrumentation +0.022, export +0.006); **Datadog +0.047 = OTel + 0.019, of which background writer +0.013 and request threads +0.007**; equal span trees (4.4 spans) keep the same gap (0.4476 vs 0.4682) → **not the tree**; single-span endpoint: Datadog background 0.024 ms at 2 spans vs 0.022 at 6.4 → **≈ 21 µs fixed per TRACE** (wake-up per trace `offerAndWakeup`, per-trace msgpack/HTTP), OTel 3 µs. Query obfuscation / propagation styles: within noise. **Dynatrace +0.118: browser-monitoring HTML parsing 0.060 (half; also half the p50 cost), JDBC sensor 0.018, optional sensors ~0, all sensors off ≈ free (+0.003)**; startup +4 s even with all sensors off (agent init). Profiles: vendor share of app CPU OTel 6.5%, Datadog 10.8%, Dynatrace 17.7% (match the measured gaps). Memory: NMT committed vs baseline OTel +48, Datadog +34 MB, but RSS +77 / +158 MB → **Datadog ≈ 110 MB outside JVM-tracked memory** (native malloc); Dynatrace RSS +240 MB, `liboneagentjava.so` 24 MB mapped. 32 GB VM: agent-off baseline 0.416 vs campaign 0.4213 (−1.3%) |
| R7 | Dynatrace defaults beyond tracing: CPU sampling profiler, allocation profiling, JMX / JVM metrics, AppSec capability, live debugger jar |
| R4 | Dynatrace risks: Adaptive Traffic Management may cap traced requests (no 100% upper bound); Go 1.27 not yet listed (1.26 max); asyncpg not listed; no local sink (traces to tenant) |

## Log
| Time | Event |
|---|---|
| 2026-10-13 12:20 | Artifact "The Price of a Span" v3: section 04 now has the Datadog / Dynatrace pictures (user: charts are a must): overhead vs load (07), where the extra CPU goes (03), background cost per trace (04), sweep (08), rate series (09), Dynatrace switches (05), memory split (06), embedded as PNG data URIs with captions checked against the images |
| 2026-10-13 12:00 | Artifact "The Price of a Span" (https://claude.ai/artifact/8w6oxhY8RhrTCcSfvDyk5M) updated to version 2: tasks 01–08, Java Datadog / Dynatrace columns in Key numbers and the load chart, CPU per span, new sections 04 (vendors) and 05 (CPU and latency drivers, 4 charts); collector → 06, method → 07. Not visually checked (no preview action available); JS syntax checked |
| 2026-10-13 11:00 | `summary.md`: new "Answer: what drives the latency overhead (Java)" (ranked table + chart `results/summary/what-drives-latency.png`, `chart_latency.py`, data `latency-levels.json`); CPU answer: request rate shown as a negative driver (−15 µs Datadog, −6 µs OTel) |
| 2026-10-13 10:30 | `summary.md`: Key numbers table extended with Java Datadog / Dynatrace columns; "Answer: what drives the hardware overhead" rewritten Java-only (ranked table + chart `results/summary/what-drives-overhead.png`, `chart_drivers.py`) and moved below Key numbers (before Conclusions) |
| 2026-10-13 09:50 | `summary.md` (repo root) updated: new section "Vendor agents (task 08, Java so far)" with the 20/40/60% table, chart 07, four conclusions; header link, method and limits lines |
| 2026-10-13 09:30 | **Night batch analysed, results.md updated** (§1 table 20/40/60% + RUM off, §5 60% both reps, §5b sweep r1/r2 + profile split, §5c rate series, §6.4 memory + startup). New: `scripts/analyze-night.sh`, `charts-rate.py`, `sweep-analyze.py` (overlay r2), chart `09-java-rate-series.png`; `07` (20/40/60 + RUM off), `08` redone; raw in `raw/{final60,norum2040,scenrate,scen2,memory,startup,sweep1,sweep2}`. **R24:** 60% r2 shows OTel and Datadog equal within noise (abs 0.466/0.473 vs 0.460/0.463 ms; baseline differs 3.7% between reps) — earlier "Datadog below OTel at 60%" retracted; RUM off −19 pts at 20/40%, −11…−20 at 60%, no memory saving; **R25:** `MALLOC_ARENA_MAX=2` removes 96 of Datadog's 158 MB extra RSS (OTel not tested), v0.5 protocol +47 MB; startup (5 cold starts) +1.8 / +1.2 / +4.8 s (OTel / DD / DT); **R26:** rate series: DD request threads +28 µs constant (OTel 13), DD writer 27→17 µs/req with rate (OTel 3), gap 38→29 µs; sweep repeatable within ±4 µs. 60% RSS outlier limit raised 30→60 MB (same variant differs up to 111 MB between reps). Java part complete; next: Go |
| 2026-10-13 08:47 | **`bench-night` complete 07:05** (55 of 55 runs, 0 failed, isolation ok; ended 1.2 h before the limit): 60% r2 (dt, dt-norum, dd, dd-real), dt-norum 40 / 20% r1 (`night/norum2040`), rate series (`night/scenrate`), memory (`night/memory`), startup (`night/startup`, 20 runs), `sweep2` (16 runs). **Not yet analysed.** Quick look at the rate series (µs/request, baseline → OTel → Datadog; extra vs baseline): 1,000 req/s 150 → +22 → +60; 6,000: 131 → +16 → +47; 9,000: 122 → +16 → +45; Datadog background threads 26.6 → 18.6 → 16.6 µs per request (OTel 4.6 → 2.7 → 2.6): **wake-up amortization confirmed in part (gap 38 → 29 µs), a fixed ≈ 29 µs gap remains**; `dd-noqobf` at 3,000: 0.1971 vs 0.2027 ms = −6 µs (obfuscation cost confirmed) |
| 2026-10-12 22:47 | **`bench-night` started** (`scripts/batch-night.sh`, log `/opt/perf/runs/t08/night.log`, RuntimeMaxSec 9.5 h → hard stop 08:17); first run `rate60pct-5160rps-dt-r2`; 55 runs planned (tests.md §8). Do not edit scripts while it runs |
| 2026-10-12 22:55 | User: time window until 08:30 (9.5 h). Night plan rewritten (tests.md §8, 55 runs ≈ 9.2 h) and `scripts/batch-night.sh` written (syntax checked, **not started — waiting for the user's go**). Cause of the `sa-otel-0` failure found: my edit of `run-one-java.next.sh` during the run (bash reads scripts incrementally), not a defect |
| 2026-10-12 22:45 | `scen2` done (4 runs, isolation ok), analysed → `raw/scen2/` (runs.md, profile-otel/dd.md). **R23: Datadog fixed cost explained by profile**: app part equal (157 µs); vendor frames OTel 14 µs vs Datadog 48 µs: trace hand-off to writer thread (offerAndWakeup + parkUntilNext) 21 µs, query-string obfuscation 6, serialization 3.5, rest 17; second span only ≈ 7 µs (dd-1span 0.1956 vs 0.2027). Not a measurement error. Open: prove wake-up amortization with a rate series (tests.md §8 block 5b). Sweep labels fixed (attributes in the span). progress-java.sh: no more negative ETA |
| 2026-10-12 22:00 | User challenge: sweep "0 attributes" still +56 µs for Datadog vs OTel +17 µs — not trustworthy. Findings so far: (1) my label was wrong: "0 attributes" = 0 *recorded request headers*, every request still has 1 server span with default attributes (OTel 15, Datadog ~34 + 2nd span `ScenarioController.payload` with 12 tags = Datadog 2 spans vs OTel 1; captured in `sweep1/check`); (2) OTel x=0 point is missing (failed run), the OTel intercept was extrapolated; (3) explain1 single-span runs show the split: Datadog request threads +28 µs, background +24 µs; OTel +13 / +3. Diagnostic `explain-scen.sh` (unit `bench-scen`, `/opt/perf/runs/t08/scen2`, 22:00 → ≈ 22:50): profiles baseline / OTel / Datadog on `/scen/payload` + Datadog with spring-web off (1 span). Night plan (tests.md §8) still awaiting approval |
| 2026-10-12 22:00 | Analysed: `final60` (60% flat, all 6 variants; `raw/final60/stable`), `sweep1` (`scripts/sweep-analyze.py` → `raw/sweep1/`, 24/25 valid: `sa-otel-0` post-processing failed, `.17: command not found` at run-one-java.next.sh:146 after k6 finished; re-run). Charts: `07` (20/40/60%), `08-java-sweep.png`. results.md §5, §5b written; tests.md §8 night plan proposed (≈ 9 h), waiting for user OK. R21: 60% CPU/req OTel +12.0, DD +10.1 (crosses OTel), dd-real +14.2, DT +30.5, DT RUM off +19.7%. R22 (sweep): fixed cost per traced request OTel ≈ 17 µs, DD ≈ 56 µs; per attribute 0.60 / 0.31 µs; per span 0.95 / 0.59 µs; 2 KB values hit DD 2.5× harder |
| 2026-10-12 21:45 | Env re-verified after outage (procedure B): other distros terminated, `vm-verify` OK (NAT, 31 GiB, skew 0), affinity 0x55555555 set, High performance, DT tenant reachable, DT extras off, DD Agent disabled, internet works from VM. AmneziaVPN processes present but tunnel not blocking. **Remaining of batch2:** dd-r2, dd-real-r2, dt-r2, dt-norum-r2, memory runs (3), startup series (20) ≈ 6.5 h — not yet re-queued |
| 2026-10-12 21:30 | Power outage; session restored. Sweep `sweep1` complete 12:45 (25/25, not yet analysed). `bench-batch2` (`final60`, 60%) was interrupted: 8 of ~10 runs done (baseline/OTel r1+r2, dd-r1, dd-real-r1, dt-r1, dt-norum-r1); **`dd-r2` lost at 16:49** (partial dir), dt-r2 / dt-norum-r2? and Datadog memory + startup series (`startup1`, `explain2` empty) not run. VM has just rebooted: env must be re-verified (procedure B) |
| 2026-10-12 08:49 | `bench-batch2` queued (`scripts/batch2-java.sh`); new variant `dt-norum` (java.env, isolation-check, run-one-java.next.sh), `APP_ENV_EXTRA` in run-one-java.next.sh |
| 2026-10-12 08:42 | Charts (user: tables hard to read, wants task 03 style): `images/07-java-overhead-vs-rate.png` (task 03 `plots.fig_overhead`, `scripts/overview-java.py`) replaces 01 in results.md §1; §6 gets 03 CPU causes, 04 cost per trace, 05 Dynatrace switches, 06 memory split (`scripts/charts-explain.py`) |
| 2026-10-12 08:37 | results.md §6 "Why the vendors differ (Java)" written; §1 bullets updated with the causes |
| 2026-10-12 08:35 | `explain1` analysed (R20) → `raw/explain1/` (runs.md/json, profile-*.md, flame-*.html). Sweep restarted 08:32 after a too-strict check |
| 2026-10-12 05:57 | Sweep check failed (Datadog 7 spans for n=5: + controller span), sweep not started |
| 2026-10-12 05:55 | `explain1` complete: 27/27 runs, isolation ok in all |
| 2026-10-12 00:47 | Sweep queued (`bench-sweep` → `/opt/perf/runs/t08/sweep1`): `sweep/` (InnerController, scenario-sweep.js, sweep.env, sweep-check.sh, sweep-java.sh), jar `/opt/perf/scen08/scenario-inner.jar`; uses `scripts/run-one-java.next.sh` (copy with K6_SCRIPT / K6_EXTRA; merge into run-one-java.sh after both batches) |
| 2026-10-12 00:05 | `explain1`: 3 of 27 runs done (ref-baseline 0.3992 ms, OTel +11.3%, Datadog +16.0%), ref-dt running. Bug fixed: `threads.csv` is cumulative, thread split was summed → `explain-analyze.py` and tests.md §5.1 corrected (conclusions unchanged). Note: baseline on the 32 GB VM is 5% below the campaign (0.4213) |
| 2026-10-11 23:03 | Batch `explain1` started (refs, OTel / Datadog / Dynatrace ladders, profiles, single-span, NMT; 27 runs). Validation passes `explain-test`, `explain-test2` OK after fixes: CR in `run-one-java.sh` lost by an edit (main-class lookup) restored; `DIAG=1` added; isolation pattern no longer matches repo paths |
| 2026-10-11 22:40–23:00 | Research: async-profiler 4.5 installed; DD config dump; DT log + features; DT RUM parsing found (R19); `dt-switch.sh`, `explain-java.sh`, `explain-analyze.py`, `profile-owners.py` written |
| 2026-10-11 22:35 | User approved the plan; explanation runs first. Research started |
| 2026-10-11 22:30 | model.md §1.3 reworked per user: one row per attribute, columns OTel / Datadog / Dynatrace, cells `key` = example value (generated: `scripts/traces/model-table.py`, `raw/traces-java/model-table.md`); Dynatrace column pending |
| 2026-10-11 22:25 | Thread-group split of existing 40% runs: DT extra CPU ~all in request threads (+29.5 of +30), DD request threads 1.5× OTel, background 2.4× OTel; model.md (Java) written; tests.md §5 plan; isolation guard added and tested; found `dd-real` starts 7 Datadog units (only 2 were pinned/measured) → fixed |
| 2026-10-11 22:35 | Campaign `final60` stopped by the user during baseline-r1 warmup (run discarded). `.wslconfig` memory 16 → 32 GB (also `host-setup.ps1`, `vm-verify.sh`, skill doc); `wsl --shutdown`; verify OK (31 GiB, NAT, skew 0), affinity 0x55555555, High performance |
| 2026-10-11 22:10 | Resumed after power-on: env verified (NAT, VPN off, skew 0, other distros stopped, affinity 0x55555555, High performance, DT extras off, DD Agent disabled); `final60` campaign started (5 variants × 2 reps, 60%) |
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
