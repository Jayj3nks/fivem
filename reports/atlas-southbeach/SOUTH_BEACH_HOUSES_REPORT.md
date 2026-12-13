# South Beach Houses (`atlas_southbeach_houses`) — Production & Verification Report

- **Worktree**: `atlas-southbeach` (`atsb_` prefix)
- **Development**: South Beach Houses (`BBL 5032430100`, 8 residential BINs)
- **Verification**: NYCHA Staten Island dataset + completed `1950-03-20` (Architect: Henry V. Murphy); NYS ITS 2024 6-inch aerial orthoimagery; 2026 NYC OTI building footprints (`COMMISSIONED_GPKG`); 2014 NYC 3D Surveyed LoD2 (`tile_015_011`, `tile_015_012`); `07 South Beach Houses/01.jpg` + `south-beach.pdf`.
- **Resource Path**: `resources/[atlas]/atlas_southbeach_houses/`
- **Consolidated Budgets**: `1` `.ytd` (`atsb_sb_shared.ytd`), `1` `.ytyp` (`atsb_sb_houses.ytyp`), `2` `.ymap`s (`atsb_sb_houses_ext.ymap`, `atsb_sb_houses_milo_.ymap`).
- **Status**: **`OFFLINE_CHECKED`** (`17/17` validator checks passed; `PENDING_RUNTIME_PLAYTEST` under single-PC rule — FiveM client not launched).

## Architectural & Provenance Fidelity

| Property Class | Verified Measured Values | Inferred Architectural Values | Fictionalized Playable MLO Values |
|---|---|---|---|
| **Site Massing & Elevations** | Exact 2026 OTI XY footprints (`0.000 m²` street encroachment), shifted 2014 NYC LoD2 multi-tier roof heights (including `5116731` 1-story Y-canopy wing @ `2.963 m`, `5109511` 1-story annex @ `3.437 m`, `5109514` annex @ `1.000 m`, plus rooftop bulkheads), V3.2 ground elevations (`6.713–12.696 m`), orientation `yaw_ccw_deg` | `0.35 m` masonry wall thickness, `0.25 m` slab thickness, `0.45 m` parapet + coping, double-hung charcoal window bay rhythm (`1.65 x 1.65 m`), deep red-brown 1950s brick palette, concrete base course & curved white entrance canopies | Ground-floor MLO (`Floor 1: playable`; `Floors 2–6: shell`) with `2.20–2.30 m` gallery corridor, lobby, stairwell wedge (`<= 28°`), apt 1A living/bed, and site-specific facility rooms (`rm_nypd_community_outpost`, `rm_community_ops_office`, `rm_nycha_mgmt_office`, `rm_community_center_hall`, `rm_apt_1b_studio`) |

## Per-Building Validation Summary (8/8 BINs Passed `17/17` Checks)

| BIN | Building & Address | `Z_door` (GTA / V3.2) | LoD2 Tiers (`rel_h`) | Ext HD / MLO Tris | V3.2 Proxy Exclusions |
|---|---|---|---|---|---|
| `5116731` | Bldg 1 (`160/150/154 Lamport Blvd`) | `8.996 m` / `8.956 m` | `2.963 m` (Y-wing), `16.065 m` (+4 BH) | `3112` / `190` | `si_v3_t015_011_bldgs` idx `7` (`guid 3611091534`) |
| `5109511` | Bldg 2 (`130/122/126 Lamport Blvd`) | `10.387 m` / `10.347 m` | `3.437 m` (annex), `15.960 m` | `3243` / `170` | `si_v3_t015_011_bldgs` idx `3` (`guid 2868322672`) |
| `5109510` | Bldg 3 (`108/100 Lamport Blvd`) | `10.835 m` / `10.795 m` | `16.585 m` | `2759` / `166` | `si_v3_t015_011_bldgs` idx `8` (`guid 907840738`) |
| `5109508` | Bldg 4 (`100/106 Kramer St` + Mgmt) | `13.234 m` / `12.341 m` | `16.941 m` | `2786` / `198` | `si_v3_t015_012_bldgs` idx `13, 14` |
| `5109509` | Bldg 5 (`126/132 Kramer St`) | `12.969 m` / `12.696 m` | `16.277 m` | `2605` / `166` | `si_v3_t015_011_bldgs` idx `9, 10` |
| `5109513` | Bldg 6 (`121/129 Norway Ave`) | `10.993 m` / `10.795 m` | `16.329 m` | `2814` / `166` | `si_v3_t015_011_bldgs` idx `11` (`guid 3954585221`) |
| `5109514` | Bldg 7 (`141/147/155 Norway Ave`) | `9.161 m` / `9.121 m` | `1.000 m` (SE annex), `16.378 m` | `2978` / `170` | `si_v3_t015_011_bldgs` idx `6` (`guid 3886472152`) |
| `5109512` | Bldg 8 (`555 McClean Ave`) | `6.879 m` / `6.713 m` | `16.204 m` | `1362` / `174` | `si_v3_t015_011_bldgs` idx `14` (`guid 2667942781`) |

## Connectivity, Reload Determinism, Overlays & Evidence

- **Terrain -> Ramp -> Door -> MLO Floor -> Stair Continuity**: `PASSED (8/8)`. Portal 0 horizontal capsule raycasts (`Z+0.65m`, `Z+1.35m` across `-0.45..+0.45m`) and vertical surface support walks (`s = +7.5m .. -2.5m` + stair ramp midpoint hit) succeeded with `0` gaps. Note `5109508` & `5109509` required true `staten_island_buildings.gpkg` non-self nearest-neighbor computation (`22.08 m` and `21.97 m`) due to a `0.00` self-sentinel in `commissioned_targets.gpkg`.
- **Streaming-Reload Determinism & Doorlock Sync**: `PASSED`. Two-pass RSC7 binary SHA-256 verification deterministic; `40` `ox_doorlock.json` entries synced to Portal 0..N centers (`max_ox_door_err_m = 0.00064 m`).
- **Site Overlay**: `reports/atlas-southbeach/overlays/south_beach_site_overlay.png` + per-BIN overlays `reports/atlas-southbeach/overlays/atsb_sb_b01..b08_overlay.png`.
- **3D Previews**: `resources/[atlas]/atlas_southbeach_houses/previews/atsb_sb_{b01,b02,b07,b08}_{ext,shell}_preview.png`.
- **Reversible V3.2 Suppression**: `resources/[atlas]/atlas_southbeach_houses/v32_placeholder_exclusions.json` (`10` proxy records across `si_v3_t015_011_bldgs.ymap` and `si_v3_t015_012_bldgs.ymap`). `si_clean_east_shore` untouched.
