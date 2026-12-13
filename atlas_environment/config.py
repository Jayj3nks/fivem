"""Pinned paths, coordinate transforms, GIS loaders, and deterministic helpers for atlas-environment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry

from atlas_foundation import (
    CACHE_ROOT as SHARED_CACHE_ROOT,
    CC0_TEXTURES_DIR,
    EXISTING_ATLAS_FIVEM_DIR as SI5M_ROOT,
    EXISTING_GENERATED_TILES_DIR as SID_TILES_DIR,
    EXISTING_RAW_GIS_DIR as SID_RAW_DIR,
    EXISTING_STATEN_ISLAND_REPO as STATEN_ISLAND_ROOT,
    RAGE_EXE,
    REPO_ROOT as WORKTREE_ROOT,
    TEXCONV_EXE,
)
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, FULL_GPKG_PATH
from atlas_foundation.coords import (
    epsg32118_to_fivem,
    epsg32118_to_tile_id,
    epsg32118_to_wgs84,
    fivem_to_epsg32118,
    gta_entity_quat_to_yaw_deg,
    sample_dem_elevation_m,
    tile_bounds_epsg32118,
    yaw_deg_to_gta_entity_quat,
)

__all__ = [
    "BUILD_DIR",
    "COMMISSIONED_GPKG_PATH",
    "FRAGMENTS_DIR",
    "FULL_GPKG_PATH",
    "PRIORITY_ROUTE_TILES",
    "PRIORITY_SEAM_TILES",
    "RAGE_EXE",
    "REFERENCES_DIR",
    "REPORTS_DIR",
    "RESOURCE_DIR",
    "RESOURCE_STREAM_DIR",
    "SEAM_CORRIDORS",
    "SHARED_CACHE_ROOT",
    "SI5M_ROOT",
    "SID_GRID_PATH",
    "SID_RAW_DIR",
    "SID_TILES_DIR",
    "STATEN_ISLAND_ROOT",
    "TEXCONV_EXE",
    "epsg32118_to_fivem",
    "epsg32118_to_tile_id",
    "epsg32118_to_wgs84",
    "fivem_to_epsg32118",
    "gta_entity_quat_to_yaw_deg",
    "load_raw_layer_epsg32118",
    "sample_dem_elevation_m",
    "sid_ue_cm_to_epsg32118",
    "sid_ue_cm_to_fivem",
    "stable_seed",
    "tile_bounds_epsg32118",
    "tile_bounds_fivem",
    "yaw_deg_to_gta_entity_quat",
]

SI5M_SERVER_RES_DIR = SI5M_ROOT / "server" / "server-data" / "resources"
SID_GRID_PATH = STATEN_ISLAND_ROOT / "config" / "staten_island_full_grid.json"

# UE origin from config/staten_island.yaml (StatenIsland world, Clove Lakes center)
SID_UE_ORIGIN_E_M = 290096.0
SID_UE_ORIGIN_N_M = 49712.0

RESOURCE_DIR = WORKTREE_ROOT / "resources" / "[atlas]" / "atlas_environment"
RESOURCE_STREAM_DIR = RESOURCE_DIR / "stream"
RESOURCE_CWXML_DIR = RESOURCE_DIR / "cwxml"
BUILD_DIR = WORKTREE_ROOT / "build" / "atlas-environment"
REPORTS_DIR = WORKTREE_ROOT / "reports" / "atlas-environment"
FRAGMENTS_DIR = WORKTREE_ROOT / "fragments" / "atlas-environment"
REFERENCES_DIR = WORKTREE_ROOT / "references" / "atlas-environment"

# Ordered priority tiles:
# 1. tile_015_017: Ferry-to-Civic route (St George Ferry, Borough Hall, Courthouses, Stuyvesant Pl)
# 2. tile_014_017: Curtis HS approaches, Hamilton Ave, Richmond Terrace Houses frontages
# 3. tile_014_015 & tile_015_015: Stapleton Houses frontages & Victory/Canal/Bay seam corridor
PRIORITY_ROUTE_TILES: tuple[str, ...] = (
    "tile_015_017",
    "tile_014_017",
    "tile_014_015",
    "tile_015_015",
)

# Immediate neighboring border/corridor tiles checked for seam alignment & backlog priority
PRIORITY_SEAM_TILES: tuple[str, ...] = (
    "tile_015_016",
    "tile_014_016",
    "tile_013_017",
    "tile_013_016",
)

SEAM_CORRIDORS: tuple[dict[str, Any], ...] = (
    {
        "seam_id": "seam_stgeorge_curtis_richmond_terr",
        "tiles": ("tile_014_017", "tile_015_017"),
        "axis": "x",
        "boundary_epsg32118_m": 293120.0,
        "boundary_fivem_m": 6120.0,
        "corridor_span": (52700.0, 53700.0),
        "description": "Richmond Terr / St Marks Pl / Hamilton Ave border between St George and Curtis HS",
    },
    {
        "seam_id": "seam_stgeorge_south_bay_st",
        "tiles": ("tile_015_016", "tile_015_017"),
        "axis": "y",
        "boundary_epsg32118_m": 52736.0,
        "boundary_fivem_m": 7536.0,
        "corridor_span": (293120.0, 294128.0),
        "description": "Bay St / Victory Blvd / Stuyvesant Pl southern border of St George tile",
    },
    {
        "seam_id": "seam_curtis_south_victory_blvd",
        "tiles": ("tile_014_016", "tile_014_017"),
        "axis": "y",
        "boundary_epsg32118_m": 52736.0,
        "boundary_fivem_m": 7536.0,
        "corridor_span": (292112.0, 293120.0),
        "description": "Curtis / Jersey St south transition toward Tompkinsville & Victory Blvd",
    },
    {
        "seam_id": "seam_stapleton_broad_st_ew",
        "tiles": ("tile_014_015", "tile_015_015"),
        "axis": "x",
        "boundary_epsg32118_m": 293120.0,
        "boundary_fivem_m": 6120.0,
        "corridor_span": (50720.0, 51728.0),
        "description": "Broad St / Boyd St / Van Duzer St frontage border between Stapleton Houses wings",
    },
    {
        "seam_id": "seam_stapleton_north_canal",
        "tiles": ("tile_015_015", "tile_015_016"),
        "axis": "y",
        "boundary_epsg32118_m": 51728.0,
        "boundary_fivem_m": 6528.0,
        "corridor_span": (293120.0, 294128.0),
        "description": "Bay St / Canal St corridor linking Stapleton waterfront north toward St George",
    },
)

_WGS84_TO_32118 = Transformer.from_crs("EPSG:4326", "EPSG:32118", always_xy=True)


def stable_seed(tile_id: str, namespace: str) -> int:
    """Return a deterministic 32-bit unsigned seed for `(tile_id, namespace)`."""
    digest = hashlib.sha256(f"atlas-environment:{tile_id}:{namespace}".encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "little")


def tile_bounds_fivem(tile_id: str) -> tuple[float, float, float, float]:
    """Return `(min_fx, min_fy, max_fx, max_fy)` in FiveM world meters."""
    min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tile_id)
    fx0, fy0, _ = epsg32118_to_fivem(min_e, min_n, 0.0)
    fx1, fy1, _ = epsg32118_to_fivem(max_e, max_n, 0.0)
    return (fx0, fy0, fx1, fy1)


def sid_ue_cm_to_epsg32118(ue_cm: list[float] | tuple[float, ...]) -> tuple[float, float, float]:
    """Convert Staten_Island UE5 centimeters `(x, y, z)` to `(e_m, n_m, z_m)` in EPSG:32118."""
    e_m = SID_UE_ORIGIN_E_M + float(ue_cm[0]) / 100.0
    n_m = SID_UE_ORIGIN_N_M - float(ue_cm[1]) / 100.0
    z_m = float(ue_cm[2]) / 100.0 if len(ue_cm) >= 3 else 0.0
    return (e_m, n_m, z_m)


def sid_ue_cm_to_fivem(ue_cm: list[float] | tuple[float, ...]) -> tuple[float, float, float]:
    """Convert Staten_Island UE5 centimeters `(x, y, z)` directly to FiveM meters."""
    e_m, n_m, z_m = sid_ue_cm_to_epsg32118(ue_cm)
    return epsg32118_to_fivem(e_m, n_m, z_m)


def _reproject_geom_32118(geom: BaseGeometry) -> BaseGeometry:
    def _xf(coords: np.ndarray) -> np.ndarray:
        ex, ny = _WGS84_TO_32118.transform(coords[:, 0], coords[:, 1])
        if coords.shape[1] >= 3:
            return np.column_stack([ex, ny, coords[:, 2]])
        return np.column_stack([ex, ny])

    return shapely.transform(geom, _xf, include_z=geom.has_z)


def load_raw_layer_epsg32118(
    tile_id: str,
    filename: str,
    geom_key: str = "the_geom",
) -> list[tuple[BaseGeometry, dict[str, Any]]]:
    """Load a raw Socrata GIS JSON file for `tile_id` and reproject geometries to EPSG:32118."""
    path = SID_RAW_DIR / tile_id / filename
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    records = raw.get("features", raw) if isinstance(raw, dict) else raw
    if not isinstance(records, list):
        return []

    out: list[tuple[BaseGeometry, dict[str, Any]]] = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        geom_raw = rec.get(geom_key)
        if geom_raw is None:
            for alt in ("the_geom", "geometry", "location", "shape"):
                val = rec.get(alt)
                if isinstance(val, dict) and "type" in val:
                    geom_raw = val
                    break
        if not isinstance(geom_raw, dict) or "type" not in geom_raw:
            continue
        try:
            g_wgs = shape(geom_raw)
            if g_wgs.is_empty:
                continue
            g_32118 = _reproject_geom_32118(g_wgs)
            if g_32118.geom_type in ("Polygon", "MultiPolygon") and not g_32118.is_valid:
                g_32118 = g_32118.buffer(0)
            if not g_32118.is_empty:
                out.append((g_32118, rec))
        except Exception:
            continue
    return out
