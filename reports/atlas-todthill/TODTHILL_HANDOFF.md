# PROJECT ATLAS — WORKTREE 07 (`atlas-todthill`) HANDOFF

**Worktree:** `C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-todthill`  
**Branch:** `atlas-todthill` (Base SHA: `d8a28250f5b88a40953dd2c7f7f1841cee819b65`, Snapshot: `ATLAS-SNAPSHOT-2026-12-13-V1`)  
**Development:** NYCHA Todt Hill Houses (BBL `5007060001`, 7 buildings, AMP `NY005000520`, TDS `042`)  
**Overall Status:** `OFFLINE_CHECKED` (Live FiveM runtime test pending under single-PC concurrency rule)

---

## 1. Delivered Assets & Key Files

- **Production Resource (Consolidated, `2` YMAPs total):**
  - [resources/[atlas]/atlas_todthill/fxmanifest.lua](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/resources/%5Batlas%5D/atlas_todthill/fxmanifest.lua)
  - [resources/[atlas]/atlas_todthill/stream/](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/resources/%5Batlas%5D/atlas_todthill/stream):
    - `atth_shared_arch.ytd` (shared DirectXTex BC1/BC3 texture dictionary with full mipmaps)
    - `atth_todthill.ytyp` (`35` archetypes across all 7 buildings: `7 x [ext_hd, ext_lod1, ext_lod2, int_shell, mlo]`)
    - `atth_todthill_ext.ymap` (`21` entities forming `7` 3-tier `SLOD1 -> LOD -> HD` chains + `7` `ext_col` physics dictionaries)
    - `atth_todthill_milo_.ymap` (`7` `ArchetypeEntityMloInstance` placements)
    - `_manifest.ymf` (`2` maps, `1` ITYP, `7` interiors; total stream size `1568.63 KB`, max file `1037.80 KB`)
  - [resources/[atlas]/atlas_todthill/ox_doorlock_doors.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/resources/%5Batlas%5D/atlas_todthill/ox_doorlock_doors.json) (`14` doorway doorlock descriptors)
  - [resources/[atlas]/atlas_todthill/build_metadata.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/resources/%5Batlas%5D/atlas_todthill/build_metadata.json)
- **Production Pipeline Modules (`scripts/todthill/`):**
  - [`__init__.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/__init__.py), [`survey.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/survey.py), [`textures.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/textures.py), [`mlo_design.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/mlo_design.py), [`geometry_builder.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/geometry_builder.py), [`compiler.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/compiler.py), [`render3d.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/render3d.py), [`validate_todthill.py`](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/scripts/todthill/validate_todthill.py)
- **Survey, Profiles, Visuals & Validation Reports (`reports/atlas-todthill/`):**
  - [todt_hill_7_building_records.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/todt_hill_7_building_records.json) (ordered steepest-first)
  - [todt_hill_elevation_profiles.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/todt_hill_elevation_profiles.json) & [todt_hill_elevation_profiles.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/todt_hill_elevation_profiles.png)
  - [todthill_entrance_clearance_tests.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/todthill_entrance_clearance_tests.json)
  - [todthill_validation_report.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/todthill_validation_report.json)
  - [todthill_task_ledger.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/todthill_task_ledger.json)
  - [survey/todt_hill_campus_gis_overlay.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/survey/todt_hill_campus_gis_overlay.png)
  - Per-building renders under [reports/atlas-todthill/renders/](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/reports/atlas-todthill/renders): uphold/downhill 3D views (`*_downhill_3d.png`, `*_uphill_3d.png`, `*_entrance_3d.png`, `*_aerial_iso_3d.png`, `*_grade_views_sheet.png`), `rage screenshot --cull` 6-view grids, `rage plot --labels` MLO floorplans, and GIS/MLO overlays (`*_footprint_overlay.png`).
- **Worktree Fragment & Integration Handoffs (`fragments/atlas-todthill/`):**
  - [fragment.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/fragments/atlas-todthill/fragment.json) & [resources.cfg](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/fragments/atlas-todthill/resources.cfg)
  - [exclusion_layer.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/fragments/atlas-todthill/exclusion_layer.json) (`7` replaced BINs, `14` V3.2 entities in `si_v3_t011_013_bldgs.ymap`, `7` paired collision cut polygons in `col_si_v3_t011_013_q10_gnd.ybn`, `31` conflicting V3.2 props)
  - [environment_handoff_trees.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/fragments/atlas-todthill/environment_handoff_trees.json) (`51` lawn broadleaf tree candidates cleared >= 7.5 m from facades and >= 3.5 m from paths/roads/playground)
- **Reference Packs (`references/atlas-todthill/`):**
  - Campus orthos + per-building `BIN_<bin>_todt_hill_houses_b<01..07>/reference_manifest.json` and 2024 6-inch aerial crops.

---

## 2. Building Summary (Ordered Steepest-First)

| Bldg | BIN | Addresses | Slope (%) | Grade Diff | DEM Range (m) | Level 1 Datum `Z_f1` | Foundation Drop | Carved F1 Win | Exposed Vents | Clearance Tests | Foundation 17-Check |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **B6** | `5108961` | 34 La Guardia Ave / 204 Schmidts Ln | `3.823%` | `2.659 m` | `75.324..77.983` | `77.90 m` | `3.93 m` | `9` | `13` | PASS | `16/17` (Note 1) |
| **B3** | `5108964` | 275 / 289 Westwood Ave | `3.532%` | `2.451 m` | `76.109..78.560` | `78.30 m` | `3.54 m` | `10` | `18` | PASS | `16/17` (Note 2) |
| **B2** | `5108963` | 801 / 791 Manor Rd | `3.468%` | `2.413 m` | `75.770..78.183` | `77.85 m` | `3.43 m` | `12` | `16` | PASS | `17/17` |
| **B7** | `5108960` | 20 La Guardia / 176-184 Schmidts Ln | `3.338%` | `2.316 m` | `74.732..77.048` | `76.85 m` (+Annex `74.90 m`) | `3.47 m` | `8` | `19` | PASS | `16/17` (Note 2) |
| **B4** | `5108965` | 247 / 263 Westwood Ave | `2.811%` | `1.948 m` | `77.086..79.034` | `78.90 m` | `3.16 m` | `11` | `23` | PASS | `16/17` (Note 2) |
| **B1** | `5110030` | 773 / 761 Manor Rd | `2.708%` | `1.880 m` | `76.330..78.210` | `77.95 m` | `2.97 m` | `11` | `2` | PASS | `17/17` |
| **B5** | `5108962` | 231 / 235 Westwood Ave | `2.619%` | `1.824 m` | `77.119..78.943` | `78.80 m` | `3.03 m` | `11` | `7` | PASS | `17/17` |

- **Note 1 (`B6` Check `05_road_intersections`):** NYC OTI's official `commissioned_targets.gpkg` polygon for `BIN 5108961` overlaps Planimetrics `roadbed.json` service apron by `3.791 m^2`. Footprint preserved at `IoU = 1.000` (no geometry shrinkage).
- **Note 2 (`B3`, `B7`, `B4` Check `04_buried_buildings`):** Unmodified `atlas_foundation/validator.py` compares the GPKG centroid DEM against `max_corner - 1.50 m` instead of `build_metadata["world_anchor_fivem_xyz"][2]`. Placed level-1 datums (`78.30 m`, `76.85 m`, `78.90 m`) satisfy slope-aware datum checks with `1.35 m` minimum downhill foundation penetration across all corners.

---

## 3. Data Provenance & Floor Coverage

- **Verified Measured:** 28-vertex NYC OTI double-cross footprints (`IoU=1.000`), NYS ITS 1 m LiDAR DEM corner/entrance/transect elevations, NYC OTI DA16 3D surveyed main roofs (`93.63..95.63 m`), twin rooftop bulkheads, B7 1-story Senior Center annex (`floor ~74.90 m`, `roof 78.61 m`), NYCHA TDS 042 site map (`todt-hill.pdf`), and 2024 6-inch aerials / reference photography (`01.jpg..06.jpg`).
- **Inferred:** Level-1 floor datum `Z_f1` calibrated from LoD2 roof minus 6 brick stories (`~16.76 m`) checked against uphill entrance grade; masonry wall thickness `0.42 m`, interior partitions `0.16 m`; exposed downhill concrete plinth vents restricted strictly to walls where `local_dem <= Z_f1 - 1.15 m` (never buried on uphill sides).
- **Fictionalized Playable:** Ground-floor (F1) 8-room double-cross MLO layout (West & East lobbies, central corridor, walkable 2-flight U-turn stairwell + Level-2 upper landing stub, role-tailored Common Space / B7 Senior Center Annex, furnished Apt 1A Living/Bedroom, Apt 1B Studio) using verified GTA V props; upper Floors 2–6 are exterior visual/collision shells tracked explicitly in `floor_tracking`.

---

## 4. Missing Coverage & Cross-Worktree Requests

1. **Pending Live FiveM Runtime QA (`RUNTIME_PASSED`):** Deferred per single-PC rule. Once integrated into staging server, walk uphill/downhill approaches, West/East portals, B7 Senior Center annex stair (`Z=0.0 -> -1.95 m`), Apt 1A/1B interiors, stairwell flights, day/night lighting, and LOD transitions (`1800/650/240 m`).
2. **Request to `atlas-integration`:** Apply [exclusion_layer.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/fragments/atlas-todthill/exclusion_layer.json) to disable `14` legacy entities in `si_v3_t011_013_bldgs.ymap`, cut `7` elevated V3.2 placeholder building collision hulls in `col_si_v3_t011_013_q10_gnd.ybn` while preserving terrain, remove `31` colliding V3.2 props, and route `ox_doorlock_doors.json`.
3. **Request to `atlas-environment`:** Place lawn broadleaf canopy trees using the `51` pre-cleared coordinates in [environment_handoff_trees.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-todthill/fragments/atlas-todthill/environment_handoff_trees.json).
4. **Request to `atlas-foundation`:** Update Check `04_buried_buildings` in `validator.py` to evaluate `meta["world_anchor_fivem_xyz"][2]` instead of raw GPKG centroid elevation on sloped sites.

---

## 5. Reproduction Commands (from Worktree Root)

```powershell
cd C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-todthill
$env:PYTHONPATH = "."
C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m pytest tests/test_atlas_foundation.py
C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m scripts.todthill.survey
C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m scripts.todthill.validate_todthill
C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m atlas_foundation.integrate
```
