# Asset Record — SG-02 | BIN `5000090` | `100 RICHMOND TERRACE`

- **Official Name**: Staten Island Family Court (former Magistrates' / Children's Court) (1931-1932 (Sibley & Fetherston; alts. 1981, 1996, post-2001 annex))
- **BBL**: `5000090022` | **Canonical Frame Anchor FiveM**: `[6419.014, 7925.331, 14.163]` | **Yaw CCW**: `30.039°`
- **Reversible V3.2 Placeholder Record**: `si_v3_t015_017_bldgs.ymap` | index `41` | archetype `si_v3_ref_ch1_02_house_001` | GUID `536108141`
- **Validator Gate (`atlas_foundation.validator`)**: **`17/17 PASSED` (`all_passed=True`)**
- **Runtime Playtest**: Pending (single-PC hardware rule prevents concurrent live FiveM client).

## Geometry, Collision & LOD Budgets
- Exterior HD (`atsg_100_richmond_ext_hd.ydr`): `1552` tris | bbox `[-14.1899995803833, -14.199999809265137, -3.1700000762939453]` .. `[14.800000190734863, 12.670000076293945, 14.850000381469727]`
- Exterior LOD1 (`_ext_lod1.ydr`): `94` tris (`dist=650 m`) | LOD2 (`_ext_lod2.ydr`): `94` tris (`dist=1800 m`)
- Exterior Collision (`_ext_col.ybn`): `210` tris (`BVH`, doorway portal carved cleanly)
- MLO Interior (`_int_shell.ydr`): `1342` tris | MLO Collision (`_mlo_col.ybn`): `594` tris (`RoomID=0` pruned, entity `0` attached to all rooms)

## Floor-by-Floor Playable Tracking
| Floor | Label | Tracking Status |
|---|---|---|
| Floor 1 | Richmond Terr Annex, Main Lobby & Hearing Room 1 | `playable` |
| Floor 2 | Upper Family Court Chambers & Terra-Cotta Attic | `shell` |

## MLO Rooms & Portals
- **Check 07 Doorway**: `{'center_x': -3.8, 'y_face': -12.68, 'width_m': 2.8, 'height_m': 3.4, 'portal_index': 0}`
| Room Idx | Name | Local Bounds `(X, Y, Z)` |
|---|---|---|
| 1 | `rm_family_lobby` | X=`[-6.80, 5.84]`, Y=`[-12.68, 5.00]`, Z=`[0.00, 4.00]` |
| 2 | `rm_intake_counter` | X=`[-6.80, 5.84]`, Y=`[5.00, 11.20]`, Z=`[0.00, 4.00]` |
| 3 | `rm_hearing_room` | X=`[-13.40, -6.80]`, Y=`[-8.20, 8.20]`, Z=`[0.00, 4.00]` |
| 4 | `rm_stair_annex` | X=`[5.84, 12.60]`, Y=`[-11.40, -4.80]`, Z=`[0.00, 2.75]` |

## Provenance Separation (`verified_measured` vs `inferred` vs `fictionalized_playable`)
- **Verified Measured**: EPSG:32118 cruciform+annex polygon (27.80m x 25.25m), DEM [12.245, 14.458m] (7.96%), LoD2 historic roof 26.469m (+12.31m local) + 1-story annex roof 17.069m (+2.91m local), 4 Ionic columns + triangular pediment facing Richmond Terrace (+X), 2 courtyard lightwells.
- **Inferred Architectural**: 1981 dark anodized sash mullions, 1996 10-step granite stairs & NW ADA ramp slope, 0.35m annex cornice banding; temporary 2024 pipe sidewalk shed omitted.
- **Fictionalized Playable Interior**: Floor 1 playable Family Court Entry Rotunda, Petition/Probation Intake Counters, Family Hearing Room (magistrate bench, tables, gallery benches), and Annex Stair Corridor. Floor 2 chambers tracked as shell.
- **Sidewalk-to-Lobby Grade Transition**: Richmond Terr sidewalk (DEM/V3.2 YBN 12.7-13.0m / -1.45m local) ascends central 10-step granite stair onto +X entry terrace & straight through Ionic doorway to Lobby (Z=0.000m).

## 17-Check Breakdown
| Check | Pass | Detail |
|---|---|---|
| `01_duplicate_building_placements` | **PASS** | Zero duplicate GUIDs or duplicate HD placements |
| `02_overlapping_buildings` | **PASS** | Zero neighbor building overlaps (>1 m^2) |
| `03_floating_buildings` | **PASS** | Foundation extends to Z=10.99m (below min downhill corner 12.24m by 1.25m) |
| `04_buried_buildings` | **PASS** | Ground floor datum Z=14.16m vs max corner 14.46m; roof Z=26.31m |
| `05_road_intersections` | **PASS** | Max roadbed intersection = 0.000 m^2 (<= 0.5 m^2 tolerance) |
| `06_blocked_sidewalks` | **PASS** | Max sidewalk intersection = 0.000 m^2 (<= 0.5 m^2 tolerance) |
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
| `richmond_terr_sidewalk_foot` | `floor_z` | **PASS** | `{'got_z': -1.42, 'expected_z': -1.42}` |
| `richmond_terr_entry_terrace` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |
| `family_lobby_floor_z0` | `floor_z` | **PASS** | `{'got_z': -0.0, 'expected_z': 0.0}` |
| `hearing_room_floor_z0` | `floor_z` | **PASS** | `{'got_z': -0.0, 'expected_z': 0.0}` |

## Generated Visual Evidence
- Facade Comparison: `facade_comp_5000090_100_richmond_family_court.png`
- Footprint & MLO Overlay: `overlay_5000090_100_richmond_family_court.png`
- RAGE Exterior 6-View Grid: `render_5000090_ext_grid.png`
- RAGE Interior 6-View Grid: `render_5000090_int_grid.png`
