# Project Atlas (`atlas-integration`) — Original Resource List & Baseline Inventory

**Generated UTC:** `2026-12-13T17:24:20Z`
**Foundation SHA / Snapshot:** `d8a28250f5b88a40953dd2c7f7f1841cee819b65` / `ATLAS-SNAPSHOT-2026-12-13-V1`

## 1. Production Gameplay Baseline (Preserved Untouched)
- **Target:** Live OVH VPS (`40.160.39.174:30120`) & `C:\Users\Shadow\Desktop\fivem` (`main`)
- **Sanitized Config Ensure Groups:** `32` entries (`mapmanager, chat, spawnmanager, baseevents, ox_lib, qbx_core, ox_target, [ox], [qbx], [standalone] ...`)
- **Pinned P0 / P1 Manifests:** `51` P0 + `28` P1 locked upstream resources
- **Custom `srp_*` Modules in Worktree:** `23` modules (`srp_activities, srp_city_pulse, srp_civic_rep, srp_commerce, srp_config, srp_crew, srp_dispatch_lite, srp_doj, srp_exploration, srp_families, srp_fitness, srp_groups, srp_leisure, srp_motorsports, srp_onboarding, srp_rentals, srp_reports, srp_security, srp_skills, srp_sports, srp_telemetry, srp_underworld, srp_venues`)

## 2. Staten Island V3.2 Map Baseline (`staten-island-fivem` — Read-Only Mount Source)
| Profile | Resources | Files | Stream Size (MB) | YMAPs (`MapDataStore`) | Free of `12,000` | `.ybn` | `.ytyp` | `.ydr` | `.ytd` | Max File (MB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `25_clean_full_island_190.cfg` | 13 | 27,257 | 2510.02 | 11,634 | 366 | 14,167 | 8 | 766 | 26 | 9.421 |
| `26_clean_full_island_with_landmarks.cfg` | 17 | 27,293 | 2519.94 | 11,643 | 357 | 14,173 | 12 | 773 | 26 | 9.421 |

### Per-Resource Breakdown (`26_clean_full_island_with_landmarks.cfg`)
| Resource | Category | Files | Size (MB) | YMAP | YBN | YTYP | YDR | YTD | Max File (MB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `si_world_clear` | `[world]` | 24,545 | 8.77 | 11,084 | 13,407 | 0 | 0 | 0 | 0.025 |
| `si_dev_spawn` | `[core]` | 3 | 0.02 | 0 | 0 | 0 | 0 | 0 | 0.019 |
| `si_clean_vanilla_refs` | `[clean]` | 2 | 0.01 | 0 | 0 | 1 | 0 | 0 | 0.010 |
| `si_clean_slod_horizon` | `[clean]` | 12 | 5.58 | 2 | 0 | 1 | 6 | 1 | 1.099 |
| `si_clean_north_shore` | `[clean]` | 473 | 752.11 | 125 | 172 | 1 | 172 | 1 | 9.421 |
| `si_clean_east_shore` | `[clean]` | 286 | 384.03 | 74 | 104 | 1 | 104 | 1 | 9.095 |
| `si_clean_mid_island` | `[clean]` | 278 | 346.91 | 74 | 100 | 1 | 100 | 1 | 6.241 |
| `si_clean_west_shore` | `[clean]` | 422 | 300.83 | 106 | 156 | 1 | 156 | 1 | 5.135 |
| `si_clean_south_shore_east` | `[clean]` | 244 | 281.55 | 64 | 88 | 1 | 88 | 1 | 6.314 |
| `si_clean_south_shore_west` | `[clean]` | 389 | 427.15 | 105 | 140 | 1 | 140 | 1 | 8.123 |
| `si_clean_water` | `[clean]` | 2 | 0.14 | 0 | 0 | 0 | 0 | 0 | 0.135 |
| `si_clean_minimap` | `[clean]` | 14 | 0.83 | 0 | 0 | 0 | 0 | 13 | 0.093 |
| `si_navigation` | `[world]` | 587 | 2.12 | 0 | 0 | 0 | 0 | 6 | 0.933 |
| `si_mlo_st_george_terminal` | `[world]` | 11 | 2.81 | 3 | 2 | 1 | 2 | 0 | 1.574 |
| `si_ferry_gangways` | `[world]` | 6 | 2.22 | 1 | 1 | 1 | 1 | 0 | 2.217 |
| `si_ollis_ferry` | `[world]` | 8 | 2.59 | 2 | 1 | 1 | 2 | 0 | 2.457 |
| `si_mlo_staten_island_mall` | `[world]` | 11 | 2.30 | 3 | 2 | 1 | 2 | 0 | 1.005 |

## 3. Commissioned Target Coverage in Existing V3.2 Map (`si_clean_*/*_bldgs.ymap`)
- **Checked Footprints:** `71`
- **V3.2 Proxy Entity Present Within 4 m:** `41`
- **Absent in V3.2 (`0` proxy entities within 4 m):** `30`

## 4. Empirical FiveM Client Baseline Logs (Measured on Shadow PC RTX A4500)
| Log File | Profile | Windows | Avg/Med FPS | 1% Low FPS (`p01`) | Frame Time Med / p95 / p99 (ms) | Worst Spike Max (ms) | `col=1` | `LoadObjectsNow` Warnings |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `CitizenFX_log_2026-12-13T160626.log` | `25_clean_full_island_190` | 162 | 206.75 / 193.25 | 128.49 | 5.18 / 7.19 / 7.78 | 66.7 | 162/162 | [10859, 5531] |
| `CitizenFX_log_2026-12-13T142622.log` | `25_clean_full_island_190` | 517 | 127.77 / 116.2 | 90.15 | 8.61 / 10.45 / 11.09 | 66.7 | 517/517 | [11125, 5156] |
