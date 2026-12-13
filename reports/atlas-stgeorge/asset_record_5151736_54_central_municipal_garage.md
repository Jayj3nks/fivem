# Asset Record — SG-03B | BIN `5151736` | `54 CENTRAL AVENUE (PLUTO 22 CENTRAL AVE LOT)`

- **Official Name**: St. George Municipal & Courthouse Parking Garage (54 Central Ave) (2015 (Ennead / NYC DASNY Paired Project))
- **BBL**: `5000060021` | **Canonical Frame Anchor FiveM**: `[6485.138, 7364.176, 23.294]` | **Yaw CCW**: `-80.116°`
- **Reversible V3.2 Placeholder Record**: `si_v3_t015_016_bldgs.ymap` | index `1` | archetype `si_v3_ref_kt1_11_apt_02` | GUID `3906907075`
- **Validator Gate (`atlas_foundation.validator`)**: **`16/17 PASSED` (`all_passed=False`)**
- **Runtime Playtest**: Pending (single-PC hardware rule prevents concurrent live FiveM client).

## Geometry, Collision & LOD Budgets
- Exterior HD (`atsg_54_central_garage_ext_hd.ydr`): `408` tris | bbox `[-39.109771728515625, -28.25, -4.300000190734863]` .. `[39.880001068115234, 28.25, 20.06999969482422]`
- Exterior LOD1 (`_ext_lod1.ydr`): `46` tris (`dist=650 m`) | LOD2 (`_ext_lod2.ydr`): `46` tris (`dist=1800 m`)
- Exterior Collision (`_ext_col.ybn`): `128` tris (`BVH`, doorway portal carved cleanly)
- MLO Interior (`_int_shell.ydr`): `722` tris | MLO Collision (`_mlo_col.ybn`): `378` tris (`RoomID=0` pruned, entity `0` attached to all rooms)

## Floor-by-Floor Playable Tracking
| Floor | Label | Tracking Status |
|---|---|---|
| Floor 1 | Central Ave Drive-In Ground Bay & Public Pedestrian Vestibule | `playable` |
| Floor 2 | Decks 2-6 Open Precast Parking Levels + Stair Towers | `shell_exterior_decks` |

## MLO Rooms & Portals
- **Check 07 Doorway**: `{'center_x': 8.0, 'y_face': -27.97, 'width_m': 4.2, 'height_m': 3.4, 'portal_index': 0}`
| Room Idx | Name | Local Bounds `(X, Y, Z)` |
|---|---|---|
| 1 | `rm_garage_entry_bay` | X=`[-18.00, 24.00]`, Y=`[-27.97, 26.50]`, Z=`[0.00, 3.60]` |
| 2 | `rm_attendant_lobby` | X=`[-32.00, -18.00]`, Y=`[-12.00, 12.00]`, Z=`[0.00, 3.60]` |

## Provenance Separation (`verified_measured` vs `inferred` vs `fictionalized_playable`)
- **Verified Measured**: EPSG:32118 77.92m x 55.95m rectangular lot (`9.44m` south of `26 Central` Courthouse), DEM [20.243, 25.80m], LoD2 open deck 35.51-38.71m (+15.41m local) + 3 vertical stair/elevator towers up to 43.369m (+20.07m local).
- **Inferred Architectural**: Precast spandrel spacing (3.0m floor-to-floor, 7.5m pier rhythm) & roof deck parking stall striping observed from 2024 NYS ITS Ortho.
- **Fictionalized Playable Interior**: Floor 1 playable Drive-In Concrete Garage Entry Bay & Glass Attendant/Stair Vestibule. Upper decks 2-6 modeled exterior-walkable/shell.
- **Sidewalk-to-Lobby Grade Transition**: Central Ave West entry (`DEM ~25.5m`) & East Hyatt exit (`23.8m`) connect smoothly to Garage Entry Bay (`Z=0.00m`).

## 17-Check Breakdown
| Check | Pass | Detail |
|---|---|---|
| `01_duplicate_building_placements` | **PASS** | Zero duplicate GUIDs or duplicate HD placements |
| `02_overlapping_buildings` | **PASS** | Zero neighbor building overlaps (>1 m^2) |
| `03_floating_buildings` | **PASS** | Foundation extends to Z=18.99m (below min downhill corner 20.24m by 1.25m) |
| `04_buried_buildings` | **FAIL** | Ground floor datum Z=23.29m vs max corner 25.80m; roof Z=41.25m |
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
| `central_ave_garage_entry` | `doorway` | **PASS** | `{'ext_hits': 0, 'int_hits': 0}` |
| `garage_bay_floor_z0` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |

## Generated Visual Evidence
- Facade Comparison: `facade_comp_5151736_54_central_municipal_garage.png`
- Footprint & MLO Overlay: `overlay_5151736_54_central_municipal_garage.png`
- RAGE Exterior 6-View Grid: `render_5151736_ext_grid.png`
- RAGE Interior 6-View Grid: `render_5151736_int_grid.png`
