#Requires -Version 5.1
<#
.SYNOPSIS
    Starts local FXServer with txAdmin v8+ bound strictly to 127.0.0.1:40120
    using TXHOST_* environment variables (replaces deprecated +set ConVars).
    Data persists inside gitignored .local/txData.
#>
[CmdletBinding()]
param(
    [int]$TxAdminPort = 40120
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

$env:TXHOST_DATA_PATH = $TxDataDir
$env:TXHOST_TXA_PORT = "$TxAdminPort"
$env:TXHOST_INTERFACE = '127.0.0.1'

Write-Host "Launching FXServer + txAdmin (v8+ env config)..."
Write-Host "  txAdmin URL      : http://127.0.0.1:$TxAdminPort"
Write-Host "  TXHOST_DATA_PATH : $TxDataDir"
Write-Host "  TXHOST_INTERFACE : 127.0.0.1"
Write-Host "  Press Ctrl+C to stop."

& $FxExe
