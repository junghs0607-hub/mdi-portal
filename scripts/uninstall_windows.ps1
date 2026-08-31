# =============================================================================
# AI Video Platform - uninstall_windows.ps1
#
# Removes the local runtime artifacts (virtualenv, caches, Remotion node deps).
# Source code is NOT touched.
#
# Usage (from the project root):
#   powershell -ExecutionPolicy Bypass -File scripts\uninstall_windows.ps1
#
# Options:
#   -RemoveEnv    Also delete .env (contains secrets - confirm before using)
#   -KeepRemotion Do not delete remotion\node_modules / remotion\out
#   -Force        Skip the confirmation prompt
# =============================================================================
param(
    [switch]$RemoveEnv,
    [switch]$KeepRemotion,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'

$ProjectDir = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectDir

$targets = @(
    (Join-Path $ProjectDir '.venv'),
    (Join-Path $ProjectDir 'logs'),
    (Join-Path $ProjectDir 'instance')
)
if (-not $KeepRemotion) {
    $targets += (Join-Path $ProjectDir 'remotion\node_modules')
    $targets += (Join-Path $ProjectDir 'remotion\out')
}
if ($RemoveEnv) {
    $targets += (Join-Path $ProjectDir '.env')
}

Write-Host 'The following items will be deleted (if present):' -ForegroundColor Yellow
foreach ($t in $targets) {
    if (Test-Path $t) { Write-Host "  - $t" }
}
Write-Host ''
Write-Host 'Source code (app/, remotion/src, scripts/, etc.) is NOT deleted.'

if (-not $Force) {
    $ans = Read-Host 'Proceed? (y/N)'
    if ($ans -ne 'y' -and $ans -ne 'Y') {
        Write-Host 'Aborted.'
        exit 0
    }
}

foreach ($t in $targets) {
    if (Test-Path $t) {
        Remove-Item $t -Recurse -Force
        Write-Host ("Removed {0}" -f $t)
    }
}

Write-Host ''
Write-Host 'Uninstall complete.' -ForegroundColor Green
if (-not $RemoveEnv) {
    Write-Host 'Note: .env was kept. Delete it manually if you no longer need the secrets.'
}
exit 0
