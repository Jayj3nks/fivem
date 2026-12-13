# Asset Record — SG-05 | BIN `5000063` | `10 RICHMOND TERRACE`

- **Official Name**: Staten Island Borough Hall (Richmond County Borough Hall) (1904-1906 (Carrere & Hastings))
- **BBL**: `5000070001` | **Canonical Frame Anchor FiveM**: `[6567.332, 7632.654, 19.033]` | **Yaw CCW**: `-59.079°`
- **Reversible V3.2 Placeholder Record**: `si_v3_t015_017_bldgs.ymap` | index `4` | archetype `si_v3_ref_bh1_35_library_main` | GUID `1077796122`
- **Validator Gate (`atlas_foundation.validator`)**: **`15/17 PASSED` (`all_passed=False`)**
- **Runtime Playtest**: Pending (single-PC hardware rule prevents concurrent live FiveM client).

## Geometry, Collision & LOD Budgets
- Exterior HD (`atsg_10_borough_hall_ext_hd.ydr`): `3590` tris | bbox `[-30.3799991607666, -17.799999237060547, -4.03000020980835]` .. `[30.36023712158203, 23.200000762939453, 46.5]`
- Exterior LOD1 (`_ext_lod1.ydr`): `164` tris (`dist=650 m`) | LOD2 (`_ext_lod2.ydr`): `132` tris (`dist=1800 m`)
- Exterior Collision (`_ext_col.ybn`): `312` tris (`BVH`, doorway portal carved cleanly)
- MLO Interior (`_int_shell.ydr`): `1826` tris | MLO Collision (`_mlo_col.ybn`): `702` tris (`RoomID=0` pruned, entity `0` attached to all rooms)

## Floor-by-Floor Playable Tracking
| Floor | Label | Tracking Status |
|---|---|---|
| Floor 1 | Vaulted Grand Hall (WPA Mural & Borough Seal), Service Counter & Community Room | `playable` |
| Floor 2 | Piano Nobile Colonnade Gallery & Upper Board Landing | `partial` |
| Floor 3 | Slate Mansard Attic & Independent Clock Tower Belfry (54.16m) | `shell` |

## MLO Rooms & Portals
- **Check 07 Doorway**: `{'center_x': 0.57, 'y_face': -13.92, 'width_m': 3.4, 'height_m': 3.8, 'portal_index': 0}`
| Room Idx | Name | Local Bounds `(X, Y, Z)` |
|---|---|---|
| 1 | `rm_borough_great_hall` | X=`[-14.50, 14.50]`, Y=`[-13.92, 1.00]`, Z=`[0.00, 4.60]` |
| 2 | `rm_vaulted_stair_gallery` | X=`[-14.50, 14.50]`, Y=`[1.00, 7.90]`, Z=`[0.00, 4.60]` |
| 3 | `rm_citizen_service_north` | X=`[-28.00, -14.50]`, Y=`[-10.00, 15.80]`, Z=`[0.00, 4.60]` |
| 4 | `rm_borough_board_hall` | X=`[14.50, 28.00]`, Y=`[-10.00, 15.00]`, Z=`[0.00, 4.60]` |

## Provenance Separation (`verified_measured` vs `inferred` vs `fictionalized_playable`)
- **Verified Measured**: EPSG:32118 U-plan (59.75m x 31.66m), DEM [16.255, 20.910m] (7.79%), LoD2 slate mansard roof 43.727m (+24.69m local), brick chimney 46.277m (+27.24m), independent Beaux-Arts Clock Tower peak 54.155m (+35.12m) + copper cupola (+37.60m), 5-bay East limestone colonnade loggia.
- **Inferred Architectural**: Mansard slope angle (~64 deg), 5 East / 4 West patina-copper dormer spacing, illuminated clock dial diameter (3.3m), Great Hall vaults & 24.4 deg central marble stair pitch.
- **Fictionalized Playable Interior**: Floor 1 playable Great Hall (Borough Seal floor inlay, limestone colonnade piers), Vaulted Stair Gallery, Citizen Service Wing, and Borough Board Hearing Hall. Floor 2 partial, Mansard Attic & Clock Belfry tracked as shell.
- **Sidewalk-to-Lobby Grade Transition**: East Richmond Terr promenade (DEM 16.5-17.0m / -2.2m local) climbs 13 granite steps to Plaza (0.00m) & central arches; West Stuyvesant Pl Clock Tower doorway (DEM 19.2m) connects at Z=0.00m.

## 17-Check Breakdown
| Check | Pass | Detail |
|---|---|---|
| `01_duplicate_building_placements` | **PASS** | Zero duplicate GUIDs or duplicate HD placements |
| `02_overlapping_buildings` | **PASS** | Zero neighbor building overlaps (>1 m^2) |
| `03_floating_buildings` | **PASS** | Foundation extends to Z=15.00m (below min downhill corner 16.25m by 1.25m) |
| `04_buried_buildings` | **FAIL** | Ground floor datum Z=19.03m vs max corner 20.91m; roof Z=45.86m |
| `05_road_intersections` | **PASS** | Max roadbed intersection = 0.000 m^2 (<= 0.5 m^2 tolerance) |
| `06_blocked_sidewalks` | **FAIL** | Max sidewalk intersection = 24.499 m^2 (<= 0.5 m^2 tolerance) |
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
| `richmond_terr_plaza_entry` | `doorway` | **PASS** | `{'ext_hits': 0, 'int_hits': 0}` |
| `richmond_terr_steps_foot` | `floor_z` | **PASS** | `{'got_z': -2.069, 'expected_z': -2.1}` |
| `richmond_terr_plaza_deck` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |
| `great_hall_floor_z0` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |
| `board_hall_floor_z0` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |

## Generated Visual Evidence
- Facade Comparison: `facade_comp_5000063_10_richmond_borough_hall.png`
- Footprint & MLO Overlay: `overlay_5000063_10_richmond_borough_hall.png`
- RAGE Exterior 6-View Grid: `render_5000063_ext_grid.png`
- RAGE Interior 6-View Grid: `render_5000063_int_grid.png`
