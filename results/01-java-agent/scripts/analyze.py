#!/usr/bin/env python3
"""Summarize a run-matrix directory into summary.json / summary.csv and markdown comparison tables.

Usage: analyze.py <matrix_dir> [out_dir]

Metrics are taken for the *measure* window only: [load_start + warmup, load_end].
CPU comes from the app cgroup (cpu.stat usage_usec) so it is identical for JFR and non-JFR variants.
"""
import csv
import json
import re
import statistics
import sys
from pathlib import Path

VARIANTS = {
    (0, 0): "baseline",
    (1, 0): "agent",
    (0, 1): "jfr",
    (1, 1): "agent+jfr",
}

GC_PAUSE = re.compile(r"^\[(\d+\.\d+)s\]\[info\]\[gc\s*\] GC\(\d+\) (Pause \w+).* (\d+\.\d+)ms$")
SAFEPOINT = re.compile(r"^\[(\d+\.\d+)s\]\[info\]\[safepoint\s*\].*Total: (\d+) ns")
METASPACE_USED = re.compile(r"^\s+Both:.*?committed,\s+([\d.]+) (KB|MB|GB) .*used")
METASPACE_CLASSES = re.compile(r"^Total Usage - \d+ loaders, (\d+) classes")


def mb(v, unit):
    return float(v) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[unit]


def load_samples(path):
    with open(path) as f:
        rows = []
        for r in csv.DictReader(f):
            rows.append({k: (float(v) if v not in ("", None) else None) for k, v in r.items()})
        return rows


def delta_rate(rows, key, t0, t1):
    """Average rate of a cumulative counter between the first/last samples inside [t0, t1]."""
    w = [r for r in rows if t0 <= r["ts_ms"] <= t1 and r[key] is not None]
    if len(w) < 2:
        return None
    tk = "raw_ms" if w[0].get("raw_ms") is not None else "ts_ms"  # raw clock: WSL wall clock is stepped/slewed
    return (w[-1][key] - w[0][key]) / (w[-1][tk] - w[0][tk]) / 1000.0  # usec/ms/1000 = cores


def window_stats(rows, key, t0, t1, scale=1.0):
    v = [r[key] * scale for r in rows if t0 <= r["ts_ms"] <= t1 and r[key] is not None]
    if not v:
        return None, None
    return statistics.mean(v), max(v)


def gc_stats(gc_log, u0, u1):
    pauses, sp_total_ns = [], 0
    for line in Path(gc_log).read_text(errors="replace").splitlines():
        m = GC_PAUSE.match(line)
        if m and u0 <= float(m.group(1)) <= u1:
            pauses.append(float(m.group(3)))
            continue
        m = SAFEPOINT.match(line)
        if m and u0 <= float(m.group(1)) <= u1:
            sp_total_ns += int(m.group(2))
    return {
        "gc_pauses": len(pauses),
        "gc_pause_total_ms": round(sum(pauses), 2),
        "gc_pause_max_ms": round(max(pauses), 2) if pauses else 0.0,
        "safepoint_total_ms": round(sp_total_ns / 1e6, 2),
    }


def metaspace(path):
    used, classes = None, None
    if Path(path).exists():
        for line in Path(path).read_text(errors="replace").splitlines():
            m = METASPACE_CLASSES.match(line)
            if m and classes is None:
                classes = int(m.group(1))
            m = METASPACE_USED.match(line)
            if m and used is None:
                used = round(mb(m.group(1), m.group(2)), 1)
    return used, classes


METASPACE_COMMITTED = re.compile(r"^\s+Both:\s+[\d.]+ (?:KB|MB|GB) reserved,\s+([\d.]+) (KB|MB|GB) .*committed")
GC_HEAP_AFTER = re.compile(r"^\[(\d+\.\d+)s\]\[info\]\[gc\s*\] GC\(\d+\) Pause Young.* (\d+)M->(\d+)M\((\d+)M\)")
NMT_LINE = re.compile(r"^-\s+(.+?) \(reserved=(\d+)KB, committed=(\d+)KB\)")


def metaspace_committed(path):
    """'Virtual space: Both: ... reserved, X MB committed' from jcmd VM.metaspace."""
    if Path(path).exists():
        for line in Path(path).read_text(errors="replace").splitlines():
            m_ = METASPACE_COMMITTED.match(line)
            if m_:
                return round(mb(m_.group(1), m_.group(2)), 1)
    return None


def live_heap(gc_log, u0, u1):
    """Mean heap occupancy right after young GCs in [u0, u1] = live data (old gen + survivors), MB."""
    vals = []
    for line in Path(gc_log).read_text(errors="replace").splitlines():
        m_ = GC_HEAP_AFTER.match(line)
        if m_ and u0 <= float(m_.group(1)) <= u1:
            vals.append(int(m_.group(3)))
    return round(statistics.mean(vals), 1) if vals else None


def nmt(path):
    """Committed MB per category from 'jcmd VM.native_memory summary' (only in NMT memory runs)."""
    out = {}
    if Path(path).exists():
        for line in Path(path).read_text(errors="replace").splitlines():
            m_ = NMT_LINE.match(line.strip())
            if m_:
                out[m_.group(1).strip()] = round(int(m_.group(3)) / 1024, 1)
    return out


def m(k6, name):
    """Measure-phase sub-metric; runs before the per-window k6 script used {scenario:measure}."""
    return k6.get(f"{name}{{phase:measure}}") or k6[f"{name}{{scenario:measure}}"]


def dropped(k6, run):
    """Requests missing from the measure phase: target rate x window length minus requests delivered, per window
    (k6 dropped_iterations carries no phase tag). Closed-loop runs (calibration) have no target: None."""
    if run.get("closed_vus") not in ("", None) or not run.get("rate"):
        return None
    win = run.get("window_s") or run["measure_s"]
    counts = {k[len("http_reqs{win:"):-1]: v["values"]["count"] for k, v in k6.items() if k.startswith("http_reqs{win:m")}
    if counts:
        missing = 0
        for i, name in enumerate(sorted(counts)):
            length = min(win, run["measure_s"] - i * win)
            missing += max(0, run["rate"] * length - counts[name])
        return int(missing)
    legacy = k6.get("dropped_iterations{scenario:measure}")
    return legacy["values"]["count"] if legacy else None


SLICE_S = 60  # noise is reported as the standard deviation over 60 s slices of the measure window


def slice_values(rows, key, t0, t1, scale=1e-6, seconds=SLICE_S):
    """Rate of a cumulative counter in consecutive `seconds`-long slices of [t0, t1] (raw clock for dt)."""
    w = [r for r in rows if t0 <= r["ts_ms"] <= t1 and r.get(key) is not None]
    out, start = [], 0
    for i in range(1, len(w)):
        if (w[i]["ts_ms"] - w[start]["ts_ms"]) / 1000 >= seconds:
            tk = "raw_ms" if w[start].get("raw_ms") is not None else "ts_ms"
            dt = (w[i][tk] - w[start][tk]) / 1000
            if dt > 0:
                out.append((w[i][key] - w[start][key]) * scale / dt)
            start = i
    return out


def sd(values, digits=4):
    return round(statistics.pstdev(values), digits) if len(values) >= 2 else None


def window_latency(k6, stat):
    """Latency statistic per k6 measure window (win=m000, m001, ...)."""
    keys = sorted(k for k in k6 if k.startswith("http_req_duration{win:m"))
    return [k6[k]["values"][stat] for k in keys]


def analyze_run(d: Path):
    run = json.loads((d / "run.json").read_text())
    k6 = json.loads((d / "k6-summary.json").read_text())["metrics"]
    rows = load_samples(d / "samples.csv")

    t0 = run["load_start_ms"] + run["warmup_s"] * 1000
    # scheduled end of the load: load_end_ms is observed 1-2 s late (runner polls, k6 writes its summary)
    t1 = min(run["load_end_ms"], run["load_start_ms"] + (run["warmup_s"] + run["measure_s"]) * 1000)
    measure_s = (t1 - t0) / 1000.0
    u0 = (t0 - run["start_epoch_ms"]) / 1000.0  # JVM uptime ~ seconds since launch
    u1 = (t1 - run["start_epoch_ms"]) / 1000.0

    dur = m(k6, "http_req_duration")["values"]
    reqs = m(k6, "http_reqs")["values"]["count"]
    app_cores = delta_rate(rows, "app_cpu_usec", t0, t1)
    rss_avg, rss_max = window_stats(rows, "app_rss_kb", t0, t1, 1 / 1024)
    anon_avg, anon_max = window_stats(rows, "app_mem_anon", t0, t1, 1 / 1048576)
    host_busy = None
    w = [r for r in rows if t0 <= r["ts_ms"] <= t1]
    if len(w) >= 2:
        host_busy = (w[-1]["host_busy_jiffies"] - w[0]["host_busy_jiffies"]) / (
            w[-1]["host_total_jiffies"] - w[0]["host_total_jiffies"])
    meta_used, meta_classes = metaspace(d / "metaspace.txt")

    out = {
        "run": d.name,
        "variant": VARIANTS[(run["agent"], run["jfr"])],
        "agent": run["agent"],
        "jfr": run["jfr"],
        "target_rps": run["rate"],
        "achieved_rps": round(reqs / run["measure_s"], 1),
        "failed_rate": m(k6, "http_req_failed")["values"]["rate"],
        "dropped": dropped(k6, run),
        "lat_p50_ms": round(dur["med"], 3),
        "lat_p90_ms": round(dur["p(90)"], 3),
        "lat_p99_ms": round(dur["p(99)"], 3),
        "lat_max_ms": round(dur["max"], 3),
        "lat_avg_ms": round(dur["avg"], 3),
        "app_cpu_cores": round(app_cores, 3) if app_cores is not None else None,
        "cpu_ms_per_req": round(app_cores * 1000 / (reqs / run["measure_s"]), 4) if app_cores else None,
        "rss_avg_mb": round(rss_avg, 1) if rss_avg else None,
        "rss_max_mb": round(rss_max, 1) if rss_max else None,
        "anon_avg_mb": round(anon_avg, 1) if anon_avg else None,
        "metaspace_used_mb": meta_used,
        "classes_loaded_end": meta_classes,
        "k6_cpu_cores": round(delta_rate(rows, "k6_cpu_usec", t0, t1) or 0, 3),
        "col_cpu_cores": round(delta_rate(rows, "col_cpu_usec", t0, t1) or 0, 3),
        "host_busy_pct": round(host_busy * 100, 1) if host_busy is not None else None,
        "startup_ready_ms": run["ready_ms"],
        "startup_cpu_s": round(run["startup_cpu_usec"] / 1e6, 2),
        "startup_rss_mb": round(run["startup_rss_kb"] / 1024, 1),
        "startup_classes": run["startup_loaded_classes"],
        "spans_accepted": run["spans_accepted"],
        "measure_window_s": round(measure_s, 1),
    }
    out.update(gc_stats(d / "gc.log", u0, u1))
    threads = [r["app_threads"] for r in rows if t0 <= r["ts_ms"] <= t1 and r.get("app_threads")]
    out.update({
        "metaspace_committed_mb": metaspace_committed(d / "metaspace.txt"),
        "live_heap_mb": live_heap(d / "gc.log", u0, u1),
        "threads_avg": round(statistics.mean(threads), 1) if threads else None,
        "nmt_committed_mb": nmt(d / "nmt.txt"),
    })

    # Noise inside the run: SD over 60 s slices (CPU), over samples (memory), over k6 windows (latency).
    cores_sl = slice_values(rows, "app_cpu_usec", t0, t1)
    rate = reqs / run["measure_s"]
    rss = [r["app_rss_kb"] / 1024 for r in rows if t0 <= r["ts_ms"] <= t1 and r.get("app_rss_kb")]
    out.update({
        "slices": len(cores_sl),
        "app_cpu_cores_sd": sd(cores_sl, 3),
        "cpu_ms_per_req_sd": sd([c * 1000 / rate for c in cores_sl]) if rate else None,
        "rss_avg_mb_sd": sd(rss, 1),
        "lat_windows": len(window_latency(k6, "med")),
        "lat_p50_ms_sd": sd(window_latency(k6, "med"), 3),
        "lat_p90_ms_sd": sd(window_latency(k6, "p(90)"), 3),
        "lat_p99_ms_sd": sd(window_latency(k6, "p(99)"), 3),
    })
    # Latency is skewed (occasional bad windows): also keep the best/worst window for asymmetric whiskers.
    for key, stat in (("lat_p50_ms", "med"), ("lat_p90_ms", "p(90)"), ("lat_p99_ms", "p(99)")):
        vals = window_latency(k6, stat)
        out[f"{key}_lo"] = round(min(vals), 3) if vals else None
        out[f"{key}_hi"] = round(max(vals), 3) if vals else None
    return out


def pct(a, b):
    if a is None or b in (None, 0):
        return "n/a"
    return f"{(a - b) / b * 100:+.1f}%"


def fmt_val(r, key):
    """'value ± sd' when the run has a within-run SD for this metric."""
    if r is None or r.get(key) is None:
        return "n/a"
    s = r.get(f"{key}_sd")
    return f"{r[key]} ± {s}" if s is not None else str(r[key])


# Memory and latency rows show the absolute increase first ("+75.0 MB (+5.4%)", "+0.023 ms (+4.8%)"): relative
# increases of different percentiles are not ordered (a small absolute increase on a small p50 can be a larger %).
ABS_UNITS = {"lat_p50_ms": "ms", "lat_p90_ms": "ms", "lat_p99_ms": "ms", "cpu_ms_per_req": "ms",
             "rss_avg_mb": "MB", "anon_avg_mb": "MB", "live_heap_mb": "MB", "metaspace_committed_mb": "MB",
             "metaspace_used_mb": "MB", "startup_classes": "", "threads_avg": ""}


def delta(r, base, key):
    """Δ vs baseline (absolute + % for memory rows, % otherwise), '≈ noise' when within the combined SD."""
    if r is None or base is None:
        return "n/a"
    d = pct(r.get(key), base.get(key))
    if key in ABS_UNITS and d != "n/a":
        unit = f" {ABS_UNITS[key]}" if ABS_UNITS[key] else ""
        digits = 3 if ABS_UNITS[key] == "ms" else 1
        d = f"{r[key] - base[key]:+,.{digits}f}{unit} ({d})"
    sa, sb = r.get(f"{key}_sd"), base.get(f"{key}_sd")
    if d != "n/a" and sa is not None and sb is not None and abs(r[key] - base[key]) < (sa ** 2 + sb ** 2) ** 0.5:
        d += " (≈ noise)"
    return d


def aggregate(results):
    """One record per (load level, variant). With repetitions: numeric values are averaged over the runs and
    '<key>_sd' becomes the BETWEEN-RUN standard deviation (the real run-to-run noise); best/worst window
    ranges ('_lo'/'_hi') cover all runs. With a single run the record is the run itself (within-run SD)."""
    groups = {}
    for r in results:
        groups.setdefault((r["target_rps"], r["variant"]), []).append(r)
    out = []
    for (rate, variant), rs in sorted(groups.items()):
        if len(rs) == 1:
            out.append(dict(rs[0], n_runs=1, runs=[rs[0]["run"]]))
            continue
        agg = {"target_rps": rate, "variant": variant, "agent": rs[0]["agent"], "jfr": rs[0]["jfr"],
               "n_runs": len(rs), "runs": [r["run"] for r in rs], "run": rs[0]["run"]}
        for k, v in rs[0].items():
            if k in agg or k.endswith(("_sd", "_lo", "_hi")) or not isinstance(v, (int, float)) or isinstance(v, bool):
                continue
            vals = [r[k] for r in rs if isinstance(r.get(k), (int, float))]
            if len(vals) == len(rs):
                agg[k] = round(statistics.mean(vals), 4)
                agg[f"{k}_sd"] = round(statistics.stdev(vals), 4)
        for k in rs[0]:
            if k.endswith("_lo"):
                agg[k] = min(r[k] for r in rs if r.get(k) is not None)
            elif k.endswith("_hi"):
                agg[k] = max(r[k] for r in rs if r.get(k) is not None)
        agg["dropped"] = sum(r["dropped"] or 0 for r in rs)
        agg["failed_rate"] = max(r["failed_rate"] for r in rs)
        agg["spans_accepted"] = min(r["spans_accepted"] for r in rs)
        agg["measure_window_s"] = sum(r["measure_window_s"] for r in rs)
        out.append(agg)
    return out


def comparison_md(results):
    results = aggregate(results)
    by_rate = {}
    for r in results:
        by_rate.setdefault(r["target_rps"], {})[r["variant"]] = r
    metrics = [
        ("achieved_rps", "Achieved req/s"),
        ("lat_p50_ms", "Latency p50, ms"),
        ("lat_p90_ms", "Latency p90, ms"),
        ("lat_p99_ms", "Latency p99, ms"),
        ("app_cpu_cores", "App CPU, cores"),
        ("cpu_ms_per_req", "CPU per request, ms"),
        ("rss_avg_mb", "Memory: RSS whole process, MB"),
        ("anon_avg_mb", "Memory: anonymous (heap, metaspace, stacks, malloc), MB"),
        ("live_heap_mb", "Memory: Java heap live data after GC, MB (heap committed fixed at 1,024)"),
        ("metaspace_committed_mb", "Memory: metaspace + class space committed, MB"),
        ("metaspace_used_mb", "Memory: metaspace + class space used, MB"),
        ("threads_avg", "JVM threads"),
        ("gc_pauses", "GC pauses"),
        ("gc_pause_total_ms", "GC pause total, ms"),
        ("startup_ready_ms", "Startup to ready, ms"),
        ("startup_cpu_s", "Startup CPU, s"),
        ("startup_classes", "Classes at ready"),
    ]
    lines = []
    for rate in sorted(by_rate):
        v = by_rate[rate]
        base = v.get("baseline")
        others = [n for n in ("agent", "jfr", "agent+jfr") if n in v]
        n_runs = sorted({r.get("n_runs", 1) for r in v.values()})
        runs_note = f" ({'/'.join(map(str, n_runs))} runs per variant)" if n_runs != [1] else ""
        lines.append(f"\n### {rate} req/s{runs_note}\n")
        lines.append("| Metric | baseline | " + " | ".join(f"{n} | Δ {n}" for n in others) + " |")
        lines.append("|---|---|" + "---|---|" * len(others))
        for key, label in metrics:
            cells = [label, fmt_val(base, key)]
            for name in others:
                r = v.get(name)
                cells += [fmt_val(r, key), delta(r, base, key)]
            lines.append("| " + " | ".join(cells) + " |")
        # Native Memory Tracking categories (only present in NMT memory runs), absolute Δ in MB
        cats = sorted(set().union(*[set((r or {}).get("nmt_committed_mb") or {}) for r in v.values()]))
        for c in cats:
            b = (base or {}).get("nmt_committed_mb", {}).get(c)
            cells = [f"Memory (NMT): {c}, committed MB", "n/a" if b is None else f"{b:,.1f}"]
            for name in others:
                x = ((v.get(name) or {}).get("nmt_committed_mb") or {}).get(c)
                cells += ["n/a" if x is None else f"{x:,.1f}",
                          "n/a" if x is None or b is None else f"{x - b:+,.1f} MB"]
            lines.append("| " + " | ".join(cells) + " |")
        checks = []
        for name, r in v.items():
            if r["failed_rate"] or (r["dropped"] or 0) > 0.005 * r["target_rps"] * r["measure_window_s"]:
                checks.append(f"{name}: failed_rate={r['failed_rate']} dropped={r['dropped']}")
            if r["agent"] and not r["spans_accepted"]:
                checks.append(f"{name}: NO SPANS RECEIVED")
        lines.append("\nValidity: " + ("; ".join(checks) if checks else "no failed or dropped requests; agent runs exported spans."))
        if n_runs == [1]:
            lines.append(f"\n± = standard deviation inside the run: CPU over {SLICE_S} s slices, RSS over 1 s samples, "
                         "latency over k6 windows. \"≈ noise\" = difference smaller than the combined SD of the two runs.")
        else:
            lines.append("\nValues are means over the repeated runs; ± = standard deviation BETWEEN the runs "
                         "(run-to-run noise). \"≈ noise\" = difference smaller than the combined between-run SD.")
    return "\n".join(lines)




def main():
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
    dst.mkdir(parents=True, exist_ok=True)
    results = [analyze_run(d) for d in sorted(src.iterdir()) if (d / "run.json").exists() and (d / "k6-summary.json").exists()]
    (dst / "summary.json").write_text(json.dumps(results, indent=1))
    (dst / "summary-agg.json").write_text(json.dumps(aggregate(results), indent=1))   # one record per level + variant
    with open(dst / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    md = comparison_md(results)
    (dst / "comparison.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
