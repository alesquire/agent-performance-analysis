"""Picture: how one row is found in a sorted part (three levels, like a static B-tree). Writes images/index-lookup.png"""
import os, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fig, ax = plt.subplots(figsize=(11, 6.2))
ax.set_xlim(0, 22); ax.set_ylim(0, 12.4); ax.axis("off")
ax.text(0, 12.0, "How VictoriaMetrics finds the rows of  env=prod  for today: three levels, no scan", fontsize=10, fontweight="bold")
KEY = "wanted: 06 | day | env=prod"
ax.text(0, 11.2, KEY, fontsize=9, family="monospace", bbox=dict(boxstyle="round", fc="#fff3cd", ec="#c9a227"))

def level(y, title, cells, hit, note, color):
    ax.text(0, y + 1.25, title, fontsize=8.5, fontweight="bold")
    x = 0
    for i, c in enumerate(cells):
        w = 2.3 if c != "..." else 0.8
        ax.add_patch(Rectangle((x, y), w, 0.9, fc=color if i == hit else "#e8e8e8", ec="white", lw=2))
        ax.text(x + w / 2, y + 0.45, c, ha="center", va="center", fontsize=7.5)
        x += w
    ax.text(x + 0.3, y + 0.45, note, fontsize=8, va="center", style="italic")
    return hit * 2.3 + 1.15

x1 = level(8.9, "1. metaindex, in memory: first row of every index block", ["01 label...", "03 id...", "05 day...", "06 day, a...", "06 day, env", "06 day, pod", "07 day..."], 4, "binary search: the last entry not above the key", "#8fb8e8")
x2 = level(6.1, "2. index block (up to 64 KB): first row of every data block", ["06 day, ens", "06 day, env=a", "06 day, env=pro", "06 day, env=q", "06 day, ep...", "..."], 2, "binary search again: about 14 steps for 16 000 data blocks", "#8fb8e8")
x3 = level(3.3, "3. data block (up to 64 KB, about 450 rows): the rows themselves", ["env=a | 5", "env=prod | 1,2", "env=prod | 3,9", "env=prod | 12,15", "env=q | 40", "..."], 1, "binary search in the block, then read forward while the start matches", "#7fc97f")
for y0, y1, xa, xb in ((8.9, 7.0, x1, x2), (6.1, 4.2, x2, x3)):
    ax.add_patch(FancyArrowPatch((xa, y0), (xb, y1 + 0.1), arrowstyle="-|>", mutation_scale=14, color="#c9a227", lw=2))
ax.text(0, 2.2, "Reading stops at the first row that no longer starts with  06 | day | env=prod.  The cost is the steps down (about 23 comparisons for 7.5 million rows)\n"
        "plus the rows read. For env=prod that is the rows with its MetricIDs (64 per row), not the whole index.", fontsize=8.5, va="top")
ax.text(0, 0.7, "A table is several such sorted parts (the new small ones and the big merged ones): the same lookup is done in each part and the results are read in order.", fontsize=8.5, va="top")
fig.tight_layout(); fig.savefig(f"{ROOT}/images/index-lookup.png", dpi=130); plt.close(fig)
