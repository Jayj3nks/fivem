# Project Atlas — Next Worktree Instructions & Handoff (`NEXT_WORKTREE_INSTRUCTIONS.md`)

**Foundation Snapshot ID:** `ATLAS-SNAPSHOT-2026-12-13-V1`  
**Baseline Tag (Pre-Foundation):** `atlas-foundation-baseline` (`756547efe711a248b56e27eb6918700944525297`)  
**Shared Read-Only Cache (Outside Git):** `C:\Users\Shadow\atlas-gis-cache`  
**Extracted Worktree Prompts & References:** `C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees`  
**Authoritative Python Runtime:** `C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe`

---

## 1. Mandatory Preflight for Every Downstream Worktree (`01`–`09`)

Before writing a single file, every worktree session MUST:
1. Run `git rev-parse --show-toplevel`, `git branch --show-current`, `git worktree list`, `git status --short`.
2. Read its assigned `PROMPT.txt` and reference folder in `C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees\<NN>-<worktree>\` (also linked via `WORKTREE_ASSIGNMENT.md` inside each worktree root).
3. Load canonical constants strictly from:
   - [coordinate_system.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/coordinate_system.json) (`atlas_foundation.coords`)
   - [worktree_ownership.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/worktree_ownership.json)
   - [commissioned_targets.gpkg](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/commissioned_targets.gpkg) & `C:\Users\Shadow\atlas-gis-cache\db\staten_island_buildings.gpkg`
4. **Never edit** `server.cfg`, `config/atlas/*`, another worktree's branch/files, or the live OVH VPS (`40.160.39.174:30120`).

---

## 2. Exact Commands to Reproduce & Use Foundation Tools

```powershell
# Activate / invoke canonical Python environment (pymateria 0.2.1, szio 1.4.0, pyproj, shapely, trimesh)
$PY = "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe"

# 1. Verify foundation test suite (5/5 tests)
& $PY -m pytest tests/test_atlas_foundation.py -v

# 2. Validate coordinate system across 12 Staten Island control points
& $PY -m atlas_foundation.validate_coords

# 3. Verify 10-worktree geographic ownership partition (0 overlaps, 0 gaps, 71/71 targets)
& $PY -m atlas_foundation.worktree_registry

# 4. Run 17-check automated validation on your worktree's built FiveM resource
& $PY -c "from pathlib import Path; from atlas_foundation.validator import validate_building_resource; from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH; import json; print(json.dumps(validate_building_resource(Path('resources/[atlas]/atlas_stapleton'), COMMISSIONED_GPKG_PATH, 'atlas-stapleton', 'atst_', '5108861'), indent=2))"

# 5. Merge worktree fragments & check for zero conflicts (atlas-integration)
& $PY -m atlas_foundation.integrate

# 6. Optional Blender headless build (when Blender 4.x+ with Sollumz is installed)
blender --background --python atlas_foundation/blender_pipeline/bpy_building_builder.py -- --gpkg config/atlas/commissioned_targets.gpkg --bin 5108861 --out-dir build/atlas-stapleton/bin5108861 --export-sollumz
```

---

## 3. Per-Worktree Starting Scope & Handoff Notes

| Worktree | Wave | Starting First Vertical Slice | Critical Foundation Notes |
| :--- | :---: | :--- | :--- |
| `09-atlas-integration` | **Wave 1** | Staging harness + baseline route + aggregate 68-target tracker | Never enable `atlas_pilot_stapleton` alongside `atlas_stapleton`; track `MapDataStore` headroom (`361` free slots). |
| `01-atlas-stgeorge` | **Wave 1** | `18 Richmond Terrace` (`BIN 5000064`, BBL `5000070012`) | Keep all 5 civic buildings distinct (`26 Central Ave` = PLUTO `22 Central Ave`, `BINs 5151735/5151736`; `100 Richmond Terr` = `BIN 5000090`). Leave Ferry Terminal (`BIN 5141706`) untouched. |
| `02-atlas-curtis` | **Wave 1** | Principal facade + tower + main lobby of Curtis HS (`BBL 5000220001`) | Multi-wing campus (`BINs 5106483, 5165063, 5166146`); fictional playable school layout only. |
| `03-atlas-stapleton` | **Wave 1** | Adopt pilot source for `BIN 5108861`, ship `atst_`, then reconcile all 6 Stapleton buildings | Exclude temporary `atlas_pilot_stapleton` placement; never double-register `BIN 5108861`. |
| `08-atlas-environment` | **Wave 1** | Ferry-to-Civic route (`tile_015_017`), then Curtis & Stapleton frontages | Inspect shore-side gangway mismatch without modifying ferry vessel/terminal; honor building entrance anchors from `.gpkg`. |
| `04-atlas-richmond` | **Wave 2** | 1 measured building each from Richmond Terrace (`6`) & Cassidy-Lafayette (`4`) | **Reconciliation note:** Cassidy-Lafayette Bldgs 2 & 3 share multi-wing `BIN 5001762` (`BBL 5000710011`, plus ancillary `BIN 5166134`). |
| `05-atlas-mariners` | **Wave 2** | Cluster all 22 Mariners Harbor buildings first; build most frequent cluster type | Max 5 placements per validation batch; zero negative-scale mirroring. |
| `06-atlas-southbeach` | **Wave 2** | South Beach (`8`) → Berry (`8`) → New Lane Area (`1`, `70 New Lane`) | Deliver 3 separately testable resources; do not edit global `water.xml`. |
| `07-atlas-todthill` | **Wave 2** | Start with steepest measured slope among the 7 Todt Hill buildings | Keep floors strictly level with stepped concrete foundations & retaining edges; never tilt residential floors. |

---

## 4. Resumable Task Ledger — Phase 0 (`atlas-foundation`)

| Unit | Status | Key Outputs / Evidence |
| :--- | :---: | :--- |
| 1. Existing project audit & baseline checkpoint | `OFFLINE_CHECKED` | Tag `atlas-foundation-baseline` (`756547e`), `FOUNDATION_AUDIT.md` |
| 2. GIS data acquisition & read-only shared cache | `OFFLINE_CHECKED` | `C:\Users\Shadow\atlas-gis-cache`, `Atlas-Worktrees` extracted, `source_manifest.json`, 61/61 res + 6/6 civic/school live NYC OTI/PLUTO resolved |
| 3. Canonical coordinate system & 12-point validation | `OFFLINE_CHECKED` | `coords.py`, `validate_coords.py`, `0.000001 mm` RT, `2.5 cm` median V3.2 `.ybn` vs DEM |
| 4. Spatial GeoPackage building database | `OFFLINE_CHECKED` | `staten_island_buildings.gpkg` (`114,054` bldgs) + `commissioned_targets.gpkg` (`71` footprints) |
| 5. Visual reference & NYS ITS 2024 6-inch ortho pipeline | `OFFLINE_CHECKED` | `references.py`, visually verified `BIN_5108861_nyc_ortho_2024_z19.png` |
| 6. Blender + headless RSC7/CW-XML asset & MLO framework | `OFFLINE_CHECKED` | `asset_pipeline.py`, `mlo_framework.py`, `blender_pipeline/`, `integrate.py` |
| 7. Automated 17-check validation suite & pytest | `OFFLINE_CHECKED` | `validator.py` (`17/17` PASS), `test_atlas_foundation.py` (`5/5` PASS) |
| 8. Disposable Stapleton pilot (`BIN 5108861`) | `OFFLINE_CHECKED` | `resources/[atlas]/atlas_pilot_stapleton` (`830 KB`, `11/11` rage PASS, `3/3` 3D renders `0` missing textures) |
| 9. Live FiveM client pilot walkthrough (`30132`) | `PENDING` | `config/atlas/pilot_isolated_server.cfg` ready; awaiting interactive FiveM client session |
