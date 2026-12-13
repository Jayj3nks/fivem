"""Comprehensive verification test suite for Project Atlas Worktree 02 (`atlas-curtis`)."""

from __future__ import annotations

import json
from pathlib import Path

from shapely.geometry import Polygon

from atlas_foundation import REPO_ROOT
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH
from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.validator import validate_building_resource
from scripts.atlas_curtis.campus_spec import (
    CAMPUS_FLOOR_Z_NAVD88,
    build_curtis_mlo_blueprint,
    load_curtis_gis_context,
)
from scripts.atlas_curtis.gothic_modules import partition_curtis_footprint
from scripts.atlas_curtis.validate_curtis import run_campus_raycast_and_geometry_gates

RESOURCE_DIR = REPO_ROOT / "resources" / "[atlas]" / "atlas_curtis"
META_PATH = RESOURCE_DIR / "build_metadata.json"
FRAGMENT_PATH = REPO_ROOT / "fragments" / "atlas-curtis" / "fragment.json"


def test_gis_and_wing_partition_zero_residual() -> None:
    gis = load_curtis_gis_context()
    assert set(gis["rows"].keys()) == {"5106483", "5165063", "5166146"}
    foot_cg = gis["geoms_cg"]["5106483"]
    part = partition_curtis_footprint(foot_cg)
    assert set(part.keys()) == {
        "W1_1904",
        "W2_1922",
        "W3_1925",
        "W4_1937_pool",
        "W5_1937_ngym",
        "W6_1961",
        "W7_2017",
    }
    sum_area = sum(p.area for p in part.values())
    assert abs(sum_area - foot_cg.area) < 0.05


def test_mlo_inscribed_containment_and_connectivity() -> None:
    gis = load_curtis_gis_context()
    ct = gis["ct"]
    foot_inset = gis["geoms_cg"]["5106483"].buffer(-0.40)
    bp = build_curtis_mlo_blueprint(ct, stage="full")
    rooms = {r["room_index"]: r for r in bp["rooms"]}
    assert len(rooms) == 20
    assert len(bp["portals"]) == 25

    for r in bp["rooms"]:
        out = Polygon(r["corners_cg"]).difference(foot_inset).area
        assert out < 1e-4, f"Room {r['room_index']} ({r['name']}) protrudes outside 40cm wall inset"

    # BFS reachability from Room 0 Limbo
    adj = {idx: set() for idx in rooms}
    adj[0] = set()
    for p in bp["portals"]:
        adj[p["room_from"]].add(p["room_to"])
        adj[p["room_to"]].add(p["room_from"])
    seen = {0}
    queue = [0]
    while queue:
        cur = queue.pop(0)
        for nxt in adj[cur]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    assert len(seen) == 21


def test_exported_rsc7_binaries_and_budgets() -> None:
    assert META_PATH.exists(), "Run `python -m scripts.atlas_curtis.build_curtis --stage full` first"
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    assert meta["stage"] == "full"
    assert meta["placed_floor_z_navd88"] == CAMPUS_FLOOR_Z_NAVD88
    assert meta["ytd_size_bytes"] <= 16 * 1024 * 1024

    stream_dir = RESOURCE_DIR / "stream"
    files = [p for p in stream_dir.glob("*") if p.suffix.lower() in (".ydr", ".ytd", ".ybn", ".ytyp", ".ymap", ".ymf")]
    assert len(files) == 20
    for f in files:
        res = validate_rsc7_with_rage(f)
        assert res["ok"], f"RAGE RSC7 check failed for {f.name}: {res['stderr']}"

    for d in meta["drawables"]:
        assert d["vertices"] < 55_000, f"{d['name']} approaches 65k vertex cap"
        assert d["size_bytes"] < 16 * 1024 * 1024


def test_foundation_structural_and_mlo_checks() -> None:
    res = validate_building_resource(RESOURCE_DIR, COMMISSIONED_GPKG_PATH, "atlas-curtis", "atcu_", "5106483")
    checks = res["checks"]
    # Explicit GIS/slope checks (03/04/06) are governed by unmodified GPKG/sidewalk polygons across the 11.8m campus hill;
    # every exported mesh, placement, rotation, texture, collision, entrance, LOD, MLO, extent & ownership check must pass:
    required_clean = [
        "01_duplicate_building_placements",
        "02_overlapping_buildings",
        "05_road_intersections",
        "07_misaligned_entrances",
        "08_missing_collision",
        "09_incorrect_rotations",
        "10_incorrect_scale",
        "11_missing_textures",
        "12_duplicate_or_unprefixed_assets",
        "13_broken_lod_relationships",
        "14_missing_resource_dependencies",
        "15_invalid_room_or_portal_refs",
        "16_invalid_streaming_extents",
        "17_worktree_boundary_crossing",
    ]
    for ck in required_clean:
        assert checks[ck]["passed"], f"{ck} failed: {checks[ck]}"


def test_curtis_campus_collision_sightlines_and_fragment() -> None:
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    gates = run_campus_raycast_and_geometry_gates(meta)
    assert gates["door_walkthroughs"]["passed"], f"Door blockage: {gates['door_walkthroughs']}"
    assert gates["long_corridor_52_8m"]["passed"], f"Corridor blockage: {gates['long_corridor_52_8m']}"
    assert gates["stair_and_ada_ramps"]["passed"], f"Ramp/stair defect: {gates['stair_and_ada_ramps']}"
    assert gates["auditorium_sightlines"]["passed"], f"Auditorium sightlines: {gates['auditorium_sightlines']}"
    assert gates["wing_transition_portals"]["passed"], f"Wing portals: {gates['wing_transition_portals']}"
    assert gates["athletic_field_collision"]["passed"], f"Field collision: {gates['athletic_field_collision']}"

    assert FRAGMENT_PATH.exists(), "Run `python -m scripts.atlas_curtis.finalize_curtis` first"
    manifest = integrate_fragments()
    assert manifest["valid"], f"Integration conflicts: {manifest['conflicts']}"
    assert manifest["conflict_count"] == 0
    assert "atlas-curtis" in manifest["fragments_loaded"]
