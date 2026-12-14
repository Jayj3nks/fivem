# Project Atlas — Island-Scale GTA V / FiveM Architecture & V3.2 Invisible-Obstacle Forensic Audit

**Date:** 2026-12-14  
**Worktree:** `atlas-foundation` (`geospatial_architectural_foundation_staten_island`)  
**Status:** Full 190-tile procedural Staten Island recreation compiled & offline-verified (`359/359` `rage-cli` PASS, `36/36` kit archetypes `rage-cli` + 3D-render verified, `0` net new `MapDataStore` slots, `0` non-unit scales, `0` roadbed intrusions; live FiveM client drive-through pending staging wire-up).

---

## 1. Research Summary: How Successful Large-Scale GTA V / FiveM & Real-World City Maps Work

Before committing to an island-wide procedural pipeline across Staten Island's `150 km²` (`190` `1008 m × 1008 m` tiles), we researched both **FiveM / RAGE hard engine constraints** (proven on large custom maps such as **Liberty City Preservation Project (LCPP)**, **Roxwood County**, **Map4All**, and Rockstar's own Los Santos) and **real-world GIS-to-3D city pipelines** (such as **MSFS Blackshark.ai**, **SideFX Houdini OSM**, and **Matrix Awakens**):

1. **Hard RAGE Pool Ceilings Break Naive Procedural Approaches:**
   - `MapDataStore` (`12,000` default cap), `StaticBounds`, `Building`, `DrawableStore`, and `TxdStore` crash clients (`[ASSERT] Pool Full` / `0xC0000005`) when maps spawn thousands of per-street `.ymap` files or hundreds of unshared unique building textures.
   - Our existing V3.2 + Wave 1/2 staging build ALREADY sits at **`11,670 / 12,000` `MapDataStore` slots** (`11,084` from `si_world_clear` + `548` from the 6 `si_clean_*` districts + `38` from Wave 1/2 Atlas), leaving only **`330` free `MapDataStore` slots**! Adding `358` brand-new `.ymap` filenames on top of V3.2 would immediately crash FiveM.
2. **RAGE Does NOT Scale Embedded Physics Bounds (`scale_xy != 1.0` Creates Invisible Walls):**
   - In GTA V's RAGE engine, setting `scale_xy != 1.0` or `scale_z != 1.0` on a `CEntityDef` scales ONLY the visual render mesh — **never** its embedded collision (`phBound`). Scaling a large building or tree down to `0.65` shrinks the visual while leaving a full-size `1.0×` invisible collision block jutting out into sidewalks and streets.
3. **Proven Hybrid Production Pattern (Adopted Here):**
   - **Shared-Atlas Modular Kits (`atlas_nyc_props` + `atlas_si_vernacular`):** `36` high-craft NYC/Staten Island archetypes sharing just **2 compact BC1/BC3 mipmapped `.ytd`s (`1.30 MB` total VRAM)**, with **3-tier LODs** (`HIGH` / `MEDIUM` / `LOW`), **`-3.5 m` sloped hillside skirts**, and **tight local-space BVH collisions embedded directly inside each `.ydr`** (`0` extra `StaticBounds` `.ybn` files).
   - **Spatial Tile Chunking with Zero-Net-Slot Drop-In Override (`atlas_si_streetscape_world`):** Overrides V3.2's existing `168` `si_v3_tXXX_YYY_bldgs.ymap` + `190` `si_v3_tXXX_YYY_props_0.ymap` filenames 1-for-1 (`+0` `MapDataStore` slots!), preserving all `190` verified `si_v3_tXXX_YYY_gnd.ymap` LiDAR terrain/road/collision tiles, `si_clean_slod_horizon`, `si_clean_water`, `si_clean_minimap`, and `si_navigation` untouched.
   - **Bespoke Hero MLO Layer Protected Automatically:** All `70` Wave 1/2 commissioned hero BINs + all `4` Polymorph landmarks (`si_mlo_st_george_terminal`, `si_ferry_gangways`, `si_ollis_ferry`, `si_mlo_staten_island_mall`) are carved out cleanly via spatial exclusion polygons (`89` overlapping footprints protected).

---

## 2. Forensic Audit: Exact Root Cause of V3.2's Invisible Obstacles

Direct binary inspection of all 6 active V3.2 district resources (`si_clean_north_shore`, `si_clean_east_shore`, `si_clean_mid_island`, `si_clean_west_shore`, `si_clean_south_shore_east`, `si_clean_south_shore_west`) proved the exact root cause of walking/driving into invisible obstacles:

| Forensic Metric | V3.2 Legacy Baseline (`si_clean_*`) | New Street-Atlas World (`atlas_si_streetscape_world`) | Improvement |
|---|---:|---:|---|
| **Building Tiles (`_bldgs.ymap`)** | `168` (`124,584` Los Santos entities) | **`168` exact overrides** (`84,420` Staten Island buildings) | **+0 `MapDataStore` slots**; max/tile `2,351 -> 1,672` (`-29%`) |
| **Buildings with Non-Unit Scale (`scale != 1.0`)** | **`124,570 / 124,584` (`100.0%`!)** (`0.62..1.22` — e.g. `58m × 84m` `bh1_35_campusbuild_01a` scaled to `0.65`) | **`0 / 84,420` (`0.0%`)** | **100% of scaled-building invisible walls eliminated** |
| **Prop / Tree Tiles (`_props_0.ymap`)** | `190` (`305,955` vanilla trees/bushes) | **`190` exact overrides** (`133,238` NYC props + Census/woodland trees) | **+0 `MapDataStore` slots**; max/tile `2,076 -> 1,337` (`-36%`) |
| **Props / Trees with Non-Unit Scale (`scale != 1.0`)** | **`258,930 / 305,955` (`84.6%`!)** (`0.65..1.10`) | **`0 / 133,238` (`0.0%`)** | **100% of scaled-prop invisible hitboxes eliminated** |
| **Prop Centers Inside Paved Roadbeds** | **`51` inside paved roads in Clove/Victory tile `t012_014` alone** | **`0` across all `190` tiles** (post-verified vs `16,647` CSCL roadbeds) | **Zero street/curb obstacles** |
| **Building Footprints Intruding on Roadbeds** | Unchecked (scaled boxes overhanging lanes) | **`0` across all `168` tiles** (rotated footprint check + setback fallback) | **Zero lane-clipping buildings** |
| **Overhead Arms / Tree Canopies Collidable?** | Vanilla mixed | **No** (vertical pole/trunk collision only) | **Zero mid-air truck collisions** |
| **Texture Dictionaries / Total Payload** | `113` heavy vanilla building refs + dozens of prop YTDs | **`2` shared YTDs (`1.30 MB`) + `6.53 MB` for all `358` YMAPs (`8.11 MB` total!)** | **Dramatically lower VRAM & download** |

---

## 3. Verified Full-Island World Compilation Metrics (`atlas_si_streetscape_world`)

- **Compiler:** [island_recreator.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/kits/island_recreator.py)
- **Resource:** [resources/[atlas]/atlas_si_streetscape_world/fxmanifest.lua](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/resources/%5Batlas%5D/atlas_si_streetscape_world/fxmanifest.lua) (`dependencies { 'atlas_nyc_props', 'atlas_si_vernacular' }`)
- **Full JSON Report:** [island_world_recreation_report.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/island_world_recreation_report.json)
- **Binary & Dependency Integrity:** **`359 / 359`** files (`168` `_bldgs.ymap` + `190` `_props_0.ymap` + compiled PSO `_manifest.ymf` with `<imapDependencies_2>`) passed Rust `rage-cli` (`0` errors) in **`188.7 s`**.

### Island-Wide Vernacular Building Distribution (`84,420` Buildings Across All 16 Archetypes)
- Attached / Rowhouses / Townhouses / Duplexes: `atvn_rowhouse_bow` (`12,506`), `atvn_townhouse_vinyl` (`10,933`), `atvn_duplex_brick_vinyl` (`10,371`), `atvn_duplex_buff_tan` (`10,153`)
- Detached Residential: `atvn_colonial_cape` (`11,669`), `atvn_colonial_2st` (`9,385`), `atvn_victorian_porch` (`4,102`), `atvn_high_ranch` (`4,101`), `atvn_victorian_turret` (`4,080`)
- Multifamily, Commercial, Civic & Industrial: `atvn_apt_prewar_5st` (`1,704`), `atvn_civic_brick_lowrise` (`1,208`), `atvn_bodega_2st` (`1,180`), `atvn_commercial_deli_corner` (`867`), `atvn_strip_plaza` (`745`), `atvn_bodega_3st` (`711`), `atvn_warehouse_industrial` (`705`)

### Island-Wide NYC Streetscape & Canopy Distribution (`133,238` Entities)
- Northeastern Deciduous Trees (`atnp_tree_plane`): **`90,119`** (`40,107` real NYC Street Tree Census coordinates + `50,012` road-clear Greenbelt/Parkland woodland trees `>= 4.5 m` outside roads/buildings)
- NYC Streetlights & Signals: `20,910` cobra lamps, `352` historic North Shore Bishop's Crook lamps, `2,402` yellow traffic signal masts, `2,499` countdown pedestrian signals
- NYC Signage, Utilities & Transit Furniture: `7,035` Alternate-Side Parking signs, `1,898` `ONE WAY` + green street blades, `4,895` NYC silver/black fire hydrants, `817` FDR Boardwalk rail sections, `521` MTA S-route bus stops, `139` JCDecaux bus shelters, `423` NYC Parks benches, `421` DSNY wire trash baskets, `370` USPS olive relay boxes, `161` USPS blue mailboxes, `143` FDNY red callboxes, `133` LinkNYC kiosks

### Visually Verified 2024 6-Inch Aerial Audit Overlays (All 4 Inspected)
1. **North Shore (St. George & Stapleton — Ferry Terminal + Civic + NYCHA Hero Zones Protected):** [audit_stgeorge_stapleton.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/renders/island_world_audit/audit_stgeorge_stapleton.png)
2. **Mid-Island (Victory Blvd Commercial Corridor & Clove Lakes Park):** [audit_victory_clove.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/renders/island_world_audit/audit_victory_clove.png)
3. **South Shore (Eltingville Suburban Blocks & Hylan Blvd Retail Strip):** [audit_eltingville_hylan.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/renders/island_world_audit/audit_eltingville_hylan.png)
4. **East Shore (South Beach NYCHA Protected + FDR Boardwalk & Marshland Canopy):** [audit_southbeach_boardwalk.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/renders/island_world_audit/audit_southbeach_boardwalk.png)

---

## 4. Integration Order & Next Step for Live Staging Test

In `atlas-integration`'s staging server profile, ensure resources in this exact order (already emitted by [fragment.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/fragments/atlas-foundation/fragment.json)):
1. Base V3.2 (`si_world_clear`, `si_clean_*`, `si_clean_slod_horizon`, `si_clean_water`, `si_clean_minimap`, `si_navigation`)
2. `ensure atlas_nyc_props` (`20` NYC props + shared `250 KB` YTD)
3. `ensure atlas_si_vernacular` (`16` Staten Island vernacular buildings + shared `1.06 MB` YTD)
4. `ensure atlas_si_streetscape_world` (`358` exact V3.2 `_bldgs` & `_props_0` overrides -> `+0` `MapDataStore` slots, replaces `atlas_v32_mask` automatically!)
5. All 10 Wave 1/2 custom MLO district resources (`atlas_stgeorge`, `atlas_curtis`, `atlas_stapleton`, `atlas_richmond`, `atlas_mariners`, `atlas_southbeach_houses`, `atlas_berry_houses`, `atlas_new_lane`, `atlas_todthill`, `atlas_environment`) + optional 4 Polymorph landmarks
6. Add `ensure chat` (or in-game teleport UI) in `staging_combined.cfg` so `/atlas_tp` works directly in chat as well as F8 console (`atlas_tp ...`).
