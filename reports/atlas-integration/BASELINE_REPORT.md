# Project Atlas (`atlas-integration`) — Baseline Resource & Map Inventory

- **Generated UTC:** `2026-12-13T19:22:05Z`
- **Foundation Base:** `atlas-foundation-v1.0` (`d8a28250f5b88a40953dd2c7f7f1841cee819b65`, Snapshot `ATLAS-SNAPSHOT-2026-12-13-V1`)

## 1. Original Baseline Stacks (Preserved Untouched)
- **Fifth Boro Gameplay Stack (`server-data/server.cfg.sanitized`):** `32` top-level ensure entries, `23` `srp_*` custom gameplay modules (`100` live VPS active resources).
- **Project Atlas V3.2 Base Map (`25_clean_full_island_190.cfg`):** `13` resources, **`11,634`** `.ymap` files on disk (`366` free `MapDataStore` slots before `12,000` cap), `27,209` / `65,535` `pgRawStreamer` non-YTD files, `26` `.ytd` files, **`2508.54 MB`** total stream payload (max single file `9.421 MB`: `si_clean_north_shore/col_si_v3_t014_016_q11_gnd.ybn`).
- **V3.2 Polymorph Landmarks (`26_clean_full_island_with_landmarks.cfg`):** `si_mlo_st_george_terminal, si_ferry_gangways, si_ollis_ferry, si_mlo_staten_island_mall` (`+9` YMAPs).
- **Phase 0 Pilot (`atlas_pilot_stapleton`):** Disabled by default (`0` active placements in staging baseline; `0.811 MB` total).

## 2. V3.2 Map Resource Breakdown
| Resource | YMAP | YTYP | YBN | YDR | YTD | Non-YTD Files | Stream (MB) | Max File (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `si_world_clear` | 11084 | 0 | 13407 | 0 | 0 | 24541 | 8.74 | 0.001 |
| `si_dev_spawn` | 0 | 0 | 0 | 0 | 0 | 0 | 0.00 | 0.000 |
| `si_clean_vanilla_refs` | 0 | 1 | 0 | 0 | 0 | 1 | 0.01 | 0.010 |
| `si_clean_slod_horizon` | 2 | 1 | 0 | 6 | 1 | 10 | 5.58 | 1.099 |
| `si_clean_north_shore` | 125 | 1 | 172 | 172 | 1 | 471 | 752.11 | 9.421 |
| `si_clean_east_shore` | 74 | 1 | 104 | 104 | 1 | 284 | 384.03 | 9.095 |
| `si_clean_mid_island` | 74 | 1 | 100 | 100 | 1 | 276 | 346.90 | 6.241 |
| `si_clean_west_shore` | 106 | 1 | 156 | 156 | 1 | 420 | 300.83 | 5.135 |
| `si_clean_south_shore_east` | 64 | 1 | 88 | 88 | 1 | 242 | 281.55 | 6.314 |
| `si_clean_south_shore_west` | 105 | 1 | 140 | 140 | 1 | 387 | 427.15 | 8.123 |
| `si_clean_water` | 0 | 0 | 0 | 0 | 0 | 0 | 0.00 | 0.000 |
| `si_clean_minimap` | 0 | 0 | 0 | 0 | 13 | 0 | 0.83 | 0.093 |
| `si_navigation` | 0 | 0 | 0 | 0 | 6 | 577 | 0.82 | 0.080 |

## 3. Existing V3.2 Proxy Coverage Across Commissioned Targets
- **V3.2 proxy present nearby:** `41 / 71` GeoPackage rows (`41` unique BINs) — MUST be masked in staging when replaced by Project Atlas worktrees.
- **Missing from V3.2 raw tile cache:** `30 / 71` GeoPackage rows (`29` unique BINs, including Stapleton Pilot `BIN 5108861`).

## 4. Locked 7-Stop Integration Benchmark Route
| Stop | Location | Worktree | FiveM `(X, Y, Z)` | Focus Checks |
|---|---|---|---|---|
| `stop_01_st_george_ferry_plaza` | St. George Ferry Plaza & Approach | `atlas-stgeorge` | `(6852.00, 7825.00, 3.30)` | cold_start, ferry_skyline, day_night, shore_seam |
| `stop_02_st_george_civic_core` | Borough Hall & St. George Courthouses (10/18/100 Richmond Terr, 26 Central, 130 Stuyvesant) | `atlas-stgeorge` | `(6550.00, 7632.00, 19.50)` | rapid_approach, collision, mlo_transitions, night_lighting |
| `stop_03_curtis_high_school` | Curtis High School Campus (105 Hamilton Ave) | `atlas-curtis` | `(6045.00, 7990.00, 41.00)` | slope_grounding, campus_wings, seam_curtis_stgeorge |
| `stop_04_richmond_cassidy` | Richmond Terrace & Cassidy-Lafayette Houses | `atlas-richmond` | `(5620.00, 7920.00, 12.50)` | shared_bin_dedup, seam_curtis_richmond, lod_transitions |
| `stop_05_stapleton_houses` | Stapleton Houses (BIN 5108861 Corridor) | `atlas-stapleton` | `(6076.17, 5409.51, 11.20)` | pilot_exclusion, mlo_portal_0, stair_wedge, instance_isolation |
| `stop_06_todt_hill_houses` | Todt Hill Houses (Steep Hillside Parcel) | `atlas-todthill` | `(2880.00, 3780.00, 79.00)` | stepped_plinth, level_floors, collision |
| `stop_07_berry_south_beach` | Berry Houses, 70 New Lane & South Beach | `atlas-southbeach` | `(6320.00, 2400.00, 10.50)` | coastal_water, long_distance_slod, warm_run_end |
