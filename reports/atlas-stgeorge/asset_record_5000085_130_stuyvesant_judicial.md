# Asset Record — SG-04 | BIN `5000085` | `130 STUYVESANT PLACE`

- **Official Name**: Mark A. Costantino Judicial Center / NYC Agencies Building (1968 (modernized glass/brick facade + 2025 DDC mechanical upgrade))
- **BBL**: `5000080070` | **Canonical Frame Anchor FiveM**: `[6474.173, 7684.553, 24.569]` | **Yaw CCW**: `-59.595°`
- **Reversible V3.2 Placeholder Record**: `si_v3_t015_017_bldgs.ymap` | index `3` | archetype `si_v3_ref_bh1_07_bank` | GUID `372103357`
- **Validator Gate (`atlas_foundation.validator`)**: **`15/17 PASSED` (`all_passed=False`)**
- **Runtime Playtest**: Pending (single-PC hardware rule prevents concurrent live FiveM client).

## Geometry, Collision & LOD Budgets
- Exterior HD (`atsg_130_stuyvesant_ext_hd.ydr`): `1116` tris | bbox `[-34.53981018066406, -15.470000267028809, -5.96999979019165]` .. `[40.66999816894531, 17.0, 41.939998626708984]`
- Exterior LOD1 (`_ext_lod1.ydr`): `134` tris (`dist=650 m`) | LOD2 (`_ext_lod2.ydr`): `116` tris (`dist=1800 m`)
- Exterior Collision (`_ext_col.ybn`): `170` tris (`BVH`, doorway portal carved cleanly)
- MLO Interior (`_int_shell.ydr`): `1230` tris | MLO Collision (`_mlo_col.ybn`): `582` tris (`RoomID=0` pruned, entity `0` attached to all rooms)

## Floor-by-Floor Playable Tracking
| Floor | Label | Tracking Status |
|---|---|---|
| Floor 1 | Stuyvesant Place Glass Lobby, Public Service Counters & Hearing Room | `playable` |
| Floor 2 | Floors 2-9 Agency/DA/Clerk Offices & Rooftop Bulkhead/Flue | `shell` |

## MLO Rooms & Portals
- **Check 07 Doorway**: `{'center_x': 20.0, 'y_face': -10.94, 'width_m': 3.2, 'height_m': 3.4, 'portal_index': 0}`
| Room Idx | Name | Local Bounds `(X, Y, Z)` |
|---|---|---|
| 1 | `rm_agency_lobby` | X=`[4.00, 36.00]`, Y=`[-10.94, 6.50]`, Z=`[0.00, 4.10]` |
| 2 | `rm_clerk_counters` | X=`[-10.00, 4.00]`, Y=`[-10.50, 6.50]`, Z=`[0.00, 4.10]` |
| 3 | `rm_records_hearing` | X=`[-18.00, -10.00]`, Y=`[-10.50, 6.50]`, Z=`[0.00, 4.10]` |
| 4 | `rm_stuyvesant_entry_stair` | X=`[-32.00, -18.00]`, Y=`[-10.50, 12.80]`, Z=`[-4.20, 4.10]` |

## Provenance Separation (`verified_measured` vs `inferred` vs `fictionalized_playable`)
- **Verified Measured**: EPSG:32118 stepped rectangle (75.03m x 28.78m, 0.00m abutment to BIN 5000084 on NNW), DEM [19.851, 28.308m] (11.27%), 5 LoD2 tiers: Stuyvesant wing 29.457m (+4.89m local), SW shoulder 32.18m (+7.61m), 9-story tower 53.98m (+29.41m), DDC mechanical bulkhead 64.711m (+40.14m) with external stainless flue.
- **Inferred Architectural**: Louver spandrel band rhythm, 8-story West/South ribbon window spacing (7.5m bays), 21.8 deg internal concourse stair linking -4.20m Stuyvesant entry up to 0.00m main level.
- **Fictionalized Playable Interior**: Floor 1 playable Agency Lobby, County Clerk Service Counters, Public Records/Hearing Room, and Stuyvesant Pl Grade Stair Hall. Floors 2-9 agency suites tracked as shell.
- **Sidewalk-to-Lobby Grade Transition**: Stuyvesant Pl sidewalk (DEM 19.85m / -4.7m local) steps up 4 granite treads (-4.20m) into Glass Entry Hall -> 21.8 deg concourse stair -> Main Lobby (0.000m) -> Rear West Lot exit.

## 17-Check Breakdown
| Check | Pass | Detail |
|---|---|---|
| `01_duplicate_building_placements` | **PASS** | Zero duplicate GUIDs or duplicate HD placements |
| `02_overlapping_buildings` | **PASS** | Zero neighbor building overlaps (>1 m^2) |
| `03_floating_buildings` | **PASS** | Foundation extends to Z=18.60m (below min downhill corner 19.85m by 1.25m) |
| `04_buried_buildings` | **FAIL** | Ground floor datum Z=24.57m vs max corner 28.31m; roof Z=57.49m |
| `05_road_intersections` | **PASS** | Max roadbed intersection = 0.000 m^2 (<= 0.5 m^2 tolerance) |
| `06_blocked_sidewalks` | **FAIL** | Max sidewalk intersection = 7.798 m^2 (<= 0.5 m^2 tolerance) |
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
| `stuyvesant_pl_lower_entry` | `doorway` | **PASS** | `{'ext_hits': 0, 'int_hits': 0}` |
| `stuyvesant_sidewalk_foot` | `floor_z` | **PASS** | `{'got_z': -4.689, 'expected_z': -4.7}` |
| `stuyvesant_vestibule_z420` | `floor_z` | **PASS** | `{'got_z': -4.2, 'expected_z': -4.2}` |
| `agency_lobby_floor_z0` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |

## Generated Visual Evidence
- Facade Comparison: `facade_comp_5000085_130_stuyvesant_judicial.png`
- Footprint & MLO Overlay: `overlay_5000085_130_stuyvesant_judicial.png`
- RAGE Exterior 6-View Grid: `render_5000085_ext_grid.png`
- RAGE Interior 6-View Grid: `render_5000085_int_grid.png`
