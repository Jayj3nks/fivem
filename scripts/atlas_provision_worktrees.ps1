<#
.SYNOPSIS
    Safely provisions and configures all 10 independent Project Atlas Git worktrees
    and their corresponding branches from the validated Phase 0 Foundation SHA.

.DESCRIPTION
    - Respects existing branches and worktrees (never uses --force, never resets or deletes work).
    - Uses sparse checkout matching the repository's lightweight checkout (~2-4 MB per worktree).
    - Assigns each worktree its respective PROMPT.txt, CSV records, and read-only reference path
      from C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees\.
    - Initializes independent build output, reports, fragment, and resource skeleton directories.
#>
[CmdletBinding()]
param(
    [string]$BaseCommit = "HEAD",
    [string]$WorktreeRoot = "C:\Users\Shadow\.gemini\antigravity\worktrees\fivem",
    [string]$AtlasArchiveRoot = "C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees",
    [string]$SharedCacheRoot = "C:\Users\Shadow\atlas-gis-cache",
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoTop = (git rev-parse --show-toplevel).Trim()
$baseSha = (git rev-parse $BaseCommit).Trim()
Write-Output "=== Project Atlas Worktree Provisioner ==="
Write-Output "Repo Top:      $repoTop"
Write-Output "Base SHA:      $baseSha"
Write-Output "Worktree Root: $WorktreeRoot"
Write-Output "Archive Root:  $AtlasArchiveRoot"
Write-Output "DryRun:        $DryRun"

$worktrees = @(
    @{ Num="00"; Name="atlas-foundation";  Prefix="atf_";   Folder="00-atlas-foundation";  Resource="atlas_pilot_stapleton"; Wave="0 (Foundation)" },
    @{ Num="01"; Name="atlas-stgeorge";    Prefix="atsg_";  Folder="01-atlas-stgeorge";    Resource="atlas_stgeorge";        Wave="1 (Immediate)" },
    @{ Num="02"; Name="atlas-curtis";      Prefix="atcu_";  Folder="02-atlas-curtis";      Resource="atlas_curtis";          Wave="1 (Immediate)" },
    @{ Num="03"; Name="atlas-stapleton";   Prefix="atst_";  Folder="03-atlas-stapleton";   Resource="atlas_stapleton";       Wave="1 (Immediate)" },
    @{ Num="04"; Name="atlas-richmond";    Prefix="atrm_";  Folder="04-atlas-richmond";    Resource="atlas_richmond";        Wave="2 (Queued)" },
    @{ Num="05"; Name="atlas-mariners";    Prefix="atmh_";  Folder="05-atlas-mariners";    Resource="atlas_mariners";        Wave="2 (Queued)" },
    @{ Num="06"; Name="atlas-southbeach";  Prefix="atsb_";  Folder="06-atlas-southbeach";  Resource="atlas_southbeach";      Wave="2 (Queued)" },
    @{ Num="07"; Name="atlas-todthill";    Prefix="atth_";  Folder="07-atlas-todthill";    Resource="atlas_todthill";        Wave="2 (Queued)" },
    @{ Num="08"; Name="atlas-environment"; Prefix="atenv_"; Folder="08-atlas-environment"; Resource="atlas_environment";     Wave="1 (Immediate)" },
    @{ Num="09"; Name="atlas-integration"; Prefix="atint_"; Folder="09-atlas-integration"; Resource="atlas_integration";     Wave="1 (Immediate)" }
)

$existingWorktrees = (git worktree list --porcelain) -join "`n"
$existingBranches = @(git branch --format="%(refname:short)")
$sparsePaths = @(git sparse-checkout list)

$report = @()

foreach ($wt in $worktrees) {
    $name = $wt.Name
    $wtPath = Join-Path $WorktreeRoot $name
    $archiveDir = Join-Path $AtlasArchiveRoot $wt.Folder
    $promptSrc = Join-Path $archiveDir "PROMPT.txt"

    $branchExists = $existingBranches -contains $name
    $pathExists = Test-Path $wtPath
    $registered = $existingWorktrees -match [regex]::Escape($wtPath.Replace("\", "/"))

    $status = "PLANNED"
    if ($registered -or $pathExists) {
        $status = "ALREADY_EXISTS"
    } elseif ($DryRun) {
        $status = "DRY_RUN_WOULD_CREATE"
    } else {
        if ($branchExists) {
            git worktree add --no-checkout $wtPath $name | Out-Null
        } else {
            git worktree add --no-checkout -b $name $wtPath $baseSha | Out-Null
        }
        # Apply sparse checkout matching foundation so each worktree stays compact (~3-6 MB)
        git -C $wtPath sparse-checkout init --cone | Out-Null
        if ($sparsePaths.Count -gt 0) {
            git -C $wtPath sparse-checkout set --skip-checks $sparsePaths atlas_foundation config/atlas fragments references reports "resources/[atlas]" | Out-Null
        }
        git -C $wtPath checkout $name | Out-Null
        $status = "CREATED"
    }

    # Configure independent directories & assign PROMPT.txt / reference pointers inside worktree (untracked local workspace files)
    if (-not $DryRun -and (Test-Path $wtPath)) {
        $dirs = @(
            (Join-Path $wtPath "build\$name"),
            (Join-Path $wtPath "reports\$name"),
            (Join-Path $wtPath "fragments\$name"),
            (Join-Path $wtPath "resources\[atlas]\$($wt.Resource)")
        )
        foreach ($d in $dirs) {
            New-Item -ItemType Directory -Force -Path $d | Out-Null
        }

        # Copy assigned PROMPT.txt & reference CSVs into worktree-local `.atlas-assignment/` (kept outside Git commits via .git/info/exclude)
        $assignDir = Join-Path $wtPath ".atlas-assignment"
        New-Item -ItemType Directory -Force -Path $assignDir | Out-Null
        if (Test-Path $promptSrc) {
            Copy-Item $promptSrc (Join-Path $assignDir "PROMPT.txt") -Force
        }
        Get-ChildItem $archiveDir -Filter "*.csv" -ErrorAction SilentlyContinue | ForEach-Object {
            Copy-Item $_.FullName (Join-Path $assignDir $_.Name) -Force
        }

        # Write local worktree assignment manifest pointing to read-only shared caches
        $refDir = Join-Path $archiveDir "References"
        $metaObj = [ordered]@{
            worktree_num          = $wt.Num
            worktree_id           = $name
            branch                = $name
            base_foundation_sha   = $baseSha
            foundation_snapshot   = "ATLAS-SNAPSHOT-2026-12-13-V1"
            asset_prefix          = $wt.Prefix
            resource_dir          = "resources/[atlas]/$($wt.Resource)"
            build_dir             = "build/$name"
            reports_dir           = "reports/$name"
            fragment_dir          = "fragments/$name"
            launch_wave           = $wt.Wave
            prompt_file           = (Join-Path $assignDir "PROMPT.txt")
            archive_folder        = $archiveDir
            references_readonly   = $(if (Test-Path $refDir) { $refDir } else { $archiveDir })
            shared_gis_cache      = $SharedCacheRoot
            full_building_gpkg    = (Join-Path $SharedCacheRoot "db\staten_island_buildings.gpkg")
            commissioned_gpkg     = (Join-Path $wtPath "config\atlas\commissioned_targets.gpkg")
            python_exe            = "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe"
        }
        $metaObj | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $assignDir "worktree_assignment.json") -Encoding UTF8

        # Ensure .atlas-assignment/ and build/ stay ignored cleanly via worktree-local git exclude
        $wtGitDir = (git -C $wtPath rev-parse --git-dir).Trim()
        if (-not [System.IO.Path]::IsPathRooted($wtGitDir)) {
            $wtGitDir = Join-Path $wtPath $wtGitDir
        }
        $infoDir = Join-Path $wtGitDir "info"
        New-Item -ItemType Directory -Force -Path $infoDir | Out-Null
        $exclFile = Join-Path $infoDir "exclude"
        $exclText = if (Test-Path $exclFile) { Get-Content $exclFile -Raw } else { "" }
        foreach ($pat in @(".atlas-assignment/", "build/")) {
            if ($exclText -notmatch [regex]::Escape($pat)) {
                Add-Content -Path $exclFile -Value $pat
            }
        }
    }

    $report += [PSCustomObject]@{
        Num        = $wt.Num
        Worktree   = $name
        Branch     = $name
        Prefix     = $wt.Prefix
        Wave       = $wt.Wave
        Status     = $status
        Path       = $wtPath
        ArchiveRef = $archiveDir
    }
}

$report | Format-Table -AutoSize
$reportJsonPath = Join-Path $repoTop "reports\atlas_foundation\worktree_provisioning_report.json"
if (-not $DryRun) {
    $report | ConvertTo-Json -Depth 4 | Set-Content -Path $reportJsonPath -Encoding UTF8
    Write-Output "Saved provisioning report -> $reportJsonPath"
}
