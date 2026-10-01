# Results: OpenTelemetry Java agent overhead on Spring PetClinic

> **Status: DRAFT.** The final campaign (15 min warmup + 15 min measure per run) has not run yet.
> Sections marked *pending* are filled in from the debug run #2 and then the final run.
> Environment: [setup.md](setup.md). Method: [tests.md](tests.md).

## 1. Summary

*Pending the final campaign.* The table will hold the agent's overhead versus the baseline at each load level:

| Metric | 20% load (1,720 req/s) | 40% load (3,440 req/s) | 60% load (5,160 req/s) |
|---|---|---|---|
| CPU increase (per request) | – | – | – |
| RAM increase (RSS) | – | – | – |
| Latency increase p50 / p99 | – | – | – |
| Startup time increase | – | – | – |

## 2. Load levels

Baseline maximum (extracted jar, NAT networking): **~8,600 req/s** on 4 vCPUs (0.39–0.43 ms CPU per request; effective capacity ~3.4 cores). Test levels are **1,720 / 3,440 / 5,160 req/s** (20 / 40 / 60 %). At 75% the agent + JFR variant saturates, so that level would measure queueing instead of overhead. Details are in [tests.md §5](tests.md#5-load-levels-calibration).

## 3. CPU

*Pending.* App CPU cores at each fixed request rate, and CPU ms per request.

![CPU](raw/final/charts/02-cpu.png)

## 4. Memory

*Pending.* RSS, anonymous memory and metaspace.

![Memory](raw/final/charts/03-memory.png)

## 5. Latency

*Pending.* p50 / p90 / p99 / p99.9 at each load level. The load is open-model, so these latencies include queueing delay.

![Latency](raw/final/charts/01-latency.png)

## 6. Startup

*Pending.* Time to first request, CPU used during startup, and classes loaded.

![Startup](raw/final/charts/04-startup.png)

## 7. Cost of JFR

*Pending.* The `jfr` and `agent+jfr` variants, with `settings=default`.

## 8. Validity

For every run the following is checked: 0 failed requests, 0 dropped iterations, spans received for agent runs, k6 and collector CPU far below their allocation.

## 9. Findings from debug run #1 (fat jar, JFR `profile`)

This run is **not used for the overhead figures**: it ran the fat-jar layout with only 1-minute warmup. It is kept because it found an important effect. Details are in [tests.md §8](tests.md#8-debug-findings), and the raw data in [`raw/debug-fatjar-profile/`](raw/debug-fatjar-profile/).

- **Fat-jar lock.** Running PetClinic as `java -jar` (the executable fat jar) sends every page link through a global lock in Spring Boot's nested-jar loader (`UrlJarFiles$Cache`). It capped throughput at about 2,500 req/s with 3.3 of 4 vCPUs used. Removing it (extracted layout) more than doubled throughput at the same load.
- **JFR `profile` + lock contention = collapse.** With JFR `settings=profile` at 1,875 req/s, throughput fell by half and p50 latency rose to about 2 s. The cause is JFR recording 1.4 million lock-wait events while each lock was held.
- **Agent effects that were already clear, and consistent across load levels:**

| Agent effect | 625 req/s | 1,250 req/s | 1,875 req/s |
|---|---|---|---|
| Metaspace | +23.7 MB | +23.9 MB | +23.8 MB |
| Classes loaded at ready | +4,547 | +4,557 | +4,557 |
| Time to first request | +2.0 s (+43%) | +1.6 s (+37%) | +3.9 s (+97%) |
| CPU during startup | +6.2 s (+49%) | +4.9 s (+42%) | +9.3 s (+81%) |
| RSS during load | +62 MB | +98 MB | +86 MB |
| CPU per request | −1.6% (noise) | +10.3% | +7.8% |
| Spans received by the collector | 461,385 | 911,952 | 1,336,393 |
