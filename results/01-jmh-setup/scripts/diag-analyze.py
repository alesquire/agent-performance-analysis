#!/usr/bin/env python3
"""Root-cause analysis of a DIAG=1 run: which signal moves together with CPU per request?

Usage: diag-analyze.py <run_dir> <out_dir>

Per 10 s bucket of the measure window:
  app CPU (cores, ms/request), k6 CPU, app involuntary context switches,
  app vCPUs 0-3: busy, run-queue wait (ms/s), NET_RX softirqs/s; k6 vCPUs 6-11 run-queue wait,
  app CPU by thread group (tomcat-exec, gc, jit, jfr, otel...),
  host: parked logical CPUs, physical cores with BOTH SMT siblings busy (> 50 %), mean clock (% of base),
        busy % of the Windows host outside... (total busy across 32 logical CPUs).
Prints correlations with CPU per request and a low-vs-high state comparison; writes diag.md and diag-timeline.png.
"""
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy import stats as sps  # noqa: E402

B = 10
APP_VCPUS, K6_VCPUS = {0, 1, 2, 3}, {6, 7, 8, 9, 10, 11}
INK2, GRID, SURFACE, BAND = "#52514e", "#e4e3df", "#fcfcfb", "#f0efec"
C1, C2 = "#2a78d6", "#eb6834"


def main():
    d, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    run = json.loads((d / "run.json").read_text())
    t0 = run["load_start_ms"] + run["warmup_s"] * 1000
    t1 = run["load_start_ms"] + (run["warmup_s"] + run["measure_s"]) * 1000
    bucket = lambda ts: int((ts - t0) // (B * 1000))  # noqa: E731
    nb = int((t1 - t0) // (B * 1000))

    # samples.csv: cumulative counters -> per-bucket rates using first/last sample in the bucket
    def per_bucket_rate(rows, keys, tkey="raw_ms"):
        first, last = {}, {}
        for r in rows:
            ts = float(r["ts_ms"])
            if not (t0 <= ts < t1):
                continue
            b = bucket(ts)
            first.setdefault(b, r)
            last[b] = r
        res = {}
        for b in first:
            a, z = first[b], last[b]
            dt = (float(z[tkey]) - float(a[tkey])) / 1000
            if dt <= 0:
                continue
            res[b] = {k: (float(z[k] or 0) - float(a[k] or 0)) / dt for k in keys}
        return res

    s = list(csv.DictReader(open(d / "samples.csv")))
    app = per_bucket_rate(s, ["app_cpu_usec", "k6_cpu_usec", "app_ctxsw_invol", "app_ctxsw_vol", "k6_rchar"])

    # vcpus.csv: per-vCPU cumulative counters
    vc = defaultdict(list)
    for r in csv.DictReader(open(d / "vcpus.csv")):
        vc[int(r["cpu"])].append(r)
    def vsum(cpus, key, scale=1.0):
        acc = defaultdict(float)
        for c in cpus:
            for b, v in per_bucket_rate(vc[c], [key]).items():
                acc[b] += v[key] * scale
        return acc
    app_wait = vsum(APP_VCPUS, "wait_ns", 1e-6)     # ms of run-queue wait per second, summed over app vCPUs
    k6_wait = vsum(K6_VCPUS, "wait_ns", 1e-6)
    app_netrx = vsum(APP_VCPUS, "net_rx")
    app_busy = vsum(APP_VCPUS, "busy")                # jiffies/s (100 = one full vCPU)

    # threads.csv: ticks per group (5 s cadence)
    th = defaultdict(list)
    for r in csv.DictReader(open(d / "threads.csv")):
        th[r["group"]].append(r)
    groups = {}
    for g, rows in th.items():
        groups[g] = {b: v["ticks"] / 100 for b, v in per_bucket_rate(rows, ["ticks"]).items()}  # cores

    # host-cpus.csv: per logical CPU, 1 Hz snapshot values
    host = defaultdict(lambda: defaultdict(list))
    hp = d / "host-cpus.csv"
    if hp.exists():
        for r in csv.DictReader(open(hp)):
            try:
                ts = float(r["unix_ms"])
            except (TypeError, ValueError):
                continue
            if t0 <= ts < t1:
                host[bucket(ts)][int(float(ts) // 1000)].append(r)
    hsig = {}
    for b, secs in host.items():
        parked, both, clock, busy = [], [], [], []
        for sec_rows in secs.values():
            util = {int(r["cpu"]): float(r["utility_pct"] or 0) for r in sec_rows}
            parked.append(sum(int(r["parking"] or 0) for r in sec_rows))
            both.append(sum(1 for k in range(16) if util.get(2 * k, 0) > 50 and util.get(2 * k + 1, 0) > 50))
            clock.append(statistics.mean(float(r["perf_pct"] or 0) for r in sec_rows))
            busy.append(statistics.mean(float(r["busy_pct"] or 0) for r in sec_rows))
        hsig[b] = {"parked": statistics.mean(parked), "smt_both_busy": statistics.mean(both),
                   "host_clock": statistics.mean(clock), "host_busy": statistics.mean(busy)}

    rows = []
    for b in range(nb):
        if b not in app:
            continue
        a = app[b]
        r = {"t": b * B, "cores": a["app_cpu_usec"] / 1e6, "cpu_req": a["app_cpu_usec"] / 1e3 / run["rate"],
             "k6": a["k6_cpu_usec"] / 1e6, "invol": a["app_ctxsw_invol"], "vol": a["app_ctxsw_vol"],
             "load_mb": a["k6_rchar"] / 1048576, "app_wait": app_wait.get(b), "k6_wait": k6_wait.get(b),
             "net_rx": app_netrx.get(b), "app_busy": app_busy.get(b)}
        for g, v in groups.items():
            r[f"g:{g}"] = v.get(b)
        r.update(hsig.get(b, {}))
        rows.append(r)

    keys = [k for k in rows[0] if k not in ("t", "cpu_req", "cores")]
    lines = [f"# Diagnostic analysis: {d.name}\n", f"{len(rows)} buckets of {B} s in the measure window.\n"]
    cr = [r["cpu_req"] for r in rows]
    m = statistics.mean(cr)
    lines.append(f"CPU per request: mean {m:.4f} ms, SD {statistics.pstdev(cr) / m * 100:.1f}%, "
                 f"min {min(cr):.4f}, max {max(cr):.4f} (max/min {max(cr) / min(cr):.2f})\n")
    cut = statistics.median(cr)
    lo = [r for r in rows if r["cpu_req"] < cut]
    hi = [r for r in rows if r["cpu_req"] >= cut]
    lines += ["| Signal | corr with CPU/request | low half | high half | change |", "|---|---|---|---|---|"]
    for k in keys:
        xs = [(r["cpu_req"], r[k]) for r in rows if r.get(k) is not None]
        if len(xs) < 5 or len({x[1] for x in xs}) < 2:
            continue
        c = sps.spearmanr([x[0] for x in xs], [x[1] for x in xs])[0]
        l_ = statistics.mean(r[k] for r in lo if r.get(k) is not None)
        h_ = statistics.mean(r[k] for r in hi if r.get(k) is not None)
        ch = f"{(h_ - l_) / l_ * 100:+.0f}%" if l_ else "n/a"
        lines.append(f"| {k} | {c:+.2f} | {l_:,.3f} | {h_:,.3f} | {ch} |")
    (out / "diag.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

    # timeline: one panel per signal family (no dual axes)
    plt.rcParams.update({"figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "axes.grid": True,
                         "axes.grid.axis": "y", "grid.color": GRID, "axes.spines.top": False,
                         "axes.spines.right": False, "font.size": 8, "axes.titlesize": 9,
                         "axes.titleweight": "bold", "axes.titlelocation": "left"})
    panels = [("cpu_req", "App CPU per request, ms"), ("invol", "App involuntary context switches / s"),
              ("app_wait", "Run-queue wait on app vCPUs 0–3, ms per s"), ("k6", "k6 CPU, cores"),
              ("smt_both_busy", "Host: physical cores with both SMT threads > 50% busy"),
              ("parked", "Host: parked logical CPUs"), ("host_clock", "Host clock, % of base")]
    panels = [p for p in panels if any(r.get(p[0]) is not None for r in rows)]
    fig, axes = plt.subplots(len(panels), 1, figsize=(11, 1.7 * len(panels)), sharex=True)
    for ax, (k, title) in zip(axes, panels):
        pts = [(r["t"], r[k]) for r in rows if r.get(k) is not None]
        ax.plot(*zip(*pts), color=C1 if k == "cpu_req" else C2, linewidth=1.6)
        ax.set_title(title)
    axes[-1].set_xlabel("seconds into the measure window")
    fig.tight_layout()
    fig.savefig(out / "diag-timeline.png", dpi=120)


if __name__ == "__main__":
    main()
