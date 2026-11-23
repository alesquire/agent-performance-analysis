---
role: changelog of task.md changes for task 10
---
# Task 10: changelog

| # | Date | Change |
|---|---|---|
| 1 | 2026-10-19 | Initial task.md: VM deep dive; harness (VM + load generator + CPU/RAM/latency/storage), 10 GB DB, Micrometer profile, ~10k services; Q1: alias attribute B == A at 0.1/1/10 % cardinality |
| 2 | 2026-10-20 | task.md: Q1 reworded; added Q2: formula for storage and index increase when attribute X is added (inputs: metrics per day, retention, X size in bytes, unique values of X per day; check whether such a formula is possible at all) |
| 3 | 2026-11-22 | Compared task.md with HEAD. Question 4 adds a client_id disk, CPU, and RAM study with 285 values, 7–20 existing attributes (median 15), and a 450-byte median serialized metric name and labels. The interview in status.md updates the distribution stated in task.md. |
