#!/usr/bin/env python3
"""Pick ONE analysis period per load level: the continuous period with the least CPU fluctuation and flat memory.

Usage: pickwindow.py <matrix_dir> [--length 300] [--rss-step 10] [--rss-outlier 30] [--json windows.json] [--md windows.md]

Rule (results.md §8, user decisions 2026-10-03): a load level has two repetitions (r1, r2), each one run of every
variant. In each repetition, the best `length`-second period is found; the better of the two is kept. The result
is one period per load level, from one repetition, and only that period (that repetition's baseline, native
and agent runs) is used in the calculations.
- Candidates: periods inside the measure window that start on a k6 latency-window boundary (every 60 s), so
  latency comes from exactly the same period as CPU and memory.
- Memory must be flat in the period: in every run of the repetition, RSS (10 s means) may not change by more than
  `rss_step` MB inside it. Candidates that fail are not eligible.
- RSS level must be normal in the period: in every run, the mean RSS in the period may not differ by more than
  `rss_outlier` MB from the variant's reference level (median over all runs of the same variant, all levels and
  repetitions, of each run's median RSS in the measure window). This catches offsets that start at startup or
  steps just before the period, which are invisible inside the period itself.
- Score of an eligible candidate: CPU fluctuation (coefficient of variation of 10 s buckets) of the repetition's
  WORST run (ties: the mean); the lowest score wins, first within a repetition, then between the repetitions.
"""
import argparse
import json
import statistics
from pathlib import Path

from analyze import delta_rate, load_samples
from windows import measure_bounds

BUCKET_S = 10


def buckets(rows, t0, t1):
    out, t = [], t0
    while t + BUCKET_S * 1000 <= t1 + 1:
        c = delta_rate(rows, "app_cpu_usec", t, t + BUCKET_S * 1000)
        if c is not None:
            out.append(c)
        t += BUCKET_S * 1000
    return out


def rss_step(rows, t0, t1):
    """Max - min of 10 s RSS means inside [t0, t1], MB."""
    means, t = [], t0
    while t + BUCKET_S * 1000 <= t1 + 1:
        v = [r["app_rss_kb"] for r in rows if t <= r["ts_ms"] < t + BUCKET_S * 1000 and r.get("app_rss_kb")]
        if v:
            means.append(statistics.mean(v) / 1024)
        t += BUCKET_S * 1000
    return max(means) - min(means) if means else float("inf")


def rss_level(rows, run):
    m0, m1 = measure_bounds(run)
    return statistics.median(r["app_rss_kb"] / 1024 for r in rows if m0 <= r["ts_ms"] <= m1 and r.get("app_rss_kb"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("matrix")
    ap.add_argument("--length", type=int, default=300)
    ap.add_argument("--rss-step", type=float, default=10.0)
    ap.add_argument("--rss-outlier", type=float, default=30.0)
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args()
    runs = {}
    for d in sorted(Path(a.matrix).iterdir()):
        if (d / "run.json").exists() and (d / "samples.csv").exists():
            run = json.loads((d / "run.json").read_text())
            runs.setdefault(run["rate"], []).append((d.name, run, load_samples(d / "samples.csv")))

    # RSS outliers: level vs the median level of the same variant over all runs of the campaign
    levels = {name: (run["variant"], rss_level(rows, run)) for g in runs.values() for name, run, rows in g}
    by_variant = {}
    for v, lvl in levels.values():
        by_variant.setdefault(v, []).append(lvl)
    med = {v: statistics.median(x) for v, x in by_variant.items()}
    outliers = {n: lvl - med[v] for n, (v, lvl) in levels.items() if abs(lvl - med[v]) > a.rss_outlier}

    chosen = {}
    lines = ["RSS reference level per variant = median over all its runs of each run's median RSS in the measure window; "
             f"runs whose median is more than {a.rss_outlier:.0f} MB away are listed.", "",
             "| Variant | median of all runs, MB | outlier runs |", "|---|---|---|"]
    for v in sorted(med):
        outs = ", ".join(f"{n} ({d:+.0f} MB)" for n, d in outliers.items() if levels[n][0] == v) or "none"
        lines.append(f"| {v} | {med[v]:.0f} | {outs} |")
    lines.append("")
    for rate in sorted(runs):
        reps = {}
        for name, run, rows in runs[rate]:
            rep = name.rsplit("-", 1)[-1] if name.rsplit("-", 1)[-1].startswith("r") else "r1"
            reps.setdefault(rep, []).append((name, run, rows))
        lines += [f"### {rate} req/s", "",
                  "| Repetition | eligible | best period (min of measure window) | worst-run CPU CV, % | mean CV, % | "
                  "max RSS change in period, MB | candidates with flat, normal RSS |",
                  "|---|---|---|---|---|---|---|"]
        best_by_rep = {}
        for rep, group in sorted(reps.items()):
            bad = [n for n, _, _ in group if n in outliers]  # reported; eligibility is decided per period
            step = group[0][1].get("window_s") or 60
            measure_s = group[0][1]["measure_s"]
            best, n_flat = None, 0
            for off in range(0, measure_s - a.length + 1, step):
                cvs, steps, devs = [], [], []
                for name, run, rows in group:
                    m0, _ = measure_bounds(run)
                    t0, t1 = m0 + off * 1000, m0 + (off + a.length) * 1000
                    b = buckets(rows, t0, t1)
                    cvs.append(statistics.pstdev(b) / statistics.mean(b) * 100 if len(b) > 1 else float("inf"))
                    steps.append(rss_step(rows, t0, t1))
                    v = [r["app_rss_kb"] / 1024 for r in rows if t0 <= r["ts_ms"] <= t1 and r.get("app_rss_kb")]
                    devs.append(abs(statistics.mean(v) - med[run["variant"]]))
                if max(steps) > a.rss_step or max(devs) > a.rss_outlier:
                    continue
                n_flat += 1
                score = (max(cvs), statistics.mean(cvs))
                if best is None or score < best[1]:
                    best = (off, score, max(steps))
            eligible = best is not None
            best_by_rep[rep] = (best, eligible, bad, n_flat)
            why = "yes" if eligible else "no: no period with flat and normal RSS"
            if bad:
                why += " (RSS outlier run: " + ", ".join(bad) + ")"
            if best:
                off, (mx, mean), st = best
                lines.append(f"| {rep} | {why} | {off // 60}–{(off + a.length) // 60} | {mx:.2f} | {mean:.2f} | {st:.1f} | {n_flat} of 11 |")
            else:
                lines.append(f"| {rep} | {why} | – | – | – | – | 0 of 11 |")
        cands = {r: x for r, x in best_by_rep.items() if x[1]}
        if not cands:
            raise SystemExit(f"{rate} req/s: no eligible repetition (RSS outliers or no flat-RSS period)")
        win_rep = min(cands, key=lambda r: cands[r][0][1])
        off = cands[win_rep][0][0]
        lines += ["", f"**Chosen: {win_rep}, minutes {off // 60}–{(off + a.length) // 60} of the measure window.**", ""]
        chosen[str(rate)] = {"offset_s": off, "length_s": a.length, "rep": win_rep,
                             "runs": [n for n, _, _ in reps[win_rep]]}
    lines.append(f"CPU CV = coefficient of variation (SD / mean) of app CPU in {BUCKET_S} s buckets inside the period; "
                 f"RSS change = max - min of {BUCKET_S} s RSS means inside the period (limit {a.rss_step:.0f} MB); "
                 f"normal RSS = every run's mean RSS in the period within {a.rss_outlier:.0f} MB of its variant's reference level.")
    text = "\n".join(lines)
    print(text)
    if a.json:
        Path(a.json).write_text(json.dumps(chosen, indent=1), encoding="utf-8")
    if a.md:
        Path(a.md).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
