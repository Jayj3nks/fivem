"""Project Atlas Phase 0 — OGC GeoPackage Spatial Building Database & Spatial Calculators.

Creates:
  1. `C:/Users/Shadow/atlas-gis-cache/db/staten_island_buildings.gpkg` — Full island-wide OGC
     GeoPackage 1.3 spatial database (EPSG:32118, R-Tree indexed) covering ALL 190 Staten Island
     tiles (~140,000+ buildings) + all 68 commissioned targets (71 footprints, 100% resolved).
  2. `config/atlas/commissioned_targets.gpkg` — Compact tracked GeoPackage containing the 68
     commissioned targets (62 residential + 6 civic/school multi-wing footprints) with full
     spatial metrics (width, depth, area, perimeter, orientation, slope, neighbor/curb/sidewalk
     clearances, entrance anchors, NYC 3D LoD2 roof complexity) ready for all 10 worktrees.

Preserves true irregular footprints, courtyards (interior rings), attached structures, multi-wing
campuses, and variable roof heights from NYC OTI 3D Surveyed LoD2 (DA16/DA17).
"""

from __future__ import annotations

import json
import math
import sqlite3
import struct
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from shapely import wkb as shp_wkb
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, shape
from shapely.ops import nearest_points, transform as shp_transform
from shapely.strtree import STRtree

from atlas_foundation import (
    ATLAS_CONFIG_DIR,
    CACHE_ROOT,
    EXISTING_GENERATED_TILES_DIR,
    EXISTING_RAW_GIS_DIR,
    REPORTS_DIR,
)
from atlas_foundation.coords import (
    FIVEM_ORIGIN_E_M,
    FIVEM_ORIGIN_N_M,
    TILE_SIZE_M,
    epsg32118_to_fivem,
    epsg32118_to_tile_id,
    epsg32118_to_wgs84,
    ftus_to_m,
    sample_dem_elevation_m,
    tile_id_bounds_epsg32118,
    wgs84_to_epsg32118,
)
from atlas_foundation.worktree_registry import WorktreeOwnershipRegistry

FULL_GPKG_PATH = CACHE_ROOT / "db" / "staten_island_buildings.gpkg"
COMMISSIONED_GPKG_PATH = ATLAS_CONFIG_DIR / "commissioned_targets.gpkg"
COMMISSIONED_CACHE_JSON = CACHE_ROOT / "raw" / "commissioned_targets" / "commissioned_68_targets_resolved.json"
NYC_3D_TILES_DIR = EXISTING_RAW_GIS_DIR / "nyc_3d_surveyed" / "tiles"

# EPSG:32118 OGC WKT definition for gpkg_spatial_ref_sys
EPSG_32118_WKT = (
    'PROJCS["NAD83 / New York Long Island",'
    'GEOGCS["NAD83",DATUM["North_American_Datum_1983",'
    'SPHEROID["GRS 1980",6378137,298.257222101]],'
    'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],'
    'PROJECTION["Lambert_Conformal_Conic_2SP"],'
    'PARAMETER["standard_parallel_1",41.03333333333333],'
    'PARAMETER["standard_parallel_2",40.66666666666667],'
    'PARAMETER["latitude_of_origin",40.16666666666667],'
    'PARAMETER["central_meridian",-74],'
    'PARAMETER["false_easting",300000],'
    'PARAMETER["false_northing",0],'
    'UNIT["metre",1],AUTHORITY["EPSG","32118"]]'
)


def to_gpkg_geom_blob(geom, srs_id: int = 32118) -> bytes:
    """Encode a Shapely geometry into an OGC GeoPackage Standard Binary (GP) header + WKB."""
    if geom is None or geom.is_empty:
        return b""
    minx, miny, maxx, maxy = geom.bounds
    # Magic 'GP', version 0, flags: little-endian (1) + 2D envelope (1 << 1) = 0x03
    header = struct.pack("<2sBBidddd", b"GP", 0, 0x03, int(srs_id), minx, maxx, miny, maxy)
    return header + shp_wkb.dumps(geom, hex=False)


def from_gpkg_geom_blob(blob: bytes):
    """Decode an OGC GeoPackage Standard Binary geometry blob back into a Shapely geometry."""
    if not blob or len(blob) < 8 or blob[:2] != b"GP":
        return None
    flags = blob[3]
    env_ind = (flags >> 1) & 0x07
    env_sizes = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}
    offset = 8 + env_sizes.get(env_ind, 0)
    return shp_wkb.loads(blob[offset:])


def geom_wgs84_to_epsg32118(geojson_geom: dict[str, Any]):
    """Project a GeoJSON geometry in EPSG:4326 to a valid Shapely Polygon/MultiPolygon in EPSG:32118."""
    g = shape(geojson_geom)
    proj = shp_transform(lambda x, y, z=None: wgs84_to_epsg32118(y, x)[:2], g)
    if not proj.is_valid:
        proj = proj.buffer(0)
    return proj


def calculate_footprint_metrics(
    geom_m,
    ground_z_center_m: float,
    dem_sampler=None,
    neighbor_tree: STRtree | None = None,
    neighbor_geoms: list | None = None,
    neighbor_idx: int = -1,
    curb_tree: STRtree | None = None,
    curb_geoms: list | None = None,
    sidewalk_tree: STRtree | None = None,
    sidewalk_geoms: list | None = None,
) -> dict[str, Any]:
    """Calculate measured architectural & spatial footprint metrics without simplifying to a box.

    Computes:
      - Available width & depth (from oriented minimum bounding rectangle)
      - True footprint area & perimeter (preserving irregular wings & interior courtyards)
      - Primary facade orientation (CCW degrees from +X East)
      - Ground slope across exterior vertices (%) + min/max corner elevations
      - Distance to nearest neighboring building, curb/roadbed edge, and sidewalk
      - Available setback placement space around footprint
      - Front entrance anchor point facing nearest sidewalk/curb
    """
    area = float(geom_m.area)
    perim = float(geom_m.length)

    # Detect irregular footprint, courtyards (holes), or multi-wings
    polys = list(geom_m.geoms) if isinstance(geom_m, MultiPolygon) else [geom_m]
    has_holes = any(len(p.interiors) > 0 for p in polys)
    mrr = geom_m.minimum_rotated_rectangle
    mrr_area = max(float(mrr.area), 1e-6)
    rectangularity = area / mrr_area
    has_courtyard_or_wings = bool(has_holes or len(polys) > 1 or rectangularity < 0.78)

    # OBB width (major axis), depth (minor axis), and primary orientation CCW from +X East
    avail_w, avail_d, orient_deg = 0.0, 0.0, 0.0
    if isinstance(mrr, Polygon):
        coords = list(mrr.exterior.coords)
        if len(coords) >= 4:
            e0 = (coords[1][0] - coords[0][0], coords[1][1] - coords[0][1])
            e1 = (coords[2][0] - coords[1][0], coords[2][1] - coords[1][1])
            l0 = math.hypot(*e0)
            l1 = math.hypot(*e1)
            if l0 >= l1:
                avail_w, avail_d = l0, l1
                orient_deg = math.degrees(math.atan2(e0[1], e0[0]))
            else:
                avail_w, avail_d = l1, l0
                orient_deg = math.degrees(math.atan2(e1[1], e1[0]))
            # Normalize orientation to [-90, +90)
            while orient_deg >= 90.0:
                orient_deg -= 180.0
            while orient_deg < -90.0:
                orient_deg += 180.0

    # Sample ground elevations at exterior corners to measure real site slope
    corner_zs: list[float] = []
    if dem_sampler is not None:
        for p in polys:
            for cx, cy in list(p.exterior.coords)[:-1]:
                z = dem_sampler(cx, cy)
                if z is not None:
                    corner_zs.append(float(z))
    if corner_zs:
        min_gz = min(corner_zs)
        max_gz = max(corner_zs)
    else:
        min_gz = ground_z_center_m
        max_gz = ground_z_center_m
    span_m = max(avail_w, avail_d, 1.0)
    slope_pct = ((max_gz - min_gz) / span_m) * 100.0

    # Nearest neighboring building distance
    nearest_neighbor_m: float | None = None
    if neighbor_tree is not None and neighbor_geoms:
        idxs = neighbor_tree.query(geom_m.buffer(60.0))
        best_d = 1e9
        for i in idxs:
            if int(i) == neighbor_idx:
                continue
            d = float(geom_m.distance(neighbor_geoms[int(i)]))
            if d < best_d:
                best_d = d
        if best_d < 1e8:
            nearest_neighbor_m = round(best_d, 3)

    # Nearest curb / road edge distance
    nearest_curb_m: float | None = None
    curb_pt = None
    if curb_tree is not None and curb_geoms:
        idxs = curb_tree.query(geom_m.buffer(120.0))
        best_d = 1e9
        for i in idxs:
            cg = curb_geoms[int(i)]
            d = float(geom_m.distance(cg))
            if d < best_d:
                best_d = d
                curb_pt = nearest_points(geom_m, cg)
        if best_d < 1e8:
            nearest_curb_m = round(best_d, 3)

    # Nearest sidewalk distance & front entrance anchor
    nearest_sidewalk_m: float | None = None
    entrance_pt_m = None
    if sidewalk_tree is not None and sidewalk_geoms:
        idxs = sidewalk_tree.query(geom_m.buffer(120.0))
        best_d = 1e9
        for i in idxs:
            sg = sidewalk_geoms[int(i)]
            d = float(geom_m.distance(sg))
            if d < best_d:
                best_d = d
                entrance_pt_m = nearest_points(geom_m.boundary, sg)[0]
        if best_d < 1e8:
            nearest_sidewalk_m = round(best_d, 3)

    if entrance_pt_m is None and curb_pt is not None:
        entrance_pt_m = curb_pt[0]
    if entrance_pt_m is None:
        # Fallback: midpoint of longest front edge of exterior ring
        p0 = polys[0]
        c = p0.centroid
        entrance_pt_m = nearest_points(p0.boundary, Point(c.x, c.y - avail_d))[0]

    ent_z = dem_sampler(entrance_pt_m.x, entrance_pt_m.y) if dem_sampler is not None else ground_z_center_m
    if ent_z is None:
        ent_z = ground_z_center_m
    ent_gx, ent_gy, ent_gz = epsg32118_to_fivem(entrance_pt_m.x, entrance_pt_m.y, float(ent_z))

    # Available placement space: 3.0m setback halo minus neighbor intersections
    halo = geom_m.buffer(3.0).difference(geom_m)
    if neighbor_tree is not None and neighbor_geoms:
        for i in neighbor_tree.query(halo):
            if int(i) == neighbor_idx:
                continue
            halo = halo.difference(neighbor_geoms[int(i)])
    avail_space_m2 = round(float(halo.area), 2)

    return {
        "avail_width_m": round(avail_w, 3),
        "avail_depth_m": round(avail_d, 3),
        "footprint_area_m2": round(area, 2),
        "perimeter_m": round(perim, 2),
        "rectangularity": round(rectangularity, 4),
        "has_courtyard_or_wings": int(has_courtyard_or_wings),
        "orientation_deg": round(orient_deg, 3),
        "min_corner_ground_z_m": round(min_gz, 3),
        "max_corner_ground_z_m": round(max_gz, 3),
        "ground_slope_pct": round(slope_pct, 3),
        "nearest_neighbor_dist_m": nearest_neighbor_m,
        "nearest_curb_dist_m": nearest_curb_m,
        "nearest_sidewalk_dist_m": nearest_sidewalk_m,
        "avail_placement_space_m2": avail_space_m2,
        "entrance_fivem_x": round(ent_gx, 3),
        "entrance_fivem_y": round(ent_gy, 3),
        "entrance_fivem_z": round(ent_gz, 3),
    }


def classify_construction_period(year_built: int | None) -> str:
    if not year_built or year_built < 1700 or year_built > 2030:
        return "unknown"
    if year_built < 1920:
        return "pre_1920_historic"
    if year_built < 1946:
        return "1920_1945_prewar"
    if year_built < 1971:
        return "1946_1970_postwar"
    if year_built < 2000:
        return "1971_1999_late20c"
    return "2000_present_contemporary"


def classify_architectural_category(
    bldgclass: str,
    floors: float,
    area_m2: float,
    development_name: str | None = None,
    civic_category: str | None = None,
) -> str:
    if civic_category:
        return civic_category
    if development_name:
        if "New Lane" in development_name:
            return "nycha_senior_highrise_apt"
        return "nycha_brick_apartment"
    bc = (bldgclass or "").upper()
    if bc.startswith("W"):
        return "civic_school_educational"
    if bc.startswith(("Z", "P", "I", "M")):
        return "civic_institutional"
    if bc.startswith(("D", "C")) or floors >= 4:
        return "multifamily_apartment"
    if bc.startswith(("K", "O", "H", "S")):
        return "commercial_mixed"
    if bc.startswith(("E", "F", "G")):
        return "industrial_garage"
    if bc.startswith("B") or (bc.startswith("A") and area_m2 < 85.0):
        return "attached_rowhouse_or_duplex"
    if bc.startswith("A"):
        return "detached_residential"
    return "residential_general" if area_m2 < 350.0 else "commercial_or_institutional"


def _init_gpkg_schema(conn: sqlite3.Connection) -> None:
    """Create OGC GeoPackage 1.3 system tables + `buildings` feature table + R-Tree spatial index."""
    cur = conn.cursor()
    cur.execute("PRAGMA application_id = 1196444487;")  # 'GPKG'
    cur.execute("PRAGMA user_version = 10300;")  # GeoPackage 1.3.0
    cur.execute("PRAGMA journal_mode = WAL;")
    cur.execute("PRAGMA synchronous = NORMAL;")

    cur.executescript(
        f"""
        CREATE TABLE IF NOT EXISTS gpkg_spatial_ref_sys (
            srs_name TEXT NOT NULL,
            srs_id INTEGER NOT NULL PRIMARY KEY,
            organization TEXT NOT NULL,
            organization_coordsys_id INTEGER NOT NULL,
            definition TEXT NOT NULL,
            description TEXT
        );
        INSERT OR REPLACE INTO gpkg_spatial_ref_sys VALUES
            ('Undefined cartesian SRS', -1, 'NONE', -1, 'undefined', 'undefined cartesian coordinate reference system'),
            ('Undefined geographic SRS', 0, 'NONE', 0, 'undefined', 'undefined geographic coordinate reference system'),
            ('WGS 84 geodetic', 4326, 'EPSG', 4326, 'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]]', 'WGS 84'),
            ('NAD83 / New York Long Island (meters)', 32118, 'EPSG', 32118, '{EPSG_32118_WKT}', 'Project Atlas canonical metric CRS');

        CREATE TABLE IF NOT EXISTS gpkg_contents (
            table_name TEXT NOT NULL PRIMARY KEY,
            data_type TEXT NOT NULL,
            identifier TEXT UNIQUE,
            description TEXT DEFAULT '',
            last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE,
            srs_id INTEGER,
            CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id)
        );

        CREATE TABLE IF NOT EXISTS gpkg_geometry_columns (
            table_name TEXT NOT NULL,
            column_name TEXT NOT NULL,
            geometry_type_name TEXT NOT NULL,
            srs_id INTEGER NOT NULL,
            z TINYINT NOT NULL,
            m TINYINT NOT NULL,
            CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name),
            CONSTRAINT fk_gc_tn FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name),
            CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id)
        );

        CREATE TABLE IF NOT EXISTS gpkg_extensions (
            table_name TEXT,
            column_name TEXT,
            extension_name TEXT NOT NULL,
            definition TEXT NOT NULL,
            scope TEXT NOT NULL,
            CONSTRAINT ge_tce UNIQUE (table_name, column_name, extension_name)
        );

        DROP TABLE IF EXISTS rtree_buildings_geom;
        DROP TABLE IF EXISTS buildings;

        CREATE TABLE buildings (
            fid INTEGER PRIMARY KEY AUTOINCREMENT,
            building_uid TEXT NOT NULL UNIQUE,
            nyc_bin TEXT,
            bbl TEXT,
            address TEXT,
            building_name TEXT,
            development_name TEXT,
            geom BLOB NOT NULL,
            footprint_wkt TEXT,
            orientation_deg REAL,
            roof_elevation_m REAL,
            ground_elevation_m REAL,
            min_corner_ground_z_m REAL,
            max_corner_ground_z_m REAL,
            ground_slope_pct REAL,
            height_m REAL,
            roof_min_z_m REAL,
            roof_max_z_m REAL,
            has_multi_roof_heights INTEGER DEFAULT 0,
            is_pitched_or_complex INTEGER DEFAULT 0,
            floor_count REAL,
            architectural_category TEXT,
            construction_period TEXT,
            year_built INTEGER,
            wgs84_lat REAL,
            wgs84_lon REAL,
            epsg32118_e_m REAL,
            epsg32118_n_m REAL,
            fivem_x REAL,
            fivem_y REAL,
            fivem_z REAL,
            tile_id TEXT,
            out_of_bounds_ynd INTEGER DEFAULT 0,
            assigned_worktree TEXT NOT NULL,
            resource_name TEXT,
            is_commissioned_target INTEGER DEFAULT 0,
            commissioned_target_id TEXT,
            existing_mesh TEXT,
            proposed_mesh TEXT,
            reference_sources TEXT,
            confidence_level TEXT,
            interior_status TEXT,
            collision_status TEXT,
            optimization_status TEXT,
            workflow_status TEXT,
            avail_width_m REAL,
            avail_depth_m REAL,
            footprint_area_m2 REAL,
            perimeter_m REAL,
            rectangularity REAL,
            has_courtyard_or_wings INTEGER DEFAULT 0,
            nearest_neighbor_dist_m REAL,
            nearest_curb_dist_m REAL,
            nearest_sidewalk_dist_m REAL,
            avail_placement_space_m2 REAL,
            entrance_fivem_x REAL,
            entrance_fivem_y REAL,
            entrance_fivem_z REAL
        );

        CREATE INDEX idx_buildings_bin ON buildings(nyc_bin);
        CREATE INDEX idx_buildings_worktree ON buildings(assigned_worktree);
        CREATE INDEX idx_buildings_tile ON buildings(tile_id);
        CREATE INDEX idx_buildings_commissioned ON buildings(is_commissioned_target);

        CREATE VIRTUAL TABLE rtree_buildings_geom USING rtree(id, minx, maxx, miny, maxy);

        INSERT OR REPLACE INTO gpkg_contents (table_name, data_type, identifier, description, min_x, min_y, max_x, max_y, srs_id)
        VALUES ('buildings', 'features', 'staten_island_buildings', 'Project Atlas Staten Island Geographic Building Database (EPSG:32118)', 277000.0, 35000.0, 297000.0, 55000.0, 32118);

        INSERT OR REPLACE INTO gpkg_geometry_columns (table_name, column_name, geometry_type_name, srs_id, z, m)
        VALUES ('buildings', 'geom', 'GEOMETRY', 32118, 0, 0);

        INSERT OR REPLACE INTO gpkg_extensions (table_name, column_name, extension_name, definition, scope)
        VALUES ('buildings', 'geom', 'gpkg_rtree_index', 'http://www.geopackage.org/spec/#extension_rtree', 'write-only');
        """
    )
    conn.commit()


def _load_tile_3d_lod2(tile_id: str) -> dict[str, dict[str, Any]]:
    p = NYC_3D_TILES_DIR / f"{tile_id}.json"
    if not p.exists():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d.get("buildings", {}) if isinstance(d, dict) else {}
    except Exception:
        return {}


def _load_tile_context_geoms(tile_id: str) -> tuple[list, list]:
    """Load Planimetric curbs/roadbed boundaries + sidewalks for a tile in EPSG:32118."""
    tdir = EXISTING_RAW_GIS_DIR / tile_id
    curbs, sidewalks = [], []
    for fname, dest in (("curbs.json", curbs), ("sidewalk.json", sidewalks)):
        fp = tdir / fname
        if not fp.exists():
            continue
        try:
            for row in json.loads(fp.read_text(encoding="utf-8")):
                g = row.get("the_geom")
                if g:
                    dest.append(geom_wgs84_to_epsg32118(g))
        except Exception:
            continue
    # If curbs.json is absent on a tile, fall back to roadbed.json exterior edges!
    if not curbs and (tdir / "roadbed.json").exists():
        try:
            for row in json.loads((tdir / "roadbed.json").read_text(encoding="utf-8")):
                g = row.get("the_geom")
                if g:
                    curbs.append(geom_wgs84_to_epsg32118(g).boundary)
        except Exception:
            pass
    return curbs, sidewalks


def _load_dem_tile(tile_id: str):
    npy = EXISTING_GENERATED_TILES_DIR / tile_id / "terrain" / "elevation_m.npy"
    if not npy.exists():
        return None
    arr = np.load(str(npy))
    parts = tile_id.split("_")
    min_e, min_n, max_e, max_n = tile_id_bounds_epsg32118(int(parts[1]), int(parts[2]))
    rows, cols = arr.shape

    def _sample(e_m: float, n_m: float) -> float | None:
        if e_m < min_e - 10 or e_m > max_e + 10 or n_m < min_n - 10 or n_m > max_n + 10:
            return sample_dem_elevation_m(e_m, n_m, EXISTING_GENERATED_TILES_DIR)
        fx = float(np.clip((e_m - min_e) / TILE_SIZE_M * (cols - 1), 0.0, cols - 1.0))
        fy = float(np.clip((max_n - n_m) / TILE_SIZE_M * (rows - 1), 0.0, rows - 1.0))
        c0, r0 = int(math.floor(fx)), int(math.floor(fy))
        c1, r1 = min(c0 + 1, cols - 1), min(r0 + 1, rows - 1)
        dx, dy = fx - c0, fy - r0
        return float(
            arr[r0, c0] * (1 - dx) * (1 - dy)
            + arr[r0, c1] * dx * (1 - dy)
            + arr[r1, c0] * (1 - dx) * dy
            + arr[r1, c1] * dx * dy
        )

    return _sample


def build_databases(include_full_island: bool = True) -> dict[str, Any]:
    """Build both `commissioned_targets.gpkg` (tracked) and `staten_island_buildings.gpkg` (shared cache)."""
    t0 = time.time()
    registry = WorktreeOwnershipRegistry()
    comm_data = json.loads(COMMISSIONED_CACHE_JSON.read_text(encoding="utf-8"))

    # Build lookup of commissioned BINs & multi-record metadata
    comm_by_bin: dict[str, dict[str, Any]] = {}
    commissioned_records: list[dict[str, Any]] = []

    for r in comm_data["residential_targets"]:
        oti = r.get("oti_record")
        if not oti or not oti.get("the_geom"):
            continue
        b = str(r["nyc_bin"]).strip()
        pluto = r.get("pluto_record") or {}
        rec = {
            "building_uid": f"comm_{r['feature_id']}",
            "nyc_bin": b,
            "bbl": r.get("bbl") or "",
            "address": r.get("addresses_csv") or pluto.get("address") or "",
            "building_name": f"{r['development']} — Building {r['building_number']}",
            "development_name": r["development"],
            "oti": oti,
            "pluto": pluto,
            "assigned_worktree": r["worktree"],
            "resource_name": r["resource_name"],
            "proposed_mesh": f"{r['asset_prefix']}b{int(r['building_number']):02d}_bin{b}",
            "commissioned_target_id": r["feature_id"],
            "civic_category": None,
            "reference_sources": [
                "nyc_oti_5zhs_2jue (live 2026-12-13)",
                "nyc_pluto_64uk_42ks (2026-11-23)",
                f"Atlas-Worktrees/{r['worktree']} References & NYCHA PDF",
            ],
        }
        commissioned_records.append(rec)
        comm_by_bin[b] = rec

    for ct in comm_data["civic_and_school_targets"]:
        pluto = ct.get("pluto") or {}
        for w_idx, oti in enumerate(ct.get("oti_records", []), start=1):
            if not oti.get("the_geom"):
                continue
            b = str(oti.get("bin", "")).strip()
            wing_suffix = "" if len(ct["oti_records"]) == 1 else f"_w{w_idx}"
            rec = {
                "building_uid": f"comm_{ct['target_id']}{wing_suffix}_bin{b}",
                "nyc_bin": b,
                "bbl": ct.get("resolved_bbl") or "",
                "address": pluto.get("address") or ct["address_exact"],
                "building_name": ct["name"] if len(ct["oti_records"]) == 1 else f"{ct['name']} (Wing {w_idx})",
                "development_name": ct["worktree"],
                "oti": oti,
                "pluto": pluto,
                "assigned_worktree": ct["worktree"],
                "resource_name": ct["resource_name"],
                "proposed_mesh": f"{ct['prefix']}{ct['target_id'].split('_')[-1]}{wing_suffix}_bin{b}",
                "commissioned_target_id": ct["target_id"],
                "civic_category": ct["category"],
                "reference_sources": [
                    "nyc_oti_5zhs_2jue (live 2026-12-13)",
                    "nyc_pluto_64uk_42ks (2026-11-23)",
                    f"Atlas-Worktrees/{ct['reference_folder']}",
                ],
            }
            commissioned_records.append(rec)
            comm_by_bin[b] = rec

    # Cache per-tile context geometries, LoD2 3D, DEM samplers, and neighbor buildings for exact metrics!
    tile_ctx_cache: dict[str, tuple[list, list, STRtree | None, STRtree | None]] = {}
    tile_3d_cache: dict[str, dict[str, Any]] = {}
    tile_dem_cache: dict[str, Any] = {}
    tile_nbr_cache: dict[str, tuple[list, STRtree | None]] = {}

    def _get_tile_tools(tid: str):
        if tid not in tile_dem_cache:
            tile_dem_cache[tid] = _load_dem_tile(tid)
        if tid not in tile_3d_cache:
            tile_3d_cache[tid] = _load_tile_3d_lod2(tid)
        if tid not in tile_ctx_cache:
            curbs, sws = _load_tile_context_geoms(tid)
            tile_ctx_cache[tid] = (
                curbs,
                sws,
                STRtree(curbs) if curbs else None,
                STRtree(sws) if sws else None,
            )
        if tid not in tile_nbr_cache:
            bf = EXISTING_RAW_GIS_DIR / tid / "buildings.json"
            geoms = []
            if bf.exists():
                for row in json.loads(bf.read_text(encoding="utf-8")):
                    if row.get("the_geom"):
                        try:
                            geoms.append(geom_wgs84_to_epsg32118(row["the_geom"]))
                        except Exception:
                            pass
            tile_nbr_cache[tid] = (geoms, STRtree(geoms) if geoms else None)
        return tile_dem_cache[tid], tile_3d_cache[tid], tile_ctx_cache[tid], tile_nbr_cache[tid]

    INSERT_SQL = """
        INSERT OR REPLACE INTO buildings (
            building_uid, nyc_bin, bbl, address, building_name, development_name,
            geom, footprint_wkt, orientation_deg, roof_elevation_m, ground_elevation_m,
            min_corner_ground_z_m, max_corner_ground_z_m, ground_slope_pct, height_m,
            roof_min_z_m, roof_max_z_m, has_multi_roof_heights, is_pitched_or_complex,
            floor_count, architectural_category, construction_period, year_built,
            wgs84_lat, wgs84_lon, epsg32118_e_m, epsg32118_n_m,
            fivem_x, fivem_y, fivem_z, tile_id, out_of_bounds_ynd,
            assigned_worktree, resource_name, is_commissioned_target, commissioned_target_id,
            existing_mesh, proposed_mesh, reference_sources, confidence_level,
            interior_status, collision_status, optimization_status, workflow_status,
            avail_width_m, avail_depth_m, footprint_area_m2, perimeter_m,
            rectangularity, has_courtyard_or_wings, nearest_neighbor_dist_m,
            nearest_curb_dist_m, nearest_sidewalk_dist_m, avail_placement_space_m2,
            entrance_fivem_x, entrance_fivem_y, entrance_fivem_z
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """

    def _build_row(
        uid: str,
        nyc_bin: str,
        bbl: str,
        address: str,
        building_name: str,
        dev_name: str,
        geom_m,
        oti: dict[str, Any],
        pluto: dict[str, Any],
        assigned_wt: str,
        resource_name: str,
        is_comm: int,
        comm_tid: str | None,
        proposed_mesh: str,
        ref_sources: list[str],
        detailed_context: bool = True,
    ) -> tuple[tuple[Any, ...], tuple[float, float, float, float]]:
        c = geom_m.centroid
        e_m, n_m = float(c.x), float(c.y)
        lat, lon, _ = epsg32118_to_wgs84(e_m, n_m)
        tid, _, _ = epsg32118_to_tile_id(e_m, n_m)

        dem_sampler = None
        lod2_rec = None
        curbs, sws, curb_tree, sw_tree = [], [], None, None
        nbr_geoms, nbr_tree = [], None
        if detailed_context:
            dem_sampler, lod2_map, ctx_tuple, nbr_tuple = _get_tile_tools(tid)
            curbs, sws, curb_tree, sw_tree = ctx_tuple
            nbr_geoms, nbr_tree = nbr_tuple
            lod2_rec = lod2_map.get(nyc_bin)
        else:
            if tid not in tile_dem_cache:
                tile_dem_cache[tid] = _load_dem_tile(tid)
            if tid not in tile_3d_cache:
                tile_3d_cache[tid] = _load_tile_3d_lod2(tid)
            dem_sampler = tile_dem_cache[tid]
            lod2_rec = tile_3d_cache[tid].get(nyc_bin)

        dem_z = dem_sampler(e_m, n_m) if dem_sampler is not None else None
        oti_gnd_m = ftus_to_m(float(oti["ground_elevation"])) if oti.get("ground_elevation") not in (None, "") else None
        gnd_z = float(dem_z) if dem_z is not None else (oti_gnd_m if oti_gnd_m is not None else 0.0)
        height_m = ftus_to_m(float(oti["height_roof"])) if oti.get("height_roof") not in (None, "") else 7.5
        roof_elev_m = gnd_z + height_m

        roof_min_z, roof_max_z, multi_roof, pitched = roof_elev_m, roof_elev_m, 0, 0
        if lod2_rec:
            roof_min_z = float(lod2_rec.get("min_roof_z_m", roof_elev_m))
            roof_max_z = float(lod2_rec.get("max_roof_z_m", roof_elev_m))
            multi_roof = int((roof_max_z - roof_min_z) > 0.75)
            pitched = int(bool(lod2_rec.get("is_pitched_or_complex", False)))
            if "nyc_3d_surveyed_da16_da17" not in ref_sources:
                ref_sources = ref_sources + ["nyc_3d_surveyed_da16_da17 (2014 survey)"]

        year_built = None
        for yv in (pluto.get("yearbuilt"), oti.get("construction_year")):
            if yv not in (None, "", "0", 0):
                try:
                    yi = int(float(yv))
                    if 1700 <= yi <= 2030:
                        year_built = yi
                        break
                except Exception:
                    pass

        floors = None
        if pluto.get("numfloors") not in (None, "", "0", 0):
            try:
                floors = float(pluto["numfloors"])
            except Exception:
                pass
        if not floors or floors <= 0:
            floors = max(1.0, round(height_m / 3.1, 1))

        # Avoid self-match in neighbor tree by checking area/centroid overlap
        nbr_idx = -1
        if detailed_context and nbr_geoms:
            for idx_n, ng in enumerate(nbr_geoms):
                if ng.centroid.distance(c) < 1.5 and abs(ng.area - geom_m.area) < max(5.0, 0.1 * geom_m.area):
                    nbr_idx = idx_n
                    break

        metrics = calculate_footprint_metrics(
            geom_m,
            gnd_z,
            dem_sampler=dem_sampler,
            neighbor_tree=nbr_tree if detailed_context else None,
            neighbor_geoms=nbr_geoms if detailed_context else None,
            neighbor_idx=nbr_idx,
            curb_tree=curb_tree if detailed_context else None,
            curb_geoms=curbs if detailed_context else None,
            sidewalk_tree=sw_tree if detailed_context else None,
            sidewalk_geoms=sws if detailed_context else None,
        )

        gx, gy, gz = epsg32118_to_fivem(e_m, n_m, gnd_z)
        oob_ynd = int(abs(gx) >= 8192.0 or abs(gy) >= 8192.0)

        arch_cat = classify_architectural_category(
            str(pluto.get("bldgclass", "")),
            floors,
            metrics["footprint_area_m2"],
            development_name=dev_name if is_comm and not comm_tid.startswith(("civic_", "school_")) else None,
            civic_category=comm_by_bin.get(nyc_bin, {}).get("civic_category") if is_comm else None,
        )
        conf = "high_surveyed_3d_pluto" if (lod2_rec and pluto) else ("medium_footprint_pluto" if pluto else "low_footprint_only")
        blob = to_gpkg_geom_blob(geom_m, 32118)
        row_tuple = (
            uid, nyc_bin, bbl, address, building_name, dev_name,
            blob, geom_m.wkt if is_comm else None,
            metrics["orientation_deg"], round(roof_elev_m, 3), round(gnd_z, 3),
            metrics["min_corner_ground_z_m"], metrics["max_corner_ground_z_m"], metrics["ground_slope_pct"],
            round(height_m, 3), round(roof_min_z, 3), round(roof_max_z, 3), multi_roof, pitched,
            floors, arch_cat, classify_construction_period(year_built), year_built,
            round(lat, 7), round(lon, 7), round(e_m, 3), round(n_m, 3),
            round(gx, 3), round(gy, 3), round(gz, 3), tid, oob_ynd,
            assigned_wt, resource_name, is_comm, comm_tid,
            "v32_native_gta_proxy", proposed_mesh, json.dumps(ref_sources), conf,
            "planned_mlo" if is_comm else "shell_only",
            "v32_proxy", "pending", "MEASURED" if is_comm else "RESEARCHED",
            metrics["avail_width_m"], metrics["avail_depth_m"], metrics["footprint_area_m2"],
            metrics["perimeter_m"], metrics["rectangularity"], metrics["has_courtyard_or_wings"],
            metrics["nearest_neighbor_dist_m"], metrics["nearest_curb_dist_m"],
            metrics["nearest_sidewalk_dist_m"], metrics["avail_placement_space_m2"],
            metrics["entrance_fivem_x"], metrics["entrance_fivem_y"], metrics["entrance_fivem_z"],
        )
        return row_tuple, geom_m.bounds

    # 1. Build compact tracked `config/atlas/commissioned_targets.gpkg` (71 footprints, full metrics!)
    COMMISSIONED_GPKG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if COMMISSIONED_GPKG_PATH.exists():
        COMMISSIONED_GPKG_PATH.unlink()
    c_conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    _init_gpkg_schema(c_conn)

    comm_rows_built: list[tuple[tuple[Any, ...], tuple[float, float, float, float]]] = []
    for rec in commissioned_records:
        geom_m = geom_wgs84_to_epsg32118(rec["oti"]["the_geom"])
        row_t, bnds = _build_row(
            uid=rec["building_uid"],
            nyc_bin=rec["nyc_bin"],
            bbl=rec["bbl"],
            address=rec["address"],
            building_name=rec["building_name"],
            dev_name=rec["development_name"],
            geom_m=geom_m,
            oti=rec["oti"],
            pluto=rec["pluto"],
            assigned_wt=rec["assigned_worktree"],
            resource_name=rec["resource_name"],
            is_comm=1,
            comm_tid=rec["commissioned_target_id"],
            proposed_mesh=rec["proposed_mesh"],
            ref_sources=list(rec["reference_sources"]),
            detailed_context=True,
        )
        comm_rows_built.append((row_t, bnds))
        cur = c_conn.execute(INSERT_SQL, row_t)
        fid = cur.lastrowid
        c_conn.execute(
            "INSERT INTO rtree_buildings_geom (id, minx, maxx, miny, maxy) VALUES (?,?,?,?,?)",
            (fid, bnds[0], bnds[2], bnds[1], bnds[3]),
        )
    c_conn.commit()
    c_conn.close()

    # 2. Build full island-wide GeoPackage in shared cache (`C:\Users\Shadow\atlas-gis-cache\db\staten_island_buildings.gpkg`)
    FULL_GPKG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if FULL_GPKG_PATH.exists():
        FULL_GPKG_PATH.unlink()
    f_conn = sqlite3.connect(str(FULL_GPKG_PATH))
    _init_gpkg_schema(f_conn)

    # First insert all 71 commissioned rows with full detailed metrics
    seen_bins: set[str] = set()
    wt_counts: Counter[str] = Counter()
    cat_counts: Counter[str] = Counter()
    oob_count = 0
    multi_roof_count = 0
    irregular_count = 0
    total_inserted = 0

    for row_t, bnds in comm_rows_built:
        cur = f_conn.execute(INSERT_SQL, row_t)
        fid = cur.lastrowid
        f_conn.execute(
            "INSERT INTO rtree_buildings_geom (id, minx, maxx, miny, maxy) VALUES (?,?,?,?,?)",
            (fid, bnds[0], bnds[2], bnds[1], bnds[3]),
        )
        seen_bins.add(row_t[1])
        wt_counts[row_t[32]] += 1
        cat_counts[row_t[20]] += 1
        oob_count += int(row_t[31])
        multi_roof_count += int(row_t[17])
        irregular_count += int(row_t[49])
        total_inserted += 1

    # Stream all remaining island-wide buildings across all 190 raw tiles
    if include_full_island:
        tile_dirs = sorted([d for d in EXISTING_RAW_GIS_DIR.glob("tile_*") if d.is_dir()])
        for tdir in tile_dirs:
            tid = tdir.name
            bf = tdir / "buildings.json"
            if not bf.exists():
                continue
            pluto_map: dict[str, dict[str, Any]] = {}
            pf = tdir / "pluto.json"
            if pf.exists():
                try:
                    for pr in json.loads(pf.read_text(encoding="utf-8")):
                        pb = str(pr.get("bbl", "")).split(".")[0].strip()
                        if pb:
                            pluto_map[pb] = pr
                except Exception:
                    pass
            try:
                brows = json.loads(bf.read_text(encoding="utf-8"))
            except Exception:
                continue

            batch_rows = []
            batch_bounds = []
            for oti in brows:
                b = str(oti.get("bin", "")).strip()
                if not b or b in seen_bins:
                    continue
                g = oti.get("the_geom")
                if not g:
                    continue
                try:
                    geom_m = geom_wgs84_to_epsg32118(g)
                    if geom_m.is_empty or geom_m.area < 4.0:
                        continue
                    c = geom_m.centroid
                    wt = registry.assign_point_epsg32118(c.x, c.y)
                except Exception:
                    continue
                seen_bins.add(b)
                bbl = str(oti.get("mappluto_bbl") or oti.get("base_bbl") or "").split(".")[0].strip()
                pluto = pluto_map.get(bbl, {})
                wt_def = registry.by_id[wt]
                row_t, bnds = _build_row(
                    uid=f"si_bin_{b}",
                    nyc_bin=b,
                    bbl=bbl,
                    address=str(pluto.get("address", "")),
                    building_name="",
                    dev_name="",
                    geom_m=geom_m,
                    oti=oti,
                    pluto=pluto,
                    assigned_wt=wt,
                    resource_name=wt.replace("-", "_"),
                    is_comm=0,
                    comm_tid=None,
                    proposed_mesh=f"{wt_def['asset_prefix']}bin_{b}",
                    ref_sources=["nyc_oti_5zhs_2jue", "nyc_pluto_64uk_42ks" if pluto else "nyc_oti_only"],
                    detailed_context=False,
                )
                batch_rows.append(row_t)
                batch_bounds.append(bnds)
                wt_counts[wt] += 1
                cat_counts[row_t[20]] += 1
                oob_count += int(row_t[31])
                multi_roof_count += int(row_t[17])
                irregular_count += int(row_t[49])

            for row_t, bnds in zip(batch_rows, batch_bounds):
                cur = f_conn.execute(INSERT_SQL, row_t)
                fid = cur.lastrowid
                f_conn.execute(
                    "INSERT INTO rtree_buildings_geom (id, minx, maxx, miny, maxy) VALUES (?,?,?,?,?)",
                    (fid, bnds[0], bnds[2], bnds[1], bnds[3]),
                )
                total_inserted += 1
            f_conn.commit()
            # Keep memory lean by clearing per-tile DEM/3D caches after non-commissioned tiles
            tile_dem_cache.pop(tid, None)
            tile_3d_cache.pop(tid, None)

    f_conn.commit()
    f_conn.close()

    summary = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_s": round(time.time() - t0, 2),
        "full_gpkg_path": str(FULL_GPKG_PATH),
        "full_gpkg_size_mb": round(FULL_GPKG_PATH.stat().st_size / 1e6, 2),
        "commissioned_gpkg_path": str(COMMISSIONED_GPKG_PATH),
        "commissioned_gpkg_size_kb": round(COMMISSIONED_GPKG_PATH.stat().st_size / 1024.0, 2),
        "total_buildings_indexed": total_inserted,
        "commissioned_footprints_indexed": len(comm_rows_built),
        "multi_roof_height_buildings": multi_roof_count,
        "irregular_courtyard_or_wing_buildings": irregular_count,
        "out_of_bounds_ynd_8192m_flagged": oob_count,
        "counts_by_worktree": dict(sorted(wt_counts.items())),
        "counts_by_architectural_category": dict(cat_counts.most_common()),
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "building_database_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = build_databases(include_full_island=True)
    print(json.dumps(s, indent=2))
