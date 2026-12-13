# Project Atlas — Spatial Geographic Building Database (`BUILDING_DATABASE.md`)

**Database Format:** OGC GeoPackage 1.3 (`.gpkg`, SQLite 3.45.1 + R-Tree Spatial Index `rtree_buildings_geom`, `EPSG:32118`)  
**Builder & Calculators:** [building_db.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/building_db.py)  
**Full Island GeoPackage (Shared Cache):** `C:\Users\Shadow\atlas-gis-cache\db\staten_island_buildings.gpkg` (`115.02 MB`, **`114,054`** buildings)  
**Commissioned Targets GeoPackage (Tracked in Git):** [commissioned_targets.gpkg](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/commissioned_targets.gpkg) (`324.0 KB`, **`71`** footprints covering all **62 residential records + 6 multi-wing civic/school targets**)

---

## 1. Database Coverage & Measured Summary

| Metric | Measured Value |
| :--- | ---: |
| **Total Staten Island Buildings Indexed** | **`114,054`** |
| **Commissioned Target Footprints Indexed** | **`71`** (`62` residential CSV records + `9` civic/school wing footprints across `6` targets) |
| **Multi-Roof-Height Buildings (NYC 3D LoD2 `ΔZ > 0.75 m`)** | **`22,631`** |
| **Irregular Footprint / Courtyard / Multi-Wing Buildings Preserved** | **`5,030`** *(zero reduction to rectangular bounding boxes)* |
| **Out-of-Bounds `.ynd` (`|X|` or `|Y| ≥ 8192 m`) Parcels Flagged** | **`563`** *(flagged explicitly for terrain/nav awareness; zero island compression)* |
| **R-Tree Spatial Index Rows (`rtree_buildings_geom`)** | **`114,054`** (full) / **`71`** (commissioned) |

### Building Distribution Across the 7 Neighborhood Worktrees
| Assigned Worktree | Total Island Buildings | Commissioned Footprints | Primary Commissioned Scope |
| :--- | ---: | ---: | :--- |
| `atlas-stgeorge` | `859` | `6` | 5 St. George civic sites (`10`, `18`, `100 Richmond Terr`, `26 Central Ave` [2 wings], `130 Stuyvesant Pl`) |
| `atlas-curtis` | `1,132` | `3` | Curtis High School campus (`BBL 5000220001`: `BIN 5106483`, `5165063`, `5166146`) |
| `atlas-stapleton` | `2,842` | `6` | Stapleton Houses (`6` 8-story brick buildings; `BIN 5108861` is Phase 0 disposable pilot) |
| `atlas-richmond` | `12,217` | `10` | Richmond Terrace Houses (`6`) + Cassidy-Lafayette Houses (`4` records; `BIN 5001762` shared wing flagged) |
| `atlas-mariners` | `58,299` | `22` | Mariners Harbor Houses (`22` buildings) + West Shore / South Shore West |
| `atlas-southbeach` | `18,476` | `17` | South Beach Houses (`8`) + Berry Houses (`8`) + New Lane Area (`1`, `70 New Lane`) |
| `atlas-todthill` | `20,229` | `7` | Todt Hill Houses (`7` steeply sloped hillside buildings) + Clove Lakes / Mid-Island |
| **TOTAL** | **`114,054`** | **`71`** | **100% non-overlapping, exactly 1 worktree per building** |

---

## 2. Schema & Calculated Spatial Metrics (`buildings` table)

Every record preserves its exact irregular `Polygon`/`MultiPolygon` WKB geometry (`geom`, `EPSG:32118`, including interior courtyard rings and multi-wing notches) plus 56 structured columns:

- **Identifiers & Provenance:** `building_uid` (persistent PK), `nyc_bin`, `bbl`, `address`, `building_name`, `development_name`, `is_commissioned_target`, `commissioned_target_id`, `reference_sources` (JSON), `confidence_level`.
- **Elevations & 3D Roof Complexity:** `ground_elevation_m`, `min_corner_ground_z_m`, `max_corner_ground_z_m`, `ground_slope_pct`, `roof_elevation_m`, `height_m`, `roof_min_z_m`, `roof_max_z_m`, `has_multi_roof_heights`, `is_pitched_or_complex`.
- **Classification & Coordinates:** `floor_count`, `architectural_category`, `construction_period`, `year_built`, `wgs84_lat`, `wgs84_lon`, `epsg32118_e_m`, `epsg32118_n_m`, `fivem_x`, `fivem_y`, `fivem_z`, `tile_id`, `out_of_bounds_ynd`.
- **Ownership & Production Tracking:** `assigned_worktree`, `resource_name`, `existing_mesh`, `proposed_mesh`, `interior_status`, `collision_status`, `optimization_status`, `workflow_status` (`RESEARCHED` / `MEASURED` / `BUILT` / `OFFLINE_CHECKED` / `RUNTIME_PASSED` / `BLOCKED`).
- **Automated Spatial Measurements (`calculate_footprint_metrics`):**
  - `avail_width_m`, `avail_depth_m` (oriented minimum bounding rectangle major/minor dimensions)
  - `footprint_area_m2`, `perimeter_m`, `rectangularity`, `has_courtyard_or_wings`
  - `orientation_deg` (primary facade CCW angle from `+X` East)
  - `ground_slope_pct` (corner-to-corner LiDAR DEM slope across footprint)
  - `nearest_neighbor_dist_m`, `nearest_curb_dist_m`, `nearest_sidewalk_dist_m`
  - `avail_placement_space_m2` (3 m setback halo minus neighboring building intersections)
  - `entrance_fivem_x`, `entrance_fivem_y`, `entrance_fivem_z` (computed front entrance anchor facing nearest sidewalk/curb for `atlas-environment` seam coordination)

---

## 3. Commissioned Target Reconciliation Highlights

1. **All 61/61 Unique Residential BINs Matched Live in NYC OTI `5zhs-2jue`:**
   - **Cassidy-Lafayette Houses (`atlas-richmond`):** CSV rows 2 & 3 (`135` & `115 Cassidy Place`) both list `BIN 5001762` (verified multi-wing connected structure on `BBL 5000710011`, alongside ancillary 16 ft `BIN 5166134`). Both records are preserved with explicit `SHARED_BIN_IN_CSV` reconciliation notes so `atlas-richmond` models one unified multi-wing structure without duplicate overlapping meshes.
2. **All 6/6 Civic & School Targets Verified to Exact BBLs & Multi-Wing BINs:**
   - `10 Richmond Terrace` (Borough Hall): `BBL 5000070001`, `BIN 5000063`, 1906, 5 floors
   - `18 Richmond Terrace` (Historic Supreme Courthouse): `BBL 5000070012`, `BIN 5000064`, 1919, 3 floors
   - `100 Richmond Terrace` (Family Court): `BBL 5000090022`, `BIN 5000090`, 1931, 2 floors
   - `26 Central Avenue` (PLUTO `22 Central Ave`, Contemporary Courthouse): `BBL 5000060021`, `BINs 5151735 & 5151736`, 2015, 6 floors
   - `130 Stuyvesant Place` (Costantino Judicial Center): `BBL 5000080070`, `BIN 5000085`, 1965, 9 floors
   - `105 Hamilton Avenue` (PLUTO `105 St Marks Pl`, Curtis High School Campus): `BBL 5000220001`, `BINs 5106483, 5165063, 5166146`, 1904, 3 floors

---

## 4. Query Examples for Downstream Worktrees

```python
import sqlite3
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, from_gpkg_geom_blob

conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
conn.row_factory = sqlite3.Row
rows = conn.execute(
    "SELECT nyc_bin, building_name, avail_width_m, avail_depth_m, height_m, ground_slope_pct "
    "FROM buildings WHERE assigned_worktree = ? ORDER BY ground_slope_pct DESC",
    ("atlas-todthill",),
).fetchall()
```
