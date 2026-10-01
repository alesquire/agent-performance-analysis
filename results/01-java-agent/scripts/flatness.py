#!/usr/bin/env python3
"""Flatness of each run's measure window (success criterion, tests.md §11).

Usage: flatness.py <campaign_dir> [--json out.json]

Per run, over the measure window:
  cpu      app CPU cores (cgroup usage_usec), 10 s buckets            -> PRIMARY criterion
  load     bytes/s received by k6 (served work), 10 s buckets          -> must be flat for cpu to mean anything
  cpu/load app CPU per MB served, 10 s buckets                         -> removes load wobble
  p50/p99  latency per k6 measure window (m000, m001, ...)
  freq     host CPU "% Processor Performance" (host.csv), 10 s buckets -> clock boost changes CPU time per request
Also 1 s CPU statistics (informational: GC/scheduler granularity lives here).

Criterion: >= 95 % of the 10 s CPU buckets within ±10 % of the window mean, and |linear trend| <= 5 % across
the window. A strict variant (every bucket within ±10 %) is reported alongside: with ~90 buckets per run a
single 10 s blip would otherwise fail an otherwise flat run.
"""
import csv
from analyze import dropped
import json
import statistics
import sys
from pathlib import Path

LIMIT_DEV = 10.0     # % deviation of a 10 s bucket from the window mean
MIN_IN_BAND = 95.0   # % of 10 s buckets that must lie within ±LIMIT_DEV (robust to single blips)
LIMIT_TREND = 5.0    # % drift across the measure window
BUCKET = 10          # seconds


def rate_series(rows, key, t0, t1, scale=1e-6):
    """[(t_s, rate)] from consecutive cumulative counters; wall clock selects the window, raw clock gives dt."""
    out = []
    w = [r for r in rows if t0 <= float(r["ts_ms"]) <= t1 and r.get(key)]
    for a, b in zip(w, w[1:]):
        tk = "raw_ms" if a.get("raw_ms") else "ts_ms"  # raw clock: WSL wall clock is stepped/slewed
        dt = (float(b[tk]) - float(a[tk])) / 1000
        if dt > 0:
            out.append((float(b[tk]) / 1000, (float(b[key]) - float(a[key])) * scale / dt))
    return out


def bucket(series, seconds):
    if not series:
        return []
    start = series[0][0]
    groups = {}
    for t, v in series:
        groups.setdefault(int((t - start) // seconds), []).append(v)
    return [statistics.mean(v) for _, v in sorted(groups.items()) if len(v) >= seconds * 0.8]


def stats(values):
    if len(values) < 2 or statistics.mean(values) == 0:
        return None
    m = statistics.mean(values)
    n = len(values)
    xm = (n - 1) / 2
    slope = sum((x - xm) * (v - m) for x, v in enumerate(values)) / sum((x - xm) ** 2 for x in range(n))
    return {
        "n": n,
        "mean": round(m, 4),
        "cv_pct": round(statistics.pstdev(values) / m * 100, 1),
        "max_dev_pct": round(max(abs(v - m) for v in values) / m * 100, 1),
        "in_band_pct": round(sum(1 for v in values if abs(v - m) / m * 100 <= LIMIT_DEV) / n * 100, 1),
        "max_min_ratio": round(max(values) / min(values), 2) if min(values) > 0 else None,
        "trend_pct": round(slope * (n - 1) / m * 100, 1),
    }


def host_series(run_dir, t0, t1, col):
    """host.csv from host-sampler.ps1: unix_ms,perf_pct,utility_pct,busy_pct,base_mhz (aligned by unix_ms)."""
    p = run_dir / "host.csv"
    if not p.exists():
        return []
    out = []
    for row in csv.DictReader(p.read_text(errors="replace").splitlines()):
        try:
            t = float(row["unix_ms"])
            if t0 <= t <= t1:
                out.append((t / 1000, float(row[col])))
        except (KeyError, ValueError, TypeError):
            pass
    return out


def steal(rows, t0, t1):
    """% of the app vCPUs' time stolen by the hypervisor: over the window and the worst single second."""
    w = [r for r in rows if t0 <= float(r["ts_ms"]) <= t1 and r.get("appcpus_steal_jiffies")]
    if len(w) < 2:
        return None
    per_s = []
    for a, b in zip(w, w[1:]):
        tot = float(b["appcpus_total_jiffies"]) - float(a["appcpus_total_jiffies"])
        if tot > 0:
            per_s.append((float(b["appcpus_steal_jiffies"]) - float(a["appcpus_steal_jiffies"])) / tot * 100)
    tot = float(w[-1]["appcpus_total_jiffies"]) - float(w[0]["appcpus_total_jiffies"])
    mean = (float(w[-1]["appcpus_steal_jiffies"]) - float(w[0]["appcpus_steal_jiffies"])) / tot * 100 if tot else 0
    return {"mean_pct": round(mean, 2), "max_1s_pct": round(max(per_s), 1) if per_s else 0}


def latency_windows(run_dir):
    k6 = json.loads((run_dir / "k6-summary.json").read_text())["metrics"]
    wins = sorted(k[len("http_req_duration{win:"):-1] for k in k6
                  if k.startswith("http_req_duration{win:m"))
    p50 = [k6[f"http_req_duration{{win:{w}}}"]["values"]["med"] for w in wins]
    p99 = [k6[f"http_req_duration{{win:{w}}}"]["values"]["p(99)"] for w in wins]
    return {"windows": len(wins), "p50": stats(p50), "p99": stats(p99),
            "p50_ms": [round(v, 3) for v in p50], "p99_ms": [round(v, 3) for v in p99]}


def analyze(run_dir: Path):
    run = json.loads((run_dir / "run.json").read_text())
    with open(run_dir / "samples.csv") as f:
        rows = list(csv.DictReader(f))
    t0 = run["load_start_ms"] + run["warmup_s"] * 1000
    t1 = min(run["load_end_ms"], run["load_start_ms"] + (run["warmup_s"] + run["measure_s"]) * 1000)  # scheduled end
    cpu = rate_series(rows, "app_cpu_usec", t0, t1)
    load = rate_series(rows, "k6_rchar", t0, t1, scale=1 / 1048576)  # MB/s received by k6
    res = {"run": run_dir.name, "cpu_1s": stats([v for _, v in cpu]), "cpu": stats(bucket(cpu, BUCKET))}
    if load:
        lb, cb = bucket(load, BUCKET), bucket(cpu, BUCKET)
        res["load"] = stats(lb)
        res["cpu_per_load"] = stats([c / l for c, l in zip(cb, lb) if l > 0])
    res["latency"] = latency_windows(run_dir)
    res["freq"] = stats(bucket(host_series(run_dir, t0, t1, "perf_pct"), BUCKET))
    res["host_busy"] = stats(bucket(host_series(run_dir, t0, t1, "busy_pct"), BUCKET))
    res["steal"] = steal(rows, t0, t1)
    k6 = json.loads((run_dir / "k6-summary.json").read_text())["metrics"]
    res["dropped"] = dropped(k6, run) or 0
    c = res["cpu"]
    res["flat"] = bool(c and c["in_band_pct"] >= MIN_IN_BAND and abs(c["trend_pct"]) <= LIMIT_TREND)
    res["flat_strict"] = bool(c and c["max_dev_pct"] <= LIMIT_DEV and abs(c["trend_pct"]) <= LIMIT_TREND)
    return res


def fmt(s, key="max_dev_pct"):
    return f"{s[key]:5.1f}%" if s else "    - "


def main():
    camp = Path(sys.argv[1])
    results = [analyze(d) for d in sorted(camp.iterdir()) if (d / "run.json").exists() and (d / "samples.csv").exists()]
    print(f"criterion: >= {MIN_IN_BAND:.0f}% of {BUCKET} s CPU buckets within ±{LIMIT_DEV:.0f}% of the mean and "
          f"|trend| <= {LIMIT_TREND:.0f}%   (strict: every bucket; 'cpu dev' = worst bucket)\n")
    hdr = (f"{'run':38} {'cores':>5} | {'in ±10%':>7} {'cpu sd':>6} {'cpu dev':>7} {'trend':>6} {'1s dev':>7} | "
           f"{'load dev':>8} {'cpu/load':>8} {'dropped':>7} | "
           f"{'p50 dev':>7} {'p99 dev':>7} | {'freq':>5} {'fdev':>6} {'steal':>6} {'st max':>6} | flat strict")
    print(hdr)
    print("-" * len(hdr))
    for r in results:
        c = r["cpu"]
        if not c:
            print(f"{r['run']:38} (not enough samples)")
            continue
        lat, f, st = r["latency"], r["freq"], r["steal"] or {}
        print(f"{r['run']:38} {c['mean']:5.2f} | {c['in_band_pct']:6.1f}% {c['cv_pct']:5.1f}% {fmt(c)}  {c['trend_pct']:5.1f}% "
              f"{fmt(r['cpu_1s'])} | "
              f"{fmt(r.get('load')):>8} {fmt(r.get('cpu_per_load')):>8} {r['dropped']:7d} | {fmt(lat['p50'])} {fmt(lat['p99'])} | "
              f"{(f['mean'] if f else 0):5.0f} {fmt(f)} {st.get('mean_pct', 0):5.1f}% {st.get('max_1s_pct', 0):5.1f}% | "
              f"{'YES' if r['flat'] else 'no':4} {'yes' if r['flat_strict'] else 'no'}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
