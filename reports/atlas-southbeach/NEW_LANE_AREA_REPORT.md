# 70 New Lane / New Lane Area (`atlas_new_lane`) — Production & Verification Report

- **Worktree**: `atlas-southbeach` (`atsb_` prefix)
- **Development**: New Lane Area / New Lane Shores (`BBL 5028320068`, `BIN 5042254`, `70 New Lane`, NYCHA Exclusively Senior Housing & CASC New Lane Older Adult Center)
- **Verification**: NYCHA Staten Island dataset (`development completion 1984-07-12`, NYC PLUTO `year_built=1982`); verified against official NYC/NYS ITS 2024 6-inch aerial orthoimagery, 2026 NYC OTI building footprint (`2,663.0 m²`), 2014 NYC 3D Surveyed LoD2 (`tile_016_013`), `si_clean_north_shore`, `water.xml` (`z = 0.000 m`), and `05 New Lane Area/01..04.jpg` + `new-lane-area.pdf`.
- **Resource Path**: `resources/[atlas]/atlas_new_lane/`
- **Consolidated Budgets**: `1` `.ytd` (`atsb_nl_shared.ytd`), `1` `.ytyp` (`atsb_nl_area.ytyp`), `2` `.ymap`s (`atsb_nl_area_ext.ymap`, `atsb_nl_area_milo_.ymap`).
- **Status**: **`OFFLINE_CHECKED`** (`17/17` validator checks passed; `PENDING_RUNTIME_PLAYTEST` under single-PC rule).

## Architectural, Senior Accessibility & Shoreline Fidelity

| Property Class | Verified Measured Values | Inferred Architectural Values | Fictionalized Playable MLO Values |
|---|---|---|---|
| **Site Massing, Shore & Grade** | Exact 2026 OTI Z/L-footprint (`1526.04 m²` 6-story East wing @ `17.938 m` rel; `1136.96 m²` 10-story SW wing @ `28.558 m` rel + 5 rooftop bulkheads); `Z_door = 13.825 m`, parking frontage `v32 = 12.49 m` (bluff East edge `11.68 m`); bay water plane in global `water.xml` confirmed at `(6000..8000, 4000..6000, z=0.000)` (`0` edits made) | Lighter warm tan wire-cut brick palette, dark-bronze window mullions with teal glass + lower PTAC AC louvers (`05 New Lane Area/01..04.jpg`), pitched dark-bronze gabled entrance canopy with `NEW LANE SHORES / 70 NEW LANE` signage, roof safety perimeter guardrails, East coastal bluff concrete retaining terrace & balustrade @ `-2.02 m` local (`~11.8 m` NAVD88) | Ground-floor Senior Accessible MLO (`Floor 1: playable`; `Floors 2–10: shell`): `50.2 m x 16.5 m` interior with `2.45 m` wide ADA corridor (`rm_corridor_main`), `2.40 x 2.40 m` main doorway (`Portal 0`), `rm_lobby_entry`, `rm_stairwell_core` (`<= 28°`), `rm_senior_center_dining`, `rm_senior_common_lounge`, and `rm_senior_apt_1a` |

## Validation, Connectivity & Overlay Evidence

- **17-Check Validator**: `PASSED (17/17)` (`6024` ext HD tris, `218` shell tris, `1618` ext col tris, `186` mlo col tris; `0` missing textures; all RSC7s passed `rage-cli`).
- **Accessible Entrance Ramp & Terrain Continuity**: `PASSED`. Door threshold `Z=13.825 m` connects smoothly down a `10.5 deg` concrete ADA ramp with handrails to parking lot ground (`s_out = 11.2 m: ramp_z = -1.772 m` vs `v32_z = -1.762 m`, `1.0 cm` delta) without crowding neighbors (`portal0_neighbor_clearance_m = 48.925 m`).
- **Streaming-Reload & Doorlock Sync**: `PASSED`. Two-pass binary SHA-256 deterministic; `5` `ox_doorlock.json` records synced (`0.000 m` delta).
- **Overlays & Previews**:
  - Site Ortho Overlay: `reports/atlas-southbeach/overlays/new_lane_site_overlay.png`
  - Footprint + MLO Overlay: `reports/atlas-southbeach/overlays/atsb_nl_b01_overlay.png`
  - 3D RAGE Previews: `resources/[atlas]/atlas_new_lane/previews/atsb_nl_b01_{ext,shell}_preview.png`
- **Reversible V3.2 Suppression**: `resources/[atlas]/atlas_new_lane/v32_placeholder_exclusions.json` excludes `2` stacked V3.2 proxy buildings in `si_clean_north_shore/stream/si_v3_t016_013_bldgs.ymap` (indices `0` & `1`, GUIDs `3007858212` & `634285526`); global terrain & `water.xml` untouched.
