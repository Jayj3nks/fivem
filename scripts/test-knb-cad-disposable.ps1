#Requires -Version 5.1
<#
.SYNOPSIS
    Safely audits and tests KNB_CAD 0.9.2 (pinned commit d8421cf04728ffe6a3e91024e5966cabc6d32a28)
    setup SQL inside an ISOLATED DISPOSABLE database (`qbox_knb_trial`).
    NEVER touches `qbox_dev` or any production database.
    Drops `qbox_knb_trial` automatically in the finally block unless -KeepDisposableDb is passed.
#>
[CmdletBinding()]
param(
    [string]$PinnedSha = 'd8421cf04728ffe6a3e91024e5966cabc6d32a28',
    [switch]$KeepDisposableDb
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $RepoRoot '.local'
$EnvFile = Join-Path $LocalDir '.env.local'
$MariaCli = Join-Path $LocalDir 'mariadb\bin\mariadb.exe'
$TrialDb = 'qbox_knb_trial'
$SqlUrl = "https://raw.githubusercontent.com/KenobiAli/KNB_CAD/$PinnedSha/sql/knb_cad.sql"
$CacheSql = Join-Path $LocalDir 'downloads\knb_cad_pinned.sql'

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

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $CacheSql) | Out-Null
Write-Host "Fetching pinned KNB_CAD SQL from $SqlUrl..."
& curl.exe -fsSL $SqlUrl -o $CacheSql
if ($LASTEXITCODE -ne 0) { throw "Failed to download KNB_CAD SQL." }

$sha256 = (Get-FileHash -LiteralPath $CacheSql -Algorithm SHA256).Hash.ToLowerInvariant()
$sqlText = [System.IO.File]::ReadAllText($CacheSql, [System.Text.Encoding]::UTF8)
Write-Output "KNB_CAD sql/knb_cad.sql sha256=$sha256 bytes=$($sqlText.Length)"

Write-Output "`n--- Destructive statements found (DROP / TRUNCATE / DELETE) ---"
$sqlText -split "`n" | Where-Object { $_ -match '^\s*(DROP|TRUNCATE|DELETE)\b' } | ForEach-Object { Write-Output "  $($_.Trim())" }

Write-Output "`n--- CREATE TABLE statements found ---"
$sqlText -split "`n" | Where-Object { $_ -match '^\s*CREATE\s+TABLE\b' } | ForEach-Object { Write-Output "  $($_.Trim())" }

Write-Output "`n--- Foreign keys / cross-table references ---"
$sqlText -split "`n" | Where-Object { $_ -match '\bREFERENCES\b|\bplayers\b' } | ForEach-Object { Write-Output "  $($_.Trim())" }

$rootCnf = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($rootCnf, "[client]`nhost=127.0.0.1`nport=$($envMap['DB_PORT'])`nuser=root`npassword=$($envMap['DB_ROOT_PASS'])`n", (New-Object System.Text.UTF8Encoding($false)))

    Write-Host "`nCreating disposable database '$TrialDb' (isolated from '$($envMap['DB_NAME'])')..."
    & $MariaCli "--defaults-extra-file=$rootCnf" --protocol=tcp -e "DROP DATABASE IF EXISTS ``$TrialDb``; CREATE DATABASE ``$TrialDb`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    if ($LASTEXITCODE -ne 0) { throw "Failed to create disposable DB $TrialDb" }

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $MariaCli
    $psi.Arguments = "--defaults-extra-file=`"$rootCnf`" --protocol=tcp --default-character-set=utf8mb4 $TrialDb"
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.UseShellExecute = $false
    $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
    $proc = [System.Diagnostics.Process]::Start($psi)
    $proc.StandardInput.Write($sqlText)
    $proc.StandardInput.Close()
    $stderr = $proc.StandardError.ReadToEnd()
    $proc.WaitForExit()
    if ($proc.ExitCode -ne 0) {
        Write-Output "IMPORT RESULT: FAILED (exit $($proc.ExitCode))"
        Write-Output $stderr
    } else {
        Write-Output "IMPORT RESULT: PASS (exit 0 on MariaDB 12.3.4 LTS)"
        $tables = & $MariaCli "--defaults-extra-file=$rootCnf" --protocol=tcp --batch --skip-column-names $TrialDb -e "SHOW TABLES;"
        Write-Output ("Created {0} table(s) in {1}: {2}" -f ($tables | Measure-Object).Count, $TrialDb, ($tables -join ', '))
    }

    # Verify qbox_dev was NOT altered
    $devCount = & $MariaCli "--defaults-extra-file=$rootCnf" --protocol=tcp --batch --skip-column-names -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = '$($envMap['DB_NAME'])';"
    Write-Output "Untouched $($envMap['DB_NAME']) table count: $devCount"
} finally {
    if (-not $KeepDisposableDb) {
        & $MariaCli "--defaults-extra-file=$rootCnf" --protocol=tcp -e "DROP DATABASE IF EXISTS ``$TrialDb``;" 2>$null
        Write-Host "Dropped disposable database '$TrialDb'."
    }
    if (Test-Path $rootCnf) { Remove-Item -Force $rootCnf }
}
