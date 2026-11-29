---
title: "Task 10 Q4 client_id benchmark plan"
role: "Benchmark design for the steady-state and migration costs of adding client_id"
task: 10-victoriametrics
covers: [client_id, cardinality, migration, retention, disk, CPU, RSS, dashboard queries]
related: [setup.md, tests.md, ../../plan/10-victoriametrics/task.md, ../../plan/10-victoriametrics/status.md]
---
# Q4: Adding client_id

## Summary

Compare the disk, CPU, RAM, and read latency of the existing Micrometer-style workload, the same workload with one stable client_id per original series, and a cutover with both series identities retained. Use the existing single-node VictoriaMetrics v1.154.0 in the Java WSL distro and both earlier retention/scrape profiles. First qualify the new generator and runner in an isolated smoke series, then run the full matrix after separate approval.

## Data profile

- Use 100,000 active base series per day, with stable base identities across days as in the earlier stable-label study. Construct an exact-size catalog from the Micrometer template; extend it with deterministic synthetic labels to cover 7–20 existing labels, median 15, and a median serialized name plus labels of 450 bytes. Record the actual size distribution because the task leaves the byte range unspecified.
- Give 50,000 series the most common client ID. Allocate the other 50,000 across 284 IDs using a descending half-Gaussian by rank. As a starting modeling assumption, tune the tail so the rarest ID has about 10 series (0.01% of the fleet), preserve all 284 IDs after rounding, and record the realized histogram. Generate deterministic alphabetic values 10–20 bytes long and assign them to stable identities with a fixed seed.
- Hold base series, samples, underlying sample values, and ingest and query schedules fixed within each comparison. Align timestamp ranges within each checkpoint. Use 15 days at 30 s and 365 days at 300 s (4.32 billion and 10.512 billion samples per full history, respectively).

## Comparisons and checkpoints

| Case | History | Writes during the measurement window |
|---|---|---|
| Baseline | All series unlabeled | Unlabeled only |
| Steady state | All series labeled | Labeled only |
| Migration | Unlabeled before cutover, labeled from cutover onward | Labeled only from cutover onward |

Capture pre-cutover, first labeled scrape, one hour, and 10%, 50%, and 90% of retention. Capture a post-expiry state and report physical removal separately from query visibility. Build accelerated snapshots with historical timestamps relative to wall time so the full matrix can run without waiting a year. Keep the timestamp range and partition boundaries identical across cases at each checkpoint. An independently reconstructed snapshot can estimate the expected state at that age. Claim observed physical reclamation only when an earlier stored partition is seen disappearing under retention. If that requires a dedicated expiry observation, define and approve that series separately.

Use normal background merges in the primary comparison. Report settled and peak disk separately. Document month boundaries because IndexDB is partitioned by month and the month containing the cutover can retain both identities. See [VictoriaMetrics single-node retention and IndexDB](https://docs.victoriametrics.com/victoriametrics/single-server-victoriametrics/#retention).

## Workload and outputs

- Reuse the shared Task 10 dashboard query families against every case with identical queries and schedule. Include a range spanning cutover when applicable. Report client_id filter and grouping queries separately for labeled data so the main performance delta uses common queries.
- Capture IndexDB and sample bytes via VictoriaMetrics metrics and allocated filesystem bytes via du, series and accepted sample counts, process CPU seconds per million accepted samples, CPU in steady ingest and mixed load, process RSS (median and peak), and per-query p50 and p95 latency.
- Reuse run10.py measurement helpers and the existing template and generator where practical. Give every case a dedicated storage directory, output directory, and isolated local listener. Preserve the existing /opt/perf/vm10/data and prior results.
- Qualify the implementation with one reduced-history smoke series covering all three cases, including the cutover and the first two post-cutover checkpoints. Check the exact production-size catalog and assignment counts offline before the smoke; verify the reduced run has no duplicate writes and that old and new queries return the intended time ranges. Finish with a chart comparing the three cases.
- For the full matrix, use two repetitions per matched comparison and chart disk components, ingestion and query CPU, process RSS, and read latency against elapsed time after cutover. Verify WSL preflight before measurement and budget free storage and runtime from the smoke series before scheduling the matrix.

## Full campaign implementation

- Use one fixed historical timestamp window per retention profile across both repetitions. Set the cutover relative to the window end for each of the five migration checkpoints. In each repetition the unlabeled control also represents the pre-cutover state. The labeled control also supplies the modeled post-expiry state after legacy partitions are gone. The full matrix contains 28 cases.
- The server retention setting is two days longer than the history window to keep the historical boundary valid throughout replay. The benchmark measures a modeled retention timeline. Physical partition reclamation requires a separate direct observation.
- The first query phase reads the existing dashboard workload and a cutover-spanning range. A separate mixed phase starts dashboard requests when the generator begins uploading the five one-scrape batches. Scrape timestamps retain the profile's sample interval and the batches use a five-second wall-clock schedule.
- [The running campaign log](raw/client-id-full-20261122/campaign.log) records start and completion for each case. Each completed case gets a metrics file and updates its profile chart. The final report is generated once all cases complete.
