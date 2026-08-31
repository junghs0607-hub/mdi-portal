# =============================================================================
# AI Video Platform - install_windows.ps1
#
# Windows one-shot setup (corresponds to Linux/macOS `scripts/setup.sh`).
#
#   [1/6] Python 3.11+ detection
#   [2/6] Virtualenv (.venv) + dependency install
#   [3/6] .env preparation (auto-generates SECRET_KEY / JWT_SECRET_KEY)
#   [4/6] Database check (PostgreSQL by default; SQLite with -UseSQLite)
#   [5/6] Remotion renderer (optional, requires Node.js 18+)
#   [6/6] App boot verification
#
# Usage (from the project root, i.e. the folder containing `app/`):
#   powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1 -UseSQLite
#
# Options:
#   -UseSQLite              Use a local SQLite file instead of PostgreSQL
#                           (no DB server needed; DATABASE_URL is set to
#                           instance\aivideo.db automatically)
#   -Port 9000              Write APP_PORT=9000 into .env
#   -InstallRemotion        Also run `npm ci` in remotion/ + headless browser
#   -SkipDbCheck            Skip the PostgreSQL reachability check
#   -DevDependencies        Install requirements-dev.txt instead of requirements.txt
#
# Safe to re-run: existing .venv / .env are kept.
# =============================================================================
param(
    [int]$Port = 0,
    [switch]$UseSQLite,
    [switch]$InstallRemotion,
    [switch]$SkipDbCheck,
    [switch]$DevDependencies
)

$ErrorActionPreference = 'Stop'

$ProjectDir = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectDir

function Write-Step([string]$Msg) {
    Write-Host ''
    Write-Host "=== $Msg ===" -ForegroundColor Cyan
}

function New-RandomKey([int]$Length = 48) {
    $chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    $sb = New-Object System.Text.StringBuilder
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $buf = New-Object byte[] 1
    for ($i = 0; $i -lt $Length; $i++) {
        $rng.GetBytes($buf)
        [void]$sb.Append($chars[[int]$buf[0] % $chars.Length])
    }
    return $sb.ToString()
}

function Read-DotEnv([string]$Path) {
    $result = @{}
    if (-not (Test-Path $Path)) { return $result }
    foreach ($line in (Get-Content $Path -Encoding UTF8)) {
        $t = $line.Trim()
        if ($t -eq '' -or $t.StartsWith('#')) { continue }
        $i = $t.IndexOf('=')
        if ($i -gt 0) {
            $result[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1).Trim()
        }
    }
    return $result
}

function Find-Python {
    $launchers = @(
        @{ Exe = 'python3.11'; Args = @() },
        @{ Exe = 'python3';    Args = @() },
        @{ Exe = 'python';     Args = @() },
        @{ Exe = 'py';         Args = @('-3.11') },
        @{ Exe = 'py';         Args = @('-3') }
    )
    foreach ($l in $launchers) {
        $cmd = Get-Command $l.Exe -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        try {
            $verArgs = @()
            if ($l.Args) { $verArgs += $l.Args }
            $verArgs += @('-c', "import sys; print('.'.join(map(str, sys.version_info[:3])))")
            $out = & $l.Exe @verArgs 2>$null
            if ($out) {
                $verStr = ($out | Select-Object -First 1).Trim()
                try {
                    $v = [version]$verStr
                    if ($v -ge [version]'3.11') {
                        return @{ Exe = $l.Exe; Args = $l.Args; Version = $verStr }
                    }
                    Write-Warning ("({0} {1}) Python {2} found, but 3.11+ is required." -f $l.Exe, ($l.Args -join ' '), $verStr)
                } catch { }
            }
        } catch { }
    }
    return $null
}

Write-Host 'AI Video Platform - Windows setup' -ForegroundColor Green
Write-Host ("Project dir: {0}" -f $ProjectDir)

# --- [1/6] Python --------------------------------------------------------
Write-Step '[1/6] Python 3.11+'
$py = Find-Python
if (-not $py) {
    Write-Host 'Python 3.11+ was not found.' -ForegroundColor Red
    Write-Host '  Download & install from https://www.python.org/downloads/'
    Write-Host "  (check 'Add python.exe to PATH' during install), then re-run this script."
    exit 1
}
Write-Host ("Using Python {0} ({1} {2})" -f $py.Version, $py.Exe, ($py.Args -join ' '))

# --- [2/6] venv + deps ---------------------------------------------------
Write-Step '[2/6] Virtualenv + dependencies'
$VenvPy = Join-Path $ProjectDir '.venv\Scripts\python.exe'
if (-not (Test-Path (Join-Path $ProjectDir '.venv'))) {
    $venvArgs = @()
    if ($py.Args) { $venvArgs += $py.Args }
    $venvArgs += @('-m', 'venv', '.venv')
    & $py.Exe @venvArgs
    if ($LASTEXITCODE -ne 0) { throw "Failed to create virtualenv." }
    Write-Host 'Created .venv'
} else {
    Write-Host '.venv already exists - keeping it.'
}
& $VenvPy -m pip install --disable-pip-version-check --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
$reqFile = 'requirements.txt'
if ($DevDependencies) { $reqFile = 'requirements-dev.txt' }
Write-Host ("Installing {0} ..." -f $reqFile)
& $VenvPy -m pip install --disable-pip-version-check -r $reqFile
if ($LASTEXITCODE -ne 0) { throw "pip install -r $reqFile failed." }

# --- [3/6] .env -----------------------------------------------------------
Write-Step '[3/6] .env'
if (Test-Path .env) {
    Write-Host '.env already exists - keeping it.'
    $envText = Get-Content .env -Raw -Encoding UTF8
    if ($Port -gt 0) {
        $envText = $envText -replace "(?m)^(APP_PORT=)\d+$", { param($m) $m.Groups[1].Value + $Port }
        [System.IO.File]::WriteAllText((Join-Path $ProjectDir '.env'), $envText)
        Write-Host ("APP_PORT set to {0}" -f $Port)
    }
} else {
    if (-not (Test-Path .env.example)) { throw '.env.example not found - is the project root correct?' }
    Copy-Item .env.example .env
    $envText = Get-Content .env -Raw -Encoding UTF8
    $envText = $envText -replace [regex]::Escape('change-me-to-a-long-random-string-0123456789'), (New-RandomKey 48)
    $envText = $envText -replace [regex]::Escape('change-me-jwt-secret-0123456789abcdef'), (New-RandomKey 48)
    if ($Port -gt 0) {
        $envText = $envText -replace "(?m)^(APP_PORT=)\d+$", { param($m) $m.Groups[1].Value + $Port }
    }
    [System.IO.File]::WriteAllText((Join-Path $ProjectDir '.env'), $envText)
    Write-Host 'Created .env from .env.example'
    Write-Host '  - SECRET_KEY / JWT_SECRET_KEY auto-generated (random 48 chars)'
    Write-Host '  - Initial admin account: check ADMIN_EMAIL / ADMIN_PASSWORD in .env'
}

if ($UseSQLite) {
    $envText = Get-Content .env -Raw -Encoding UTF8
    $dbFile = Join-Path $ProjectDir 'instance\aivideo.db'
    $sqliteUri = 'sqlite:///' + $dbFile.Replace('\', '/')
    if ($envText -match "(?m)^DATABASE_URL=.+$") {
        $envText = $envText -replace "(?m)^DATABASE_URL=.+$", { param($m) "DATABASE_URL=$sqliteUri" }
    } else {
        $envText = $envText.TrimEnd() + "`nDATABASE_URL=$sqliteUri`n"
    }
    [System.IO.File]::WriteAllText((Join-Path $ProjectDir '.env'), $envText)
    if (-not (Test-Path (Join-Path $ProjectDir 'instance'))) {
        New-Item -ItemType Directory -Path (Join-Path $ProjectDir 'instance') | Out-Null
    }
    Write-Host ("DATABASE_URL set to SQLite: {0}" -f $sqliteUri)
}

# --- [4/6] Database --------------------------------------------------------
Write-Step '[4/6] Database check'
if ($UseSQLite) {
    Write-Host 'SQLite mode - no DB server needed (file: instance\aivideo.db).'
} elseif ($SkipDbCheck) {
    Write-Host 'Skipped (-SkipDbCheck).'
} else {
    $dbHost = '127.0.0.1'
    $dbPortNum = 5432
    $cfg = Read-DotEnv (Join-Path $ProjectDir '.env')
    if ($cfg.ContainsKey('DATABASE_URL') -and $cfg['DATABASE_URL']) {
        try {
            $u = [System.Uri]$cfg['DATABASE_URL']
            if ($u.Host) { $dbHost = $u.Host }
            if ($u.Port -gt 0) { $dbPortNum = $u.Port }
        } catch { }
    }
    $pyCheck = @"
import socket, sys
try:
    socket.create_connection(('$dbHost', $dbPortNum), timeout=3)
except Exception:
    sys.exit(1)
print('ok')
"@
    $null = & $VenvPy -c $pyCheck
    if ($LASTEXITCODE -eq 0) {
        Write-Host ("PostgreSQL reachable at {0}:{1}" -f $dbHost, $dbPortNum) -ForegroundColor Green
    } else {
        Write-Warning ("Cannot reach PostgreSQL at {0}:{1}. Install/start it, or re-run with -SkipDbCheck." -f $dbHost, $dbPortNum)
        Write-Host '  Install:  https://www.postgresql.org/download/windows/   (PostgreSQL 16+)'
        Write-Host '  Docker:   docker run -d --name aivideo-pg -e POSTGRES_USER=aivideo -e POSTGRES_PASSWORD=aivideo_password -e POSTGRES_DB=aivideo -p 5432:5432 postgres:16'
    }
}

# --- [5/6] Remotion (optional) ---------------------------------------------
Write-Step '[5/6] Remotion renderer (final MP4)'
if ($InstallRemotion) {
    $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
    if (-not $nodeCmd) {
        Write-Host 'Node.js 18+ is required for Remotion: https://nodejs.org/' -ForegroundColor Red
        exit 1
    }
    $nodeVer = ((& node --version) | Select-Object -First 1).Trim().TrimStart('v')
    try {
        if ([version]$nodeVer -lt [version]'18.0.0') {
            Write-Host ("Node.js {0} is too old - 18+ required." -f $nodeVer) -ForegroundColor Red
            exit 1
        }
    } catch { }
    Write-Host ("Node.js {0} found." -f $nodeVer)
    Push-Location (Join-Path $ProjectDir 'remotion')
    try {
        if (Test-Path package-lock.json) { & npm ci } else { & npm install }
        if ($LASTEXITCODE -ne 0) { throw 'npm install failed.' }
        & npx remotion browser ensure | Out-Null
        & npm run typecheck 2>$null | Out-Null
    } finally {
        Pop-Location
    }
    Write-Host 'Remotion ready (node_modules + headless browser).' -ForegroundColor Green
} else {
    Write-Host 'Skipped. Re-run with -InstallRemotion (Node.js 18+ needed) to enable final MP4 rendering.'
}

# --- [6/6] Boot verification -------------------------------------------------
Write-Step '[6/6] App boot check'
$bootOut = & $VenvPy -c "from app import create_app; app = create_app(); print('app OK')"
if ($LASTEXITCODE -ne 0) {
    Write-Host $bootOut
    Write-Host 'App failed to boot - check the message above and .env.' -ForegroundColor Red
    exit 1
}
Write-Host $bootOut -ForegroundColor Green

Write-Host ''
Write-Host '============================================================' -ForegroundColor Green
Write-Host 'Setup complete! Next steps:' -ForegroundColor Green
Write-Host '============================================================' -ForegroundColor Green
if ($UseSQLite) {
    Write-Host '  1) Start the development server (no DB setup needed):'
    Write-Host '       powershell -ExecutionPolicy Bypass -File scripts\start_dev.ps1'
    Write-Host '  2) Open http://localhost:8000  (health: /api/health)'
    Write-Host '  (SQLite mode: database file instance\aivideo.db is created on first boot)'
} else {
    Write-Host '  1) One-time DB role/database creation (PostgreSQL superuser needed):'
    Write-Host '       powershell -ExecutionPolicy Bypass -File scripts\init_db_windows.ps1'
    Write-Host '  2) Start the development server:'
    Write-Host '       powershell -ExecutionPolicy Bypass -File scripts\start_dev.ps1'
    Write-Host '  3) Open http://localhost:8000  (health: /api/health)'
}
Write-Host '  Initial admin account: see ADMIN_EMAIL / ADMIN_PASSWORD in .env'
Write-Host 'Uninstall (optional): powershell -ExecutionPolicy Bypass -File scripts\uninstall_windows.ps1'

exit 0
