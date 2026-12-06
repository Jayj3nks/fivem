#Requires -Version 5.1
<#
.SYNOPSIS
    Downloads and extracts portable FXServer (recommended Windows build 38435)
    and portable MariaDB 12.3.4 LTS (winx64) into gitignored .local/.
    Works without Windows administrator privileges.
#>
[CmdletBinding()]
param(
    [string]$FxBuild = '38435',
    [string]$FxDownloadUrl = 'https://cfx-downloads.akamaized.net/prod/01a23105-88ad-70d8-a919-589b2ad13380/server.zip',
    [string]$MariaDbVersion = '12.3.4',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $RepoRoot '.local'
$DownloadDir = Join-Path $LocalDir 'downloads'
$FxDir = Join-Path $LocalDir 'fxserver'
$MariaDir = Join-Path $LocalDir 'mariadb'
$TxDataDir = Join-Path $LocalDir 'txData'

New-Item -ItemType Directory -Force -Path $LocalDir, $DownloadDir, $TxDataDir | Out-Null

# 1. FXServer Windows Artifacts
$fxExe = Join-Path $FxDir 'FXServer.exe'
if ($Force -or -not (Test-Path $fxExe)) {
    Write-Host "[1/2] Downloading FXServer Windows build $FxBuild..."
    $fxZip = Join-Path $DownloadDir "fxserver-$FxBuild-win.zip"
    & curl.exe -fL --retry 3 --progress-bar $FxDownloadUrl -o $fxZip
    if ($LASTEXITCODE -ne 0) { throw "Failed to download FXServer archive (exit $LASTEXITCODE)." }

    if (Test-Path $FxDir) { Remove-Item -Recurse -Force $FxDir }
    New-Item -ItemType Directory -Force -Path $FxDir | Out-Null

    Write-Host "      Extracting FXServer to $FxDir..."
    & tar.exe -xf $fxZip -C $FxDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to extract FXServer archive (exit $LASTEXITCODE)." }

    if (-not (Test-Path $fxExe)) { throw "FXServer.exe not found after extraction." }
    Set-Content -Path (Join-Path $FxDir '.artifact-build') -Value $FxBuild -Encoding ASCII
    Remove-Item -Force $fxZip
    Write-Host "      OK: FXServer build $FxBuild ready at $fxExe"
} else {
    Write-Host "[1/2] FXServer already present at $fxExe (use -Force to re-download)."
}

# 2. Portable MariaDB LTS (winx64 zip + official SHA256 verification)
$mariadbExe = Join-Path $MariaDir 'bin\mariadbd.exe'
if ($Force -or -not (Test-Path $mariadbExe)) {
    Write-Host "[2/2] Fetching official MariaDB $MariaDbVersion metadata & SHA256..."
    $seriesParts = $MariaDbVersion.Split('.')
    $mariaSeries = "$($seriesParts[0]).$($seriesParts[1])"
    $metaUrl = "https://downloads.mariadb.org/rest-api/mariadb/$mariaSeries/"
    $metaJson = & curl.exe -fsSL $metaUrl
    if ($LASTEXITCODE -ne 0) { throw "Failed to fetch MariaDB metadata from $metaUrl." }
    $meta = $metaJson | ConvertFrom-Json
    $release = $meta.releases.$MariaDbVersion
    if (-not $release) { throw "Release $MariaDbVersion not found in MariaDB $mariaSeries series API." }
    $fileEntry = $release.files | Where-Object { $_.file_name -eq "mariadb-$MariaDbVersion-winx64.zip" } | Select-Object -First 1
    if (-not $fileEntry) { throw "Could not find mariadb-$MariaDbVersion-winx64.zip in MariaDB release API." }

    $expectedSha = $fileEntry.checksum.sha256sum
    $mariaUrl = ($fileEntry.file_download_url -replace '^http://', 'https://')
    $mariaZip = Join-Path $DownloadDir $fileEntry.file_name

    Write-Host "      Downloading $($fileEntry.file_name)..."
    & curl.exe -fL --retry 3 --progress-bar $mariaUrl -o $mariaZip
    if ($LASTEXITCODE -ne 0) { throw "Failed to download MariaDB archive (exit $LASTEXITCODE)." }

    if ($expectedSha) {
        Write-Host "      Verifying SHA256 checksum..."
        $actualSha = (Get-FileHash -Path $mariaZip -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualSha -ne $expectedSha.ToLowerInvariant()) {
            Remove-Item -Force $mariaZip
            throw "SHA256 mismatch! Expected $expectedSha, got $actualSha"
        }
        Write-Host "      SHA256 verified: $actualSha"
    }

    $extractTmp = Join-Path $DownloadDir 'mariadb-extract'
    if (Test-Path $extractTmp) { Remove-Item -Recurse -Force $extractTmp }
    New-Item -ItemType Directory -Force -Path $extractTmp | Out-Null

    Write-Host "      Extracting MariaDB to $MariaDir..."
    & tar.exe -xf $mariaZip -C $extractTmp
    if ($LASTEXITCODE -ne 0) { throw "Failed to extract MariaDB archive (exit $LASTEXITCODE)." }

    $innerDir = Get-ChildItem -Directory $extractTmp | Select-Object -First 1
    if (-not $innerDir) { throw "Unexpected archive layout in $mariaZip." }

    if (Test-Path $MariaDir) { Remove-Item -Recurse -Force $MariaDir }
    Move-Item -Path $innerDir.FullName -Destination $MariaDir
    Remove-Item -Recurse -Force $extractTmp
    Remove-Item -Force $mariaZip

    if (-not (Test-Path $mariadbExe)) { throw "mariadbd.exe not found after extraction." }
    Write-Host "      OK: Portable MariaDB $MariaDbVersion ready at $MariaDir"
} else {
    Write-Host "[2/2] MariaDB already present at $mariadbExe (use -Force to re-download)."
}

Write-Host "`nAll local prerequisites ready under $LocalDir."
