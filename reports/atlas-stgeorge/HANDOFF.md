# Project Atlas (`atlas-stgeorge`) — Handoff & Reproduction Report

- **Worktree / Branch**: `atlas-stgeorge` (`C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-stgeorge`)
- **Foundation Snapshot**: `d8a28250f5b88a40953dd2c7f7f1841cee819b65` (`ATLAS-SNAPSHOT-2026-12-13-V1`)
- **Unified FiveM Resource**: [`resources/[atlas]/atlas_stgeorge`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/resources/%5Batlas%5D/atlas_stgeorge/fxmanifest.lua) (`56` stream files + `fxmanifest.lua`, `0.943 MB`, `55/55` RSC7 assets `rage-cli` validated, `integrate_fragments()` `valid=True` / `conflicts=0`)
- **Ferry Terminal Preservation**: St. George Ferry Terminal (`BIN 5141706`) untouched; minimum separation distance measured at **`206.05 m`**.

## 1. Delivered Civic District Assets (5 Distinct Civic Sites / 6 BINs)
| Order | BIN | Address / Name | Staged Gate | Walkability Raycasts | Facade Comparison | Asset Record |
|---|---|---|---|---|---|---|
| 1 | `5000064` | 18 Richmond Terrace (Historic Courthouse) | `15/17` (`04` hillside + `06` GPKG sidewalk) | `7/7` PASS | [`facade_comp_5000064_18_richmond_courthouse.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/facade_comp_5000064_18_richmond_courthouse.png) | [`asset_record_5000064`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/asset_record_5000064_18_richmond_courthouse.md) |
| 2 | `5000090` | 100 Richmond Terrace (Family Court) | `17/17` PASS | `5/5` PASS | [`facade_comp_5000090_100_richmond_family_court.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/facade_comp_5000090_100_richmond_family_court.png) | [`asset_record_5000090`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/asset_record_5000090_100_richmond_family_court.md) |
| 3A | `5151735` | 26 Central Avenue (2015 Courthouse) | `16/17` (`04` hillside) | `4/4` PASS | [`facade_comp_5151735_26_central_courthouse.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/facade_comp_5151735_26_central_courthouse.png) | [`asset_record_5151735`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/asset_record_5151735_26_central_courthouse.md) |
| 3B | `5151736` | 54 Central Avenue (Municipal Parking Garage) | `16/17` (`04` hillside) | `2/2` PASS | [`facade_comp_5151736_54_central_municipal_garage.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/facade_comp_5151736_54_central_municipal_garage.png) | [`asset_record_5151736`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/asset_record_5151736_54_central_municipal_garage.md) |
| 4 | `5000085` | 130 Stuyvesant Place (Costantino Center) | `15/17` (`04` hillside + `06` GPKG sidewalk) | `4/4` PASS | [`facade_comp_5000085_130_stuyvesant_judicial.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/facade_comp_5000085_130_stuyvesant_judicial.png) | [`asset_record_5000085`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/asset_record_5000085_130_stuyvesant_judicial.md) |
| 5 | `5000063` | 10 Richmond Terrace (Borough Hall) | `15/17` (`04` hillside + `06` GPKG sidewalk) | `5/5` PASS | [`facade_comp_5000063_10_richmond_borough_hall.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/facade_comp_5000063_10_richmond_borough_hall.png) | [`asset_record_5000063`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/asset_record_5000063_10_richmond_borough_hall.md) |

- **Ferry Approach Day/Night Skyline**: [`ferry_approach_day_night_comparison.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/ferry_approach_day_night_comparison.png) & [`terminal_plaza_day_view.png`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/reports/atlas-stgeorge/terminal_plaza_day_view.png)
- **Reversible V3.2 Exclusions**: [`replaced_v32_placeholders.json`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-stgeorge/fragments/atlas-stgeorge/replaced_v32_placeholders.json) (6 exact GUIDs: `2276856999`, `536108141`, `3591216095`, `3906907075`, `372103357`, `1077796122`).

## 2. Known Limitations, Terrain Dependencies & Honest Scope Notes
1. **Live FiveM Runtime Playtest (`RUNTIME_PASSED` Pending)**: Per the worktree hardware rule (`single-PC rule`), no concurrent live FiveM game client was launched; all geometry, collision BVHs, MLO portals/rooms, shader texture dictionaries, `_manifest.ymf`, and fragment integration were verified offline.
2. **Hillside Validator Checks (`Check 04` & `Check 06`)**:
   - Unmodified `atlas_foundation.validator.Check 04` compares `ground_elevation_m >= max_corner_ground_z_m - 1.50`. St. George's coastal bluff drops `3.8 m`–`8.5 m` from Stuyvesant/Central down to Richmond Terrace (`slope 7.8%–11.4%`), so centroids sit below the uphill corner by `> 1.5 m` on `5000064`, `5151735`, `5151736`, `5000085`, `5000063`. Our buildings extend foundation plinths `>= 1.25 m` below min downhill corners (Check 03 `6/6` PASS) and connect multiple grade levels internally with verified stairs (`27/27` custom grade walkability raycasts PASS).
   - Unmodified `Check 06` tests the raw NYC Open Data `commissioned_targets.gpkg` polygon directly against `raw_gis/*/sidewalk.json`; historic civic porticoes/steps at `5000064`, `5000085`, and `5000063` extend over the planimetric sidewalk strip in the official NYC survey polygon itself.
3. **Terrain Integration Request (`atlas-environment` / `atlas-integration`)**: V3.2 ground `.ybn`s retain baked legacy rooftop heights inside the interiors of `BIN 5000090` (`25.07 m`), `BIN 5151736` (`40.37 m`), and `BIN 5000063` (`31.78 m`) (while perimeter street entrances match 1m DEM). Flatten those 3 legacy building pockets during district ground integration so ground-floor interior rooms stay unoccluded by terrain collision in live play.
4. **Editable Intermediates**: `.glb` meshes and Sollumz `.xml` files are exported alongside staging builds in `build/atlas-stgeorge/stage_bin_<bin>/` (ignored by Git per `.gitignore`).

## 3. How to Reproduce the Build & Tests
```powershell
cd C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-stgeorge
$env:PYTHONPATH = "."
$PY = "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe"
& $PY scripts/atlas_stgeorge/build_references_and_ledger.py
& $PY scripts/atlas_stgeorge/bldg_18_richmond.py
& $PY scripts/atlas_stgeorge/bldg_100_richmond.py
& $PY scripts/atlas_stgeorge/bldg_26_central.py
& $PY scripts/atlas_stgeorge/bldg_130_stuyvesant.py
& $PY scripts/atlas_stgeorge/bldg_10_borough_hall.py
& $PY scripts/atlas_stgeorge/assemble_district.py
& $PY scripts/atlas_stgeorge/render_ferry_skyline.py
& $PY -m pytest tests/test_atlas_foundation.py tests/test_atlas_stgeorge.py -v
```
