#Requires -Version 5.1
<#
.SYNOPSIS
    Starts local MariaDB 12.3 LTS (if not already running), regenerates private server.local.cfg,
    syncs resources/[custom]/srp_*, and boots FXServer directly on 127.0.0.1:30120 (private/unlisted).
#>
[CmdletBinding()]
param(
    [switch]$SkipSync
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $RepoRoot '.local'
$StageDir = Join-Path $LocalDir 'server-data'
$FxExe = Join-Path $LocalDir 'fxserver\FXServer.exe'

if (-not (Test-Path -LiteralPath $FxExe)) {
    throw "FXServer.exe not found. Run .\scripts\setup-local-prereqs.ps1 first."
}
if (-not (Test-Path -LiteralPath $StageDir)) {
    throw "Staged server-data not found. Run python .\scripts\stage-local-p0.py first."
}

& (Join-Path $PSScriptRoot 'dev-db.ps1') -Action start

if (-not $SkipSync) {
    $srcCustom = Join-Path $RepoRoot 'resources\[custom]'
    $dstCustom = Join-Path $StageDir 'resources\[custom]'
    if (Test-Path -LiteralPath $dstCustom) {
        Remove-Item -LiteralPath $dstCustom -Recurse -Force
    }
    Copy-Item -LiteralPath $srcCustom -Destination $dstCustom -Recurse -Force
    Write-Host "Synced custom srp_* modules into .local/server-data/resources/[custom]."
}

& (Join-Path $PSScriptRoot 'generate-local-cfg.ps1')

Write-Host "`nStarting private Qbox FXServer on 127.0.0.1:30120 (Ctrl+C to stop)..."
Push-Location -LiteralPath $StageDir
try {
    & $FxExe +exec server.local.cfg
} finally {
    Pop-Location
}
