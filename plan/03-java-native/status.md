# Status — 03-java-native (baseline vs native OTel vs agent)

Last updated: 2026-10-02

**State (2026-10-03 13:30): all measurements and diagnostics done (D14–D17 09:29–13:10); results.md final, incl. §9 why native and agent differ. Task ready for review.**

## Goal (from task.md)
Compare three variants of Spring PetClinic (task 01 app, built from `../spring-petclinic`):
- `baseline`: the app as is, no tracing;
- `native`: tracing added to the source code with the same OTel Java library the agent uses;
- `agent`: the same jar as baseline, plus the OTel Java agent.

The native and agent traces must cover the same scope. Acceptance: ≥90% attribute-key similarity and ≥80% attribute-value similarity, proven by two compared trace snapshots in `setup.md`.

Results folder: `results/03-java-native/`.

## Decisions (user interview, 2026-10-02)
| Topic | Decision |
|---|---|
| Native library | **OTel Spring Boot starter** `io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter` **2.31.1** (same version as the agent). It brings the same SDK and the same instrumentation library modules the agent embeds. Gaps are filled with `@WithSpan` and manual spans. |
| Coverage alignment | **Native matches the agent.** The agent stays at its defaults, so task 01 results stay comparable. The spans the starter does not create (Spring Data repository, Hibernate session/transaction, …) are added in the native code. |
| Jars | All jars are **built locally from source**. `baseline` and `agent` run **the same jar**, which has no OTel classes. `native` is a separate jar. The OTel library is pulled **as binary jars from Maven Central**, not built from `../opentelemetry-java-instrumentation`. |
| Source changes | A **local git branch** in `../spring-petclinic` (`native-otel`). Baseline/agent are built from the original commit `500158f`. |
| Similarity metric | **Per span, then averaged.** The same request is sent to both modes, and spans are matched by tree position + kind + name. Keys: Jaccard(agent keys, native keys) ≥ 90%. Values: share of common keys with equal values ≥ 80%, excluding volatile values (ids, timestamps, durations, thread ids, peer ports). Every endpoint of the k6 mix must pass. |
| Attribute scope | **All attributes count: span attributes and resource attributes.** |
| Export config | **Mirror the agent:** OTLP http/protobuf to the same discard collector, BSP 65536/4096/200, metrics and logs exporters off, every request sampled. Agent and native differ only in how the library is injected. |
| Performance scope | **Same as task 01:** same rates (20/40/60% of task 01's calibrated max), 30-minute runs, 60% ×2. All three variants are re-run in one interleaved campaign. No JFR variant. |
| Environment | The saved Java distro `Ubuntu-24.04`; the .NET distro is shut down (task.md). |
| Final layout (2026-10-02 21:30) | **Two runs at every RPS point**: 3 variants × 60/40/20% × 2 = 18 runs (~9.5 h). D11 gate before it, which chains automatically if it passes. |
| Explanation (2026-10-02 22:00) | results.md needs a detailed answer to why native is cheaper than the agent. Inputs: the final campaign + D12 (profile attribution) + D13 (ablations, inventory). Order: final overnight, D12–D13 on 2026-10-03. |
| Analysis periods (2026-10-03) | Per load level: best continuous 5-min period (lowest CPU CV of the worst run) in each of the two repetitions, keep the better one; only these 3 periods are used for all metrics and shown (shaded) on the charts. Tools: pickwindow.py, windows.py, stable-window.sh. |
| Process (2026-10-02, mid-task) | setup.md (with an explanation of the native instrumentation and code snippets) and tests.md must be ready **before** real measurements. Keep `raw/smoke/`. |

## Plan
| # | Item | Status |
|---|---|---|
| 0 | Interview | ✅ |
| 1 | Java distro restored (.NET distro terminated, mirrored for downloads → NAT, verified, affinity re-applied 09:05); base jar built from local repo (`/opt/perf/app03-base`, 93 libs, 0 OTel) | ✅ |
| 2 | Research: agent span inventory (5 instrumentations, 6.15 spans/req) vs starter coverage (server + JDBC); setup.md §0.1 diagram + §1 comparison | ✅ |
| 3 | Branch `native-otel` (4 commits): starter + `tracing` package (repository interceptor, EntityManager/Query proxy, commit span), thread details | ✅ |
| 4 | Trace comparison tool + capture; **accepted: keys 98.2–100%, values 94.7–96.3%, identical span trees**; snapshots in setup.md §2.3 | ✅ |
| 5 | Scripts made variant-aware (baseline/native/agent), Δ agent vs native, spans/request; smoke test passed | ✅ |
| 6 | setup.md (incl. §1.5 step-by-step with code) and tests.md | ✅ approved 2026-10-02 |
| 7 | P1: native burn-in/flatness probe at 60% (~31 min), `probe-then-final.sh` | ❌ saturated (tests.md §6.3); investigating |
| 7b | D8–D10 diagnostics (class path), bundle jar built, trace re-check on bundle (PASS, `raw/traces-bundle`) | ✅ |
| 7c | D11 gate: bundle native vs baseline/agent at 60% ([`raw/diag-bundle`](../../results/03-java-native/raw/diag-bundle/comparison.md)) | ✅ PASS 21:55 (no host.csv data, E4) |
| 8 | Final campaign: baseline/native/agent, 60/40/20% × 2 = 18 runs (~9.5 h), `final.sh` | ✅ 22:04–07:06, 18/18 flat, all delivered |
| 8b | Diagnostics D14–D17 (tests.md §11): D16 inventory, agent-min trace check (100%/100%), D14 profiles, D15 ablations, D17 NMT | ✅ 13:10 |
| 9 | results.md | ✅ final 2026-10-03 13:30 |

## Findings so far
- **F1** The agent's 6.15 spans/request come from Tomcat (server span), Spring Data (repository spans), Hibernate (`Session.find`, `SELECT <entity>`, `Transaction.commit`) and JDBC. Controller/view spans are off by default in 2.31.1.
- **F2** The starter alone covers only the server and JDBC spans: 6–8% key similarity on `/owners/*`, rejected.
- **F3** Remaining differences after alignment: `telemetry.distro.name` (kept on purpose) and `db.user` (the starter's DataSource wrapper doesn't see the user). Instrumentation scope names differ but are not attributes.
- **F4** `Transaction.commit` appears only under `findById`: derived query methods are not transactional in Spring Data JPA (same in both variants).
- **F5** Smoke (30 s, not a result): the agent's startup was ~+50% vs baseline and native's was not slower; the agent has ~+2,200 more loaded classes than native.

## Timeline
- 2026-10-02 (times approximate) interview; ~08:45 distro switch, base build; 08:50 agent capture; 08:55–09:00 native code, accepted; 09:00 smoke; 09:08 campaign started, stopped (D1 wrong run dir, then D2 docs-first request); docs written.

## Environment state
- `Ubuntu-24.04` running in NAT mode with `wsl-keepalive`; `Ubuntu-24.04-dotnet` stopped. Affinity 0x55555555 applied 09:05 (lost on any `wsl --shutdown`). High performance power plan active.
- **E1** The WSL VM restarted at 09:06:05 (cause unknown, after the affinity had been applied at ~09:05): affinity lost and keep-alive gone. The aborted runs ran without affinity (unused anyway). Re-applied at 09:14; VM uptime checked before launching P1. Check `/proc/uptime` before every launch.
- **F6** P1: native CPU per request 0.675 ms (+54% vs task-01 baseline, agent +9.8%) at the same 6.15 spans/request → saturated at 60% (4,774 of 5,160 req/s, p50 169 ms). Being profiled.
- **F8** D8 hypothesis test (60%, 5+3 min, [`raw/diag-classpath`](../../results/03-java-native/raw/diag-classpath/comparison.md)): CPU/request baseline 0.496, `native-off` (152-jar class path, SDK off) 0.593 (+19.5%), native 0.564 (+13.6%), agent 0.493 (≈ baseline). The class path alone explains the native overhead; tracing itself adds ~nothing on top.
- **F9** D9 trimmed native (134 jars, [`raw/diag-trimmed`](../../results/03-java-native/raw/diag-trimmed/comparison.md)): still 0.616 ms/req (+34% vs baseline 0.459), p99 453 ms → not enough.
- **F10** D10 JFR at 60% (`/opt/perf/runs/t03/diag-profile60`): classpath lookup (`ClassPathResource.resolveURL` from `PathResourceResolver`) = 41.0% of samples in native vs 28.9% in agent. Fix: OTel library shaded into one jar (`otel-bundle`, 94 libs like baseline+1); built (`/opt/perf/app03-native`, d9ea833), **not yet measured, trace equivalence not yet re-checked**.
- **F7** Profile (D7/D8): no OTel code hotspot; the extra native CPU sits in classpath resource lookups (one per page link, misses walk all jars). Native's class path has 152 jars vs 93; the agent's jar is outside the app class path. User expectation (2026-10-02): native CPU and RAM should be between baseline and agent, slightly below agent; +50% over agent = a problem to find.
- **E2** Power outage ~11:25 (last VM boot 11:22–11:23; WSL back 21:25). Affinity reset to ffff, keep-alive inactive, `Ubuntu-24.04-dotnet` found running. No run was in progress (D11 not started).
- **E3** 21:30 recovery: `Ubuntu-24.04-dotnet` terminated, `vm-verify.sh --start` all OK (NAT, skew 0, keep-alive), High performance plan, affinity 0x55555555 re-applied.
- **F11** D11 gate (60%, 5+3 min): CPU/req baseline 0.398, native 0.448 (+12.7%), agent 0.475 (+19.4%); p99 1.87 / 3.03 / 3.69 ms; RSS +25 MB native, +67 MB agent; startup native 3.5 s vs agent 5.1 s. All delivered, all flat. Native now sits between baseline and agent, matching the user's expectation.
- **E4** After the 21:25 boot the `WSLInterop` binfmt entry was missing, so `powershell.exe` could not run from WSL → `host.csv`/`host-cpus.csv` were empty in the D11 runs (no host freq/busy/steal). Re-registered 21:58 (`echo ':WSLInterop:M::MZ::/init:PF' > /proc/sys/fs/binfmt_misc/register`), sampler verified. Add this check to pre-launch.
- **F12** Final campaign (2 runs per point, ± = between runs). CPU per request vs baseline: native +9.1 / +10.7 / +11.2%, agent +8.0 / +10.3 / +11.3% at 20 / 40 / 60%. **Native vs agent on CPU = +1.0 / +0.3 / −0.1%, i.e. no difference** (the gate's −5.9% was a short single-run effect). Native is lower on memory: live heap −12 to −14 MB, metaspace −10 MB, RSS −39 to −46 MB at 40/60% (at 20% one native run had RSS 1,518 MB, an outlier). Native is also lower on startup: −35 to −41% time to ready, −37 to −44% startup CPU, −2,230 classes. Latency is equal at 20/40%. At 60% native's p90 and p99 are higher (1.43 vs 1.15 ms, 3.66 vs 3.09 ms) and it dropped ~300 requests per run vs ~20; the second native run had a 2-minute CPU bump (2.58–2.62 cores, strict flatness "no").
- **F13** Headline at 60% (run 1): CPU/req +10.0% native, +12.8% agent (agent vs native +2.5%; with run 2 −2.2%, mean +0.1% → not resolvable). RSS +19 / +47 MB, live heap +7 / +24 MB, p99 +0.93 / +0.83 ms.
- **F14** On the chosen periods: CPU/req native +8.6 / +10.6 / +11.0%, agent +8.1 / +10.2 / +13.6% (agent vs native −0.5 / −0.3 / +2.4%; sign at 60% not stable across repetitions). Fixed memory (metaspace + code cache + mapped jars) native +20 MB vs agent +43 MB; live heap +7–8 vs +23–24 MB. p99 native/agent +0.03/+0.04, +0.10/+0.12, +0.66/+0.85 ms. 20% native r1 is the RSS-outlier run (+124 MB).
- **F15** 2026-10-03: whole-window outputs of the final campaign moved to `raw/final/whole-window/` (reference only); every chart and number in results.md now comes from `raw/final/stable/` (chosen periods, 3 analysed runs per variant, startup included). Chart captions are period-aware.
- **F16** 2026-10-03: RSS conditions added to the period rule (flat ≤ 10 MB, level ≤ 30 MB from the variant median) after the native 20% r1 RSS outlier (+93 MB from startup) and baseline 40% r1 RSS step. Results: CPU/req native +9.5 / +10.3 / +11.0%, agent +7.9 / +9.7 / +13.6%; RSS native +37 / +34 / +17, agent +73 / +62 / +45 MB; RSS + metaspace (user's view; double-counts metaspace) native +51 / +48 / +31, agent +98 / +86 / +69 MB. Charts: error bars on every point (inside-period SD; snapshots: SD across analysed runs), value-only labels, new 07-memory-breakdown.
- **F17** D16 (2026-10-03): agent loads 180 instrumentation modules, transforms 234 classes (51 JDK executor/thread classes, class loaders, Logback, Hikari background tasks among them); native transforms none, 7 OTel auto-configurations active. `agent-min` (tomcat, servlet, spring-webmvc, spring-data, hibernate, jdbc only) produces identical traces to the agent.
- **E5** 2026-10-03 09:28: Python edits on Windows had written CRLF into bench.env (and .py/.md files): bash could not source bench.env. All converted back to LF; pre-launch check now rejects CRLF scripts. Affinity re-assert UAC prompt was not confirmed; the VM has not restarted since the affinity was applied (2026-10-02 ~21:35), so it still holds.
- **F18** D14–D17: OTel code = 34 µs/request in both variants (same proportions); allocations +11% in both; agent-min = agent in CPU but −20 MB RSS, −1.7 CPU-s startup; export ≈ 0.01–0.03 ms/request in both; NMT: JVM-tracked +28 MB native vs +55 MB agent (agent: class metadata, code, instrumentation work memory, mapped jar), native +15 MB outside NMT.

## Factor analysis (2026-10-08, user: 12-hour measurement set, block B)

| Date | Event |
|---|---|
| 10-08 09:20 | Prepared (not yet run): scenario controller in PetClinic (factors/src, native client span for fan-out), harness additions (run-one SCEN_*, INSTANCES, k6 scenario-java.js, sampler ctx switches over all processes), campaign factors.sh (B0 warm-up study + 19 trios, 59 runs, ~8.7 h); tests.md §12. Starts after task 06 block A (~11:35): switch to distro Ubuntu-24.04, build, smoke, trace check |
| 10-08 11:40 | Build offline OK (scenario-ctl.jar). Smoke: baseline / native / agent payload + fan-out, upload 64 KB, 2 JVMs, virtual threads: 0 failures; spans per request native = agent (payload 1.00, fan-out 1: 3.00). Trace check (factors/capture-scen.sh, raw/factors-check/): same tree and parents, identical attribute keys on every span (server, CLIENT, nested server, upload). **bench-factors started 11:38**, deadline 21:14, expected end ~20:25 |
| 10-08 12:45 | B0 + first trio done, no failures. Warm-up: baseline flat (±1.5%) from ~1.5 min; agent flat from ~1.5 min but +3% step at minute ~15 (to check in gc.log); 4 min warmup sufficient. Response 0 B @3,000: baseline 150.8 µs/req, native +18.9, agent +18.6 µs; memory native +24 MB, agent +142 MB; 1 span/request both. factors.py tested |
| 10-08 14:45 | 20/59 runs done, no failures. Response / request body: native +19…+23, agent +16…+24 µs/req (flat). Memory (app cgroup anon): baseline 1,301–1,332 MB stable; native 1,330–1,389, agent 1,359–1,454 MB vary run to run (±40 MB) independent of the factor → memory reported as average + range; factors.py uses anon (memory.current includes log page cache) |
| 10-08 18:35 | 48/59 runs, no failures. Rate 1,000 / 9,000: native +27 / +15, agent +20 / +12 µs (wake-ups, as Go); fan-out per call: native ~21, agent ~32 µs (base HttpClient 11–38 wake-ups/req → no wake-up correction for fan-out); Tomcat 20 vs 200 threads: no effect |
| 10-08 20:30 | Block B complete 20:05 (59/59, no failures). factors.py final (anon memory; p95 noise band ±0.02 ms; warm-up reference = median of minutes 2–14; fan-out without wake-up correction). Findings: 1 span ≈ 17–22 µs CPU in both modes, flat across body sizes, waiting, CPU time, thread model; falls ~40% with rate (1k → 9k); per outgoing call native +21 / agent +32 µs; 4 JVMs: agent +41 µs/req (+0.11 cores user = ~37 millicores background per JVM), native unchanged; memory per JVM ~37–42 MB, agent ±100 MB run noise; warm-up: baseline ~1.5 min, agent 3.75 min, agent +3.6% step after 15 min (GC rate unchanged). results.md §14 + §1 pointer + data row; tests.md §12; summary.md factor table (Java + Go) and conclusion 6 |
