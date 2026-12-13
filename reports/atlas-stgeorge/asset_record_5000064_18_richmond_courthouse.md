# Asset Record — SG-01 | BIN `5000064` | `18 RICHMOND TERRACE`

- **Official Name**: Richmond County Courthouse (Historic Supreme / Surrogate's Court) (1913-1919 (Carrere & Hastings))
- **BBL**: `5000070012` | **Canonical Frame Anchor FiveM**: `[6522.651, 7698.954, 16.336]` | **Yaw CCW**: `-59.864°`
- **Reversible V3.2 Placeholder Record**: `si_v3_t015_017_bldgs.ymap` | index `1` | archetype `si_v3_ref_hw1_07_wtrbuild01` | GUID `2276856999`
- **Validator Gate (`atlas_foundation.validator`)**: **`15/17 PASSED` (`all_passed=False`)**
- **Runtime Playtest**: Pending (single-PC hardware rule prevents concurrent live FiveM client).

## Geometry, Collision & LOD Budgets
- Exterior HD (`atsg_18_richmond_ext_hd.ydr`): `4782` tris | bbox `[-24.342010498046875, -21.62202262878418, -4.179999828338623]` .. `[38.14725875854492, 44.79999923706055, 22.350000381469727]`
- Exterior LOD1 (`_ext_lod1.ydr`): `424` tris (`dist=650 m`) | LOD2 (`_ext_lod2.ydr`): `124` tris (`dist=1800 m`)
- Exterior Collision (`_ext_col.ybn`): `394` tris (`BVH`, doorway portal carved cleanly)
- MLO Interior (`_int_shell.ydr`): `1826` tris | MLO Collision (`_mlo_col.ybn`): `744` tris (`RoomID=0` pruned, entity `0` attached to all rooms)

## Floor-by-Floor Playable Tracking
| Floor | Label | Tracking Status |
|---|---|---|
| Floor 1 | Richmond Terrace Portico & Ground Civic Rotunda | `playable` |
| Floor 2 | Stuyvesant Pl Piano Nobile / Historic Gallery | `playable_landing_and_shell` |
| Floor 3 | Attic / Judges Chambers & Copper Roof Truss | `shell` |

## MLO Rooms & Portals
- **Check 07 Doorway**: `{'center_x': 12.0, 'y_face': -21.14, 'width_m': 3.2, 'height_m': 3.4, 'portal_index': 0}`
| Room Idx | Name | Local Bounds `(X, Y, Z)` |
|---|---|---|
| 1 | `rm_rotunda` | X=`[-16.00, 24.00]`, Y=`[-21.14, -5.00]`, Z=`[0.00, 4.40]` |
| 2 | `rm_service_gallery` | X=`[-17.50, 0.20]`, Y=`[-5.00, 31.60]`, Z=`[0.00, 4.40]` |
| 3 | `rm_courtroom` | X=`[24.00, 35.80]`, Y=`[-19.50, -5.00]`, Z=`[0.00, 4.40]` |
| 4 | `rm_stair_core` | X=`[-21.80, -16.00]`, Y=`[-19.50, -5.00]`, Z=`[0.00, 4.40]` |

## Provenance Separation (`verified_measured` vs `inferred` vs `fictionalized_playable`)
- **Verified Measured**: EPSG:32118 L-footprint (61.53m x 56.47m), DEM grade [13.402, 20.435m] (11.43% slope), LoD2 copper roof peak 37.96m (+21.62m local), 6 Corinthian column portico on Richmond Terrace (+Y=+35.33m), 2-flight granite stair + intermediate landing.
- **Inferred Architectural**: Step riser count (20 exterior steps at ~0.165m rise), portico recess depth (3.73m), classical window transom & dormer spacing (~5.2m bays), 0.45m plinth depth below min downhill corner (-4.20m local / 12.14m world).
- **Fictionalized Playable Interior**: Floor 1 playable public Grand Marble Rotunda, Surrogate Clerk Service Gallery, Ceremonial Courtroom (raised bench, witness box, counsel tables, pews), and Stair Hall connecting Richmond Terr (0.56m) <-> Rotunda (0.00m) <-> Stuyvesant Pl upper landing (3.50m). Floors 2-3 attic tracked as shell.
- **Sidewalk-to-Lobby Grade Transition**: Richmond Terr sidewalk (DEM 13.8m / -2.54m local) climbs 2-flight steps + intermediate terrace to portico (16.90m / +0.56m local), steps cleanly inside to Rotunda (0.000m). Courtyard entrance (+Y=-3.84m, DEM 16.6m / +0.26m) & Stuyvesant upper stair (+3.50m) also verified.

## 17-Check Breakdown
| Check | Pass | Detail |
|---|---|---|
| `01_duplicate_building_placements` | **PASS** | Zero duplicate GUIDs or duplicate HD placements |
| `02_overlapping_buildings` | **PASS** | Zero neighbor building overlaps (>1 m^2) |
| `03_floating_buildings` | **PASS** | Foundation extends to Z=12.16m (below min downhill corner 13.40m by 1.25m) |
| `04_buried_buildings` | **FAIL** | Ground floor datum Z=16.34m vs max corner 20.43m; roof Z=37.84m |
| `05_road_intersections` | **PASS** | Max roadbed intersection = 0.000 m^2 (<= 0.5 m^2 tolerance) |
| `06_blocked_sidewalks` | **FAIL** | Max sidewalk intersection = 15.019 m^2 (<= 0.5 m^2 tolerance) |
| `07_misaligned_entrances` | **PASS** | Walk-through raycast (5.5m at Z+1.15m) through exterior doorway & Portal 0: 0 blocking hits |
| `08_missing_collision` | **PASS** | YBNs=2, rage_ok=True, ext_col_in_ymap=True, lobby_floor_hit=True |
| `09_incorrect_rotations` | **PASS** | All entity quaternions match GIS orientation (<0.5 deg) |
| `10_incorrect_scale` | **PASS** | All custom building/MLO scales verified 1.000:1.000 (metric) |
| `11_missing_textures` | **PASS** | All shader samplers verified against local YTD (36 textures) |
| `12_duplicate_or_unprefixed_assets` | **PASS** | 5 unique archetypes, all matching allowed prefixes ('atsg_',) |
| `13_broken_lod_relationships` | **PASS** | LOD hierarchy (SLOD1 -> LOD -> HD) distances & parent indices valid |
| `14_missing_resource_dependencies` | **PASS** | fxmanifest.lua registers all YTYPs and _manifest.ymf exists |
| `15_invalid_room_or_portal_refs` | **PASS** | Verified 1 MLO archetype(s): all rooms hardened with shell 0, all portals valid |
| `16_invalid_streaming_extents` | **PASS** | All YMAP streaming extents cleanly enclose entity extents |
| `17_worktree_boundary_crossing` | **PASS** | Geometry stays strictly inside 'atlas-stgeorge' ownership polygon |

## Sidewalk-to-Lobby Grade & Walkability Raycasts
| Check Name | Type | Pass | Details |
|---|---|---|---|
| `richmond_terr_portico_entry` | `doorway` | **PASS** | `{'ext_hits': 0, 'int_hits': 0}` |
| `richmond_terr_sidewalk_foot` | `floor_z` | **PASS** | `{'got_z': -2.428, 'expected_z': -2.42}` |
| `richmond_terr_portico_deck` | `floor_z` | **PASS** | `{'got_z': 0.56, 'expected_z': 0.56}` |
| `courtyard_grade_entry` | `doorway` | **PASS** | `{'ext_hits': 0, 'int_hits': 0}` |
| `rotunda_floor_z0` | `floor_z` | **PASS** | `{'got_z': -0.0, 'expected_z': 0.0}` |
| `courtroom_floor_z0` | `floor_z` | **PASS** | `{'got_z': -0.0, 'expected_z': 0.0}` |
| `upper_stair_landing_z350` | `floor_z` | **PASS** | `{'got_z': 3.5, 'expected_z': 3.5}` |

## Generated Visual Evidence
- Facade Comparison: `facade_comp_5000064_18_richmond_courthouse.png`
- Footprint & MLO Overlay: `overlay_5000064_18_richmond_courthouse.png`
- RAGE Exterior 6-View Grid: `render_5000064_ext_grid.png`
- RAGE Interior 6-View Grid: `render_5000064_int_grid.png`
