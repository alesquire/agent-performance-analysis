#!/usr/bin/env python3
"""What drives the hardware overhead of tracing, ranked by influence (summary.md "Answer").
  python chart_drivers.py <out.png>
Left: how many µs per request each driver can add or remove over its realistic range (linear axis, from 0).
Right: what one Java PetClinic request pays per vendor, by component (stacked; measured total at 40% load).
Java only. Sources: task 03 (Java native), task 08 results.md §5b-§6 (sweeps, rate series, profile, Dynatrace switches)."""
import sys
import textwrap

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

INK, MUTED, GRID, BG = '#222222', '#555555', '#e5e5e5', '#fcfcfa'
OTEL, DD, DT = '#eb6834', '#4a3aa7', '#e87ba4'

# --- left: ranked drivers (µs per request over the realistic range of the driver) -----------------------------------
# value, label, note
drivers = [
    (69, 'Which tracer: fixed cost per traced request', 'one-span request: OTel 16 · Datadog 56 · Dynatrace 85 µs (Java native 20)'),
    (60, 'Dynatrace: browser-monitoring parsing of every page', 'switchable; half of its cost and of its latency cost'),
    (31, 'Attribute value size (+1 KB × 10 attributes)', 'Datadog 31 · OTel 13 µs'),
    (21, 'Datadog: writer-thread wake-up per trace', 'falls to 17 µs at high request rates'),
    (18, 'Dynatrace: JDBC sensor', 'switchable'),
    (-15, 'Request rate (1,000 → 9,000 req/s): REDUCES the cost', 'Datadog 60 → 45 µs, OTel 22 → 16 µs per request: thread wake-ups are shared'),
    (10, 'Spans per request (+10 tiny spans)', '≈ 1 µs each, both agents'),
    (6, 'Datadog: URL query obfuscation', 'switchable'),
    (6, 'Attributes per span (+10)', 'OTel 6 · Datadog 3 µs'),
    (0, 'Agent vs native; payload size; duration; handler CPU', 'no effect'),
]
drivers.sort(key=lambda d: -abs(d[0]))

fig, (a, b) = plt.subplots(1, 2, figsize=(17, 6.6), gridspec_kw={'width_ratios': [1.25, 1]})
fig.patch.set_facecolor(BG)
for ax in (a, b):
    ax.set_facecolor(BG)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=9)

ys = range(len(drivers))
a.barh(list(ys), [d[0] for d in drivers], color=['#3f8f6b' if d[0] < 0 else '#4c6a92' for d in drivers], height=0.62)
a.axvline(0, color=MUTED, lw=1)
a.set_yticks(list(ys))
a.set_yticklabels([d[1] for d in drivers], fontsize=10, color=INK)
a.invert_yaxis()
for y, d in zip(ys, drivers):
    a.text(max(d[0], 0) + 1.2, y - 0.12, (f'{d[0]:+,} µs'.replace('-', '−') if d[0] < 0 else f'{d[0]:,} µs') if d[0] else '0', va='center', fontsize=10, fontweight='bold', color=INK)
    a.text(max(d[0], 0) + 1.2, y + 0.22, d[2], va='center', fontsize=8, color=MUTED)
a.set_xlim(-25, 125)
a.set_xlabel('µs of CPU per request that this driver adds (blue) or removes (green) over its realistic range', fontsize=9, color=MUTED)
a.set_title('Drivers ranked by influence', loc='left', fontsize=12, fontweight='bold', color=INK)
a.grid(axis='x', color=GRID)
a.set_axisbelow(True)

# --- right: one Java PetClinic request, 6 spans, per vendor ---------------------------------------------------------
# components, µs per request over baseline (40% load): OTel total 37 measured; Datadog 63; Dynatrace 118 (explain1)
stack = {
    'OTel agent': [('fixed per request', 16, OTEL), ('extra spans', 5, '#f5b394'), ('attributes', 17, '#f9d3c0')],
    'Datadog': [('fixed per request, request threads', 29, DD), ('writer wake-up per trace', 21, '#7d70c8'),
                ('query obfuscation', 6, '#a79fdb'), ('spans + attributes', 7, '#d3cfee')],
    'Dynatrace': [('browser-monitoring parsing', 60, DT), ('JDBC sensor', 18, '#f0a3c0'), ('core capture + rest', 40, '#f8d3e1')],
}
measured = {'OTel agent': 36, 'Datadog': 63, 'Dynatrace': 118}
names = list(stack)
for i, n in enumerate(names):
    left = 0
    for lab, v, c in stack[n]:
        b.barh(i, v, left=left, color=c, height=0.42, edgecolor=BG)
        if v >= 10:
            b.text(left + v / 2, i, str(v), ha='center', va='center', fontsize=9, fontweight='bold',
                   color='white' if c in (DD, '#7d70c8', OTEL, DT) else INK)
        left += v
    b.text(left + 3, i - 0.05, f'{measured[n]} µs measured', va='center', fontsize=9, fontweight='bold', color=INK)
    b.text(0, i + 0.3, chr(10).join(textwrap.wrap('  ·  '.join(f'{lab} {v}' for lab, v, _ in stack[n]), 62)), va='top', fontsize=7.5, color=MUTED)
b.set_yticks(range(len(names)))
b.set_yticklabels(names, fontsize=10, color=INK)
b.set_ylim(2.95, -0.45)
b.set_xlim(0, 150)
b.set_xlabel('µs of CPU per request over baseline', fontsize=9, color=MUTED)
b.set_title('One Java request (PetClinic, 6 spans), per vendor', loc='left', fontsize=12, fontweight='bold', color=INK)
b.grid(axis='x', color=GRID)
b.set_axisbelow(True)

fig.text(0.01, 0.01, 'Linear axes. Java only. Left: ranges from the sweeps (task 08 §5b), rate series (§5c), profile and Dynatrace switches (§6.3). '
         'Right: model = components of the profile / ladders; smaller labels hidden.', fontsize=7.5, color=MUTED)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(sys.argv[1], dpi=130, facecolor=BG)
print('saved', sys.argv[1])
