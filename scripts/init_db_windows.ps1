# =============================================================================
# AI Video Platform - init_db_windows.ps1
#
# Creates the PostgreSQL role + database the app needs (one-time).
# Corresponds to Linux/macOS `scripts/init_db.sh`.
#
# Requires a running PostgreSQL server and the `psql` client (installed with
# PostgreSQL - usually added to PATH by the Windows installer).
#
# Usage (from the project root, after running install_windows.ps1):
#   powershell -ExecutionPolicy Bypass -File scripts\init_db_windows.ps1
#
# Options:
#   -SuperUser postgres          PostgreSQL superuser for bootstrap (default:
#                                DB_SUPERUSER from .env, else 'postgres')
#   -SuperPassword secret        Superuser password (default: DB_SUPERPASSWORD
#                                from .env, else prompted interactively)
#
# DB role/database name + password are read from .env
# (DATABASE_URL or DB_* variables).
#
# All SQL is idempotent (safe to re-run) and built from templates so that
# values with special characters are quoted correctly.
# =============================================================================
param(
    [string]$SuperUser = '',
    [string]$SuperPassword = ''
)

$ErrorActionPreference = 'Stop'

$ProjectDir = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectDir

function Esc([string]$s) { return $s.Replace("'", "''") }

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

$envFile = Read-DotEnv (Join-Path $ProjectDir '.env')
if ($envFile.Count -eq 0) {
    Write-Host '.env not found - run scripts\install_windows.ps1 first.' -ForegroundColor Red
    exit 1
}

# --- DB settings (.env -> defaults) -----------------------------------------
$dbHost = '127.0.0.1'
$dbPortNum = 5432
$dbName = 'aivideo'
$dbUser = 'aivideo'
$dbPassword = 'aivideo_password'

if ($envFile.ContainsKey('DATABASE_URL') -and $envFile['DATABASE_URL']) {
    $u = [System.Uri]$envFile['DATABASE_URL']
    if ($u.Host) { $dbHost = $u.Host }
    if ($u.Port -gt 0) { $dbPortNum = $u.Port }
    if ($u.UserInfo) { $dbUser = $u.UserInfo }
    $dbPassword = $u.Password
    $dbName = $u.AbsolutePath.TrimStart('/')
}
foreach ($k in @('DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER', 'DB_PASSWORD')) {
    if ($envFile.ContainsKey($k) -and $envFile[$k]) {
        switch ($k) {
            'DB_HOST'     { $dbHost = $envFile[$k] }
            'DB_PORT'     { $dbPortNum = [int]$envFile[$k] }
            'DB_NAME'     { $dbName = $envFile[$k] }
            'DB_USER'     { $dbUser = $envFile[$k] }
            'DB_PASSWORD' { $dbPassword = $envFile[$k] }
        }
    }
}

# --- Superuser credentials ----------------------------------------------------
if (-not $SuperUser) {
    if ($envFile.ContainsKey('DB_SUPERUSER') -and $envFile['DB_SUPERUSER']) { $SuperUser = $envFile['DB_SUPERUSER'] }
    else { $SuperUser = 'postgres' }
}
if (-not $SuperPassword) {
    if ($envFile.ContainsKey('DB_SUPERPASSWORD') -and $envFile['DB_SUPERPASSWORD']) { $SuperPassword = $envFile['DB_SUPERPASSWORD'] }
    else {
        $secure = Read-Host ("PostgreSQL superuser password ({0})" -f $SuperUser) -AsSecureString
        $SuperPassword = [System.Net.NetworkCredential]::new('', $secure).Password
    }
}

# --- Locate psql ---------------------------------------------------------------
$psqlCmd = Get-Command psql -ErrorAction SilentlyContinue
$psqlExe = ''
if ($psqlCmd) {
    $psqlExe = $psqlCmd.Source
} else {
    $candidates = @(Get-ChildItem 'C:\Program Files\PostgreSQL' -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^\d+$' } |
        Sort-Object { [int]$_.Name } -Descending |
        ForEach-Object { Join-Path $_.FullName 'bin\psql.exe' } |
        Where-Object { Test-Path $_ })
    if ($candidates.Count -gt 0) { $psqlExe = $candidates[0] }
}
if (-not $psqlExe) {
    Write-Host 'psql was not found. Install PostgreSQL 16+ (the Windows installer adds it to PATH), then re-run.' -ForegroundColor Red
    exit 1
}

$env:PGPASSWORD = $SuperPassword

function Invoke-Psql([string]$Sql) {
    Write-Host '  -> ' $Sql.Replace("`n", ' ').Substring(0, [Math]::Min(70, $Sql.Replace("`n", ' ').Length))
    & $psqlExe -h $dbHost -p ([string]$dbPortNum) -U $SuperUser -d postgres -v ON_ERROR_STOP=1 -c $Sql
    if ($LASTEXITCODE -ne 0) { throw "psql failed (exit $LASTEXITCODE)." }
}

$userStr = Esc $dbUser
$pwStr   = Esc $dbPassword
$nameStr = Esc $dbName

Write-Host ("Creating PostgreSQL role/database: {0}@{1}:{2}/{3}" -f $dbUser, $dbHost, $dbPortNum, $dbName)

# --- [1/3] Role (create or update password) ----------------------------------
Write-Host '[1/3] Role'
$roleSql = @'
DO $q$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='@USER@') THEN
    CREATE ROLE "@USERID@" LOGIN PASSWORD '@PW@';
  ELSE
    ALTER ROLE "@USERID@" WITH LOGIN PASSWORD '@PW@';
  END IF;
END
$q$;
'@.Replace('@USER@', $userStr).Replace('@USERID@', $dbUser).Replace('@PW@', $pwStr)
Invoke-Psql $roleSql

# --- [2/3] Database -----------------------------------------------------------
Write-Host '[2/3] Database'
$dbSql = @'
DO $q$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_database WHERE datname='@DB@') THEN
    EXECUTE 'CREATE DATABASE "DBID_PLACEHOLDER" OWNER "USERID_PLACEHOLDER"';
  END IF;
END
$q$;
'@.Replace('@DB@', $nameStr).Replace('DBID_PLACEHOLDER', $dbName).Replace('USERID_PLACEHOLDER', $dbUser)
Invoke-Psql $dbSql

# --- [3/3] Grants --------------------------------------------------------------
Write-Host '[3/3] Grants'
$grantSql = "GRANT ALL PRIVILEGES ON DATABASE ""$dbName"" TO ""$dbUser"";"
Invoke-Psql $grantSql

Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue

Write-Host ''
Write-Host 'PostgreSQL is ready:' -ForegroundColor Green
Write-Host ("  host     : {0}:{1}" -f $dbHost, $dbPortNum)
Write-Host ("  database : {0}" -f $dbName)
Write-Host ("  database owner : {0}" -f $dbUser)
exit 0
