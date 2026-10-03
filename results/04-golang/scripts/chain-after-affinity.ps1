# Windows side, task 04: keep the WSL VM up, re-apply the vmmemWSL affinity (UAC prompt), then start gate -> final.
#   Start-Process powershell -WindowStyle Hidden -ArgumentList '-ExecutionPolicy','Bypass','-File','<this file>'
# Why: WSL shut the VM down when it was idle between commands (2026-10-03 13:59, systemd units do not count as
# activity), which drops the affinity. A wsl.exe session holding `sleep infinity` keeps the VM up.
# Progress lines go to results/04-golang/raw/chain-status.log.
$ErrorActionPreference = 'Continue'
$distro = 'Ubuntu-24.04-go'
$scripts = Split-Path -Parent $MyInvocation.MyCommand.Path
$status = Join-Path (Split-Path -Parent $scripts) 'raw\chain-status.log'
function Log($m) { "$(Get-Date -Format s) $m" | Add-Content -Path $status -Encoding utf8 }

# 1. hold the VM: a hidden wsl.exe session that never ends
$hold = Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" | Where-Object { $_.CommandLine -match 'sleep infinity' }
if (-not $hold) {
  Start-Process wsl.exe -WindowStyle Hidden -ArgumentList '-d', $distro, '-u', 'root', '--', 'sleep', 'infinity'
  Log 'VM hold session started (wsl.exe sleep infinity)'
} else { Log 'VM hold session already running' }

# 2. affinity: elevates itself (UAC prompt) and waits for the user. An unanswered prompt closes after ~2 min
#    (2026-10-03 14:24), so ask again after a short pause, for up to 8 hours.
$log = Join-Path $env:TEMP 'host-affinity.log'
$deadline = (Get-Date).AddHours(8)
$text = ''
while ((Get-Date) -lt $deadline) {
  Remove-Item $log -ErrorAction SilentlyContinue
  Log 'requesting vmmemWSL affinity (UAC prompt waiting for the user)'
  & powershell -NoProfile -ExecutionPolicy Bypass -File 'D:\Puzzle\jfr\JFR\.claude\skills\wsl-bench-env\scripts\host-affinity.ps1' 2>&1 | Out-Null
  $text = if (Test-Path $log) { (Get-Content $log -Raw).Trim() } else { '' }
  Log "affinity result: $text"
  if ($text -match '0x55555555') { break }
  Start-Sleep -Seconds 60
}
if ($text -notmatch '0x55555555') { Log 'affinity NOT applied within 8 h: final campaign not started'; exit 1 }

# 3. gate -> final inside the VM (waits for a running gate check to finish first)
Log 'starting gate -> final'
wsl.exe -d $distro -u root -- bash /mnt/d/Puzzle/jfr/JFR/results/04-golang/scripts/start-final-chain.sh 2>&1 | ForEach-Object { Log $_ }
