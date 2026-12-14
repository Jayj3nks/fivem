# Project Atlas — NYC Streetscape Prop Kit, Staten Island Vernacular Building Kit & Street-Atlas Procedural Placement Engine

**Status:** Verified offline (`42/42` kit RSC7 binaries + `359/359` full-island override binaries passed `rage-cli`, `36/36` 3D renders verified with `0` missing textures, full 190-tile Street-Atlas placement validated with `0` roadbed intrusions and `0` net new `MapDataStore` slots; live FiveM client walk/drive walkthrough pending).
**Owner Worktree:** `atlas-foundation` (`geospatial_architectural_foundation_staten_island`)
**Fragment Registration:** Enabled in [fragment.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/fragments/atlas-foundation/fragment.json) (`ensure atlas_nyc_props`, `ensure atlas_si_vernacular`, `ensure atlas_si_streetscape_world`) ahead of `atlas-environment` and all 7 district worktrees.
**Full-Island Forensic & Engine Audit:** See [ISLAND_SCALE_ARCHITECTURE_AND_OBSTACLE_AUDIT.md](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/ISLAND_SCALE_ARCHITECTURE_AND_OBSTACLE_AUDIT.md).

---

## 1. Architecture & Collision Guarantees

Both reusable kits live under `resources/[atlas]/` as pure, standalone FiveM Gen8 RSC7 archetype libraries (`fxmanifest.lua`, `.ytd`, `.ytyp`, `.ydr`, `_manifest.ymf`, plus editable `.glb` & CodeWalker `.xml` sources):

- **Embedded Local-Space BVH Bounds (`AssetDrawable.bounds`):** Every single `.ydr` embeds its own tight `AssetBoundComposite` + `AssetBoundBvh` directly inside the Drawable (`physics_dictionary` left blank in `.ytyp`). There are zero separate static `.ybn` files to go out of sync with entity rotations or coordinates, and all placed entities enforce `scale = (1.0, 1.0, 1.0)` so visuals and collisions match 1:1 across every rotation and neighborhood.
- **Zero Mid-Air Truck Collisions:** Overhead traffic signal arms (`atnp_signal_mast`), streetlight arms (`atnp_lamp_cobra`, `atnp_lamp_bishop`), and deciduous tree canopies (`atnp_tree_plane`) intentionally omit overhead collision — only the vertical pole trunk / tree trunk collides.
- **Walkable Shelter Interior:** `atnp_bus_shelter` collides only on its rear glass panel, right ad box, bench, and overhead canopy — its curb-facing front is completely open so players walk straight inside.
- **Sloped-Hillside Foundation Skirts (`-3.5 m`):** All 8 Staten Island vernacular buildings include a solid `-3.5 m` concrete/stone foundation skirt below local `Z = 0` so North Shore & Todt Hill hillside lots never float on graded terrain.
- **Shared Compressed Texture Budgets:** One DirectXTex `texconv` BC1/BC3 mipmapped `.ytd` per kit — `250.64 KB` for all 20 NYC props (`375.15 KB` total stream payload) and `1,015.38 KB` for all 8 Staten Island vernacular buildings (`1,095.10 KB` total stream payload, built from verified CC0 PBR textures + custom Staten Island storefront/siding textures).

---

## 2. Tier 4 NYC Streetscape Prop Kit (`atlas_nyc_props` / prefix `atnp_`)

- **Resource:** [resources/[atlas]/atlas_nyc_props/](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/resources/%5Batlas%5D/atlas_nyc_props/fxmanifest.lua)
- **Builder:** [nyc_props_kit.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/kits/nyc_props_kit.py)
- **Verification Report & 3D Contact Sheet:** [nyc_props_kit_report.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/nyc_props_kit_report.json) | [nyc_props_contact_sheet.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/renders/nyc_props_kit/nyc_props_contact_sheet.png)
- **Payload:** `23` RSC7 binaries (`20` `.ydr` + `atnp_nyc_props.ytd` + `atnp_nyc_props.ytyp` + `_manifest.ymf`), `375.15 KB` total (`250.64 KB` YTD), `23/23` `rage-cli` PASS, `20/20` 3D renders PASS (`0` missing textures).

| Archetype | Description | LOD0 / LOD1 Tris | Embedded Col Tris | Local Front / Arm Axis | LOD Dist |
|---|---|---:|---:|---|---:|
| `atnp_hydrant_nyc` | NYC silver/black Dresser cast-iron fire hydrant | 304 / 64 | 32 | `-Y` (steamer nozzle) | 120 m |
| `atnp_signal_mast` | NYC DOT M-2 traffic signal pole + cantilevered arm + yellow head + green blade | 172 / 56 | 32 | `+X` (arm over road) | 240 m |
| `atnp_ped_signal` | NYC countdown pedestrian signal post + push-button box | 90 / 36 | 32 | `-Y` (signal face) | 140 m |
| `atnp_sign_parking` | NYC stacked red/white Alternate-Side Parking regulatory sign | 36 / 24 | 12 | `-Y` / `+Y` | 120 m |
| `atnp_sign_oneway` | NYC black/white `ONE WAY` + green street blade post | 56 / 36 | 24 | `-Y` / `+Y` | 130 m |
| `atnp_lamp_cobra` | NYC DOT aluminum cobra-head streetlight pole | 188 / 44 | 32 | `+X` (davit arm) | 260 m |
| `atnp_lamp_bishop` | Historic NYC dark-green Bishop's Crook teardrop lamppost | 304 / 36 | 32 | `+X` (crook arm) | 200 m |
| `atnp_bus_stop` | MTA NYC Bus Stop totem (`S40/S51/S79-SBS`) + Guide-A-Ride cylinder | 84 / 36 | 24 | `-Y` / `+Y` | 140 m |
| `atnp_bus_shelter` | NYC DOT dark-steel & glass JCDecaux bus shelter + bench + ad box | 124 / 36 | 48 | `-Y` (open curb entry) | 200 m |
| `atnp_linknyc` | NYC LinkNYC Wi-Fi monolith kiosk (dual 55" displays) | 28 / 12 | 12 | `-Y` / `+Y` | 160 m |
| `atnp_trash_dsny` | DSNY green wire-mesh corner litter basket | 120 / 32 | 32 | Radial | 110 m |
| `atnp_mailbox_usps` | USPS blue curved-top collection mailbox (`U.S. MAIL` front/back) | 112 / 12 | 12 | `-Y` (chute front) | 120 m |
| `atnp_relay_usps` | USPS olive-green steel street relay storage box | 72 / 12 | 12 | `-Y` | 120 m |
| `atnp_bench_parks` | NYC Parks 1939 World's Fair curved wood & cast-iron bench | 192 / 36 | 12 | `-Y` (seat front) | 130 m |
| `atnp_callbox_fdny` | FDNY red cast-iron corner fire-alarm callbox pedestal | 124 / 12 | 12 | `-Y` / `+Y` | 130 m |
| `atnp_bodega_awning` | NYC corner bodega striped awning + `DELI • GROCERY • PIZZA` fascia | 46 / 4 | 12 | `-Y` (projects from wall) | 180 m |
| `atnp_bodega_gate` | NYC corrugated steel roll-down storefront security shutter | 48 / 12 | 12 | `-Y` | 160 m |
| `atnp_fire_escape` | NYC black wrought-iron exterior fire escape balcony & drop stair | 244 / 12 | 24 | `-Y` (projects from wall) | 200 m |
| `atnp_boardwalk_rail` | Staten Island FDR Boardwalk timber deck + concrete post & pipe railing | 92 / 24 | 24 | `-Y` / `+Y` | 220 m |
| `atnp_tree_plane` | Northeastern London Planetree / Pin Oak deciduous street tree | 648 / 66 | 32 | Radial (trunk col only) | 280 m |

---

## 3. Tier 3 Staten Island Vernacular Building Kit (`atlas_si_vernacular` / prefix `atvn_` — 16 Archetypes)

- **Resource:** [resources/[atlas]/atlas_si_vernacular/](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/resources/%5Batlas%5D/atlas_si_vernacular/fxmanifest.lua)
- **Builder:** [si_vernacular_kit.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/kits/si_vernacular_kit.py)
- **Verification Report & 3D Contact Sheet:** [si_vernacular_kit_report.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/si_vernacular_kit_report.json) | [si_vernacular_contact_sheet.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/renders/si_vernacular_kit/si_vernacular_contact_sheet.png)
- **Payload:** `19` RSC7 binaries (`16` `.ydr` + `atvn_si_vernacular.ytd` + `atvn_si_vernacular.ytyp` + `_manifest.ymf`), `1,236.18 KB` total (`1,082.05 KB` YTD), `19/19` `rage-cli` PASS, `16/16` 3D renders PASS (`0` missing textures). Every archetype provides **3 LODs** (`HIGH` / `MEDIUM` / `LOW`), `-3.5 m` foundation skirt, and street-facing `-Y` primary facade.

| Archetype | Description | Nominal Footprint (W × D) | Target Category | LOD Dist |
|---|---|---|---:|---:|
| `atvn_duplex_brick_vinyl` | NYC Semi-Detached Red-Brick + Cream Vinyl Duplex | `8.4 × 14.0 m` | `attached_rowhouse_or_duplex` | 320 m |
| `atvn_duplex_buff_tan` | Semi-Detached Buff-Brick + Sage Vinyl Duplex (paired twin) | `8.4 × 14.0 m` | `attached_rowhouse_or_duplex` | 320 m |
| `atvn_high_ranch` | Staten Island Split-Level High-Ranch w/ Garage | `10.2 × 11.4 m` | `detached_residential` | 320 m |
| `atvn_colonial_cape` | Mid-Island 1.5-Story Cape Cod w/ Dormers & Chimney | `9.4 × 8.6 m` | `detached_residential` | 320 m |
| `atvn_colonial_2st` | 2-Story Center-Hall Brick/Vinyl Colonial w/ Portico | `11.0 × 9.6 m` | `detached_residential` | 340 m |
| `atvn_rowhouse_bow` | Attached Brick Bow-Window NYC Townhouse | `6.2 × 13.6 m` | `attached_rowhouse_or_duplex` | 320 m |
| `atvn_townhouse_vinyl` | South Shore 3-Story Modern Vinyl Townhouse w/ Garage | `6.0 × 13.8 m` | `attached_rowhouse_or_duplex` | 320 m |
| `atvn_victorian_porch` | North Shore Cream Victorian Clapboard w/ Wraparound Porch | `9.2 × 12.2 m` | `detached_residential` | 360 m |
| `atvn_victorian_turret` | North Shore Slate-Blue Victorian w/ Corner Bay Tower | `9.6 × 12.6 m` | `detached_residential` | 360 m |
| `atvn_bodega_2st` | 2-Story NYC Corner Red-Brick Bodega / Mixed-Use | `8.8 × 14.5 m` | `commercial_mixed` | 360 m |
| `atvn_commercial_deli_corner` | 2-Story Buff-Brick Corner Deli / Pizza Mixed-Use (Green Awning) | `9.2 × 14.2 m` | `commercial_mixed` | 360 m |
| `atvn_bodega_3st` | 3-Story NYC Mixed-Use Brick Storefront + Fire Escape | `11.2 × 15.2 m` | `commercial_mixed` | 400 m |
| `atvn_apt_prewar_5st` | 5-Story Prewar NYC Red-Brick Apartment Block | `22.0 × 16.0 m` | `multifamily_apartment` | 500 m |
| `atvn_strip_plaza` | 3-Bay Hylan / Richmond Ave Retail Strip Plaza | `24.0 × 13.0 m` | `commercial_mixed` | 420 m |
| `atvn_warehouse_industrial` | West Shore Brick/Corrugated Industrial Warehouse & Auto-Shop | `22.0 × 14.0 m` | `industrial_garage` | 420 m |
| `atvn_civic_brick_lowrise` | 2.5-Story Red-Brick & Limestone Civic / School / Parish Hall | `20.0 × 14.0 m` | `commercial_or_institutional` | 440 m |

---

## 4. Street-Atlas Procedural Placement Engine (`kit_placer.py`)

- **Module:** [kit_placer.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/kits/kit_placer.py)
- **Inputs (Shared Read-Only GIS Cache):**
  1. `C:\Users\Shadow\atlas-gis-cache\street_reference_atlas\staten_island_street_atlas.gpkg` (`16,717` CSCL street segments, road widths, `rw_type`, `trafdir`, signal counts, architectural mixes)
  2. `C:\Users\Shadow\atlas-gis-cache\street_reference_atlas\raw\trees_staten_island.json` (`105,318` NYC Street Tree Census coordinates)
  3. `C:\Users\Shadow\atlas-gis-cache\db\staten_island_buildings.gpkg` (`114,054` Staten Island building footprints, heights, floors, construction years, OBB orientations)
  4. `config/atlas/commissioned_targets.gpkg` (`70` commissioned Wave 1/2 hero BINs — **strictly excluded** so procedural vernacular fill never overlaps custom MLO landmarks)
- **Roadway Type Intelligence (`rw_type`):**
  - `street`: full NYC curb streetscape (`cobra`/`bishop` lamps every ~45 m alternating sides, hydrants, parking / `ONE WAY` signs, arterial traffic signals + countdown ped signals + DSNY baskets, commercial bus shelters / MTA stops / LinkNYC / USPS mailboxes & relay boxes / FDNY callboxes / Parks benches).
  - `path_trail` (e.g., Clove Lakes Park Path): quiet NYC Parks benches only — zero highway lamps, traffic signals, or hydrants in forest parks.
  - `boardwalk` (FDR Boardwalk): `atnp_boardwalk_rail` + Parks benches + Bishop's Crook lamps.
  - `highway` / `ramp` / `bridge`: cobra streetlights only.
- **Zero Roadbed Intrusions & Street-Facing Alignment:** Every building is aligned to its real measured OBB axis and flipped so its `-Y` front entrance/stoop/storefront always faces the nearest vehicular street; rotated building footprints and all sidewalk props are checked against buffered roadbed polygons (with independent post-verification asserting `roadbed_intrusions_props == 0` and `roadbed_intrusions_bldgs == 0`).

### Verified Corridor Demo (`victory_clove_demo`: Victory Blvd & Clove Rd)
- **Command:**
  ```powershell
  & "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe" -m atlas_foundation.kits.kit_placer --corridor victory_clove_demo --bbox 290200 49500 290900 50050
  ```
- **Results ([kits_victory_clove_demo_summary.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/kits_victory_clove_demo_summary.json)):**
  - `48` CSCL street segments processed -> **`245` Staten Island vernacular buildings** (all 8 archetypes represented) + **`233` NYC streetscape props & Census street trees**
  - **`0` prop roadbed intrusions**, **`0` building roadbed intrusions**
  - Both compiled Gen8 `.ymap`s (`atnp_victory_clove_demo_props.ymap`, `atvn_victory_clove_demo_bldgs.ymap`) passed `rage-cli` with `100%` unique GUIDs
  - 2D aerial verification overlay visually verified on 2024 6-inch NYS ortho: [kits_victory_clove_demo_overlay.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/renders/kits_victory_clove_demo_overlay.png)

---

## 5. How District Worktrees & `atlas-integration` Consume These Kits

1. Pull or merge `atlas-foundation` so `resources/[atlas]/atlas_nyc_props`, `resources/[atlas]/atlas_si_vernacular`, and `fragments/atlas-foundation/fragment.json` are present.
2. Run `python -m atlas_foundation.integrate` — `ensure atlas_nyc_props` and `ensure atlas_si_vernacular` are emitted automatically ahead of all district resources.
3. Any district worktree can generate corridor/neighborhood `.ymap` packs within its own EPSG:32118 bounding box using `kit_placer.py --corridor <name> --bbox <e0> <n0> <e1> <n1>` (automatically excluding all 70 commissioned Wave 1/2 hero BINs).
4. **Rebuild from source at any time:**
   ```powershell
   & "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe" -m atlas_foundation.kits.nyc_props_kit
   & "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe" -m atlas_foundation.kits.si_vernacular_kit
   & "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe" -m pytest tests/test_atlas_foundation.py tests/test_atlas_kits.py -v
   ```
