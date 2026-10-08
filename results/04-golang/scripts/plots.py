#!/usr/bin/env python3
"""Charts for results.md from a run-matrix directory (after analyze.py produced summary.json).

Usage: plots.py <matrix_dir> <charts_out_dir>
"""
import csv
import json
import statistics
import sys
from pathlib import Path

import matplotlib

from windows import WINDOWS, bounds

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ALL_VARIANTS = ["baseline", "native-off", "native", "native-otelgrpc", "native-noexport", "agent", "agent-off", "agent-noexport"]
VARIANTS = list(ALL_VARIANTS)  # narrowed in main() to the variants present
# Reference categorical palette, slots 1-3 (validated all-pairs in light mode): baseline blue, agent orange
# (as in tasks 01 and 03), native green.
COLORS = {"baseline": "#2a78d6", "agent": "#eb6834", "native": "#1baf7a", "native-off": "#eda100",
          # diagnostic variants: categorical slots 5-7 of the reference palette (direct labels on every bar)
          "agent-off": "#e87ba4", "native-otelgrpc": "#e87ba4", "native-noexport": "#008300", "agent-noexport": "#4a3aa7"}
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

plt.rcParams.update({
    "legend.handlelength": 5,  # long line samples: solid vs dashed must be distinguishable in the legend
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False,
})


# With ANALYSIS_WINDOWS (windows.py) every value comes from one 5-min analysis period per load level, one run per
# variant: captions say so instead of describing the whole measure window.
PERIOD = ("one 5-min analysis period per load level (one run per variant)" if WINDOWS else
          "the 15-min measure window (mean over runs when repeated)")
SPREAD = ("inside the period" if WINDOWS else "between runs when repeated, otherwise inside the run")
NOISE_NOTE = (f"Bars = mean over {PERIOD}; whiskers = ±1 SD {SPREAD} "
              "(CPU: 60 s slices, RSS: 1 s samples, latency: 60 s k6 windows). "
              "Bars whose whiskers overlap differ by less than the run's own noise.")


def grouped_bars(ax, results, key, rates, fmt="{:.1f}", label_variants=None):
    """Grouped bars per load level; whiskers from the '<key>_sd' field when the run has one."""
    width = 0.8 / len(VARIANTS)
    for i, v in enumerate(VARIANTS):
        xs, ys, lo, hi = [], [], [], []
        for j, rate in enumerate(rates):
            r = next((r for r in results if r["target_rps"] == rate and r["variant"] == v), None)
            if r and r.get(key) is not None:
                xs.append(j + (i - (len(VARIANTS) - 1) / 2) * width)
                ys.append(r[key])
                if r.get(f"{key}_lo") is not None:            # asymmetric: best .. worst window
                    lo.append(max(0.0, r[key] - r[f"{key}_lo"]))
                    hi.append(max(0.0, r[f"{key}_hi"] - r[key]))
                else:                                          # symmetric: ±1 SD
                    e = r.get(f"{key}_sd") or 0
                    lo.append(min(e, r[key]))
                    hi.append(e)
        bars = ax.bar(xs, ys, width * 0.9, color=COLORS[v], label=v, edgecolor=SURFACE, linewidth=1)
        if any(lo) or any(hi):
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt="none", ecolor=INK, elinewidth=1, capsize=2.5, capthick=1, zorder=3)
        if label_variants is None or v in label_variants:
            for b, y, h in zip(bars, ys, hi):
                ax.annotate(fmt.format(y), (b.get_x() + b.get_width() / 2, y + h), xytext=(0, 2),
                            textcoords="offset points", ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_xticks(range(len(rates)), [f"{r} req/s" for r in rates])
    ax.set_axisbelow(True)


def note(fig, text=NOISE_NOTE):
    fig.text(0.01, 0.01, text, fontsize=7.5, color=INK2, ha="left", va="bottom", wrap=True)


def fig_latency(results, rates, out):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, (key, title) in zip(axes, [("lat_p50_ms", "Latency p50, ms"), ("lat_p90_ms", "Latency p90, ms"),
                                       ("lat_p99_ms", "Latency p99, ms")]):
        grouped_bars(ax, results, key, rates, "{:.2f}")
        ax.set_title(title)
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    note(fig, (f"Bars = latency percentile over {PERIOD} (mean of the per-minute k6 percentiles)" if WINDOWS else
               "Bars = latency percentile over the whole 15-min measure window")
         + "; whiskers = best .. worst 60 s k6 window (latency is skewed, so a range is shown instead of ±SD).")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "01-latency.png", dpi=130)


def fig_cpu(results, rates, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    grouped_bars(axes[0], results, "app_cpu_cores", rates, "{:.2f}")
    axes[0].set_title("App CPU, cores (of 4)")
    grouped_bars(axes[1], results, "cpu_ms_per_req", rates, "{:.3f}")
    axes[1].set_title("CPU time per request, ms")
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    note(fig)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "02-cpu.png", dpi=130)


def fig_memory(results, rates, out):
    """Total process memory (RSS), the Go live heap after GC, and the mapped binary (file-backed pages)."""
    panels = [("rss_avg_mb", "Total memory (RSS), MB", "{:.1f}"),
              ("live_heap_mb", "Go live heap after GC, MB", "{:.2f}"),
              ("file_mapped_mb", "Mapped binary (file-backed RSS), MB", "{:.1f}")]
    fig, axes = plt.subplots(1, len(panels), figsize=(16, 4.4))
    for ax, (key, title, fmt) in zip(axes, panels):
        grouped_bars(ax, results, key, rates, fmt)
        ax.set_title(title)
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    note(fig, f"Bars = mean over {PERIOD}. Whiskers: RSS = ±1 SD of 1 s samples {SPREAD}; live heap = ±1 SD over the "
              "GC cycles in the period (gctrace); mapped binary (end-of-run reading) = ±1 SD across the variant's analysed runs.")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "03-memory.png", dpi=130)


def fig_memory_breakdown(results, rates, out):
    """What total memory (RSS) consists of, per load level and variant: the mapped binary (file-backed, end of run),
    the Go heap (heap goal = the size the heap grows to between GCs) and the rest (goroutine stacks, runtime metadata,
    GC structures, buffers) = RSS - binary - heap goal. Labels give the total RSS."""
    parts = [("file_mapped_mb", "Mapped binary", "#7f7e79"),
             ("heap_goal_mb", "Go heap (heap goal)", "#a6a59f"),
             ("rest", "Rest: goroutine stacks, runtime, GC structures, buffers", "#e6e5e1")]
    if not all(r.get("file_mapped_mb") is not None and r.get("heap_goal_mb") is not None for r in results):
        return
    fig, ax = plt.subplots(figsize=(13, 5.2))
    width = 0.8 / len(VARIANTS)
    top = 0.0
    for i, v in enumerate(VARIANTS):
        for j, rate in enumerate(rates):
            r = next((x for x in results if x["target_rps"] == rate and x["variant"] == v), None)
            if not r:
                continue
            x = j + (i - (len(VARIANTS) - 1) / 2) * width
            vals = {k: r[k] for k, _, _ in parts[:2]}
            vals["rest"] = max(0.0, r["rss_avg_mb"] - sum(vals.values()))
            bottom = 0.0
            for key, label, color in parts:
                ax.bar(x, vals[key], width * 0.9, bottom=bottom, color=color, edgecolor=SURFACE, linewidth=0.8,
                       label=label if (i == 0 and j == 0) else None)
                bottom += vals[key]
            e = r.get("rss_avg_mb_sd") or 0
            ax.errorbar([x], [bottom], yerr=[[e], [e]], fmt="none", ecolor=INK, elinewidth=1, capsize=2.5, zorder=3)
            ax.plot([x - width * 0.45, x + width * 0.45], [bottom, bottom], color=COLORS[v], linewidth=3,
                    label=v if j == 0 else None, zorder=4)
            ax.annotate(f"RSS {r['rss_avg_mb']:.1f}", (x, bottom + e), xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=7, color=INK2)
            top = max(top, bottom)
    ax.set_xticks(range(len(rates)), [f"{r} req/s" for r in rates])
    ax.set_ylim(0, top * 1.2)
    ax.set_title("Total memory (RSS): what it consists of, MB")
    ax.set_axisbelow(True)
    ax.legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.08), fontsize=8)
    fig.tight_layout()
    note(fig, f"Bars = RSS over {PERIOD}, split into the mapped binary (end-of-run smaps), the Go heap goal (mean over the "
              "GC cycles) and the remainder; baseline / native / agent left to right, coloured line = the variant's total; "
              "whisker = ±1 SD of the 1 s RSS samples.")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out / "07-memory-breakdown.png", dpi=130)


def fig_startup(results, out):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, (key, title, scale) in zip(axes, [("startup_ready_ms", "Time to first response, ms", 1),
                                              ("startup_cpu_ms", "CPU used during startup, ms", 1),
                                              ("startup_rss_mb", "RSS at first response, MB", 1)]):
        vals, errs = [], []
        for v in VARIANTS:
            xs = [r[key] * scale for r in results if r["variant"] == v and r.get(key) is not None]
            vals.append(sum(xs) / len(xs) if xs else 0)
            errs.append(statistics.pstdev(xs) if len(xs) >= 2 else 0)
        bars = ax.bar(VARIANTS, vals, 0.6, color=[COLORS[v] for v in VARIANTS], edgecolor=SURFACE)
        if len(VARIANTS) > 3:  # long diagnostic variant names
            ax.tick_params(axis="x", labelrotation=25)
        ax.errorbar(range(len(VARIANTS)), vals, yerr=errs, fmt="none", ecolor=INK, elinewidth=1, capsize=3, zorder=3)
        for b, y, e in zip(bars, vals, errs):
            ax.annotate(f"{y:,.1f}" if y < 1000 else f"{y:,.0f}", (b.get_x() + b.get_width() / 2, y + e),
                        xytext=(0, 2), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        ax.set_title(title)
        ax.set_axisbelow(True)
    n = max(sum(1 for r in results if r["variant"] == v) for v in VARIANTS)
    note(fig, f"Bars = mean of the {n} startups per variant (one per run); whiskers = ±1 SD across those runs.")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out / "04-startup.png", dpi=130)


def fig_timeline(matrix, results, rate, out):
    """App CPU cores over time since process start, one line per variant, at one load level."""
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
        t0, t1, _ = bounds(run)
        span = ((t0 - run["start_epoch_ms"]) / 1000, (t1 - run["start_epoch_ms"]) / 1000)
    if WINDOWS:  # the analysis window of this level (windows.py), as a shaded band
        ax.axvspan(*span, color="#f0efec", zorder=0)
        ax.annotate("analysis window", (span[0], ax.get_ylim()[1]), xytext=(4, -12), textcoords="offset points",
                    fontsize=8, color=INK2)
    else:
        ax.axvline(warm_end, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
        ax.annotate("measure window →", (warm_end, ax.get_ylim()[1]), xytext=(4, -12), textcoords="offset points",
                    fontsize=8, color=INK2)
    ax.set_title(f"App CPU over time at {rate} req/s, cores (10 s moving average)")
    ax.set_xlabel("seconds since process start")
    ax.legend(ncol=4, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "05-cpu-timeline.png", dpi=130)


def fig_overhead(results, rates, out):
    """Overhead of each traced variant (native, agent) vs baseline as a function of request rate.
    One panel per metric, one line per variant (variant colours as in the other charts). CPU and latency in % of
    baseline, memory in absolute MB. Whiskers = combined ±1 SD of the variant and baseline (between-run SD where
    runs were repeated, otherwise within-run SD), converted to the panel's unit."""
    def get(rate, v):
        return next((r for r in results if r["target_rps"] == rate and r["variant"] == v), None)

    def series(variant, key, pct):
        xs, ys, es = [], [], []
        for rate in rates:
            b, a = get(rate, "baseline"), get(rate, variant)
            if not (b and a) or b.get(key) is None or a.get(key) is None:
                continue
            d = a[key] - b[key]
            e = ((a.get(f"{key}_sd") or 0) ** 2 + (b.get(f"{key}_sd") or 0) ** 2) ** 0.5
            xs.append(rate)
            ys.append(d / b[key] * 100 if pct else d)
            es.append(e / b[key] * 100 if pct else e)
        return xs, ys, es

    traced = [v for v in VARIANTS if v != "baseline"]
    panels = [
        ("CPU per request vs baseline, %", "cpu_ms_per_req", True, "{:+.1f}%"),
        ("Latency p50 vs baseline, %", "lat_p50_ms", True, "{:+.0f}%"),
        ("Latency p99 vs baseline, %", "lat_p99_ms", True, "{:+.0f}%"),
        ("Memory: RSS minus baseline, MB", "rss_avg_mb", False, "{:+.1f}"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    axes = axes.flatten()
    for ax, (title, key, pct, fmt) in zip(axes, panels):
        pts, errs = {}, {}
        for v in traced:
            xs, ys, es = series(v, key, pct)
            if not xs:
                continue
            ax.errorbar(xs, ys, yerr=es, color=COLORS[v], linewidth=2, marker="o", markersize=7,
                        markeredgecolor=SURFACE, markeredgewidth=1.5, capsize=3, elinewidth=1, label=v)
            pts[v] = dict(zip(xs, ys))
            errs[v] = dict(zip(xs, es))
        # value labels beside the points, never on the (vertical) whiskers: first traced variant to the left,
        # second to the right; if the two values are close, nudge them apart vertically as well
        for i, (v, p) in enumerate(pts.items()):
            side = -1 if i == 0 else 1
            for x, y in p.items():
                other = [q[x] for w, q in pts.items() if w != v and x in q]
                dy = 0
                if other:
                    span = max(abs(y), abs(other[0]), 1e-9)
                    if abs(y - other[0]) / span < 0.25:
                        dy = 6 if y >= other[0] else -6
                e = errs[v].get(x, 0)  # the point's tolerance, same unit as the panel
                ax.annotate(fmt.format(y), (x, y), xytext=(side * 9, dy), textcoords="offset points",
                            fontsize=8, color=INK2, ha="right" if side < 0 else "left", va="center", zorder=5,
                            bbox=dict(boxstyle="round,pad=0.15", fc=SURFACE, ec="none", alpha=0.9))
        ax.set_title(title)
        ax.set_xticks(rates, [f"{r:,}" for r in rates])
        pad = 0.08 * max(rates)
        ax.set_xlim(min(rates) - pad, max(rates) + pad)
        ax.axhline(0, color=GRID, linewidth=1)
        lo, hi = ax.get_ylim()
        ax.set_ylim(min(0, lo), hi + (hi - min(0, lo)) * 0.08)
        ax.set_xlabel("request rate, req/s")
        ax.set_axisbelow(True)
    # one legend for the figure, outside the plot areas (in-panel legends covered points and whiskers)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=len(labels), bbox_to_anchor=(0.5, 1.0))
    note(fig, f"Overhead at the same request rate, over {PERIOD}. Whiskers = combined ±1 SD of the variant and "
              f"baseline, {SPREAD}. Memory = RSS of the whole process.")
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(out / "06-overhead-vs-rate.png", dpi=130)


def main():
    matrix, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    runs = json.loads((matrix / "summary.json").read_text())                 # one record per run
    agg_path = matrix / "summary-agg.json"                                   # one per level + variant (means, between-run SD)
    results = json.loads(agg_path.read_text()) if agg_path.exists() else runs
    VARIANTS[:] = [v for v in ALL_VARIANTS if any(r["variant"] == v for r in runs)]
    rates = sorted({r["target_rps"] for r in results})
    fig_latency(results, rates, out)
    fig_cpu(results, rates, out)
    fig_memory(results, rates, out)
    fig_memory_breakdown(results, rates, out)
    fig_startup(runs, out)                                                   # every startup is one sample
    if "baseline" in VARIANTS and len(VARIANTS) > 1:
        fig_overhead(results, rates, out)
    fig_timeline(matrix, runs, rates[len(rates) // 2], out)
    print(f"charts written to {out}")


if __name__ == "__main__":
    main()
