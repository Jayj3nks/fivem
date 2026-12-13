# Asset Record — SG-03A | BIN `5151735` | `26 CENTRAL AVENUE (PLUTO 22 CENTRAL AVE)`

- **Official Name**: Richmond County Supreme Courthouse (Contemporary 2015 Courthouse) (2015 (Ennead Architects))
- **BBL**: `5000060021` | **Canonical Frame Anchor FiveM**: `[6463.732, 7450.387, 28.116]` | **Yaw CCW**: `-79.838°`
- **Reversible V3.2 Placeholder Record**: `si_v3_t015_016_bldgs.ymap` | index `0` | archetype `si_v3_ref_bh1_07_bank` | GUID `3591216095`
- **Validator Gate (`atlas_foundation.validator`)**: **`16/17 PASSED` (`all_passed=False`)**
- **Runtime Playtest**: Pending (single-PC hardware rule prevents concurrent live FiveM client).

## Geometry, Collision & LOD Budgets
- Exterior HD (`atsg_26_central_ext_hd.ydr`): `1444` tris | bbox `[-45.62863540649414, -30.5, -3.7300000190734863]` .. `[40.54993438720703, 34.433406829833984, 44.0]`
- Exterior LOD1 (`_ext_lod1.ydr`): `180` tris (`dist=650 m`) | LOD2 (`_ext_lod2.ydr`): `152` tris (`dist=1800 m`)
- Exterior Collision (`_ext_col.ybn`): `282` tris (`BVH`, doorway portal carved cleanly)
- MLO Interior (`_int_shell.ydr`): `1730` tris | MLO Collision (`_mlo_col.ybn`): `666` tris (`RoomID=0` pruned, entity `0` attached to all rooms)

## Floor-by-Floor Playable Tracking
| Floor | Label | Tracking Status |
|---|---|---|
| Floor 1 | Memorial Green Plaza Entry, Grand Atrium & Jury/Screening Hall | `playable` |
| Floor 2 | Curved Bronze Mezzanine & Lower Atrium Gallery | `partial` |
| Floor 3 | Floors 3-6 Judicial Chambers & Stepped Copper Courtroom Towers | `shell` |

## MLO Rooms & Portals
- **Check 07 Doorway**: `{'center_x': 0.0, 'y_face': -26.36, 'width_m': 3.4, 'height_m': 4.0, 'portal_index': 0}`
| Room Idx | Name | Local Bounds `(X, Y, Z)` |
|---|---|---|
| 1 | `rm_central_lobby` | X=`[-22.00, 28.00]`, Y=`[-26.36, 6.00]`, Z=`[0.00, 5.20]` |
| 2 | `rm_east_atrium` | X=`[-22.00, 28.00]`, Y=`[6.00, 26.50]`, Z=`[0.00, 5.20]` |
| 3 | `rm_supreme_courtroom` | X=`[-41.50, -22.00]`, Y=`[-18.00, 10.00]`, Z=`[0.00, 5.20]` |
| 4 | `rm_jury_stair_hall` | X=`[28.00, 38.00]`, Y=`[-23.00, 6.00]`, Z=`[0.00, 5.20]` |

## Provenance Separation (`verified_measured` vs `inferred` vs `fictionalized_playable`)
- **Verified Measured**: EPSG:32118 polygon (85.48m x 58.65m), DEM [25.631, 32.150m], 17 NYC 3D LoD2 roof tiers up to 64.541m (+36.42m local), curved 2-story East/NE bronze/copper podium (8.36m), 4-story glass atrium (25.13m), split precast elevator/flagpole tower (32.35m), 4 stepped courtroom towers.
- **Inferred Architectural**: Aluminum glass curtain wall mullions, Memorial Green terraced step pitch (~15 deg), concrete sawtooth pier depth, flagpole spire height (+44m).
- **Fictionalized Playable Interior**: Floor 1 playable Central/East Glass Atrium, Security Screening Counters, Ceremonial Supreme Courtroom (wood bench, jury/witness/pews), Jury Assembly Hall & Bronze Mezzanine staircase. Floor 2 partial, Floors 3-6 shell.
- **Sidewalk-to-Lobby Grade Transition**: Central Ave West apron (-Y=-26.36m, DEM 27.6m) enters at grade (Z=0.00m); NE Memorial Green sloped berm & diagonal promenade stairs connect East Stuyvesant Pl (-1.85m) cleanly to Atrium Plaza (0.00m).

## 17-Check Breakdown
| Check | Pass | Detail |
|---|---|---|
| `01_duplicate_building_placements` | **PASS** | Zero duplicate GUIDs or duplicate HD placements |
| `02_overlapping_buildings` | **PASS** | Zero neighbor building overlaps (>1 m^2) |
| `03_floating_buildings` | **PASS** | Foundation extends to Z=24.39m (below min downhill corner 25.63m by 1.25m) |
| `04_buried_buildings` | **FAIL** | Ground floor datum Z=28.12m vs max corner 32.15m; roof Z=65.30m |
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
| `central_ave_west_entry` | `doorway` | **PASS** | `{'ext_hits': 0, 'int_hits': 0}` |
| `memorial_green_east_steps_foot` | `floor_z` | **PASS** | `{'got_z': -1.784, 'expected_z': -1.8}` |
| `central_lobby_floor_z0` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |
| `supreme_courtroom_floor_z0` | `floor_z` | **PASS** | `{'got_z': 0.0, 'expected_z': 0.0}` |

## Generated Visual Evidence
- Facade Comparison: `facade_comp_5151735_26_central_courthouse.png`
- Footprint & MLO Overlay: `overlay_5151735_26_central_courthouse.png`
- RAGE Exterior 6-View Grid: `render_5151735_ext_grid.png`
- RAGE Interior 6-View Grid: `render_5151735_int_grid.png`
