"""Picture: what the index rows of the series A and B look like, one coloured strip per row. Writes images/index-rows.png"""
import os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = {"kind": "#9aa0a6", "date": "#f2b36d", "id": "#7fc97f", "text": "#8fb8e8", "tsid": "#c4a3e0"}
NAME = "http_requests  env=prod  pod=pod-1"
# (group, kind, [(type, text)], used to)
ROWS = [
    ("once per series", "3", [("id", "MetricID 1"), ("text", NAME)], "number to name"),
    ("once per series", "2", [("id", "MetricID 1"), ("tsid", "TSID of A")], "number to sample blocks"),
    ("once per series", "1", [("text", "http_requests"), ("id", "MetricIDs 1, 2")], "all series of this metric"),
    ("once per series", "1", [("text", "env=prod"), ("id", "MetricIDs 1, 2")], "all series with env=prod"),
    ("once per series", "1", [("text", "pod=pod-1"), ("id", "MetricID 1")], "all series with pod=pod-1"),
    ("every day", "5", [("date", "day"), ("id", "MetricID 1")], "series active that day"),
    ("every day", "7", [("date", "day"), ("text", NAME), ("tsid", "TSID of A")], "name to TSID when a sample arrives"),
    ("every day", "6", [("date", "day"), ("text", "env=prod"), ("id", "MetricIDs 1, 2")], "series with env=prod that day"),
    ("every day", "6", [("date", "day"), ("text", "pod=pod-1"), ("id", "MetricID 1")], "series with pod=pod-1 that day"),
]
W = {"kind": 0.5, "date": 0.8, "id": 1.5, "tsid": 1.3}
fig, ax = plt.subplots(figsize=(11, 5.6))
ax.set_xlim(0, 16.6); ax.set_ylim(0, len(ROWS) + 1.6); ax.axis("off")
ax.text(0, len(ROWS) + 1.2, "Index rows of series A: every row is one line of bytes, the coloured parts are its fields (series B adds the same rows with MetricID 2)", fontsize=10, fontweight="bold")
x0 = 2.6
for i, (grp, kind, parts, used) in enumerate(ROWS):
    y = len(ROWS) - i - 0.1
    if i == 0 or ROWS[i - 1][0] != grp:
        ax.text(0, y + 0.45, grp.upper(), fontsize=8, color="#555", fontweight="bold", va="center")
    x = x0
    segs = [("kind", f"kind {kind}")] + parts
    for t, txt in segs:
        w = W.get(t, 0.2 + 0.105 * len(txt)) if t != "kind" else W["kind"]
        if t == "kind": w = 0.9
        if t == "text": w = max(1.3, 0.4 + 0.11 * len(txt))
        ax.add_patch(Rectangle((x, y), w, 0.8, facecolor=C[t], edgecolor="white", lw=1.5))
        ax.text(x + w / 2, y + 0.4, txt, ha="center", va="center", fontsize=8)
        x += w
    ax.text(x + 0.15, y + 0.4, used, va="center", fontsize=8, color="#333", style="italic")
lx = x0
for t, lab in (("kind", "kind (first byte)"), ("date", "date (day number)"), ("id", "MetricID"), ("text", "label text"), ("tsid", "TSID")):
    ax.add_patch(Rectangle((lx, 0.05), 0.3, 0.3, facecolor=C[t], edgecolor="white")); ax.text(lx + 0.4, 0.2, lab, fontsize=8, va="center"); lx += 2.6
fig.tight_layout(); fig.savefig(f"{ROOT}/images/index-rows.png", dpi=130); plt.close(fig)
