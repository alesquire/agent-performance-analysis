#!/usr/bin/env python3
"""Evidence for the hypothesis "a fixed-size Tomcat pool reduces CPU deviation".

Usage: compare_pool.py <out_dir> <label> <default_run_dir> <fixed_run_dir> [<label> <default> <fixed> ...]

For each pair (same variant, same load, same 900 s + 900 s schedule; only the pool setting differs):
  - CPU in 10 s buckets of the measure window: SD (as % of mean), worst bucket, share within ±10 %, trend
  - CPU per request in 60 s slices: mean, SD, min..max
  - JVM thread count during the measure window
  - correlation between thread count and CPU per request (60 s slices)
  - Brown-Forsythe test (Levene, median-centred) on the relative deviations of the 60 s slices:
    H0 = equal dispersion. 60 s slices are used instead of 10 s buckets because neighbouring 10 s buckets
    are autocorrelated, which would make the test over-confident.
Writes comparison.md, comparison.json and two charts (timeline overlay, dispersion bars).
"""
import csv
import json
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy import stats as sps  # noqa: E402

DEFAULT_C, FIXED_C = "#9a9994", "#2a78d6"  # muted grey = default pool, blue = fixed pool
INK, INK2, GRID, SURFACE, BAND = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#f0efec"
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False,
})


def load(d):
    d = Path(d)
    run = json.loads((d / "run.json").read_text())
    rows = [r for r in csv.DictReader(open(d / "samples.csv")) if r["app_cpu_usec"] and r.get("raw_ms")]
    t0 = run["load_start_ms"] + run["warmup_s"] * 1000
    t1 = min(run["load_end_ms"], run["load_start_ms"] + (run["warmup_s"] + run["measure_s"]) * 1000)
    return run, rows, t0, t1


def slices(rows, t0, t1, seconds, rate):
    """[(uptime_s, cores, cpu_ms_per_req, threads)] for consecutive slices of the measure window."""
    w = [r for r in rows if t0 <= float(r["ts_ms"]) <= t1]
    out, s = [], 0
    for i in range(1, len(w)):
        if (float(w[i]["ts_ms"]) - float(w[s]["ts_ms"])) / 1000 >= seconds:
            dt = (float(w[i]["raw_ms"]) - float(w[s]["raw_ms"])) / 1000
            cores = (float(w[i]["app_cpu_usec"]) - float(w[s]["app_cpu_usec"])) / 1e6 / dt
            thr = statistics.mean(int(r["app_threads"]) for r in w[s:i + 1] if r["app_threads"])
            out.append((float(w[i]["ts_ms"]), cores, cores * 1000 / rate, thr))
            s = i
    return out


def trend_pct(values):
    n = len(values)
    m = statistics.mean(values)
    xm = (n - 1) / 2
    slope = sum((x - xm) * (v - m) for x, v in enumerate(values)) / sum((x - xm) ** 2 for x in range(n))
    return slope * (n - 1) / m * 100


def summarize(d):
    run, rows, t0, t1 = load(d)
    b10 = slices(rows, t0, t1, 10, run["rate"])
    b60 = slices(rows, t0, t1, 60, run["rate"])
    c10 = [x[1] for x in b10]
    m10 = statistics.mean(c10)
    req = [x[2] for x in b60]
    thr = [x[3] for x in b60]
    corr = sps.pearsonr(thr, req)[0] if len(set(thr)) > 1 else float("nan")
    return {
        "run": Path(d).name, "rate": run["rate"], "app_props": run.get("app_props", ""),
        "buckets": len(c10),
        "cpu_cores_mean": round(m10, 3),
        "cpu_sd_pct": round(statistics.pstdev(c10) / m10 * 100, 2),
        "worst_bucket_pct": round(max(abs(v - m10) for v in c10) / m10 * 100, 1),
        "in_band_pct": round(sum(1 for v in c10 if abs(v - m10) / m10 <= 0.10) / len(c10) * 100, 1),
        "trend_pct": round(trend_pct(c10), 1),
        "req_ms_mean": round(statistics.mean(req), 4),
        "req_ms_sd": round(statistics.pstdev(req), 4),
        "req_ms_min": round(min(req), 4), "req_ms_max": round(max(req), 4),
        "threads_min": round(min(thr)), "threads_max": round(max(thr)),
        "corr_threads_cpu": round(corr, 2) if corr == corr else None,
        "_rel60": [(v - statistics.mean(req)) / statistics.mean(req) for v in req],
        "_series": [((t - run["start_epoch_ms"]) / 1000, c) for t, c, _, _ in b10],
        "_measure": ((t0 - run["start_epoch_ms"]) / 1000, (t1 - run["start_epoch_ms"]) / 1000),
    }


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    args = sys.argv[2:]
    pairs = [(args[i], summarize(args[i + 1]), summarize(args[i + 2])) for i in range(0, len(args), 3)]

    lines = ["| Metric | " + " | ".join(f"{lab}: default | {lab}: fixed" for lab, _, _ in pairs) + " |",
             "|---|" + "---|---|" * len(pairs)]
    rows = [
        ("Tomcat/JVM threads in measure window", lambda s: f"{s['threads_min']}–{s['threads_max']}"),
        ("CPU, cores (mean)", lambda s: f"{s['cpu_cores_mean']:.2f}"),
        ("**CPU SD, 10 s buckets (% of mean)**", lambda s: f"**{s['cpu_sd_pct']:.1f}%**"),
        ("Worst 10 s bucket (deviation from mean)", lambda s: f"{s['worst_bucket_pct']:.1f}%"),
        ("10 s buckets within ±10%", lambda s: f"{s['in_band_pct']:.1f}%"),
        ("**Trend across the 15 min window**", lambda s: f"**{s['trend_pct']:+.1f}%**"),
        ("CPU per request, ms (60 s slices: mean ± SD)", lambda s: f"{s['req_ms_mean']:.3f} ± {s['req_ms_sd']:.3f}"),
        ("CPU per request, min..max of 60 s slices", lambda s: f"{s['req_ms_min']:.3f}–{s['req_ms_max']:.3f}"),
        ("Correlation threads ↔ CPU per request", lambda s: "n/a (constant)" if s["corr_threads_cpu"] is None else f"{s['corr_threads_cpu']:+.2f}"),
    ]
    for name, f in rows:
        lines.append(f"| {name} | " + " | ".join(f"{f(d)} | {f(x)}" for _, d, x in pairs) + " |")

    tests = []
    for lab, d, x in pairs:
        bf = sps.levene(d["_rel60"], x["_rel60"], center="median")
        tests.append({"pair": lab, "sd_ratio": round(statistics.pstdev(d["_rel60"]) / statistics.pstdev(x["_rel60"]), 2),
                      "brown_forsythe_W": round(bf.statistic, 2), "p_value": round(bf.pvalue, 4)})
    lines += ["", "Brown–Forsythe test on the relative deviations of the 60 s slices (H0: same dispersion):", "",
              "| Pair | SD ratio default / fixed | W | p |", "|---|---|---|---|"]
    lines += [f"| {t['pair']} | {t['sd_ratio']:.2f} | {t['brown_forsythe_W']:.2f} | {t['p_value']:.4f} |" for t in tests]
    (out / "comparison.md").write_text("\n".join(lines) + "\n")
    (out / "comparison.json").write_text(json.dumps(
        {"pairs": [{"label": lab, "default": {k: v for k, v in d.items() if not k.startswith("_")},
                    "fixed": {k: v for k, v in x.items() if not k.startswith("_")}} for lab, d, x in pairs],
         "tests": tests}, indent=1))

    # Chart 1: CPU over time, default vs fixed, one panel per pair (shared y within a panel only)
    fig, axes = plt.subplots(len(pairs), 1, figsize=(11, 3.2 * len(pairs)), squeeze=False)
    for ax, (lab, d, x) in zip(axes[:, 0], pairs):
        for s, c, name in ((d, DEFAULT_C, "default pool (min-spare 10, max 200)"), (x, FIXED_C, "fixed pool (200/200)")):
            ts, vs = zip(*[(t - s["_measure"][0], v) for t, v in s["_series"]])
            ax.plot(ts, vs, color=c, linewidth=2, label=f"{name}: SD {s['cpu_sd_pct']:.1f}%, trend {s['trend_pct']:+.1f}%")
            m = s["cpu_cores_mean"]
            ax.fill_between([0, max(ts)], m * 0.9, m * 1.1, color=c, alpha=0.08, linewidth=0)
        ax.set_title(f"{lab}: app CPU in the 15-min measure window, cores (10 s buckets; shaded = ±10% of each run's mean)")
        ax.set_ylim(bottom=0)
        ax.legend(loc="lower right")
    axes[-1, 0].set_xlabel("seconds into the measure window")
    fig.tight_layout()
    fig.savefig(out / "pool-timeline.png", dpi=120)

    # Chart 2: dispersion and trend side by side
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    labels = [lab for lab, _, _ in pairs]
    xs = range(len(pairs))
    for ax, key, title in ((axes[0], "cpu_sd_pct", "CPU SD over 10 s buckets, % of mean"),
                           (axes[1], "trend_pct", "|Trend| across the 15-min window, %")):
        dv = [abs(d[key]) for _, d, _ in pairs]
        fv = [abs(x[key]) for _, _, x in pairs]
        bd = ax.bar([i - 0.2 for i in xs], dv, 0.38, color=DEFAULT_C, label="default pool", edgecolor=SURFACE)
        bf_ = ax.bar([i + 0.2 for i in xs], fv, 0.38, color=FIXED_C, label="fixed pool", edgecolor=SURFACE)
        for bars, vals in ((bd, dv), (bf_, fv)):
            for b, v in zip(bars, vals):
                ax.annotate(f"{v:.1f}", (b.get_x() + b.get_width() / 2, v), xytext=(0, 2), textcoords="offset points",
                            ha="center", fontsize=8, color=INK2)
        ax.set_xticks(list(xs), labels)
        ax.set_title(title)
        ax.set_axisbelow(True)
    axes[1].axhline(5, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
    axes[1].annotate("criterion: 5%", (len(pairs) - 0.5, 5), xytext=(0, 3), textcoords="offset points", fontsize=8, color=INK2, ha="right")
    axes[0].legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(out / "pool-dispersion.png", dpi=120)
    print((out / "comparison.md").read_text())


if __name__ == "__main__":
    main()
