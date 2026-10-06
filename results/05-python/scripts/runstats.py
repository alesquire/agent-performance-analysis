#!/usr/bin/env python3
"""Measure-window facts of one run (task 05): CPU of app / PostgreSQL / k6, CPU per request, memory, latency,
delivery and spans per request. Rates use the sampler's monotonic-raw clock (sampler.py).

  runstats.py <run_dir> [<run_dir> ...]        one JSON object per run (one line each)
  runstats.py --table <run_dir> [...]          a short text table
Window = the k6 measure phase [load_start + warmup, load_start + warmup + measure] (or ANALYSIS_WINDOWS, later).
"""
import csv
import json
import sys
from pathlib import Path


def rows(path):
    with open(path) as f:
        return [r for r in csv.DictReader(f)]


def at(rs, t_ms):
    """Sample closest to wall-clock t_ms."""
    return min(rs, key=lambda r: abs(int(r["ts_ms"]) - t_ms))


def stats(d):
    d = Path(d)
    run = json.loads((d / "run.json").read_text())
    k6 = json.loads((d / "k6-summary.json").read_text())["metrics"]
    t0 = run["load_start_ms"] + run["warmup_s"] * 1000
    t1 = t0 + run["measure_s"] * 1000
    rs = [r for r in rows(d / "samples.csv") if r["app_cpu_usec"]]
    a, b = at(rs, t0), at(rs, t1)
    dt = (float(b["raw_ms"]) - float(a["raw_ms"])) / 1000
    win = [r for r in rs if t0 <= int(r["ts_ms"]) <= t1]

    def cores(col):
        try:
            return (int(b[col]) - int(a[col])) / 1e6 / dt
        except (ValueError, KeyError):
            return None

    reqs = k6["http_reqs{phase:measure}"]["values"]["count"]
    lat = k6["http_req_duration{phase:measure}"]["values"]
    out = {
        "run": d.name, "variant": run["variant"], "rate": run["rate"], "measure_s": run["measure_s"],
        "rps": reqs / run["measure_s"], "failed_rate": k6["http_req_failed{phase:measure}"]["values"]["rate"],
        "dropped": k6.get("dropped_iterations", {}).get("values", {}).get("count", 0),
        "app_cores": cores("app_cpu_usec"), "pg_cores": cores("pg_cpu_usec"), "k6_cores": cores("k6_cpu_usec"),
        "col_cores": cores("col_cpu_usec"),
        "lat_p50_ms": lat["med"], "lat_p90_ms": lat["p(90)"], "lat_p99_ms": lat["p(99)"], "lat_max_ms": lat["max"],
        "rss_mb": sum(int(r["app_rss_kb"]) for r in win) / max(1, len(win)) / 1024 if win else None,
        "pss_mb": (lambda v: sum(v) / len(v) / 1024 if v else None)([int(r["app_pss_kb"]) for r in win if r["app_pss_kb"]]),
        "procs": int(win[-1]["app_procs"]) if win else None,
        "threads": int(win[-1]["app_threads"]) if win else None,
        "spans_total": run.get("spans_accepted"), "ready_ms": run.get("ready_ms"),
        "startup_cpu_ms": run.get("startup_cpu_usec", 0) / 1000, "startup_rss_mb": run.get("startup_rss_kb", 0) / 1024,
        "startup_pss_mb": run.get("startup_pss_kb", 0) / 1024,
    }
    out["app_cpu_ms_per_req"] = out["app_cores"] * 1000 / out["rps"] if out["rps"] else None
    reqs_all = k6.get("http_reqs", {}).get("values", {}).get("count")   # all phases: the collector counts the whole run
    out["spans_per_req"] = out["spans_total"] / reqs_all if reqs_all and out["spans_total"] is not None else None
    return out


def main():
    args = sys.argv[1:]
    table = args and args[0] == "--table"
    res = [stats(d) for d in (args[1:] if table else args)]
    if not table:
        for r in res:
            print(json.dumps(r))
        return
    print(f"{'run':<44} {'rps':>8} {'app':>5} {'pg':>5} {'k6':>5} {'ms/req':>7} {'p50':>6} {'p99':>7} {'rss':>6} {'pss':>6} {'fail':>5} {'drop':>6}")
    for r in res:
        print(f"{r['run'][:44]:<44} {r['rps']:8.0f} {r['app_cores']:5.2f} {r['pg_cores'] or 0:5.2f} {r['k6_cores'] or 0:5.2f} "
              f"{r['app_cpu_ms_per_req']:7.4f} {r['lat_p50_ms']:6.2f} {r['lat_p99_ms']:7.2f} {r['rss_mb']:6.1f} {r['pss_mb'] or 0:6.1f} "
              f"{r['failed_rate']:5.3f} {r['dropped']:6.0f}")


if __name__ == "__main__":
    main()
