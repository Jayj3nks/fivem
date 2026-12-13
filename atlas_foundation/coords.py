"""Project Atlas Phase 0 — Authoritative Coordinate System & Transformation Toolkit.

Preserves the exact 1:1 metric transformation locked by Project Atlas V3.2 (`staten-island-fivem`):
  - Geographic CRS:        EPSG:4326  (WGS84 latitude / longitude, degrees)
  - NYC Native CRS:        EPSG:2263  (NAD83 / New York Long Island, US Survey Feet)
  - Working Metric CRS:    EPSG:32118 (NAD83 / New York Long Island, SI meters)
  - Web Tile CRS:          EPSG:3857  (WGS84 / Pseudo-Mercator, used by maps.nyc.gov/tiles)
  - Vertical Datum:        NAVD88     (meters; 0.0 m = Harbor Sea Level)
  - Locked FiveM Origin:   EPSG:32118 (E=287000.0, N=45200.0, Z=0.0) -> FiveM (0.0, 0.0, 0.0)
  - Scale & Rotation:      1.000 m = 1.000 GTA unit = 1.000 Blender unit; 0.0 deg rotation; det = +1.0
  - Axis Conventions:      Right-handed Z-up (+X = East, +Y = North, +Z = Up) in both FiveM & Blender.
                           glTF / OBJ right-handed Y-up (+X East, +Y Up, +Z South) maps via
                           (gx, gy, gz) = (+x, -z, +y) with det = +1.0 (zero mirroring).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from pyproj import Transformer

# Exact constants (US Survey Foot per NIST / NYC EPSG:2263 definition)
US_SURVEY_FOOT_TO_M: float = 1200.0 / 3937.0  # 0.3048006096012192
INTL_FOOT_TO_M: float = 0.3048

# Locked Project Atlas FiveM World Origin in EPSG:32118 (meters)
FIVEM_ORIGIN_E_M: float = 287000.0
FIVEM_ORIGIN_N_M: float = 45200.0
FIVEM_ORIGIN_Z_M: float = 0.0
WORLD_SCALE: float = 1.0
WORLD_ROTATION_DEG: float = 0.0

# 190-Tile Grid Origin in EPSG:32118 (meters)
GRID_ORIGIN_E_M: float = 278000.0
GRID_ORIGIN_N_M: float = 35600.0
TILE_SIZE_M: float = 1008.0

# Legacy UE5 origin in Desktop/Staten_Island (read-only reference interoperability)
UE_ORIGIN_E_M: float = 290096.0
UE_ORIGIN_N_M: float = 49712.0

# Cached pyproj transformers (always_xy=True -> (lon, lat) / (E, N))
_T_4326_TO_32118 = Transformer.from_crs("EPSG:4326", "EPSG:32118", always_xy=True)
_T_32118_TO_4326 = Transformer.from_crs("EPSG:32118", "EPSG:4326", always_xy=True)
_T_4326_TO_2263 = Transformer.from_crs("EPSG:4326", "EPSG:2263", always_xy=True)
_T_2263_TO_32118 = Transformer.from_crs("EPSG:2263", "EPSG:32118", always_xy=True)
_T_32118_TO_2263 = Transformer.from_crs("EPSG:32118", "EPSG:2263", always_xy=True)
_T_4326_TO_3857 = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
_T_3857_TO_4326 = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)


def ftus_to_m(feet_us: float) -> float:
    return float(feet_us) * US_SURVEY_FOOT_TO_M


def m_to_ftus(meters: float) -> float:
    return float(meters) / US_SURVEY_FOOT_TO_M


def wgs84_to_epsg32118(lat: float, lon: float, z_m: float = 0.0) -> tuple[float, float, float]:
    """Convert WGS84 (lat, lon, NAVD88 z_m) -> EPSG:32118 (E_m, N_m, z_m)."""
    e_m, n_m = _T_4326_TO_32118.transform(float(lon), float(lat))
    return (float(e_m), float(n_m), float(z_m))


def epsg32118_to_wgs84(e_m: float, n_m: float, z_m: float = 0.0) -> tuple[float, float, float]:
    """Convert EPSG:32118 (E_m, N_m, NAVD88 z_m) -> WGS84 (lat, lon, z_m)."""
    lon, lat = _T_32118_TO_4326.transform(float(e_m), float(n_m))
    return (float(lat), float(lon), float(z_m))


def epsg2263_to_epsg32118(x_ftus: float, y_ftus: float, z_ftus: float = 0.0) -> tuple[float, float, float]:
    """Convert NYC native EPSG:2263 (X_ftUS, Y_ftUS, NAVD88 Z_ftUS) -> EPSG:32118 meters."""
    e_m, n_m = _T_2263_TO_32118.transform(float(x_ftus), float(y_ftus))
    return (float(e_m), float(n_m), ftus_to_m(z_ftus))


def epsg32118_to_epsg2263(e_m: float, n_m: float, z_m: float = 0.0) -> tuple[float, float, float]:
    """Convert EPSG:32118 meters -> NYC native EPSG:2263 (X_ftUS, Y_ftUS, NAVD88 Z_ftUS)."""
    x_ft, y_ft = _T_32118_TO_2263.transform(float(e_m), float(n_m))
    return (float(x_ft), float(y_ft), m_to_ftus(z_m))


def epsg32118_to_fivem(e_m: float, n_m: float, z_m: float = 0.0) -> tuple[float, float, float]:
    """Convert EPSG:32118 (E_m, N_m, NAVD88 z_m) -> FiveM / GTA V world (X, Y, Z) meters."""
    gx = (float(e_m) - FIVEM_ORIGIN_E_M) * WORLD_SCALE
    gy = (float(n_m) - FIVEM_ORIGIN_N_M) * WORLD_SCALE
    gz = (float(z_m) - FIVEM_ORIGIN_Z_M) * WORLD_SCALE
    return (gx, gy, gz)


def fivem_to_epsg32118(gx: float, gy: float, gz: float = 0.0) -> tuple[float, float, float]:
    """Convert FiveM / GTA V world (X, Y, Z) meters -> EPSG:32118 (E_m, N_m, NAVD88 z_m)."""
    e_m = FIVEM_ORIGIN_E_M + float(gx) / WORLD_SCALE
    n_m = FIVEM_ORIGIN_N_M + float(gy) / WORLD_SCALE
    z_m = FIVEM_ORIGIN_Z_M + float(gz) / WORLD_SCALE
    return (e_m, n_m, z_m)


def wgs84_to_fivem(lat: float, lon: float, z_m: float = 0.0) -> tuple[float, float, float]:
    """Convert WGS84 (lat, lon, NAVD88 z_m) -> FiveM world (X, Y, Z) meters."""
    e_m, n_m, z_m = wgs84_to_epsg32118(lat, lon, z_m)
    return epsg32118_to_fivem(e_m, n_m, z_m)


def fivem_to_wgs84(gx: float, gy: float, gz: float = 0.0) -> tuple[float, float, float]:
    """Convert FiveM world (X, Y, Z) meters -> WGS84 (lat, lon, NAVD88 z_m)."""
    e_m, n_m, z_m = fivem_to_epsg32118(gx, gy, gz)
    return epsg32118_to_wgs84(e_m, n_m, z_m)


@dataclass(frozen=True)
class BuildingFrame:
    """Building-local right-handed Z-up frame (meters) anchored in FiveM world space."""

    origin_x: float
    origin_y: float
    origin_z: float
    yaw_ccw_deg: float = 0.0

    @property
    def origin(self) -> tuple[float, float, float]:
        return (self.origin_x, self.origin_y, self.origin_z)


def wgs84_to_epsg2263(lat: float, lon: float) -> tuple[float, float]:
    """Convert WGS84 (lat, lon) -> NYC native EPSG:2263 (X_ftUS, Y_ftUS)."""
    x_ft, y_ft = _T_4326_TO_2263.transform(float(lon), float(lat))
    return (float(x_ft), float(y_ft))


def epsg2263_to_fivem(x_ftus: float, y_ftus: float, z_ftus: float = 0.0) -> tuple[float, float, float]:
    """Convert NYC native EPSG:2263 (X_ftUS, Y_ftUS, NAVD88 Z_ftUS) -> FiveM world meters."""
    e_m, n_m, z_m = epsg2263_to_epsg32118(x_ftus, y_ftus, z_ftus)
    return epsg32118_to_fivem(e_m, n_m, z_m)


def fivem_to_epsg2263(gx: float, gy: float, gz: float = 0.0) -> tuple[float, float, float]:
    """Convert FiveM world meters -> NYC native EPSG:2263 (X_ftUS, Y_ftUS, NAVD88 Z_ftUS)."""
    e_m, n_m, z_m = fivem_to_epsg32118(gx, gy, gz)
    return epsg32118_to_epsg2263(e_m, n_m, z_m)


def fivem_to_blender_local(
    wx: float,
    wy: float,
    wz: float,
    anchor_fivem: tuple[float, float, float] | BuildingFrame,
    heading_deg_ccw: float = 0.0,
) -> tuple[float, float, float]:
    """Convert FiveM world coords to building-local Blender Z-up meters (eliminates float32 jitter).

    Accepts either a `BuildingFrame` or `(anchor_fivem, heading_deg_ccw)`.
    """
    if isinstance(anchor_fivem, BuildingFrame):
        ox, oy, oz = anchor_fivem.origin
        yaw = anchor_fivem.yaw_ccw_deg
    else:
        ox, oy, oz = float(anchor_fivem[0]), float(anchor_fivem[1]), float(anchor_fivem[2])
        yaw = float(heading_deg_ccw)
    dx = float(wx) - ox
    dy = float(wy) - oy
    dz = float(wz) - oz
    if abs(yaw) < 1e-12:
        return (dx, dy, dz)
    r = math.radians(-yaw)
    c, s = math.cos(r), math.sin(r)
    return (dx * c - dy * s, dx * s + dy * c, dz)


def blender_local_to_fivem(
    lx: float,
    ly: float,
    lz: float,
    anchor_fivem: tuple[float, float, float] | BuildingFrame,
    heading_deg_ccw: float = 0.0,
) -> tuple[float, float, float]:
    """Inverse of `fivem_to_blender_local`: local Blender Z-up meters -> FiveM world meters."""
    if isinstance(anchor_fivem, BuildingFrame):
        ox, oy, oz = anchor_fivem.origin
        yaw = anchor_fivem.yaw_ccw_deg
    else:
        ox, oy, oz = float(anchor_fivem[0]), float(anchor_fivem[1]), float(anchor_fivem[2])
        yaw = float(heading_deg_ccw)
    if abs(yaw) < 1e-12:
        return (ox + float(lx), oy + float(ly), oz + float(lz))
    r = math.radians(yaw)
    c, s = math.cos(r), math.sin(r)
    wx = ox + (float(lx) * c - float(ly) * s)
    wy = oy + (float(lx) * s + float(ly) * c)
    wz = oz + float(lz)
    return (wx, wy, wz)


def yaw_deg_to_gta_entity_quat(yaw_deg_ccw: float) -> tuple[float, float, float, float]:
    """Return GTA V `CEntityDef` rotation quaternion `(qx, qy, qz, qw)` for CCW yaw around +Z.

    CRITICAL RAGE CONVENTION: GTA V `CEntityDef` stores the CONJUGATE quaternion for Z-axis yaw:
    `(0, 0, -sin(yaw/2), cos(yaw/2))`. Compare with Blender's standard `(w=cos(yaw/2), x=0, y=0, z=+sin(yaw/2))`.
    """
    half = math.radians(float(yaw_deg_ccw)) * 0.5
    return (0.0, 0.0, -math.sin(half), math.cos(half))


def gta_entity_quat_to_yaw_deg(qx: float, qy: float, qz: float, qw: float) -> float:
    """Inverse of `yaw_deg_to_gta_entity_quat` -> CCW yaw in degrees [-180, 180)."""
    # Conjugate back (+qz -> -qz)
    yaw = math.degrees(2.0 * math.atan2(-float(qz), float(qw)))
    while yaw >= 180.0:
        yaw -= 360.0
    while yaw < -180.0:
        yaw += 360.0
    return yaw


yaw_ccw_deg_to_gta_entity_quat = yaw_deg_to_gta_entity_quat
gta_entity_quat_to_yaw_ccw_deg = gta_entity_quat_to_yaw_deg


def gltf_to_gta_xyz(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Pure +90 deg X rotation (det = +1.0) from glTF Y-up to GTA/Blender Z-up."""
    return (float(x), -float(z), float(y))


def epsg32118_to_tile_id(e_m: float, n_m: float) -> tuple[str, int, int]:
    tx = int(math.floor((float(e_m) - GRID_ORIGIN_E_M) / TILE_SIZE_M))
    ty = int(math.floor((float(n_m) - GRID_ORIGIN_N_M) / TILE_SIZE_M))
    return (f"tile_{tx:03d}_{ty:03d}", tx, ty)


def tile_id_from_epsg32118(e_m: float, n_m: float) -> str:
    return epsg32118_to_tile_id(e_m, n_m)[0]


def tile_id_bounds_epsg32118(tx: int, ty: int) -> tuple[float, float, float, float]:
    min_e = GRID_ORIGIN_E_M + int(tx) * TILE_SIZE_M
    min_n = GRID_ORIGIN_N_M + int(ty) * TILE_SIZE_M
    return (min_e, min_n, min_e + TILE_SIZE_M, min_n + TILE_SIZE_M)


def tile_bounds_epsg32118(tile_id: str) -> tuple[float, float, float, float]:
    parts = tile_id.split("_")
    return tile_id_bounds_epsg32118(int(parts[1]), int(parts[2]))


def sample_dem_elevation_m(e_m: float, n_m: float, generated_tiles_dir: Path | None = None) -> float | None:
    """Bilinearly sample the authoritative 1m/2m Staten Island NAVD88 LiDAR DEM (`elevation_m.npy`)."""
    tiles_dir = generated_tiles_dir or Path(r"C:\Users\Shadow\Desktop\Staten_Island\generated\tiles")
    tid = tile_id_from_epsg32118(e_m, n_m)
    npy_path = tiles_dir / tid / "terrain" / "elevation_m.npy"
    if not npy_path.exists():
        return None
    min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tid)
    arr = np.load(str(npy_path), mmap_mode="r")
    rows, cols = arr.shape
    fx = np.clip((e_m - min_e) / TILE_SIZE_M * (cols - 1), 0.0, cols - 1.0)
    fy = np.clip((max_n - n_m) / TILE_SIZE_M * (rows - 1), 0.0, rows - 1.0)
    c0, r0 = int(math.floor(fx)), int(math.floor(fy))
    c1, r1 = min(c0 + 1, cols - 1), min(r0 + 1, rows - 1)
    dx, dy = fx - c0, fy - r0
    z00, z10 = float(arr[r0, c0]), float(arr[r0, c1])
    z01, z11 = float(arr[r1, c0]), float(arr[r1, c1])
    return (
        z00 * (1 - dx) * (1 - dy)
        + z10 * dx * (1 - dy)
        + z01 * (1 - dx) * dy
        + z11 * dx * dy
    )


# 12 independently verified Staten Island geographic control points spanning all shores & elevations
# Includes real NYC BINs / PLUTO BBLs so we can cross-check against NYC OTI footprints, PLUTO EPSG:2263,
# NYS LiDAR DEM, NYC Planimetrics Spot Elevations, and existing FiveM V3.2 map coordinates!
CONTROL_POINTS: list[dict[str, Any]] = [
    {
        "cp_id": "CP01_ST_GEORGE_FERRY",
        "name": "St. George Staten Island Ferry Terminal",
        "neighborhood": "St. George (North Shore)",
        "bin": "5141706",
        "wgs84_lat": 40.64370,
        "wgs84_lon": -74.07360,
        "expected_tile": "tile_015_017",
    },
    {
        "cp_id": "CP02_BOROUGH_HALL",
        "name": "Staten Island Borough Hall (10 Richmond Terrace)",
        "neighborhood": "St. George (North Shore)",
        "bin": "5000063",
        "wgs84_lat": 40.64234,
        "wgs84_lon": -74.07625,
        "expected_tile": "tile_015_017",
    },
    {
        "cp_id": "CP03_CURTIS_HS",
        "name": "Curtis High School (105 Hamilton Ave)",
        "neighborhood": "St. George / New Brighton",
        "bin": "5000370",
        "wgs84_lat": 40.64480,
        "wgs84_lon": -74.08150,
        "expected_tile": "tile_014_017",
    },
    {
        "cp_id": "CP04_STAPLETON_WATERFRONT",
        "name": "Stapleton SIR Station / Bay St Corridor",
        "neighborhood": "Stapleton (East/North Shore)",
        "bin": None,
        "wgs84_lat": 40.62791,
        "wgs84_lon": -74.07516,
        "expected_tile": "tile_015_015",
    },
    {
        "cp_id": "CP05_CLOVE_LAKES",
        "name": "Clove Lakes Park & Clove Rd (Atlas PoC Anchor)",
        "neighborhood": "West Brighton / Clove Lakes",
        "bin": None,
        "wgs84_lat": 40.61880,
        "wgs84_lon": -74.11110,
        "expected_tile": "tile_012_014",
    },
    {
        "cp_id": "CP06_MARINERS_HARBOR",
        "name": "Mariners Harbor Houses / Brabant St",
        "neighborhood": "Mariners Harbor (Northwest Shore)",
        "bin": None,
        "wgs84_lat": 40.63170,
        "wgs84_lon": -74.16140,
        "expected_tile": "tile_008_015",
    },
    {
        "cp_id": "CP07_TODT_HILL_SUMMIT",
        "name": "Todt Hill Highest Point (Ocean Terrace / Todt Hill Rd)",
        "neighborhood": "Todt Hill (Mid-Island Ridge)",
        "bin": None,
        "wgs84_lat": 40.60190,
        "wgs84_lon": -74.11130,
        "expected_tile": "tile_012_012",
    },
    {
        "cp_id": "CP08_SOUTH_BEACH",
        "name": "South Beach & FDR Boardwalk",
        "neighborhood": "South Beach (East Shore)",
        "bin": None,
        "wgs84_lat": 40.58860,
        "wgs84_lon": -74.06680,
        "expected_tile": "tile_016_011",
    },
    {
        "cp_id": "CP09_VERRAZZANO_FORT_WADSWORTH",
        "name": "Verrazzano-Narrows Bridge / Fort Wadsworth Approach",
        "neighborhood": "Fort Wadsworth (East Shore)",
        "bin": None,
        "wgs84_lat": 40.60660,
        "wgs84_lon": -74.05580,
        "expected_tile": "tile_017_013",
    },
    {
        "cp_id": "CP10_HISTORIC_RICHMOND_TOWN",
        "name": "Historic Richmond Town (441 Clarke Ave)",
        "neighborhood": "Richmond Town (Central Island)",
        "bin": None,
        "wgs84_lat": 40.57110,
        "wgs84_lon": -74.14560,
        "expected_tile": "tile_009_009",
    },
    {
        "cp_id": "CP11_STATEN_ISLAND_MALL",
        "name": "Staten Island Mall (2655 Richmond Ave)",
        "neighborhood": "New Springville (Mid-Island)",
        "bin": "5039658",
        "wgs84_lat": 40.58290,
        "wgs84_lon": -74.16560,
        "expected_tile": "tile_007_010",
    },
    {
        "cp_id": "CP12_TOTTENVILLE_CONFERENCE_HOUSE",
        "name": "Conference House Park / Tottenville Southern Tip",
        "neighborhood": "Tottenville (South Shore West)",
        "bin": None,
        "wgs84_lat": 40.50230,
        "wgs84_lon": -74.25280,
        "expected_tile": "tile_000_001",
    },
]


def _nearest_spot_elevation_m(raw_tile_dir: Path, target_e: float, target_n: float) -> tuple[float | None, float | None]:
    """Find closest NYC OTI Planimetrics spot elevation (`9uxf-ng6q`, NAVD88 ftUS -> m) within 120m."""
    ep = raw_tile_dir / "elevation_points.json"
    if not ep.exists():
        return None, None
    data = json.loads(ep.read_text(encoding="utf-8"))
    best_d = 1e9
    best_z = None
    for row in data:
        if str(row.get("feat_code", "")) == "3020":
            continue
        geom = row.get("the_geom")
        elev = row.get("elevation")
        if not geom or elev is None:
            continue
        try:
            coords = geom["coordinates"]
            e, n, _ = wgs84_to_epsg32118(float(coords[1]), float(coords[0]), 0.0)
            d = math.hypot(e - target_e, n - target_n)
            if d < best_d:
                best_d = d
                best_z = ftus_to_m(float(elev))
        except Exception:
            continue
    if best_z is None or best_d > 120.0:
        return None, None
    return best_z, best_d


def _nearest_pluto_epsg2263_check(raw_tile_dir: Path, target_e: float, target_n: float) -> dict[str, Any] | None:
    """Verify EPSG:2263 (ftUS) <-> EPSG:4326 (WGS84) <-> EPSG:32118 (m) consistency on real PLUTO tax lot."""
    pp = raw_tile_dir / "pluto.json"
    if not pp.exists():
        return None
    data = json.loads(pp.read_text(encoding="utf-8"))
    best_d = 1e9
    best_rec = None
    for row in data:
        xc, yc, lat, lon = row.get("xcoord"), row.get("ycoord"), row.get("latitude"), row.get("longitude")
        if not (xc and yc and lat and lon):
            continue
        try:
            e_from_2263, n_from_2263, _ = epsg2263_to_epsg32118(float(xc), float(yc), 0.0)
            d = math.hypot(e_from_2263 - target_e, n_from_2263 - target_n)
            if d < best_d:
                best_d = d
                e_from_wgs, n_from_wgs, _ = wgs84_to_epsg32118(float(lat), float(lon), 0.0)
                horiz_err = math.hypot(e_from_2263 - e_from_wgs, n_from_2263 - n_from_wgs)
                best_rec = {
                    "bbl": str(row.get("bbl", "")).split(".")[0],
                    "address": row.get("address", ""),
                    "pluto_xcoord_2263_ftus": float(xc),
                    "pluto_ycoord_2263_ftus": float(yc),
                    "pluto_wgs84_to_32118_m": [round(e_from_wgs, 4), round(n_from_wgs, 4)],
                    "pluto_2263_to_32118_m": [round(e_from_2263, 4), round(n_from_2263, 4)],
                    "crs_2263_vs_wgs84_delta_m": round(horiz_err, 4),
                    "dist_from_cp_m": round(d, 2),
                }
        except Exception:
            continue
    return best_rec


def _nearest_building_ground_check(
    raw_tile_dir: Path,
    target_e: float,
    target_n: float,
    generated_tiles_dir: Path,
) -> dict[str, Any] | None:
    """Compare NYS 1m LiDAR DEM Z directly against NYC OTI `5zhs-2jue` building `ground_elevation`."""
    bp = raw_tile_dir / "buildings.json"
    if not bp.exists():
        return None
    data = json.loads(bp.read_text(encoding="utf-8"))
    best_d = 1e9
    best_rec = None
    for row in data:
        ge = row.get("ground_elevation")
        geom = row.get("the_geom")
        if ge is None or not geom:
            continue
        try:
            # Extract first exterior ring centroid quickly
            coords = geom["coordinates"][0][0] if geom["type"] == "MultiPolygon" else geom["coordinates"][0]
            lons = [p[0] for p in coords]
            lats = [p[1] for p in coords]
            ce, cn, _ = wgs84_to_epsg32118(sum(lats) / len(lats), sum(lons) / len(lons), 0.0)
            d = math.hypot(ce - target_e, cn - target_n)
            if d < best_d:
                best_d = d
                oti_z = ftus_to_m(float(ge))
                dem_z = sample_dem_elevation_m(ce, cn, generated_tiles_dir)
                best_rec = {
                    "bin": str(row.get("bin", "")),
                    "dist_from_cp_m": round(d, 2),
                    "oti_ground_elev_m": round(oti_z, 3),
                    "dem_at_bldg_m": round(dem_z, 3) if dem_z is not None else None,
                    "dem_minus_oti_m": round(dem_z - oti_z, 3) if dem_z is not None else None,
                }
        except Exception:
            continue
    return best_rec


def _raycast_v32_fivem_ybn_z(tile_id: str, gx: float, gy: float) -> float | None:
    """Raycast the actual compiled Project Atlas V3.2 FiveM ground `.ybn` at FiveM (gx, gy)."""
    import sys
    si_repo = Path(r"C:\Users\Shadow\staten-island-fivem")
    clean_root = si_repo / "server" / "server-data" / "resources" / "[clean]"
    if not clean_root.exists():
        return None
    if str(si_repo) not in sys.path:
        sys.path.insert(0, str(si_repo))
    try:
        from atlas_fivem.validator import _extract_world_triangles_from_ybn, _vertical_raycast_z
    except Exception:
        return None
    # Locate matching quadrant ybn across all 6 clean districts
    # tile_id format: tile_012_014 -> si_v3_t012_014_q??_gnd.ybn (or si_t012_014_*)
    t_short = tile_id.replace("tile_", "t")
    candidates = list(clean_root.glob(f"si_clean_*/stream/*{t_short}*gnd*.ybn"))
    if not candidates:
        candidates = list(clean_root.glob(f"si_clean_*/stream/*{t_short}*.ybn"))
    best_z = None
    for ybn in candidates:
        try:
            tris = _extract_world_triangles_from_ybn(ybn)
            if len(tris) == 0:
                continue
            z = _vertical_raycast_z(tris, gx, gy)
            if z is not None:
                if best_z is None or z > best_z:
                    best_z = float(z)
        except Exception:
            continue
    return best_z


def validate_control_points(
    raw_dir: Path = Path(r"C:\Users\Shadow\Desktop\Staten_Island\datasets\raw"),
    generated_tiles_dir: Path = Path(r"C:\Users\Shadow\Desktop\Staten_Island\generated\tiles"),
) -> dict[str, Any]:
    """Run horizontal + vertical multi-source control-point validation across Staten Island."""
    results: list[dict[str, Any]] = []
    rt_errors_m: list[float] = []
    pluto_crs_deltas_m: list[float] = []
    oti_vert_deltas_m: list[float] = []
    ybn_vert_deltas_m: list[float] = []

    for cp in CONTROL_POINTS:
        lat, lon = cp["wgs84_lat"], cp["wgs84_lon"]
        e_m, n_m, _ = wgs84_to_epsg32118(lat, lon, 0.0)
        x_ft, y_ft, _ = epsg32118_to_epsg2263(e_m, n_m, 0.0)
        # Round-trip check: WGS84 -> 32118 -> 2263 -> 32118 -> FiveM -> 32118 -> WGS84
        e_rt, n_rt, _ = epsg2263_to_epsg32118(x_ft, y_ft, 0.0)
        gx, gy, _ = epsg32118_to_fivem(e_rt, n_rt, 0.0)
        e_back, n_back, _ = fivem_to_epsg32118(gx, gy, 0.0)
        lat_back, lon_back, _ = epsg32118_to_wgs84(e_back, n_back, 0.0)
        e_final, n_final, _ = wgs84_to_epsg32118(lat_back, lon_back, 0.0)
        rt_err_m = math.hypot(e_final - e_m, n_final - n_m)
        rt_errors_m.append(rt_err_m)

        # Float32 precision loss check at world coordinates vs local Blender anchor
        f32_err_m = math.hypot(float(np.float32(gx)) - gx, float(np.float32(gy)) - gy)

        tid = tile_id_from_epsg32118(e_m, n_m)
        dem_z = sample_dem_elevation_m(e_m, n_m, generated_tiles_dir)
        raw_tile_dir = raw_dir / tid
        spot_z, spot_dist = _nearest_spot_elevation_m(raw_tile_dir, e_m, n_m)
        pluto_chk = _nearest_pluto_epsg2263_check(raw_tile_dir, e_m, n_m)
        if pluto_chk is not None:
            pluto_crs_deltas_m.append(pluto_chk["crs_2263_vs_wgs84_delta_m"])

        bldg_z_chk = _nearest_building_ground_check(raw_tile_dir, e_m, n_m, generated_tiles_dir)
        if bldg_z_chk and bldg_z_chk.get("dem_minus_oti_m") is not None:
            oti_vert_deltas_m.append(abs(float(bldg_z_chk["dem_minus_oti_m"])))

        ybn_z = _raycast_v32_fivem_ybn_z(tid, gx, gy)
        ybn_dz = None
        if dem_z is not None and ybn_z is not None:
            ybn_dz = round(ybn_z - dem_z, 4)
            ybn_vert_deltas_m.append(abs(ybn_dz))

        # Check exact spot-point comparison (DEM sampled directly at nearest spot point)
        spot_exact_delta = None
        if raw_tile_dir.exists() and (raw_tile_dir / "elevation_points.json").exists():
            ep_data = json.loads((raw_tile_dir / "elevation_points.json").read_text(encoding="utf-8"))
            best_d, best_pair = 1e9, None
            for row in ep_data:
                if str(row.get("feat_code", "")) == "3020":
                    continue
                g = row.get("the_geom")
                el = row.get("elevation")
                if not g or el is None:
                    continue
                try:
                    c = g["coordinates"]
                    pe, pn, _ = wgs84_to_epsg32118(float(c[1]), float(c[0]), 0.0)
                    d = math.hypot(pe - e_m, pn - n_m)
                    if d < best_d:
                        best_d = d
                        best_pair = (pe, pn, ftus_to_m(float(el)))
                except Exception:
                    continue
            if best_pair is not None:
                dem_at_spot = sample_dem_elevation_m(best_pair[0], best_pair[1], generated_tiles_dir)
                if dem_at_spot is not None:
                    spot_exact_delta = round(dem_at_spot - best_pair[2], 4)

        results.append({
            "cp_id": cp["cp_id"],
            "name": cp["name"],
            "neighborhood": cp["neighborhood"],
            "wgs84_lat": lat,
            "wgs84_lon": lon,
            "epsg2263_ftus": [round(x_ft, 3), round(y_ft, 3)],
            "epsg32118_m": [round(e_m, 4), round(n_m, 4)],
            "fivem_xyz_m": [round(gx, 4), round(gy, 4), round(float(dem_z), 3) if dem_z is not None else None],
            "tile_id": tid,
            "tile_match": tid == cp["expected_tile"],
            "roundtrip_error_mm": round(rt_err_m * 1000.0, 6),
            "float32_world_precision_mm": round(f32_err_m * 1000.0, 4),
            "dem_navd88_z_m": round(float(dem_z), 3) if dem_z is not None else None,
            "v32_fivem_ybn_z_m": round(float(ybn_z), 3) if ybn_z is not None else None,
            "v32_ybn_minus_dem_m": ybn_dz,
            "nearest_bldg_oti_ground_check": bldg_z_chk,
            "nearest_planimetric_spot_z_m": round(spot_z, 3) if spot_z is not None else None,
            "nearest_spot_dist_m": round(spot_dist, 2) if spot_dist is not None else None,
            "dem_vs_spot_exact_delta_m": spot_exact_delta,
            "pluto_2263_vs_wgs84_check": pluto_chk,
        })

    exact_v_errs = [abs(r["dem_vs_spot_exact_delta_m"]) for r in results if r["dem_vs_spot_exact_delta_m"] is not None]
    summary = {
        "working_crs": "EPSG:32118",
        "nyc_native_crs": "EPSG:2263",
        "vertical_datum": "NAVD88 (meters)",
        "fivem_origin_epsg32118_m": [FIVEM_ORIGIN_E_M, FIVEM_ORIGIN_N_M, FIVEM_ORIGIN_Z_M],
        "scale": WORLD_SCALE,
        "rotation_deg": WORLD_ROTATION_DEG,
        "control_points_tested": len(results),
        "all_tiles_matched": all(r["tile_match"] for r in results),
        "max_roundtrip_error_mm": round(max(rt_errors_m) * 1000.0, 6) if rt_errors_m else 0.0,
        "max_float32_world_error_mm": round(max(r["float32_world_precision_mm"] for r in results), 4),
        "pluto_2263_vs_wgs84_median_m": round(float(np.median(pluto_crs_deltas_m)), 4) if pluto_crs_deltas_m else None,
        "pluto_2263_vs_wgs84_max_m": round(float(max(pluto_crs_deltas_m)), 4) if pluto_crs_deltas_m else None,
        "dem_vs_oti_bldg_ground_median_abs_m": round(float(np.median(oti_vert_deltas_m)), 4) if oti_vert_deltas_m else None,
        "v32_ybn_vs_dem_hits": len(ybn_vert_deltas_m),
        "v32_ybn_vs_dem_median_abs_m": round(float(np.median(ybn_vert_deltas_m)), 4) if ybn_vert_deltas_m else None,
        "v32_ybn_vs_dem_max_abs_m": round(float(max(ybn_vert_deltas_m)), 4) if ybn_vert_deltas_m else None,
        "dem_vs_planimetric_spot_median_abs_m": round(float(np.median(exact_v_errs)), 4) if exact_v_errs else None,
        "dem_vs_planimetric_spot_max_abs_m": round(float(max(exact_v_errs)), 4) if exact_v_errs else None,
        "control_points": results,
    }
    return summary


if __name__ == "__main__":
    rep = validate_control_points()
    out_p = Path(__file__).resolve().parent.parent / "reports" / "atlas_foundation" / "coordinate_validation_report.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(f"Control points validated: {rep['control_points_tested']} | tiles_matched={rep['all_tiles_matched']}")
    print(f"  Max round-trip error: {rep['max_roundtrip_error_mm']} mm | Max float32 world err: {rep['max_float32_world_error_mm']} mm")
    print(f"  PLUTO EPSG:2263 vs WGS84 median delta: {rep['pluto_2263_vs_wgs84_median_m']} m")
    print(f"  DEM vs NYC OTI Building Ground median |dz|: {rep['dem_vs_oti_bldg_ground_median_abs_m']} m")
    print(f"  V3.2 FiveM YBN vs DEM ({rep['v32_ybn_vs_dem_hits']}/12 hits): median |dz|={rep['v32_ybn_vs_dem_median_abs_m']} m, max={rep['v32_ybn_vs_dem_max_abs_m']} m")
    for r in rep["control_points"]:
        print(f"  {r['cp_id']:32s} tile={r['tile_id']} FiveM={r['fivem_xyz_m']} ybn_z={r['v32_fivem_ybn_z_m']} ybn_dz={r['v32_ybn_minus_dem_m']}")
