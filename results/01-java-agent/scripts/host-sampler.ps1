# Windows host sampler, 1 Hz, CSV to stdout. Started from WSL by run-one.sh (via powershell.exe).
# WMI classes are used because counter paths for typeperf/Get-Counter are localized on this Windows.
#   unix_ms, perf_pct (clock vs base, >100 = boost), utility_pct, busy_pct (% Processor Time), freq_mhz (base)
param([int]$Seconds = 60, [string]$StopFile = "")
"unix_ms,perf_pct,utility_pct,busy_pct,base_mhz"
$sw = [Diagnostics.Stopwatch]::StartNew()
for ($i = 0; $i -lt $Seconds; $i++) {
    if ($StopFile -and (Test-Path $StopFile)) { break }
    $p = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -Filter "Name='_Total'"
    "{0},{1},{2},{3},{4}" -f [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds(), $p.PercentProcessorPerformance,
        $p.PercentProcessorUtility, $p.PercentProcessorTime, $p.ProcessorFrequency
    $wait = ($i + 1) * 1000 - $sw.ElapsedMilliseconds
    if ($wait -gt 0) { Start-Sleep -Milliseconds $wait }
}
