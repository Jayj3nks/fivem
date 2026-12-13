# Project Atlas `atlas-richmond` — Resumable Task Ledger

- **Worktree:** `C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-richmond` (`branch: atlas-richmond`)
- **Base Foundation Commit:** `d8a28250f5b88a40953dd2c7f7f1841cee819b65` (`tag: atlas-foundation-v1.0`, `ATLAS-SNAPSHOT-2026-12-13-V1`)
- **Authoritative Python:** `C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe`

---

## Checkpoint History

### Checkpoint #1 — Research, Ten-Record Audit, Textures YTD & MLO Plans (`MEASURED`)
- **Commit:** *(pending local commit after writing ledger — updated on next ledger checkpoint)*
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
