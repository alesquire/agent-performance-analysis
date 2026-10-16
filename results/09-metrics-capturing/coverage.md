# Task 09 — coverage of the 15 scenarios (Java and Go)

*Numbering of [task.md](../../plan/09-metrics-capturing/task.md). Status 2026-10-16 08:00: **every applicable scenario is measured at 40% load.***

| # | Metrics by → collected by | Traces by → collected by | Java | Go |
|---|---|---|---|---|
| 1 | none | none | M (n=3) | M (n=4 and n=3) |
| 2 | none | agent → Collector | M | M |
| 3 | none | eBPF → Collector | – | M |
| 4 | agent → VMAgent | none | M | M (gap session) |
| 5 | agent → Collector | none | M | M (gap session) |
| 6 | eBPF → Collector | none | M | M (gap session) |
| 7 | eBPF → VMAgent | none | M | M (gap session) |
| 8 | agent → Collector | agent → Collector | M | M (also in the gap session as anchor) |
| 9 | agent → VMAgent | agent → Collector | M | M |
| 10 | eBPF → Collector | agent → Collector | M | M |
| 11 | eBPF → VMAgent | agent → Collector | M | M |
| 12 | agent → VMAgent | eBPF → Collector | – | M (gap session) |
| 13 | agent → Collector | eBPF → Collector | – | M (gap session) |
| 14 | eBPF → VMAgent | eBPF → Collector | – | M |
| 15 | eBPF → Collector | eBPF → Collector | – | M |

M = measured, – = not applicable (task.md).

## Sources

| Data | Where |
|---|---|
| Java: one session, 10 scenarios interleaved, 3 repetitions, 240 + 360 s | `raw/runs-java-all`, analysis `raw/cost-java-all` |
| Go scenarios 2, 3, 8–11, 14, 15: campaign 2026-10-15, 40% level, 4 repetitions | `raw/runs-go`, `raw/cost-go` |
| Go scenarios 4–7, 12, 13: gap session 2026-10-16, 3 repetitions, with clean service and scenario 8 as anchor | `raw/runs-go-gaps`, `raw/cost-go-gaps` |
| Volumetrics (spans, attributes, data points, wire bytes) Java agent and Beyla, Go agent and Beyla | `raw/volumetrics-java`, `raw/volumetrics-go` |

## Remaining limits

| Limit | Effect |
|---|---|
| Go is two sessions; scenario 8 agrees in both (22.9 vs 22.5 µs) | cross-session differences below about 1 µs are not resolved |
| Per-thread CPU runs not repeated for the new scenarios | split into service / Beyla / collector comes from cgroups, not threads |
| Go wire bytes measured at 1,000 req/s and scaled to 15,600 req/s | per-request bytes are assumed constant |
