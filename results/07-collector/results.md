# Task 07 — results: cost of contract transformation in the collector (sets 1 and 2)

*2026-10-09. Set 1 of [tests.md](tests.md#3-set-1-renames-on-different-workloads-69-h): 9 configurations × 10
workload points × 2 repetitions = **180 runs, 2026-10-08 23:25 – 10-09 06:00, all OK** (no refused spans, no HTTP
errors, every fixed rate held). Environment: [setup.md](setup.md); collector features: [features.md](features.md).
Raw data and tables: [`raw/set1`](raw/set1) ([`analysis.txt`](raw/set1/analysis.txt), [`summary.json`](raw/set1/summary.json),
[`runs.csv`](raw/set1/runs.csv)). Set 2 (rule types, processors, renamed share, batch size): 328 runs, 2026-10-09,
all OK, [§10](#10-set-2-rule-types-processors-renamed-share-batch-size).*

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

**Set 2 in brief** ([§10](#10-set-2-rule-types-processors-renamed-share-batch-size)):

6. **Every rule costs on every span, linearly**: 0.25 µs per rename, 0.30 µs per regex, up to 100 rules (−93% throughput).
7. **Cost follows the operation**: `set` 0.06 µs … regex over all keys 0.88 µs per statement; attributes processor
   1.5–4.5× cheaper for what it can do.
8. **The schema processor is the most expensive way to rename**: 4× transform with a small custom schema, **29× (24 µs
   per span, −93% throughput) with the official semconv file 1.24 → 1.41**, because it rebuilds every span's
   attribute list once per schema change block.
9. **Renamed share**: CPU and latency grow linearly with the share; 20 attributes all renamed = +198% CPU (transform)
   / +88% (attributes).
10. **Spans per request**: each request costs ≈ 160 µs (100k spans/s) in the base; renames are per span and do not care.

![Extra CPU per span](images/01-rename-extra-cpu.png)

## 2. How the two processors execute a rename

**The attributes processor executes a rename as two direct, pre-built operations on the span's attribute list; the
transform processor interprets two OTTL statements per span: the same list work plus ≈ 0.22 µs of interpreter
overhead per rename, hence 2–4× the cost.**

A span's attributes are a list, not a hash map: every lookup walks it from the start; looking up a key that is not
there (the new name) walks the whole list.

| Per span, one rename | transform (`set` + `delete_key`, guarded) | attributes (`upsert` + `delete`) |
|---|---|---|
| Steps | 2 OTTL statements, each = condition + function, run by the interpreter | 2 fixed actions |
| List walks | 5 (4 to the old key, 1 full) | 3 (2 to the old key, 1 full) |
| Per-span set-up | context object from a pool | none |
| Cost per rename (mix / wide) | 0.27 / 0.43 µs | 0.05 / 0.21 µs |

| transform processor | attributes processor |
|---|---|
| ![transform flow](images/07-transform-rename-flow.png) | ![attributes flow](images/08-attributes-rename-flow.png) |

PlantUML sources: [`07-transform-rename-flow.puml`](images/07-transform-rename-flow.puml),
[`08-attributes-rename-flow.puml`](images/08-attributes-rename-flow.puml). Code: collector-contrib v0.162.0
`processor/transformprocessor`, `pkg/ottl`, `internal/coreinternal/attraction`, pdata `pcommon/map.go`.

![Cost model](images/05-rename-cost-model.png)

- **Interpreter: ≈ 0.22 µs per rename** (≈ 0.11 µs per statement), the same on 11 and 51 attributes.
- **List work: the same in both processors**, +0.16 µs per rename on wide spans (one full walk over 40 more entries).
- **Fixed part: ≈ 0.12–0.15 µs per span** for having a processor at all; transform more on small batches (0.23 µs).
- The model predicts the variants: no guard −0.03…−0.10 µs (two conditions fewer); key on 38% of spans ≈ 0.18 µs
  (measured 0.16–0.21).
- **Practical:** for pure renames use the attributes processor (same result, 2–4× cheaper, no empty-key trap).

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

Which attributes each span type carries and which ones the rules rename: [tests.md §3.2.1](tests.md#321-attributes-in-detail-what-the-spans-carry-and-what-the-rules-touch).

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

### 6.1 By share of renamed attributes (set 1 reinterpreted)

Set 1 renamed 1 / 2 / 5 keys per span: **9 / 19 / 46%** of the attributes on `mix` and `small` (10.8 per span),
**2 / 4 / 10%** on `wide` (51.3). Same data, x = share of renamed attributes ([`share.json`](raw/set1/share.json)):

![Overhead vs share of renamed attributes](images/09-rename-share.png)

| renamed share (keys) | CPU increase @100k: transform / attributes | latency p99 increase @100k: T / A | max throughput: T / A |
|---|---|---|---|
| mix 9% (1) | +14% / +7% | +0.26 / +0.14 ms | −18% / −10% |
| mix 19% (2) | +25% / +8% | +0.43 / +0.16 ms | −26% / −12% |
| mix 46% (5) | +56% / +14% | +1.06 / +0.34 ms | −44% / −18% |
| wide 2% (1) | +7% / +4% | +0.52 / +0.31 ms | −7% / −4% |
| wide 4% (2) | +11% / +6% | +0.73 / +0.46 ms | −12% / −6% |
| wide 10% (5) | +26% / +13% | +2.01 / +1.08 ms | −24% / −14% |
| small 9 / 19 / 46% | +11 / +18 / +39% (T); +5 / +7 / +11% (A) | +0.08 / +0.12 / +0.30 ms (T) | −14 / −22 / −38% (T) |

- **Within one span shape the overhead grows linearly with the share** (CPU and throughput loss; latency the same way).
- **The share alone does not predict it**: at ≈ 10%, `mix` (1 key) costs +14% CPU, `wide` (5 keys) +26%. What
  drives the cost is the **number of renamed keys** (each costs ≈ 0.27 µs in transform, ≈ 0.05 µs + list length in
  attributes; chart below) and the span width (wide spans make each rename and the base more expensive).
- **Latency** is the request's processing time: the extra CPU per span × spans per request (512; 64 on `small`, hence
  the small latency increase there).
- A clean curve over 0–100% at a fixed span width is part of set 2 (spans with exactly 20 and 50 attributes, 10–100%
  renamed, [tests.md §4](tests.md#4-set-2-rule-types-and-processors)).

![Extra CPU vs number of renamed keys](images/10-rename-keys.png)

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

## 10. Set 2: rule types, processors, renamed share, batch size

*328 runs, 2026-10-09 09:28–20:28, all OK; base drift within a block ≤ 1.5%; repetitions agree within ±0.01–0.2 µs.
Workload `mix` unless stated; CPU at 100k spans/s, throughput at max. Configurations: [tests.md §4](tests.md#4-set-2-rule-types-processors-share-of-renamed-attributes-batch-size-112-h);
tables: [`raw/set2/analysis.txt`](raw/set2/analysis.txt). Runs that could not hold 100k (collector saturated at 2 vCPUs)
are marked "sat."; their CPU per span is valid, their latency is queueing.*

### 10.1 In brief

| Question | Answer |
|---|---|
| Cost per rule | **Linear** up to 100 rules: 0.25 µs per rename, 0.30 µs per regex; 10 rules −58…−62% throughput, 100 rules −93% |
| Cheapest / dearest statement | `set` / value map **0.06 µs**; rename 0.27; regex 0.33; Concat / SHA256 0.4; ExtractPatterns 0.75; regex over all keys **0.88 µs** |
| attributes vs transform | attributes processor **1.5–4.5× cheaper** for every operation it has |
| Schema processor | **4× transform for the same renames; 29× (24 µs per span) with the official semconv file** |
| Conditions | each condition ≈ 0.03 µs; **one group condition instead of 10 saves 30%**; resource statements ≈ free |
| Renamed share (uniform spans) | **linear in the share**: 20 attributes, 100% renamed = +198% CPU (transform) / +88% (attributes) |
| Batch size | base = 2.46 + **160 µs per request** / spans per request (100k); rename cost per span unchanged from 128 spans up |
| Migration (30 statements) / routing | 4.9 µs, −70% throughput; 1 or 30 processors the same; routing connector +0.2 µs and **+50–100 MB** |

### 10.2 Number of rules

![Number of rules](images/11-n-rules.png)

| Rules | 1 | 3 | 10 | 30 | 100 |
|---|---|---|---|---|---|
| renames, extra µs/span | 0.36 | 0.89 | 2.66 | 7.24 | 24.6 (sat.) |
| regex, extra µs/span | 0.36 | 1.03 | 3.25 | 8.85 | 30.0 (sat.) |
| max throughput, renames / regex | −18 / −17% | −32 / −34% | −58 / −62% | −80 / −83% | −93 / −94% |

- **Linear: 0.23 µs fixed + 0.25 µs per rename, 0.30 µs per regex** (fit at max). No caching, no shortcut: every rule
  runs on every span.

### 10.3 Function types (10 statements each, µs per statement)

![Function types](images/12-fn-types.png)

| Operation | transform | attributes |
|---|---|---|
| set constant / value map / `set_semconv_span_name` | 0.06 / 0.06 / 0.07 | 0.04 (set) |
| convert int ↔ string | 0.15 | 0.04 |
| rename (set + delete, guarded) | 0.27 | 0.06 |
| span name regex / value regex (`replace_pattern`) | 0.18 / 0.33 | – |
| Concat / SHA256 | 0.40 / 0.41–0.44 | 0.20 (hash) |
| ExtractPatterns (regex, 2 groups) | 0.75 | 0.36 |
| regex over all keys (`replace_all_patterns`) | 0.88 | – |

- **Cost follows the work, not the statement count**: assigning a value is ~0.06 µs; regex, hashing and string
  building are 5–15× that.
- **The attributes processor is 1.5–4.5× cheaper** for the same operation.

### 10.4 Selectivity and context

![Selectivity](images/13-selectivity.png)

- **A false condition still costs ≈ 0.03 µs** (10 statements on 0% of spans: +0.46 µs).
- Cost rises linearly with the share of spans that match (0% → 100%: 0.46 → 1.72 µs).
- **One group condition instead of a condition on each of 10 statements: 0.70 vs 0.99 µs** (38% of spans match).
- **Resource statements are almost free** (+0.01 µs): they run once per request, not per span.
- Adding a scope condition to rules whose keys exist only on those scopes makes them **more** expensive (semconv
  renames: 0.83 → 1.38 µs): the `where` with two alternatives costs more than the skipped work.

### 10.5 Processors for the same renames

![Processors](images/14-processors.png)

| Same renames | transform | attributes | schema processor |
|---|---|---|---|
| 1 / 2 / 5 renames (set-1 keys, custom schema file) | 0.38 / 0.66 / 1.50 µs | 0.18 / 0.22 / 0.37 µs | 1.47 / 2.80 / 6.81 µs |
| 6 semconv renames 1.24 → 1.41 (official file) | 0.83 µs, −30% throughput | 0.26 µs, −13% | **24.2 µs, −93%** (migration: 29.0 µs, −94%) |

- **Why the schema processor is expensive**: for every rename block between the span's version and the target it
  rebuilds the span's whole attribute list (new list + lookup map, copy every attribute, copy back), whether the
  block matches or not ([code](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/schemaprocessor/internal/migrate/attributes.go)).
  ≈ 1.3 µs per block per span; 1.24 → 1.41 = **28 blocks** on 84% of the spans.
- Its cost depends on **how many schema versions the data crosses**, not on how many attributes need renaming.

### 10.6 Share of renamed attributes (uniform spans)

![Renamed share](images/15-renamed-share.png)

| Renamed share | 10% | 25% | 50% | 75% | 100% |
|---|---|---|---|---|---|
| 20 attributes: CPU, transform / attributes | +21 / +8% | +48 / +19% | +98 / +40% | +146 / +64% | +198 / +88% |
| 20 attributes: p99 latency, T / A | +0.6 / +0.2 ms | +1.3 / +0.4 | +3.0 / +1.1 | +4.5 / +2.0 | +6.2 / +2.9 |
| 20 attributes: max throughput, T / A | −19 / −10% | −36 / −20% | −54 / −33% | −65 / −43% | −72 / −51% |
| 50 attributes: CPU, T / A | +32 / +18% | +83 / +45% | +170 (sat.) / +92% | +288 (sat.) / +146% | +406 (sat.) / +206% (sat.) |
| 50 attributes: max throughput, T / A | −28 / −18% | −50 / −36% | −68 / −53% | −78 / −65% | −83 / −71% |

- **CPU and latency grow linearly with the share**; throughput falls accordingly.
- Per rename: **0.40 µs (transform) / 0.17 µs (attributes) on 20 attributes, 0.55–0.67 / 0.30–0.35 µs on 50**;
  wider spans make each rename dearer (longer list walks).
- The receiving cost per attribute is confirmed: base 4.11 → 7.97 µs for 20 → 50 attributes = **0.13 µs per
  attribute** (set 1: 0.14).

### 10.7 Spans per request

![Batch size](images/16-batch-size.png)

| Spans per request | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|
| base µs/span, 100k / max | 4.82 / 2.88 | 4.01 / 2.47 | 3.14 / 2.14 | 2.67 / 2.01 | 2.51 / 2.02 |
| 1 rename, extra µs/span, 100k / max | 0.56 / 0.45 | 0.45 / 0.38 | 0.37 / 0.40 | 0.38 / 0.43 | 0.38 / 0.41 |

- **Yes, spans per request matter for the base**: each request costs **≈ 160 µs at 100k spans/s, ≈ 62 µs at max**
  (fit: base = 2.46 + 160/B and 1.92 + 62/B µs), confirming the estimate of §6.
- **The rename does not care** from 128 spans per request up (0.37–0.45 µs); only at 64 it is slightly dearer.

### 10.8 Full migration and routing

![Migration and routing](images/17-mig-route.png)

- **Full migration (30 statements, all transformation types): 4.9 µs per span (+185% CPU), −70% throughput**;
  ≈ 0.16 µs per statement on average.
- **1 processor or 30 processors: the same** (4.93 / 4.96 µs): a processor costs nothing extra; the statements do.
- **4 sources with own rule sets**: routing connector +0.2 µs vs one pipeline, 4 condition groups +0.5 µs; but the
  connector's 4 pipelines (4 batch processors) take **+52 MB at 100k, +103 MB at max**.

### 10.9 Memory

Within ±10 MB of the base, except: routing connector (+50–100 MB), saturated runs (+30–55 MB, requests queued),
string-building rules at max (Concat, convert, migration: +20–30 MB).

