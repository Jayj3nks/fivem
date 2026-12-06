#Requires -Version 5.1
<#
.SYNOPSIS
    Imports all 7 staged Qbox + NPWD 3.16.0 + srp_* SQL schemas into local MariaDB qbox_dev.
    Optionally resets qbox_dev only when -FreshDevDb is explicitly passed (LOCAL DEV ONLY).
#>
[CmdletBinding()]
param(
    [switch]$FreshDevDb
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $RepoRoot '.local'
$StageDir = Join-Path $LocalDir 'server-data'
$EnvFile = Join-Path $LocalDir '.env.local'
$MariaCli = Join-Path $LocalDir 'mariadb\bin\mariadb.exe'

if (-not (Test-Path -LiteralPath $StageDir)) {
    throw "Staged server-data not found at $StageDir. Run: python .\scripts\stage-local-p0.py"
}
if (-not (Test-Path -LiteralPath $EnvFile)) {
    throw ".local/.env.local not found. Run: .\scripts\dev-db.ps1 -Action init"
}

$envMap = @{}
Get-Content -LiteralPath $EnvFile | ForEach-Object {
    $l = $_.Trim()
    if ($l -and -not $l.StartsWith('#') -and $l.Contains('=')) {
        $p = $l.Split('=', 2)
        $envMap[$p[0].Trim()] = $p[1].Trim()
    }
}

$dbHost = $envMap['DB_HOST']
$dbPort = $envMap['DB_PORT']
$dbName = $envMap['DB_NAME']
$dbUser = $envMap['DB_USER']
$dbPass = $envMap['DB_PASS']

if ($dbHost -ne '127.0.0.1' -or $dbName -notmatch '_dev$') {
    throw "Safety guard: refusing to run dev SQL importer against host='$dbHost' db='$dbName'."
}

$sqlFiles = @(
    @{ label = 'qbox.sql'; path = (Join-Path $StageDir 'sql-manifest\qbox.sql') },
    @{ label = 'qbx_core.sql'; path = (Join-Path $StageDir 'resources\[qbx]\qbx_core\qbx_core.sql') },
    @{ label = 'vehicles.sql'; path = (Join-Path $StageDir 'resources\[qbx]\qbx_vehicles\vehicles.sql') },
    @{ label = 'vehshop.sql'; path = (Join-Path $StageDir 'resources\[qbx]\qbx_vehicleshop\vehshop.sql') },
    @{ label = 'npwd/import.sql'; path = (Join-Path $StageDir 'resources\[npwd]\npwd\import.sql') },
    @{ label = 'srp_security/install.sql'; path = (Join-Path $StageDir 'resources\[custom]\srp_security\sql\install.sql') },
    @{ label = 'srp_onboarding/install.sql'; path = (Join-Path $StageDir 'resources\[custom]\srp_onboarding\sql\install.sql') }
)

foreach ($item in $sqlFiles) {
    if (-not (Test-Path -LiteralPath $item.path)) {
        throw "Missing SQL file: $($item.label) ($($item.path))"
    }
}

$tmpCnf = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($tmpCnf, "[client]`nhost=$dbHost`nport=$dbPort`nuser=$dbUser`npassword=$dbPass`n", (New-Object System.Text.UTF8Encoding($false)))

    if ($FreshDevDb) {
        $rootCnf = [System.IO.Path]::GetTempFileName()
        try {
            [System.IO.File]::WriteAllText($rootCnf, "[client]`nhost=$dbHost`nport=$dbPort`nuser=root`npassword=$($envMap['DB_ROOT_PASS'])`n", (New-Object System.Text.UTF8Encoding($false)))
            Write-Host "Resetting local dev database '$dbName' (-FreshDevDb)..."
            & $MariaCli "--defaults-extra-file=$rootCnf" --protocol=tcp -e "DROP DATABASE IF EXISTS ``$dbName``; CREATE DATABASE ``$dbName`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; GRANT ALL PRIVILEGES ON ``$dbName``.* TO '$dbUser'@'127.0.0.1'; GRANT ALL PRIVILEGES ON ``$dbName``.* TO '$dbUser'@'localhost'; FLUSH PRIVILEGES;"
            if ($LASTEXITCODE -ne 0) { throw "Failed to recreate $dbName" }
        } finally {
            if (Test-Path $rootCnf) { Remove-Item -Force $rootCnf }
        }
    }

    foreach ($item in $sqlFiles) {
        Write-Host ("Importing {0}..." -f $item.label)
        $sqlText = [System.IO.File]::ReadAllText($item.path, [System.Text.Encoding]::UTF8)
        # Skip completely empty/comment-only SQL files gracefully
        if ([string]::IsNullOrWhiteSpace($sqlText)) {
            Write-Host ("  SKIP (empty): {0}" -f $item.label)
            continue
        }
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $MariaCli
        $psi.Arguments = "--defaults-extra-file=`"$tmpCnf`" --protocol=tcp --default-character-set=utf8mb4 $dbName"
        $psi.RedirectStandardInput = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $psi.UseShellExecute = $false
        $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
        $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
        $proc = [System.Diagnostics.Process]::Start($psi)
        $proc.StandardInput.Write($sqlText)
        $proc.StandardInput.Close()
        $stdout = $proc.StandardOutput.ReadToEnd()
        $stderr = $proc.StandardError.ReadToEnd()
        $proc.WaitForExit()
        if ($proc.ExitCode -ne 0) {
            throw "Failed importing $($item.label) (exit $($proc.ExitCode)):`n$stderr"
        }
        Write-Host ("  OK: {0}" -f $item.label)
    }

    Write-Host "`n--- Resulting tables in $dbName ---"
    $tables = & $MariaCli "--defaults-extra-file=$tmpCnf" --protocol=tcp --batch --skip-column-names $dbName -e "SHOW TABLES;"
    $tables | ForEach-Object { Write-Output "  $_" }
    Write-Output ("TOTAL TABLES: {0}" -f ($tables | Measure-Object).Count)
} finally {
    if (Test-Path $tmpCnf) { Remove-Item -Force $tmpCnf }
}
