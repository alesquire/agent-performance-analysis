# Task 08 — tests (Java first)

> **Status (2026-10-10 16:02 GMT+4): Java gate running (→ ~17:01), campaign follows automatically (→ ~03:20).**
> Go, .NET, Python follow the same pattern later.

## 1. In brief

| Question | Test |
|---|---|
| Are task 03's OTel / baseline figures still valid? | **Re-test**: baseline + OTel agent at 60% (5,160 req/s), 1 run each, compared with task 03 (§3) |
| What do Datadog and Dynatrace cost vs baseline? | **Campaign**: baseline, Datadog (`dd`), Dynatrace (`dt`) at 20 / 40 / 60%, 2 repetitions (§4) |
| What does the real Datadog Agent add on the host? | `dd-real` at 60%, 2 repetitions (§4) |
| Is the trace content comparable? | Trace capture and comparison (§2, done) |

## 2. Variants and trace content (done)

| Variant | What runs | Traces go to |
|---|---|---|
| `baseline` | PetClinic, no tracing (task 03 `app03-base`) | – |
| `otel-agent` | + OTel Java agent 2.31.1, task 03 settings | collector OTLP → nop |
| `dd` | + dd-java-agent 1.67.1, equalized (below) | collector `datadog` receiver → nop |
| `dd-real` | as `dd` | **real Datadog Agent 7.84.2** → local fake intake (no data leaves the VM) |
| `dt` | + Dynatrace OneAgent 1.347.53 app-only (`LD_PRELOAD`), **as shipped** | Dynatrace tenant (internet; host VPN off) |

**Datadog settings** (`scripts/java.env`): every trace kept (`dd.trace.sample.rate=1`, rate limit raised from 100
to 1,000,000 traces/s), and everything OTel's agent does not do switched off: client stats, runtime metrics / JMXFetch,
telemetry, profiler, AppSec / IAST, remote config, data streams, crash tracking, dynamic instrumentation, code origin.
Log injection stays on (OTel's agent does it too).

**Dynatrace settings**: defaults, except the extras switched off in the tenant before the first `dt` run (CPU sampling,
allocation profiling, live debugger, JVM / extension metrics, software-component reporting;
[features.md §4](features.md#4-dynatrace)). Adaptive Traffic Management stays on: ≈ 1,000 traces / min exported.

**Trace content** (captured requests; [`raw/traces-java/semantic.md`](raw/traces-java/semantic.md), raw keys in
[`comparison.md`](raw/traces-java/comparison.md)). Attributes are matched **by meaning, not renamed** (user decision
2026-10-10): e.g. `db.statement` ↔ Datadog's resource name, `client.address` ↔ `peer.ipv4`, `url.scheme` / `server.port`
↔ `url.full`.

| | OTel agent | Datadog | Note |
|---|---|---|---|
| Spans per request (k6 mix) | 6.15 | **6.40** (+4%) | different trees (below) |
| Span attributes per request (mix) | 43 | **57** w/o Datadog internal tags, 115 with them | |
| Attribute bytes per request (mix) | 1,384 | **1,292** w/o internal tags, **3,324** with them | internal tags (`_dd.*`, sampling, ids) are sent too |
| Same meaning, matched spans: keys / values | – | **81% / 100%** | raw names: 12% / 23% |
| Same meaning, all spans (unmatched span = 0) | – | 38% | span-tree difference |
| Process / resource information | 19 keys | 10 keys; 53% / 100% | OTel adds host / OS / runtime details |

- **Span trees**: Datadog has no Hibernate ≥ 6 instrumentation; OTel has no controller / render spans. Switching
  Datadog's `spring-web` integration off would remove those two spans but also the route (span named just `GET`).
- **Missing on each side** (matched spans): OTel-only `db.connection_string`, `db.sql.table`,
  `network.protocol.version`; Datadog-only `db.client.connection.pool.name`, peer service (`service.name` = `h2`),
  `servlet.context`.
- **Volume is comparable** in meaningful content (1,384 vs 1,292 bytes); Datadog's wire volume is ~2.4× because of its
  internal tags.

## 3. Re-test of task 03 (gate)

Baseline and OTel agent at 5,160 req/s, 900 s warmup + 900 s measure, same harness as task 03 (now with the contrib
collector, which also listens for Datadog). ~1 h.

| Metric (task 03, 60%) | Value | Re-test passes if |
|---|---|---|
| CPU per request, baseline | 0.4153 ms | within ±3% |
| CPU per request, OTel agent | 0.4718 ms (+13.6%) | within ±3%; overhead within ±3 pp |
| RSS + metaspace, both | task 03 §4 | within ±20 MB |
| Spans per request, OTel agent | 6.15 | ±1% |

Pass → task 03's OTel figures (all levels, native and agent) are reused in the comparison. Fail → OTel agent joins the
campaign (+3 h).

## 4. Campaign

| Parameter | Value |
|---|---|
| Variants | `baseline`, `dd`, `dt` at every level; `dd-real` at 60% only |
| Levels | 60 → 40 → 20% of 8,600 = 5,160 / 3,440 / 1,720 req/s (task 01 / 03), heaviest first |
| Repetitions | 2, interleaved: baseline → dd → dt (→ dd-real at 60%) per level and repetition |
| Warmup / measure | 900 s / 900 s, 60 s latency windows; analysis on the most stable 5-min period per level (task 03 rule) |
| Runs / duration | 3 × 3 × 2 + 2 = **20 runs, ≈ 10.2 h** (+ 1 h re-test) |
| Metrics | app CPU per request, RSS + metaspace, latency p50 / p99, startup; `dd-real`: + Datadog Agent CPU / RSS; `dt`: + traces processed / kept per minute (Dynatrace counters) |

**Validity per run**: 0 failed requests, dropped iterations < 0.5%, clock skew ≈ 0; `dd`: spans per request ≈ 6.40
(every span at the collector); `dt`: Dynatrace `traces.processed` = requests sent.

**Before the start** (wsl-bench-env procedure B): only `Ubuntu-24.04` running, NAT, High performance, `vmmemWSL`
affinity (UAC), keep-alive; **host VPN off for the whole campaign** (`dt` runs need the tenant).

Progress: `watch -n 30 bash /mnt/d/Puzzle/jfr/JFR/results/08-datadog/scripts/progress-java.sh`.
