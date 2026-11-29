import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator

brief = Path(__file__).resolve().parents[1]
publish = brief / "publish"
article = (brief.parent / "The Price of a Span.html").read_text(encoding="utf8")
load = json.loads(re.search(r"const LOAD = (\{.*?\});", article, re.S)[1])
fig, axes = plt.subplots(1, 3, figsize=(9, 2.4), layout="constrained")
for ax, column, title in zip(axes, [1, 2, 4], ["CPU на запрос, %", "Память, МБ", "Задержка p99, %"]):
    for offset, (variant, color, label) in enumerate([("native", "#9baab4", "Вручную"), ("agent", "#007877", "Агент")]):
        for index, runtime in enumerate(["Java", "Go", "Python"]):
            row = next(row for row in load[f"{runtime} {variant}"] if row[0] == 40)
            value = row[column]
            y = index + .32 * offset
            ax.barh(y, value, height=.29, color=color, label=label if index == 0 else None)
            ax.annotate(f"{value:g}".replace(".", ","), (value, y), xytext=(3, 0), textcoords="offset points", va="center", fontsize=8)
    ax.set_yticks([.16, 1.16, 2.16], ["Java", "Go", "Python"])
    ax.invert_yaxis()
    ax.margins(x=.33)
    ax.set_title(title, fontsize=11)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0, labelsize=8)
axes[0].legend(fontsize=8, loc="lower center", bbox_to_anchor=(.55, -.38), ncol=2, frameon=False)
fig.savefig(publish / "img/agent-manual-40.png", dpi=190)
plt.close(fig)

# Colors and line styles match the legend in brief/publish/index.html.
series_styles = {
    "Java native": ("#2465a4", "-", "o"),
    "Java agent": ("#2465a4", "--", "s"),
    "Java Datadog": ("#8749b3", "--", "D"),
    "Java Dynatrace": ("#bc3a6c", "--", "^"),
    "Go native": ("#087958", "-", "o"),
    "Go agent": ("#087958", "--", "s"),
    "Go eBPF (Beyla)": ("#bf5024", "-", "x"),
    ".NET agent": ("#493da1", "--", "^"),
    "Python native": ("#956000", "-", "o"),
    "Python agent": ("#956000", "--", "s"),
}

font_manager.fontManager.addfont(publish / "fonts/Roboto-Regular.ttf")
plt.rcParams["font.family"] = "Roboto"
plt.rcParams["axes.labelcolor"] = "#203944"
plt.rcParams["xtick.color"] = "#384f59"
plt.rcParams["ytick.color"] = "#384f59"

for key, column, unit in [("cpu", 1, "%"), ("ram", 2, "МБ"), ("p50", 3, "%"), ("p99", 4, "%")]:
    fig, ax = plt.subplots(figsize=(4.8, 2.7), layout="constrained")
    for name, (color, linestyle, marker) in series_styles.items():
        rows = load[name]
        ax.plot(
            [row[0] for row in rows], [row[column] for row in rows],
            color=color, linestyle=linestyle, marker=marker,
            linewidth=1.7, markersize=4.7, markerfacecolor="white",
        )
    ax.set_xticks([20, 30, 40, 60])
    ax.set_xlim(17, 63)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Нагрузка, %")
    ax.set_ylabel(f"Прирост, {unit}")
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.grid(axis="y", color="#e0e8e7")
    for name in ("top", "right"):
        ax.spines[name].set_visible(False)
    for name in ("left", "bottom"):
        ax.spines[name].set_color("#a7b6ba")
    fig.savefig(publish / f"img/overhead-by-load-{key}.png", dpi=210)
    plt.close(fig)
