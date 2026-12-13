# Project Atlas — Canonical Coordinate System Specification (`COORDINATE_SYSTEM.md`)

**Status:** `LOCKED_CANONICAL` (Preserves Project Atlas V3.2 Transformation — Zero Migration Required)  
**Machine-Readable Config:** [coordinate_system.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/coordinate_system.json)  
**Shared Library:** [coords.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/coords.py)  
**Empirical Report:** [coordinate_validation_report.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/coordinate_validation_report.json)

---

## 1. Authoritative CRS, Origin, Scale & Conventions

Every worktree (`atlas-foundation` through `atlas-integration`) MUST use this single canonical transformation. **Never independently reposition a neighborhood, compress the island, or approximate feet using international feet.**

| Parameter | Canonical Value | Notes |
| :--- | :--- | :--- |
| **Geographic CRS** | `EPSG:4326` (WGS84 lat/lon, degrees) | Input from Socrata GeoJSON, OSM, GPS anchors |
| **NYC Native Projected CRS** | `EPSG:2263` (NAD83 / New York Long Island, **US Survey Feet**) | `1 ftUS = 1200 / 3937 m = 0.3048006096012192 m` |
| **Working Metric CRS** | `EPSG:32118` (NAD83 / New York Long Island, **SI Meters**) | Exact metric twin of `EPSG:2263`; all GeoPackage geometries stored here |
| **Vertical Datum** | `NAVD88` (meters; `0.0 m` = Harbor Sea Level) | NYC OTI `ground_elevation` & `height_roof` are in `ftUS` and MUST convert via `ftus_to_m()` |
| **Locked FiveM World Origin** | `EPSG:32118 (E = 287000.0 m, N = 45200.0 m, Z = 0.0 m)` | Equivalent `EPSG:2263 (941599.167, 148293.667 ftUS)`, `WGS84 (40.5736349, -74.1536295)` |
| **Map Scale** | **`1.000`** (`1.0 m = 1.0 GTA V unit = 1.0 Blender unit`) | True 1:1 metric scale across all 190 tiles |
| **Map Rotation** | **`0.0°`** (`+X = East`, `+Y = North`, `+Z = Up`) | Right-handed Z-up (`det = +1.0`) in both FiveM & Blender |
| **Tile Grid Origin** | `EPSG:32118 (278000.0, 35600.0)`, tile size `1008.0 m` | 190 tiles covering `X ∈ [-8609.5, +8424.5]`, `Y ∈ [-8324.9, +8284.2]` |

### Forward & Inverse Formulas
```text
FiveM_X = +(E_32118 - 287000.0)
FiveM_Y = +(N_32118 -  45200.0)
FiveM_Z = +Z_NAVD88_m
```

### Axis, Quaternion & Precision Rules
1. **glTF / OBJ (Y-up) → FiveM / Blender (Z-up):** `(gx, gy, gz) = (+x, -z, +y)`, matrix determinant **`+1.0`** (pure `+90°` X-rotation; zero mirroring or inverted normals).
2. **CRITICAL GTA V `CEntityDef` Yaw Quaternion Convention:**
   GTA V `CEntityDef.rotation` stores the **conjugate quaternion** for CCW yaw `ψ` around `+Z`:
   `q_gta = (0, 0, -sin(ψ/2), cos(ψ/2))`  
   Compare with standard Blender Z-up quaternion `(w = cos(ψ/2), x = 0, y = 0, z = +sin(ψ/2))`. Always use `yaw_deg_to_gta_entity_quat()` and `gta_entity_quat_to_yaw_deg()` in `atlas_foundation.coords`!
3. **Floating-Point Precision Policy (`BuildingFrame`):**
   - At Staten Island's extreme world extent (`±9,072 m`), 32-bit float ULP reaches `~0.98 mm` (`0.48 mm` measured max at Tottenville).
   - **Rule:** All GIS math & GeoPackage records use `float64`. Every building mesh MUST be modeled in **building-local Blender coordinates (`BuildingFrame`)** centered at `(0, 0, 0)` with `Z = 0.0` at ground floor datum (`< 0.004 mm` float32 precision), and placed at its exact world `(X, Y, Z)` + yaw in `.ymap`!
4. **US Survey Foot vs International Foot Error Audit:**
   Using international feet (`0.3048`) instead of NIST US Survey Feet (`1200/3937`) on NYC `EPSG:2263` coordinates introduces a **`0.5811 m` (58.1 cm) systematic horizontal shift** (`0.574 m` East, `0.090 m` North) at the Staten Island world origin — enough to push facades into sidewalks! Always use `US_SURVEY_FOOT_TO_M`.

---

## 2. 12-Point Distributed Geographic Control Point Validation

Executed via `python -m atlas_foundation.validate_coords` across 12 independently distributed real Staten Island landmarks spanning all shores and elevations (`1.79 m` harbor to `120.61 m` Todt Hill):

### Precision & Residual Summary
| Validation Metric | Measured Result | Status |
| :--- | ---: | :--- |
| **Horizontal Round-Trip Error** (`WGS84 ↔ 2263 ↔ 32118 ↔ FiveM`) | **`0.000001 mm`** (`1 nm`) | **PASS** |
| **Vertical Round-Trip Error** (`NAVD88 m ↔ ftUS ↔ FiveM Z`) | **`0.000000 mm`** | **PASS** |
| **Blender Local `BuildingFrame` Round-Trip Error** | **`0.000000 mm`** | **PASS** |
| **GTA V Conjugate Quaternion Yaw Round-Trip Error** | **`0.000000°`** | **PASS** |
| **Compiled FiveM V3.2 `.ybn` Ground vs 1 m LiDAR DEM (`12/12` hits)** | Median **`0.025 m`** (`2.5 cm`), Mean `0.105 m`, Max `0.440 m` | **PASS** |
| **NYC OTI Footprint `ground_elevation` vs 1 m LiDAR DEM (`12/12`)** | Median **`0.236 m`**, Mean `0.784 m`, Max `2.141 m` *(sloped hillside lots)* | **PASS** |
| **NYC 3D Surveyed LoD2 Ground vs 1 m LiDAR DEM (`10/10`)** | Median **`0.501 m`**, Mean `0.968 m`, Max `2.637 m` *(bluff/pad grading)* | **PASS** |

### Per-Control-Point Table (Expected vs Actual Coordinates & Discrepancies)
| Control Point | Tile | Verified BIN | Expected FiveM `(X, Y)` | LiDAR DEM `Z` (m) | Compiled V3.2 `.ybn` `Z` (m) | `dZ` (YBN − DEM) | NYC 3D Ground `Z` (m) |
| :--- | :--- | :--- | :---: | ---: | ---: | ---: | ---: |
| `cp01_st_george_ferry` | `tile_015_017` | `5141706` | `(6845.41, 7825.76)` | `1.794` | `1.794` | `0.000 m` | `0.213` |
| `cp02_borough_hall` | `tile_015_017` | `5000063` | `(6567.33, 7632.65)` | `19.033` | `19.018` | `-0.015 m` | `16.700` |
| `cp03_curtis_high` | `tile_014_017` | `5000336` | `(6095.56, 7866.27)` | `43.030` | `42.990` | `-0.040 m` | `42.836` |
| `cp04_stapleton_corridor` | `tile_015_015` | `5013201` | `(6592.29, 5952.74)` | `2.314` | `2.309` | `-0.005 m` | `2.168` |
| `cp05_clove_lakes` | `tile_012_014` | `5167150` | `(3733.62, 5118.34)` | `50.247` | `50.289` | `+0.042 m` | — |
| `cp06_silver_lake` | `tile_013_015` | `5167181` | `(4960.91, 6039.96)` | `68.573` | `68.420` | `-0.153 m` | — |
| `cp07_mariners_harbor` | `tile_008_016` | `5027752` | `(-538.12, 6803.12)` | `13.661` | `13.675` | `+0.014 m` | `13.264` |
| `cp08_todt_hill_summit` | `tile_012_012` | `5113189` | `(3593.46, 3284.24)` | `120.608` | `120.620` | `+0.012 m` | `119.002` |
| `cp09_south_beach` | `tile_016_011` | `5162377` | `(7348.77, 1684.92)` | `2.247` | `2.256` | `+0.009 m` | `4.884` |
| `cp10_richmond_town` | `tile_009_009` | `5114334` | `(625.85, -71.37)` | `5.486` | `5.451` | `-0.035 m` | `4.882` |
| `cp11_staten_island_mall` | `tile_007_010` | `5039658` | `(-1076.69, 924.26)` | `11.290` | `11.288` | `-0.002 m` | `11.174` |
| `cp12_tottenville_south` | `tile_001_002` | `5145495` | `(-7671.11, -7103.46)` | `23.289` | `22.849` | `-0.440 m` | `23.220` |

> [!NOTE]
> **Vertical Datum Best Practice:** Use the **NYS ITS 1 m LiDAR DEM (`elevation_m.npy`)** sampled at the building centroid and exterior corners (cross-checked against compiled V3.2 ground `.ybn`) as the authoritative placement elevation, and ALWAYS extend a stepped concrete foundation plinth at least **`1.0 m` below `min_corner_ground_z_m`** on hillside parcels. Never use PLUTO `xcoord`/`ycoord` (tax-lot centroid, median `36.7 m` offset from actual building centroid on multi-building superblocks!) to place buildings — always use NYC OTI `5zhs-2jue` footprint polygons.
