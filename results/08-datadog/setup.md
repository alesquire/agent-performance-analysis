# Task 08 — setup (Java first)

*Datadog and Dynatrace agents next to the OTel agent, on the task 03 Java service and VM. Research behind the choices:
[features.md](features.md); test plan: [tests.md](tests.md).*

## 0. Architecture

![Java test environment](images/02-java-setup.png)

*Source: [`images/02-java-setup.puml`](images/02-java-setup.puml).*

Everything outside the agents is task 03's: the same VM (`Ubuntu-24.04`), the same unchanged PetClinic jar
(`/opt/perf/app03-base`), JVM options, vCPU layout, k6 mix and sampler
([03 setup.md](../03-java-native/setup.md)). Differences:

| | Task 03 | Task 08 |
|---|---|---|
| Collector | `otelcol` 0.162.0 (core), OTLP | **`otelcol-contrib` 0.162.0**, OTLP **+ `datadog` receiver :8126** → nop, in every variant |
| Network | NAT, no internet | NAT **with internet: host VPN off** (the VPN captured the WSL subnet; Dynatrace needs the tenant) |
| Variants | baseline, native, agent | baseline, otel-agent, **dd, dd-real, dt** |

## 1. Variants

| Variant | Injection | Traces | Settings |
|---|---|---|---|
| `baseline` | – | – | – |
| `otel-agent` | `-javaagent:opentelemetry-javaagent-2.31.1.jar` | OTLP/HTTP → collector | task 03 (`otel.*`, larger batch queue) |
| `dd` | `-javaagent:dd-java-agent-1.67.1.jar` | Datadog msgpack → collector `datadog` receiver | equalized (§2) |
| `dd-real` | same | → **real Datadog Agent 7.84.2** → fake intake | equalized (§2) |
| `dt` | `LD_PRELOAD=…/liboneagentproc.so` (OneAgent 1.347.53 app-only) | → Dynatrace tenant over HTTPS | as shipped (§3) |

All settings live in [`scripts/java.env`](scripts/java.env).

## 2. Datadog

**Tracer settings "equalized to OTel"** (user decision): every trace kept, extras OTel's agent does not have off.

| Setting | Why |
|---|---|
| `dd.trace.sample.rate=1`, **`dd.trace.rate.limit=1000000`** | keep every trace. With a sample rate set, the tracer's default limit is 100 traces/s: above it traces are marked "drop" and the real Datadog Agent forwarded only ~3% of them |
| `dd.trace.stats.computation.enabled=false` | no client-side stats (OTel computes none) |
| `dd.runtime-metrics.enabled=false`, `dd.jmxfetch.enabled=false` | no JVM metrics (OTel run with metrics off) |
| `dd.instrumentation.telemetry.enabled=false`, `dd.remote_config.enabled=false` | no telemetry / remote config traffic |
| `dd.profiling.enabled=false`, `dd.appsec.enabled=false`, `dd.iast.enabled=false`, `dd.data.streams.enabled=false`, `dd.crashtracking.enabled=false`, `dd.dynamic.instrumentation.enabled=false` | off (most are off by default; set explicitly) |
| **`dd.code.origin.for.spans.enabled=false`** | on by default: records source file / line / method of the controller on every entry span |
| `dd.service=petclinic`, no `dd.env` | same service name as OTel; OTel sets no environment |
| log injection: default (on) | OTel's agent injects trace ids into the log MDC too |

**Sinks.**

- **`dd`**: the collector's `datadog` receiver (alpha; `/v0.3`–`/v0.7` traces), which converts Datadog spans to OTLP
  and drops them in `nop`. Same collector and vCPUs as the OTel variant.
- **`dd-real`**: the real Datadog Agent ([`scripts/dd-agent.sh`](scripts/dd-agent.sh)), as in production:
  - its trace-agent on :8126 normalizes, obfuscates, samples and computes stats;
  - fake API key; all intake URLs go to a local fake intake ([`scripts/fake-intake.py`](scripts/fake-intake.py)), so
    no data leaves the VM;
  - agent units pinned to vCPUs 4–5 (the collector keeps only OTLP there);
  - process, logs, remote config and telemetry off.
- Installation: [`scripts/00-install-datadog.sh`](scripts/00-install-datadog.sh) (Maven Central jar, apt repo;
  the agent stays disabled outside `dd-real` runs).

## 3. Dynatrace

| Item | Setup |
|---|---|
| Tenant | SaaS trial (15 days). Credentials in `dynatrace/dt.env` (git-ignored, never printed): API token (installer download, settings) and platform token (span / metric queries) |
| Agent | **App-only (PaaS) code modules** 1.347.53, downloaded through the API ([`scripts/dt-install.sh`](scripts/dt-install.sh) → `/opt/dynatrace/oneagent`). The full-stack host agent is not supported in WSL2. Tenant, token and endpoints come preconfigured in the download |
| Injection | `LD_PRELOAD=/opt/dynatrace/oneagent/agent/lib64/liboneagentproc.so` on the app unit only; the agent loads its Java module (JVMTI) into the JVM |
| Connectivity | direct HTTPS from the VM (NAT); host VPN must be off |
| Sampling | **as shipped** (user decision): Adaptive Traffic Management; every request instrumented, ≈ 6,000–8,000 traces / min kept in the campaign (3.5–7.7% at 20 / 40%) |
| Extras switched off | 9 tenant settings ([`scripts/dt-features.sh`](scripts/dt-features.sh) `off`): CPU sampling (2), allocation profiling, live debugger, JVM / extension metrics (2), software-component reporting (3) |
| Trace content | traces land in the tenant's classic trace store (not Grail): `fetch spans` is empty; counts come from OneAgent self-monitoring metrics (`traces.processed` / `traces.sampled`, [`scripts/dt-share.py`](scripts/dt-share.py)) |

## 4. Scripts

| Script | Purpose |
|---|---|
| [`java.env`](scripts/java.env) | variants and settings (sources task 03 `bench.env`) |
| [`run-one-java.sh`](scripts/run-one-java.sh) | one run (task 03 `run-one.sh` + task 08 variants, contrib collector, `dd-real` agent start / stop) |
| [`run-matrix-java.sh`](scripts/run-matrix-java.sh), [`campaign-java.sh`](scripts/campaign-java.sh) | matrix (with per-level extra variants) and campaign + analysis |
| [`gate-then-campaign-java.sh`](scripts/gate-then-campaign-java.sh), [`gate.py`](scripts/gate.py) | re-test of task 03 at 60%, then the campaign |
| [`stable-window-java.sh`](scripts/stable-window-java.sh), [`analyze-java.py`](scripts/analyze-java.py) | most stable 5-min period per level (task 03 rule) and comparison tables |
| [`progress-java.sh`](scripts/progress-java.sh), [`dt-progress.sh`](scripts/dt-progress.sh) | live progress; Dynatrace counters |
| [`traces/capture-java.sh`](scripts/traces/capture-java.sh), [`trees.py`](scripts/traces/trees.py), [`compare.py`](scripts/traces/compare.py), [`semantic.py`](scripts/traces/semantic.py) | trace capture, span trees, raw and by-meaning comparison |
| [`charts-java.py`](scripts/charts-java.py) | overview chart |

## 5. Versions

OpenJDK 25.0.4.1 · Spring PetClinic @500158f (Spring Boot 4.1) · OTel Java agent 2.31.1 · dd-java-agent 1.67.1 ·
Datadog Agent 7.84.2 · Dynatrace OneAgent 1.347.53 (app-only) · otelcol-contrib 0.162.0 · k6 v2.3.0.


## 6. Go

Environment of task 04 in the Go distro `Ubuntu-24.04-go` (service on 4 vCPUs, PostgreSQL 18 on 2, collector on 1, k6 on 7), same host tuning.
The service is the OTel demo's product-catalog (gRPC server, `database/sql` + `lib/pq`), branch `perf-baseline` of the local
`opentelemetry-demo` (no OTel, flagd or OpAMP).

| Variant | Binary | Built / injected by |
|---|---|---|
| `baseline` | `pc-baseline` (Go 1.27.1) | `go build` |
| `agent` | `pc-agent` | `otelc go build` (OpenTelemetry compile-time instrumentation, task 04) |
| `dd` | `pc-dd` | **Orchestrion v1.13.1**: `orchestrion pin` (adds `orchestrion.tool.go`, dd-trace-go v2.11.1), then `orchestrion go build`; the same source as `baseline` |
| `baseline126` | `pc-baseline-126` (Go 1.26.3) | `GOTOOLCHAIN=go1.26.3 go build`: baseline for Dynatrace |
| `dt` | `pc-baseline-126` | Dynatrace OneAgent 1.347.53 (app-only, PaaS code modules): `LD_PRELOAD=/opt/dynatrace/oneagent/agent/lib64/liboneagentproc.so` patches the Go binary at run time; the binary is unchanged |

- **Datadog sink:** otelcol-contrib 0.162.0 (`datadog` receiver on :8126 → `nop`), as in Java; no Datadog Agent. Settings equalized to
  OTel as in Java ([`scripts/go.env`](scripts/go.env) `DD_COMMON`): every trace kept (`DD_TRACE_SAMPLE_RATE=1`, rate limit raised),
  stats, runtime metrics, telemetry, profiling, AppSec, remote configuration and data streams off.
- **Dynatrace:** traces to the trial tenant, as shipped (adaptive traffic management). **Go versions:** OneAgent 1.347 injects Go 1.26.0 and
  1.26.3 only (1.27.1 and 1.26.9: "unsupported Go version, runtime metadata unavailable", restricted mode, no tracing), hence `baseline126`.
- **Isolation:** the Dynatrace library is loaded only into the `dt` process; no vendor process runs in the other variants.
- **Scripts** ([`scripts/`](scripts/)): `00-install-datadog-go.sh` (collector + Orchestrion), `02-build-dd-go.sh`, `02-build-go126.sh`,
  `02-build-go-prof.sh` (pprof builds for the explanation runs), `go.env`, `run-one-go.sh` / `run-matrix-go.sh` (task 04's harness with
  the contrib collector and the new variants), `batch-go.sh` (campaign), `explain-go.sh`, `stable-window-go.sh`, `analyze-go.py`,
  `overview-go.py`, `progress-go.sh`, `traces/capture-go.sh`, `go-smoke.sh`.
- **Versions:** Go 1.27.1 / 1.26.3, Orchestrion v1.13.1, dd-trace-go v2.11.1, otelcol-contrib 0.162.0, otelc v1.1.0, OneAgent 1.347.53.
