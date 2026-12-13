<#
.SYNOPSIS
    Launches independent Antigravity agent sessions for Project Atlas worktrees via
    ConversationService, following FIFTH BORO | ANTIGRAVITY LAUNCH ORDER and respecting
    local compute resources (Wave 1 active immediately; Wave 2 queued idle/waiting).
#>
[CmdletBinding()]
param(
    [ValidateSet("wave1", "wave2", "all")]
    [string]$LaunchMode = "wave1",
    [string]$WorktreeRoot = "C:\Users\Shadow\.gemini\antigravity\worktrees\fivem",
    [string]$ArchiveRoot = "C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees",
    [string]$FoundationSha = "d8a28250f5b88a40953dd2c7f7f1841cee819b65"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $env:ANTIGRAVITY_LS_ADDRESS -or -not $env:ANTIGRAVITY_CSRF_TOKEN) {
    throw "ANTIGRAVITY_LS_ADDRESS or ANTIGRAVITY_CSRF_TOKEN not available in environment."
}

$baseUrl = "http://$($env:ANTIGRAVITY_LS_ADDRESS)/product.v1.ConversationService"
$headers = @{
    "Content-Type"             = "application/json; charset=utf-8"
    "Connect-Protocol-Version" = "1"
    "x-antigravity-csrf-token" = $env:ANTIGRAVITY_CSRF_TOKEN
}

# Check existing conversations so we NEVER spawn duplicates
$existingResp = Invoke-RestMethod -Uri "$baseUrl/ListConversations" -Method Post -Headers $headers -Body '{"pageSize":100,"includeArchived":false}'
$existingByTitle = @{}
foreach ($c in $existingResp.conversations) {
    if ($c.PSObject.Properties['annotations'] -and $c.annotations -and $c.annotations.PSObject.Properties['title'] -and $c.annotations.title) {
        $existingByTitle[$c.annotations.title] = $c
    }
}

$jobs = @(
    @{ Num="09"; Name="atlas-integration"; Wave=1; Title="Project Atlas 09 | atlas-integration (Staging & QA)";             Folder="09-atlas-integration" },
    @{ Num="01"; Name="atlas-stgeorge";    Wave=1; Title="Project Atlas 01 | atlas-stgeorge (St. George Civic)";            Folder="01-atlas-stgeorge" },
    @{ Num="02"; Name="atlas-curtis";      Wave=1; Title="Project Atlas 02 | atlas-curtis (Curtis High School)";            Folder="02-atlas-curtis" },
    @{ Num="03"; Name="atlas-stapleton";   Wave=1; Title="Project Atlas 03 | atlas-stapleton (Stapleton Houses)";           Folder="03-atlas-stapleton" },
    @{ Num="08"; Name="atlas-environment"; Wave=1; Title="Project Atlas 08 | atlas-environment (Streets & Terrain Seams)";  Folder="08-atlas-environment" },
    @{ Num="04"; Name="atlas-richmond";    Wave=2; Title="Project Atlas 04 | atlas-richmond (Richmond Terr & Cassidy)";     Folder="04-atlas-richmond" },
    @{ Num="05"; Name="atlas-mariners";    Wave=2; Title="Project Atlas 05 | atlas-mariners (Mariners Harbor Houses)";      Folder="05-atlas-mariners" },
    @{ Num="06"; Name="atlas-southbeach";  Wave=2; Title="Project Atlas 06 | atlas-southbeach (South Beach/Berry/NewLane)"; Folder="06-atlas-southbeach" },
    @{ Num="07"; Name="atlas-todthill";    Wave=2; Title="Project Atlas 07 | atlas-todthill (Todt Hill Houses)";            Folder="07-atlas-todthill" }
)

$results = @()

foreach ($j in $jobs) {
    $wtPath = Join-Path $WorktreeRoot $j.Name
    $archDir = Join-Path $ArchiveRoot $j.Folder
    $refDir = Join-Path $archDir "References"
    if (-not (Test-Path $refDir)) { $refDir = $archDir }
    $promptPath = Join-Path $archDir "PROMPT.txt"
    $promptBody = Get-Content -Path $promptPath -Raw -Encoding UTF8

    $shouldActivate = ($LaunchMode -eq "all") -or ($LaunchMode -eq "wave1" -and $j.Wave -eq 1) -or ($LaunchMode -eq "wave2" -and $j.Wave -eq 2)

    if ($existingByTitle.ContainsKey($j.Title)) {
        $ec = $existingByTitle[$j.Title]
        $isEmptyPlaceholder = (-not $ec.state.PSObject.Properties['updateTime']) -or (-not $ec.state.updateTime)
        if ($shouldActivate -and $ec.state.runState -eq "RUN_STATE_IDLE" -and $isEmptyPlaceholder) {
            # Replace empty queued Wave-2 placeholder with an activated session containing the full prompt
            $delBody = [System.Text.Encoding]::UTF8.GetBytes((@{ conversationId = $ec.id } | ConvertTo-Json -Compress))
            Invoke-RestMethod -Uri "$baseUrl/DeleteConversation" -Method Post -Headers $headers -Body $delBody | Out-Null
        } else {
            $results += [PSCustomObject]@{
                Num            = $j.Num
                Worktree       = $j.Name
                Wave           = $j.Wave
                ConversationId = $ec.id
                RunState       = $ec.state.runState
                SessionStatus  = "EXISTING"
                WorktreePath   = $wtPath
                ReferencePath  = $refDir
            }
            continue
        }
    }

    $fullPrompt = @"
MANDATORY WORKTREE BINDING (READ FIRST):
- Assigned Git Worktree Directory: $wtPath
- Assigned Git Branch: $($j.Name)
- Validated Foundation Base SHA: $FoundationSha (tag: atlas-foundation-v1.0, Snapshot: ATLAS-SNAPSHOT-2026-12-13-V1)
- Assigned Reference Folder (READ-ONLY): $refDir
- Assigned Worktree Package Folder (READ-ONLY): $archDir
- Shared Read-Only GIS Cache Root: C:\Users\Shadow\atlas-gis-cache
- Full Staten Island Building GeoPackage (114,054 buildings): C:\Users\Shadow\atlas-gis-cache\db\staten_island_buildings.gpkg
- Commissioned Targets GeoPackage (71 footprints, tracked): $wtPath\config\atlas\commissioned_targets.gpkg
- Authoritative Python Venv (pymateria 0.2.1, szio 1.4.0, pyproj, shapely, trimesh): C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe
- IMPORTANT: Execute ALL git commands, edits, builds, and commits STRICTLY inside $wtPath on branch $($j.Name). NEVER touch main, other worktrees, global server.cfg, or live VPS.
- Read NEXT_WORKTREE_INSTRUCTIONS.md, WORKTREE_OWNERSHIP.md, COORDINATE_SYSTEM.md, ASSET_PRODUCTION_STANDARD.md, and MLO_PRODUCTION_STANDARD.md in $wtPath before writing assets.
- Do not run a live FiveM test client concurrently with other sessions (single-PC rule). Complete all offline builds, rage-cli validations, 17-check validator gates, 3D renders, fragment outputs, and local git commits autonomously.

========================================================================
$promptBody
"@

    $reqObj = [ordered]@{
        title = $j.Title
        model = "pro"
        tags  = @("project-atlas", "wave-$($j.Wave)", $j.Name)
    }
    if ($env:ANTIGRAVITY_PROJECT_ID) {
        $reqObj["projectId"] = $env:ANTIGRAVITY_PROJECT_ID
    }
    if ($shouldActivate) {
        $reqObj["prompt"] = @(@{ text = $fullPrompt })
    }

    $jsonBytes = [System.Text.Encoding]::UTF8.GetBytes(($reqObj | ConvertTo-Json -Depth 6))
    $created = Invoke-RestMethod -Uri "$baseUrl/CreateConversation" -Method Post -Headers $headers -Body $jsonBytes
    $conv = $created.conversation

    $results += [PSCustomObject]@{
        Num            = $j.Num
        Worktree       = $j.Name
        Wave           = $j.Wave
        ConversationId = $conv.id
        RunState       = $conv.state.runState
        SessionStatus  = $(if ($shouldActivate) { "ACTIVE_LAUNCHED" } else { "WAITING_QUEUED" })
        WorktreePath   = $wtPath
        ReferencePath  = $refDir
    }
}

$results | Format-Table Num, Worktree, Wave, SessionStatus, RunState, ConversationId -AutoSize
$outPath = Join-Path (git rev-parse --show-toplevel).Trim() "reports\atlas_foundation\worktree_sessions_report.json"
$results | ConvertTo-Json -Depth 4 | Set-Content -Path $outPath -Encoding UTF8
Write-Output "Saved session registry -> $outPath"
