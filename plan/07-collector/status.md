# Status — 07-collector (collector-side contract transformation: features and HW cost)

Last updated: 2026-10-08

**State (2026-10-10): sets 1 and 2 measured and analysed (results.md §1–§10, charts 01–17). Waiting for user review.**

## Goal (from task.md)
Use the OpenTelemetry Collector to transform trace contracts (attribute names, semantics) between instrumentations /
semconv versions; find what is possible and what is not; measure how transformation rules influence HW (CPU, RAM,
throughput). Results folder: `results/07-collector/`.

## Plan
| Step | Item | Status |
|---|---|---|
| 1 | Research collector transformation features → `results/07-collector/features.md` | ✅ Done |
| 2 | Test cases / test data on top of the Java microservice: replay generator (`scripts/replay`), 43 rule configurations in 9 families (`scripts/rules.py` → `configs/`) | ✅ Done |
| 3 | Environment: Ubuntu-24.04 VM + otelcol-contrib 0.162.0; correctness check (`scripts/verify.sh`): 43/43 configurations produce exactly the reference output | ✅ Done |
| 4 | Measurement criteria and set 1 plan → tests.md; run-length check (30 s warmup + 120 s enough) | ✅ Done |
| 5 | Performance tests: set 1 (renames) and set 2 (rule types, processors, renamed share, batch size) measured + results.md | ✅ Done (review pending) |

## Decisions (user)
| Topic | Decision |
|---|---|
| Real vs artificial rules (10-08) | Real semconv differences are not important; artificial transformation rules are fine |
| Load source (10-08) | **Replay captured PetClinic agent spans** with a generator at fixed span rates (isolates the collector); one end-to-end PetClinic + k6 confirmation run |
| Components (10-08) | **transform (OTTL), attributes / resource / span, schema processor, routing connector per source** |
| Key test (10-08 23:00) | **Simple attribute rename** (e.g. `otel.scope.name` → `scope.name`): the generator adds `otel.scope.*` / `otel.library.*` to every span (as Zipkin / Jaeger-converted spans carry them), rules rename them |
| Test sets (10-08 23:05) | **Set 1 (9 h available): renames 1 / 2 / 5 on different workloads** (mix / wide / small batches, 30k–300k spans/s and max), transform vs attributes; **set 2 (12 h): function types and the rest**; tests.md before execution |
| Renamed share (10-09) | **Measure CPU, latency, throughput vs % of renamed attributes**: set 1 reinterpreted now (results.md §6.1, chart 09); dedicated test in set 2 replaces the `wide` block (uniform spans with 20 / 50 attributes, 10–100% renamed) |
| Metrics (10-08) | **Collector CPU per span + RAM at 2–3 fixed span rates + maximum throughput** per rule set |

## Research (step 1)
| # | Finding |
|---|---|
| R1 | Collector release line v0.162.0 (core v1.1.0) = version used in tasks 01–06. Core has no transformation processor; all are in contrib (`otelcol-contrib` binary has all except `lookup`) |
| R2 | Main tool: transform processor (OTTL, beta); also attributes / resource / span, schema (alpha, renames only), filter, redaction, groupbyattrs, routing connector |
| R3 | Schema files contain only renames (1.41 file: 73 attribute-rename and 21 metric-rename blocks); fetched over HTTP → needs a cache / local server in NAT mode |
| R4 | Not possible: cross-span rules, creating / splitting spans, information not exported, real SQL parsing, per-span resource changes |
| R5 | The Java agent 2.31.1 mixes contracts: Tomcat spans schema 1.41, JDBC / Hibernate / Spring Data spans schema 1.24 (old DB names) |
| R7 | Max throughput of the pass-through collector (receiver → batch → nop) on 2 vCPUs: ~1.45M spans/s (~1.4 µs CPU per span) |
| R8 | **`set(new, old)` writes an EMPTY attribute when `old` is missing** (v0.162; docs say no-op) → a naive OTTL rename adds junk keys to every span without the source; rules need `where old != nil` |
| R9 | **`set_semconv_span_name` on old-semconv JDBC spans drops the table**: `db.sql.table` is not in its compatibility map, so "SELECT db.visits" → "SELECT db" |
| R10 | attributes processor `hash` is SHA-256 in v0.162 (README says SHA-1); `lookup` processor is not in otelcol-contrib |
| R11 | Schema processor offline: schema family served locally (`http://127.0.0.1:8099/schemas/`), the generator rewrites the family (version kept); scopes without a schema URL use the resource's |
| R6 | Sources cloned to `D:\Puzzle\otel-src` (collector @7b42553, contrib @9b4bf85, semantic-conventions) |

## Log
| Time | Event |
|---|---|
| 10-10 | summary.md: task 07 section (user: essentials only + matrix attribute count × % renamed → CPU % and µs, transform / attributes, measured cells only) |
| 10-10 | Set 2 analysed: results.md §10 + charts 11–17. Linear cost per rule (0.25 µs rename, 0.30 regex); set 0.06 … key regex 0.88 µs/statement; schema processor 24 µs/span with official file (rebuilds attribute list per change block); renamed share linear; per-request cost 160 µs (100k) / 62 µs (max) confirmed; routing connector +50–100 MB |
| 10-09 20:28 | Set 2 finished, 328/328 OK |
| 10-09 11:35 | Set 2: first block (mix @100k, 46 runs) OK; analysis + plots2.py tested. Early: schema processor with the official file ≈ 24 µs/span (saturates at ~74k spans/s on 2 vCPUs), custom 1-rename schema 1.46 µs; n_rename/regex_100 also saturate at 100k; regex / hash / Concat ≈ 0.3–0.9 µs per statement |
| 10-09 09:28 | Set 2 started (user go). VM up since 10-08 22:36 (affinity still valid); wsl-keepalive had stopped → restarted via vm-verify --start |
| 10-09 10:20 | User: shorter docs (memory saved); results.md §2 cut to 33 lines; tests.md §3.2.1 = chat tables; batch-size sweep added to set 2 (base + rn1 at 64/128/256/1024 spans per request, 32 runs) → 328 runs ~11.2 h |
| 10-09 09:50 | User: % of renamed attributes. Set 1 reinterpreted (results.md §6.1, charts 09 / 10: share alone does not predict cost, number of keys does). Set 2: wide block → pct test (20 configs, replay -uniform-attrs, 22/22 verified); 296 runs ~10.1 h |
| 10-09 09:20 | Set 2 prepared (user: 12 h): tests.md §4, set2.sh (316 runs, ~10.8 h: mix 45 configs + wide 28, 100k + max, 2 reps, base 3× per block); new rn1/2/5_schema (custom schema versions, schemas.py, replay -schema-version); 54/54 verified ×2 shapes. One-sentence transform vs attributes answer added to results.md §2 (user) |
| 10-09 09:00 | User: more detailed explanation of transform vs attributes + CPU % overhead chart → results.md §2 (code walk-through, PlantUML flows 07/08, cost model chart 05: OTTL ≈ 0.22 µs per rename independent of span width, list work equal in both), chart 06 (CPU increase %) in §6; attribute counts corrected (10.8 / 51.3) |
| 10-09 06:30 | Set 1 analysed: results.md + charts 01–04. 1 rename: transform +0.40 µs/span (−18% max throughput), attributes +0.15–0.21 µs (−10%); per rename 0.28 vs 0.06 µs; memory unchanged. Waiting for review |
| 10-09 06:00 | Set 1 finished, 180/180 runs OK |
| 10-08 23:30 | Set 1 started (user go: set 1, then results for review, set 2 after review). Two false starts fixed (missing run folder; campaign unit pinned so taskset failed). progress.sh in the task-03 form (user) |
| 10-08 23:10 | tests.md written; set1.sh (180 runs, ~6.9 h) ready; all 52 configs verified on both span shapes; waiting for go |
| 10-08 23:05 | Run-length check: CPU per span ±1–2% from the first 30 s (base 1.85 µs/span at 300k, max 1.43M spans/s; migration 5.9 µs, max 340k) |
| 10-08 22:50 | Host affinity applied (UAC), vm-verify OK; run-length check started (base / mig_one, 300k spans/s and max) |
| 10-08 22:40 | Correctness check 43/43 OK after fixing the rules (R8, R9 found by the check) |
| 10-08 22:30 | Replay generator + otelcol-contrib 0.162.0 installed in Ubuntu-24.04; smoke: 1.45M spans/s max (R7) |
| 10-08 21:50 | Interview: replay generator, all four component groups, CPU/span + RAM + max throughput |
| 10-08 21:40 | Step 1 done: features.md written (components, transformation types T1–T17, limitations, cost drivers) |
| 10-08 21:35 | User: real contract changes are not important, rules may be artificial |
| 10-08 21:20 | Task started, plan.md → In Progress; collector, contrib, semconv sources cloned |
