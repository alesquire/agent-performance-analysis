#!/usr/bin/env bash
# 1 Hz sampler of cgroup + process counters. Works the same for JFR and non-JFR variants.
# Usage: sampler.sh <out.csv> <app-pid>
out=$1
pid=$2
cg=/sys/fs/cgroup/system.slice

val() { awk -v k="$2" '$1==k {print $2}' "$1" 2>/dev/null || echo; }

echo "ts_ms,app_cpu_usec,app_user_usec,app_sys_usec,app_throttled_usec,app_mem_current,app_mem_anon,app_mem_file,app_rss_kb,app_threads,col_cpu_usec,col_rss_kb,k6_cpu_usec,host_busy_jiffies,host_total_jiffies" > "$out"
while kill -0 "$pid" 2>/dev/null; do
  a=$cg/bench-app.service
  read -r _ u n s i w q sq st _ < /proc/stat
  rss=$(awk '/^VmRSS/ {print $2}' /proc/$pid/status 2>/dev/null)
  thr=$(awk '/^Threads/ {print $2}' /proc/$pid/status 2>/dev/null)
  colpid=$(cat $cg/bench-col.service/cgroup.procs 2>/dev/null | head -1)
  colrss=$( [[ -n $colpid ]] && awk '/^VmRSS/ {print $2}' /proc/$colpid/status 2>/dev/null)
  echo "$(date +%s%3N),$(val $a/cpu.stat usage_usec),$(val $a/cpu.stat user_usec),$(val $a/cpu.stat system_usec),$(val $a/cpu.stat throttled_usec),$(cat $a/memory.current 2>/dev/null),$(val $a/memory.stat anon),$(val $a/memory.stat file),$rss,$thr,$(val $cg/bench-col.service/cpu.stat usage_usec),$colrss,$(val $cg/bench-k6.service/cpu.stat usage_usec),$((u+n+s+q+sq+st)),$((u+n+s+i+w+q+sq+st))" >> "$out"
  sleep 1
done
