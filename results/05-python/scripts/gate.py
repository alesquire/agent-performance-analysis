#!/usr/bin/env python3
"""Gate before the final campaign (tests.md §6): checks the runs of a gate matrix and prints one verdict line.
  gate.py <matrix_dir>       exit code 0 = pass
"""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from runstats import stats  # noqa: E402


def stable_p99(d):
    k6 = json.loads((d / "k6-summary.json").read_text())["metrics"]
    w = [v["values"]["p(99)"] for k, v in k6.items() if k.startswith("http_req_duration{win:m")]
    return bool(w) and max(w) <= 3 * statistics.median(w)


def main():
    dirs = [d for d in sorted(Path(sys.argv[1]).iterdir()) if (d / "run.json").exists()]
    runs = {s["variant"]: s for s in (stats(d) for d in dirs)}
    b, n, a = runs["baseline"], runs["native"], runs["agent"]
    checks = {
        "delivered": all(r["failed_rate"] == 0 and r["dropped"] <= 0.005 * r["rate"] * r["measure_s"] for r in runs.values()),
        # ~10.9 spans per request in the mix (status.md F2); agent and native must agree within 1%
        "spans": all(r["spans_per_req"] > 10 for r in (n, a)) and abs(n["spans_per_req"] / a["spans_per_req"] - 1) < 0.01,
        "app_headroom": all(r["app_cores"] < 3.6 for r in runs.values()),
        "pg_k6_headroom": all(r["pg_cores"] < 1.8 and r["k6_cores"] < 6.3 for r in runs.values()),
        # Python: tracing costs ~60% CPU, so traced p99 is legitimately a multiple of baseline's. The gate checks for
        # saturation instead: no 1-minute window's p99 above 3x the run's median window p99 (no growing queue).
        "p99_stable": all(stable_p99(d) for d in dirs),
        # ... and the median request must not queue: traced p50 <= 3x baseline p50 (smoke with one hot worker: 14x)
        "p50": all(r["lat_p50_ms"] <= 3 * b["lat_p50_ms"] for r in (n, a)),
    }
    ok = all(checks.values())
    detail = " ".join(f"{k}={v}" for k, v in checks.items())
    nums = " | ".join(f"{v}: app {r['app_cores']:.2f} cores, {r['app_cpu_ms_per_req']:.4f} ms/req, pg {r['pg_cores']:.2f}, "
                      f"k6 {r['k6_cores']:.2f}, p99 {r['lat_p99_ms']:.2f} ms, spans/req {r['spans_per_req']:.3f}"
                      for v, r in runs.items())
    print(f"{ok} {detail} || {nums}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
