# Project Atlas — Staten Island FiveM: Handoff Notes for Next Developer

**Date:** 2026-12-16  
**Worktree / Branch:** `geospatial_architectural_foundation_staten_island` (HEAD prior to this file: `2b19609`)  
**Owner Feedback Driving This Handoff:**
> *"the structure is there but detail is shit and janky"* — after live FiveM playtest at Greenway Dr / 1000 Clove Rd (`12/16/2026 18:55`, `CitizenFX_log_2026-12-16T234531.log`).

Read this entire document before touching code or rebuilding any tiles. The geospatial foundation, coordinate system, GIS databases, staging deduplication, and road/sidewalk corridor pipeline are **solid and reusable** — but the **in-game building streaming, street-level polish, prop quality, and MLO execution have severe defects** that must be fixed on a **single 4-block vertical slice in live FiveM** before ever compiling all 190 tiles again.

---

## 1. What Is SOLID (Keep & Build On)

Do **not** throw away the underlying architecture — these pieces are verified, deterministic, and working in live FiveM:

1. **Authoritative Coordinate System & GIS Databases:**
   - Exact reversible projection (`EPSG:32118` ↔ `WGS84` ↔ FiveM world coords + conjugate quaternion helper `yaw_deg_to_gta_entity_quat`) in [atlas_foundation/coords.py](atlas_foundation/coords.py).
   - Shared read-only GIS cache (`C:\Users\Shadow\atlas-gis-cache\`) containing all **114,054** NYC building footprints + BINs/BBLs/heights (`FULL_GPKG_PATH`), **16,710** CSCL street segments (`STREET_GPKG_PATH`), **14,846** DEP fire hydrants, **4,321** planimetric parking lots, **44** OSM cemeteries, **1,087** traffic signals, **7,822** stops, LiDAR DEM, and 2024 NYC ortho imagery.
2. **Precision Civil-CAD Roadway, 3D Beveled Granite Curb & 5ft×5ft NYC Concrete Sidewalk Ground:**
   - [atlas_foundation/kits/rockstar_ground_textures.py](atlas_foundation/kits/rockstar_ground_textures.py) + [atlas_foundation/kits/rockstar_cad_roads_sidewalks.py](atlas_foundation/kits/rockstar_cad_roads_sidewalks.py) + [atlas_foundation/kits/road_paint_fixer.py](atlas_foundation/kits/road_paint_fixer.py) + [atlas_foundation/kits/ground_surfaces_9layer.py](atlas_foundation/kits/ground_surfaces_9layer.py).
   - Confirmed **live in FiveM** (`12/16/2026` screenshot on Greenway Dr): the 1024px NYC 5ft×5ft concrete sidewalk slabs, 3D beveled granite curbstones, and seamless dark asphalt texture look crisp and clean (and all 6 district `si_v3_gnd_*.ytd` files are `3.476 MB`, well under FiveM's `16 MiB` physical warning threshold).
   - *Caveat:* Needs triangle decimation & road-paint cleanup (see Section 2.3 & 2.4).
3. **1:1 Staten Island Minimap, GPS Street Names & Teleport Menu:**
   - `resources/[atlas]/atlas_si_minimap` (2560×2246 clean isotropic Staten Island street + satellite minimap, `M` key full map).
   - `si_navigation` registers **3,430** real NYC CSCL street names in HUD.
   - `build/atlas-foundation/staging_world_30132/resources/[gameplay]/atlas_teleport_menu` (`/tp`, `/spots`, `/car`).
4. **Proven Working Custom `DLC_ITYP_REQUEST` Resources (These ACTUALLY Render Cleanly In-Game):**
   - All **4 Finished Mega-Landmarks** (in base repo, linked in staging): `si_mlo_st_george_terminal`, `si_ferry_gangways`, `si_ollis_ferry`, `si_mlo_staten_island_mall`.
   - `atlas_mlo_si_911_postcards` (9/11 Postcards Memorial).
   - All **10 Wave 1 & Wave 2 Hero District Packs** (from sibling worktrees, linked in staging): `atlas_environment`, `atlas_stgeorge`, `atlas_curtis`, `atlas_stapleton`, `atlas_richmond` (Jersey St — explicitly liked by user!), `atlas_mariners`, `atlas_southbeach_houses`, `atlas_berry_houses`, `atlas_new_lane`, `atlas_todthill`.
   - `atlas_si_bridges` (4 Staten Island Harbor Bridges + overpasses).
5. **FiveM Engine Safety Infrastructure:**
   - [atlas_foundation/kits/staging_dedup_builder.py](atlas_foundation/kits/staging_dedup_builder.py): enforces `0` duplicate stream filenames across V3.2 base tiles and overrides (`1,884` protected overrides), keeping `MapDataStore` at `11,763 < 12,000` and `MAX_PATH < 260`.
   - [atlas_foundation/kits/a_plus_forensic_audit.py](atlas_foundation/kits/a_plus_forensic_audit.py) + 40-test `pytest` suite (`tests/`).
   - Non-conflicting 10-worktree Git layout (`git worktree list`).

---

## 2. What Is BROKEN, JANKY, or Unfinished (Brutally Honest Post-Mortem)

### 2.1 CRITICAL BUG #1 — Streamed Rockstar `*_strm.ytyp` Buildings Are INVISIBLE In-Game
- **Observed in live FiveM (`12/16/2026 18:55`, Greenway Dr / `1000 Clove Rd`, `pos = 3729.6, 5202.1`):**
  - Standing directly in front of `1000 Clove Rd` (`BIN 5008970`, anchored to `dt1_16_build005` from `downtown_01_metadata_015_strm.ytyp`), there is **NOTHING behind the hedge** — just empty grass and background trees.
- **Two Dead Ends Already Tried (DO NOT REPEAT EITHER):**
  1. **Dead End A (`si_clean_vanilla_refs` / `si_v3_ref_*` renamed archetype aliases):** RAGE `ASSET_TYPE_DRAWABLE` looks up `fwDrawableStore` by `archetype.name + ".ydr"` (ignoring `assetName`). Every renamed `si_v3_ref_*` alias is 100% invisible while its merged `.ybn` collision hull stays solid → invisible walls everywhere. Permanently retired.
  2. **Dead End B (injecting vanilla Los Santos `*_strm.ytyp` names into `atlas_si_streetscape_world/stream/_manifest.ymf` `<imapDependencies_2>`):** Even using exact original Rockstar names (`dt1_16_build005`, `cs6_10_gas_station`, etc.) and exact `*_strm.ytyp` entries in `_manifest.ymf`, live client log `CitizenFX_log_2026-12-16T234531.log` proved:
     - Every working custom resource (`atlas_stgeorge`, `atlas_richmond`, `si_mlo_st_george_terminal`, etc.) logged `loading DLC_ITYP_REQUEST ...` followed by `Fixing manifest-required #typ dependency for dummy/<name>.ityp`.
     - `atlas_si_streetscape_world` and `atlas_si_rockstar_mlos` logged **ZERO** `#typ` dependency mounts (`loading CFX_PSEUDO_CACHE atlas_si_streetscape_world` → `done loading` with no `#typ` resolution!), AND the client stalled with:
       ```
       Warning: LoadObjectsNow took 12000 msec
       Warning: LoadObjectsNow took 7109 msec
       ```
     - **Why:** FiveM does not auto-mount base-game streaming map `*_strm.ytyp` files from arbitrary custom `_manifest.ymf` hash lists when `si_world_clear` has cleared the base Los Santos map (or when `itypDepArray` references vanilla `*_strm` archetypes that are never requested via `DLC_ITYP_REQUEST` / `CONTENT_UNLOCKING` / level packfile). Meanwhile, **permanent GTA V archetypes** (`building_xrefs`: `lf_house_*`, `db_apart_*`, `v_trees`: `prop_tree_*`, `v_fences`, `v_utility`, `v_traffic_lights`) and **custom `DLC_ITYP_REQUEST` resources** DO render reliably!
- **What the Next Dev Must Do:**
  - **Option A (Recommended — Highest Visual Quality, 100% Reliable):** Build genuine, artist-grade custom **Blender + Sollumz `DLC_ITYP_REQUEST`** architectural kits for Staten Island (proper UV-unwrapped PBR brick/limestone/siding facades, recessed window frames with glass & mullions, balconies, parapets, AC units, stoops, storefronts, roof HVAC, and 3-tier LODs + embedded BVH collision) — following the exact proven streaming pipeline of `atlas_richmond` (Jersey St) and `si_mlo_st_george_terminal`. Do **NOT** use crude Python extruded boxes (`atvn_*`) or raw un-retopologized AI Meshy blobs for whole buildings!
  - **Option B (If testing vanilla GTA V streamed buildings at all):** Before touching 190 tiles, create a **1-building test resource** with `dt1_16_build005` right at `(3703, 5178)` and test in live FiveM whether explicit `data_file 'DLC_ITYP_REQUEST' 'downtown_01_metadata_015_strm.ytyp'` (or requesting the vanilla `*_strm.ytyp` via `fxmanifest.lua`) actually loads the drawable + texture dictionary in FiveM `b3258`/`b3889` with zero `LoadObjectsNow` stalls. **Never assume it works without seeing it in FiveM with your own eyes.**

### 2.2 CRITICAL BUG #2 — `atlas_si_rockstar_mlos` (27 Walk-In MLOs) Unverified In-Client & Affected by the Same `#typ` Mount Issue
- `resources/[atlas]/atlas_si_rockstar_mlos` was compiled cleanly offline (`27` MLOs, `139` rooms, `5,000` props, `contentFlags = 73`, `11/11` `physicsDictionaries` verified against `x64h.rpf`, `0` roadbed overlaps, snapped to flat streetfront lots).
- **HOWEVER:** In `CitizenFX_log_2026-12-16T234531.log`, `atlas_si_rockstar_mlos` logged the exact same silent `CFX_PSEUDO_CACHE` load with **ZERO** `#typ` dependency mounts as `atlas_si_streetscape_world`. Because its exteriors rely on vanilla `*_strm.ytyp`s and its interiors rely on vanilla `v_int_*.ytyp`s via `_manifest.ymf` only (without `DLC_ITYP_REQUEST`), they likely fail to appear in-game too.
- **Retired Bare Polymorph Shells (`resources/[atlas]/atlas_mlo_*`):** 22 older Polymorph shells remain on disk (disabled in `staging_world_30132.cfg`) — do **not** re-enable them; they were rejected by the user as unfinished 1-story dark-wooden boxes with bare interiors.
- **What the Next Dev Must Do:**
  - Test one single Rockstar MLO (`z1_victory_247`) with explicit `DLC_ITYP_REQUEST` for `v_int_66.ytyp` + `country_06_metadata_008_strm.ytyp` in live FiveM; if vanilla `v_int_*` interiors do not stream reliably outside Los Santos coordinates, author genuine custom Blender/Sollumz MLOs using the proven working pattern of `si_mlo_st_george_terminal` and `si_mlo_staten_island_mall`.

### 2.3 Janky Street-Level Details Seen Directly in Live Screenshots
1. **Oversized Blocky Privet Hedge (`atlk_nyc_privet_hedge`):**
   - In the `12/16/2026` Greenway Dr screenshot, the custom hedge behind the sidewalk looks like a huge 3m tall flat dark-green rectangular wall with harsh box edges.
   - *Fix:* Remove `atlk_nyc_privet_hedge` from `atlas_si_streetscape_world` / `atlas_si_landmarks_kit` and replace with proper low manicured foliage (`<= 1.1m` high) or clean modeled wrought-iron perimeter fencing + native GTA V shrubs/trees.
2. **Stray / Orphan Road Paint Stripes (`road_paint_fixer.py`):**
   - In the `12/16/2026` Greenway Dr screenshot, a single isolated short white stripe floats awkwardly in the middle of the asphalt right next to the player.
   - *Cause:* `_emit_quad_list` / stop-bar emission creates orphan white stop bars or stub crosswalk lines at minor driveways / T-junction endpoints where there is no real intersection.
   - *Fix:* Restrict stop bars & zebra crosswalks strictly to true signalized/arterial intersections (`rw_type` arterial/collector or OSM traffic signal / stop sign within `15m`) and clip all road markings strictly inside the compiled CAD asphalt ribbon polygon with a `0.4m` inset from curbs.
3. **Curb / Sidewalk / Terrain Edge Transitions & Overpasses:**
   - The CAD 5ft×5ft concrete sidewalks and granite curbs look crisp on straight flat streets, but steep hills and driveway cuts still need proper driveway aprons, curb cuts, and smooth terrain skirts — plus highway overpasses (`atlas_si_bridges`) need real concrete abutments, wing walls, embankments, and bridge railings blended into the surrounding terrain (no abrupt slab drop-offs).
4. **Crude Meshy / Procedural Custom Props:**
   - Several props in `atlas_si_landmarks_kit` and `atlas_nyc_barriers` are raw AI Meshy outputs or simplistic geometry. Audit every prop in-game; replace anything that looks melted or low-poly with either native permanent GTA V props (`v_utility`, `v_fences`, `v_traffic_lights`, `v_rubbish`, `v_construction`) or clean hand-modeled Blender assets.
5. **Stale Welcome Message in `atlas_teleport_menu/client.lua`:**
   - Still prints `"Zero-Collision Full Meshy Build..."` in chat on spawn — update it when rebuilding.

### 2.4 Performance Bottleneck Found in Live Perf Log (`235 FPS → 44.9 FPS`)
- From `CitizenFX_log_2026-12-16T234531.log`:
  - At spawn (`3729.6, 5202.1`): **`161–235 FPS`** (`avgMs = 4.25–6.21ms`).
  - Moving ~350m southeast to Clove Rd / Victory Blvd (`4063.5, 4968.4`): FPS degraded progressively to **`44.9 FPS`** (`avgMs = 22.26ms`, `maxMs = 66.7ms`)!
- **Root Causes to Fix:**
  1. `rockstar_cad_roads_sidewalks.py` generated **`9.25M` curb tris + `6.18M` sidewalk tris** across 760 quadrants (`~20,000+` tris per 500m quadrant at HIGH LOD with no MED/LOW/VLOD ground LOD chain and minimal polyline simplification). Decimate straight curb/sidewalk runs (`simplify(0.12)` on straight segments, keep tight arcs ONLY on `r = 3.0m` intersection corners) to cut CAD ground triangle count by **60–75%** with zero visual loss!
  2. `LoadObjectsNow took 12000 msec` / `7109 msec` on join — caused by unresolved `_manifest.ymf` `*_strm.ytyp` dependencies stalling `CMapDataStore` streaming retries. Removing broken `*_strm.ytyp` refs will immediately eliminate this join freeze and frame-time stutter.
  3. Notice FiveM client ran `b3889_GTAProce` even though server set `sv_enforceGameBuild 3258` (expected on FiveM Canary/newer builds, but keep testing on the exact client build the user launches).

### 2.5 Critical Process Mistake to Never Repeat: Offline PyVista QA ≠ FiveM Runtime Proof
- [atlas_foundation/kits/eye_level_3d_qa_renderer.py](atlas_foundation/kits/eye_level_3d_qa_renderer.py) rendered `1000 Clove Rd` (`dt1_16_build005`) and all 4 MLOs cleanly **because PyVista reads local `.npz` collision caches directly**, completely bypassing FiveM's `fwMapTypesStore` / `CMapDataStore` streaming engine!
- **HARD RULE FOR NEXT DEV:** Offline Python/PyVista renders are useful ONLY for checking geometric alignment (roadbed overlap, Z elevation, orientation). They **NEVER** prove an archetype will actually stream and appear in FiveM. Always verify every new archetype, YTYP, MLO, and texture **inside the live FiveM client on a small vertical slice FIRST** before scaling to 190 tiles.

---

## 3. Repository, Worktrees, Caches & Tooling Reference

| Component | Path | Notes |
|---|---|---|
| **Active Worktree** | `C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\geospatial_architectural_foundation_staten_island` | Branch `geospatial_architectural_foundation_staten_island`. Do **not** touch `main` or `git push`. |
| **Read-Only Base Repo** | `C:\Users\Shadow\staten-island-fivem` | **READ-ONLY.** Holds `.venv\Scripts\python.exe`, `tools\rage.exe`, `tools\keys\`, `server\fxserver\FXServer.exe`, V3.2 base tiles, and `build\native_col_cache\`. |
| **Shared GIS Cache** | `C:\Users\Shadow\atlas-gis-cache` | Read-only NYC footprints, CSCL streets, DEP hydrants, planimetric parking/roadbed, OSM POIs, 2024 orthos, DEM. |
| **CC0 PBR Textures** | `C:\Users\Shadow\Desktop\Staten_Island\assets\cc0\textures` | Legitimate 2K CC0 textures used by `rockstar_ground_textures.py`. |
| **Staging Server** | `build/atlas-foundation/staging_world_30132/` | `staging_world_30132.cfg` on `127.0.0.1:30132`. Run `python -m atlas_foundation.kits.staging_dedup_builder` after any stream change to guarantee `0` duplicate stream files. |
| **Sibling Worktrees (10)** | `C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-*` | `atlas-foundation`, `atlas-stgeorge`, `atlas-curtis`, `atlas-stapleton`, `atlas-richmond`, `atlas-mariners`, `atlas-southbeach`, `atlas-todthill`, `atlas-environment`, `atlas-integration`. Do not overwrite their branches. |
| **Live Client Logs** | `%LocalAppData%\FiveM\FiveM.app\logs\CitizenFX_log_*.log` | Always read the latest log after every playtest — it shows exact `DLC_ITYP_REQUEST`, `LoadObjectsNow`, `[StatenIsland][PERF]` FPS/frame-time, and streaming failures. |

### Hard Engine Invariants (Enforced by `pytest tests -v`)
- `MapDataStore` total YMAPs in staging `< 12,000` (currently `11,763`, `237` slots headroom).
- `0` duplicate stream filenames across all staging resources (`staging_dedup_builder.py`).
- Every `.ytd` `< 5.5 MB` on disk (`< 16 MiB` physical in FXServer — `0` memory warnings).
- `MAX_ENTITIES_PER_YMAP <= 3,400` (prevents `pymateria` RSC7 multi-page null-pointer corruption).
- Every staging path `< 260` characters (Windows `MAX_PATH`).
- **Never** copy or redistribute Rockstar `.ydr`/`.ytd`/`.ybn`/`.ytyp`/`.rpf` binaries.
- **Never** list GTA V permanent ITYPs (`building_xrefs`, `v_trees`, `v_fences`, `v_utility`, etc.) in custom `_manifest.ymf` `<imapDependencies_2>`.

### Quick Commands
```powershell
# Canonical Python
$PY = "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe"

# Run regression test suite (currently 40/40 passing)
& $PY -m pytest tests -v

# Rebuild staging deduplication (mandatory after changing any stream file)
& $PY -m atlas_foundation.kits.staging_dedup_builder

# Run full 190-tile forensic audit
& $PY -m atlas_foundation.kits.a_plus_forensic_audit

# Launch local staging FXServer on 127.0.0.1:30132
Set-Location "build\atlas-foundation\staging_world_30132"
& "C:\Users\Shadow\staten-island-fivem\server\fxserver\FXServer.exe" +set sv_enforceGameBuild 3258 +exec staging_world_30132.cfg
```

---

## 4. Recommended Reset Plan for the Next Developer

Stop mass-generating 190 tiles until **ONE 4-block vertical slice** passes live FiveM visual inspection at GTA V quality:

1. **Step 1 — Fix Building Streaming on 1 Tile (`t012_014` — Clove Rd & Victory Blvd) and Verify Live in FiveM:**
   - First verify in live FiveM why `dt1_16_build005` didn't render: test adding explicit `DLC_ITYP_REQUEST` vs replacing with genuinely modeled custom Blender/Sollumz `DLC_ITYP_REQUEST` NYC architectural packs (matching `atlas_richmond` / `si_mlo_st_george_terminal` quality).
   - **Rule:** Do NOT place a single building archetype across 190 tiles until you have stood in front of it in FiveM, confirmed it renders crisply with textures & lighting, walked around its collision with zero invisible walls, and verified `0` `LoadObjectsNow` stalls in `CitizenFX_log_*.log`.
2. **Step 2 — Clean Up Street-Level Jank on That Same 4-Block Slice:**
   - Strip `atlk_nyc_privet_hedge` and replace with proper low foliage / clean iron fencing.
   - Fix `road_paint_fixer.py` to remove orphan/stray white lines at non-intersection junctions.
   - Decimate straight-segment CAD curb/sidewalk vertex density in `rockstar_cad_roads_sidewalks.py` and add ground LODs to keep Clove Rd / Victory Blvd locked above `100+ FPS`.
   - Polish street furniture (hydrants, NYC lamp posts, traffic signals, bus shelters, trash bins, street signs) using clean native permanent GTA V props + verified high-quality custom models with proper curb setbacks.
3. **Step 3 — Deliver Real Playable Interiors That Actually Work In-Game:**
   - Verify whether vanilla Rockstar MLOs (`v_shop_247`, `v_genbank`, `v_carmod3`, `v_michael`) can be reliably mounted via explicit `DLC_ITYP_REQUEST` on Staten Island coordinates — OR commit to hand-finished Blender/Sollumz MLOs modeled on the working `si_mlo_st_george_terminal` and `si_mlo_staten_island_mall` resources.
   - Delete or archive the 22 disabled bare wooden `atlas_mlo_*` prototypes once replaced.
4. **Step 4 — Get Explicit Live Playtest Sign-Off on the 4-Block Slice, THEN Scale Out:**
   - Only after the owner walks/drives the 4-block Clove Rd / Victory Blvd vertical slice in live FiveM and agrees it looks and feels like a genuine GTA V expansion should the pipeline roll out across the remaining 189 tiles and neighborhood worktrees.
