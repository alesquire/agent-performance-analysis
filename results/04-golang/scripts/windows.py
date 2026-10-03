"""Analysis window per load level, shared by analyze.py, flatness.py, plots.py and timeline.py.

Default: the whole measure window [load_start + warmup, load_end].
With ANALYSIS_WINDOWS=<windows.json> (written by pickwindow.py): one window per load level,
    {"5160": {"offset_s": 180, "length_s": 300}, ...}
offset_s is relative to the start of the measure window. Offsets and lengths are multiples of the k6 latency
window (60 s), so latency, request counts, CPU, memory and GC all come from exactly the same period.
"""
import json
import os
from pathlib import Path


def _load():
    p = os.environ.get("ANALYSIS_WINDOWS")
    if not p:
        return {}
    return {int(k): v for k, v in json.loads(Path(p).read_text()).items()}


WINDOWS = _load()


def measure_bounds(run):
    """Standard measure window, epoch ms."""
    m0 = run["load_start_ms"] + run["warmup_s"] * 1000
    # scheduled end of the load: load_end_ms is observed 1-2 s late (runner polls, k6 writes its summary)
    m1 = min(run["load_end_ms"], m0 + run["measure_s"] * 1000)
    return m0, m1


def bounds(run):
    """(t0_ms, t1_ms, k6 window names or None) of the analysis window of this run."""
    m0, m1 = measure_bounds(run)
    w = WINDOWS.get(run.get("rate"))
    if not w:
        return m0, m1, None
    step = run.get("window_s") or 60
    t0 = m0 + w["offset_s"] * 1000
    t1 = min(m1, t0 + w["length_s"] * 1000)
    k0, n = int(w["offset_s"] // step), int(w["length_s"] // step)
    return t0, t1, [f"m{i:03d}" for i in range(k0, k0 + n)]
