# Task 07 — results: cost of attribute renames in the collector (set 1)

*2026-10-09. Set 1 of [tests.md](tests.md#3-set-1-renames-on-different-workloads-69-h): 9 configurations × 10
workload points × 2 repetitions = **180 runs, 2026-10-08 23:25 – 10-09 06:00, all OK** (no refused spans, no HTTP
errors, every fixed rate held). Environment: [setup.md](setup.md); collector features: [features.md](features.md).
Raw data and tables: [`raw/set1`](raw/set1) ([`analysis.txt`](raw/set1/analysis.txt), [`summary.json`](raw/set1/summary.json),
[`runs.csv`](raw/set1/runs.csv)).*

## 1. Summary

The collector (otelcol-contrib 0.162.0, 2 vCPUs) receives replayed PetClinic agent spans and renames attributes such
as `otel.scope.name` → `scope.name`. Cost = collector CPU per span of the configuration − the same without rules,
measured minutes apart; the two repetitions agree within ±0.02 µs on `mix` and ±0.1 µs on `wide`.

| | 1 rename | 2 renames | 5 renames |
|---|---|---|---|
| **transform processor** (OTTL `set` + `delete_key`, guarded) | **+0.40 µs/span** (+14–21%) | +0.69 µs | +1.41–1.55 µs |
| **attributes processor** (`upsert from_attribute` + `delete`) | **+0.15–0.21 µs/span** (+5–10%) | +0.20–0.27 µs | +0.36–0.44 µs |
| Maximum throughput, transform (`mix`, base 989k spans/s) | −18% | −26% | −43% |
| Maximum throughput, attributes | −10% | −12% | −18% |
| Memory | no change | no change | no change |

Workload `mix` (≈11 attributes per span, 512 spans per request), all four rates. Main points:

1. **A rename is cheap in absolute terms**: one transform rename costs 0.4 µs per span, which is +0.012 cores at
   30,000 spans/s (one PetClinic at 60% load) and +0.12 cores at 300,000 spans/s.
2. **Relative to a collector that does nothing else, it is not small**: one rename adds 14–21% CPU per span and
   costs 18% of the maximum throughput; 5 renames 49–77% and 43%.
3. **The attributes processor does the same rename 2–4× cheaper** than the transform processor: 0.05 vs 0.27 µs per
   additional rename; the difference (≈ 0.22 µs) is the OTTL interpreter running two statements ([§2](#2-how-the-two-processors-execute-a-rename)).
4. **The cost per rename grows with the number of attributes on the span** (≈51 attributes: transform 0.44 µs,
   attributes 0.22 µs per rename) because attribute lookups walk a list ([§2](#2-how-the-two-processors-execute-a-rename)); it does not depend on the span rate or
   on the batch size.
5. Memory does not change; the request latency grows by the processing time of the batch (≈ spans per request × cost
   per span).

![Extra CPU per span](images/01-rename-extra-cpu.png)

## 2. How the two processors execute a rename

Code read in collector-contrib v0.162.0: transform processor
([`internal/common/traces.go`](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/transformprocessor/internal/common/traces.go),
OTTL [`parser.go`](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/pkg/ottl/parser.go),
[`func_set.go`](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/pkg/ottl/ottlfuncs/func_set.go),
[`func_delete_key.go`](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/pkg/ottl/ottlfuncs/func_delete_key.go),
[`ctxutil/map.go`](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/pkg/ottl/contexts/internal/ctxutil/map.go));
attributes processor ([`attributes_trace.go`](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/attributesprocessor/attributes_trace.go),
[`attraction.go`](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/internal/coreinternal/attraction/attraction.go));
pdata [`pcommon/map.go`](https://github.com/open-telemetry/opentelemetry-collector/blob/main/pdata/pcommon/map.go).

### 2.1 The common ground: a batch walk and a list of attributes

Both processors are called once per OTLP request (here 512 or 64 spans), before the batch processor, and walk the same
nested loops: resource → scope → span. The span's attributes are **not a hash map**: pdata stores them as a list of
key/value pairs, and every lookup (`Get`), insert (`PutEmpty`) or delete (`Remove`) walks the list from the start,
comparing keys. A lookup of a key that exists stops at its position; a lookup of a key that does **not** exist (e.g. the
new name before the rename) walks the whole list. In the replayed spans the renamed keys sit at positions 6–11; the
lists are 6–19 entries long on `mix` (10.8 on average) and 46–59 on `wide` (51.3).

### 2.2 transform processor: an interpreter runs two statements per span

PlantUML source below (also in [`images/07-transform-rename-flow.puml`](images/07-transform-rename-flow.puml)), rendered image after it.

```plantuml
@startuml
title transform processor: one OTLP request, rename otel.scope.name -> scope.name
start
:request (512 spans);
repeat :next resource / scope / span;
  :take a TransformContext from a pool
  (pointers to resource, scope, span);
  :group condition (none configured) -> true;
  partition "statement 1: set(new, old) where old != nil" {
    :where: path getter -> Get("otel.scope.name")
    **walk to the key** -> value as Go `any` -> compare with nil;
    if (key present?) then (yes)
      :value getter: Get("otel.scope.name")
      **walk to the key** -> value as `any`;
      :setter: Get("scope.name") **full walk (miss)**
      -> PutEmpty (append) -> SetStr(value);
    else (no)
    endif
  }
  partition "statement 2: delete_key(attributes, old) where old != nil" {
    :where: Get("otel.scope.name") **walk to the key** -> compare;
    if (key present?) then (yes)
      :map getter (no walk), key literal;
      :Remove("otel.scope.name") **walk to the key**,
      last entry moved into the gap;
      :setter: CopyTo(same map) -> returns at once;
    else (no)
    endif
  }
  :return the TransformContext to the pool;
repeat while (more spans?)
:pass the request to the batch processor;
stop
@enduml
```

![transform processor flow](images/07-transform-rename-flow.png)

Per span and rename: **5 list walks** (4 to the key, 1 full miss) and **2 statements × (condition + function)**, each
going through the OTTL getter / setter closures: resolving the path, converting the pdata value to a Go `any`, a generic
comparison, type switches when setting. All of it is general-purpose code that works for any path, any function and any
value type; this generality is what costs.

### 2.3 attributes processor: a fixed list of compiled actions

PlantUML source below (also in [`images/08-attributes-rename-flow.puml`](images/08-attributes-rename-flow.puml)), rendered image after it.

```plantuml
@startuml
title attributes processor: one OTLP request, the same rename as 2 actions
start
:request (512 spans);
repeat :next resource / scope / span;
  :include / exclude configured? (no -> nothing to evaluate);
  partition "action 1: key scope.name, upsert, from_attribute otel.scope.name" {
    :Get("otel.scope.name") **walk to the key**;
    if (found?) then (yes)
      :Get("scope.name") **full walk (miss)**;
      :PutEmpty("scope.name") (append),
      CopyTo (string shared, not copied);
    else (no)
    endif
  }
  partition "action 2: key otel.scope.name, delete" {
    :Remove("otel.scope.name") **walk to the key**;
  }
repeat while (more spans?)
:pass the request to the batch processor;
stop
@enduml
```

![attributes processor flow](images/08-attributes-rename-flow.png)

Per span and rename: **3 list walks** (2 to the key, 1 full miss) and a `switch` on the action type. No context object,
no interpreter, no value conversion: the actions are a slice of structs built at start-up.

### 2.4 Side by side

| Per span, one rename | transform (guarded) | attributes | Notes |
|---|---|---|---|
| Per-span set-up | TransformContext from a pool + group condition | none | part of the fixed cost |
| Walks to the old key | 4 (2 conditions, read, delete) | 2 (read, delete) | cheap: the key is near the start |
| Full walks (miss) | 1 (find / insert the new key) | 1 (the same) | cost ∝ attributes per span |
| Interpreted steps | 2 statements: 2 conditions + `set` + `delete_key` via closures, values as Go `any` | 0 | **the main difference** |
| Old key missing | 2 conditions (2 full walks), nothing else | 1 full walk | correct in both (guarded) |
| Old key missing, **no guard** | `set` writes an **empty** new key | – | the correctness trap of §5 |

### 2.5 What the measurements say about each part

![Cost model](images/05-rename-cost-model.png)

Linear fits over 1 / 2 / 5 renames, averaged over the rates of each workload ([`cost-model.json`](raw/set1/cost-model.json)):

| µs per span | fixed part (processor present) | per rename: attributes | per rename: transform | transform − attributes |
|---|---|---|---|---|
| mix (10.8 attributes) | T 0.15 / A 0.13 | 0.05 | 0.27 | **0.22** |
| wide (51.3 attributes) | T 0.18 / A 0.15 | 0.21 | 0.43 | **0.22** |
| small (64 spans/request) | T 0.23 / A 0.12 | 0.07 | 0.31 | **0.24** |

Three things follow, each matching the code above:

1. **The interpreter costs ≈ 0.22 µs per rename (≈ 0.11 µs per OTTL statement), whatever the span looks like.** The
   difference between the processors is the same on 11 and on 51 attributes, so it is not list work but the statement
   machinery. It is ~4× the attributes processor's whole rename on `mix`.
2. **The list work is the same in both processors and grows with the span's width**: the attributes processor's cost
   per rename rises from 0.05 to 0.21 µs (+0.16 µs) for 40 more attributes, the transform's from 0.27 to 0.43 µs
   (+0.16 µs): exactly one more full walk over 40 entries in both (the miss lookup of the new key; the walks to the old
   key stop early), ≈ 4 ns per entry compared.
3. **The fixed part is ≈ 0.12–0.15 µs in both** (walking the spans once more and touching each span's memory, plus the
   processor's own span counting); the transform adds the pooled TransformContext per span, which shows most on small
   batches (0.23 vs 0.12 µs).

The same model explains the two variants:

- **No guard** (`rn1_noguard`): removes the two conditions (2 walks to the key + 2 comparisons) → measured −0.03 to
  −0.10 µs, ≈ 0.02–0.05 µs per condition. The conditions are the smaller part of a statement; the `set` /
  `delete_key` getters and setters are the larger part.
- **Key on 38% of the spans** (`rn1_partial`): 38% of the spans pay a full rename (≈ 0.40 µs), 62% pay two conditions
  that miss (2 full walks, ≈ 0.05 µs) → expected ≈ 0.18 µs, measured 0.16–0.21 µs.

### 2.6 Practical consequences

- For **renames only**, the attributes processor gives the same result for 2–4× less CPU, and has no empty-key trap.
- In the transform processor **each statement costs ≈ 0.1 µs per span it runs on**, plus its list work. Group
  conditions (advanced config) let a whole group be skipped with one test per span; this and the other statement types
  are measured in set 2.
- **Wide spans make every rule more expensive** (each rename does at least one full walk of the attribute list);
  dropping unneeded attributes first (e.g. `delete` / `keep_keys`) makes later rules cheaper.
- The cost is per span, not per request: the batch size changes the base cost, not the rename cost.

## 3. Cost per rename across all points

Linear fit of the extra CPU per span over 1 / 2 / 5 renames, per rate (µs):

| Workload @ rate | transform: fixed + per rename | attributes: fixed + per rename |
|---|---|---|
| mix @ 30k / 100k / 300k / max | 0.10–0.17 + **0.25–0.28** | 0.10–0.15 + **0.05–0.06** |
| wide @ 30k / 100k / max | 0.08–0.32 + **0.40–0.46** | 0.09–0.23 + **0.19–0.23** |
| small @ 30k / 100k / max | 0.17–0.31 + **0.27–0.34** | 0.10–0.16 + **0.07–0.08** |

## 4. transform vs attributes processor

The same renames, verified to give identical output ([setup.md §5](setup.md#5-correctness-check)):

| `mix` | 1 rename | 2 renames | 5 renames |
|---|---|---|---|
| transform, extra µs/span | 0.38–0.43 | 0.66–0.71 | 1.41–1.55 |
| attributes, extra µs/span | 0.15–0.21 | 0.20–0.27 | 0.36–0.44 |
| ratio | 2.0–2.7× | 2.6–3.4× | 3.4–4.1× |

For pure renames (and the other things the attributes processor can do: insert / update / upsert / delete / hash /
extract / convert) the attributes processor is the cheaper tool; the gap widens with the number of renames. The
transform processor is needed for everything else (conditions on other fields, value mapping, concatenation, span
name, status; [features.md §3](features.md#3-what-is-possible-transformation-types)); its cost per statement is
the subject of set 2.

## 5. Guard and partial hits

- **`where old != nil` guard**: without it the transform rename costs 0.31–0.35 µs instead of 0.38–0.43 µs on `mix`
  (−0.03 to −0.10 µs, two map scans fewer). But the guard is required for correctness: without it every span that does
  **not** have the old key gets an empty new key (found by the correctness check; [features.md §3, T1](features.md#3-what-is-possible-transformation-types)). Here the key was present on every span, so the unguarded run
  produced correct output and only shows what the guard costs.
- **Key on 38% of the spans** (`db.statement` → `db.query.text`, JDBC spans only): 0.16–0.21 µs, about half of a rename
  that hits every span. Spans without the key cost the two `where` scans only. The cost of a rename rule therefore
  depends on how many spans actually carry the key.

## 6. Workloads

| Base (no rules) | µs/span at 30k | 100k | 300k | max | max throughput |
|---|---|---|---|---|---|
| mix (≈11 attributes, 512 spans/request) | 2.90 | 2.67 | 2.50 | 2.00 | 989k spans/s |
| wide (≈51 attributes) | 8.66 | 8.39 | – | 7.44 | 267k spans/s |
| small (64 spans/request) | 6.15 | 4.83 | – | 2.89 | 685k spans/s |

- **Rate**: the base CPU per span falls with the rate (fixed background work of the collector spread over more spans),
  but the extra cost of the renames per span is **the same at every rate** (mix: 0.38–0.43 µs for one transform rename
  from 30k to max). The extra cores therefore grow linearly with the span rate ([chart 3](#chart-3)).
- **Span width**: 4.7× more attributes make the base ~3× more expensive per span (receiving and decoding) and a rename
  ~1.5–2× more expensive (longer scans). In percent the renames matter less on wide spans (1 rename +7–9%, 5 renames
  +26–32%) because the base cost grows more.
- **Batch size**: 64 instead of 512 spans per request makes the base 1.4–2× more expensive per span (per-request work),
  while the rename cost per span stays as with 512 (0.48–0.54 µs for one transform rename): renames are per span, not
  per request.
- The 4 `otel.*` attributes added for set 1 already cost ~0.6 µs per span in the base (receiving): max throughput
  989k spans/s vs 1.43M spans/s without them (run-length check, [`raw/stability`](raw/stability)).

<a id="chart-3"></a>![Collector cores vs span rate](images/03-rename-cores.png)

The same as an overhead: collector CPU increase over the base at the same rate, in % (at a fixed rate this is both the
extra cores and the extra CPU per span). The percentage grows slightly with the rate on `mix` and `small` because the
base gets cheaper per span at higher rates while the rename cost stays the same; on `wide` the base dominates and the
percentages are lower.

![Collector CPU increase vs span rate](images/06-rename-cpu-increase.png)

## 7. Throughput

![Maximum throughput](images/02-rename-throughput.png)

At maximum throughput the collector uses its 2 vCPUs fully in every configuration (1.97–1.99 cores), so the throughput
loss mirrors the CPU per span: transform 1 / 2 / 5 renames −18 / −26 / −43% (`mix`), −7 / −12 / −24% (`wide`),
−14 / −22 / −38% (`small`); attributes processor −10 / −12 / −18% (`mix`). Spans were neither refused nor dropped:
the generator was slowed down by the collector's answers (OTLP back-pressure).

## 8. Memory and latency

- **Memory**: collector RSS 217–234 MB on `mix` at fixed rates, 261–265 MB at max, ~260–300 MB on `wide`, ~410 MB on
  `wide` at max (1 MB requests in flight); the renames change it by −11 … +8 MB, within the run-to-run variation.
  Renames do not allocate per span beyond the new key, and the batch processor's memory depends on the volume of
  spans, not on the rules.
- **Request latency** (generator's OTLP export round trip, p99 of 1-s values): grows with the CPU work per request,
  e.g. `mix` @ 30k: 1.78 ms → 2.00 ms (1 transform rename) → 2.65 ms (5); @ 300k: 3.1 → 4.0 → 5.4 ms. The rules
  run synchronously in the request path before the batch processor, so a 512-span request waits ≈ 512 × the extra CPU
  per span. For the instrumented application this is invisible (its exporter sends in the background).

![Memory](images/04-rename-memory.png)

## 9. Notes and limits

- The collector ran alone on 2 dedicated vCPUs with the `nop` exporter: the numbers are the collector's own processing
  cost; exporting to a real backend (serialisation, network) adds the same amount to every configuration.
- Spans are real PetClinic agent spans replayed at a fixed rate; real traffic is burstier, which matters for latency
  and memory, not for CPU per span.
- One collector version (0.162.0), one CPU type, 2 vCPUs. GOMAXPROCS = 2.
- Correctness findings on the way (all configurations verified before measuring): see [status.md research
  R8–R10](../../plan/07-collector/status.md): unguarded OTTL rename creates empty keys; `set_semconv_span_name` drops
  the table on old JDBC spans; the attributes processor's `hash` is SHA-256 (README says SHA-1).

## 10. Next: set 2

Prepared and verified, after review ([tests.md §4](tests.md#4-set-2-next-12-h-rule-types-and-processors)): number of
rules 1–100, function types (regex, hash, concat, extract, value map, type conversion, span name), selectivity,
resource context, schema processor vs transform vs attributes for semconv renames, full contract migration, processor
layout, routing.
