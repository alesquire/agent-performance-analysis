#!/usr/bin/env python3
"""Whole-run timeline of one or more runs: shows burn-in and whether CPU is flat afterwards.

Usage: timeline.py <out.png> <run_dir> [<run_dir> ...]

Panels (shared x = seconds since app launch, one panel per measure, no dual axes):
  app CPU (cores, 10 s mean) | delivered load (MB/s received by k6, 10 s mean) |
  JIT compile time (s of compilation per s, from dotnet-counters) | host CPU clock (% of base)
The shaded band marks the measure window; the dashed lines mark ±10 % of the measure-window CPU mean.
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]  # reference categorical slots 1-4
INK2, GRID, SURFACE, BAND = "#52514e", "#e4e3df", "#fcfcfb", "#f0efec"
BUCKET = 10

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False,
})


def rate(rows, key, t_launch, scale):
    pts = []
    for a, b in zip(rows, rows[1:]):
        if not (a.get(key) and b.get(key)):
            continue
        dt = (float(b["raw_ms"]) - float(a["raw_ms"])) / 1000
        if dt > 0:
            pts.append(((float(b["ts_ms"]) - t_launch) / 1000, (float(b[key]) - float(a[key])) * scale / dt))
    return pts


def bucketed(pts):
    groups = {}
    for t, v in pts:
        groups.setdefault(int(t // BUCKET), []).append(v)
    return [((k + 0.5) * BUCKET, sum(v) / len(v)) for k, v in sorted(groups.items())]


def jit_rate(path, t_launch, interval):
    """dotnet-counters 'dotnet.jit.compilation.time (s / N sec)' -> compile seconds per second since launch.
    Timestamps are local wall clock (same WSL distro, same time zone)."""
    from datetime import datetime
    pts = []
    if path.exists():
        for r in csv.DictReader(path.read_text().splitlines()):
            if r["Counter Name"].startswith("dotnet.jit.compilation.time"):
                ts = datetime.strptime(r["Timestamp"], "%m/%d/%Y %H:%M:%S").timestamp() * 1000
                pts.append(((ts - t_launch) / 1000, float(r["Mean/Increment"]) / interval))
    return pts


def host(path, t_launch):
    pts = []
    if path.exists():
        for r in csv.DictReader(path.read_text().splitlines()):
            try:
                pts.append(((float(r["unix_ms"]) - t_launch) / 1000, float(r["perf_pct"])))
            except (KeyError, ValueError, TypeError):
                pass
    return pts


def main():
    out = Path(sys.argv[1])
    runs = [Path(p) for p in sys.argv[2:]]
    fig, axes = plt.subplots(4, 1, figsize=(11, 9), sharex=True, gridspec_kw={"height_ratios": [3, 2, 2, 1.4]})
    titles = ["App CPU, cores (10 s mean)", "Delivered load, MB/s received by k6 (10 s mean)",
              "JIT compilation, seconds of compile time per second", "Host CPU clock, % of base frequency"]
    for ax, t in zip(axes, titles):
        ax.set_title(t)
    for i, d in enumerate(runs):
        run = json.loads((d / "run.json").read_text())
        rows = list(csv.DictReader(open(d / "samples.csv")))
        t0 = run["start_epoch_ms"]
        m0 = (run["load_start_ms"] + run["warmup_s"] * 1000 - t0) / 1000
        m1 = (min(run["load_end_ms"], run["load_start_ms"] + (run["warmup_s"] + run["measure_s"]) * 1000) - t0) / 1000
        c = COLORS[i % len(COLORS)]
        label = d.name
        clip = lambda pts: [(t, v) for t, v in pts if t <= m1]  # nothing after the end of the load
        cpu = bucketed(clip(rate(rows, "app_cpu_usec", t0, 1e-6)))
        axes[0].plot(*zip(*cpu), color=c, linewidth=2, label=label)
        inside = [v for t, v in cpu if m0 <= t - BUCKET / 2 and t + BUCKET / 2 <= m1]  # complete buckets only
        if inside:
            mean = sum(inside) / len(inside)
            for f in (0.9, 1.1):
                axes[0].hlines(mean * f, m0, m1, colors=c, linestyles=(0, (3, 3)), linewidth=1)
        load = bucketed(clip(rate(rows, "k6_rchar", t0, 1 / 1048576)))
        if load:
            axes[1].plot(*zip(*load), color=c, linewidth=2, label=label)
        jr = clip(jit_rate(d / "counters.csv", t0, run.get("counters_interval_s", 5)))
        if jr:
            axes[2].plot(*zip(*jr), color=c, linewidth=1.5, label=label)
        hp = bucketed(clip(host(d / "host.csv", t0)))
        if hp:
            axes[3].plot(*zip(*hp), color=c, linewidth=1.5, label=label)
        if i == 0:
            for ax in axes:
                ax.axvspan(m0, m1, color=BAND, zorder=0)
            axes[0].annotate("measure window", (m0, 0), xytext=(4, 4), textcoords="offset points",
                             fontsize=8, color=INK2)
    axes[0].set_ylim(bottom=0)
    axes[0].legend(loc="lower right", ncol=2, fontsize=8)
    axes[-1].set_xlabel("seconds since app launch")
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    print(f"written {out}")


if __name__ == "__main__":
    main()
