#!/usr/bin/env python3
"""Gate before the final campaign (tests.md §6): checks the runs of a gate matrix and prints one verdict line.
  gate.py <matrix_dir>       exit code 0 = pass
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from runstats import stats  # noqa: E402


def main():
    runs = {s["variant"]: s for s in (stats(d) for d in sorted(Path(sys.argv[1]).iterdir()) if (d / "run.json").exists())}
    b, n, a = runs["baseline"], runs["native"], runs["agent"]
    checks = {
        "delivered": all(r["failed_rate"] == 0 and r["dropped"] <= 0.005 * r["rate"] * r["measure_s"] for r in runs.values()),
        "spans": all(abs(r["spans_per_req"] - 2.0) <= 0.005 for r in (n, a)),
        "app_headroom": all(r["app_cores"] < 3.6 for r in runs.values()),
        "pg_k6_headroom": all(r["pg_cores"] < 1.8 and r["k6_cores"] < 6.3 for r in runs.values()),
        "p99": all(r["lat_p99_ms"] <= 3 * b["lat_p99_ms"] for r in (n, a)),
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
