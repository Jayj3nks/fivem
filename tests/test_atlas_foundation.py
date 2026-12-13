"""Automated Verification Suite for Project Atlas Phase 0 Foundation."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from atlas_foundation import ATLAS_CONFIG_DIR, ATLAS_RESOURCES_DIR, CACHE_ROOT, REPORTS_DIR
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, FULL_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import (
    BuildingFrame,
    blender_local_to_fivem,
    epsg2263_to_epsg32118,
    epsg32118_to_epsg2263,
    epsg32118_to_fivem,
    epsg32118_to_wgs84,
    fivem_to_blender_local,
    fivem_to_epsg32118,
    gta_entity_quat_to_yaw_deg,
    wgs84_to_epsg32118,
    yaw_deg_to_gta_entity_quat,
)
from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.validator import validate_building_resource
from atlas_foundation.worktree_registry import WorktreeOwnershipRegistry


def test_coordinate_roundtrips_and_conjugate_quaternion():
    # St. George Borough Hall + Tottenville + Stapleton Houses
    for lat, lon, z in [(40.64234, -74.07625, 19.03), (40.50230, -74.25280, 9.97), (40.6248, -74.0801, 10.57)]:
        e, n, z1 = wgs84_to_epsg32118(lat, lon, z)
        x_ft, y_ft, z_ft = epsg32118_to_epsg2263(e, n, z1)
        e2, n2, z2 = epsg2263_to_epsg32118(x_ft, y_ft, z_ft)
        gx, gy, gz = epsg32118_to_fivem(e2, n2, z2)
        e3, n3, z3 = fivem_to_epsg32118(gx, gy, gz)
        lat2, lon2, z4 = epsg32118_to_wgs84(e3, n3, z3)
        assert abs(e3 - e) < 1e-6
        assert abs(n3 - n) < 1e-6
        assert abs(z4 - z) < 1e-6
        assert abs(lat2 - lat) < 1e-9
        assert abs(lon2 - lon) < 1e-9

    # Building-local Blender round-trip & conjugate quaternion yaw round-trip
    frame = BuildingFrame(6146.97, 5459.09, 10.57, 21.5)
    lx, ly, lz = fivem_to_blender_local(6160.2, 5471.4, 22.8, frame)
    wx, wy, wz = blender_local_to_fivem(lx, ly, lz, frame)
    assert abs(wx - 6160.2) < 1e-9 and abs(wy - 5471.4) < 1e-9 and abs(wz - 22.8) < 1e-9

    for yaw in (-135.0, -53.0, 0.0, 21.35, 90.0, 179.5):
        q = yaw_deg_to_gta_entity_quat(yaw)
        assert abs(gta_entity_quat_to_yaw_deg(*q) - yaw) < 1e-6


def test_worktree_ownership_partition_and_commissioned_alignment():
    reg = WorktreeOwnershipRegistry()
    integrity = reg.verify_partition_integrity()
    assert integrity["valid"] is True
    assert integrity["overlap_count"] == 0
    assert integrity["uncovered_island_bbox_area_m2"] == 0.0
    assert integrity["unique_prefixes_valid"] is True
    assert integrity["commissioned_footprints_checked"] == 71
    assert integrity["commissioned_mismatches"] == []


def test_geopackage_databases_and_rtree():
    assert COMMISSIONED_GPKG_PATH.exists()
    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    count = conn.execute("SELECT COUNT(*) FROM buildings").fetchone()[0]
    rt_count = conn.execute("SELECT COUNT(*) FROM rtree_buildings_geom").fetchone()[0]
    pilot_row = conn.execute("SELECT nyc_bin, assigned_worktree, geom, footprint_area_m2 FROM buildings WHERE nyc_bin='5108861'").fetchone()
    conn.close()
    assert count == 71
    assert rt_count == 71
    assert pilot_row is not None
    assert pilot_row[1] == "atlas-stapleton"
    poly = from_gpkg_geom_blob(pilot_row[2])
    assert poly is not None and poly.is_valid and poly.area > 500.0

    if FULL_GPKG_PATH.exists():
        fconn = sqlite3.connect(str(FULL_GPKG_PATH))
        fcount = fconn.execute("SELECT COUNT(*) FROM buildings").fetchone()[0]
        fconn.close()
        assert fcount > 100000


def test_pilot_resource_17_validation_checks():
    pilot_dir = ATLAS_RESOURCES_DIR / "atlas_pilot_stapleton"
    assert pilot_dir.exists()
    rep = validate_building_resource(
        resource_dir=pilot_dir,
        gpkg_path=COMMISSIONED_GPKG_PATH,
        expected_worktree="atlas-stapleton",
        expected_prefix="atst_",
        nyc_bin="5108861",
        allow_pilot_prefix=True,
    )
    assert rep["all_passed"] is True
    assert rep["passed_checks"] == 17
    assert rep["failed_checks"] == 0


def test_fragment_integration_zero_conflicts_and_pilot_disabled():
    manifest = integrate_fragments()
    assert manifest["valid"] is True
    assert manifest["conflict_count"] == 0
    # Pilot must stay disabled by default so atlas-stapleton never double-registers BIN 5108861
    enabled_names = {r["resource_name"] for r in manifest["enabled_resources"]}
    assert "atlas_pilot_stapleton" not in enabled_names
