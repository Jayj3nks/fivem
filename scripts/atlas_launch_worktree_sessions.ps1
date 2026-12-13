<#
.SYNOPSIS
    Launches independent Antigravity agent sessions for Project Atlas worktrees
    via the local ConversationService HTTP+JSON API, respecting Wave 1 / Wave 2 compute pacing.

.PARAMETER Wave
    "1"   -> Launches Wave 1 (atlas-integration, atlas-stgeorge, atlas-curtis, atlas-stapleton, atlas-environment)
    "2"   -> Launches Wave 2 (atlas-richmond, atlas-mariners, atlas-southbeach, atlas-todthill)
    "All" -> Launches all 9 non-foundation worktrees (Waves 1 & 2)
#>
[CmdletBinding()]
param(
    [ValidateSet("1", "2", "All")]
    [string]$Wave = "1",
    [string]$Model = "pro",
    [string]$WorktreeRoot = "C:\Users\Shadow\.gemini\antigravity\worktrees\fivem",
    [string]$ArchiveRoot = "C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees",
    [string]$FoundationSha = "d8a28250f5b88a40953dd2c7f7f1841cee819b65"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $env:ANTIGRAVITY_LS_ADDRESS -or -not $env:ANTIGRAVITY_CSRF_TOKEN) {
    throw "ANTIGRAVITY_LS_ADDRESS or ANTIGRAVITY_CSRF_TOKEN not available in environment."
}

$headers = @{
    "Content-Type"             = "application/json"
    "Connect-Protocol-Version" = "1"
    "x-antigravity-csrf-token" = $env:ANTIGRAVITY_CSRF_TOKEN
}
$endpoint = "http://$($env:ANTIGRAVITY_LS_ADDRESS)/product.v1.ConversationService/CreateConversation"

$wave1 = @(
    @{ Num="09"; Name="atlas-integration"; Folder="09-atlas-integration"; Wave="wave-1" },
    @{ Num="01"; Name="atlas-stgeorge";    Folder="01-atlas-stgeorge";    Wave="wave-1" },
    @{ Num="02"; Name="atlas-curtis";      Folder="02-atlas-curtis";      Wave="wave-1" },
    @{ Num="03"; Name="atlas-stapleton";   Folder="03-atlas-stapleton";   Wave="wave-1" },
    @{ Num="08"; Name="atlas-environment"; Folder="08-atlas-environment"; Wave="wave-1" }
)
$wave2 = @(
    @{ Num="04"; Name="atlas-richmond";    Folder="04-atlas-richmond";    Wave="wave-2" },
    @{ Num="05"; Name="atlas-mariners";    Folder="05-atlas-mariners";    Wave="wave-2" },
    @{ Num="06"; Name="atlas-southbeach";  Folder="06-atlas-southbeach";  Wave="wave-2" },
    @{ Num="07"; Name="atlas-todthill";    Folder="07-atlas-todthill";    Wave="wave-2" }
)

$targets = switch ($Wave) {
    "1"   { $wave1 }
    "2"   { $wave2 }
    "All" { $wave1 + $wave2 }
}

$launched = @()
foreach ($t in $targets) {
    $wtPath = Join-Path $WorktreeRoot $t.Name
    $archPath = Join-Path $ArchiveRoot $t.Folder
    $refPath = Join-Path $archPath "References"
    if (-not (Test-Path $refPath)) { $refPath = $archPath }
    $promptFile = Join-Path $wtPath ".atlas-assignment\PROMPT.txt"
    if (-not (Test-Path $promptFile)) {
        throw "Missing PROMPT.txt for $($t.Name) at $promptFile"
    }
    $rawPrompt = Get-Content -Path $promptFile -Raw -Encoding UTF8

    $preamble = @"
================================================================================
PROJECT ATLAS — MANDATORY WORKTREE EXECUTION CONTEXT (READ FIRST)
================================================================================
- Assigned Worktree Directory (ABSOLUTE): $wtPath
- Assigned Git Branch: $($t.Name) (branched cleanly from validated Phase 0 Foundation SHA $FoundationSha, tag atlas-foundation-v1.0)
- Foundation Snapshot ID: ATLAS-SNAPSHOT-2026-12-13-V1
- Assigned Read-Only References Folder (ABSOLUTE): $refPath
- Full Archive Folder (ABSOLUTE): $archPath
- Shared Read-Only GIS Cache: C:\Users\Shadow\atlas-gis-cache
- Full Island GeoPackage DB (114,054 bldgs): C:\Users\Shadow\atlas-gis-cache\db\staten_island_buildings.gpkg
- Tracked Commissioned GeoPackage (71 footprints): $wtPath\config\atlas\commissioned_targets.gpkg
- Canonical Python Environment: C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe (pymateria 0.2.1, szio 1.4.0, pyproj, shapely, trimesh, pymeshlab, pytest)
- RAGE CLI & Texconv: C:\Users\Shadow\staten-island-fivem\tools\rage.exe & texconv.exe

STRICT ISOLATION RULES:
1. Execute ALL Git commands and file edits EXCLUSIVELY inside $wtPath (always `Set-Location "$wtPath"` before shell commands).
2. NEVER edit C:\Users\Shadow\Desktop\fivem, any other worktree under $WorktreeRoot, global server.cfg, or config/atlas/*.
3. Read FOUNDATION_AUDIT.md, COORDINATE_SYSTEM.md, WORKTREE_OWNERSHIP.md, MLO_PRODUCTION_STANDARD.md, ASSET_PRODUCTION_STANDARD.md, and NEXT_WORKTREE_INSTRUCTIONS.md inside $wtPath before building.
4. Emit your worktree integration fragment ONLY to $wtPath\fragments\$($t.Name)\fragment.json and reports ONLY to $wtPath\reports\$($t.Name)\.
5. Commit your completed scoped units locally on branch $($t.Name). Do NOT push or modify the live VPS.
================================================================================

"@

    $fullPrompt = $preamble + $rawPrompt
    $bodyObj = @{
        projectId = $env:ANTIGRAVITY_PROJECT_ID
        title     = "Project Atlas | $($t.Num) $($t.Name)"
        model     = $Model
        tags      = @("project-atlas", $t.Name, $t.Wave)
        prompt    = @(@{ text = $fullPrompt })
    }
    $jsonBody = $bodyObj | ConvertTo-Json -Depth 6 -Compress
    $resp = Invoke-RestMethod -Uri $endpoint -Method Post -Headers $headers -Body ([System.Text.Encoding]::UTF8.GetBytes($jsonBody))
    $conv = $resp.conversation
    $launched += [PSCustomObject]@{
        Num            = $t.Num
        Worktree       = $t.Name
        Wave           = $t.Wave
        ConversationId = $conv.id
        RunState       = $conv.state.runState
        Title          = $conv.annotations.title
        WorktreePath   = $wtPath
        ReferencesPath = $refPath
    }
    Write-Output "Launched [$($t.Num) $($t.Name)] -> conv=$($conv.id) state=$($conv.state.runState)"
}

$outReport = "reports\atlas_foundation\launched_sessions_wave_$Wave.json"
$launched | ConvertTo-Json -Depth 4 | Set-Content -Path $outReport -Encoding UTF8
$launched | Format-Table Num, Worktree, Wave, ConversationId, RunState -AutoSize
Write-Output "Saved launch log -> $outReport"
