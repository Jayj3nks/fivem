#Requires -Version 5.1
<#
.SYNOPSIS
    Starts local FXServer with txAdmin bound strictly to 127.0.0.1:40120.
    Data persists inside gitignored .local/txData.
#>
[CmdletBinding()]
param(
    [int]$TxAdminPort = 40120,
    [string]$TxProfile = 'qbox_dev'
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $RepoRoot '.local'
$FxExe = Join-Path $LocalDir 'fxserver\FXServer.exe'
$TxDataDir = Join-Path $LocalDir 'txData'

if (-not (Test-Path $FxExe)) {
    throw "FXServer.exe not found at $FxExe. Run .\scripts\setup-local-prereqs.ps1 first."
}

New-Item -ItemType Directory -Force -Path $TxDataDir | Out-Null

Write-Host "Launching FXServer + txAdmin..."
Write-Host "  txAdmin URL : http://127.0.0.1:$TxAdminPort"
Write-Host "  txDataPath  : $TxDataDir"
Write-Host "  txProfile   : $TxProfile"
Write-Host "  Press Ctrl+C to stop."

& $FxExe `
    +set txDataPath "$TxDataDir" `
    +set txAdminPort $TxAdminPort `
    +set txAdminInterface 127.0.0.1 `
    +set serverProfile $TxProfile
