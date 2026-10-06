#!/usr/bin/env python3
"""1 Hz sampler of cgroup + process counters for one benchmark run.

Usage: sampler.py <out.csv> <app-pid>

Task 05: the app is several processes (gunicorn master + workers). Process counters (RSS, threads, context
switches) are summed over all processes of the app cgroup; app_pss_kb (proportional set size: shared pages split
between the processes that map them) is read from smaps_rollup every PSS_EVERY samples (it walks the page tables).
<app-pid> (the master) only decides when sampling stops.

Timing uses CLOCK_MONOTONIC_RAW (the hardware TSC): in WSL2 the wall clock is stepped by host
time sync and CLOCK_MONOTONIC can be slewed by NTP, which corrupts per-second rates (tests.md §11).
Samples are taken on absolute 1 s deadlines, so the cadence does not drift.
Columns keep the names of the former sampler.sh; ts_ms is still wall clock (for aligning with k6/run.json),
raw_ms is the monotonic-raw timestamp used for all rate calculations.
"""
import os
import sys
import time

CG = "/sys/fs/cgroup/system.slice"
CLK = time.CLOCK_MONOTONIC_RAW


def kv(path):
    try:
        with open(path) as f:
            return dict(line.split()[:2] for line in f if line.strip())
    except OSError:
        return {}


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def proc_status(pid, keys):
    out = {}
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                k, _, v = line.partition(":")
                if k in keys:
                    out[k] = v.split()[0]
    except OSError:
        pass
    return out


def proc_io(pid):
    try:
        return kv(f"/proc/{pid}/io")
    except OSError:
        return {}


def ctx_switches(pid):
    """Voluntary / involuntary context switches summed over all threads of the process."""
    vol = invol = 0
    try:
        tasks = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return "", ""
    for t in tasks:
        try:
            with open(f"/proc/{pid}/task/{t}/status") as f:
                for line in f:
                    if line.startswith("voluntary_ctxt_switches"):
                        vol += int(line.split()[1])
                    elif line.startswith("nonvoluntary_ctxt_switches"):
                        invol += int(line.split()[1])
        except OSError:
            pass
    return str(vol), str(invol)


def cpu_list(spec):
    out = set()
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def cpu_jiffies(cpus):
    """(busy, steal, total) jiffies summed over the given vCPUs, from /proc/stat.
    steal = time the hypervisor did not run this vCPU although it had work."""
    busy = steal = total = 0
    with open("/proc/stat") as f:
        for line in f:
            if not line.startswith("cpu") or line.startswith("cpu "):
                continue
            parts = line.split()
            if int(parts[0][3:]) in cpus:
                v = [int(x) for x in parts[1:9]]
                busy += v[0] + v[1] + v[2] + v[5] + v[6]
                steal += v[7]
                total += sum(v)
    return busy, steal, total


def cg_pids(unit):
    return read(f"{CG}/{unit}/cgroup.procs").split()


def smaps_pss(pid):
    try:
        with open(f"/proc/{pid}/smaps_rollup") as f:
            for line in f:
                if line.startswith("Pss:"):
                    return int(line.split()[1])
    except OSError:
        pass
    return 0


PSS_EVERY = 5


def first_pid(unit):
    procs = read(f"{CG}/{unit}/cgroup.procs").split()
    return procs[0] if procs else ""


COLS = ["ts_ms", "raw_ms", "app_cpu_usec", "app_user_usec", "app_sys_usec", "app_throttled_usec",
        "app_mem_current", "app_mem_anon", "app_mem_file", "app_rss_kb", "app_pss_kb", "app_procs", "app_threads",
        "app_ctxsw_vol", "app_ctxsw_invol", "col_cpu_usec", "col_rss_kb", "k6_cpu_usec", "k6_rchar", "pg_cpu_usec", "pg_mem_current",
        "host_busy_jiffies", "host_total_jiffies", "host_steal_jiffies",
        "appcpus_busy_jiffies", "appcpus_steal_jiffies", "appcpus_total_jiffies"]


def main():
    out, pid = sys.argv[1], sys.argv[2]
    app = f"{CG}/bench-app.service"
    app_cpus = cpu_list(read(f"{app}/cpuset.cpus.effective") or read(f"{app}/cpuset.cpus"))
    with open(out, "w", buffering=1) as f:
        f.write(",".join(COLS) + "\n")
        next_t = time.clock_gettime(CLK)
        n = 0
        while os.path.exists(f"/proc/{pid}"):
            cpu = kv(f"{app}/cpu.stat")
            mem = kv(f"{app}/memory.stat")
            pids = cg_pids("bench-app.service")
            rss = thr = vol = invol = 0
            for p in pids:
                st = proc_status(p, {"VmRSS", "Threads"})
                rss += int(st.get("VmRSS", 0)); thr += int(st.get("Threads", 0))
                v, i = ctx_switches(p)
                vol += int(v or 0); invol += int(i or 0)
            pss = str(sum(smaps_pss(p) for p in pids)) if n % PSS_EVERY == 0 else ""
            n += 1
            colpid = first_pid("bench-col.service")
            colrss = proc_status(colpid, {"VmRSS"}).get("VmRSS", "") if colpid else ""
            k6pid = first_pid("bench-k6.service")
            k6io = proc_io(k6pid).get("rchar:", "") if k6pid else ""
            with open("/proc/stat") as ps:
                v = [int(x) for x in ps.readline().split()[1:9]]
            busy, total, steal = v[0] + v[1] + v[2] + v[5] + v[6] + v[7], sum(v), v[7]
            a_busy, a_steal, a_total = cpu_jiffies(app_cpus)
            row = [
                str(int(time.time() * 1000)), f"{time.clock_gettime(CLK) * 1000:.3f}",
                cpu.get("usage_usec", ""), cpu.get("user_usec", ""), cpu.get("system_usec", ""),
                cpu.get("throttled_usec", ""),
                read(f"{app}/memory.current"), mem.get("anon", ""), mem.get("file", ""),
                str(rss), pss, str(len(pids)), str(thr), str(vol), str(invol),
                kv(f"{CG}/bench-col.service/cpu.stat").get("usage_usec", ""), colrss,
                kv(f"{CG}/bench-k6.service/cpu.stat").get("usage_usec", ""), k6io,
                kv(f"{CG}/bench-pg.service/cpu.stat").get("usage_usec", ""), read(f"{CG}/bench-pg.service/memory.current"),
                str(busy), str(total), str(steal), str(a_busy), str(a_steal), str(a_total),
            ]
            f.write(",".join(row) + "\n")
            next_t += 1.0
            time.sleep(max(0.0, next_t - time.clock_gettime(CLK)))


if __name__ == "__main__":
    main()
