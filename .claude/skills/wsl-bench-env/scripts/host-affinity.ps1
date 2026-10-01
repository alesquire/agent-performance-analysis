# Pins the WSL VM (process vmmemWSL) to one logical CPU per physical core: even CPUs 0,2,...,30.
# Windows numbers SMT siblings 2k/2k+1 on this Ryzen 9 9950X, so two vCPUs never share a core.
# Lost on every WSL VM restart (wsl --shutdown or idle timeout) -> re-run after each start.
# Needs administrator rights. From a normal shell it re-launches itself elevated (UAC prompt):
#   powershell -ExecutionPolicy Bypass -File host-affinity.ps1
param([string] $Mask = '0x55555555')
$ErrorActionPreference = 'Stop'

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
  [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
  $log = Join-Path $env:TEMP 'host-affinity.log'
  $cmd = "& '$PSCommandPath' -Mask $Mask *> '$log'"
  Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', $cmd
  Get-Content $log
  exit
}

$p = Get-Process vmmemWSL -ErrorAction SilentlyContinue
if (-not $p) { Write-Output 'vmmemWSL not running: start WSL first (wsl -d Ubuntu-24.04 -u root -- true)'; exit 1 }
$p.ProcessorAffinity = [IntPtr][Convert]::ToInt64($Mask, 16)
$p.Refresh()
Write-Output ("vmmemWSL affinity = 0x{0:X8} ({0})" -f [int64]$p.ProcessorAffinity)
