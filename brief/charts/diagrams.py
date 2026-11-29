from pathlib import Path
exec(Path(__file__).with_name("charts.py").read_text(encoding="utf-8").split("# ---------- 1.")[0])
from matplotlib.patches import FancyBboxPatch

def box(ax, x, y, w, h, txt, fc="white", ec=TEXT, fs=8, bold=False, tc=None, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.1, ls=ls, zorder=3))
    ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=fs, zorder=4,
            fontweight="bold" if bold else "normal", color=tc or TEXT, linespacing=1.25)

def arrow(ax, x1, y1, x2, y2, txt="", c=TEXT, ls="-", off=(0, 0), fs=7.2, rad=0.0):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), zorder=2,
                arrowprops=dict(arrowstyle="-|>", color=c, lw=1.2, ls=ls, mutation_scale=11,
                                connectionstyle=f"arc3,rad={rad}"))
    if txt:
        ax.text((x1 + x2) / 2 + off[0], (y1 + y2) / 2 + off[1], txt, fontsize=fs, color=c,
                ha="center", va="center", zorder=5, bbox=dict(fc="white", ec="none", pad=0.6))

# ================= Target architecture =================
fig, ax = plt.subplots(figsize=(7.4, 4.9))
ax.set_xlim(0, 16); ax.set_ylim(0, 10.6); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.1, 0.1), 10.4, 10.3, boxstyle="round,pad=0.02,rounding_size=0.15", fc="#F7F6F2", ec=GREY, lw=1, zorder=0))
ax.text(0.35, 10.0, "Сбор телеметрии на узле (предмет исследования)", fontsize=8, color=MUTED, fontweight="bold")
ax.add_patch(FancyBboxPatch((10.9, 0.1), 5.0, 10.3, boxstyle="round,pad=0.02,rounding_size=0.15", fc="white", ec=GREY, lw=1, ls="--", zorder=0))
ax.text(11.1, 10.0, "Существующая платформа", fontsize=8, color=MUTED, fontweight="bold")
ax.text(11.1, 9.55, "(вне рамок исследования)", fontsize=7.5, color=MUTED)
# Service A
ax.add_patch(FancyBboxPatch((0.4, 6.4), 4.8, 3.2, boxstyle="round,pad=0.02,rounding_size=0.1", fc="white", ec=TEXT, lw=1.1, zorder=1))
ax.text(2.8, 9.2, "Сервис Java / .NET / Python", fontsize=7.8, ha="center", fontweight="bold")
box(ax, 0.7, 7.9, 4.2, 0.9, "Код приложения без изменений", fs=7.0)
box(ax, 0.7, 6.65, 4.2, 1.0, "OTel-агент: трейсы + метрики\nиз одних и тех же хуков", fc="#E3F0F0", ec=TEAL, fs=7.0, tc=TEAL)
# Service B
ax.add_patch(FancyBboxPatch((5.6, 6.4), 4.6, 3.2, boxstyle="round,pad=0.02,rounding_size=0.1", fc="white", ec=TEXT, lw=1.1, zorder=1))
ax.text(7.9, 9.2, "Go-сервис", fontsize=7.8, ha="center", fontweight="bold")
box(ax, 5.9, 7.9, 4.0, 0.9, "OTel-агент при сборке (otelc)", fc="#E3F0F0", ec=TEAL, fs=7.2, tc=TEAL)
box(ax, 5.9, 6.65, 4.0, 1.0, "либо без пересборки:\nтолько eBPF", fc="#F6E7E9", ec=RED, fs=7.2, tc=RED)
# eBPF
box(ax, 5.6, 4.0, 4.6, 1.5, "eBPF-агент (Beyla / OBI)\nодин на узел, по исключению:\nRED, граф сервисов, сеть", fc="#F6E7E9", ec=RED, fs=7.2, tc=RED, ls="--")
arrow(ax, 7.9, 5.5, 7.9, 6.65, "uprobes", c=RED, ls="--", off=(0.75, 0))
# collectors
box(ax, 0.4, 0.6, 3.6, 1.6, "VMAgent\npull, scrape 30 с\nтолько метрики", fc="#EEE6F7", ec="#7A39BB", fs=7.4, tc="#5B2A8C")
box(ax, 4.6, 0.6, 3.8, 1.6, "OTel Collector\npush OTLP\nтолько трейсы", fc="#FBEEDD", ec=ORANGE, fs=7.4, tc="#964219")
arrow(ax, 1.6, 6.65, 1.6, 2.2, "метрики\n(scrape)", c="#5B2A8C", off=(0, 0.6))
arrow(ax, 4.0, 6.65, 5.6, 2.2, "трейсы\n(OTLP)", c="#964219", off=(-0.2, 0.9))
arrow(ax, 6.4, 4.0, 3.4, 2.2, "", c=RED, ls="--")
arrow(ax, 7.4, 4.0, 7.0, 2.2, "", c=RED, ls="--")
ax.text(5.4, 3.35, "eBPF: метрики и\n(для Go) трейсы", fontsize=6.8, color=RED, ha="center", bbox=dict(fc="#F7F6F2", ec="none", pad=0.5), zorder=5)
# stores
box(ax, 11.3, 6.9, 4.2, 1.5, "Хранилище метрик\n(OpenMetrics / Prometheus)", fs=7.4)
box(ax, 11.3, 3.9, 4.2, 1.5, "OTel Collector платформы\nи хранилище трейсов", fs=7.4)
box(ax, 11.3, 0.9, 4.2, 1.5, "Логи через Filebeat\n(не исследуются)", fs=7.2, ec=GREY, tc=MUTED)
ax.plot([2.2, 2.2, 10.7, 10.7], [0.6, 0.3, 0.3, 7.65], color="#5B2A8C", lw=1.2, zorder=2)
arrow(ax, 10.7, 7.65, 11.3, 7.65, c="#5B2A8C")
ax.text(9.4, 0.3, "remote write", fontsize=7, color="#5B2A8C", ha="center", va="center", bbox=dict(fc="#F7F6F2", ec="none", pad=0.6), zorder=5)
arrow(ax, 8.4, 1.8, 11.3, 4.4, "OTLP", c="#964219", off=(0.5, 0.15))
fig.savefig(f"{OUT}/arch.png"); plt.close(fig)

# ================= Decision tree =================
fig, ax = plt.subplots(figsize=(7.4, 3.3))
ax.set_xlim(0, 15); ax.set_ylim(0, 6.6); ax.axis("off")
box(ax, 4.6, 5.3, 5.8, 1.0, "Можно ли подключить агент\n(JVM/CLR-рантайм или пересборка Go)?", fs=8, bold=True)
box(ax, 0.2, 2.9, 6.6, 1.4, "OTel-автоинструментация\nтрейсы и метрики одним агентом\nметрики забирает VMAgent", fc="#E3F0F0", ec=TEAL, fs=7.4, tc=TEAL)
box(ax, 8.2, 2.9, 6.6, 1.4, "eBPF (Beyla / OBI)\nGo: трейсы и RED-метрики\nдругие языки: только RED-метрики", fc="#F6E7E9", ec=RED, fs=7.4, tc=RED)
arrow(ax, 5.8, 5.3, 3.4, 4.3, "да", c=TEAL, off=(-0.4, 0.15))
arrow(ax, 9.2, 5.3, 11.5, 4.3, "нет", c=RED, off=(0.4, 0.15))
box(ax, 0.2, 0.15, 7.4, 2.05,
    "eBPF рядом с агентом оправдан, только если нужно:\n"
    "• граф сервисов по метрикам без трейсов\n"
    "• сетевые связи (например, Kafka), не видные в трейсах\n"
    "• точные RED-метрики при перегрузке узла\n"
    "• head-sampling трейсов (RED считает eBPF)",
    fc="white", ec=GREY, fs=7.2, ls="--")
arrow(ax, 2.8, 2.9, 2.8, 2.2, "", c=MUTED, ls="--")
box(ax, 8.2, 0.15, 6.6, 2.05, "Цена совместной работы агента и eBPF\nJava: CPU = сумма (+70 мкс/запрос)\nGo: на 20% больше суммы\nHTTP-гистограмма дублируется",
    fc="#FBEEDD", ec=ORANGE, fs=7.2, tc="#964219")
fig.savefig(f"{OUT}/decision.png"); plt.close(fig)
print("ok")
