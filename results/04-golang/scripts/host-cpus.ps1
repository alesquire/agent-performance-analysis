# Windows host per-logical-CPU sampler, 1 Hz, long-format CSV to stdout (diagnostic runs, DIAG=1).
# Logical CPUs 2k and 2k+1 are the SMT siblings of physical core k (raw/host-cpu-topology.txt).
#   unix_ms, cpu, parking (1 = parked), perf_pct (clock % of base), utility_pct, busy_pct
param([int]$Seconds = 60, [string]$StopFile = "")
"unix_ms,cpu,parking,perf_pct,utility_pct,busy_pct"
$sw = [Diagnostics.Stopwatch]::StartNew()
for ($i = 0; $i -lt $Seconds; $i++) {
    if ($StopFile -and (Test-Path $StopFile)) { break }
    $ts = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    foreach ($p in Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation) {
        if ($p.Name -notmatch '^0,(\d+)$') { continue }
        "{0},{1},{2},{3},{4},{5}" -f $ts, $Matches[1], $p.ParkingStatus, $p.PercentProcessorPerformance,
            $p.PercentProcessorUtility, $p.PercentProcessorTime
    }
    $wait = ($i + 1) * 1000 - $sw.ElapsedMilliseconds
    if ($wait -gt 0) { Start-Sleep -Milliseconds $wait }
}
