# Task 09 — coverage of the 14 scenarios (Java and Go): what is measured and what is missing

*Numbering of [task.md](../../plan/09-metrics-capturing/task.md). Status as of now; **nothing is started**: the last section is a proposal for you to plan from.*

## 1. The matrix

M = measured, – = not applicable (task.md), **no** = not measured. "Campaign": J1 = Java 2026-10-14 (agent, Micrometer, traces; VMAgent paths), JP = Java 2026-10-15 (pure eBPF and VMAgent / Collector metrics, no traces), G = Go 2026-10-15 (traces + metrics, 20 / 30 / 40%, 3–4 repetitions).

| # | Metrics by → collected by | Traces by → collected by | Java | Java source | Go | Go source |
|---|---|---|---|---|---|---|
| 1 | none | none | M | J1, JP (20 / 40 / 60%) | M | G `base` |
| 2 | none | agent → Collector | M (40, 60%) | J1 `tr` (n=2) | M | G `a-t` |
| 3 | none | eBPF → Collector | – | | M | G `e-t` |
| 4 | agent → VMAgent | none | M | J1 `otelm`, JP `ag-vm` | **no** | |
| 5 | agent → Collector | none | M | JP `ag-oc` (n=1–2) | **no** | |
| 6 | eBPF → Collector | none | M | JP `eb-oc` (n=1–2) | **no** | (G `e-c` has traces too) |
| 7 | eBPF → VMAgent | none | M | JP `eb-vm` (n=1–2) | **no** | (G `e-v` has traces too) |
| 8 | agent → Collector | agent → Collector (one Collector) | **no** | | M | G `a-c` |
| 9 | agent → VMAgent | agent → Collector | M (40% only) | J1 `tr+otelm` (n=2) | M | G `a-v` |
| 10 | eBPF → Collector | agent → Collector | **no** | | M | G `h-c` |
| 11 | agent → VMAgent | eBPF → Collector | – | | **no** | |
| 12 | agent → Collector | eBPF → Collector | – | | **no** | |
| 13 | eBPF → VMAgent | eBPF → Collector | – | | M | G `e-v` |
| 14 | eBPF → Collector | eBPF → Collector | – | | M | G `e-c` |

**Count:** Java 9 applicable scenarios (1, 2, 4–10): 7 measured, **2 missing (8, 10)**. Go 14 scenarios: 8 measured (1, 2, 3, 8, 9, 10, 13, 14), **6 missing (4, 5, 6, 7, 11, 12)**.

## 2. Problems with the data that exists

| Problem | Where | Effect |
|---|---|---|
| Java scenarios come from two campaigns with different clean services (381 vs 387 µs) and different loads | J1 vs JP | cross-scenario differences of about 5 µs are noise (the clean service alone moves 381–391 µs between repetitions) |
| Java traces + metrics (9) only at 40%, n=2; traces (2) at 40 and 60%, n=2 | J1 | the "metrics on top of traces" difference is not resolved in Java (it is in Go: sd about 1 µs) |
| Java eBPF scenarios (6, 7) with 1–2 repetitions; no per-thread run | JP | |
| Per-thread CPU: Java scenarios 1, 2, 4, 9 only; none for Go | J1 | |
| Volumetrics (spans, attributes, data points, wire bytes): Java agent done (6.15 spans, 6.9 attributes, 24 metrics, 57 data points, bytes); **Java Beyla bytes and data points not done; Go bytes and attributes not done** | | the data-flow panel of the Go report has spans per second only |
| Java scenario 8 and the Go scenarios without traces need harness variants | | Java: exists (`COLL=otelcol-one` in `run-one09b.sh`, smoke passed); Go: variants without traces and agent metrics with eBPF traces must be added to `run-one09go.sh` and smoke-tested |

## 3. Proposal: what a full set would take (nothing started)

Run lengths: Java 240 + 360 s, about 10.3 min per run; Go 120 + 240 s, about 6.5 min per run.

| Block | Content | Runs | Hours |
|---|---|---|---|
| **A. Java gaps** | scenarios 8 and 10, plus the clean service for pairing, 40% × 3 repetitions (mixed sessions, noise caveat stays) | 9 | 1.5 |
| **A+. Java, one consistent session** | all 9 Java scenarios + clean service interleaved, 40% × 3 repetitions: removes the two-campaign problem and the Java noise issue | 30 | 5.2 |
| **B. Go gaps** | scenarios 4, 5, 6, 7, 11, 12 (6 variants) plus the clean service, 30% × 4 repetitions (the Go repetitions agree within about 1 µs, so one load level is enough for the table) | 28 | 3.0 |
| **B+. Go other loads** | the same 7 variants at 20% and 40%, 2 repetitions | 28 | 3.0 |
| **C. Volumetrics** | Go: byte-counting sink run and file-exporter run (traces and metrics); Java: Beyla file-exporter and sink runs | 4 short | 0.6 |
| **D. Per-thread runs (Java)** | scenarios 6, 8, 10 (the others exist) | 3 | 0.4 |
| Preparation (no measurement) | Go variants in the harness and a smoke of the new variants; Java scenario 10 smoke | few short | 0.5 |

**Minimum to fill every cell of the table:** A + B + C + D + preparation ≈ **6 h**. The consistent Java session (A+) instead of A adds about 3.7 h; the other Go loads (B+) another 3 h.

**Open decisions for you:** (1) Java: gaps only (A) or one consistent session (A+)? (2) Go: 30% only (B) or all three loads (B+)? (3) Do you want the volumetrics blocks (C) and the Java per-thread runs (D)? (4) Order of the blocks.
