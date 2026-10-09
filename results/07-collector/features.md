# OpenTelemetry Collector: contract-transformation features (task 07, step 1)

*2026-10-08. Sources: `opentelemetry-collector` @7b42553 and `opentelemetry-collector-contrib` @9b4bf85 (both 2026-10-08,
release line **v0.162.0 / v1.1.0**, the same collector version as tasks 01–06), `semantic-conventions` @2026-10-07
(v1.44.0). Read from the component READMEs, `metadata.yaml` (stability) and code.*

**Scope.** The question is which "contract" changes the collector can make to spans on their way to storage: attribute
names, values, types, span names, kind / status, and the structure around them (resource, scope, events, links). The
transformation rules used later in the measurements may be artificial; the semantic-convention (semconv) history below is
used only as an illustration of realistic changes.

## 1. Where transformations happen

The core collector (`opentelemetry-collector`) only contains the pipeline machinery and two processors (`batch`,
`memory_limiter`); it **has no transformation processor**. All transformation components are in **contrib**, and the
`otelcol-contrib` release binary contains all of them except `lookup` (which needs a custom build with the collector
builder, `ocb`).

```plantuml
@startuml
left to right direction
skinparam componentStyle rectangle
component "Instrumented service\n(Java agent / native / eBPF)" as app
node "OpenTelemetry Collector (otelcol-contrib)" {
  component "receiver\notlp" as rcv
  component "processors, in order\nschema → transform / attributes / resource / span\n→ filter / redaction → batch" as proc
  component "connector\nrouting (optional)" as con
  component "exporter\notlp / nop" as exp
}
database "trace storage" as st
app --> rcv : OTLP
rcv --> proc : pdata (in memory)
proc --> con
con --> exp
exp --> st
@enduml
```

Every processor walks the whole batch (resource → scope → span → events / links) and changes the in-memory OTLP data
(`pdata`) in place. A pipeline that fans out to several exporters or a `routing` connector with `action: copy` duplicates
the data first.

## 2. Components that can change the contract

| Component | Stability (traces) | In `otelcol-contrib` | What it does | Rule language |
|---|---|---|---|---|
| **transform** | beta | yes | Any change to resource, scope, span, span event, link: set / delete / rename keys, values, types, span name, kind, status, IDs | OTTL statements with `where` conditions |
| **attributes** | beta | yes (also core distro) | insert / update / upsert / delete / hash (SHA-256 in v0.162; the README still says SHA-1) / extract (regex to new keys) / convert (type) on span attributes; include / exclude matching by service, span name, kind, attribute, library | YAML actions |
| **resource** | beta | yes (also core distro) | The same actions on resource attributes | YAML actions |
| **span** | alpha | yes (also core distro) | Span name from attributes (`from_attributes`), attributes from span name (regex `to_attributes`), status | YAML |
| **schema** | alpha | yes | Translates telemetry to a target semconv version using the published schema files (renames only, see §4) | Schema URL list |
| **filter** | alpha | yes | Drops spans / span events by OTTL condition | OTTL conditions |
| **redaction** | beta | yes | Allow-list of keys, masks values by regex (PII) | YAML |
| **groupbyattrs** | beta | yes | Moves span attributes up to the resource (regroups spans) | YAML keys |
| **lookup** | alpha | **no** (custom build) | Enriches from an external table (YAML file, DNS) keyed by an OTTL expression | YAML + OTTL |
| **genai_normalizer** | alpha | yes | Built-in and user-defined rename + value-mapping tables for GenAI spans, with type coercion | YAML tables |
| **span_pruning** | alpha | yes | Aggregates similar leaf spans of a trace into one summary span (volume, not contract) | YAML + OTTL |
| **routing** connector | alpha/beta | yes | Sends spans to different pipelines by OTTL condition (e.g. one rule set per source or version) | OTTL conditions |

**OTTL** (OpenTelemetry Transformation Language, `pkg/ottl`) is the common rule language of transform, filter, routing
and lookup. A statement is an *editor* (`set`, `delete_key`, `keep_keys`, `replace_pattern`, `replace_all_patterns`,
`merge_maps`, `limit`, `truncate_all`, …) with arguments built from *paths* (`span.attributes["k"]`, `span.name`,
`resource.attributes`, `instrumentation_scope.name`, `span.kind`, `span.status.code`, …), literals and ~110 *converters*
(`Concat`, `Split`, `Substring`, `ConvertCase`, `ToSnakeCase`, `Int`, `Double`, `String`, `ExtractPatterns`,
`ExtractGrokPatterns`, `URL`, `UserAgent`, `ParseJSON`, `ParseKeyValue`, `SHA256`, `IsMatch`, `Format`, …), and an
optional `where` condition. The processor infers the context (resource / scope / span / spanevent) from the paths, so a
statement that only touches the resource runs once per resource, not once per span. Lambdas and list functions
(`Filter`, `MapEach`, `MapKeys`, `Reduce`, …) are experimental and behind feature gates.

## 3. What is possible: transformation types

| # | Transformation type | Example (old contract → new contract) | How (preferred component) | Notes |
|---|---|---|---|---|
| T1 | **Rename an attribute** | `db.statement` → `db.query.text` | transform: `set(new, old)` + `delete_key(old)`; attributes: `upsert from_attribute` + `delete`; schema (if the change is in the schema file) | No native "rename" action in attributes: two actions. `migration` in schema keeps both keys. **The OTTL rename needs `where old != nil`**: in v0.162 `set(new, old)` with a missing `old` writes an empty `new` (found in the correctness check) |
| T2 | **Rename many keys by pattern** | `rpc.grpc.*` → `rpc.*` | transform: `replace_all_patterns(span.attributes, "key", regex, repl)` | One regex over all keys of every span |
| T3 | **Delete / keep-list** | drop `db.user`, `db.connection_string` | transform `delete_key`, `delete_matching_keys`, `keep_keys`; attributes `delete` (key or regex); redaction allow-list | |
| T4 | **Add a constant / default** | `deployment.environment.name = "prod"` if missing | transform `set(...) where ... == nil`; attributes `insert` / `default_value` | |
| T5 | **Value mapping (enum translation)** | `db.system` `"postgres"` → `"postgresql"`; `http.method` `"PATCHX"` → `"_OTHER"` | transform: one `set` per value with `where`; genai_normalizer `value_mappings`; lookup (table) | Cost grows with the number of mapped values (one condition each) |
| T6 | **Type conversion** | `http.status_code` string → int | transform `Int()`, `Double()`, `String()`; attributes `convert` | |
| T7 | **Split one attribute into several** | `http.url` → `url.scheme`, `server.address`, `url.path`, `url.query`; `db.connection_string` → `server.address` / `server.port` | transform `URL()`, `ExtractPatterns()` + `merge_maps`; attributes `extract` (named regex groups) | Regex work per span |
| T8 | **Merge several into one** | `code.namespace` + `code.function` → `code.function.name` (fully qualified) | transform `Concat([a, b], ".")` | A semantic change the schema file cannot express (it renames `code.function` only) |
| T9 | **Derived value** | `db.query.summary` = `db.operation.name` + " " + `db.collection.name` | transform `Concat`, `Format`, `ConvertCase` | Only from data that is present on the span |
| T10 | **Span name rewrite** | `"SELECT petclinic.owners"` → `"SELECT owners"`; `GET /owners/7` → `GET /owners/{ownerId}` | transform `set(span.name, ...)`, `replace_pattern(span.name, ...)`, `set_semconv_span_name("1.43.0")`; span processor `from_attributes` / `to_attributes` | `set_semconv_span_name` knows HTTP, RPC, messaging, DB rules of semconv 1.37–1.43 |
| T11 | **Kind / status change** | status ERROR when `http.response.status_code >= 500` | transform `set(span.status.code, STATUS_CODE_ERROR) where ...`; span processor `status` | |
| T12 | **Move between levels** | span attribute → resource (`groupbyattrs`); resource → span (`set(span.attributes[k], resource.attributes[k])`) | groupbyattrs, transform | Writing the resource from span values is "last span wins" (shared resource) |
| T13 | **Conditional rules per source / version** | apply the 1.24 → 1.41 DB rules only to scope `io.opentelemetry.jdbc` or `schema_url` 1.24 | `where instrumentation_scope.name == ...`, advanced-config group `conditions`, attributes `include.libraries`, routing connector | Conditions are evaluated for every span even when the rule does not apply |
| T14 | **Version upgrade / downgrade from published schema files** | everything renamed between 1.24 and 1.41 | schema processor, `targets: [https://opentelemetry.io/schemas/1.41.0]` | See §4 |
| T15 | **Value sanitising / masking** | SQL literals → `?`, IDs in paths → `{id}`, PII | transform `replace_pattern` / `replace_all_matches`; redaction; attributes `hash` | Regex only, no SQL parser |
| T16 | **Span events / links** | exception event attributes, event renames | transform in `spanevent` context (can also read and write its span) | |
| T17 | **Drop telemetry** | drop health-check spans | filter | Not a contract change, listed for completeness |

## 4. The schema processor: automatic, but renames only

- It reads the `schema_url` of each scope (or resource) and translates to the configured target using the official
  schema file. Spans without a `schema_url` are skipped (counted as skipped).
- **The schema file format only has renames**: `rename_attributes` (all signals or per signal), `rename_metrics`, span /
  event name renames. In the 1.41 file there are 73 attribute-rename blocks and 21 metric-rename blocks and nothing else.
  Splits, merges, value changes, type changes, derived values and deletions of removed attributes are not expressible.
  Example: 1.30 renames `code.function` → `code.function.name`, but the new attribute must be fully qualified
  (namespace + function); the schema rename produces a wrong value.
- Translation files are fetched over HTTP(S) at run time (cached in memory, optionally in a storage extension). The
  benchmark VM has no internet in NAT mode, so the files must be pre-fetched into a `file_storage` cache or served
  locally.
- Alpha stability; the newer v2 registry format supports single-hop translation only.

## 5. What is not possible

| Limitation | Why | Consequence |
|---|---|---|
| **Cross-span rules** (copy `http.route` from the server span to its children, set a child's attribute from its parent) | Every processor sees one span at a time. `groupbytrace` only buffers traces; OTTL has no access to other spans | Contract changes that need trace context stay at the source |
| **Restructuring traces**: creating spans, splitting one span into two, merging spans (e.g. an old instrumentation emitting one span where the new one emits two) | OTTL edits fields of existing spans; deleting a span (filter) orphans its children. `span_pruning` merges only similar leaf spans | |
| **Creating information that was never recorded** (`db.namespace`'s schema part, `server.address` without a connection string, `error.type` when the error was not recorded) | The collector only sees what the instrumentation exported | |
| **Correct SQL-derived values** (`db.query.summary`, sanitised `db.query.text`) | No SQL parser in OTTL; regex approximations only | Approximate results for complex queries |
| **Per-span resource changes** | Resource and scope are shared by all spans of a batch entry; writes from span values are "last span wins" (`flatten_data` exists for logs only) | Use groupbyattrs to regroup instead |
| **Schema-based semantic changes** | See §4 | Use transform rules |
| **Changing the propagation / sampling contract of the source** (header formats, `tracestate` semantics at the source) | The collector receives finished spans | |

## 6. What drives the cost (input for the measurement criteria, step 4)

From the documentation and the code, the CPU / RAM cost of a rule set should depend on:

1. **Spans per second** through the collector and **attributes per span** (every processor walks every span, and
   pattern rules every key).
2. **Number of statements / actions**: each is evaluated for every span in its context. Statements in the `resource`
   context run once per resource, not per span.
3. **Kind of function**: plain `set` / `delete_key` (map lookups) vs regex (`replace_pattern`, `replace_all_patterns`,
   `IsMatch`, `ExtractPatterns`, attributes `extract`), parsing (`URL`, `ParseJSON`, `UserAgent`), hashing (`SHA256`),
   string building (`Concat`, `Format`).
4. **Conditions**: rules whose `where` is false still cost their condition per span; group-level `conditions` let a group
   be skipped with one test.
5. **Selectivity**: the share of spans a rule actually changes (e.g. only JDBC spans).
6. **Processor layout**: one transform processor with N statements vs N processors; transform vs attributes vs schema for
   the same change.
7. **Added data**: rules that add keys (e.g. schema `migration` keeping both names) make spans larger for every later
   step (batch, exporter serialisation, network).
8. **Schema processor**: lookups per scope and rename tables; one-off fetch / cache.

The transform processor is part of the contrib load tests (10,000 spans/s, 6 statements); public results are on the
[benchmarks page](https://open-telemetry.github.io/opentelemetry-collector-contrib/benchmarks/loadtests).

## 7. Illustration on the task-03 Java service

The Java agent 2.31.1 (task 03 traces, [`raw/traces/agent`](../03-java-native/raw/traces/agent)) already mixes two
contract versions in one trace: Tomcat spans are tagged `schemas/1.41.0` (stable HTTP names), while the JDBC, Hibernate
and Spring Data spans are tagged `schemas/1.24.0` and use the old database names. Examples of what each type from §3 would
do to these spans:

| Present on the span (1.24) | 1.41 contract | Type |
|---|---|---|
| `db.statement` | `db.query.text` | T1 (also in the schema file) |
| `db.name`, `db.operation`, `db.sql.table`, `db.system` | `db.namespace`, `db.operation.name`, `db.collection.name`, `db.system.name` | T1 / T14 |
| `db.user`, `db.connection_string` | removed | T3 |
| `db.connection_string` (`postgresql://host:port`) | `server.address`, `server.port` | T7 |
| `code.namespace` + `code.function` | `code.function.name` (fully qualified) | T8 (not possible with the schema file) |
| `db.operation.name` + `db.collection.name` | `db.query.summary`, span name `{db.query.summary}` | T9, T10 |

Real semconv differences are not required for the measurements (user, 2026-10-08): step 2 may use artificial rules, as
long as they cover the transformation types above.
