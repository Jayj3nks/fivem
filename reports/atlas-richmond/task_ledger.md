# Project Atlas `atlas-richmond` — Resumable Task Ledger

- **Worktree:** `C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-richmond` (`branch: atlas-richmond`)
- **Base Foundation Commit:** `d8a28250f5b88a40953dd2c7f7f1841cee819b65` (`tag: atlas-foundation-v1.0`, `ATLAS-SNAPSHOT-2026-12-13-V1`)
- **Authoritative Python:** `C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe`

---

## Checkpoint History

### Checkpoint #1 — Research, Ten-Record Audit, Textures YTD & MLO Plans (`MEASURED`)
- **Commit:** `bcf4e2d` (`atlas-richmond`)
- **Source IDs & Evidence:**
  - `commissioned_targets.gpkg` (10 `atlas-richmond` records reconciled across 9 unique physical BINs: `5113004, 5108497, 5108498, 5108499, 5113003, 5108496, 5001763, 5001762, 5001761` plus ancillary `5166134` pavilion & `5146062` garage).
  - NYC 3D LoD2 (`tile_013_017.json`, `tile_014_017.json`), DEM corner samples, `retaining_walls.json`, `roadbed.json`, `sidewalk.json`.
  - V3.2 Clean North Shore stream audit (`si_v3_t013_017_{bldgs,props_0}.ymap`, `si_v3_t014_017_{bldgs,props_0}.ymap`) -> 0 building overlaps, 22 prop exclusions written to `fragments/atlas-richmond/exclusions.json`.
  - NYS ITS 2024 6-inch ortho WMS saved into `references/atlas-richmond/` + verified reference photos (`01-03.jpg` & NYCHA PDFs).
- **Files Created / Modified:**
  - `atlas_richmond/__init__.py`
  - `atlas_richmond/audit_and_refs.py`
  - `atlas_richmond/textures.py`
  - `atlas_richmond/mlo_layouts.py`
  - `references/atlas-richmond/...` (9 BIN reference folders + `site_aerials/`)
  - `reports/atlas-richmond/ten_record_audit.{json,md}`
  - `reports/atlas-richmond/environment_seam_report.{json,md}`
  - `fragments/atlas-richmond/exclusions.json`
- **Commands & Test Results:**
  - `pytest tests/test_atlas_foundation.py -v` -> `5 passed in 1.47s`
  - `python -m atlas_richmond.audit_and_refs` -> `Audit complete: 10 CSV records -> 9 physical BINs`, `St George distance: 689.95 m`, `V3.2 prop conflicts: 22 (11 inside footprints)`
  - `build_atrm_shared_ytd()` + `rage.exe resource info build/atlas-richmond/test_ytd/atrm_shared_arch.ytd` -> `31` DXT1 mipmapped textures, `1,298,141` bytes RSC7 v13 Legacy
  - `build_richmond_mlo_plan()` + `make_mlo_archetype_and_instance()` across all `9` BINs -> all `9/9` passed `valid=True`, `fits_inside_exterior_shell=True`, `all_rooms_reachable=True`, `violations=[]`
- **Defects Caught & Fixed:**
  - Fixed `pymateria.gta5.MloRoomDefinition` attribute (`bounding_box = pymateria.AABB3f(...)` instead of `bb_min/bb_max`) in `atlas_richmond/mlo_layouts.py`.
  - Tightened `rt_terrace_office` (`5113003`) stairwell `x_max` to `-6.16` and lower ramp `y_end` to `lob_y1 - 0.20` so stair fits strictly inside stairwell room with `0.16 m` lobby partition wall.
- **Unit Status Ledger:**
  - `5113004` (`456 RICHMOND TERRACE`, RT B01): `MEASURED`
  - `5108497` (`476 RICHMOND TERRACE`, RT B02): `MEASURED`
  - `5108498` (`61 JERSEY STREET`, RT B03): `MEASURED`
  - `5108499` (`81 JERSEY STREET` + `71 JERSEY` Community Center, RT B04): `MEASURED`
  - `5113003` (`131/121/111 JERSEY STREET`, RT B05): `MEASURED`
  - `5108496` (`151 JERSEY STREET`, RT B06): `MEASURED`
  - `5001763` (`145 CASSIDY PLACE`, CL B01): `MEASURED`
  - `5001762` (`135 & 115 CASSIDY PLACE` + `125` Senior Center, CL B02/B03): `MEASURED`
  - `5001761` (`105 CASSIDY PLACE`, CL B04): `MEASURED`
  - `5166134` (CL Courtyard Pavilion) & `5146062` (RT B07 Garage): `MEASURED`
- **Next Action:** Implement `atlas_richmond/geometry.py` & `atlas_richmond/build_pilots.py`; build & offline-check pilots `RT B01 (5113004)` and `CL B01 (5001763)` in isolated `build/atlas-richmond/pilots/`.

---

### Checkpoint #2 — Isolated Pilot Builds & Side-by-Side Comparison (`OFFLINE_CHECKED` for Pilots `5113004` & `5001763`, `RUNTIME_PASSED: PENDING`)
- **Commit:** `b9f328c` (`atlas-richmond`)
- **Files Created / Modified:**
  - `atlas_richmond/geometry.py`
  - `atlas_richmond/packaging.py`
  - `atlas_richmond/build_pilots.py`
  - `atlas_richmond/textures.py` (refined two-tone brick contrast & russet-tan CL palette)
  - `reports/atlas-richmond/pilot_comparison.{json,md}`
  - `reports/atlas-richmond/pilot_comparison_rt_cl.png`
- **Isolated Pilot Locations (kept separate from accepted placements):**
  - `build/atlas-richmond/pilots/rt_b01/` (`BIN 5113004`, `456 RICHMOND TERRACE`)
  - `build/atlas-richmond/pilots/cl_b01/` (`BIN 5001763`, `145 CASSIDY PLACE`)
- **Commands & Test Results:**
  - `python -m atlas_richmond.build_pilots` -> exit `0`, `"all_pilots_offline_checked": true`
  - `RT B01 (5113004)`: `11/11` RSC7 `rage.exe resource info` valid, Ext Tris `1807/251/195`, Int Tris `312`, Ext Col `87`, Int Col `218`, Doorways Clear=`True`, Rooms Solid Floor=`True`, Missing Textures=`0`, Yaw Err `<0.01°`, `rage.exe screenshot` OK, `rage.exe plot` OK.
  - `CL B01 (5001763)`: `11/11` RSC7 `rage.exe resource info` valid, Ext Tris `1881/465/361`, Int Tris `312`, Ext Col `257`, Int Col `218`, Doorways Clear=`True`, Rooms Solid Floor=`True`, Missing Textures=`0`, Yaw Err `<0.01°`, `rage.exe screenshot` OK, `rage.exe plot` OK.
- **Visual Inspection Decisions Before Scaling:**
  - Lightened `atrm_rt_brick_brown` and `atrm_cl_brick_brown` mortar/diffuse brightness after inspecting `6-view` `rage.exe screenshot` renders so side walls read as warm terracotta/brown rather than dark shadow.
  - Expanded Cassidy-Lafayette exterior fire escape placement condition to `8.5 <= elen <= 22.0` so both serrated wing sides and end bays display black steel fire escapes accurately.
  - Lowered multi-wing interior step-up seam cutoff to `2.95 m` in `geometry.py` so lower 1F wings (`3.10 m`, `4.09 m`, `4.30 m`) join upper towers cleanly with zero gap.
- **Unit Status Updates:**
  - `5113004` (`456 RICHMOND TERRACE`, RT B01): `OFFLINE_CHECKED` *(isolated pilot; Runtime Pending)*
  - `5001763` (`145 CASSIDY PLACE`, CL B01): `OFFLINE_CHECKED` *(isolated pilot; Runtime Pending)*
  - Remaining `7` physical BINs (`5108497, 5108498, 5108499, 5113003, 5108496, 5001762, 5001761`) + `2` ancillary structures (`5166134, 5146062`): `MEASURED` -> scaling next.
- **Next Action:** Create `atlas_richmond/validator.py` & `atlas_richmond/build_developments.py` to build unified production resource `resources/[atlas]/atlas_richmond/` with two independent placement layers (`atrm_richmond_terrace_*` & `atrm_cassidy_lafayette_*`), generate site visual comparison boards, write `fragments/atlas-richmond/`, run `atlas_foundation.integrate`, run `pytest`, and commit final deliverables.

---

### Checkpoint #3 — Production Dual-Development Build, 17-Check Validation & Visual Comparison (`OFFLINE_CHECKED` 10/10 Records, `RUNTIME_PASSED: PENDING`)
- **Files Created / Modified:**
  - `atlas_richmond/validator.py`
  - `atlas_richmond/build_developments.py`
  - `atlas_richmond/audit_and_refs.py` (fixed dynamic inside-footprint exclusion count text)
  - `atlas_richmond/geometry.py` (anchored entry plaza & terraced retaining cheek wall aprons into grade `-1.6 m / -2.2 m`)
  - `atlas_richmond/packaging.py` (added `--region` cropped per-building `rage.exe plot` + LoD2 ancillary loader)
  - `resources/[atlas]/atlas_richmond/` (`fxmanifest.lua`, `ox_doorlock_richmond.json`, `stream/` w/ 1 shared `.ytd`, `atrm_richmond_terrace.{ytyp,ext.ymap,milo_.ymap}`, `atrm_cassidy_lafayette.{ytyp,ext.ymap,milo_.ymap}`, 39 `.ydr`s, 21 `.ybn`s, `_manifest.ymf`; `cwxml/*.xml`; `source_handoff/*.glb`)
  - `fragments/atlas-richmond/{fragment.json,resources.cfg,exclusions.json}`
  - `reports/atlas-richmond/validation_report.{json,md}`, `visual_comparison_richmond_terrace.png`, `visual_comparison_cassidy_lafayette.png`, `renders/`, updated `ten_record_audit.{json,md}`
  - `tests/test_atlas_richmond.py`
- **Commands & Test Results (Executed After Final Code Edit):**
  - `python -m atlas_richmond.audit_and_refs` -> `10 CSV records -> 9 physical BINs`, St George isolation `689.95 m`, `22` V3.2 prop conflicts within `6m` (`11` at `0.0 m`, `18` `< 3.5 m` in `exclusions.json`).
  - `python -m atlas_richmond.build_developments` -> `17/17` validation checks PASS (`68/68` RSC7 `rage.exe resource info` valid), `integration_conflicts: 0`, `stream/` = `1.838 MB` (`max_file = 1.245 MB`, `4` YMAPs, `2` YTYPs, `1` shared YTD), `3` retaining wall segments (`166.4 m`).
  - `pytest tests/test_atlas_foundation.py tests/test_atlas_richmond.py -v` -> **`11 passed in 5.91s`**.
- **Defects Resolved:**
  - Single-MLO `rage.exe plot` region cropping + temp single-instance `.ymap` resolved multi-instance `.milo_.ymap` defaulting to entity 0 on `5108499`, `5113003`, and `5001762` plot generation.
  - Deepened Jersey Street entry plaza apron skirt (`-1.60 m`) & cheek retaining walls (`-2.20 m`) on sloped fronts (`5108498`, `5113003`).
  - Reconciled V3.2 `exclusions.json` filter (`18` props `< 3.5 m` inside `exclusions.json` vs `22` within `6.0 m` in `environment_seam_report.json`).
- **Final Unit Status Ledger:**
  - All `10` CSV commissioned records across `9` physical BINs (`5113004, 5108497, 5108498, 5108499, 5113003, 5108496, 5001763, 5001762 [Bldgs 2+3 unified H-complex], 5001761`) + `2` ancillary structures (`5166134, 5146062`) + surveyed retaining walls: **`OFFLINE_CHECKED`**
  - Live interactive FiveM runtime walkthrough (`approach, entry, stairs, exit, camera clipping, daylight, night, restarts, distant LOD transitions`): **`RUNTIME_PASSED: PENDING`** (blocked offline per single-PC concurrent client rule).
- **How to Reproduce Full Build & Verification:**
  1. `cd C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-richmond`
  2. `C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m atlas_richmond.audit_and_refs`
  3. `C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m atlas_richmond.build_pilots`
  4. `C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m atlas_richmond.build_developments`
  5. `C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe -m pytest tests/test_atlas_foundation.py tests/test_atlas_richmond.py -v`
