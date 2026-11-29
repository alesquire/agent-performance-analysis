import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np, os

from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent / "publish"
R = str(ROOT / "fonts" if (ROOT / "fonts").is_dir() else Path("/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF")) + "/"
for f in ["Roboto-Regular.ttf", "Roboto-Medium.ttf", "Roboto-Bold.ttf"]:
    fm.fontManager.addfont(R + f)
plt.rcParams.update({"font.family": "Roboto", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#BAB9B4",
                     "axes.labelcolor": "#28251D", "xtick.color": "#28251D", "ytick.color": "#28251D",
                     "figure.dpi": 200, "savefig.bbox": "tight", "savefig.pad_inches": 0.05})
TEXT = "#28251D"; MUTED = "#7A7974"; TEAL = "#01696F"; GREY = "#BAB9B4"; ORANGE = "#DA7101"; RED = "#A13544"; GREEN = "#437A22"; BLUE = "#006494"
OUT = str(ROOT / "img"); os.makedirs(OUT, exist_ok=True)

# ---------- 1. CPU overhead per request, ranges 20%->60% load ----------
rows = [  # label, lo, hi, kind
    ("Java · вручную (OTel SDK)", 9.5, 11.0, "manual"),
    ("Java · OTel-агент", 7.9, 13.6, "agent"),
    ("Java · Datadog", 10, 15, "vendor"),
    ("Java · Dynatrace", 29, 31, "vendor"),
    ("Go · вручную (OTel SDK)", 9.3, 10.8, "manual"),
    ("Go · OTel-агент (otelc)", 9.5, 10.7, "agent"),
    ("Go · Datadog", 12, 13, "vendor"),
    ("Go · Dynatrace", 17, 23, "vendor"),
    ("Go · eBPF (Beyla)", 28.6, 36.7, "ebpf"),
    (".NET · OTel-агент", 12.2, 15.1, "agent"),
    ("Python · вручную", 54, 59, "manual"),
    ("Python · OTel-агент", 60, 65, "agent"),
]
col = {"manual": GREY, "agent": TEAL, "vendor": ORANGE, "ebpf": RED}
fig, ax = plt.subplots(figsize=(7.2, 3.9))
y = np.arange(len(rows))[::-1]
for yi, (l, lo, hi, k) in zip(y, rows):
    ax.barh(yi, hi - lo, left=lo, height=0.55, color=col[k], zorder=3)
    ax.text(hi + 0.8, yi, f"+{lo:g}…+{hi:g}%".replace(".", ","), va="center", fontsize=8, color=TEXT)
ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows])
ax.axvspan(8, 15, color=TEAL, alpha=0.07, zorder=1)
ax.text(11.5, len(rows) - 0.35, "зона ≈ +10%", ha="center", fontsize=8, color=TEAL)
ax.set_xlim(0, 72); ax.set_xlabel("Дополнительный CPU на запрос, % к сервису без трассировки (нагрузка от 20% до 60%)")
ax.grid(axis="x", color="#E6E4DF", zorder=0)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=TEAL, label="OTel-автоинструментация"), Patch(color=GREY, label="ручная инструментация"),
                   Patch(color=ORANGE, label="проприетарные агенты"), Patch(color=RED, label="eBPF")],
          loc="upper right", frameon=False, fontsize=8)
fig.savefig(f"{OUT}/cpu.png"); plt.close(fig)

# ---------- 2. Fixed cost per traced request (Java, one span) ----------
fig, ax = plt.subplots(figsize=(3.5, 2.4))
labels = ["OTel-агент", "Java вручную", "Datadog", "Dynatrace"]
vals = [16, 20, 56, 85]
c = [TEAL, GREY, ORANGE, ORANGE]
b = ax.bar(labels, vals, color=c, width=0.6, zorder=3)
for r, v in zip(b, vals):
    ax.text(r.get_x() + r.get_width() / 2, v + 2, f"{v} мкс", ha="center", fontsize=8.5)
ax.set_ylabel("мкс CPU на запрос (1 спан)"); ax.set_ylim(0, 100)
ax.grid(axis="y", color="#E6E4DF", zorder=0); ax.tick_params(axis="x", labelsize=8)
fig.savefig(f"{OUT}/fixed.png"); plt.close(fig)

# ---------- 3. RAM break-even: per-process agent vs per-host eBPF ----------
fig, ax = plt.subplots(figsize=(3.5, 2.4))
n = np.arange(0, 61)
ax.plot(n, 13 * n, color=TEAL, lw=2, label="Go-агент: 13 МБ × N")
ax.plot(n, 364 + 3.7 * n, color=RED, lw=2, label="eBPF: 364 + 3,7 × N МБ")
ax.axvline(38, color=MUTED, ls="--", lw=1)
ax.text(39, 40, "≈38 сервисов\nна узле", fontsize=8, color=MUTED)
ax.set_xlabel("Разных сервисов на узле"); ax.set_ylabel("Доп. RAM, МБ")
ax.legend(frameon=False, fontsize=7.5, loc="upper left"); ax.set_ylim(0, 1000); ax.grid(color="#E6E4DF")
fig.savefig(f"{OUT}/ram_breakeven.png"); plt.close(fig)

# ---------- 4. Metrics vs traces CPU (40% load) ----------
fig, ax = plt.subplots(figsize=(7.2, 2.7))
sc = ["Трейсы\n(агент)", "Трейсы + метрики\n(агент)", "Только метрики\n(агент)", "Метрики\n(eBPF)", "Трейсы\n(eBPF)"]
java = [14.5, 14.3, 8, 10, np.nan]
go = [12.6, 13.4, 6, 34, 39]
x = np.arange(len(sc)); w = 0.36
b1 = ax.bar(x - w / 2, java, w, color=TEAL, label="Java (PetClinic)", zorder=3)
b2 = ax.bar(x + w / 2, go, w, color=BLUE, label="Go (gRPC product catalog)", zorder=3)
for bars, vals in ((b1, java), (b2, go)):
    for r, v in zip(bars, vals):
        if not np.isnan(v):
            ax.text(r.get_x() + r.get_width() / 2, v + 0.8, f"{v:g}%".replace(".", ","), ha="center", fontsize=8)
ax.text(x[4] - w / 2, 1, "не\nизмер.", ha="center", fontsize=7, color=MUTED)
for i in (3, 4):
    ax.get_xticklabels()
ax.set_xticks(x); ax.set_xticklabels(sc, fontsize=8)
ax.set_ylabel("Доп. CPU на запрос, %"); ax.set_ylim(0, 45)
ax.legend(frameon=False, fontsize=8, loc="upper left"); ax.grid(axis="y", color="#E6E4DF", zorder=0)
ax.axvspan(2.5, 4.5, color=RED, alpha=0.05, zorder=0)
fig.savefig(f"{OUT}/metrics_cpu.png"); plt.close(fig)

# ---------- 5. Traffic: traces vs metrics bytes/s (40% load) ----------
fig, ax = plt.subplots(figsize=(3.5, 2.0))
lab = ["Трейсы", "Метрики"]
lo = [8e6, 200]; hi = [13e6, 300]
yy = [1, 0]
for yi, a, bb, cc in zip(yy, lo, hi, [TEAL, BLUE]):
    ax.barh(yi, bb, color=cc, height=0.5, zorder=3)
ax.text(14e6, 1, "8–13 МБ/с", va="center", fontsize=8)
ax.text(400, 0, "0,2–0,3 КБ/с", va="center", fontsize=8)
ax.set_xscale("log"); ax.set_xlim(50, 2e8)
ax.set_yticks(yy); ax.set_yticklabels(lab)
ax.set_xlabel("Байт/с от одного сервиса (лог. шкала, 40% нагрузки)")
ax.grid(axis="x", color="#E6E4DF", zorder=0)
fig.savefig(f"{OUT}/traffic.png"); plt.close(fig)

# ---------- 6. Latency amplification by load ----------
fig, ax = plt.subplots(figsize=(3.5, 2.4))
ld = ["20%", "40%", "60%"]; v = [3, 18, 100]
b = ax.bar(ld, v, color=[GREY, ORANGE, RED], width=0.55, zorder=3)
for r, vv in zip(b, v):
    ax.text(r.get_x() + r.get_width() / 2, vv + 3, f"~{vv} мкс", ha="center", fontsize=8.5)
ax.set_xlabel("Загрузка сервиса"); ax.set_ylabel("Рост p99 на 1 п.п. доп. CPU, мкс")
ax.set_ylim(0, 120); ax.grid(axis="y", color="#E6E4DF", zorder=0)
fig.savefig(f"{OUT}/latency.png"); plt.close(fig)

# ---------- 7. Metric overlap agent vs eBPF (Java) ----------
fig, ax = plt.subplots(figsize=(3.5, 1.5))
parts = [("Только агент: 19\nJVM, пул соединений", 19, TEAL), ("Общая: 1\nHTTP RED", 1, MUTED), ("Только eBPF: 8\nprocess.*, body size", 8, RED)]
left = 0
for l, vv, cc in parts:
    ax.barh(0, vv, left=left, color=cc, height=0.5)
    left += vv
ax.text(9.5, 0.45, parts[0][0], ha="center", fontsize=7.5)
ax.text(19.5, -0.75, parts[1][0], ha="center", fontsize=7.5)
ax.text(24, 0.45, parts[2][0], ha="center", fontsize=7.5)
ax.set_xlim(0, 28); ax.set_ylim(-1.1, 1); ax.axis("off")
ax.set_title("Имена метрик (Java, 28 всего)", fontsize=8.5, loc="left", color=TEXT)
fig.savefig(f"{OUT}/overlap.png"); plt.close(fig)

# ---------- 8. Collectors ----------
fig, ax = plt.subplots(figsize=(3.5, 2.0))
lab = ["CPU", "RAM", "Байты в хранилище"]
lo = [3, 6, 1.65]; hi = [8, 8, 2.8]
yy = np.arange(3)[::-1]
for yi, a, bb in zip(yy, lo, hi):
    ax.barh(yi, bb - a, left=a, color=ORANGE, height=0.5, zorder=3)
    ax.text(bb + 0.2, yi, f"×{a:g}…×{bb:g}".replace(".", ","), va="center", fontsize=8)
ax.axvline(1, color=TEAL, lw=2); ax.text(1.1, 2.45, "VMAgent = ×1", color=TEAL, fontsize=7.5)
ax.set_yticks(yy); ax.set_yticklabels(lab); ax.set_xlim(0, 10)
ax.set_xlabel("OTel Collector относительно VMAgent (сбор метрик)")
ax.grid(axis="x", color="#E6E4DF", zorder=0)
fig.savefig(f"{OUT}/collectors.png"); plt.close(fig)
print("ok")
