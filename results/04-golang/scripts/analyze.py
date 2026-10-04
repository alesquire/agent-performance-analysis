#!/usr/bin/env python3
"""Summarize a run-matrix directory into summary.json / summary.csv and markdown comparison tables.

Usage: analyze.py <matrix_dir> [out_dir]

Metrics are taken for the *measure* window only: [load_start + warmup, load_end], or, with ANALYSIS_WINDOWS set,
for the per-level analysis window chosen by pickwindow.py (windows.py). CPU, memory, GC, request counts and latency
then all come from that same period; latency percentiles are the mean of the k6 per-minute percentiles in it.
CPU comes from the app cgroup (cpu.stat usage_usec). Task 04 (Go): GC from GODEBUG=gctrace=1 lines in bench-app.log,
k6 gRPC metrics (grpc_req_duration, reqs, failed), PostgreSQL CPU from its own cgroup.
"""
import csv
import json
import re
import statistics
import sys
from pathlib import Path

from windows import bounds

ORDER = ("native-off", "native", "native-otelgrpc", "native-noexport", "agent", "agent-off", "agent-noexport")

# gctrace (Go 1.27): "gc 12 @3.456s 1%: 0.02+0.5+0.01 ms clock, 0.1+0.2/0.3/0.4+0.05 ms cpu, 4->5->2 MB, 5 MB goal, ..."
#   @T = seconds since process start; cpu = STW sweep-termination + mark assist / background / idle + STW mark-termination
#   A->B->C MB = heap at GC start -> at GC end -> live (marked) heap
GCTRACE = re.compile(r"^gc (\d+) @([\d.]+)s \d+%: [\d.+]+ ms clock, ([\d.]+)\+([\d.]+)/([\d.]+)/([\d.]+)\+([\d.]+) ms cpu, "
                     r"(\d+)->(\d+)->(\d+) MB, (\d+) MB goal")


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


def gctrace(log, u0, u1):
    """GC facts in [u0, u1] (seconds since process start) from gctrace lines."""
    cycles, cpu_ms, live, goal = 0, 0.0, [], []
    if Path(log).exists():
        for line in Path(log).read_text(errors="replace").splitlines():
            m_ = GCTRACE.match(line)
            if not m_ or not (u0 <= float(m_.group(2)) <= u1):
                continue
            cycles += 1
            stw1, assist, bg, idle, stw2 = (float(m_.group(i)) for i in range(3, 8))
            cpu_ms += stw1 + assist + bg + stw2          # idle-time marking uses otherwise idle Ps: not counted
            live.append(int(m_.group(10)))
            goal.append(int(m_.group(11)))
    span = max(1e-9, u1 - u0)
    return {
        "gc_cycles": cycles,
        "gc_per_s": round(cycles / span, 2),
        "gc_cpu_cores": round(cpu_ms / 1000 / span, 4),
        "live_heap_mb": round(statistics.mean(live), 2) if live else None,
        "live_heap_mb_sd": round(statistics.pstdev(live), 2) if len(live) > 1 else None,
        "heap_goal_mb": round(statistics.mean(goal), 2) if goal else None,
    }


PSS_FILE = re.compile(r"^Pss_File:\s+(\d+) kB")
PSS_ANON = re.compile(r"^Pss_Anon:\s+(\d+) kB")


def first_match(path, rx, scale=1.0):
    """First group of the first matching line of a text file (end-of-run snapshots), scaled; None if absent."""
    if Path(path).exists():
        for line in Path(path).read_text(errors="replace").splitlines():
            m_ = rx.match(line.strip())
            if m_:
                return round(int(m_.group(1)) * scale, 1)
    return None


def m(k6, name):
    """Measure-phase sub-metric."""
    return k6[f"{name}{{phase:measure}}"]


def dropped(k6, run, names=None):
    """Requests missing from the measure phase: target rate x window length minus requests delivered, per window
    (k6 dropped_iterations carries no phase tag). Closed-loop runs (calibration) have no target: None."""
    if run.get("closed_vus") not in ("", None) or not run.get("rate"):
        return None
    win = run.get("window_s") or run["measure_s"]
    counts = {k[len("reqs{win:"):-1]: v["values"]["count"] for k, v in k6.items() if k.startswith("reqs{win:m")}
    if names:
        return int(sum(max(0, run["rate"] * win - counts.get(n, 0)) for n in names))
    if counts:
        missing = 0
        for i, name in enumerate(sorted(counts)):
            length = min(win, run["measure_s"] - i * win)
            missing += max(0, run["rate"] * length - counts[name])
        return int(missing)
    return None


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


def window_latency(k6, stat, names=None):
    """Latency statistic per k6 measure window (win=m000, m001, ...), optionally only the given windows."""
    keys = sorted(k for k in k6 if k.startswith("grpc_req_duration{win:m"))
    if names:
        keys = [f"grpc_req_duration{{win:{n}}}" for n in names]
    return [k6[k]["values"][stat] for k in keys]


def analyze_run(d: Path):
    run = json.loads((d / "run.json").read_text())
    k6 = json.loads((d / "k6-summary.json").read_text())["metrics"]
    rows = load_samples(d / "samples.csv")

    t0, t1, names = bounds(run)  # measure window, or the level's analysis window (windows.py)
    measure_s = (t1 - t0) / 1000.0
    u0 = (t0 - run["start_epoch_ms"]) / 1000.0  # ~ seconds since process start (gctrace @T)
    u1 = (t1 - run["start_epoch_ms"]) / 1000.0

    if names:  # analysis window: k6 per-minute windows inside it
        span_s = len(names) * (run.get("window_s") or 60)
        reqs = sum(k6[f"reqs{{win:{n}}}"]["values"]["count"] for n in names)
        dur = {stat: statistics.mean(window_latency(k6, stat, names)) for stat in ("med", "p(90)", "p(99)", "avg")}
        dur["max"] = max(window_latency(k6, "max", names))
    else:
        span_s = run["measure_s"]
        dur = m(k6, "grpc_req_duration")["values"]
        reqs = m(k6, "reqs")["values"]["count"]
    app_cores = delta_rate(rows, "app_cpu_usec", t0, t1)
    user_cores = delta_rate(rows, "app_user_usec", t0, t1)
    rss_avg, rss_max = window_stats(rows, "app_rss_kb", t0, t1, 1 / 1024)
    anon_avg, anon_max = window_stats(rows, "app_mem_anon", t0, t1, 1 / 1048576)
    host_busy = None
    w = [r for r in rows if t0 <= r["ts_ms"] <= t1]
    if len(w) >= 2:
        host_busy = (w[-1]["host_busy_jiffies"] - w[0]["host_busy_jiffies"]) / (
            w[-1]["host_total_jiffies"] - w[0]["host_total_jiffies"])
    rate = reqs / span_s
    all_reqs = k6["reqs"]["values"]["count"]
    pg_cores = delta_rate(rows, "pg_cpu_usec", t0, t1)

    out = {
        "run": d.name,
        "variant": run["variant"],
        "agent": run["agent"],
        "traced": run["traced"],
        "target_rps": run["rate"],
        "achieved_rps": round(rate, 1),
        "failed_rate": m(k6, "failed")["values"]["rate"],
        "dropped": dropped(k6, run, names),
        "lat_p50_ms": round(dur["med"], 3),
        "lat_p90_ms": round(dur["p(90)"], 3),
        "lat_p99_ms": round(dur["p(99)"], 3),
        "lat_max_ms": round(dur["max"], 3),
        "lat_avg_ms": round(dur["avg"], 3),
        "app_cpu_cores": round(app_cores, 3) if app_cores is not None else None,
        "cpu_ms_per_req": round(app_cores * 1000 / rate, 4) if app_cores else None,
        "cpu_user_share": round(user_cores / app_cores, 3) if app_cores and user_cores else None,
        "rss_avg_mb": round(rss_avg, 1) if rss_avg else None,
        "rss_max_mb": round(rss_max, 1) if rss_max else None,
        "anon_avg_mb": round(anon_avg, 1) if anon_avg else None,
        "pg_cpu_cores": round(pg_cores or 0, 3),
        "pg_cpu_ms_per_req": round((pg_cores or 0) * 1000 / rate, 4) if rate else None,
        "k6_cpu_cores": round(delta_rate(rows, "k6_cpu_usec", t0, t1) or 0, 3),
        "col_cpu_cores": round(delta_rate(rows, "col_cpu_usec", t0, t1) or 0, 3),
        "host_busy_pct": round(host_busy * 100, 1) if host_busy is not None else None,
        "startup_ready_ms": run["ready_ms"],
        "startup_cpu_ms": round(run["startup_cpu_usec"] / 1000, 1),
        "startup_rss_mb": round(run["startup_rss_kb"] / 1024, 1),
        "binary_mb": round(Path(run["app_bin"]).stat().st_size / 1048576, 1) if Path(run["app_bin"]).exists() else None,
        "spans_accepted": run["spans_accepted"],
        "spans_per_req": round(run["spans_accepted"] / max(1, all_reqs), 3),  # all requests incl. warmup
        "measure_window_s": round(measure_s, 1),
    }
    out.update(gctrace(d / "bench-app.log", u0, u1))
    if app_cores:
        out["gc_cpu_share"] = round(out["gc_cpu_cores"] / app_cores, 3)
    threads = [r["app_threads"] for r in rows if t0 <= r["ts_ms"] <= t1 and r.get("app_threads")]
    out.update({
        "threads_avg": round(statistics.mean(threads), 1) if threads else None,
        # end-of-run snapshot (/proc/<pid>/smaps_rollup): file-backed = the mapped binary; anon = heap, stacks
        "file_mapped_mb": first_match(d / "smaps_rollup.txt", PSS_FILE, 1 / 1024),
        "anon_pss_end_mb": first_match(d / "smaps_rollup.txt", PSS_ANON, 1 / 1024),
    })

    # Noise inside the run: SD over 60 s slices (CPU), over samples (memory), over k6 windows (latency).
    cores_sl = slice_values(rows, "app_cpu_usec", t0, t1)
    rate = reqs / span_s
    rss = [r["app_rss_kb"] / 1024 for r in rows if t0 <= r["ts_ms"] <= t1 and r.get("app_rss_kb")]
    out.update({
        "slices": len(cores_sl),
        "app_cpu_cores_sd": sd(cores_sl, 3),
        "cpu_ms_per_req_sd": sd([c * 1000 / rate for c in cores_sl]) if rate else None,
        "rss_avg_mb_sd": sd(rss, 1),
        "lat_windows": len(window_latency(k6, "med", names)),
        "lat_p50_ms_sd": sd(window_latency(k6, "med", names), 3),
        "lat_p90_ms_sd": sd(window_latency(k6, "p(90)", names), 3),
        "lat_p99_ms_sd": sd(window_latency(k6, "p(99)", names), 3),
    })
    # Latency is skewed (occasional bad windows): also keep the best/worst window for asymmetric whiskers.
    for key, stat in (("lat_p50_ms", "med"), ("lat_p90_ms", "p(90)"), ("lat_p99_ms", "p(99)")):
        vals = window_latency(k6, stat, names)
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
             "rss_avg_mb": "MB", "anon_avg_mb": "MB", "live_heap_mb": "MB", "heap_goal_mb": "MB",
             "file_mapped_mb": "MB", "anon_pss_end_mb": "MB", "binary_mb": "MB", "threads_avg": "",
             "startup_ready_ms": "ms", "startup_cpu_ms": "ms", "startup_rss_mb": "MB"}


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
        agg = {"target_rps": rate, "variant": variant, "agent": rs[0]["agent"], "traced": rs[0]["traced"],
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
        ("cpu_user_share", "CPU user share"),
        ("gc_per_s", "GC cycles per second"),
        ("gc_cpu_cores", "GC CPU, cores (gctrace, without idle marking)"),
        ("rss_avg_mb", "Memory: RSS whole process, MB"),
        ("anon_avg_mb", "Memory: cgroup anonymous (heap, stacks), MB"),
        ("live_heap_mb", "Memory: Go live heap after GC, MB"),
        ("heap_goal_mb", "Memory: Go heap goal, MB"),
        ("file_mapped_mb", "Memory: file-backed (mapped binary), MB (end of run)"),
        ("binary_mb", "Binary size, MB"),
        ("threads_avg", "OS threads"),
        ("pg_cpu_ms_per_req", "PostgreSQL CPU per request, ms (same work in every variant)"),
        ("k6_cpu_cores", "k6 CPU, cores"),
        ("startup_ready_ms", "Startup to first response, ms"),
        ("startup_cpu_ms", "Startup CPU, ms"),
        ("startup_rss_mb", "Startup RSS, MB"),
        ("spans_per_req", "Spans exported per request (whole run)"),
    ]
    lines = []
    for rate in sorted(by_rate):
        v = by_rate[rate]
        base = v.get("baseline")
        others = [n for n in ORDER if n in v]
        both = "native" in v and "agent" in v   # extra column: agent relative to native
        n_runs = sorted({r.get("n_runs", 1) for r in v.values()})
        runs_note = f" ({'/'.join(map(str, n_runs))} runs per variant)" if n_runs != [1] else ""
        lines.append(f"\n### {rate} req/s{runs_note}\n")
        lines.append("| Metric | baseline | " + " | ".join(f"{n} | Δ {n}" for n in others)
                     + (" | Δ agent vs native" if both else "") + " |")
        lines.append("|---|---|" + "---|---|" * len(others) + ("---|" if both else ""))
        for key, label in metrics:
            cells = [label, fmt_val(base, key)]
            for name in others:
                r = v.get(name)
                cells += [fmt_val(r, key), delta(r, base, key)]
            if both:
                cells.append(delta(v["agent"], v["native"], key))
            lines.append("| " + " | ".join(cells) + " |")
        checks = []
        for name, r in v.items():
            if r["failed_rate"] or (r["dropped"] or 0) > 0.005 * r["target_rps"] * r["measure_window_s"]:
                checks.append(f"{name}: failed_rate={r['failed_rate']} dropped={r['dropped']}")
            if r["traced"] and not r["spans_accepted"]:
                checks.append(f"{name}: NO SPANS RECEIVED")
        lines.append("\nValidity: " + ("; ".join(checks) if checks else "no failed or dropped requests; traced runs exported spans."))
        if n_runs == [1]:
            lines.append(f"\n± = standard deviation inside the run: CPU over {SLICE_S} s slices, RSS over 1 s samples, "
                         "latency over k6 windows. \"≈ noise\" = difference smaller than the combined SD of the two runs.")
        else:
            lines.append("\nValues are means over the repeated runs; ± = standard deviation BETWEEN the runs "
                         "(run-to-run noise). \"≈ noise\" = difference smaller than the combined between-run SD.")
    return "\n".join(lines)




# End-of-run snapshots and startup values have no spread inside a run. Their tolerance is the SD across the
# variant's analysed runs (the same quantity measured once per run; independent of the load level).
SNAPSHOT_KEYS = ("file_mapped_mb", "anon_pss_end_mb", "binary_mb", "startup_ready_ms", "startup_cpu_ms", "startup_rss_mb")


def add_snapshot_sd(results):
    for key in SNAPSHOT_KEYS:
        by_v = {}
        for r in results:
            if isinstance(r.get(key), (int, float)):
                by_v.setdefault(r["variant"], []).append(r[key])
        for r in results:
            vals = by_v.get(r["variant"], [])
            if len(vals) > 1 and r.get(f"{key}_sd") is None:
                r[f"{key}_sd"] = round(statistics.pstdev(vals), 3)


def main():
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src
    dst.mkdir(parents=True, exist_ok=True)
    results = [analyze_run(d) for d in sorted(src.iterdir()) if (d / "run.json").exists() and (d / "k6-summary.json").exists()]
    add_snapshot_sd(results)
    (dst / "summary.json").write_text(json.dumps(results, indent=1))
    (dst / "summary-agg.json").write_text(json.dumps(aggregate(results), indent=1))   # one record per level + variant
    with open(dst / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()), extrasaction="ignore")
        w.writeheader()
        w.writerows(results)
    md = comparison_md(results)
    (dst / "comparison.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
