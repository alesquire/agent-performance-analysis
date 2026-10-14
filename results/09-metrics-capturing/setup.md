# Task 09 — setup: metrics capturing with VictoriaMetrics

*2026-10-14. What is measured: what metrics the Java app exposes (Micrometer, OTel agent), how big they are, and what
capturing them costs the app. Tests: [tests.md](tests.md). Status: set-up built and smoke-tested; no measurement yet.*

## 1. Architecture

Metrics are **pulled**: the app exposes a Prometheus endpoint, `vmagent` scrapes it every 30 s and remote-writes it.
Storage is switched off the same way as for traces: the remote-write target is a stub that answers 204
(`STORE=null`, "/dev/null"); `STORE=full` sends to the real VictoriaMetrics cluster. Traces keep going to the `nop`
collector as in tasks 01–08.

```plantuml
@startuml
skinparam componentStyle rectangle
node "WSL2 VM Ubuntu-24.04 (16 vCPUs)" {
  node "unit bench-app (vCPUs 0–3, 1 GB heap)" {
    component "PetClinic 4.0.0\n+ Micrometer Prometheus registry\n/actuator/prometheus :8080" as app
    component "OTel javaagent 2.31.1\nPrometheus exporter :9464" as agent
  }
  component "otelcol nop\n:4318 (traces)\nvCPUs 4–5" as col
  component "k6\nvCPUs 6–11" as k6
  node "metrics stack (vCPUs 12–15)" {
    component "vmagent :8429\nscrape 30 s" as vma
    component "null stub :8490\n(STORE=null)" as nul
    component "vminsert :8480" as vi
    component "vmstorage :8400" as vs
    component "vmselect :8481" as vsel
  }
  component "sampler 1 Hz\nvCPUs 12–15" as smp
}
k6 --> app : HTTP load
agent ..> col : OTLP traces (TR=1)
vma --> app : scrape (MM=1)
vma --> agent : scrape (OTEL=1)
vma --> nul : remote write\nSTORE=null
vma --> vi : remote write\nSTORE=full
vi --> vs
vsel --> vs : tsdb status
smp ..> app : cgroup CPU / memory
@enduml
```

| Item | Value |
|---|---|
| VM | `Ubuntu-24.04` (Java distro), host tuning as in tasks 01 / 03; NAT network for measurements (mirrored only to download) |
| App | Spring PetClinic 4.0.0 copy `/opt/perf/app09` = task-01 app + `micrometer-registry-prometheus` (Actuator was already in the pom) |
| Agent | OTel javaagent 2.31.1 (`otel.metrics.exporter=prometheus`, `127.0.0.1:9464`); traces via OTLP/HTTP to the nop collector |
| VM stack | VictoriaMetrics cluster v1.154.0 (`vminsert`, `vmstorage`, `vmselect`) + `vmagent`, single node, `/opt/perf/vm`, retention 1 d |
| Placement | app 0–3, collector 4–5, k6 6–11, vmagent / VM / stub / sampler 12–15 (nothing of the stack shares the app vCPUs) |
| Scrape | 30 s, `static_configs`, one job per target (`micrometer`, `otel`) |

## 2. Variant switches (`run-one09.sh`)

| Switch | Meaning |
|---|---|
| `MM=1` | run the `app09` jar, scrape `/actuator/prometheus` (Micrometer) |
| `OTEL=1` | load the agent with the Prometheus metrics exporter, scrape `:9464` |
| `MM=1 OTEL=1` | + `otel.instrumentation.micrometer.enabled=true`: the agent **bridges** Micrometer meters |
| `TR=1` | agent traces to the nop collector (agent loaded if `OTEL` or `TR`) |
| `STORE=null\|full` | remote-write target: stub (204) or VM cluster; ignored if nothing is scraped |

The collector runs in every variant (same background). The baseline has no agent, no scrape target, no vmagent.

## 3. What a run writes

| File | Content |
|---|---|
| `samples.csv` | 1 Hz sampler: app cgroup CPU (user / sys), memory, RSS, threads, context switches, host jiffies |
| `k6-summary.json` | throughput, failures, latency per 1-min window |
| `scrape-micrometer.txt`, `scrape-otel.txt` | one full scrape after the load = the **contract** |
| `vmagent-metrics.txt` | scrape sizes, samples per scrape, remote-write bytes / requests / errors |
| `tsdb-status.json`, `vmstorage-metrics.txt` | series count and top metrics (`STORE=full`); `null-stats.json` for the stub |
| `stack-cpu-usec.txt` | CPU of vmagent / VM units / stub / collector |
| `gc.log`, `heap_info.txt`, `smaps_rollup.txt`, `run.json` | GC, heap, memory map, run facts |

## 4. Smoke test (2026-10-13 23:25, `smoke-all`)

All three sources on, `STORE=full`, 300 req/s, 40 s warmup + 100 s measure.

| Check | Result |
|---|---|
| Load | 39,300 requests, 0 failures, 0 dropped |
| Scrapes | 8 × HTTP 200 |
| Remote write | 16 requests, 0 errors, 63 KB sent |
| Series in VM | 528 |
| Scrape after load | Micrometer: 144 samples, 84 metric names, 20 KB; OTel: 370 samples, 119 names, 94 KB |
| Overlap | 66 names are in both: with the bridge on, the agent re-exports the Micrometer meters (duplicated contract) |
| Stack CPU (140 s) | vmagent 0.15 s, vminsert 0.23 s, vmstorage 0.23 s, vmselect 0.09 s |

**Takeaway: the pipeline works end to end; stack cost is small at this size.** Smoke results are in WSL
(`/opt/perf/runs09/smoke-all`), not yet copied to `raw/`.

## 5. Known gaps before measuring

- `STORE=null` vs `STORE=full` equivalence is not yet checked (tests.md T1).
- Scripts: `run-one09.sh`, `run-matrix09.sh`, `null-write.py`, `bench09.env` in [`scripts/`](scripts); analysis scripts
  (windows, volumetrics, semconv comparison) are not written yet.
- Semconv 1.44 reference tables (stable / experimental names) are not extracted yet.
