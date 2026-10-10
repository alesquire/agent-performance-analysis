# Task 07 — tests: what is measured and how

*2026-10-08. Environment: [setup.md](setup.md). Collector features: [features.md](features.md).*

## 1. Questions

1. How much CPU, memory and throughput does a simple **attribute rename** cost in the collector (1 / 2 / 5 renames),
   and does the cost depend on the **workload** (span rate, span width, batch size)?
2. Does the **implementation** matter: transform processor (OTTL) vs attributes processor; guarded vs unguarded rename;
   rename of a key that only some spans have?
3. (Set 2, §4) How do the number of rules, the function type, selectivity, context, processor layout, schema processor and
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

### 3.2.1 Attributes in detail: what the spans carry and what the rules touch

| | mix | small | wide |
|---|---|---|---|
| Spans | PetClinic agent spans | **the same as mix** | the same + 40 extra attributes |
| Spans per request | 512 | **64** | 512 |
| Attributes per span (mean) | 10.8 | 10.8 | **51.3** |

| Span type | Share | Attributes: mix → wide | Own attributes (untouched, except `db.statement` in rn1_partial) |
|---|---|---|---|
| Tomcat HTTP server | 16% | 18–19 → 58–59 | 12 HTTP / URL / network keys (`http.route`, `url.path`, …), `url.query` on 27% |
| JDBC query | 38% | 12–13 → 52–53 | `db.system`, `db.statement`, `db.user`, `db.connection_string`, `db.name`, `db.operation`, `db.sql.table` on 60% |
| Hibernate | 30% | 6 → 46 | none |
| Spring Data | 16% | 8 → 48 | `code.function`, `code.namespace` |

Every span also has `thread.id`, `thread.name` and the 4 generator-added `otel.*` keys; `wide` adds
`extra.attr00…39` (never touched). Resource attributes (19) are sent once per request.

| Config | Renamed | Spans |
|---|---|---|
| rn1 | `otel.scope.name` → `scope.name` | all |
| rn2 | + `otel.scope.version` → `scope.version` | all |
| rn5 | + `otel.library.name`, `otel.library.version`, `thread.name` → `library.name`, `library.version`, `thread.label` | all |
| rn1_partial | `db.statement` → `db.query.text` | JDBC only (38%) |

Renamed share (mix / wide):

| Span type | rn1 | rn2 | rn5 |
|---|---|---|---|
| Tomcat | 5% / 2% | 11% / 3% | 27% / 9% |
| JDBC | 8% / 2% | 16% / 4% | 40% / 10% |
| Hibernate | 17% / 2% | 33% / 4% | **83%** / 11% |
| Spring Data | 13% / 2% | 25% / 4% | 63% / 10% |
| **All spans** | **9% / 2%** | **19% / 4%** | **46% / 10%** |

Untouched attributes still cost CPU: each one is received and decoded, and the rename's lookups walk past it.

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

## 4. Set 2: rule types, processors, share of renamed attributes, batch size (~11.2 h)

### 4.1 Questions

Set 1 showed that a transform statement costs ≈ 0.1 µs per span plus its attribute-list work, independent of rate and
batch size ([results.md §2](results.md#2-how-the-two-processors-execute-a-rename)). Set 2 asks:

1. Does the cost stay linear up to 100 rules, and how much more does an expensive statement (regex) cost?
2. What does each **function type** cost compared with a plain `set`?
3. What do **conditions** cost when they skip most spans, and does one group-level condition save work?
4. Statements on the **resource** instead of every span?
5. The same semconv renames by **transform / attributes / schema** processor; the simple renames of set 1 by the
   **schema processor** (custom schema file).
6. A **full contract migration** (30 statements, every transformation type): one processor vs one processor per
   statement.
7. **Several sources with different rule sets**: one pipeline with conditions vs routing connector to separate
   pipelines.
8. **How do CPU, latency and throughput depend on the share of renamed attributes** (10–100%) at a fixed span width
   (20 and 50 attributes)? Set 1 could only show it mixed with the span width ([results.md §6.1](results.md#61-by-share-of-renamed-attributes-set-1-reinterpreted)).
9. **Does the number of spans per request matter**, for the base and for a rename? (64 / 128 / 256 / 512 / 1024)

### 4.2 Configurations

All verified before measuring: correct output on both span shapes ([`verify-scope-attrs.txt`](raw/verify/verify-scope-attrs.txt),
[`verify-wide.txt`](raw/verify/verify-wide.txt)). Statements are OTTL in the transform processor unless stated
otherwise; "every span" = the rule applies to (and changes) all spans. Exact rules: [`configs/`](configs),
generated by [`rules.py`](scripts/rules.py).

| Family | Config | Rules | Workloads |
|---|---|---|---|
| reference | `base` | no rules; run 3× per point (start, middle, end) | mix |
| number of rules | `n_rename_1 / 3 / 10 / 30 / 100` | N chained renames `thread.name` → `r.k001` → … (2N statements), every span | mix |
| | `n_regex_1 / 3 / 10 / 30 / 100` | N × `replace_pattern(thread.name, "exec" ↔ "EXEC")`, every span | mix |
| function type (10 statements each) | `fn_set` | `set(c.const, "value-i")` | mix |
| | `fn_valuemap` | value map: `set(thread.name, "pool-i") where thread.name == "http-nio-8080-exec-i"` (≤ 1 hit per span) | mix |
| | `fn_convert` | `thread.id` int ↔ string (`String()` / `Int()`) | mix |
| | `fn_keyregex` | `replace_all_patterns(attributes, "key", "^thread\.", "thr.")` and back: a regex over every key | mix |
| | `fn_concat` | `set(c.concat, Concat([thread.name, String(thread.id)], "/"))` | mix |
| | `fn_extract` | `merge_maps(attributes, ExtractPatterns(thread.name, regex with 2 named groups), "upsert")` | mix |
| | `fn_sha256` | `set(c.hash, SHA256(thread.name))` | mix |
| | `fn_sha256_inplace` | `set(thread.name, SHA256(thread.name))` (twin of `attr_hash`) | mix |
| | `fn_semconvname` | `set_semconv_span_name("1.43.0")` | mix |
| | `fn_spanname` | `replace_pattern(span.name, "SELECT" ↔ "Select")` | mix |
| attributes processor twins | `attr_rename_10`, `attr_set`, `attr_convert`, `attr_extract`, `attr_hash` | the same as `n_rename_10`, `fn_set`, `fn_convert`, `fn_extract`, `fn_sha256_inplace` as attributes actions | mix |
| selectivity (10 × `set` constant) | `sel_0`, `sel_tomcat`, `sel_jdbc`, `sel_100` | each statement `where` a condition true for 0 / 16 / 38 / 100% of the spans | mix |
| | `sel_jdbc_group` | the 10 statements in one group with one group condition (38%) | mix |
| context | `ctx_resource` | 10 × `set(resource.attributes[...])`: once per resource instead of per span | mix |
| semconv renames 1.24 → 1.41 (6 keys on JDBC / Spring Data spans) | `cmp_transform`, `cmp_transform_scoped` | transform, without / with a scope condition | mix |
| | `cmp_attributes` | attributes processor | mix |
| | `cmp_schema`, `cmp_schema_migration` | schema processor, official schema file; with `migration` (keeps old and new keys) | mix |
| set-1 renames by schema processor | `rn1_schema`, `rn2_schema`, `rn5_schema` | spans sent at schema 1.41.0; custom schema file adds versions 1.42–1.46 that rename the set-1 keys; target 1.42 / 1.43 / 1.46 = 1 / 2 / 5 renames | mix |
| share of renamed attributes (user, 10-09) | `pct20_2 / 5 / 10 / 15 / 20` | spans with exactly 20 attributes `a.k00…a.k19` (`-uniform-attrs 20`): the first k renamed `a.kXX` → `b.kXX` = 10 / 25 / 50 / 75 / 100%, transform | u20 |
| | `pct20_*_attr` | the same, attributes processor | u20 |
| | `pct50_5 / 13 / 25 / 38 / 50`, `pct50_*_attr` | 50 attributes, 10 / 26 / 50 / 76 / 100% renamed, transform / attributes processor | u50 |
| batch size (user, 10-09) | `base`, `rn1` | mix spans at 64 / 128 / 256 / 1024 spans per request (512 = the mix block) | b64 … b1024 |
| full migration | `mig_one` | 30 statements, all transformation types (rename, merge, split, value map, derived value, span name, masking, type, status, key regex, resource) | mix |
| | `mig_per_statement` | the same, one transform processor per statement (30 processors) | mix |
| routing (4 sources, `service.name` rotated per request) | `route_none` | no rules (reference for the routing configs) | mix |
| | `route_one` | one pipeline, the migration for all sources | mix |
| | `route_groups` | one transform, 4 groups (migration + a source tag each) with a `service.name` group condition | mix |
| | `route_connector` | routing connector → 4 pipelines, each with its own transform | mix |

### 4.3 Points, runs, order

- Set 1 showed that the extra CPU per span of a rule does not depend on the rate or the batch size, so set 2 uses
  **one fixed rate (100,000 spans/s) and max**. Workloads: `mix` (45 configurations) and the uniform spans `u20` /
  `u50` (10 configurations each, base on the same uniform spans). The `wide` block planned first was replaced by the
  share test (user, 10-09): the uniform spans with 20 and 50 attributes also show the span-width effect.
- Fixed rate: 30 s warmup + 120 s measured; max: 20 s + 60 s (as set 1).
- **328 runs ≈ 11.2 h**: per point and repetition 45 + 3 base runs (`mix`), 10 + 3 (`u20`, `u50`), 1 + 1
  (`b64`…`b1024`); 164 fixed-rate runs (≈ 158 s) + 164 max runs (≈ 88 s); ~0.8 h of the 12 h left as reserve.
- Order: per repetition and point, all configurations back to back, shuffled (fixed seed), reversed in repetition 2;
  the base runs first, in the middle and last of each block (~1 h at 100k), so the drift within a block is measured
  ([`set2.sh`](scripts/set2.sh); progress: `watch -n 5 bash progress.sh`).
- Share test: CPU increase (%), request latency p50 / p99 at 100k and max throughput change against the renamed
  share, per span width and processor.
- Analysis as set 1: per run the measured period; extra CPU per span = config − mean of the block's 3 bases (routing
  configs: − `route_none`), averaged over the 2 repetitions; max throughput change vs base. Additionally: cost per
  statement (slope over 1–100 rules), cost per function type relative to `fn_set`.

Status: **done** 2026-10-09 09:28–20:28, 328 / 328 runs OK; results: [results.md §10](results.md#10-set-2-rule-types-processors-renamed-share-batch-size).

### 4.4 Not in set 2

`small` batches, `wide` spans and the 30k / 300k rates (set 1: no effect on the rule cost; width covered by `u20` / `u50`); exporting to a real backend; the
`lookup` processor (not in otelcol-contrib); logs and metrics.
