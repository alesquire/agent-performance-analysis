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

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ALL_VARIANTS = ["baseline", "agent", "jfr", "agent+jfr"]
VARIANTS = list(ALL_VARIANTS)  # narrowed in main() to the variants present
# Reference categorical palette, slots 1-4 (validated for adjacent pairs in light mode).
COLORS = {"baseline": "#2a78d6", "agent": "#eb6834", "jfr": "#1baf7a", "agent+jfr": "#eda100"}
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


NOISE_NOTE = ("Bars = mean over the 15-min measure window (mean over runs when repeated); whiskers = ±1 SD: "
              "between runs when repeated, otherwise inside the run "
              "(CPU: 60 s slices, RSS: 1 s samples, latency: 60 s k6 windows). "
              "Bars whose whiskers overlap differ by less than the run's own noise.")


def grouped_bars(ax, results, key, rates, fmt="{:.1f}", label_variants=("baseline", "agent")):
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
        if v in label_variants:
            for b, y, e in zip(bars, ys, hi):
                ax.annotate(fmt.format(y), (b.get_x() + b.get_width() / 2, y + e), xytext=(0, 2),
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
    note(fig, "Bars = latency percentile over the whole 15-min measure window; whiskers = best .. worst 60 s k6 window "
              "(latency is skewed, so a range is shown instead of ±SD).")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "01-latency.png", dpi=130)


def fig_cpu(results, rates, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    grouped_bars(axes[0], results, "app_cpu_cores", rates, "{:.2f}")
    axes[0].set_title("App CPU, cores (of 4)")
    grouped_bars(axes[1], results, "cpu_ms_per_req", rates, "{:.2f}")
    axes[1].set_title("CPU time per request, ms")
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    note(fig)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "02-cpu.png", dpi=130)


def fig_memory(results, rates, out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    grouped_bars(axes[0], results, "rss_avg_mb", rates, "{:.0f}")
    axes[0].set_title("Resident memory (RSS) avg, MB")
    grouped_bars(axes[1], results, "gc_committed_mb", rates, "{:.0f}")
    axes[1].set_title("GC committed memory avg, MB")
    axes[0].legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.1))
    fig.tight_layout()
    note(fig, "Bars = mean over the measure window; RSS whiskers = ±1 SD of 1 s samples inside the run. GC committed = runtime counter, mean over the measure window (no whisker).")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "03-memory.png", dpi=130)


def fig_startup(results, out):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, (key, title, scale) in zip(axes, [("startup_ready_ms", "Time to first request, s", 1e-3),
                                              ("startup_cpu_s", "CPU used during startup, s", 1),
                                              ("startup_classes", "Assemblies mapped at ready", 1)]):
        vals, errs = [], []
        for v in VARIANTS:
            xs = [r[key] * scale for r in results if r["variant"] == v and r.get(key) is not None]
            vals.append(sum(xs) / len(xs) if xs else 0)
            errs.append(statistics.pstdev(xs) if len(xs) >= 2 else 0)
        bars = ax.bar(VARIANTS, vals, 0.6, color=[COLORS[v] for v in VARIANTS], edgecolor=SURFACE)
        ax.errorbar(range(len(VARIANTS)), vals, yerr=errs, fmt="none", ecolor=INK, elinewidth=1, capsize=3, zorder=3)
        for b, y, e in zip(bars, vals, errs):
            ax.annotate(f"{y:,.2f}" if y < 10 else (f"{y:,.1f}" if y < 1000 else f"{y:,.0f}"), (b.get_x() + b.get_width() / 2, y + e),
                        xytext=(0, 2), textcoords="offset points", ha="center", fontsize=8, color=INK2)
        ax.set_title(title)
        ax.set_axisbelow(True)
    n = max(sum(1 for r in results if r["variant"] == v) for v in VARIANTS)
    note(fig, f"Bars = mean of the {n} startups per variant (one per run); whiskers = ±1 SD across those runs.")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out / "04-startup.png", dpi=130)


def fig_timeline(matrix, results, rate, out):
    """App CPU cores over time since app start, one line per variant, at one load level."""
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
    ax.set_xlabel("seconds since app launch")
    ax.legend(ncol=4, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "05-cpu-timeline.png", dpi=130)


def fig_overhead(results, rates, out):
    """Agent overhead vs baseline as a function of request rate: line charts, one panel per unit.
    CPU and latency in % of baseline, memory in absolute MB. Whiskers = combined ±1 SD of the two variants
    (between-run SD where runs were repeated, otherwise within-run SD), converted to the panel's unit."""
    def pair(rate):
        b = next((r for r in results if r["target_rps"] == rate and r["variant"] == "baseline"), None)
        a = next((r for r in results if r["target_rps"] == rate and r["variant"] == "agent"), None)
        return b, a

    def series(key, pct):
        xs, ys, es = [], [], []
        for rate in rates:
            b, a = pair(rate)
            if not (b and a) or b.get(key) is None or a.get(key) is None:
                continue
            d = a[key] - b[key]
            e = ((a.get(f"{key}_sd") or 0) ** 2 + (b.get(f"{key}_sd") or 0) ** 2) ** 0.5
            xs.append(rate)
            ys.append(d / b[key] * 100 if pct else d)
            es.append(e / b[key] * 100 if pct else e)
        return xs, ys, es

    palette = ["#2a78d6", "#eb6834", "#1baf7a"]  # categorical slots 1-3 (validated all-pairs)
    panels = [
        ("CPU per request: agent vs baseline, %", True, [("cpu_ms_per_req", "CPU per request")], "{:+.1f}%"),
        ("Latency: agent vs baseline, %", True,
         [("lat_p50_ms", "p50"), ("lat_p90_ms", "p90"), ("lat_p99_ms", "p99")], "{:+.0f}%"),
        ("Memory: agent minus baseline, MB", False,
         [("rss_avg_mb", "RSS (whole process)"), ("gc_committed_mb", "GC committed")], "{:+.0f}"),
    ]
    legend_loc = {1: "upper left", 2: "center right"}
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
    for idx, (ax, (title, pct, keys, fmt)) in enumerate(zip(axes, panels)):
        for (key, label), c in zip(keys, palette):
            xs, ys, es = series(key, pct)
            if not xs:
                continue
            ax.errorbar(xs, ys, yerr=es, color=c, linewidth=2, marker="o", markersize=7,
                        markeredgecolor=SURFACE, markeredgewidth=1.5, capsize=3, elinewidth=1, label=label)
            for x, y in zip(xs, ys):
                # Lines in one panel can cross: order the labels at this x by value (highest label on top),
                # instead of a fixed offset per series.
                if len(keys) > 1:
                    vals = sorted((v for k, _ in keys for xx, v in zip(*series(k, pct)[:2]) if xx == x), reverse=True)
                    rank = vals.index(y) if y in vals else 0
                    dy = {0: 9, 1: -1, 2: -11}.get(rank, 4) if len(vals) == 3 else {0: 7, 1: -7}.get(rank, 4)
                    xy_off = (8, dy)
                else:
                    xy_off = (8, 4)
                ax.annotate(fmt.format(y), (x, y), xytext=xy_off, textcoords="offset points",
                            fontsize=8, color=INK2, va="center")
        ax.set_title(title)
        ax.set_xticks(rates, [f"{r:,} req/s" for r in rates])
        ax.set_xlim(min(rates) - 600, max(rates) + 900)
        ax.axhline(0, color=GRID, linewidth=1)
        ax.set_ylim(bottom=min(0, ax.get_ylim()[0]))
        ax.set_xlabel("request rate")
        ax.set_axisbelow(True)
        if len(keys) > 1:
            ax.legend(loc=legend_loc.get(idx, "best"))
    note(fig, "Agent overhead at the same request rate. Whiskers = combined ±1 SD of baseline and agent "
              "(between runs where repeated, otherwise inside the run).")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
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
    fig_startup(runs, out)                                                   # every startup is one sample
    if {"baseline", "agent"} <= set(VARIANTS):
        fig_overhead(results, rates, out)
    fig_timeline(matrix, runs, rates[len(rates) // 2], out)
    print(f"charts written to {out}")


if __name__ == "__main__":
    main()
