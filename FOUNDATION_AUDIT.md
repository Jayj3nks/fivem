# Project Atlas — Staten Island FiveM: Phase 0 Existing Project Audit (`FOUNDATION_AUDIT.md`)

**Date:** 2026-12-13  
**Foundation Worktree:** `geospatial_architectural_foundation_staten_island` (protected baseline tag `atlas-foundation-baseline` at commit `756547efe711a248b56e27eb6918700944525297`)  
**Snapshot ID:** `ATLAS-SNAPSHOT-2026-12-13-V1`

---

## 1. Repository & Active Runtime Discovery

Direct filesystem inspection established **three distinct local repositories** that form the Project Atlas ecosystem. Only the foundation worktree of `fivem` was modified during Phase 0; all other repositories and worktrees were inspected strictly **read-only**.

| Repository / Path | Role | Active Branch / Baseline | Status During Phase 0 |
| :--- | :--- | :--- | :--- |
| `C:\Users\Shadow\Desktop\fivem` (parent of this worktree) | Fifth Boro Qbox FiveM RP server (`FXServer 38435`, `Qbox`, `ox_*`, `NPWD 3.16.0`, `KNB_CAD 0.9.2`, `17` custom `srp_*` modules; live VPS `40.160.39.174:30120`) | `main` (`756547e`) + worktrees `fix_world_conversion_freeze`, `staten_island_world_conversion`, `geospatial_architectural_foundation_staten_island` | **Protected** (`atlas-foundation-baseline` tag created; live VPS and other worktrees untouched) |
| `C:\Users\Shadow\staten-island-fivem` | **Actual FiveM Map Loader & Generator (Project Atlas V3.2)** — full 190-tile Native GTA V Staten Island map booting locally on `127.0.0.1:30130` (`FXServer.exe` PID `12176`, `b3258`) | `native-gta-v2` (`e117bae`) | **Read-Only** (preserved intact, including 4 independent Polymorph landmarks) |
| `C:\Users\Shadow\Desktop\Staten_Island` | Engine-independent GIS source archive & legacy UE5 project (`190` tiles raw NYC GIS, `174` NYC 3D LoD2 shards, `1m` LiDAR DEM, CC0 textures) | Local archive | **Read-Only** (indexed into shared GIS cache without duplicating gigabytes) |

### Which Project Actually Loads in FiveM?
- **Gameplay stack (production VPS `30120`):** `Desktop\fivem` (`100` active resources, Qbox/ox stack on Los Santos).
- **Staten Island total-conversion map (isolated dev `127.0.0.1:30130`):** `C:\Users\Shadow\staten-island-fivem\server\server-data\profiles_native\25_clean_full_island_190.cfg`, loading `si_world_clear`, `si_dev_spawn`, `si_clean_vanilla_refs`, `si_clean_slod_horizon`, 6 district resources (`si_clean_north_shore`, `si_clean_east_shore`, `si_clean_mid_island`, `si_clean_west_shore`, `si_clean_south_shore_east`, `si_clean_south_shore_west`), `si_clean_water`, `si_clean_minimap`, and `si_navigation`.

---

## 2. Existing Map Architecture & Technical Baseline

| Architectural Dimension | Verified Current Implementation (`staten-island-fivem` V3.2) | Phase 0 Foundation Assessment |
| :--- | :--- | :--- |
| **Geographic Projection** | `EPSG:32118` (NAD83 / New York Long Island, SI meters) — exact metric twin of NYC native `EPSG:2263` (`1 ftUS = 1200/3937 m`) | **VALID — PRESERVE.** Zero mirroring (`det = +1.0`), `0.000001 mm` round-trip error. |
| **World Origin** | `EPSG:32118 (287000.0, 45200.0, 0.0)` → FiveM `(0.0, 0.0, 0.0)` (`WGS84 40.5736349, -74.1536295`) | **VALID — LOCKED.** Centers island at `X ∈ [-8609.5, +8424.5]`, `Y ∈ [-8324.9, +8284.2]`. |
| **Lat/Lon Conversion** | `pyproj.Transformer("EPSG:4326", "EPSG:32118", always_xy=True)` | **PRESERVE** and enforce via `atlas_foundation.coords` across all 10 worktrees. |
| **Map Scale & Rotation** | `1.000 m = 1.000 GTA unit`, `0.0°` world rotation (`+X East, +Y North, +Z Up`) | **LOCKED.** No compression; out-of-bounds `.ynd` parcels (`563` buildings outside `±8192 m`) flagged rather than squashed. |
| **Terrain Elevations** | `NAVD88` meters (`0.0 m` = harbor waterline); NYS ITS 2017 `1 m` F32 LiDAR DEM resampled to `4 m` adaptive ground mesh (`-3.63 m` to `+125.66 m` Todt Hill) | **VALID.** Compiled V3.2 `.ybn` vs LiDAR DEM median `|dz| = 2.5 cm` (`0.025 m`) across 12 control points. |
| **GTA V World Relationship** | Original stream-override `si_world_clear` (`24,541` empty RSC7 overrides covering LS + BC + Cayo Perico; preserves 100% vanilla vehicles/peds/props/519 interiors) + `ExpandWorldLimits(±16384)` | **PRESERVE.** Avoids `replace_level_meta` `b3095/b3258` crashes. |
| **Building Generation** | `124,584` buildings substituted via `113` curated vanilla GTA V archetypes (`24` permanent `building_xrefs` + `89` metadata-only `si_clean_vanilla_refs.ytyp` refs) | **KEY MOTIVATION FOR PHASE 0–1:** Generic Los Santos shells lack NYC brick/civic fidelity, irregular NYCHA footprints, and playable MLO interiors. |
| **Road Generation** | Pure NYC Planimetric roadbeds (`i36f-5ih7`), sidewalks (`52n9-sdep`), curbs (`5xvt-8cbk`), driveways, zebra crosswalks baked into 4-layer terrain + `577` native `.ynd` vehicle path sectors (`99.09%` of `19,747` CSCL segments) | **PRESERVE** under `atlas-environment` ownership; audit remaining tree/pole/curb seam defects per tile. |
| **Streaming Architecture** | 6 clean district resources (`190` tiles `1008 m × 1008 m`, `2×2` `504 m` `ORPHANHD` ground quadrants, self-contained local `.ytd`s), `si_clean_slod_horizon` (`6,500 m` SLOD + `5,200` night lights), `si_clean_minimap`, `si_clean_water` (`336` quads) | **PRESERVE.** Lessons learned: never link cross-YMAP HLOD without `<imapDependencies>` and never depend on late-mounted `gtxd.meta`. |
| **Collision Architecture** | Standalone world-space `.ybn` (`BoundComposite` of `2×2` `252 m` BVH cells → `0.38 cm` `int16` precision) listed in `CMapData.physics_dictionaries` with `contentFlags |= 64` | **PRESERVE.** Proven `100%` hit rate (`col=1` across 28-min live drive). |
| **Existing Custom Models** | 4 independent Polymorph landmarks in `resources/[world]`: `si_mlo_st_george_terminal`, `si_ferry_gangways`, `si_ollis_ferry`, `si_mlo_staten_island_mall` (preserved untouched; opt-in profile `26_*`) | **PRESERVE UNTOUCHED.** `atlas-stgeorge` leaves Ferry Terminal (`BIN 5141706`) untouched; `atlas-environment` documents shore-side gangway mismatch without modifying vessel. |
| **Dependencies & Toolchain** | Python `3.11.9` (`staten-island-fivem\.venv`), `pymateria 0.2.1`, `szio 1.4.0`, `rage-cli 0.30.0`, DirectXTex `texconv.exe`, `pyproj 3.7.2`, `shapely 2.2.0`, `trimesh 5.2.5`, `pymeshlab 2025.7`, `Polymorph` (installed), `Git LFS` (installed). **Blender & CodeWalker GUI not currently installed locally.** | Headless `szio`/`pymateria`/`rage-cli` pipeline + `bpy_building_builder.py` + bidirectional CW-XML bridge supports both headless automation and Blender/Sollumz/CodeWalker/Polymorph workflows. |

---

## 3. Identified Performance & Structural Bottlenecks

1. **`MapDataStore` Pool Headroom (`11,639 / 12,000` = `97.0%` full in V3.2):**
   `si_world_clear` consumes `~11,089` YMAP slots, leaving only **`361` free YMAP slots** for ALL custom neighborhood districts, MLOs, and environment packs! Therefore, Phase 1+ neighborhood worktrees MUST consolidate placements into **1–2 YMAPs per district/development** (never 1 YMAP per individual house!) and track `MapDataStore` delta at every integration gate.
2. **Dynamic Hot-Reload Freeze (`RELOAD_MAP_STORE`):**
   Empirical Playtest #1 proved hot-reloading a map resource while `14,730+` `.ybn` files are registered blocks `MainThrd` for `58.7 s` and crashes if torn down concurrently. Rule: never hot-reload map resources during active playtests; keep Polymorph/Blender closed during live FiveM benchmarks.
3. **Total Stream Size (`2.49 GB` in V3.2) & Local Disk Margin (`12.08 GB` free on `C:`):**
   Shared textures (`512px–1024px` BC1/BC3 + mipmaps), instanced building archetypes, and keeping raw GIS archives in the single read-only cache (`C:\Users\Shadow\atlas-gis-cache`) are mandatory.
4. **Legacy `maps.nyc.gov/xyz` Tile Retirement:**
   Live verification during Phase 0 caught that `maps.nyc.gov/xyz/1.0.0/photo/` now serves `"Map Tile Service has moved"` placeholder tiles. Phase 0 upgraded the reference pipeline to **NYS ITS 6-inch 2024 Orthoimagery (`orthos.its.ny.gov`, native `EPSG:32118`, Public Domain)**.
5. **Local Tile Cache Footprint Truncation (28/61 Commissioned BINs Missing Locally):**
   Auditing `Desktop\Staten_Island\datasets\raw\tile_*\buildings.json` revealed 28 of the 61 unique commissioned NYCHA residential BINs were absent from cached tile JSONs. Phase 0 resolved **61/61 residential BINs + 6/6 civic/school targets (71 footprints)** directly from live NYC OTI `5zhs-2jue` and PLUTO `64uk-42ks` and cached them cleanly in `C:\Users\Shadow\atlas-gis-cache\raw\commissioned_targets\`.

---

## 4. Baseline Benchmark Route & Hardware Profile

- **Hardware:** Shadow PC Pro — AMD EPYC 7543P (8 logical CPUs), `28 GB` RAM, NVIDIA RTX A4500 (`19.2 GB` VRAM), NVMe `C:` (`12.08 GB` free), Windows 11.
- **Measured V3.1 Full-Island Playtest Baseline (Playtest #4, 2026-12-13, `28 min`, `0` crashes):** **`120–261 FPS`** driving Clove Rd (`3729, 5202`) → Stapleton (`6309, 6573`) → Grymes Hill/St. George (`5778, 6701`), `col=1` throughout.
- **Locked Integration Benchmark Route:** St. George Ferry Plaza `(6852, 7825)` → Borough Hall / Courthouses `(6550, 7632)` → Curtis High School `(6045, 7990)` → Richmond Terrace & Cassidy-Lafayette `(5620, 7920)` → Stapleton Houses `(6076, 5409)` → Todt Hill Houses `(2880, 3780)` → Berry / South Beach `(6320, 2400)` (cold + warm runs).
