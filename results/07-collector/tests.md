# Task 07 — tests: what is measured and how

*2026-10-08. Environment: [setup.md](setup.md). Collector features: [features.md](features.md).*

## 1. Questions

1. How much CPU, memory and throughput does a simple **attribute rename** cost in the collector (1 / 2 / 5 renames),
   and does the cost depend on the **workload** (span rate, span width, batch size)?
2. Does the **implementation** matter: transform processor (OTTL) vs attributes processor; guarded vs unguarded rename;
   rename of a key that only some spans have?
3. (Set 2) How do the number of rules, the function type, selectivity, context, processor layout, schema processor and
   routing change the cost?

## 2. Measurement criteria

| Criterion | Definition | Source |
|---|---|---|
| **CPU per span** | collector cgroup CPU time / accepted spans over the measured period, µs | `cpu.stat` usage, `otelcol_receiver_accepted_spans` |
| **Extra CPU per span** | CPU per span of a configuration − base, same workload point, same repetition | |
| **Collector cores** | collector CPU / s at a fixed rate (2 vCPUs available) | |
| **Maximum throughput** | accepted spans / s when the generator sends as fast as the collector answers (collector CPU-bound at ~2 cores) | |
| **Throughput loss** | 1 − max throughput / base max throughput | |
| **Memory** | collector VmRSS and cgroup anon memory, mean and max over the measured period | sampler |
| **Delivery** | refused spans = 0, HTTP errors = 0, late batches = 0 at fixed rates (otherwise the rate was not held) | collector, generator |
| Request latency | generator's OTLP request latency p50 / p99 (secondary) | generator |

Correctness is a precondition: every configuration passed the correctness check ([setup.md §5](setup.md#5-correctness-check))
on both span shapes used below ([`verify-scope-attrs.txt`](raw/verify/verify-scope-attrs.txt),
[`verify-wide.txt`](raw/verify/verify-wide.txt)): 52 / 52 OK each.

## 3. Set 1: renames on different workloads (~6.9 h)

### 3.1 Configurations

Spans carry `otel.scope.name`, `otel.scope.version`, `otel.library.name`, `otel.library.version` (= their
instrumentation scope; as spans converted from Zipkin / Jaeger carry them; generator option `-scope-attrs`). The
renames move them to new names; every renamed key is present on every span unless stated otherwise.

| Config | Processor | Rules |
|---|---|---|
| `base` | – | no rules (receiver → batch → nop) |
| `rn1` | transform | `otel.scope.name` → `scope.name` |
| `rn2` | transform | + `otel.scope.version` → `scope.version` |
| `rn5` | transform | + `otel.library.name` → `library.name`, `otel.library.version` → `library.version`, `thread.name` → `thread.label` |
| `rn1_attr`, `rn2_attr`, `rn5_attr` | attributes | the same renames as `upsert from_attribute` + `delete` |
| `rn1_noguard` | transform | `rn1` without the `where old != nil` guard |
| `rn1_partial` | transform | `db.statement` → `db.query.text`: only JDBC spans (38%) have the key |

A transform rename is two statements: `set(span.attributes["new"], span.attributes["old"]) where span.attributes["old"] != nil`
and `delete_key(span.attributes, "old") where …` ([configs](configs)). The guard is needed for correctness: without it,
spans that lack the key get an empty `new` attribute (found by the correctness check; `rn1_noguard` measures what the
guard costs when the key is always present).

### 3.2 Workloads

| Workload | Spans | Attributes per span | Spans per request | Rates (spans/s) |
|---|---|---|---|---|
| `mix` | PetClinic agent mix + 4 `otel.*` keys | 6–19 (10.8 on average) | 512 (agent default) | 30,000 · 100,000 · 300,000 · max |
| `wide` | `mix` + 40 extra string attributes | 46–59 (51.3) | 512 | 30,000 · 100,000 · max |
| `small` | `mix` | 6–19 (10.8) | 64 (many small exports) | 30,000 · 100,000 · max |

30,000 spans/s ≈ one PetClinic at 60% of its capacity; 100,000 and 300,000 ≈ a collector shared by 3 / 10 such
services. Measured upper limits on 2 vCPUs: `mix` base ~1.43M spans/s, `wide` ~200k (rn5), `small` higher per-span cost
(6.7 µs for rn5 at 100k vs 1.85 µs for base `mix`), so `wide` and `small` are not run at 300,000.

### 3.3 Runs

- Fixed rate: **30 s warmup + 120 s measured**; max: **20 s + 60 s**. Run-length check
  ([`raw/stability`](raw/stability)): 6-minute runs at 300k spans/s and 3-minute max runs of `base` and the full
  migration show CPU per span within ±1–2% of its mean from the first 30-s bucket on, and memory without a trend.
- 9 configurations × 10 workload points × **2 repetitions = 180 runs ≈ 6.9 h**
  ([`scripts/set1.sh`](scripts/set1.sh), progress in `raw/set1/matrix.log`).
- Order: per repetition, per workload point, all 9 configurations back to back (base included), order shuffled per point,
  reversed in repetition 2: each configuration is compared with a base measured minutes apart, drift cancels between the
  repetitions.
- Analysis: per run, the measured period only (warmup cut); extra CPU per span = config − base of the same point and
  repetition; the two repetitions are averaged and their difference is reported as the noise band. The analysis-period
  rule of tasks 01–06 (best 5-min period of 15-min runs) is not needed here: the collector reaches steady state in < 30 s.

Status: **done** 2026-10-08 23:25 – 10-09 06:00, 180 / 180 runs OK; results: [results.md](results.md).

## 4. Set 2 (next, ~12 h): rule types and processors

The other configurations prepared and verified ([setup.md §3](setup.md#3-rule-configurations)), on workload `mix` at
100,000 and 300,000 spans/s and max, 2 repetitions (≈ 10 h): number of rules (`n_rename` / `n_regex` 1–100), function
types (`fn_*`), selectivity (`sel_*`), resource context (`ctx_resource`), semconv renames by transform / attributes /
schema processor (`cmp_*`), attributes-processor twins (`attr_*`), full migration and its layouts (`mig_*`), routing
(`route_*`). The exact set will be confirmed after set 1.
