# SPDX-License-Identifier: GPL-3.0-or-later
# Prints status and redacted log counts for the local private staging server.

$ErrorActionPreference = 'Continue'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$stagingRoot = Join-Path $repoRoot '.local\staging'
$statePath = Join-Path $stagingRoot 'state.json'
$logPath = Join-Path $stagingRoot 'logs\fxserver.log'
$mdbAdmin = Join-Path $repoRoot '.local\mariadb\bin\mariadb-admin.exe'
$candMeta = Join-Path $stagingRoot 'racing-candidate\staging-eval-meta.json'

Write-Output ("Racing candidate installed : {0}" -f (Test-Path -LiteralPath $candMeta))
if (-not (Test-Path -LiteralPath $statePath)) {
    Write-Output 'Staging server status      : STOPPED'
    Write-Output 'Start with                 : .\scripts\staging-start.ps1  (or -Mode disabled / -Mode racing-cw)'
    exit 0
}

$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
$fxAlive = $false
if ($state.fxserverPid -and [int]$state.fxserverPid -gt 0) {
    $p = Get-Process -Id ([int]$state.fxserverPid) -ErrorAction SilentlyContinue
    $fxAlive = ($null -ne $p -and $p.ProcessName -eq 'FXServer')
}
$dbPort = if ($state.dbPort) { [int]$state.dbPort } else { 3310 }
& $mdbAdmin -h 127.0.0.1 -P $dbPort -u root ping *> $null
$dbAlive = ($LASTEXITCODE -eq 0)

Write-Output ("Staging server status      : {0}" -f $(if ($fxAlive) { 'RUNNING' } else { 'EXITED (stale state.json)' }))
Write-Output ("Mode                       : {0}" -f $state.mode)
Write-Output ("Connect (FiveM F8)         : connect 127.0.0.1:{0}" -f $state.port)
Write-Output ("MariaDB (127.0.0.1:{0})   : {1} (DB: {2})" -f $dbPort, $(if ($dbAlive) { 'ONLINE' } else { 'OFFLINE' }), $state.dbName)
Write-Output ("Dev tools (/stage)         : {0}" -f $state.devTools)
Write-Output ("Started at                 : {0}" -f $state.startedAt)

if (Test-Path -LiteralPath $logPath) {
    $lines = Get-Content -LiteralPath $logPath -ErrorAction SilentlyContinue
    $started = ($lines | Where-Object { $_ -match 'Started resource ' } | Measure-Object).Count
    $failed = ($lines | Where-Object { $_ -match "Couldn't start resource |Could not find dependency|Could not open resource metadata" } | Measure-Object).Count
    $errs = ($lines | Where-Object { $_ -match 'SCRIPT ERROR|GlobalError' } | Measure-Object).Count
    Write-Output ("Resources started / failed : {0} / {1}" -f $started, $failed)
    Write-Output ("SCRIPT ERROR lines         : {0}" -f $errs)
}
