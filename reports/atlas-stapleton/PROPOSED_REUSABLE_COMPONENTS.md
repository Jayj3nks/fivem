# Proposed Reusable Components for Other Project Atlas Worktrees

> Prepared by Worktree 03 (`atlas-stapleton`) for integration review and adoption across sibling NYCHA & mid-rise residential districts (`atlas-richmond`, `atlas-mariners`, `atlas-southbeach`, `atlas-todthill`).

---

## 1. Proposed Component Packages

### A. NYCHA Material, Cutout Fence & Emissive Pipeline (`atlas_stapleton/materials.py`)
- **Shared Dictionary (`atst_shared_arch.ytd` — `476 KB`, 37 textures):**
  - Mipmapped (`texconv -m 0`) `BC1_UNORM` / `BC3_UNORM` DDS pipeline merging CC0 masonry/concrete/grass/asphalt with NYCHA-specific materials:
    - `atst_brick_base` vs `atst_brick_upper` (dark Floor 1 course vs upper red-tan brick)
    - `atst_stair_curtainwall` (red-mullioned glazed stairhall curtain wall)
    - `atst_gallery_mesh`, `atst_picket_fence`, `atst_court_fence` (`cutout.sps` alpha-tested fences & wire-mesh screens)
    - `atst_emissive_fixture` (`emissive.sps` bounded architectural soffits/luminaires avoiding spherical point-light bleed between adjacent buildings)
    - `atst_court_blue`, `atst_court_blacktop`, `atst_hoop_backboard`, `atst_stair_tread`
- **Core Compiler Enhancement:** `_merge_buckets_by_material()` + `build_atst_ybn_from_buckets(..., room_id_by_bucket=...)` lets interior shells emit **1 draw call per material** in `.ydr` while preserving **per-room `RoomID` tags** on triangles in `.ybn`!

### B. Exterior-Gallery + Switchback-Stair Multi-Floor MLO Framework (`atlas_stapleton/mlo_interior.py`)
- Parameterizable via `get_variant_envelope_datum(row)` & `compute_mlo_layout_spec(row)`:
  - Generates 2-level (`8`-room, `9`-portal) MLOs where **Portals 4, 5, 6 open directly onto an open-air Floor 2 exterior gallery (`Room 0`)**!
  - Smooth inclined collision wedges paired with stepped treads (`<= 27°`), doorway threshold floor strips (`0` sill drop), tight per-building `limbo` bounds, and catalog-verified prop `bb_min_z` / hinge alignment (`catalog.sqlite`).
  - Supports swappable Floor 1 institutional presets (`var_mgmt_lobby_apt2` for on-site NYCHA Management Office vs `var_res_1br_2br_std` for residential stack).

### C. Parcel-Clipped Athletic Courts, Paths & Fencing (`atlas_stapleton/site_grounds.py`)
- Reusable RSC7 site archetypes (`<= 25 KB` each):
  - `atst_bball_hoop` (3.05 m regulation gooseneck hoop + backboard)
  - `atst_court_fence_6m` (3.0 m chain-link segment, `cutout.sps`)
  - `atst_picket_fence_4m` (1.12 m black tubular steel NYCHA lawn picket fence, `cutout.sps`)
  - `atst_courtyard_lamp` (4.2 m pedestrian lamp with bounded `emissive.sps` luminaire)
- Reusable `_drape_polygon_to_buckets(...)` helper draping any courtyard walkway / turf polygon directly onto NYS 1m LiDAR DEM while clipping strictly against NYC MapPLUTO parcel boundaries and Socrata `the_geom` `roadbed.json` / `sidewalk.json` (`0.0 m²` encroachment).

### D. Automated Offline Verification Suite (`atlas_stapleton/validator_ext.py`)
- `generate_atst_manifest_ymf(..., --exe GTAV_LEGACY_DIR)`: Ensures `<itypDependencies_2>` resolves without `cutsobjects` dependencies.
- `render_drawable_qc_grid()` & `render_mlo_floor_plan_plot()`: Wraps `rage create` + `rage screenshot --json` + `rage plot` for visual regression checks.
- `verify_building_walkability()`: Vectorized Möller-Trumbore continuous path + headroom + gallery guardrail check over compiled `.ybn`s (pure `numpy` + `pymateria` — zero `rtree` dependency!).
- `verify_cross_instance_isolation()`: Auditing tool checking unique MLO archetypes, zero 3D world-space `limbo` AABB intersections, unique YMAP GUIDs, and unique per-building door locks across sibling instances.

---

## 2. Recommended Integration Promotion Path
Worktree 03 has kept `atlas_foundation/*`, `config/atlas/*`, and sibling worktree files strictly untouched (`WORKTREE_OWNERSHIP.md`). During integration, the Atlas coordinator may promote `materials.py` helpers, `bball_hoop` / `picket_fence_4m` / `court_fence_6m` / `courtyard_lamp` into a shared `atlas_shared_nycha` pack or merge them cleanly into `atlas_foundation` for downstream NYCHA developments.
