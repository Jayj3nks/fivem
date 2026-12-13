# Berry Houses (`atlas_berry_houses`) — Production & Verification Report

- **Worktree**: `atlas-southbeach` (`atsb_` prefix)
- **Development**: Gen. Charles W. Berry Houses (`BBL 5035320500`, 8 commissioned residential BINs + reconciliation note on non-residential ancillary garage `BIN 5146061`)
- **Verification**: NYCHA Staten Island dataset (completed `1950-10-27/30`, federalized `1980-10-01`, PLUTO `year_built=1960`, Architect: Alfred Mosher Butts); NYS ITS 2024 6-inch aerial orthoimagery; 2026 NYC OTI building footprints (`COMMISSIONED_GPKG`); 2014 NYC 3D Surveyed LoD2 (`tile_013_010`, `tile_013_011`); `02 Berry Houses/01..03.jpg` + `berry.pdf`.
- **Resource Path**: `resources/[atlas]/atlas_berry_houses/`
- **Consolidated Budgets**: `1` `.ytd` (`atsb_br_shared.ytd`), `1` `.ytyp` (`atsb_br_houses.ytyp`), `2` `.ymap`s (`atsb_br_houses_ext.ymap`, `atsb_br_houses_milo_.ymap`).
- **Status**: **`OFFLINE_CHECKED`** (`17/17` validator checks passed; `PENDING_RUNTIME_PLAYTEST` under single-PC rule).

## Architectural & Provenance Fidelity

| Property Class | Verified Measured Values | Inferred Architectural Values | Fictionalized Playable MLO Values |
|---|---|---|---|
| **Site Massing & Elevations** | Exact 2026 OTI XY sawtooth/chevron footprints (`0.000 m²` road encroachment), shifted 2014 NYC LoD2 multi-tier stepped 6F roof levels (`5116737` `4.363 / 18.115 / 20.248 m`; `5109572` `14.759 / 15.856 m`; `5109568` `3.786 / 16.251 m`; `5109573` `13.848 / 16.172 m`), V3.2 ground elevations (`5.475–15.166 m`), Richmond Rd slope plinths (`max 6.11 m` drop) | `0.35 m` masonry wall thickness, white 2x2 double-hung window frames (`02 Berry Houses/01.jpg`, `02.jpg`), perimeter black pipe roof safety guardrails, flat concrete cantilevered canopies, red/gold Berry Houses nameplate plaque | Wall-aligned diagonal chevron ground-floor MLO (`Floor 1: playable`; `Floors 2–6: shell`) with `2.30 m` gallery corridor, lobby, stairwell ramp (`<= 28°`), apt 1A, and documented site spaces (`rm_mgmt_office`, `rm_community_room`, `rm_daycare_center`, `rm_resident_association`) |

## Per-Building Validation Summary (8/8 Residential BINs Passed `17/17` Checks + Non-Res Reconciliation)

| BIN | Building & Address | `Z_door` (GTA / V3.2) | LoD2 Tiers (`rel_h`) | Ext HD / MLO Tris | V3.2 Proxy Exclusions |
|---|---|---|---|---|---|
| `5116737` | Bldg 1 (`1754/1742 Richmond Rd`) | `12.463 m` / `12.036 m` | `4.363 / 18.115 / 20.248 m` | `4156` / `174` | `si_v3_t013_011_bldgs` idx `8` (`guid 2858114201`) |
| `5109572` | Bldg 2 (`1726/1718 Richmond Rd`) | `15.206 m` / `15.166 m` | `14.759 / 15.856 m` | `3632` / `154` | `si_v3_t013_011_bldgs` idx `15` (`guid 2287314901`) |
| `5109567` | Bldg 3 (`30/34 Dongan Hills Ave`) | `11.669 m` / `11.629 m` | `16.332 m` | `3474` / `178` | `si_v3_t013_011_bldgs` idx `14` (`guid 139733291`) |
| `5109568` | Bldg 4 (`40/50 Dongan Hills Ave`, Day Care) | `8.536 m` / `8.496 m` | `3.786 / 16.251 m` | `3484` / `146` | `si_v3_t013_011_bldgs` idx `10` (`guid 2516010081`) |
| `5109569` | Bldg 5 (`209/219 Jefferson St`) | `5.515 m` / `5.475 m` | `18.276 m` | `3119` / `154` | `si_v3_t013_010_bldgs` idx `12` (`guid 116371766`) |
| `5109570` | Bldg 6 (`235/239 Jefferson St`) | `6.527 m` / `6.302 m` | `16.242 m` | `3163` / `174` | `si_v3_t013_010_bldgs` idx `10` (`guid 2059012605`) |
| `5109574` | Bldg 7 (`51/45 Seaver Ave`) | `7.320 m` / `7.280 m` | `16.177 m` | `3076` / `162` | `si_v3_t013_010_bldgs` idx `11` (`guid 4101268568`) |
| `5109573` | Bldg 8 (`29/21 Seaver Ave`) | `11.765 m` / `11.725 m` | `13.848 / 16.172 m` | `3428` / `174` | `si_v3_t013_010_bldgs` idx `13, 14` |
| `5146061` | Bldg 9 (`Non-res Garage / Maint Shed`) | `N/A` (Reconciled Excluded) | `2.44 m` / `65.7 m²` | Non-res accessory | Not commissioned residential record (excluded cleanly) |

## Connectivity, Reload Determinism, Overlays & Evidence

- **Terrain -> Ramp -> Door -> MLO Floor -> Stair Continuity**: `PASSED (8/8)`. All Portal 0 and interior doorway capsule raycasts + Richmond Rd sloped ADA concrete ramps passed with zero blockage and zero void gaps.
- **Streaming-Reload Determinism & Doorlock Sync**: `PASSED`. Two-pass RSC7 binary SHA-256 verification deterministic; `40` `ox_doorlock.json` entries synced (`max_ox_door_err_m = 0.00050 m`).
- **Site Overlay**: `reports/atlas-southbeach/overlays/berry_site_overlay.png` + per-BIN overlays `reports/atlas-southbeach/overlays/atsb_br_b01..b08_overlay.png`.
- **Reversible V3.2 Suppression**: `resources/[atlas]/atlas_berry_houses/v32_placeholder_exclusions.json` (`9` proxy entities across `si_v3_t013_010_bldgs.ymap` and `si_v3_t013_011_bldgs.ymap`). `si_clean_east_shore` untouched.
