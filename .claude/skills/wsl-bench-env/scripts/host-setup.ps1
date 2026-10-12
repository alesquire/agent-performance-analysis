# Host (Windows) side of the benchmark environment. Run in a normal (non-admin) PowerShell:
#   powershell -ExecutionPolicy Bypass -File host-setup.ps1 -Network nat        # benchmarks
#   powershell -ExecutionPolicy Bypass -File host-setup.ps1 -Network mirrored   # downloads/installs
# Writes C:\Users\<user>\.wslconfig and activates the "High performance" power plan.
# A changed .wslconfig takes effect only after `wsl --shutdown` (this script does NOT shut WSL down,
# because that also stops Docker Desktop and resets the vmmemWSL affinity).
param(
  [ValidateSet('nat', 'mirrored')] [string] $Network = 'nat',
  [switch] $SkipPowerPlan
)
$ErrorActionPreference = 'Stop'

$cfg = Join-Path $env:USERPROFILE '.wslconfig'
$lines = @(
  '[wsl2]',
  'processors=16',
  'memory=32GB',
  'swap=0',
  '# Benchmarks run in NAT mode: mirrored mode limits ephemeral ports to 4096 and makes getifaddrs()',
  '# hang up to ~1 s under load (see results/01-java-agent/tests.md section 11).',
  '# NAT mode has no internet on this host: switch to mirrored only to download/install software.',
  "networkingMode=$Network"
)
if ($Network -eq 'mirrored') { $lines += 'dnsTunneling=true' }
$new = ($lines -join "`r`n") + "`r`n"
$old = if (Test-Path $cfg) { [IO.File]::ReadAllText($cfg) } else { '' }
if ($old -ne $new) {
  if ($old) { Copy-Item $cfg "$cfg.bak" -Force }
  [IO.File]::WriteAllText($cfg, $new, (New-Object Text.UTF8Encoding $false))
  Write-Output ".wslconfig written (networkingMode=$Network). Run 'wsl --shutdown' to apply."
} else {
  Write-Output ".wslconfig unchanged (networkingMode=$Network)."
}

if (-not $SkipPowerPlan) {
  # High performance = no core parking. Balanced caused two-level CPU at 60% load (tests.md 11.9).
  # Restore Balanced later with: powercfg /setactive 381b4222-f694-41f0-9685-ff5bb260df2e
  $hp = '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'
  powercfg /setactive $hp
  if ($LASTEXITCODE -ne 0) {
    # Plan hidden on some installs: recreate it from the built-in scheme, then activate.
    powercfg /duplicatescheme $hp | Out-Null
    powercfg /setactive $hp
  }
  Write-Output ("power plan: " + (powercfg /getactivescheme))
}
