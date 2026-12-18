# SPDX-License-Identifier: GPL-3.0-or-later
# Repeatable private staging launcher for branch expansion/ultimate-city-v1.
# Never touches production, main, .local/mariadb-data, .local/server-data, or tracked resources/.
#
# Modes:
#   enabled   (default) — Port 30125, DB srp_staging, 10 gameplay expansion flags ON,
#                         paidTournamentsEnabled OFF, baseline qbx_lapraces + qbx_streetraces ON.
#   disabled            — Port 30125, DB srp_staging, all 11 expansion flags OFF, dev tools OFF.
#   racing-cw           — Port 30126, DB srp_staging_racing, 10 gameplay flags ON,
#                         paidTournamentsEnabled OFF, qbx_lapraces/qbx_streetraces EXCLUDED,
#                         pinned cw-performance v3.0 + cw-racingapp v6.2.11 (crypto OFF) ON.

[CmdletBinding()]
param(
    [ValidateSet('enabled', 'disabled', 'racing-cw')]
    [string]$Mode = 'enabled',

    [int]$Port = 0,
    [int]$DbPort = 3310,
    [int]$MaxClients = 8,
    [bool]$DevTools = $true,
    [switch]$AllowRemote,
    [switch]$ResetDb,
    [switch]$Foreground,
    [int]$WaitReadySec = 45
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$stagingRoot = Join-Path $repoRoot '.local\staging'
$mdbBin = Join-Path $repoRoot '.local\mariadb\bin'
$mdbData = Join-Path $stagingRoot 'mariadb-data'
$logDir = Join-Path $stagingRoot 'logs'
$statePath = Join-Path $stagingRoot 'state.json'
$fxExe = Join-Path $repoRoot '.local\fxserver\FXServer.exe'
$baseCfgDir = Join-Path $repoRoot '.local\server-data'

if ($Mode -eq 'disabled') { $DevTools = $false }
if ($Port -le 0) {
    $Port = if ($Mode -eq 'racing-cw') { 30126 } else { 30125 }
}
if ($DevTools -and $MaxClients -gt 12) {
    Write-Warning 'Clamping MaxClients to 12 while staging DevTools are enabled (enforced by srp_staging_tools).'
    $MaxClients = 12
}
if ($DbPort -eq 3306 -or $Port -eq 30120) {
    throw 'Refusing to bind staging onto default production/local ports (3306 / 30120). Pick dedicated ports.'
}

$dbName = if ($Mode -eq 'racing-cw') { 'srp_staging_racing' } else { 'srp_staging' }
$fxDir = if ($Mode -eq 'racing-cw') { Join-Path $stagingRoot 'fx-racing-data' } else { Join-Path $stagingRoot 'fx-data' }
$bindHost = if ($AllowRemote) { '0.0.0.0' } else { '127.0.0.1' }
$flagVal = if ($Mode -eq 'disabled') { 'false' } else { 'true' }

foreach ($req in @($fxExe, (Join-Path $mdbBin 'mariadbd.exe'), (Join-Path $mdbBin 'mariadb.exe'), (Join-Path $mdbBin 'mariadb-admin.exe'), (Join-Path $mdbBin 'mariadb-install-db.exe'))) {
    if (-not (Test-Path -LiteralPath $req)) {
        throw "Missing required local binary: $req"
    }
}

# Stop any prior staging instance cleanly before switching modes
if (Test-Path -LiteralPath $statePath) {
    & (Join-Path $PSScriptRoot 'staging-stop.ps1') -KeepMariaDb:$false | Out-Null
}

# Ensure racing candidate exists for racing-cw mode
$candDir = Join-Path $stagingRoot 'racing-candidate'
if ($Mode -eq 'racing-cw') {
    if (-not (Test-Path -LiteralPath (Join-Path $candDir 'cw-racingapp\fxmanifest.lua')) -or -not (Test-Path -LiteralPath (Join-Path $candDir 'cw-performance\fxmanifest.lua'))) {
        Write-Output 'Installing pinned cw-performance + cw-racingapp into .local\staging\racing-candidate\...'
        & (Join-Path $PSScriptRoot 'staging-install-cw-racing.ps1')
    }
}

# Read SV_LICENSE_KEY and optional STAGING_ADMIN_IDENTIFIER without ever echoing them
function Read-EnvFileValue([string]$filePath, [string]$keyName) {
    if (-not (Test-Path -LiteralPath $filePath)) { return '' }
    foreach ($ln in Get-Content -LiteralPath $filePath) {
        if ($ln -match ("^\s*{0}\s*=\s*(.+?)\s*$" -f [regex]::Escape($keyName))) {
            return $Matches[1].Trim('"').Trim("'")
        }
    }
    return ''
}

$envFile = Join-Path $repoRoot '.local\.env.local'
$licKey = if ($env:SV_LICENSE_KEY) { $env:SV_LICENSE_KEY.Trim() } else { Read-EnvFileValue $envFile 'SV_LICENSE_KEY' }
if ([string]::IsNullOrWhiteSpace($licKey) -or $licKey -match 'changeme|\{\{') {
    throw 'Missing SV_LICENSE_KEY. Set $env:SV_LICENSE_KEY or add SV_LICENSE_KEY=<key> to .local\.env.local.'
}
$extraAdmin = Read-EnvFileValue $envFile 'STAGING_ADMIN_IDENTIFIER'

# Helpers that strictly detach NTFS junctions via cmd /c rmdir (never recursive delete across a junction)
function Remove-JunctionSafe([string]$path) {
    if (Test-Path -LiteralPath $path) {
        $item = Get-Item -LiteralPath $path -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            cmd /c rmdir "`"$path`"" | Out-Null
            if (Test-Path -LiteralPath $path) { throw "Failed to remove junction: $path" }
        }
    }
}

function New-JunctionSafe([string]$linkPath, [string]$targetPath) {
    Remove-JunctionSafe $linkPath
    if (Test-Path -LiteralPath $linkPath) {
        throw "Path exists and is not a junction: $linkPath"
    }
    cmd /c mklink /J "`"$linkPath`"" "`"$targetPath`"" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "mklink /J failed: $linkPath -> $targetPath" }
}

function Clear-StagingResourcesTree([string]$resRoot) {
    if (-not (Test-Path -LiteralPath $resRoot)) { return }
    # Remove nested junctions bottom-up without ever descending into reparse targets
    $stack = New-Object System.Collections.Generic.List[string]
    function Collect-Dirs([string]$dir) {
        foreach ($child in Get-ChildItem -LiteralPath $dir -Force -ErrorAction SilentlyContinue) {
            if ($child.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                Remove-JunctionSafe $child.FullName
            } elseif ($child.PSIsContainer) {
                Collect-Dirs $child.FullName
                $stack.Add($child.FullName)
            } else {
                Remove-Item -LiteralPath $child.FullName -Force -ErrorAction SilentlyContinue
            }
        }
    }
    Collect-Dirs $resRoot
    foreach ($d in $stack) {
        Remove-Item -LiteralPath $d -Force -ErrorAction SilentlyContinue
    }
}

New-Item -ItemType Directory -Force -Path $stagingRoot, $logDir, $fxDir | Out-Null

# 1. Bootstrap & start isolated MariaDB on 127.0.0.1:$DbPort
$mdbInitNeeded = -not (Test-Path -LiteralPath (Join-Path $mdbData 'mysql'))
if ($mdbInitNeeded) {
    if (Test-Path -LiteralPath $mdbData) { Remove-Item -LiteralPath $mdbData -Recurse -Force }
    Write-Output "Initializing isolated staging MariaDB datadir at .local\staging\mariadb-data\..."
    $prevEap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & (Join-Path $mdbBin 'mariadb-install-db.exe') "--datadir=$mdbData" "--default-user=false" *> (Join-Path $logDir 'mariadb-init.log')
    $initCode = $LASTEXITCODE; $ErrorActionPreference = $prevEap
    if ($initCode -ne 0) { throw 'mariadb-install-db failed; inspect .local\staging\logs\mariadb-init.log' }
}

function Test-MariaDbPing([int]$portNum) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & (Join-Path $mdbBin 'mariadb-admin.exe') --skip-ssl -h 127.0.0.1 -P $portNum -u root ping *> $null
        return ($LASTEXITCODE -eq 0)
    } finally {
        $ErrorActionPreference = $prev
    }
}

function Invoke-MariaDbQuery([string]$sql) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $mdbExe --skip-ssl -h 127.0.0.1 -P $DbPort -u root -N -B -e $sql 2>$null
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prev
    }
    if ($code -ne 0) { throw "MariaDB query failed (exit $code): $sql" }
    return ($out -join "`n").Trim()
}

$mdbExe = Join-Path $mdbBin 'mariadb.exe'
$mdbErrLog = Join-Path $logDir 'mariadb.err.log'
$mdbPid = 0
if (-not (Test-MariaDbPing $DbPort)) {
    $mdbProc = Start-Process -FilePath (Join-Path $mdbBin 'mariadbd.exe') `
        -ArgumentList "--datadir=$mdbData", "--bind-address=127.0.0.1", "--port=$DbPort", "--console", "--character-set-server=utf8mb4", "--collation-server=utf8mb4_unicode_ci" `
        -PassThru -WindowStyle Hidden -RedirectStandardError $mdbErrLog
    $mdbPid = $mdbProc.Id
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        if (Test-MariaDbPing $DbPort) { $ready = $true; break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw 'Staging MariaDB failed to start; check .local\staging\logs\mariadb.err.log' }
}

# 2. Ensure dedicated database exists & apply non-destructive migrations
function Invoke-SqlFile([string]$database, [string]$filePath) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        cmd /c "`"$mdbExe`" --skip-ssl -h 127.0.0.1 -P $DbPort -u root --default-character-set=utf8mb4 $database < `"$filePath`""
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prev
    }
    if ($code -ne 0) { throw "SQL import failed ($database <- $filePath)" }
}

if ($ResetDb) {
    Write-Output "Resetting isolated staging database '$dbName' (production untouched)..."
    [void](Invoke-MariaDbQuery "DROP DATABASE IF EXISTS ``$dbName``;")
}
$existingDb = Invoke-MariaDbQuery "SHOW DATABASES LIKE '$dbName';"
$dbCreated = [string]::IsNullOrWhiteSpace($existingDb)
if ($dbCreated) {
    Write-Output "Creating isolated database '$dbName' and loading baseline snapshot..."
    [void](Invoke-MariaDbQuery "CREATE DATABASE ``$dbName`` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
    Invoke-SqlFile $dbName (Join-Path $repoRoot 'sql\schema-snapshot.sql')
}
Write-Output "Applying idempotent expansion migration to '$dbName'..."
Invoke-SqlFile $dbName (Join-Path $repoRoot 'sql\migrations\2026-12-10-ultimate-expansion.sql')
Write-Output "Applying idempotent unified economy & crafting migration to '$dbName'..."
Invoke-SqlFile $dbName (Join-Path $repoRoot 'sql\migrations\2026-12-18-unified-economy-crafting.sql')

if ($Mode -eq 'racing-cw') {
    Write-Output "Applying idempotent cw-racingapp utf8mb4_unicode_ci prep SQL to '$dbName'..."
    Invoke-SqlFile $dbName (Join-Path $repoRoot 'sql\staging\cw-racingapp-prep-and-migrate.sql')
    $defaultTracksSql = Join-Path $candDir 'cw-racingapp\default_tracks.sql'
    if (Test-Path -LiteralPath $defaultTracksSql) {
        Invoke-SqlFile $dbName $defaultTracksSql
    }
}

# 3. Build isolated resources directory using safe directory junctions (never mutates tracked resources/ or sv_npwd.log)
$srcRes = Join-Path $repoRoot 'resources'
$dstRes = Join-Path $fxDir 'resources'
Clear-StagingResourcesTree $dstRes
New-Item -ItemType Directory -Force -Path $dstRes | Out-Null

foreach ($entry in Get-ChildItem -LiteralPath $srcRes -Directory) {
    $name = $entry.Name
    if ($name -eq '[npwd]') {
        $npwdCat = Join-Path $dstRes '[npwd]'
        New-Item -ItemType Directory -Force -Path $npwdCat | Out-Null
        foreach ($sub in Get-ChildItem -LiteralPath $entry.FullName -Directory) {
            if ($sub.Name -eq 'npwd') {
                $npwdDst = Join-Path $npwdCat 'npwd'
                New-Item -ItemType Directory -Force -Path $npwdDst | Out-Null
                foreach ($child in Get-ChildItem -LiteralPath $sub.FullName) {
                    if ($child.PSIsContainer) {
                        New-JunctionSafe (Join-Path $npwdDst $child.Name) $child.FullName
                    } elseif ($child.Name -eq 'sv_npwd.log') {
                        Set-Content -LiteralPath (Join-Path $npwdDst 'sv_npwd.log') -Value '' -Encoding UTF8
                    } else {
                        Copy-Item -LiteralPath $child.FullName -Destination (Join-Path $npwdDst $child.Name) -Force
                    }
                }
            } else {
                New-JunctionSafe (Join-Path $npwdCat $sub.Name) $sub.FullName
            }
        }
    } elseif ($Mode -eq 'racing-cw' -and $name -eq '[qbx]') {
        # Mount every Qbox resource EXCEPT qbx_lapraces and qbx_streetraces so no competing race script runs
        $qbxCat = Join-Path $dstRes '[qbx]'
        New-Item -ItemType Directory -Force -Path $qbxCat | Out-Null
        foreach ($sub in Get-ChildItem -LiteralPath $entry.FullName -Directory) {
            if ($sub.Name -in @('qbx_lapraces', 'qbx_streetraces')) { continue }
            New-JunctionSafe (Join-Path $qbxCat $sub.Name) $sub.FullName
        }
    } else {
        New-JunctionSafe (Join-Path $dstRes $name) $entry.FullName
    }
}

if ($Mode -eq 'racing-cw') {
    $raceCat = Join-Path $dstRes '[racing-candidate]'
    New-Item -ItemType Directory -Force -Path $raceCat | Out-Null
    New-JunctionSafe (Join-Path $raceCat 'cw-performance') (Join-Path $candDir 'cw-performance')
    New-JunctionSafe (Join-Path $raceCat 'cw-racingapp') (Join-Path $candDir 'cw-racingapp')
}

if ($DevTools) {
    $stageToolsSrc = Join-Path $repoRoot 'staging\resources\srp_staging_tools'
    $stageCat = Join-Path $dstRes '[staging-only]'
    New-Item -ItemType Directory -Force -Path $stageCat | Out-Null
    New-JunctionSafe (Join-Path $stageCat 'srp_staging_tools') $stageToolsSrc
}

# 4. Copy base sidecar configs (ox.cfg, voice.cfg, permissions.cfg, misc.cfg) without touching .local/server-data/
foreach ($cfgFile in @('ox.cfg', 'voice.cfg', 'permissions.cfg', 'misc.cfg')) {
    $srcCfg = Join-Path $baseCfgDir $cfgFile
    $dstCfg = Join-Path $fxDir $cfgFile
    if (Test-Path -LiteralPath $srcCfg) {
        Copy-Item -LiteralPath $srcCfg -Destination $dstCfg -Force
    } elseif (-not (Test-Path -LiteralPath $dstCfg)) {
        Set-Content -LiteralPath $dstCfg -Value '# Auto-generated empty staging placeholder' -Encoding UTF8
    }
}
if ($extraAdmin -ne '') {
    Add-Content -LiteralPath (Join-Path $fxDir 'permissions.cfg') -Value "`nadd_principal $extraAdmin group.admin"
}

$racingEnsure = if ($Mode -eq 'racing-cw') {
@"
# Isolated G1 racing evaluation candidate (crypto OFF, bank payouts, DB: srp_staging_racing)
ensure cw-performance
ensure cw-racingapp
"@
} else {
    '# Baseline qbx_lapraces + qbx_streetraces active via ensure [qbx]'
}

$devToolsBlock = if ($DevTools) {
@"
# Quintuple-locked PRIVATE STAGING playtest helpers (removed automatically when -DevTools:`$false or -Mode disabled)
set srp_environment "private_staging"
set srp_staging_tools_enabled "true"
set srp_staging_tools_ack "I_UNDERSTAND_DO_NOT_ENABLE_IN_PRODUCTION"
ensure srp_staging_tools
"@
} else {
@"
set srp_environment "staging_clean"
set srp_staging_tools_enabled "false"
"@
}

$hostnameLabel = switch ($Mode) {
    'enabled'   { 'SRP Private Staging [Expansion ON]' }
    'disabled'  { 'SRP Private Staging [Expansion OFF - Parity]' }
    'racing-cw' { 'SRP Private Staging [CW-RacingApp G1 Eval]' }
}

$stagingCfg = @"
# Auto-generated by scripts/staging-start.ps1 — DO NOT COMMIT OR COPY TO PRODUCTION
endpoint_add_tcp "${bindHost}:${Port}"
endpoint_add_udp "${bindHost}:${Port}"
sv_hostname "${hostnameLabel}"
sv_maxclients ${MaxClients}
sv_master1 ""
sv_endpointprivacy true
set onesync on
sv_enforceGameBuild 3258
sv_licenseKey "${licKey}"
set mysql_connection_string "mysql://root@127.0.0.1:${DbPort}/${dbName}?charset=utf8mb4"
set steam_webApiKey "none"
set resources_useSystemChat true
set qbx_chat:joinMessage "^2%s joined staging"
set qbx_chat:quitMessage "^1%s left staging (%s)"

exec voice.cfg
setr qb_locale "en"
setr qbx:enableBridge "true"
set qbx:enableQueue "false"
set qbx:bucketLockdownMode "inactive"
set qbx:max_jobs_per_player 1
set qbx:max_gangs_per_player 1
set qbx:setjob_replaces "true"
set qbx:setgang_replaces "true"
set qbx:cleanPlayerGroups "true"
set qbx:allowMethodOverrides "true"
set qbx:disableOverrideWarning "false"
setr qbx:enableVehiclePersistence "false"
setr qbx:enableGroupManagement "false"
setr illenium-appearance:locale "en"
setr weather_disablecd true
exec ox.cfg
set npwd:framework "qbx"
setr loadscreen:externalShutdown true

# Preserve existing economy profile & FXServer vehicle/tow control hardening
setr srp_economy_profile "balanced_community"
set srp_security_enforce "true"
sv_filterRequestControl 2

# Expansion feature flags (paidTournamentsEnabled ALWAYS stays "false")
setr srp_flag_craftingEnabled "${flagVal}"
setr srp_flag_cityPulseEnabled "${flagVal}"
setr srp_flag_scheduledEventsEnabled "${flagVal}"
setr srp_flag_civilianExpansionEnabled "${flagVal}"
setr srp_flag_commerceSupplyChainEnabled "${flagVal}"
setr srp_flag_explorationEnabled "${flagVal}"
setr srp_flag_musicIndustryExpansionEnabled "${flagVal}"
setr srp_flag_competitiveTournamentsEnabled "${flagVal}"
setr srp_flag_paidTournamentsEnabled "false"
setr srp_flag_underworldExpansionEnabled "${flagVal}"
setr srp_flag_civicOpportunitiesEnabled "${flagVal}"
setr srp_flag_motorsportLeaguesEnabled "${flagVal}"

ensure mapmanager
ensure chat
ensure spawnmanager
ensure baseevents
ensure ox_lib
ensure qbx_core
ensure ox_target
ensure [ox]
ensure [qbx]
ensure [standalone]
ensure [voice]
ensure [assets]
ensure [npwd-apps]
ensure qbx_npwd
ensure npwd

ensure srp_config
ensure srp_security
ensure srp_telemetry
ensure srp_skills
ensure srp_groups
ensure srp_civic_rep
ensure srp_onboarding
ensure srp_dispatch_lite
ensure srp_reports
ensure srp_activities
ensure srp_crafting
ensure srp_rentals
ensure srp_venues
ensure srp_leisure
ensure srp_sports
ensure srp_underworld
ensure srp_doj
ensure srp_families
ensure srp_city_pulse
ensure srp_commerce
ensure srp_exploration
ensure srp_motorsports
ensure srp_fitness
ensure srp_crew

${racingEnsure}
${devToolsBlock}

exec permissions.cfg
exec misc.cfg
"@

$cfgPath = Join-Path $fxDir 'server.staging.cfg'
[System.IO.File]::WriteAllText($cfgPath, $stagingCfg, (New-Object System.Text.UTF8Encoding($false)))

$fxOutLog = Join-Path $logDir 'fxserver.log'
$fxErrLog = Join-Path $logDir 'fxserver.err.log'
Remove-Item -LiteralPath $fxOutLog, $fxErrLog -Force -ErrorAction SilentlyContinue

if ($Foreground) {
    $state = @{
        mode        = $Mode
        port        = $Port
        bindHost    = $bindHost
        dbPort      = $DbPort
        dbName      = $dbName
        fxDir       = $fxDir
        cfgPath     = $cfgPath
        devTools    = $DevTools
        mariadbPid  = $mdbPid
        fxserverPid = 0
        startedAt   = (Get-Date).ToString('o')
    } | ConvertTo-Json
    Set-Content -LiteralPath $statePath -Value $state -Encoding UTF8
    Write-Output "Starting FXServer in foreground (Mode=$Mode, Port=$Port, DB=$dbName)... Press Ctrl+C to stop, then run .\scripts\staging-stop.ps1"
    Push-Location -LiteralPath $fxDir
    try { & $fxExe +exec server.staging.cfg } finally { Pop-Location }
    exit $LASTEXITCODE
}

$fxProc = Start-Process -FilePath $fxExe `
    -ArgumentList '+exec', 'server.staging.cfg' `
    -WorkingDirectory $fxDir `
    -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput $fxOutLog `
    -RedirectStandardError $fxErrLog

$state = @{
    mode        = $Mode
    port        = $Port
    bindHost    = $bindHost
    dbPort      = $DbPort
    dbName      = $dbName
    fxDir       = $fxDir
    cfgPath     = $cfgPath
    devTools    = $DevTools
    mariadbPid  = $mdbPid
    fxserverPid = $fxProc.Id
    startedAt   = (Get-Date).ToString('o')
} | ConvertTo-Json
Set-Content -LiteralPath $statePath -Value $state -Encoding UTF8

# Wait for final resource initialization
$sentinel = if ($Mode -eq 'racing-cw') { 'Started resource cw-racingapp' } else { '\[srp_commerce\] Ready|Started resource srp_motorsports' }
$seen = $false
$settleAt = 0
for ($s = 0; $s -lt $WaitReadySec; $s++) {
    Start-Sleep -Seconds 1
    if ($fxProc.HasExited) { break }
    if (Test-Path -LiteralPath $fxOutLog) {
        $tail = Get-Content -LiteralPath $fxOutLog -Tail 50 -ErrorAction SilentlyContinue
        if (-not $seen -and ($tail -match $sentinel)) {
            $seen = $true
            $settleAt = $s + 5
        }
        if ($seen -and $s -ge $settleAt) { break }
    }
}

if ($fxProc.HasExited) {
    throw "Staging FXServer exited unexpectedly (code $($fxProc.ExitCode)). Check .local\staging\logs\fxserver.log and fxserver.err.log"
}

Write-Output ''
Write-Output '============================================================'
Write-Output (" SRP PRIVATE STAGING READY  |  Mode: {0}" -f $Mode.ToUpperInvariant())
Write-Output '============================================================'
Write-Output (" FiveM F8 Connect : connect 127.0.0.1:{0}" -f $Port)
Write-Output (" Bind Address     : {0}:{1} (unlisted: sv_master1 """")" -f $bindHost, $Port)
Write-Output (" MariaDB          : 127.0.0.1:{0} / DB: {1}" -f $DbPort, $dbName)
Write-Output (" Gameplay Flags   : {0} (paidTournamentsEnabled = false)" -f $flagVal)
Write-Output (" Dev Tools (/stage): {0}" -f $(if ($DevTools) { 'ARMED (admin ACE required)' } else { 'OFF' }))
Write-Output (" PIDs             : FXServer={0}  MariaDB={1}" -f $fxProc.Id, $mdbPid)
Write-Output ' Status / Logs    : .\scripts\staging-status.ps1'
Write-Output ' Stop Cleanly     : .\scripts\staging-stop.ps1'
if ($AllowRemote) {
    Write-Output " Note             : -AllowRemote active (still unlisted). Open TCP+UDP $Port only while testing with trusted friends."
}
Write-Output '============================================================'
