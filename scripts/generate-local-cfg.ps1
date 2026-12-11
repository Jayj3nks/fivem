#Requires -Version 5.1
<#
.SYNOPSIS
    Generates gitignored .local/server-data/server.local.cfg from the staged Qbox server.cfg
    and credentials in gitignored .local/.env.local. Never prints secrets to stdout.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LocalDir = Join-Path $RepoRoot '.local'
$StageDir = Join-Path $LocalDir 'server-data'
$EnvFile = Join-Path $LocalDir '.env.local'
$SrcCfg = Join-Path $StageDir 'server.cfg'
$OutCfg = Join-Path $StageDir 'server.local.cfg'

if (-not (Test-Path -LiteralPath $EnvFile)) {
    throw "Missing $EnvFile. Run .\scripts\dev-db.ps1 -Action init first."
}
if (-not (Test-Path -LiteralPath $SrcCfg)) {
    throw "Missing $SrcCfg. Run python .\scripts\stage-local-p0.py first."
}

$envMap = @{}
Get-Content -LiteralPath $EnvFile | ForEach-Object {
    $l = $_.Trim()
    if ($l -and -not $l.StartsWith('#') -and $l.Contains('=')) {
        $p = $l.Split('=', 2)
        $envMap[$p[0].Trim()] = $p[1].Trim()
    }
}

$licenseKey = $envMap['SV_LICENSE_KEY']
if (-not $licenseKey -or $licenseKey -eq 'REPLACE_WITH_CFX_LICENSE_KEY') {
    throw "SV_LICENSE_KEY is not set in $EnvFile."
}

$dbHost = if ($envMap['DB_HOST']) { $envMap['DB_HOST'] } else { '127.0.0.1' }
$dbPort = if ($envMap['DB_PORT']) { $envMap['DB_PORT'] } else { '3306' }
$dbName = if ($envMap['DB_NAME']) { $envMap['DB_NAME'] } else { 'qbox_dev' }
$dbUser = if ($envMap['DB_USER']) { $envMap['DB_USER'] } else { 'qbox_dev' }
$dbPass = $envMap['DB_PASS']
$maxClients = if ($envMap['SV_MAXCLIENTS']) { $envMap['SV_MAXCLIENTS'] } else { '8' }
$fxPort = if ($envMap['FXSERVER_PORT']) { $envMap['FXSERVER_PORT'] } else { '30120' }
$steamKey = if ($envMap['STEAM_WEB_API_KEY']) { $envMap['STEAM_WEB_API_KEY'] } else { 'none' }

$connStr = "mysql://${dbUser}:${dbPass}@${dbHost}:${dbPort}/${dbName}?charset=utf8mb4"
$endpoints = @"
endpoint_add_tcp "127.0.0.1:$fxPort"
endpoint_add_udp "127.0.0.1:$fxPort"

# Keep private dev server unlisted and hardened (FXServer b38435 / ox_lib v3.43 recommendations)
set sv_master1 ""
sv_scriptHookAllowed 0
set sv_requestParanoia 3
set sv_filterRequestControl 4
set sv_enableNetworkedSounds false
set sv_enablePhoneCalls false
# Keep false: upstream Qbox/qbx_medical/pma-voice/scully_emotemenu/xt-prison rely on player/owner-scoped client state:set(..., true)
set sv_stateBagStrictMode false
set sv_protectServerEntities true
set sv_enableNetworkedScriptEntityStates false
set mysql_slow_query_warning 200
"@

$cfg = [System.IO.File]::ReadAllText($SrcCfg, [System.Text.Encoding]::UTF8)
$cfg = $cfg.Replace('{{svLicense}}', $licenseKey)
$cfg = $cfg.Replace('{{maxClients}}', $maxClients)
$cfg = $cfg.Replace('{{dbConnectionString}}', $connStr)
$cfg = $cfg.Replace('{{serverEndpoints}}', $endpoints)
$cfg = $cfg.Replace('{{addPrincipalsMaster}}', '# (Direct dev boot: grant ACE principals here or run via txAdmin)')
$cfg = $cfg.Replace('set steam_webApiKey "none"', "set steam_webApiKey `"$steamKey`"")

# Ensure custom modules are enabled right after npwd
if ($cfg -notmatch 'ensure srp_config') {
    $cfg = $cfg.Replace(
        'ensure npwd',
        "ensure npwd`n`n# Custom original modules`nsetr srp_economy_profile `"balanced_community`"`nset srp_security_enforce `"true`"`nensure srp_config`nensure srp_security`nensure srp_onboarding`nensure srp_dispatch_lite"
    )
}

[System.IO.File]::WriteAllText($OutCfg, $cfg, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "OK: Generated private gitignored config at $OutCfg (secrets redacted; bound to 127.0.0.1:$fxPort, unlisted, maxClients=$maxClients)."
