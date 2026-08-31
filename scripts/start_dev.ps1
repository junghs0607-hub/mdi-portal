# =============================================================================
# AI Video Platform - start_dev.ps1
#
# Starts the Flask development server on Windows (auto-reload, binds 0.0.0.0).
# Corresponds to Linux/macOS `scripts/run_dev.sh`.
#
# Usage (from the project root):
#   powershell -ExecutionPolicy Bypass -File scripts\start_dev.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\start_dev.ps1 -Port 9000
# =============================================================================
param(
    [int]$Port = 0
)

$ErrorActionPreference = 'Stop'

$ProjectDir = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectDir

$VenvPy = Join-Path $ProjectDir '.venv\Scripts\python.exe'
if (-not (Test-Path $VenvPy)) {
    Write-Host '.venv not found - run the installer first:' -ForegroundColor Red
    Write-Host '  powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1'
    exit 1
}

if ($Port -gt 0) { $appPort = $Port } else { $appPort = 8000 }

$env:FLASK_ENV = 'development'
$env:FLASK_DEBUG = '1'
$env:APP_HOST = '0.0.0.0'
$env:APP_PORT = [string]$appPort

Write-Host ("Starting dev server on http://0.0.0.0:{0}" -f $appPort)
Write-Host ("Health check: http://localhost:{0}/api/health" -f $appPort)
Write-Host 'Press Ctrl+C to stop.'

& $VenvPy run.py
exit $LASTEXITCODE
