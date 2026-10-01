# Results: OpenTelemetry .NET automatic instrumentation overhead on PetClinic (.NET 10)

> **Status (2026-10-01): no final results yet.** The environment is ready, the app is ported and the pipeline is validated (debug run #1). Calibration and pre-qualification are in progress ([tests.md §5, §8](tests.md#8-pre-qualification)).
> This document has the same structure as the [Java report](../01-java-agent/results.md); sections are filled in when the final campaign has run.

Setup: [setup.md](setup.md) · Test description: [tests.md](tests.md) · Status log: [`plan/02-dontet/status.md`](../../plan/02-dontet/status.md)

## 1. Summary

*Pending (final campaign).* Planned headline table: agent vs baseline at 20 / 40 / 60% of the baseline maximum. The rows are:
- CPU per request;
- RSS;
- GC committed;
- GC heap;
- latency p50 / p90 / p99 (absolute Δ and %);
- startup.

It will be followed by the overhead-vs-rate chart, as in the Java report.

**Early indication only (debug run #1, 500 req/s, 1 min warmup + 1 min measure, one run each).** Not a result:
- the warmup was far too short: the JIT was still compiling;
- the GC configuration is still under evaluation (tests.md §9 D3).

| Metric | baseline | agent | Δ |
|---|---|---|---|
| CPU per request, ms | 1.023 | 1.147 | +0.124 ms (+12.1%) |
| Latency p50 / p90 / p99, ms | 0.79 / 1.75 / 3.25 | 0.88 / 1.97 / 3.67 | +11% / +12% / +13% |
| RSS, MB | 154 | 212 | +58 MB |
| Startup to ready, s | 0.97 | 1.94 | +1.0 s (+99%) |
| Startup CPU, s | 0.91 | 1.92 | +1.0 s (+111%) |

## 2. What was measured

*Pending.*

## 3. CPU

*Pending.*

## 4. Memory

*Pending.* Rows:
- RSS, anonymous memory;
- GC committed, GC heap after the last collection;
- assemblies loaded, threads, thread-pool workers.

## 5. Latency

*Pending.*

## 6. Startup

*Pending.* Pooled over all runs per variant, as in the Java report.

## 7. Trace export

*Pending.* Spans per request and dropped spans at the highest level (pre-qualification P6).

## 8. Stability: CPU over time

*Pending.* Flatness table per run and timeline charts.

## 9. Side findings

*Pending.* Candidates:
- DATAS GC sizing per variant (tests.md §9 D3, pre-qualification P2);
- thread-pool behaviour (P3).

## 10. Limitations

Known in advance:
- **The Java and .NET apps differ:** HTML (Thymeleaf) vs JSON, and Hibernate/H2 vs EF Core/SQLite. Absolute numbers are not comparable across the two studies; only each agent's relative overhead on its own app is.
- **The agents differ:** a bytecode agent vs a CLR profiler plus `ActivitySource`, so span counts per request differ.

## 11. Practical recommendations

*Pending.*

## 12. Data and reproduction

- Environment: [setup.md](setup.md); rebuild with the [`wsl-bench-env`](../../.claude/skills/wsl-bench-env/SKILL.md) skill (`vm-bootstrap.sh dotnet`).
- App: [`scripts/01-build-app.sh`](scripts/01-build-app.sh) + [`scripts/petclinic-net10.patch`](scripts/petclinic-net10.patch).
- Raw data: `raw/<campaign>/` (written by [`scripts/campaign.sh`](scripts/campaign.sh)).
