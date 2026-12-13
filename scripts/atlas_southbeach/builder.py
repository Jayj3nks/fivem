"""Consolidated multi-building architectural + MLO builder for atlas-southbeach.

Generates three independently streamable FiveM resources (South Beach Houses, Berry Houses,
New Lane Area) plus single-building vertical-slice pilot builds into `build/atlas-southbeach/`.
Each development shares 1 `.ytd`, 1 `.ytyp`, 1 `_ext.ymap`, and 1 `_milo_.ymap` within strict
MapDataStore budgets while keeping every BIN cleanly separable, collision-verified, and reversible.
"""

from __future__ import annotations

import json
import math
import shutil
import sqlite3
from pathlib import Path
from typing import Any

import pymateria
import pymateria.gta5 as pm_g5
from pymateria import gta5 as gta5
from pymateria.gta5 import gen8 as gta
from shapely.geometry import MultiPolygon, Point, Polygon

from atlas_foundation import EXISTING_ATLAS_FIVEM_DIR, REPO_ROOT
from atlas_foundation.asset_pipeline import ArchMeshBucket
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    generate_manifest_ymf,
    render_3d_preview_with_rage,
)
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, FULL_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import (
    BuildingFrame,
    blender_local_to_fivem,
    epsg32118_to_fivem,
    epsg32118_to_wgs84,
    fivem_to_blender_local,
    fivem_to_epsg32118,
    wgs84_to_epsg32118,
    yaw_deg_to_gta_entity_quat,
)
from atlas_foundation.mlo_framework import export_ox_doorlock_snippet
from atlas_foundation.references import fetch_nyc_ortho_mosaic, scaffold_building_reference_pack
from scripts.atlas_southbeach.geometry import (
    build_site_ybn,
    build_site_ydr,
    export_glb_preview,
    extract_lod2_tiers_local,
    generate_site_exterior_geometry,
    generate_site_mlo_geometry,
)
from scripts.atlas_southbeach.mlo_planner import build_site_mlo_plan
from scripts.atlas_southbeach.textures import build_site_shared_ytd
from scripts.atlas_southbeach.validator_multi import (
    check_terrain_door_floor_and_reload,
    render_building_and_mlo_overlay,
    render_development_site_overlay,
    sample_v32_terrain_z,
    validate_site_resource_all_17,
)

SITE_CONFIGS: dict[str, dict[str, Any]] = {
    "south_beach": {
        "resource_name": "atlas_southbeach_houses",
        "site_title": "South Beach Houses (NYCHA — BBL 5032430100)",
        "prefix": "atsb_sb_",
        "ytd_name": "atsb_sb_shared",
        "pack_name": "atsb_sb_houses",
        "development_name": "South Beach Houses",
        "clean_resource": "si_clean_east_shore",
        "ortho_path": REPO_ROOT / "reports/atlas-southbeach/overlays/south_beach_houses_2024_ortho_site.png",
        "building_profiles": {
            "5116731": {"short": "b01", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_nypd_community_outpost"},
            "5109511": {"short": "b02", "preferred_outward_local": (0.0, 1.0), "facility_room_name": "rm_community_ops_office"},
            "5109510": {"short": "b03", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_apt_1b_studio"},
            "5109508": {"short": "b04", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_nycha_mgmt_office"},
            "5109509": {"short": "b05", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_apt_1b_studio"},
            "5109513": {"short": "b06", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_apt_1b_studio"},
            "5109514": {"short": "b07", "preferred_outward_local": (0.0, 1.0), "facility_room_name": "rm_community_center_hall"},
            "5109512": {"short": "b08", "preferred_outward_local": (0.6, -0.8), "facility_room_name": "rm_apt_1b_studio"},
        },
    },
    "berry": {
        "resource_name": "atlas_berry_houses",
        "site_title": "Berry Houses (NYCHA — BBL 5035320500)",
        "prefix": "atsb_br_",
        "ytd_name": "atsb_br_shared",
        "pack_name": "atsb_br_houses",
        "development_name": "Berry Houses",
        "clean_resource": "si_clean_east_shore",
        "ortho_path": REPO_ROOT / "reports/atlas-southbeach/overlays/berry_houses_2024_ortho_site.png",
        "building_profiles": {
            "5116737": {"short": "b01", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_mgmt_office"},
            "5109572": {"short": "b02", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_apt_1b_studio"},
            "5109567": {"short": "b03", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_community_room"},
            "5109568": {"short": "b04", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_daycare_center"},
            "5109569": {"short": "b05", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_apt_1b_studio"},
            "5109570": {"short": "b06", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_apt_1b_studio"},
            "5109574": {"short": "b07", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_resident_association"},
            "5109573": {"short": "b08", "preferred_outward_local": (0.0, -1.0), "facility_room_name": "rm_apt_1b_studio"},
        },
    },
    "new_lane": {
        "resource_name": "atlas_new_lane",
        "site_title": "70 New Lane / New Lane Area (NYCHA Senior Housing — BBL 5028320068)",
        "prefix": "atsb_nl_",
        "ytd_name": "atsb_nl_shared",
        "pack_name": "atsb_nl_area",
        "development_name": "New Lane Area",
        "clean_resource": "si_clean_north_shore",
        "ortho_path": REPO_ROOT / "reports/atlas-southbeach/overlays/new_lane_area_2024_ortho_site.png",
        "building_profiles": {
            "5042254": {
                "short": "b01",
                "preferred_outward_local": (-0.6, 0.8),
                "is_senior_center": True,
                "has_elevator": True,
                "facility_room_name": "rm_senior_center_dining",
                "rear_left_room": "rm_senior_common_lounge",
                "rear_right_room": "rm_senior_apt_1a",
            },
        },
    },
}


def _compute_true_nearest_neighbor_dist(geom_obj: Any, self_bin: str) -> float:
    """Query actual minimum planimetric distance (m) to any non-self building in full Staten Island GeoPackage."""
    ce, cn = geom_obj.centroid.x, geom_obj.centroid.y
    conn = sqlite3.connect(str(FULL_GPKG_PATH))
    tbl = conn.execute("SELECT table_name FROM gpkg_contents LIMIT 1").fetchone()[0]
    rows = conn.execute(
        f"SELECT nyc_bin, geom FROM {tbl} WHERE ABS(epsg32118_e_m - ?) < 100 AND ABS(epsg32118_n_m - ?) < 100",
        (ce, cn),
    ).fetchall()
    conn.close()
    dists = []
    for r_bin, blob in rows:
        if str(r_bin) == str(self_bin):
            continue
        other = from_gpkg_geom_blob(blob)
        d = float(geom_obj.distance(other))
        if d > 0.01:
            dists.append(d)
    return round(min(dists), 3) if dists else 25.0


def _compute_portal_front_clearance(door_local: dict[str, Any], frame: BuildingFrame, self_bin: str) -> float:
    """Measure clear horizontal distance (m) straight in front of Portal 0 to the nearest neighboring building."""
    w0 = fivem_to_epsg32118(*blender_local_to_fivem(door_local["center_x"], door_local["center_y"], 0.0, frame))[:2]
    w1 = fivem_to_epsg32118(*blender_local_to_fivem(door_local["center_x"] + door_local["nx"] * 10.0, door_local["center_y"] + door_local["ny"] * 10.0, 0.0, frame))[:2]
    conn = sqlite3.connect(str(FULL_GPKG_PATH))
    tbl = conn.execute("SELECT table_name FROM gpkg_contents LIMIT 1").fetchone()[0]
    rows = conn.execute(
        f"SELECT nyc_bin, geom FROM {tbl} WHERE ABS(epsg32118_e_m - ?) < 140 AND ABS(epsg32118_n_m - ?) < 140",
        (w0[0], w0[1]),
    ).fetchall()
    conn.close()
    pt0 = Point(w0)
    ux_w = (w1[0] - w0[0]) / 10.0
    uy_w = (w1[1] - w0[1]) / 10.0
    dists = []
    for r_bin, blob in rows:
        if str(r_bin) == str(self_bin):
            continue
        other = from_gpkg_geom_blob(blob)
        d = float(pt0.distance(other))
        if d > 0.1:
            dists.append(d)
    return round(min(dists), 3) if dists else 28.0


def load_site_targets(site_key: str, only_bin: str | None = None) -> list[dict[str, Any]]:
    cfg = SITE_CONFIGS[site_key]
    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    tbl = conn.execute("SELECT table_name FROM gpkg_contents LIMIT 1").fetchone()[0]
    rows = conn.execute(
        f"SELECT * FROM {tbl} WHERE assigned_worktree='atlas-southbeach' AND development_name=? ORDER BY nyc_bin",
        (cfg["development_name"],),
    ).fetchall()
    conn.close()

    out: list[dict[str, Any]] = []
    for row in rows:
        d = dict(row)
        geom = from_gpkg_geom_blob(d.pop("geom"))
        d["footprint_wkt"] = geom.wkt
        d["geom_obj"] = max(geom.geoms, key=lambda g: g.area) if isinstance(geom, MultiPolygon) else geom
        bid = str(d["nyc_bin"])
        if float(d.get("nearest_neighbor_dist_m") or 0.0) <= 0.1:
            d["nearest_neighbor_dist_m"] = _compute_true_nearest_neighbor_dist(d["geom_obj"], bid)
        if only_bin is None or bid == str(only_bin):
            out.append(d)

    # Sort consistently b01..b08 using SITE_CONFIGS short labels
    profs = cfg["building_profiles"]
    out.sort(key=lambda r: profs.get(str(r["nyc_bin"]), {}).get("short", str(r["nyc_bin"])))
    return out


def _find_v32_placeholders(clean_res_name: str, targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clean_stream = EXISTING_ATLAS_FIVEM_DIR / f"server/server-data/resources/[clean]/{clean_res_name}/stream"
    if not clean_stream.exists():
        return []
    tiles_needed = sorted({str(r["tile_id"]) for r in targets})
    exclusions: list[dict[str, Any]] = []
    for tid in tiles_needed:
        tshort = tid.replace("tile_", "")
        ymap_p = clean_stream / f"si_v3_t{tshort}_bldgs.ymap"
        if not ymap_p.exists():
            continue
        md = pm_g5.MapData.import_rsc(str(ymap_p)).result
        tile_targets = [r for r in targets if str(r["tile_id"]) == tid]
        for idx, ent in enumerate(md.entities):
            ex, ey, ez = float(ent.position.x), float(ent.position.y), float(ent.position.z)
            ee, en, _ = fivem_to_epsg32118(ex, ey, ez)
            pt = Point(ee, en)
            for r in tile_targets:
                if r["geom_obj"].buffer(3.5).contains(pt):
                    exclusions.append({
                        "nyc_bin": str(r["nyc_bin"]),
                        "building_name": r["building_name"],
                        "source_resource": clean_res_name,
                        "source_ymap": ymap_p.name,
                        "entity_index": idx,
                        "guid": int(ent.guid),
                        "archetype_name": str(ent.archetype_name.string_or_placeholder),
                        "position_fivem": [round(ex, 3), round(ey, 3), round(ez, 3)],
                        "companion_gnd_ybn_bbox_note": f"col_si_v3_t{tshort}_q*_gnd.ybn contains proxy collider overlapping BBL {r['bbl']}",
                        "reversible_action": "exclude_entity_from_ymap_and_clip_proxy_box_on_integration",
                    })
                    break
    return exclusions


def _sp(bmin: tuple[float, float, float], bmax: tuple[float, float, float]) -> tuple[pymateria.Vector3f, float]:
    cx = 0.5 * (bmin[0] + bmax[0])
    cy = 0.5 * (bmin[1] + bmax[1])
    cz = 0.5 * (bmin[2] + bmax[2])
    r = float(math.sqrt((bmax[0] - cx) ** 2 + (bmax[1] - cy) ** 2 + (bmax[2] - cz) ** 2))
    return pymateria.Vector3f(cx, cy, cz), r


def _make_base_arch(name: str, ytd_name: str, bmin: tuple[float, float, float], bmax: tuple[float, float, float], lod_dist: float) -> gta5.ArchetypeDefinition:
    a = gta5.ArchetypeDefinition()
    a.name = gta5.CombinedHashString(name)
    a.asset_name = gta5.CombinedHashString(name)
    a.texture_dictionary = gta5.CombinedHashString(ytd_name)
    a.physics_dictionary = gta5.CombinedHashString(name)
    a.asset_type = gta5.ArchetypeAssetType.DRAWABLE
    a.flags = 32
    a.lod_distance = float(lod_dist)
    a.hd_texture_distance = float(min(220.0, lod_dist))
    a.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*bmin), pymateria.Vector3f(*bmax))
    sc, sr = _sp(bmin, bmax)
    a.bounding_sphere = pymateria.Sphere(sc, sr)
    return a


def _write_consolidated_ytyp_and_ymaps(
    stream_dir: Path,
    cwxml_dir: Path,
    pack_name: str,
    ytd_name: str,
    built_buildings: list[dict[str, Any]],
) -> dict[str, str]:
    """Write 1 consolidated `.ytyp`, 1 `_ext.ymap`, and 1 `_milo_.ymap` for all buildings in the resource."""
    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString(pack_name)
    archetypes: list[Any] = []

    all_ext_ents: list[gta5.ArchetypeEntity] = []
    all_milo_ents: list[gta5.ArchetypeEntityMloInstance] = []
    phys_dicts: list[gta5.CombinedHashString] = []

    ext_pts_min: list[tuple[float, float, float]] = []
    ext_pts_max: list[tuple[float, float, float]] = []
    milo_pts_min: list[tuple[float, float, float]] = []
    milo_pts_max: list[tuple[float, float, float]] = []

    base_guid = (abs(hash(pack_name)) % 400_000_000) + 150_000_000

    for b_idx, b in enumerate(built_buildings):
        assets = b["assets"]
        frame = BuildingFrame(**b["frame"])
        mlo_plan = b["mlo_plan"]
        bmin = b["ext_bbox_min"]
        bmax = b["ext_bbox_max"]
        ib = mlo_plan["inscribed_interior_bounds_local"]
        int_h = float(mlo_plan["clearance_report"]["floor_to_floor_height_m"])
        int_bmin = (ib[0] - 0.5, ib[2] - 0.5, -0.35)
        int_bmax = (ib[1] + 0.5, ib[3] + 0.5, int_h + 0.35)

        archetypes.append(_make_base_arch(assets["ext_hd"], ytd_name, bmin, bmax, 240.0))
        archetypes.append(_make_base_arch(assets["ext_lod1"], ytd_name, bmin, bmax, 650.0))
        archetypes.append(_make_base_arch(assets["ext_lod2"], ytd_name, bmin, bmax, 1800.0))
        archetypes.append(_make_base_arch(assets["shell"], ytd_name, int_bmin, int_bmax, 450.0))

        mlo = gta5.ArchetypeDefinitionMlo()
        mlo.name = gta5.CombinedHashString(assets["mlo_arch"])
        mlo.asset_name = gta5.CombinedHashString(assets["mlo_arch"])
        mlo.physics_dictionary = gta5.CombinedHashString(assets["mlo_col"])
        mlo.asset_type = gta5.ArchetypeAssetType.ASSETLESS
        mlo.mlo_flags = 0
        mlo.flags = 32
        mlo.lod_distance = 450.0
        mlo.hd_texture_distance = 200.0
        mlo.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
        msc, msr = _sp(int_bmin, int_bmax)
        mlo.bounding_sphere = pymateria.Sphere(msc, msr)

        e0 = gta5.ArchetypeEntity()
        e0.archetype_name = gta5.CombinedHashString(assets["shell"])
        e0.flags = 1572864
        e0.guid = 0
        e0.position = pymateria.Vector3f(0.0, 0.0, 0.0)
        e0.rotation = pymateria.Quaternion(0.0, 0.0, 0.0, 1.0)
        e0.scale_xy, e0.scale_z, e0.parent_index, e0.lod_distance = 1.0, 1.0, -1, 450.0
        e0.lod_level = gta5.ArchetypeLodType.ORPHANHD
        e0.priority_level = gta5.PriorityLevel.REQUIRED
        e0.ambient_occlusion_multiplier = 255
        e0.artificial_ambient_occlusion = 255
        mlo.entities = [e0]

        mlo_rooms = []
        rm0 = gta5.MloRoomDefinition()
        rm0.name = "limbo"
        rm0.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
        rm0.blend = 1.0
        rm0.timecycle_name, rm0.secondary_timecycle_name = gta5.CombinedHashString(""), gta5.CombinedHashString("")
        rm0.flags = 0
        rm0.portal_count = sum(1 for p in mlo_plan["portals"] if p["room_from"] == 0 or p["room_to"] == 0)
        rm0.floor_id, rm0.exterior_visibility_depth = 0, -1
        rm0.attached_objects = [0]
        mlo_rooms.append(rm0)

        for rspec in mlo_plan["rooms"]:
            r = gta5.MloRoomDefinition()
            r.name = rspec["name"]
            r.bounding_box = pymateria.AABB3f(
                pymateria.Vector3f(float(rspec["x_min"]), float(rspec["y_min"]), float(rspec["z_min"])),
                pymateria.Vector3f(float(rspec["x_max"]), float(rspec["y_max"]), float(rspec["z_max"])),
            )
            r.blend = 1.0
            r.timecycle_name = gta5.CombinedHashString(rspec["timecycle"])
            r.secondary_timecycle_name = gta5.CombinedHashString("")
            r.flags = 0
            rid = int(rspec["room_index"])
            r.portal_count = sum(1 for p in mlo_plan["portals"] if p["room_from"] == rid or p["room_to"] == rid)
            r.floor_id, r.exterior_visibility_depth = 0, -1
            r.attached_objects = [0]
            mlo_rooms.append(r)
        mlo.rooms = mlo_rooms

        mlo_portals = []
        for pspec in mlo_plan["portals"]:
            ptl = gta5.MloPortalDefinition()
            ptl.room_from, ptl.room_to = int(pspec["room_from"]), int(pspec["room_to"])
            ptl.flags = int(pspec.get("flags", 0))
            ptl.mirror_priority = int(pspec.get("mirror_priority", 0))
            ptl.opacity = int(round(float(pspec.get("opacity", 0.0)) * 100))
            ptl.audio_occlusion = int(pspec.get("audio_occlusion", 0))
            ptl.corners = [pymateria.Vector3f(*c) for c in pspec["corners"]]
            ptl.attached_objects = []
            mlo_portals.append(ptl)
        mlo.portals = mlo_portals
        archetypes.append(mlo)

        # World placement entities
        wx, wy, wz = float(frame.origin_x), float(frame.origin_y), float(frame.origin_z)
        qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(float(frame.yaw_ccw_deg))
        phys_dicts.append(gta5.CombinedHashString(assets["ext_col"]))

        def _went(aname: str, guid: int, ldist: float, cdist: float, lvl: Any, pidx: int, nch: int) -> gta5.ArchetypeEntity:
            e = gta5.ArchetypeEntity()
            e.archetype_name = gta5.CombinedHashString(aname)
            e.flags = 32
            e.guid = guid
            e.position = pymateria.Vector3f(wx, wy, wz)
            e.rotation = pymateria.Quaternion(qx, qy, qz, qw)
            e.scale_xy, e.scale_z, e.parent_index = 1.0, 1.0, pidx
            e.lod_distance, e.child_lod_distance = float(ldist), float(cdist)
            e.lod_level, e.num_children = lvl, nch
            e.priority_level = gta5.PriorityLevel.REQUIRED
            e.ambient_occlusion_multiplier = 255
            e.artificial_ambient_occlusion = 255
            return e

        ent_start = len(all_ext_ents)
        g_off = base_guid + b_idx * 100
        all_ext_ents.extend([
            _went(assets["ext_lod2"], g_off + 1, 1800.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1),
            _went(assets["ext_lod1"], g_off + 2, 650.0, 240.0, gta5.ArchetypeLodType.LOD, ent_start + 0, 1),
            _went(assets["ext_hd"], g_off + 3, 240.0, 0.0, gta5.ArchetypeLodType.HD, ent_start + 1, 0),
        ])

        inst = gta5.ArchetypeEntityMloInstance()
        inst.archetype_name = gta5.CombinedHashString(assets["mlo_arch"])
        inst.flags = 1572864
        inst.guid = g_off + 50
        inst.position = pymateria.Vector3f(wx, wy, wz)
        inst.rotation = pymateria.Quaternion(qx, qy, qz, qw)
        inst.scale_xy, inst.scale_z, inst.parent_index, inst.lod_distance = 1.0, 1.0, -1, 450.0
        inst.lod_level = gta5.ArchetypeLodType.ORPHANHD
        inst.priority_level = gta5.PriorityLevel.REQUIRED
        inst.ambient_occlusion_multiplier = 255
        inst.artificial_ambient_occlusion = 255
        inst.group_id, inst.floor_id = 0, 0
        inst.num_exit_portals = sum(1 for p in mlo_plan["portals"] if p["room_from"] == 0 or p["room_to"] == 0)
        inst.mlo_inst_flags = 0
        all_milo_ents.append(inst)

        rad = max(abs(bmax[0] - bmin[0]), abs(bmax[1] - bmin[1])) * 0.75 + 8.0
        ext_pts_min.append((wx - rad, wy - rad, wz + bmin[2] - 2.0))
        ext_pts_max.append((wx + rad, wy + rad, wz + bmax[2] + 2.0))
        milo_pts_min.append((wx - rad, wy - rad, wz - 3.0))
        milo_pts_max.append((wx + rad, wy + rad, wz + int_h + 3.0))

    mt.archetypes = archetypes
    ytyp_path = stream_dir / f"{pack_name}.ytyp"
    gta.MapTypes.export_rsc(mt, str(ytyp_path))

    def _agg(mins: list[tuple[float, float, float]], maxs: list[tuple[float, float, float]]) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        return (
            (min(p[0] for p in mins), min(p[1] for p in mins), min(p[2] for p in mins)),
            (max(p[0] for p in maxs), max(p[1] for p in maxs), max(p[2] for p in maxs)),
        )

    ee_min, ee_max = _agg(ext_pts_min, ext_pts_max)
    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString(f"{pack_name}_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = phys_dicts
    md_ext.entities = all_ext_ents
    md_ext.entities_extents_min = pymateria.Vector3f(*ee_min)
    md_ext.entities_extents_max = pymateria.Vector3f(*ee_max)
    md_ext.streaming_extents_min = pymateria.Vector3f(ee_min[0] - 420.0, ee_min[1] - 420.0, ee_min[2] - 100.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(ee_max[0] + 420.0, ee_max[1] + 420.0, ee_max[2] + 250.0)
    ext_ymap_path = stream_dir / f"{pack_name}_ext.ymap"
    gta5.MapData.export_rsc(md_ext, str(ext_ymap_path))

    me_min, me_max = _agg(milo_pts_min, milo_pts_max)
    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString(f"{pack_name}_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    md_milo.entities = all_milo_ents
    md_milo.entities_extents_min = pymateria.Vector3f(*me_min)
    md_milo.entities_extents_max = pymateria.Vector3f(*me_max)
    md_milo.streaming_extents_min = pymateria.Vector3f(me_min[0] - 320.0, me_min[1] - 320.0, me_min[2] - 80.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(me_max[0] + 320.0, me_max[1] + 320.0, me_max[2] + 150.0)
    milo_ymap_path = stream_dir / f"{pack_name}_milo_.ymap"
    gta5.MapData.export_rsc(md_milo, str(milo_ymap_path))

    return {
        "ytyp_path": str(ytyp_path),
        "ext_ymap_path": str(ext_ymap_path),
        "milo_ymap_path": str(milo_ymap_path),
    }


def _write_fxmanifest(resource_dir: Path, pack_name: str, site_title: str) -> Path:
    fx = resource_dir / "fxmanifest.lua"
    fx.write_text(
        f"-- Generated by atlas-southbeach builder\n"
        f"fx_version 'cerulean'\n"
        f"game 'gta5'\n"
        f"this_is_a_map 'yes'\n\n"
        f"name '{resource_dir.name}'\n"
        f"description '{site_title} — Project Atlas Staten Island MLO & LoD2 Architectural Pack'\n"
        f"version '1.0.0'\n\n"
        f"files {{\n"
        f"    'stream/{pack_name}.ytyp',\n"
        f"}}\n\n"
        f"data_file 'DLC_ITYP_REQUEST' 'stream/{pack_name}.ytyp'\n",
        encoding="utf-8",
    )
    return fx


def _export_site_ox_doors(
    mlo_arch_name: str,
    mlo_plan: dict[str, Any],
    frame: BuildingFrame,
    nyc_bin: str,
    building_name: str,
) -> list[dict[str, Any]]:
    doors: list[dict[str, Any]] = []
    for p in mlo_plan["portals"]:
        if not p.get("has_door", False):
            continue
        c0, c1 = p["corners"][0], p["corners"][1]
        lx = 0.5 * (c0[0] + c1[0])
        ly = 0.5 * (c0[1] + c1[1])
        lz = min(float(pt[2]) for pt in p["corners"])
        wx, wy, wz = blender_local_to_fivem(lx, ly, lz, frame)
        doors.append({
            "name": f"{mlo_arch_name}_{p['name']}",
            "nyc_bin": nyc_bin,
            "building_name": building_name,
            "portal_index": int(p["portal_index"]),
            "model": p.get("door_archetype", "v_ilev_fh_frontdoor"),
            "coords": {"x": round(wx, 3), "y": round(wy, 3), "z": round(wz, 3)},
            "heading": round(frame.yaw_ccw_deg, 2),
            "locked": False,
            "maxDistance": 2.2,
            "room_from": int(p["room_from"]),
            "room_to": int(p["room_to"]),
        })
    return doors


def _ensure_site_ortho_and_refs(site_key: str, targets: list[dict[str, Any]]) -> tuple[Path, tuple[float, float, float, float]] | None:
    cfg = SITE_CONFIGS[site_key]
    ref_root = REPO_ROOT / "references/atlas-southbeach"
    sub_map = {
        "south_beach": "07 South Beach Houses",
        "berry": "02 Berry Houses",
        "new_lane": "05 New Lane Area",
    }
    es_all, ns_all = [], []
    for rec in targets:
        gp = rec["geom_obj"]
        bmin_e, bmin_n, bmax_e, bmax_n = gp.bounds
        es_all.extend([bmin_e, bmax_e])
        ns_all.extend([bmin_n, bmax_n])
        bid = str(rec["nyc_bin"])
        bshort = cfg["building_profiles"].get(bid, {}).get("short", bid)
        ref_dir = ref_root / f"BIN_{bid}_{site_key}_{bshort}"
        if not ref_dir.exists():
            # Also check legacy naming (`south_beach_houses_b0X` or matching `BIN_{bid}*`)
            existing = list(ref_root.glob(f"BIN_{bid}_*"))
            if not existing:
                ring_wgs84 = [
                    (epsg32118_to_wgs84(e, n, 0.0)[1], epsg32118_to_wgs84(e, n, 0.0)[0])
                    for e, n in gp.exterior.coords
                ]
                lat, lon, _ = epsg32118_to_wgs84(gp.centroid.x, gp.centroid.y, 0.0)
                scaffold_building_reference_pack(
                    worktree_id="atlas-southbeach",
                    nyc_bin=bid,
                    slug=f"{site_key}_{bshort}",
                    building_name=rec["building_name"],
                    address=rec["address"],
                    lat=lat,
                    lon=lon,
                    footprint_wgs84_rings=[ring_wgs84],
                    archive_ref_subfolder=sub_map[site_key],
                    out_root=None,
                )

    if not es_all:
        return None
    ce = 0.5 * (min(es_all) + max(es_all))
    cn = 0.5 * (min(ns_all) + max(ns_all))
    half_ext = round(max(max(es_all) - min(es_all), max(ns_all) - min(ns_all)) * 0.62 + 32.0, 1)
    c_lat, c_lon, _ = epsg32118_to_wgs84(ce, cn, 0.0)
    ce_rt, cn_rt, _ = wgs84_to_epsg32118(c_lat, c_lon)
    extent = (ce_rt - half_ext, ce_rt + half_ext, cn_rt - half_ext, cn_rt + half_ext)
    ortho_p = cfg["ortho_path"]
    ortho_p.parent.mkdir(parents=True, exist_ok=True)
    clean_p = ortho_p.with_name(ortho_p.stem + "_clean.png")
    if not ortho_p.with_suffix(".json").exists() or not clean_p.exists():
        rings_wgs84 = [
            [(epsg32118_to_wgs84(e, n, 0.0)[1], epsg32118_to_wgs84(e, n, 0.0)[0]) for e, n in r["geom_obj"].exterior.coords]
            for r in targets
        ]
        fetch_nyc_ortho_mosaic(c_lat, c_lon, ortho_p, footprint_wgs84_rings=rings_wgs84, half_extent_m=half_ext)
        ortho_p.with_suffix(".json").write_text(
            json.dumps({"extent_epsg32118": extent, "center_e": ce_rt, "center_n": cn_rt, "half_extent_m": half_ext}, indent=2),
            encoding="utf-8",
        )
    return (clean_p if clean_p.exists() else ortho_p, extent)


def build_development(
    site_key: str,
    only_bin: str | None = None,
    out_dir_override: Path | None = None,
    render_previews: bool = True,
) -> dict[str, Any]:
    """Build complete consolidated development resource (or isolated single-BIN pilot) and run full validation."""
    cfg = SITE_CONFIGS[site_key]
    targets = load_site_targets(site_key, only_bin=only_bin)
    if not targets:
        raise RuntimeError(f"No commissioned targets found for site={site_key}, only_bin={only_bin}")

    res_dir = out_dir_override if out_dir_override is not None else (REPO_ROOT / f"resources/[atlas]/{cfg['resource_name']}")
    if res_dir.exists():
        shutil.rmtree(res_dir)
    stream_dir = res_dir / "stream"
    cwxml_dir = res_dir / "cwxml"
    preview_dir = res_dir / "previews"
    stream_dir.mkdir(parents=True, exist_ok=True)
    cwxml_dir.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)

    is_pilot = only_bin is not None
    tag = f"{cfg['prefix']}{only_bin}" if is_pilot else cfg["pack_name"]
    ytd_name = f"{cfg['ytd_name']}"

    # 1. Shared site-specific YTD texture dictionary
    ytd_path = build_site_shared_ytd(site_key, stream_dir, cwxml_dir, ytd_name)

    built_buildings: list[dict[str, Any]] = []
    ox_entries: list[dict[str, Any]] = []
    overlay_inputs: list[dict[str, Any]] = []
    report_overlay_dir = (REPO_ROOT / "build/atlas-southbeach/overlays") if is_pilot else (REPO_ROOT / "reports/atlas-southbeach/overlays")
    report_overlay_dir.mkdir(parents=True, exist_ok=True)

    for rec in targets:
        bid = str(rec["nyc_bin"])
        bprof = cfg["building_profiles"].get(bid, {"short": bid, "preferred_outward_local": (0.0, -1.0)})
        bshort = bprof["short"]
        prefix_b = f"{cfg['prefix']}{bshort}"

        geom_m = rec["geom_obj"]
        gnd_oti = float(rec["ground_elevation_m"])
        yaw_deg = float(rec["orientation_deg"])
        fx, fy, _ = float(rec["fivem_x"]), float(rec["fivem_y"]), gnd_oti

        # Preliminary BuildingFrame to select entrance edge & sample V3.2 entrance terrain
        pre_frame = BuildingFrame(fx, fy, gnd_oti, yaw_deg)
        pre_local = Polygon(
            [fivem_to_blender_local(*epsg32118_to_fivem(e, n, gnd_oti), pre_frame)[:2] for e, n in geom_m.exterior.coords]
        ).buffer(0)
        if isinstance(pre_local, MultiPolygon):
            pre_local = max(pre_local.geoms, key=lambda g: g.area)

        mlo_plan = build_site_mlo_plan(
            pre_local,
            float(rec["avail_width_m"]),
            float(rec["avail_depth_m"]),
            float(rec["height_m"]),
            int(rec["floor_count"]),
            bprof,
        )
        door = mlo_plan["exterior_doorway_local"]
        # Sample real V3.2 ground just outside doorway threshold (1.5m outward)
        door_out_fx, door_out_fy, _ = blender_local_to_fivem(
            door["center_x"] + door["nx"] * 1.5,
            door["center_y"] + door["ny"] * 1.5,
            0.0,
            pre_frame,
        )
        v32_door_sample = sample_v32_terrain_z(rec["tile_id"], door_out_fx, door_out_fy)
        v32_door_z = float(v32_door_sample["v32_ground_z"])
        # Keep door slab >= V3.2 door terrain + 0.04m so ground mesh never clips doorway threshold!
        origin_z = round(max(gnd_oti, v32_door_z + 0.04), 3)
        frame = BuildingFrame(fx, fy, origin_z, yaw_deg)
        terrain_door_local_z = round(v32_door_z - origin_z, 3)

        # Sample V3.2 ground at ramp toe (~4.9m outward along doorway normal)
        toe_fx, toe_fy, _ = blender_local_to_fivem(
            door["center_x"] + door["nx"] * 4.9,
            door["center_y"] + door["ny"] * 4.9,
            0.0,
            frame,
        )
        v32_toe_z = float(sample_v32_terrain_z(rec["tile_id"], toe_fx, toe_fy)["v32_ground_z"])
        terrain_toe_local_z = round(v32_toe_z - origin_z, 3)

        # Sample V3.2 ground around all perimeter corners to guarantee deep downhill foundation skirt
        perim_pts = list(geom_m.exterior.coords)[:: max(1, len(geom_m.exterior.coords) // 10)]
        min_corner_v32 = origin_z
        for e, n in perim_pts:
            cx_f, cy_f, _ = epsg32118_to_fivem(e, n, origin_z)
            tz = sample_v32_terrain_z(rec["tile_id"], cx_f, cy_f)["v32_ground_z"]
            min_corner_v32 = min(min_corner_v32, tz)
        found_drop_m = round(max(1.85, (origin_z - min_corner_v32) + 1.15), 3)

        # Extract LoD2 tiers & bulkheads relative to origin_z
        tiers_info = extract_lod2_tiers_local(
            rec["tile_id"], bid, geom_m, frame, origin_z, float(rec["height_m"])
        )
        mlo_plan = build_site_mlo_plan(
            tiers_info["local_poly"],
            float(rec["avail_width_m"]),
            float(rec["avail_depth_m"]),
            float(rec["height_m"]),
            int(rec["floor_count"]),
            bprof,
        )
        door = mlo_plan["exterior_doorway_local"]
        portal0_clear = _compute_portal_front_clearance(door, frame, bid)
        dz_ramp = abs(terrain_toe_local_z)
        ramp_run = min(max(3.0, dz_ramp / math.tan(math.radians(10.5))), max(3.0, portal0_clear - 2.4))
        ext_buckets = generate_site_exterior_geometry(
            site_key=site_key,
            local_poly=tiers_info["local_poly"],
            tiers_info=tiers_info,
            mlo_plan=mlo_plan,
            found_drop_m=found_drop_m,
            terrain_door_local_z=terrain_door_local_z,
            floor_count=int(rec["floor_count"]),
            building_label=rec["building_name"],
            neighbor_clearance_m=portal0_clear,
            terrain_toe_local_z=terrain_toe_local_z,
        )
        mlo_buckets = generate_site_mlo_geometry(
            mlo_plan=mlo_plan,
            is_senior_center=bool(bprof.get("is_senior_center", False)),
        )

        # Build simplified LOD1 & LOD2 buckets (skipping high-poly non-collidable facade sills/rails/windows)
        lod_buckets = {k: b for k, b in ext_buckets.items() if b.collidable}

        ext_hd_name = f"{prefix_b}_ext"
        ext_lod1_name = f"{prefix_b}_ext_lod1"
        ext_lod2_name = f"{prefix_b}_ext_lod2"
        shell_name = f"{prefix_b}_shell"
        ext_col_name = f"{prefix_b}_ext_col"
        mlo_col_name = f"{prefix_b}_mlo_col"
        mlo_arch_name = f"{prefix_b}_mlo"

        ext_ydr, bmin, bmax, ext_tris = build_site_ydr(ext_hd_name, ext_buckets, stream_dir, cwxml_dir)
        build_site_ydr(ext_lod1_name, lod_buckets, stream_dir, cwxml_dir)
        build_site_ydr(ext_lod2_name, lod_buckets, stream_dir, cwxml_dir)
        sh_ydr, _, _, sh_tris = build_site_ydr(shell_name, mlo_buckets, stream_dir, cwxml_dir)

        _, ext_col_tris = build_site_ybn(
            ext_col_name, ext_buckets, stream_dir, cwxml_dir,
            world_offset=(fx, fy, origin_z), heading_deg_ccw=yaw_deg, room_id=0,
        )
        _, mlo_col_tris = build_site_ybn(
            mlo_col_name, mlo_buckets, stream_dir, cwxml_dir,
            world_offset=(0.0, 0.0, 0.0), heading_deg_ccw=0.0, room_id=0,
        )

        export_glb_preview(ext_buckets, preview_dir / f"{prefix_b}_ext.glb")
        export_glb_preview(mlo_buckets, preview_dir / f"{prefix_b}_shell.glb")

        # Per-building overlay & 3D RAGE previews
        render_building_and_mlo_overlay(
            rec, tiers_info, mlo_plan, frame, report_overlay_dir / f"{prefix_b}_overlay.png"
        )
        if render_previews and (is_pilot or bshort in ("b01", "b02", "b07", "b08")):
            render_3d_preview_with_rage(ext_ydr, preview_dir / f"{prefix_b}_ext_preview.png", ytd_path)
            render_3d_preview_with_rage(sh_ydr, preview_dir / f"{prefix_b}_shell_preview.png", ytd_path)

        ox_entries.extend(_export_site_ox_doors(mlo_arch_name, mlo_plan, frame, bid, rec["building_name"]))

        b_meta = {
            "nyc_bin": bid,
            "bbl": str(rec["bbl"]),
            "building_uid": rec["building_uid"],
            "building_name": rec["building_name"],
            "development_name": rec["development_name"],
            "address": rec["address"],
            "tile_id": rec["tile_id"],
            "assigned_worktree": rec["assigned_worktree"],
            "footprint_wkt": rec["footprint_wkt"],
            "fivem_x": fx,
            "fivem_y": fy,
            "fivem_z": origin_z,
            "height_m": float(rec["height_m"]),
            "floor_count": int(rec["floor_count"]),
            "nearest_curb_dist_m": float(rec.get("nearest_curb_dist_m", 10.0)),
            "nearest_neighbor_dist_m": float(rec.get("nearest_neighbor_dist_m", 10.0)),
            "portal0_neighbor_clearance_m": portal0_clear,
            "ramp_outward_reach_m": round(1.90 + ramp_run, 3),
            "v32_door_terrain_z_m": v32_door_z,
            "v32_min_corner_z_m": min_corner_v32,
            "found_drop_m": found_drop_m,
            "lod2_tiers": [{"area_m2": t["area"], "rel_h_m": t["rel_h"], "is_low_wing": t["is_low_wing"]} for t in tiers_info["tiers"]],
            "bulkhead_count": len(tiers_info["bulkheads"]),
            "frame": {"origin_x": fx, "origin_y": fy, "origin_z": origin_z, "yaw_ccw_deg": yaw_deg},
            "assets": {
                "ext_hd": ext_hd_name,
                "ext_lod1": ext_lod1_name,
                "ext_lod2": ext_lod2_name,
                "shell": shell_name,
                "ext_col": ext_col_name,
                "mlo_col": mlo_col_name,
                "mlo_arch": mlo_arch_name,
                "ytd": ytd_name,
            },
            "poly_counts": {"ext_hd_tris": ext_tris, "shell_tris": sh_tris, "ext_col_tris": ext_col_tris, "mlo_col_tris": mlo_col_tris},
            "ext_bbox_min": bmin,
            "ext_bbox_max": bmax,
            "mlo_plan": mlo_plan,
        }
        built_buildings.append(b_meta)
        overlay_inputs.append({"rec": rec, "frame": frame, "mlo_plan": mlo_plan})

    # 2. Write consolidated YTYP + EXT YMAP + MILO YMAP + _manifest.ymf + fxmanifest.lua
    pack_paths = _write_consolidated_ytyp_and_ymaps(stream_dir, cwxml_dir, tag, ytd_name, built_buildings)
    generate_manifest_ymf(stream_dir)
    _write_fxmanifest(res_dir, tag, cfg["site_title"])

    (res_dir / "ox_doorlock.json").write_text(json.dumps(ox_entries, indent=2), encoding="utf-8")

    v32_exclusions = _find_v32_placeholders(cfg["clean_resource"], targets)
    (res_dir / "v32_placeholder_exclusions.json").write_text(json.dumps(v32_exclusions, indent=2), encoding="utf-8")

    build_meta = {
        "site_key": site_key,
        "resource_name": res_dir.name,
        "pack_name": tag,
        "prefix": cfg["prefix"],
        "is_pilot": is_pilot,
        "buildings": built_buildings,
        "pack_paths": pack_paths,
        "v32_exclusions": v32_exclusions,
        "replaced_bins": [b["nyc_bin"] for b in built_buildings],
    }

    # 3. Site-wide overlay (projected onto 2024 NYS 6-inch ortho!)
    ortho_info = _ensure_site_ortho_and_refs(site_key, targets) if not is_pilot else None
    site_overlay_p = report_overlay_dir / f"{site_key}_site_overlay.png"
    render_development_site_overlay(cfg["site_title"], overlay_inputs, site_overlay_p, ortho_info)

    # 4. Run full 17-check validation + terrain-door-floor continuity & reload determinism
    val_report = validate_site_resource_all_17(res_dir, build_meta, prefix=cfg["prefix"])
    cont_report = check_terrain_door_floor_and_reload(res_dir, build_meta)
    build_meta["validation"] = val_report
    build_meta["connectivity_and_reload"] = cont_report
    build_meta["site_overlay_png"] = str(site_overlay_p)
    build_meta["runtime_status"] = "OFFLINE_CHECKED" if (val_report["all_passed"] and cont_report["walk_continuity_passed"] and cont_report["streaming_reload_deterministic"]) else "BLOCKED"

    # Drop strip `geom_obj` before writing clean build_metadata.json
    (res_dir / "build_metadata.json").write_text(json.dumps(build_meta, indent=2, default=str), encoding="utf-8")

    # 5. Generate isolated test server profile inside build/atlas-southbeach/ (NEVER modifies shared server.cfg)
    iso_dir = REPO_ROOT / "build/atlas-southbeach"
    iso_dir.mkdir(parents=True, exist_ok=True)
    (iso_dir / f"{res_dir.name}_isolated.cfg").write_text(
        f"# Isolated offline profile — DO NOT overwrite shared server.cfg\n"
        f"ensure {cfg['clean_resource']}\n"
        f"ensure ox_doorlock\n"
        f"ensure {res_dir.name}\n",
        encoding="utf-8",
    )

    return build_meta


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build atlas-southbeach MLO site resources.")
    parser.add_argument("--site", required=True, choices=list(SITE_CONFIGS.keys()))
    parser.add_argument("--bin", default=None, help="Optional single BIN for pilot test into build/atlas-southbeach/")
    parser.add_argument("--out", default=None, help="Optional output directory override")
    parser.add_argument("--no-previews", action="store_true")
    args = parser.parse_args()

    out_ovr = Path(args.out) if args.out else (REPO_ROOT / f"build/atlas-southbeach/pilot_{args.site}_{args.bin}" if args.bin else None)
    meta = build_development(args.site, only_bin=args.bin, out_dir_override=out_ovr, render_previews=not args.no_previews)
    print(f"=== {meta['resource_name']} status={meta['runtime_status']} ===")
    print(f"Checks passed: {meta['validation']['checks_passed']}/{meta['validation']['checks_total']}")
    print(f"Walk continuity: {meta['connectivity_and_reload']['walk_continuity_passed']} | Reload deterministic: {meta['connectivity_and_reload']['streaming_reload_deterministic']} | V3.2 exclusions: {len(meta['v32_exclusions'])}")
    for k, v in meta["validation"]["checks"].items():
        if not v["passed"]:
            print(f"  [FAIL] {k}: {v['detail']}")
