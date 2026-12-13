# Project Atlas `atlas-richmond` — 17-Check Production Validation & Budget Report

**Generated UTC:** `2026-12-13T18:32:07Z` | **Passed:** **`17 / 17`** (`all_17_passed=True`)
**RSC7 Binaries Validated (`rage.exe`):** `68` | **Integration Conflicts:** `0`

## Independent Placement Layers
- **Richmond Terrace Houses (`atrm_richmond_terrace`):** `20` ext entities (6 residential + garage + retaining walls), `6` MLO instances
- **Cassidy-Lafayette Houses (`atrm_cassidy_lafayette`):** `10` ext entities (3 reconciled buildings incl. H-complex `5001762` + pavilion), `3` MLO instances

## Performance Budget Summary
- Shared YTDs: `1` | YTYPs: `2` | YMAPs: `4` (<= 20) | YDRs: `39` | YBNs: `21`
- Stream Total: `1.838 MB` | Max File Size: `1.245 MB` (< 16 MB)

## 17-Check Matrix

| Check | Pass | Detail |
|---|:---:|---|
| `01_duplicate_placements` | PASS | 9 unique BINs & 39 unique GUIDs across 4 YMAPs |
| `02_overlapping_buildings` | PASS | 0 overlap(s) |
| `03_floating_buildings` | PASS | All 9 downhill plinths <= min_corner_z - 1.0 m |
| `04_buried_buildings` | PASS | All roofs cleanly above max corner DEM (+3.0m+) |
| `05_roadbed_intersections` | PASS | Roadbed overlaps: [] |
| `06_blocked_sidewalks` | PASS | Sidewalk overlaps: [] |
| `07_misaligned_entrances` | PASS | All exterior doorways raycast clear in _ext_col and _mlo_col |
| `08_missing_collision` | PASS | RSC7=True (68 files), col_reg=True, int_floors=True, roof_col=True |
| `09_incorrect_rotations` | PASS | All entity quaternions <0.05 deg |
| `10_incorrect_scale` | PASS | All entities 1.000:1.000 metric |
| `11_missing_textures` | PASS | 1 shared YTD (31 tex), 0 missing across 39 YDRs |
| `12_duplicate_or_unprefixed_assets` | PASS | 48 unique archetypes, 100% `atrm_` prefixed |
| `13_broken_lod_relationships` | PASS | All SLOD1->LOD->HD chains valid |
| `14_missing_resource_dependencies` | PASS | fxmanifest.lua registers both independent YTYPs & _manifest.ymf exists |
| `15_invalid_room_or_portal_refs` | PASS | All 9 MLO archetypes have hardened entity 0 on all rooms and valid portals |
| `16_invalid_streaming_extents` | PASS | All 4 YMAPs streaming extents strictly enclose entity extents |
| `17_worktree_boundary_crossing` | PASS | All 9 BINs + 2 ancillary structures strictly inside `atlas-richmond` partition |