#!/usr/bin/env python3
"""Cross-runtime summary chart for summary.md: overhead vs load for every traced variant of tasks 02-06.

  summary_chart.py <repo root>   ->  results/summary/overhead-all-runtimes.png

Data: each task's analysis periods (stable/summary.json; .NET: raw/final/summary.json, repetitions averaged).
x = load in % of the untraced service's capacity (Go eBPF 20 / 30 / 40%: it saturates at 60%; Python: % of the
agent's capacity). Overhead = variant - baseline at the same request rate.
  CPU   CPU per request, % (Go eBPF: service + Beyla's process)
  RAM   MB (Java / Go / .NET: RSS; Python: sum of PSS of master + workers; Go eBPF: RSS + Beyla's cgroup)
  p50 / p99 latency, %
Legend: long line samples (handlelength), so that solid (native / eBPF) and dashed (agent) lines can be told apart.
"""
import json
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(sys.argv[1])
R = ROOT / "results"
OUT = R / "summary"

SOURCES = {  # runtime: (summary.json, {rate: load %}, RAM key)
    "Java": (R / "03-java-native/raw/final/stable/summary.json", {1720: 20, 3440: 40, 5160: 60}, "rss_avg_mb"),
    "Go": (R / "04-golang/raw/final/stable/summary.json", {7800: 20, 15600: 40, 23400: 60}, "rss_avg_mb"),
    "Go eBPF": (R / "06-golang-ebpf/raw/all/stable/summary.json", {7800: 20, 11700: 30, 15600: 40}, "total_mem_mb"),
    ".NET": (R / "02-dontet/raw/final/summary.json", {1200: 20, 2400: 40, 3600: 60}, "rss_avg_mb"),
    "Python": (R / "05-python/raw/final/stable/summary.json", {368: 20, 736: 40, 1104: 60}, "pss_avg_mb"),
}
# (runtime, variant, label, colour, linestyle)
SERIES = [
    ("Java", "native", "Java native", "#2a78d6", "-"), ("Java", "agent", "Java agent", "#2a78d6", "--"),
    ("Go", "native", "Go native", "#1baf7a", "-"), ("Go", "agent", "Go agent", "#1baf7a", "--"),
    ("Go eBPF", "ebpf", "Go eBPF (Beyla)", "#eb6834", "-"),
    (".NET", "agent", ".NET agent", "#8a5cd6", "--"),
    ("Python", "native", "Python native", "#c98900", "-"), ("Python", "agent", "Python agent", "#c98900", "--"),
]
PANELS = [("cpu_ms_per_req", "CPU per request vs baseline, %", "pct", "linear"),
          (None, "RAM vs baseline, MB", "abs", "linear"),
          ("lat_p50_ms", "Latency p50 vs baseline, %", "pct", "linear"),
          ("lat_p99_ms", "Latency p99 vs baseline, %", "pct", "linear")]


def load(rt):
    path, levels, ram = SOURCES[rt]
    rows = json.loads(path.read_text())
    out = {}
    for r in rows:
        if r["target_rps"] in levels:
            out.setdefault((r["variant"], levels[r["target_rps"]]), []).append(r)
    return out, ram


fig, axes = plt.subplots(2, 2, figsize=(14, 9.4))
table = {}
for rt, v, lab, col, ls in SERIES:
    data, ramkey = load(rt)
    pts = []
    for (vv, lvl), rs in sorted(data.items(), key=lambda kv: kv[0][1]):
        if vv != v or ("baseline", lvl) not in data:
            continue
        b = data[("baseline", lvl)]
        m = lambda rows, k: statistics.mean(x[k] for x in rows)  # noqa: E731
        pts.append((lvl, {
            "cpu_ms_per_req": (m(rs, "total_cpu_ms_per_req" if rt == "Go eBPF" else "cpu_ms_per_req") / m(b, "cpu_ms_per_req") - 1) * 100,
            "ram": m(rs, ramkey) - m(b, "rss_avg_mb" if rt == "Go eBPF" else ramkey),
            "lat_p50_ms": (m(rs, "lat_p50_ms") / m(b, "lat_p50_ms") - 1) * 100,
            "lat_p99_ms": (m(rs, "lat_p99_ms") / m(b, "lat_p99_ms") - 1) * 100,
        }))
    table[lab] = pts
    for ax, (key, title, kind, scale) in zip(axes.flat, PANELS):
        k = key or "ram"
        xs, ys = [p[0] for p in pts], [p[1][k] for p in pts]
        ax.plot(xs, ys, ls, color=col, lw=2, marker="o", ms=6, label=lab)
        ax.annotate(f"{ys[-1]:+.0f}" + ("%" if kind == "pct" else ""), (xs[-1], ys[-1]), xytext=(5, 0),
                    textcoords="offset points", va="center", fontsize=8, color="#52514e")
for ax, (key, title, kind, scale) in zip(axes.flat, PANELS):
    ax.set_title(title, fontsize=11, loc="left")
    ax.set_yscale(scale)
    ax.set_xticks([20, 30, 40, 60], ["20%", "30%", "40%", "60%"])
    ax.set_xlim(16, 66)
    ax.set_xlabel("load, % of the untraced service's capacity")
    ax.grid(axis="y", color="#e4e3df")
    ax.spines[["top", "right"]].set_visible(False)
    if scale == "linear":
        ax.axhline(0, color="#52514e", lw=0.8)
h, lb = axes.flat[0].get_legend_handles_labels()
# long line samples: a dashed line needs ~4 dash periods in the legend to be told apart from a solid one
fig.legend(h, lb, loc="upper center", ncol=4, fontsize=10, frameon=False, bbox_to_anchor=(0.5, 1.0), handlelength=6, columnspacing=2.5)
fig.text(0.01, 0.01, "Variant minus baseline at the same request rate, analysis periods of tasks 02–06. Solid: native (OpenTelemetry in the code) "
         "or eBPF; dashed: agent. Go eBPF: service + Beyla (CPU, RAM incl. its ~245 MB of BPF maps); 20 / 30 / 40% because it saturates at 60%. "
         "Python RAM: Σ PSS of master + 4 workers; Python load in % of the agent's capacity.", fontsize=8, color="#52514e", wrap=True)
fig.tight_layout(rect=(0, 0.04, 1, 0.92))
fig.savefig(OUT / "overhead-all-runtimes.png", dpi=120)
(OUT / "overhead-all-runtimes.json").write_text(json.dumps(table, indent=1))
for lab, pts in table.items():
    print(lab, [(l, {k: round(v, 1) for k, v in d.items()}) for l, d in pts])
