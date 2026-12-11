# SPDX-License-Identifier: GPL-3.0-or-later
# Reproducible, SHA-256-pinned isolated staging installer for:
#   - Coffeelot/cw-performance v3.0 (9f32d7ff86f8546150223568ed14179e389ae1b4, GPL-3.0)
#   - Coffeelot/cw-racingapp   v6.2.11 (b3cc5dd4c6ef29f0bf6559b1b2ec230982d22d40, GPL-3.0)
# Installs strictly into gitignored .local/staging/racing-candidate/ without modifying
# tracked resources/ or replacing qbx_lapraces / qbx_streetraces.

[CmdletBinding()]
param(
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$dlDir = Join-Path $repoRoot '.local\staging\downloads'
$candDir = Join-Path $repoRoot '.local\staging\racing-candidate'
New-Item -ItemType Directory -Force -Path $dlDir, $candDir | Out-Null

$packages = @(
    @{
        Name   = 'cw-performance'
        Repo   = 'Coffeelot/cw-performance'
        Tag    = 'v3.0'
        Commit = '9f32d7ff86f8546150223568ed14179e389ae1b4'
        Sha256 = 'a5c114bc80f65adc22987e0e45ed4a689ef7de8af4a8405fd65e70a3c079bf32'
    },
    @{
        Name   = 'cw-racingapp'
        Repo   = 'Coffeelot/cw-racingapp'
        Tag    = 'v6.2.11'
        Commit = 'b3cc5dd4c6ef29f0bf6559b1b2ec230982d22d40'
        Sha256 = '8399db9b2ae1fe76ecb963ac1102d0b7e231135f7a128a9a4e299ce001bd61c7'
    }
)

foreach ($pkg in $packages) {
    $zipPath = Join-Path $dlDir ("{0}-{1}.zip" -f $pkg.Name, $pkg.Commit.Substring(0, 8))
    if ($Force -or -not (Test-Path -LiteralPath $zipPath)) {
        $url = "https://github.com/{0}/archive/{1}.zip" -f $pkg.Repo, $pkg.Commit
        Write-Output "Downloading $($pkg.Name) $($pkg.Tag) ($($pkg.Commit.Substring(0, 8)))..."
        Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
    }

    $actualHash = (Get-FileHash -Algorithm SHA256 -Path $zipPath).Hash.ToLowerInvariant()
    if ($actualHash -ne $pkg.Sha256) {
        throw "SHA-256 mismatch for $($pkg.Name): expected $($pkg.Sha256), got $actualHash"
    }

    $destDir = Join-Path $candDir $pkg.Name
    if ($Force -or -not (Test-Path -LiteralPath (Join-Path $destDir 'fxmanifest.lua'))) {
        if (Test-Path -LiteralPath $destDir) { Remove-Item -LiteralPath $destDir -Recurse -Force }
        $tmpDir = Join-Path $dlDir ("extract_" + $pkg.Name)
        if (Test-Path -LiteralPath $tmpDir) { Remove-Item -LiteralPath $tmpDir -Recurse -Force }
        Expand-Archive -Path $zipPath -DestinationPath $tmpDir -Force
        $inner = Get-ChildItem -LiteralPath $tmpDir -Directory | Select-Object -First 1
        Move-Item -LiteralPath $inner.FullName -Destination $destDir
        Remove-Item -LiteralPath $tmpDir -Recurse -Force
    }

    $licPath = Join-Path $destDir 'LICENSE'
    if (-not (Test-Path -LiteralPath $licPath)) {
        throw "Missing LICENSE file in $($pkg.Name)"
    }
    $licText = Get-Content -LiteralPath $licPath -Raw
    if ($licText -notmatch 'GNU GENERAL PUBLIC LICENSE' -or $licText -notmatch 'Version 3') {
        throw "Unexpected license text in $($pkg.Name); expected GPL-3.0"
    }
    Write-Output ("Verified {0} {1} (GPL-3.0, SHA-256 {2})" -f $pkg.Name, $pkg.Tag, $actualHash.Substring(0, 12))
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
function Write-Utf8NoBom([string]$path, [string]$content) {
    $clean = $content.TrimStart([char]0xFEFF)
    [System.IO.File]::WriteAllText($path, $clean, $utf8NoBom)
}

# --- Isolated staging patches (never touch tracked repository resources/) ---

# 1. cw-performance: uncomment @ox_lib/init.lua (required by client lib.notify / lib.addKeybind)
$perfManifest = Join-Path $candDir 'cw-performance\fxmanifest.lua'
$perfManifestTxt = Get-Content -LiteralPath $perfManifest -Raw -Encoding UTF8
$perfManifestTxt = $perfManifestTxt -replace "--\s*'@ox_lib/init\.lua',", "'@ox_lib/init.lua',"
Write-Utf8NoBom $perfManifest $perfManifestTxt

# 2. cw-performance: unbind defaultKey 'LMENU' so LEFT ALT stays dedicated to ox_target (/checkscore remains enabled)
$perfDraw = Join-Path $candDir 'cw-performance\client\drawtextDisplaying.lua'
$perfDrawTxt = Get-Content -LiteralPath $perfDraw -Raw -Encoding UTF8
$perfDrawTxt = $perfDrawTxt -replace "defaultKey\s*=\s*'LMENU'", "defaultKey = ''"
Write-Utf8NoBom $perfDraw $perfDrawTxt

# 3. cw-racingapp: disable cryptocurrency completely, pay in 'bank', keep ox_inventory/ox_target, enable commands for staging eval
$raceCfg = Join-Path $candDir 'cw-racingapp\shared\config.lua'
$raceCfgTxt = Get-Content -LiteralPath $raceCfg -Raw -Encoding UTF8
$raceCfgTxt = $raceCfgTxt -replace 'Config\.EnableCommands\s*=\s*false', 'Config.EnableCommands = true'
$raceCfgTxt = $raceCfgTxt -replace "Config\.Inventory\s*=\s*'qb'", "Config.Inventory = 'ox'"
$raceCfgTxt = $raceCfgTxt -replace 'allowBuyingCrypto\s*=\s*true', 'allowBuyingCrypto = false'
$raceCfgTxt = $raceCfgTxt -replace 'allowSellingCrypto\s*=\s*true', 'allowSellingCrypto = false'
$raceCfgTxt = $raceCfgTxt -replace 'allowTransferCrypto\s*=\s*true', 'allowTransferCrypto = false'
$raceCfgTxt = $raceCfgTxt -replace 'useRacingCrypto\s*=\s*true', 'useRacingCrypto = false'
$raceCfgTxt = $raceCfgTxt -replace "racing\s*=\s*'racingcrypto'", "racing = 'bank'"
$raceCfgTxt = $raceCfgTxt -replace "automationPayout\s*=\s*'racingcrypto'", "automationPayout = 'bank'"
$raceCfgTxt = $raceCfgTxt -replace "participationPayout\s*=\s*'racingcrypto'", "participationPayout = 'bank'"
$raceCfgTxt = $raceCfgTxt -replace "bountyPayout\s*=\s*'racingcrypto'", "bountyPayout = 'bank'"
$raceCfgTxt = $raceCfgTxt -replace "(?m)^\s*\{\s*title\s*=\s*'RAC'\s*,\s*value\s*=\s*'racingcrypto'\s*\}\s*,?\r?\n", ""
Write-Utf8NoBom $raceCfg $raceCfgTxt

# 4. cw-racingapp Qbox bridge: use canonical ox_inventory:AddItem instead of deprecated player.Functions.AddItem
$qboxBridge = Join-Path $candDir 'cw-racingapp\bridge\server\qbox.lua'
$qboxBridgeTxt = Get-Content -LiteralPath $qboxBridge -Raw -Encoding UTF8
$qboxBridgeTxt = $qboxBridgeTxt -replace 'return player\.Functions\.AddItem\(itemName,\s*amount,\s*nil,\s*metadata\)', 'return exports.ox_inventory:AddItem(tonumber(src), itemName, amount, metadata)'
Write-Utf8NoBom $qboxBridge $qboxBridgeTxt

# Write marker file for quick verification
$webDistOk = Test-Path -LiteralPath (Join-Path $candDir 'cw-racingapp\web\dist\index.html')
if (-not $webDistOk) {
    throw 'Expected prebuilt cw-racingapp/web/dist/index.html was not found.'
}

$meta = @{
    installedAtUtc = (Get-Date).ToUniversalTime().ToString('o')
    cwPerformance  = 'v3.0 (9f32d7ff86f8546150223568ed14179e389ae1b4, GPL-3.0)'
    cwRacingApp    = 'v6.2.11 (b3cc5dd4c6ef29f0bf6559b1b2ec230982d22d40, GPL-3.0)'
    cryptoEnabled  = $false
    payoutAccount  = 'bank'
    oxTargetClashFixed = $true
} | ConvertTo-Json -Depth 3
Set-Content -LiteralPath (Join-Path $candDir 'staging-eval-meta.json') -Value $meta -Encoding UTF8

Write-Output 'Isolated racing candidate ready at .local\staging\racing-candidate\ (crypto OFF, bank payouts, LEFT ALT preserved).'
