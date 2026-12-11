# SPDX-License-Identifier: GPL-3.0-or-later
# Cleanly stops the isolated staging FXServer and MariaDB started by scripts/staging-start.ps1.
# Never touches production or unrelated FXServer/MariaDB processes.

[CmdletBinding()]
param(
    [switch]$KeepMariaDb
)

$ErrorActionPreference = 'Continue'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$stagingRoot = Join-Path $repoRoot '.local\staging'
$statePath = Join-Path $stagingRoot 'state.json'
$mdbAdmin = Join-Path $repoRoot '.local\mariadb\bin\mariadb-admin.exe'

if (-not (Test-Path -LiteralPath $statePath)) {
    Write-Output 'No active staging state file found (.local\staging\state.json).'
    exit 0
}

$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json

if ($state.fxserverPid -and [int]$state.fxserverPid -gt 0) {
    $fx = Get-Process -Id ([int]$state.fxserverPid) -ErrorAction SilentlyContinue
    if ($fx -and $fx.ProcessName -eq 'FXServer') {
        Stop-Process -Id $fx.Id -Force -ErrorAction SilentlyContinue
        $fx.WaitForExit(5000) | Out-Null
        Write-Output ("Stopped staging FXServer (PID {0}, Mode={1})." -f $fx.Id, $state.mode)
    }
}

if (-not $KeepMariaDb) {
    $dbPort = if ($state.dbPort) { [int]$state.dbPort } else { 3310 }
    if (Test-Path -LiteralPath $mdbAdmin) {
        & $mdbAdmin -h 127.0.0.1 -P $dbPort -u root shutdown *> $null
    }
    if ($state.mariadbPid -and [int]$state.mariadbPid -gt 0) {
        $mdb = Get-Process -Id ([int]$state.mariadbPid) -ErrorAction SilentlyContinue
        if ($mdb -and $mdb.ProcessName -eq 'mariadbd') {
            if (-not $mdb.WaitForExit(5000)) {
                Stop-Process -Id $mdb.Id -Force -ErrorAction SilentlyContinue
            }
        }
    }
    Write-Output ("Stopped staging MariaDB (127.0.0.1:{0})." -f $dbPort)
}

# Remove generated runtime cfg so the injected license key never sits idle on disk
if ($state.cfgPath -and (Test-Path -LiteralPath $state.cfgPath)) {
    Remove-Item -LiteralPath $state.cfgPath -Force -ErrorAction SilentlyContinue
}

Remove-Item -LiteralPath $statePath -Force -ErrorAction SilentlyContinue
Write-Output 'Staging environment stopped cleanly (databases preserved in .local\staging\mariadb-data\).'
