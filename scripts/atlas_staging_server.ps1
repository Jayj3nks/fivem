#Requires -Version 5.1
<#
.SYNOPSIS
    Isolated staging server launcher for Project Atlas (`09-atlas-integration`).
    Mounts V3.2 read-only resources via NTFS junctions inside `build/atlas-integration/staging_server/`,
    overlays non-destructive `replaced_bins` masks & accepted `[atlas]` resources, and runs strictly
    on dedicated localhost port (default 30132). Never touches `main`, `30120`, `30130`, or live VPS.
#>
[CmdletBinding()]
param(
    [ValidateSet('baseline_v32', 'combined', 'pilot_isolated')]
    [string]$Mode = 'combined',

    [int]$Port = 30132,
    [string[]]$DisableWorktree = @(),
    [switch]$SmokeTest,
    [int]$SmokeTimeoutSec = 120
)

$ErrorActionPreference = 'Stop'
if ($Port -in @(30120, 30130, 40120, 40130)) {
    throw "Refusing to bind staging onto protected port $Port."
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$PyExe = 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe'
$FxExe = 'C:\Users\Shadow\staten-island-fivem\server\fxserver\FXServer.exe'
$V32ResourcesRoot = 'C:\Users\Shadow\staten-island-fivem\server\server-data\resources'
$StagingRoot = Join-Path $RepoRoot 'build\atlas-integration\staging_server'
$StagingResRoot = Join-Path $StagingRoot 'resources'
$LogDir = Join-Path $StagingRoot 'logs'

if (-not (Test-Path -LiteralPath $FxExe)) { throw "FXServer.exe not found at $FxExe" }
if (-not (Test-Path -LiteralPath $PyExe)) { throw "Python venv not found at $PyExe" }

# 1. Regenerate deterministic staging configs & non-destructive V3.2 mask
$stageArgs = @((Join-Path $RepoRoot 'scripts\atlas_integrate.py'), 'stage', '--port', "$Port")
foreach ($dw in $DisableWorktree) {
    if ($dw) { $stageArgs += @('--disable-worktree', $dw) }
}
& $PyExe @stageArgs | Out-Null
if ($LASTEXITCODE -ne 0) { throw "atlas_integrate.py stage failed." }

New-Item -ItemType Directory -Force -Path $StagingResRoot, $LogDir | Out-Null

function Remove-JunctionSafe([string]$p) {
    if (Test-Path -LiteralPath $p) {
        $item = Get-Item -LiteralPath $p -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            cmd /c rmdir "`"$p`"" | Out-Null
            if (Test-Path -LiteralPath $p) { throw "Failed to remove junction: $p" }
        }
    }
}

function Clear-TreeSafe([string]$dirPath) {
    if (-not (Test-Path -LiteralPath $dirPath)) { return }
    $item = Get-Item -LiteralPath $dirPath -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        Remove-JunctionSafe $dirPath
        return
    }
    $dirs = New-Object System.Collections.Generic.List[string]
    function Walk-Clean([string]$cur) {
        foreach ($child in Get-ChildItem -LiteralPath $cur -Force -ErrorAction SilentlyContinue) {
            if ($child.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                Remove-JunctionSafe $child.FullName
            } elseif ($child.PSIsContainer) {
                Walk-Clean $child.FullName
                $dirs.Add($child.FullName)
            } else {
                Remove-Item -LiteralPath $child.FullName -Force -ErrorAction SilentlyContinue
            }
        }
    }
    Walk-Clean $dirPath
    foreach ($d in $dirs) {
        Remove-Item -LiteralPath $d -Force -ErrorAction SilentlyContinue
    }
    Remove-Item -LiteralPath $dirPath -Force -ErrorAction SilentlyContinue
}

function Set-Junction([string]$linkPath, [string]$targetPath) {
    Remove-JunctionSafe $linkPath
    if (Test-Path -LiteralPath $linkPath) {
        Clear-TreeSafe $linkPath
    }
    cmd /c mklink /J "`"$linkPath`"" "`"$targetPath`"" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "mklink /J failed: $linkPath -> $targetPath" }
}

# 2. Mount read-only V3.2 resource categories & [atlas] worktree resources cleanly
$maskJsonPath = Join-Path $StagingResRoot '[atlas-v32-mask]\atlas_v32_mask\mask_manifest.json'
$maskedFiles = @{}
if (($Mode -eq 'combined') -and (Test-Path -LiteralPath $maskJsonPath)) {
    $maskObj = Get-Content -LiteralPath $maskJsonPath -Raw | ConvertFrom-Json
    foreach ($ym in $maskObj.masked_ymaps) { $maskedFiles[$ym.file] = Join-Path $StagingResRoot "[atlas-v32-mask]\atlas_v32_mask\stream\$($ym.file)" }
    foreach ($yb in $maskObj.masked_ybns)  { $maskedFiles[$yb.file] = Join-Path $StagingResRoot "[atlas-v32-mask]\atlas_v32_mask\stream\$($yb.file)" }
}

# Link V3.2 categories [core], [world], [clean] (recursing only if a [clean] resource has masked files)
foreach ($cat in @('[core]', '[world]', '[clean]')) {
    $srcCat = Join-Path $V32ResourcesRoot $cat
    $dstCat = Join-Path $StagingResRoot $cat
    if (-not (Test-Path -LiteralPath $srcCat)) { continue }
    if ($cat -eq '[clean]' -and $maskedFiles.Count -gt 0) {
        Clear-TreeSafe $dstCat
        New-Item -ItemType Directory -Force -Path $dstCat | Out-Null
        foreach ($res in Get-ChildItem -LiteralPath $srcCat -Directory) {
            $dstRes = Join-Path $dstCat $res.Name
            $srcStream = Join-Path $res.FullName 'stream'
            $needsOverlay = $false
            if (Test-Path -LiteralPath $srcStream) {
                foreach ($mf in $maskedFiles.Keys) {
                    if (Test-Path -LiteralPath (Join-Path $srcStream $mf)) { $needsOverlay = $true; break }
                }
            }
            if (-not $needsOverlay) {
                Set-Junction $dstRes $res.FullName
            } else {
                Clear-TreeSafe $dstRes
                New-Item -ItemType Directory -Force -Path (Join-Path $dstRes 'stream') | Out-Null
                foreach ($top in Get-ChildItem -LiteralPath $res.FullName -Force) {
                    if ($top.Name -eq 'stream') { continue }
                    if ($top.PSIsContainer) { Set-Junction (Join-Path $dstRes $top.Name) $top.FullName }
                    else { Copy-Item -LiteralPath $top.FullName -Destination (Join-Path $dstRes $top.Name) -Force }
                }
                foreach ($sf in Get-ChildItem -LiteralPath $srcStream -File) {
                    $dstFile = Join-Path (Join-Path $dstRes 'stream') $sf.Name
                    if ($maskedFiles.ContainsKey($sf.Name)) {
                        Copy-Item -LiteralPath $maskedFiles[$sf.Name] -Destination $dstFile -Force
                    } else {
                        cmd /c mklink /H "`"$dstFile`"" "`"$($sf.FullName)`"" | Out-Null
                        if ($LASTEXITCODE -ne 0) { Copy-Item -LiteralPath $sf.FullName -Destination $dstFile -Force }
                    }
                }
            }
        }
    } else {
        Set-Junction $dstCat $srcCat
    }
}

# Link repo resources/[atlas]
$atlasDst = Join-Path $StagingResRoot '[atlas]'
$atlasSrc = Join-Path $RepoRoot 'resources\[atlas]'
Set-Junction $atlasDst $atlasSrc

# 3. Select config and inject runtime-only license key into ephemeral .runtime.cfg (never committed)
$cfgMap = @{
    'baseline_v32'   = 'staging_baseline_v32.cfg'
    'combined'       = 'staging_combined.cfg'
    'pilot_isolated' = 'staging_pilot_isolated.cfg'
}
$baseCfgPath = Join-Path $StagingRoot $cfgMap[$Mode]
$rawCfg = [System.IO.File]::ReadAllText($baseCfgPath, [System.Text.Encoding]::UTF8)

$licKey = $env:SI_FIVEM_LICENSE_KEY
if (-not $licKey) {
    foreach ($envCandidate in @('C:\Users\Shadow\staten-island-fivem\.env.local', (Join-Path $RepoRoot '.local\.env.local'))) {
        if (Test-Path -LiteralPath $envCandidate) {
            foreach ($ln in Get-Content -LiteralPath $envCandidate) {
                $t = $ln.Trim()
                if ($t -match '^(?:SI_FIVEM_LICENSE_KEY|SV_LICENSE_KEY)\s*=\s*(.+)$') {
                    $licKey = $Matches[1].Trim().Trim('"').Trim("'")
                    break
                }
            }
        }
        if ($licKey) { break }
    }
}
if ($licKey) {
    $rawCfg = $rawCfg -replace '#\s*sv_licenseKey\s+"INJECTED_AT_RUNTIME_FROM_LOCAL_ENV"', "sv_licenseKey `"$licKey`""
}
if ($Mode -eq 'combined' -and $maskedFiles.Count -gt 0) {
    # Masked files were applied directly onto [clean] staging overlay; omit standalone duplicate resource
    $rawCfg = $rawCfg -replace "(?m)^ensure atlas_v32_mask\r?\n?", ""
}

$runtimeCfgName = ".runtime_${Mode}_${Port}.cfg"
$runtimeCfgPath = Join-Path $StagingRoot $runtimeCfgName
[System.IO.File]::WriteAllText($runtimeCfgPath, $rawCfg, (New-Object System.Text.UTF8Encoding($false)))

if (-not $SmokeTest) {
    Write-Host "Starting Project Atlas Staging FXServer [$Mode] on 127.0.0.1:$Port ..."
    Push-Location -LiteralPath $StagingRoot
    try {
        & $FxExe +set onesync on +set sv_enforceGameBuild 3258 +exec $runtimeCfgName
    } finally {
        Pop-Location
        Remove-Item -LiteralPath $runtimeCfgPath -Force -ErrorAction SilentlyContinue
    }
    exit $LASTEXITCODE
}

# Headless FXServer Boot Smoke Test (never starts FiveM.exe client)
$outLog = Join-Path $LogDir "smoke_${Mode}.stdout.log"
$errLog = Join-Path $LogDir "smoke_${Mode}.stderr.log"
$sentinelPath = Join-Path $atlasSrc 'atlas_integration\.smoke_ready_sentinel.json'
Remove-Item -LiteralPath $outLog, $errLog, $sentinelPath -Force -ErrorAction SilentlyContinue

$proc = Start-Process -FilePath $FxExe `
    -ArgumentList '+set', 'onesync', 'on', '+set', 'sv_enforceGameBuild', '3258', '+set', 'atlas_staging_smoke_sentinel', '1', '+set', 'atlas_staging_smoke_autoquit', '1', '+exec', $runtimeCfgName `
    -WorkingDirectory $StagingRoot `
    -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $outLog `
    -RedirectStandardError $errLog

$ready = $false
$sentinelPayload = $null
$deadline = (Get-Date).AddSeconds($SmokeTimeoutSec)
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 500
    if (Test-Path -LiteralPath $sentinelPath) {
        $sentinelPayload = Get-Content -LiteralPath $sentinelPath -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
        if ($sentinelPayload -and $sentinelPayload.ready) {
            $ready = $true
        }
    }
    if (Test-Path -LiteralPath $outLog) {
        $txt = Get-Content -LiteralPath $outLog -Raw -ErrorAction SilentlyContinue
        if ($txt -match '\[AtlasIntegration\].*Staging QA harness READY') {
            $ready = $true
        }
    }
    if ($proc.HasExited) { break }
    if ($ready) {
        # Give FXServer 2s to complete clean quit() & flush stdio
        $proc.WaitForExit(2000) | Out-Null
        if ($proc.HasExited) { break }
    }
}

$exitedEarly = $proc.HasExited
if (-not $proc.HasExited) {
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 300
}
$exitCode = if ($exitedEarly) { $proc.ExitCode } else { 0 }
Remove-Item -LiteralPath $runtimeCfgPath, $sentinelPath -Force -ErrorAction SilentlyContinue

$logTail = if (Test-Path -LiteralPath $outLog) { @(Get-Content -LiteralPath $outLog -Tail 40 | ForEach-Object { [string]$_ }) } else { @() }
$errTail = if (Test-Path -LiteralPath $errLog) { @(Get-Content -LiteralPath $errLog -Tail 20 | ForEach-Object { [string]$_ }) } else { @() }
$startedMatches = @($logTail | Where-Object { $_ -match 'Started resource ' }).Count
$smokeReport = [ordered]@{
    timestamp_utc = (Get-Date).ToUniversalTime().ToString('o')
    mode = $Mode
    port = $Port
    harness_ready_seen = $ready
    sentinel = $sentinelPayload
    exited_cleanly = $exitedEarly
    exit_code = $exitCode
    started_resource_lines_tail = $startedMatches
    stdout_log = $outLog
    stderr_log = $errLog
    stdout_tail = $logTail
    stderr_tail = $errTail
}
$smokePath = Join-Path $RepoRoot "reports\atlas-integration\fxserver_smoke_${Mode}.json"
$smokeReport | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $smokePath -Encoding UTF8
Write-Output ($smokeReport | ConvertTo-Json -Depth 4)
if (-not $ready) { exit 1 }
