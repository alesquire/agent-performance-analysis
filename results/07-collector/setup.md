# Task 07 — setup: collector-side contract transformation

*2026-10-08. What is measured: the CPU, memory and throughput of an OpenTelemetry Collector that transforms the
attributes of incoming spans by rules. Features of the collector: [features.md](features.md).*

## 1. Architecture

The collector is measured alone. Spans come from a generator that replays real PetClinic spans (captured from the Java
agent in task 03) at a fixed rate or as fast as the collector accepts them. Nothing is stored: the collector ends in a
`nop` exporter, as in tasks 01–06. Correctness is checked separately with a `file` exporter (§5).

```plantuml
@startuml
skinparam componentStyle rectangle
node "WSL2 VM Ubuntu-24.04 (16 vCPUs, 16 GB)" {
  component "replay generator\nvCPUs 4–11\n512-span OTLP/HTTP batches" as gen
  node "unit col07 (vCPUs 0–1)" {
    component "otlp receiver\n:4318" as rcv
    component "rule processors\n(transform / attributes / schema / routing)" as rules
    component "batch" as batch
    component "nop exporter\n(file exporter in the correctness check)" as nop
  }
  component "sampler 1 Hz\nvCPU 15" as smp
  component "schema file server\n:8099 (schema configs only)\nvCPU 15" as sch
}
file "captured agent traces\n(task 03, 7 pages)" as tpl
tpl --> gen
gen --> rcv : protobuf, 8 connections\n(16 when unpaced)
rcv --> rules
rules --> batch
batch --> nop
rules ..> sch : schema 1.41.0 (once)
smp ..> rcv : cgroup CPU / memory,\nVmRSS, :8888 counters
@enduml
```

| Item | Value |
|---|---|
| VM | `Ubuntu-24.04` (the Java distro of tasks 01 / 03), host tuning as before: High performance power plan, vmmemWSL affinity `0x55555555`, NAT network, timesyncd masked ([wsl-bench-env](../../.claude/skills/wsl-bench-env/SKILL.md)) |
| Collector | `otelcol-contrib` 0.162.0 release binary (`/opt/perf/otelcol-contrib`), the same version as the `otelcol` of tasks 01–06 but the contrib distribution (it has the transformation processors) |
| Placement | collector systemd unit `col07`, `AllowedCPUs=0-1` (2 vCPUs, Go uses `GOMAXPROCS` = 2 from the affinity); generator `taskset 4-11`; sampler and schema file server `taskset 15` |
| Pipeline | `otlp` (HTTP, :4318) → rule processors → `batch` (defaults) → `nop`; internal metrics on :8888 |

## 2. Test data: replayed PetClinic spans

[`scripts/replay`](scripts/replay/main.go) (Go, `pdata` v1.68.0):

- **Templates**: the 7 page traces captured from the Java agent 2.31.1 in task 03
  ([`traces.jsonl`](../03-java-native/raw/traces/agent/traces.jsonl)), weighted like the k6 mix of tasks 01 / 03: on
  average 6.15 spans per page request.
- **Batches** imitate the agent's batch span processor: 512 spans per OTLP request, one resource, spans grouped by
  instrumentation scope. Span mix in a batch: Hibernate 30%, JDBC 38%, Spring Data 16%, Tomcat 16%
  ([`span-mix.txt`](raw/verify/span-mix.txt)); ~200 KB per request.
- A pool of 64 batches is built once (fresh trace / span ids), so the generator's CPU goes to HTTP only.
- **Rate**: a pacer releases one batch every 512 / rate seconds to 8 connections; `-rate 0` sends as fast as the
  collector answers (16 connections) = maximum throughput.
- `-services N` rotates `service.name` (`petclinic-0…N-1`) per batch (routing tests); `-schema-family` replaces the
  schema family of the schema URLs (offline schema processor, §4).

Reference: one PetClinic at 60% of its capacity (5,160 req/s, tasks 01 / 03) produces ~32,000 spans/s.

## 3. Rule configurations

[`scripts/rules.py`](scripts/rules.py) generates every configuration ([`configs/`](configs)) and, for each, a Python
reference of what the rules must do. Rules may be artificial (user, 2026-10-08); they work on attributes the replayed
spans really have. 74 configurations in 11 families:

| Family | Configurations | What varies |
|---|---|---|
| `base` | 1 | no rules (receiver → batch → nop) |
| `rn` (set 1 + set 2) | 11 | renames of `otel.scope.*` / `otel.library.*` / `thread.name`: 1 / 2 / 5 by transform, attributes, schema processor (custom schema versions, §4); unguarded; partial |
| `n_rename` / `n_regex` | 5 + 5 | number of rules 1 / 3 / 10 / 30 / 100: chained renames (set + delete) or regex replacements, every rule applies to every span |
| `fn` | 12 | 10 rules of one function type: set constant, value map, type conversion, key regex, Concat, ExtractPatterns, SHA256 (new key / in place), set_semconv_span_name, span-name regex |
| `sel` | 5 | 10 rules with a condition true for 0 / 16 / 38 / 100% of the spans, and one group-level condition |
| `ctx` | 1 | 10 constant sets on the resource instead of the span |
| `cmp` | 5 | the same 6 semconv renames (1.24 → 1.41) by transform, transform with scope condition, attributes processor, schema processor, schema processor with migration |
| `attr` | 5 | attributes-processor twins of rename / set / convert / extract / hash |
| `pct` | 20 | share of renamed attributes: spans with exactly 20 / 50 attributes (`-uniform-attrs`), 10–100% renamed, transform / attributes |
| `mig` | 2 | an artificial full "contract migration" (30 statements, all transformation types of features.md §3): one processor vs one processor per statement |
| `route` | 4 | 4 sources: no rules / one rule set for all / 4 condition groups in one processor / routing connector to 4 pipelines |

## 4. Schema processor offline

The schema processor downloads the schema file of its target over HTTP; the VM has no internet in NAT mode. The official
1.41.0 file ([`schema-1.41.0.yaml`](scripts/schema-1.41.0.yaml)) is served locally under the family
`http://127.0.0.1:8099/schemas/`, and the generator rewrites the spans' schema URLs to that family (versions kept:
1.24.0 / 1.41.0). The translation is the official one; the file is fetched once per collector start.
[`schemas.py`](scripts/schemas.py) also writes custom versions 1.42.0 / 1.43.0 / 1.46.0 = the official history plus
artificial versions that rename the set-1 keys (`otel.scope.name` → `scope.name`, …); for these configs the generator
sets every schema URL to 1.41.0 (`-schema-version`), so only the custom renames apply.

## 5. Correctness check

[`scripts/verify.sh`](scripts/verify.sh): for every configuration, the collector runs with a `file` exporter, the
generator sends one batch per source once (`-once`), and [`verify.py`](scripts/verify.py) compares each output span
(by span id) with the reference: span name, status, attribute keys, values and types, resource attributes, and that
every span arrives exactly once. Result: **all configurations OK** on both span shapes of the measurements ([`raw/verify/verify.txt`](raw/verify/verify.txt)).

## 6. Per-run measurement

[`scripts/run-one.sh`](scripts/run-one.sh) `<config> <rate | max> <warmup s> <measured s>`, [`sampler.py`](scripts/sampler.py)
at 1 Hz: cgroup CPU (`cpu.stat` usage / user / system), `memory.current`, anon memory, VmRSS of the collector, the
collector's accepted / refused / sent span counters and Go heap. The generator logs sent spans, HTTP errors, request
latency p50 / p99 and late batches per second.
