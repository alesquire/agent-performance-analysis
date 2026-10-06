#!/usr/bin/env python3
"""Whole-run timeline of one or more runs: shows burn-in and whether CPU is flat afterwards.

Usage: timeline.py [--window FROM,TO] <out.png> <run_dir> [<run_dir> ...]
  --window FROM,TO  shade this window (seconds since process start) instead of the standard measure window and draw the
                    ±10 % lines for it
With ANALYSIS_WINDOWS set (windows.py), each run's analysis window is shaded and the ±10 % lines are drawn for it.

Panels (shared x = seconds since process start, one panel per measure, no dual axes):
  app CPU (cores, 10 s mean) | delivered load (MB/s received by k6, 10 s mean) |
  app RSS summed over processes (MB, 10 s mean) | host CPU clock (% of base)
The shaded band marks the measure window; the dotted lines mark ±10 % of the measure-window CPU mean.
Colour = variant, line style = repetition (r1 solid, r2 dashed). One figure-level legend above the panels.
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from windows import WINDOWS, bounds  # noqa: E402

COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]  # reference categorical slots 1-4
VARIANT_COLORS = {"baseline": "#2a78d6", "native": "#1baf7a", "agent": "#eb6834",  # same as plots.py
                  "native-off": "#eda100", "agent-min": "#e87ba4", "native-otelgrpc": "#e87ba4", "native-noexport": "#008300", "agent-noexport": "#4a3aa7"}
INK2, GRID, SURFACE, BAND = "#52514e", "#e4e3df", "#fcfcfb", "#f0efec"
BUCKET = 10
REP_STYLES = ["-", (0, (5, 2)), (0, (1, 1.5))]  # r1, r2, r3


def rep_index(name):
    """'...-r2' -> 1; runs without a repetition suffix -> 0."""
    tail = name.rsplit("-", 1)[-1]
    return int(tail[1:]) - 1 if tail[:1] == "r" and tail[1:].isdigit() else 0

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


def jit_rate(path):
    """jstat -compiler -t: Timestamp Compiled Failed Invalid Time ... -> compile seconds per second."""
    rows = []
    if path.exists():
        for line in path.read_text().splitlines()[1:]:
            p = line.split()
            try:
                rows.append((float(p[0]), float(p[4])))
            except (ValueError, IndexError):
                pass
    return [(b[0], (b[1] - a[1]) / (b[0] - a[0])) for a, b in zip(rows, rows[1:]) if b[0] > a[0]]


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
    args = sys.argv[1:]
    alt = None
    if args[0] == "--window":
        alt = tuple(float(x) for x in args[1].split(","))
        args = args[2:]
    out = Path(args[0])
    runs = [Path(p) for p in args[1:]]
    fig, axes = plt.subplots(4, 1, figsize=(11, 9.6), sharex=True, gridspec_kw={"height_ratios": [3, 2, 2, 1.4]})
    seen_variants, seen_reps, color_of = [], [], {}
    titles = ["App CPU, cores (10 s mean)", "Delivered load, MB/s received by k6 (10 s mean)",
              "App memory, RSS of all processes, MB (10 s mean)", "Host CPU clock, % of base frequency"]
    for ax, t in zip(axes, titles):
        ax.set_title(t)
    for i, d in enumerate(runs):
        run = json.loads((d / "run.json").read_text())
        rows = list(csv.DictReader(open(d / "samples.csv")))
        t0 = run["start_epoch_ms"]
        m0 = (run["load_start_ms"] + run["warmup_s"] * 1000 - t0) / 1000
        m1 = (min(run["load_end_ms"], run["load_start_ms"] + (run["warmup_s"] + run["measure_s"]) * 1000) - t0) / 1000
        end = m1  # data is drawn up to the end of the load
        if alt:
            m0, m1 = alt
        elif WINDOWS:
            a0, a1, _ = bounds(run)
            m0, m1 = (a0 - t0) / 1000, (a1 - t0) / 1000
        variant = run.get("variant")
        c = VARIANT_COLORS.get(variant) or COLORS[i % len(COLORS)]  # colour follows the variant, never the order
        rep = rep_index(d.name)
        ls = REP_STYLES[rep % len(REP_STYLES)]
        lw = 2 if rep == 0 else 1.6
        if variant not in seen_variants:
            seen_variants.append(variant)
            color_of[variant] = c
        if rep not in seen_reps:
            seen_reps.append(rep)
        clip = lambda pts: [(t, v) for t, v in pts if t <= end]  # nothing after the end of the load
        cpu = bucketed(clip(rate(rows, "app_cpu_usec", t0, 1e-6)))
        axes[0].plot(*zip(*cpu), color=c, linewidth=lw, linestyle=ls)
        inside = [v for t, v in cpu if m0 <= t - BUCKET / 2 and t + BUCKET / 2 <= m1]  # complete buckets only
        if inside:
            mean = sum(inside) / len(inside)
            for f in (0.9, 1.1):
                axes[0].hlines(mean * f, m0, m1, colors=c, linestyles=(0, (1, 2)), linewidth=0.9)
        load = bucketed(clip(rate(rows, "k6_rchar", t0, 1 / 1048576)))
        if load:
            axes[1].plot(*zip(*load), color=c, linewidth=lw, linestyle=ls)
        rss = bucketed(clip([((float(r["ts_ms"]) - t0) / 1000, float(r["app_rss_kb"]) / 1024)
                             for r in rows if r.get("app_rss_kb")]))
        if rss:
            axes[2].plot(*zip(*rss), color=c, linewidth=1.3, linestyle=ls)
        hp = bucketed(clip(host(d / "host.csv", t0)))
        if hp:
            axes[3].plot(*zip(*hp), color=c, linewidth=1.3, linestyle=ls)
        if i == 0:
            for ax in axes:
                ax.axvspan(m0, m1, color=BAND, zorder=0)
            axes[0].annotate("analysis window" if (alt or WINDOWS) else "measure window", (m0, 0), xytext=(4, 4), textcoords="offset points",
                             fontsize=8, color=INK2)
    axes[0].set_ylim(bottom=0)
    # one compact legend for the whole figure: variants (colour), repetitions (line style), the ±10 % band
    order = list(VARIANT_COLORS)  # baseline, native, agent - the same order as the other charts
    seen_variants.sort(key=lambda v: order.index(v) if v in order else len(order))
    handles = [Line2D([], [], color=color_of[v], linewidth=2.5, label=v) for v in seen_variants]
    if len(seen_reps) > 1:
        handles += [Line2D([], [], color=INK2, linewidth=1.6, linestyle=REP_STYLES[r % len(REP_STYLES)],
                           label=f"run {r + 1}") for r in sorted(seen_reps)]
    handles.append(Line2D([], [], color=INK2, linewidth=0.9, linestyle=(0, (1, 2)), label="±10 % of CPU mean"))
    fig.legend(handles=handles, loc="upper center", ncol=len(handles), bbox_to_anchor=(0.5, 1.0),
               handlelength=2.6, columnspacing=1.6, fontsize=9)
    axes[-1].set_xlabel("seconds since process start")
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    fig.savefig(out, dpi=120)
    print(f"written {out}")


if __name__ == "__main__":
    main()
