#!/usr/bin/env python3
"""Charts for results.md from a run-matrix directory (after analyze.py produced summary.json).

Usage: plots.py <matrix_dir> <charts_out_dir>
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

VARIANTS = ["baseline", "agent", "jfr", "agent+jfr"]
# Reference categorical palette, slots 1-4 (validated for adjacent pairs in light mode).
COLORS = {"baseline": "#2a78d6", "agent": "#eb6834", "jfr": "#1baf7a", "agent+jfr": "#eda100"}
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False,
})


def grouped_bars(ax, results, key, rates, fmt="{:.1f}", label_variants=("baseline", "agent")):
    width = 0.8 / len(VARIANTS)
    for i, v in enumerate(VARIANTS):
        xs, ys = [], []
        for j, rate in enumerate(rates):
            r = next((r for r in results if r["target_rps"] == rate and r["variant"] == v), None)
            if r and r.get(key) is not None:
                xs.append(j + (i - 1.5) * width)
                ys.append(r[key])
        bars = ax.bar(xs, ys, width * 0.9, color=COLORS[v], label=v, edgecolor=SURFACE, linewidth=1)
        if v in label_variants:
            for b, y in zip(bars, ys):
                ax.annotate(fmt.format(y), (b.get_x() + b.get_width() / 2, y), xytext=(0, 2),
                            textcoords="offset points", ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_xticks(range(len(rates)), [f"{r} req/s" for r in rates])
    ax.set_axisbelow(True)


def fig_latency(results, rates, out):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, (key, title) in zip(axes, [("lat_p50_ms", "Latency p50, ms"), ("lat_p99_ms", "Latency p99, ms"),
                                       ("lat_p999_ms", "Latency p99.9, ms")]):
        grouped_bars(ax, results, key, rates, "{:.2f}")
        ax.set_title(title)
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    fig.savefig(out / "01-latency.png", dpi=130)


def fig_cpu(results, rates, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    grouped_bars(axes[0], results, "app_cpu_cores", rates, "{:.2f}")
    axes[0].set_title("App CPU, cores (of 4)")
    grouped_bars(axes[1], results, "cpu_ms_per_req", rates, "{:.2f}")
    axes[1].set_title("CPU time per request, ms")
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    fig.savefig(out / "02-cpu.png", dpi=130)


def fig_memory(results, rates, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    grouped_bars(axes[0], results, "rss_avg_mb", rates, "{:.0f}")
    axes[0].set_title("Resident memory (RSS) avg, MB")
    grouped_bars(axes[1], results, "metaspace_used_mb", rates, "{:.0f}")
    axes[1].set_title("Metaspace used, MB")
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    fig.savefig(out / "03-memory.png", dpi=130)


def fig_startup(results, out):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, (key, title, scale) in zip(axes, [("startup_ready_ms", "Time to first request, s", 1e-3),
                                              ("startup_cpu_s", "CPU used during startup, s", 1),
                                              ("startup_classes", "Classes loaded at ready", 1)]):
        vals = []
        for v in VARIANTS:
            xs = [r[key] * scale for r in results if r["variant"] == v and r.get(key) is not None]
            vals.append(sum(xs) / len(xs) if xs else 0)
        bars = ax.bar(VARIANTS, vals, 0.6, color=[COLORS[v] for v in VARIANTS], edgecolor=SURFACE)
        for b, y in zip(bars, vals):
            ax.annotate(f"{y:,.1f}" if y < 1000 else f"{y:,.0f}", (b.get_x() + b.get_width() / 2, y),
                        xytext=(0, 2), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        ax.set_title(title)
        ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out / "04-startup.png", dpi=130)


def fig_timeline(matrix, results, rate, out):
    """App CPU cores over time since JVM start, one line per variant, at one load level."""
    fig, ax = plt.subplots(figsize=(11, 4))
    for v in VARIANTS:
        r = next((r for r in results if r["target_rps"] == rate and r["variant"] == v), None)
        if not r:
            continue
        run = json.loads((matrix / r["run"] / "run.json").read_text())
        with open(matrix / r["run"] / "samples.csv") as f:
            rows = [x for x in csv.DictReader(f) if x["app_cpu_usec"]]
        ts, cores = [], []
        for a, b in zip(rows, rows[1:]):
            tk = "raw_ms" if a.get("raw_ms") else "ts_ms"  # raw clock: WSL wall clock is stepped/slewed
            dt = (float(b[tk]) - float(a[tk])) / 1000
            if dt <= 0:
                continue
            ts.append((float(b["ts_ms"]) - run["start_epoch_ms"]) / 1000)
            cores.append((float(b["app_cpu_usec"]) - float(a["app_cpu_usec"])) / 1e6 / dt)
        # 10 s moving average keeps the line readable
        k = 10
        smooth = [sum(cores[max(0, i - k + 1):i + 1]) / len(cores[max(0, i - k + 1):i + 1]) for i in range(len(cores))]
        ax.plot(ts, smooth, color=COLORS[v], linewidth=2, label=v)
        warm_end = (run["load_start_ms"] - run["start_epoch_ms"]) / 1000 + run["warmup_s"]
    ax.axvline(warm_end, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate("measure window →", (warm_end, ax.get_ylim()[1]), xytext=(4, -12), textcoords="offset points",
                fontsize=8, color=INK2)
    ax.set_title(f"App CPU over time at {rate} req/s, cores (10 s moving average)")
    ax.set_xlabel("seconds since JVM launch")
    ax.legend(ncol=4, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "05-cpu-timeline.png", dpi=130)


def main():
    matrix, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    results = json.loads((matrix / "summary.json").read_text())
    rates = sorted({r["target_rps"] for r in results})
    fig_latency(results, rates, out)
    fig_cpu(results, rates, out)
    fig_memory(results, rates, out)
    fig_startup(results, out)
    fig_timeline(matrix, results, rates[len(rates) // 2], out)
    print(f"charts written to {out}")


if __name__ == "__main__":
    main()
