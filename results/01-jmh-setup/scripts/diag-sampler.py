#!/usr/bin/env python3
"""Diagnostic sampler for root-causing CPU instability (DIAG=1 runs only). Run as root, pinned to misc vCPUs.

Usage: diag-sampler.py <out_dir> <app-pid>

Writes (raw monotonic timestamps + wall clock, like sampler.py):
  vcpus.csv    every 1 s, per vCPU: busy / steal / total jiffies, schedstat run time and run-queue wait (ns),
               NET_RX / NET_TX softirq counts; plus system-wide procs_running and context switches
  threads.csv  every 5 s, app CPU ticks (utime+stime) summed per thread group (tomcat-exec, gc, c2, jfr, ...)
"""
import os
import re
import sys
import time

CLK = time.CLOCK_MONOTONIC_RAW
GROUPS = [
    (re.compile(r"^http-nio-\d+-e"), "tomcat-exec"),   # /proc truncates thread names to 15 characters
    (re.compile(r"^http-nio-\d+-[PAC]"), "tomcat-io"),
    (re.compile(r"^GC Thread|^G1 "), "gc"),
    (re.compile(r"^C2 Compiler"), "jit-c2"),
    (re.compile(r"^C1 Compiler"), "jit-c1"),
    (re.compile(r"^JFR"), "jfr"),
    (re.compile(r"^BatchSpanProce"), "otel-bsp"),
    (re.compile(r"^OkHttp|^otel|^java-sdk-http"), "otel-export"),
    (re.compile(r"^VM Thread"), "vm-thread"),
    (re.compile(r"^HikariPool|^H2 "), "db"),
]


def group(name):
    for rx, g in GROUPS:
        if rx.search(name):
            return g
    return "other"


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def vcpu_rows():
    stat, sched, soft = read("/proc/stat"), read("/proc/schedstat"), read("/proc/softirqs")
    cpus = {}
    procs_running = ctxt = 0
    for line in stat.splitlines():
        p = line.split()
        if re.match(r"^cpu\d+$", p[0]):
            v = [int(x) for x in p[1:9]]
            cpus[int(p[0][3:])] = {"busy": v[0] + v[1] + v[2] + v[5] + v[6], "steal": v[7], "total": sum(v)}
        elif p[0] == "procs_running":
            procs_running = int(p[1])
        elif p[0] == "ctxt":
            ctxt = int(p[1])
    for line in sched.splitlines():
        p = line.split()
        if p and re.match(r"^cpu\d+$", p[0]) and int(p[0][3:]) in cpus:
            # schedstat v15: cpuN yld x x x x x run_ns wait_ns timeslices
            cpus[int(p[0][3:])].update(run_ns=int(p[7]), wait_ns=int(p[8]))
    soft_lines = soft.splitlines()
    if soft_lines:
        for line in soft_lines[1:]:
            p = line.split()
            if p and p[0] in ("NET_RX:", "NET_TX:"):
                for i, val in enumerate(p[1:]):
                    if i in cpus:
                        cpus[i][p[0][:-1].lower()] = int(val)
    return cpus, procs_running, ctxt


def thread_groups(pid):
    out = {}
    try:
        tasks = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return out
    for t in tasks:
        s = read(f"/proc/{pid}/task/{t}/stat")
        if not s:
            continue
        name = s[s.index("(") + 1:s.rindex(")")]
        rest = s[s.rindex(")") + 2:].split()
        ticks = int(rest[11]) + int(rest[12])  # utime + stime
        g = group(name)
        out[g] = out.get(g, 0) + ticks
    return out


def main():
    out, pid = sys.argv[1], sys.argv[2]
    vf = open(os.path.join(out, "vcpus.csv"), "w", buffering=1)
    tf = open(os.path.join(out, "threads.csv"), "w", buffering=1)
    vf.write("ts_ms,raw_ms,cpu,busy,steal,total,run_ns,wait_ns,net_rx,net_tx,procs_running,ctxt\n")
    tf.write("ts_ms,raw_ms,group,ticks\n")
    nxt = time.clock_gettime(CLK)
    i = 0
    while os.path.exists(f"/proc/{pid}"):
        ts, raw = int(time.time() * 1000), f"{time.clock_gettime(CLK) * 1000:.3f}"
        cpus, pr, ctxt = vcpu_rows()
        for c, v in sorted(cpus.items()):
            vf.write(f"{ts},{raw},{c},{v['busy']},{v['steal']},{v['total']},{v.get('run_ns', '')},{v.get('wait_ns', '')},"
                     f"{v.get('net_rx', '')},{v.get('net_tx', '')},{pr},{ctxt}\n")
        if i % 5 == 0:
            for g, ticks in sorted(thread_groups(pid).items()):
                tf.write(f"{ts},{raw},{g},{ticks}\n")
        i += 1
        nxt += 1.0
        time.sleep(max(0.0, nxt - time.clock_gettime(CLK)))


if __name__ == "__main__":
    main()
