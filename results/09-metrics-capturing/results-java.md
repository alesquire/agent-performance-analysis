# Task 09 — Java: scenarios 1, 2, 5, 6, 8 (everything through the OTel Collector)

*Being re-measured. Scenarios of [task.md](../../plan/09-metrics-capturing/task.md), all through the OTel Collector (no VMAgent):*

| # | Mode | Metrics captured by | Metrics collected by | Traces captured by | Traces collected by | Status |
|---|---|---|---|---|---|---|
| 1 | baseline | none | none | none | none | running |
| 2 | agent traces | none | none | agent | otel-collector | running |
| 5 | agent metrics | agent | otel-collector | none | none | running |
| 6 | eBPF metrics (Beyla, no Java agent) | eBPF | otel-collector | none | none | queued |
| 8 | agent metrics + traces | agent | otel-collector | agent | otel-collector | running (one Collector for both signals) |

*The report with the figures (CPU, RAM, latency and data flow by area) is generated from these runs by `scripts/build_rearranged09.py`; expected about 02:35. The earlier version of this file used the VMAgent paths and has been removed.*
