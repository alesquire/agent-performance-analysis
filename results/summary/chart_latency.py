#!/usr/bin/env python3
"""What drives the latency overhead of tracing (Java), ranked by influence (summary.md "Answer: latency").
  python chart_latency.py <summary-all-levels.json> <out.png>
Left: µs added to the median request by each driver over its realistic range (linear axis).
Right: extra p99 latency vs load level per variant, from the same most-stable 5-min periods as the CPU results.
Sources: task 08 results.md §1 / §5 (levels), §5b (sweep), §6.3 (Dynatrace switches)."""
import json
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

INK, MUTED, GRID, BG = '#222222', '#555555', '#e5e5e5', '#fcfcfa'
COL = {'otel-agent': '#eb6834', 'dd': '#4a3aa7', 'dt': '#e87ba4', 'dt-norum': '#c2185b'}
NAME = {'otel-agent': 'OTel agent', 'dd': 'Datadog', 'dt': 'Dynatrace', 'dt-norum': 'Dynatrace, RUM off'}

# value (µs added to the median request), label, note
drivers = [
    (372, 'CPU utilisation of the service (load 20% → 60%)', 'Dynatrace 105 → 477 · OTel 17 → 78 · Datadog 21 → 50 µs; tail: right'),
    (75, 'Dynatrace: browser-monitoring parsing of every page', 'half of its median cost; switchable'),
    (48, 'Attribute value size (10 attributes × 2 KB)', 'Datadog +48 · OTel +10 µs'),
    (35, 'Dynatrace: everything else (sensors, capture)', 'with browser monitoring off: +34…37 µs'),
    (25, 'Datadog: tracer cost per request', '+21…29 µs at 20 / 40% load (one-span endpoint +11)'),
    (20, 'OTel agent: tracer cost per request', '+17…24 µs at 20 / 40% load (one-span endpoint +8)'),
    (8, 'Attributes per span (+40)', 'OTel +6 · Datadog +8 µs'),
    (3, 'Spans per request (+19 tiny spans)', '+2…3 µs'),
    (0, 'Agent vs native; payload size; duration; handler CPU', 'no effect'),
]
drivers.sort(key=lambda d: -abs(d[0]))

rows = json.load(open(sys.argv[1]))
levels = [1720, 3440, 5160]
base = {r['target_rps']: r for r in rows if r['variant'] == 'baseline'}

fig, (a, b) = plt.subplots(1, 2, figsize=(17, 6.6), gridspec_kw={'width_ratios': [1.3, 1]})
fig.patch.set_facecolor(BG)
for ax in (a, b):
    ax.set_facecolor(BG)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=9)

ys = list(range(len(drivers)))
a.barh(ys, [d[0] for d in drivers], color='#4c6a92', height=0.62)
a.set_yticks(ys)
a.set_yticklabels([d[1] for d in drivers], fontsize=10, color=INK)
a.invert_yaxis()
for y, d in zip(ys, drivers):
    a.text(d[0] + 5, y - 0.12, f'{d[0]} µs' if d[0] else '0', va='center', fontsize=10, fontweight='bold', color=INK)
    a.text(d[0] + 5, y + 0.22, d[2], va='center', fontsize=8, color=MUTED)
a.set_xlim(0, 900)
a.set_xlabel('µs added to the median request over the driver\'s realistic range', fontsize=9, color=MUTED)
a.set_title('Drivers of median latency, ranked by influence', loc='left', fontsize=12, fontweight='bold', color=INK)
a.grid(axis='x', color=GRID)
a.set_axisbelow(True)

variants = ['otel-agent', 'dd', 'dt-norum', 'dt']
w = 0.2
for k, v in enumerate(variants):
    xs, vals = [], []
    for i, lv in enumerate(levels):
        r = next((r for r in rows if r['target_rps'] == lv and r['variant'] == v), None)
        if r:
            xs.append(i + (k - 1.5) * w)
            vals.append((r['lat_p99_ms'] - base[lv]['lat_p99_ms']) * 1000)
    b.bar(xs, vals, width=w * 0.92, color=COL[v], label=NAME[v])
    for x, y in zip(xs, vals):
        b.text(x, y + (40 if y >= 0 else -40), f'{y:+.0f}'.replace('-', '−'), ha='center', va='bottom' if y >= 0 else 'top', fontsize=7.5, color=INK)
b.axhline(0, color=MUTED, lw=1)
b.set_xticks(range(len(levels)))
b.set_xticklabels(['20% load\n1,720 req/s', '40% load\n3,440 req/s', '60% load\n5,160 req/s'], fontsize=9)
b.set_ylim(-400, 3800)
b.set_ylabel('extra p99 latency over baseline, µs', fontsize=9, color=MUTED)
b.set_title('Extra p99 latency by load level', loc='left', fontsize=11, fontweight='bold', color=INK)
b.grid(axis='y', color=GRID)
b.set_axisbelow(True)
b.legend(frameon=False, fontsize=8, loc='upper left')

fig.text(0.01, 0.01, 'Linear axes. Java only. Baseline p99: 1.04 / 1.01 / 1.75 ms at 20 / 40 / 60% load; differences below ~±100 µs at 20 / 40% are within noise (RUM-off −99 µs is the baseline\'s own scatter).',
         fontsize=7.5, color=MUTED)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(sys.argv[2], dpi=130, facecolor=BG)
print('saved', sys.argv[2])
