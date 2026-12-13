# Project Atlas Phase 0 — Foundation Pilot Test Results (`PILOT_TEST_RESULTS.md`)

**Pilot Building Selected:** **Stapleton Houses — Building 3 (`NYC BIN 5108861`, `27 WARREN STREET / 29 WARREN STREET`, Staten Island NY 10304)**  
**Pilot Status:** **`OFFLINE_CHECKED` (`17/17` validation checks PASSED; `11/11` `rage-cli` RSC7 binaries PASSED; `3/3` 3D renders PASSED; Live FiveM Client Walkthrough `PENDING`)**  
**Disposable Test Resource (Disabled by Default):** [resources/[atlas]/atlas_pilot_stapleton](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/resources/[atlas]/atlas_pilot_stapleton)  
**Machine-Readable Report:** [pilot_test_report.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/pilot_test_report.json)

---

## 1. Measured Geographic & Architectural Inputs (Real NYC GIS Data)

| Attribute | Measured Value | Provenance |
| :--- | :--- | :--- |
| **NYC BIN / BBL** | `BIN 5108861` / `BBL 5005250001` | Live NYC OTI `5zhs-2jue` & PLUTO `64uk-42ks` |
| **Address / Complex** | `27 WARREN STREET / 29 WARREN STREET` (Stapleton Houses Bldg 3) | `Atlas-Worktrees/03-atlas-stapleton/Buildings.csv` |
| **WGS84 / EPSG:32118 / Tile** | `(40.62483, -74.08011)` / `(293076.17, 50609.51)` / `tile_014_015` | Verified inside `atlas-stapleton` polygon |
| **FiveM World Anchor & Yaw** | **`(6076.172, 5409.506, 10.572)`**, Yaw **`+22.445° CCW`** | `atlas_foundation.coords` (`BuildingFrame`) |
| **Measured Dimensions (L × W × H)** | **`108.15 m × 11.98 m × 24.03 m`** (notched irregular NYCHA slab) | True polygon area preserved (`IoU = 1.000`, NOT a box) |
| **Construction Year / Floors** | `1962` / **`8` floors** | NYC PLUTO + NYC OTI |
| **Site Ground Elevation & Slope** | Centroid `10.57 m`, Min corner `10.21 m`, Max corner `11.78 m` (`1.45%` slope) | NYS ITS 1 m LiDAR DEM (NAVD88) |
| **Stepped Foundation Depth** | `1.36 m` drop (`Z = 9.21 m`, `1.00 m` below lowest downhill corner) | Zero floating corners verified |

---

## 2. Exported Pilot Assets & Technical Measurements

| Deliverable Artifact | Triangles / Size | Validation |
| :--- | :--- | :--- |
| `atf_pilot_bin5108861_ext_hd.ydr` (LOD0 Exterior) | `2,465` tris (`240 m` LOD) | `rage-cli` PASS; 6-view 3D render PASS (`0` missing textures) |
| `atf_pilot_bin5108861_ext_lod1.ydr` (LOD1 Exterior) | `139` tris (`650 m` LOD) | `rage-cli` PASS (`-94.4%` vs LOD0) |
| `atf_pilot_bin5108861_ext_lod2.ydr` (SLOD1 Exterior) | `89` tris (`1,800 m` LOD) | `rage-cli` PASS (`-96.4%` vs LOD0); 3D render PASS |
| `atf_pilot_bin5108861_ext_col.ybn` (Exterior World Collision) | `65` BVH tris (with carved doorway!) | `rage-cli` PASS; 5.5 m walk-through raycast `0` blocking hits |
| `atf_pilot_bin5108861_int_shell.ydr` (Playable MLO Interior Shell) | `236` tris (Floor 1 Rooms 1–6) | `rage-cli` PASS; 3D render PASS (`0` missing textures) |
| `atf_pilot_bin5108861_mlo_col.ybn` (MLO Collision + `28.0°` Stair Wedge) | `118` BVH tris | `rage-cli` PASS; lobby floor vertical raycast hit = `True` |
| `atf_shared_arch.ytd` (Shared Architectural TXD) | `779.27 KB` (`19` BC1+mip textures) | `rage-cli` PASS (`0` missing textures) |
| `atf_pilot_bin5108861.ytyp` + `_ext.ymap` + `_milo_.ymap` + `_manifest.ymf` | `7` rooms (`limbo` + 6 playable), `6` portals, `6` MLO entities | `rage-cli` PASS; shell entity `0` hardened onto all 7 rooms |
| Editable Handoff Sources (`cwxml/*.xml` + `source_handoff/*.glb`) | `7` CodeWalker/Sollumz XMLs + `.glb` | Ready for `atlas-stapleton` refinement in Blender/Polymorph |
| **Total Resource Stream Footprint** | **`830.04 KB`** (`max file 779.27 KB`, well under `16 MB` cap) | **PASS** |

### Playable Floor Coverage & Provenance Breakdown
- **Floor 1 (`playable`):** `rm_lobby_entry` (`23.6 m × 4.0 m`), `rm_corridor_main` (`2.42 m` wide), `rm_stairwell_core` (`1.50 m` wide, `28.0°` smooth ramp), `rm_apt_1a_living`, `rm_apt_1a_bedroom`, `rm_apt_1b_studio` — clear ceiling `2.80 m`, exterior lobby door `2.20 m × 2.35 m`, `0` clearance violations, 100% inscribed inside measured exterior shell.
- **Floors 2–8 (`shell`):** Explicitly tracked as exterior architectural shell only (not claimed as playable interiors).

---

## 3. Before-and-After Comparison vs Existing V3.2 Map

| Dimension | Before (Project Atlas V3.2 Baseline) | After (Phase 0 Stapleton Pilot `atlas_pilot_stapleton`) |
| :--- | :--- | :--- |
| **Exterior Fidelity** | Generic vanilla Los Santos rectangular proxy | Exact `108.15 m × 11.98 m` notched 1962 NYCHA Stapleton silhouette (`IoU = 1.000`), 8-story brick + belt courses + windows + rooftop bulkhead + entry canopy |
| **Walkable Interior (MLO)** | None (`0` rooms, `0` portals) | Walkable ground-floor MLO (`7` rooms incl. `limbo`, `6` portals, `28.0°` stair ramp, `5` native GTA interior props by reference) |
| **Hillside Grounding** | `-0.22 m` uniform drop | `-1.36 m` stepped concrete plinth (`1.00 m` below lowest downhill corner) |
| **LOD Streaming** | Single `420 m` vanilla archetype | 3-tier `1800 m` SLOD1 → `650 m` LOD1 → `240 m` HD (`-96.4%` tri drop) |
| **Integration Safety** | N/A | **Disabled by default** in `fragments/atlas-foundation/fragment.json` (`0` conflicts; never double-registers when `atlas-stapleton` ships!) |

---

## 4. Handoff to `atlas-stapleton` & Outstanding Live Runtime Tests
- **Reusable Source Handoff:** `atlas-stapleton` inherits `resources/[atlas]/atlas_pilot_stapleton/source_handoff/atf_pilot_bin5108861.glb`, `cwxml/`, `build_metadata.json`, and `references/atlas-stapleton/BIN_5108861_stapleton_houses_bldg3_pilot/` — and MUST keep `atlas_pilot_stapleton` disabled once production `atst_b03_bin5108861` is built.
- **Outstanding Runtime Verification (`PENDING`):**
  1. Boot isolated local server using [pilot_isolated_server.cfg](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/pilot_isolated_server.cfg) on `127.0.0.1:30132` (with Polymorph/Blender closed).
  2. Connect FiveM client, `/tp 6076.17 5409.51 11.20`, walk around building perimeter, enter/exit Portal 0, inspect stairwell & apartments, test day/sunset/night lighting and distant LOD swap, and record `resmon 1` + FPS telemetry.
- **Unresolved Reference Gaps (Honest Inventory):** Ground-level `elevation_front`, `elevation_rear`, `elevation_left`, `elevation_right`, `oblique_aerial`, and `architectural_details` viewpoints for Building 3 specifically remain `MISSING` in `reference_manifest.json` (2024 6-inch NYS ITS aerial roof ortho + 4 Stapleton development lead photos + `stapleton.pdf` are linked).
