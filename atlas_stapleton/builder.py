"""Build Orchestrator for Project Atlas Worktree 03 (`atlas-stapleton`).

Provides two staged entry points enforcing the worktree production sequence:
1. `build_stage1_first_building_gate()`: Builds ONLY the pilot adopted Building 3
   (`BIN 5108861`, 27/29 Warren St) into an isolated staging resource
   (`build/atlas-stapleton/b03_gate/`), runs the 17-check `atlas_foundation.validator`,
   `rage resource info`, `rage manifest generate --exe`, 3D `rage screenshot` multi-view renders,
   `rage plot` Floor 1 (`Z=0.0`) & Floor 2 (`Z=3.65`) plans, GLB preview, and continuous 3D
   walkability raycasts before scaling to the remaining 5 buildings.
2. `build_consolidated_stapleton_resource()`: Builds the final consolidated FiveM resource at
   `resources/[atlas]/atlas_stapleton/` with 4 instanced exterior building variants -> 6 instances,
   6 isolated multi-floor MLO archetypes (`atst_b01_mlo`..`atst_b06_mlo`), 3 parcel ancillary shells,
   on-site courts/paths/lawns/fencing/benches/trees (`site_grounds.py`), 3 consolidated YMAPs +
   `atst_stapleton.ytyp` + `_manifest.ymf` (`--exe`), per-building 17-check validation mirrors,
   paired cross-building tests (`B02` vs `B03`), and `atlas-integration` fragment + V3.2 exclusion export.
"""

from __future__ import annotations

import json
import math
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from shapely.geometry import MultiPolygon

from atlas_foundation import FRAGMENTS_DIR, REPO_ROOT
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH
from atlas_foundation.asset_pipeline import ArchMeshBucket, build_ybn_from_buckets
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.coords import blender_local_to_fivem, epsg32118_to_fivem, yaw_deg_to_gta_entity_quat
from atlas_foundation.integrate import integrate_fragments, write_worktree_fragment
from atlas_foundation.validator import render_footprint_mesh_overlay, validate_building_resource
from atlas_stapleton import (
    ASSET_PREFIX,
    BRANCH_NAME,
    BUILD_DIR,
    REPORTS_DIR,
    RESOURCE_DIR,
    RESOURCE_NAME,
    WORKTREE_ID,
)
from atlas_stapleton.architecture import build_ancillary_parcel_shells, build_variant_exterior_assets, generate_variant_exterior_buckets
from atlas_stapleton.materials import ATST_YTD_NAME, build_atst_shared_ytd, build_atst_ybn_from_buckets, build_atst_ydr_from_buckets, export_atst_glb_preview
from atlas_stapleton.mlo_interior import (
    ROOF_F2_TOP_Z,
    compute_mlo_layout_spec,
    generate_mlo_shell_and_collision,
)
from atlas_stapleton.reconcile import build_reconciliation_and_classification
from atlas_stapleton.site_grounds import build_site_grounds_assets, load_parcel_and_exclusions
from atlas_stapleton.validator_ext import (
    generate_atst_manifest_ymf,
    render_drawable_qc_grid,
    render_mlo_floor_plan_plot,
    verify_building_walkability,
    verify_cross_instance_isolation,
)


def _sphere(bmin: tuple[float, float, float], bmax: tuple[float, float, float]) -> tuple[pymateria.Vector3f, float]:
    cx = 0.5 * (bmin[0] + bmax[0])
    cy = 0.5 * (bmin[1] + bmax[1])
    cz = 0.5 * (bmin[2] + bmax[2])
    r = math.sqrt((bmax[0] - cx) ** 2 + (bmax[1] - cy) ** 2 + (bmax[2] - cz) ** 2)
    return pymateria.Vector3f(cx, cy, cz), float(r)


def _make_base_arch(
    name: str,
    tx_dict: str,
    bmin: tuple[float, float, float],
    bmax: tuple[float, float, float],
    lod_dist: float,
    phys_dict: str | None = None,
) -> gta5.ArchetypeDefinition:
    a = gta5.ArchetypeDefinition()
    a.name = gta5.CombinedHashString(name)
    a.asset_name = gta5.CombinedHashString(name)
    a.texture_dictionary = gta5.CombinedHashString(tx_dict)
    a.physics_dictionary = gta5.CombinedHashString(phys_dict if phys_dict is not None else name)
    a.asset_type = gta5.ArchetypeAssetType.DRAWABLE
    a.flags = 32
    a.lod_distance = float(lod_dist)
    a.hd_texture_distance = float(min(180.0, lod_dist))
    a.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*bmin), pymateria.Vector3f(*bmax))
    sc, sr = _sphere(bmin, bmax)
    a.bounding_sphere = pymateria.Sphere(sc, sr)
    return a


def _make_mlo_archetype(spec: dict[str, Any]) -> tuple[gta5.ArchetypeDefinition, gta5.ArchetypeDefinitionMlo]:
    """Create `<shell_arch>` + `<mlo_arch>` `MapTypes` definitions for one isolated building interior."""
    ib = spec["inscribed_interior_bounds_local"]
    int_bmin = (float(ib[0]) - 0.35, float(ib[2]) - 0.35, -0.30)
    int_bmax = (float(ib[1]) + 0.35, float(ib[3]) + 0.35, ROOF_F2_TOP_Z + 0.30)

    arch_shell = _make_base_arch(spec["shell_name"], ATST_YTD_NAME, int_bmin, int_bmax, 450.0)

    mlo = gta5.ArchetypeDefinitionMlo()
    mlo.name = gta5.CombinedHashString(spec["mlo_name"])
    mlo.asset_name = gta5.CombinedHashString(spec["mlo_name"])
    mlo.physics_dictionary = gta5.CombinedHashString(spec["col_name"])
    mlo.asset_type = gta5.ArchetypeAssetType.ASSETLESS
    mlo.mlo_flags = 0
    mlo.flags = 32
    mlo.lod_distance = 450.0
    mlo.hd_texture_distance = 200.0
    mlo.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
    msc, msr = _sphere(int_bmin, int_bmax)
    mlo.bounding_sphere = pymateria.Sphere(msc, msr)

    def _mlo_ent(arch: str, x: float, y: float, z: float, yaw: float = 0.0, ldist: float = 450.0) -> gta5.ArchetypeEntity:
        e = gta5.ArchetypeEntity()
        e.archetype_name = gta5.CombinedHashString(arch.lower())
        e.flags = 1572864
        e.guid = 0
        e.position = pymateria.Vector3f(float(x), float(y), float(z))
        qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(float(yaw))
        e.rotation = pymateria.Quaternion(qx, qy, qz, qw)
        e.scale_xy, e.scale_z, e.parent_index, e.lod_distance = 1.0, 1.0, -1, float(ldist)
        e.lod_level = gta5.ArchetypeLodType.ORPHANHD
        e.priority_level = gta5.PriorityLevel.REQUIRED
        e.ambient_occlusion_multiplier = 255
        e.artificial_ambient_occlusion = 255
        return e

    mlo_ents: list[gta5.ArchetypeEntity] = [_mlo_ent(spec["shell_name"], 0.0, 0.0, 0.0, 0.0, 450.0)]
    room_extras: dict[int, list[int]] = {}
    for prop in spec["interior_props"]:
        idx = len(mlo_ents)
        mlo_ents.append(_mlo_ent(prop["arch"], prop["x"], prop["y"], prop["z"], prop.get("yaw_deg", 0.0), 120.0))
        room_extras.setdefault(int(prop["room_index"]), []).append(idx)

    # Door entities are attached strictly to their own portal's `attached_objects`
    portal_door_idx: dict[int, list[int]] = {}
    for dp in spec["door_props"]:
        idx = len(mlo_ents)
        mlo_ents.append(_mlo_ent(dp["arch"], dp["x"], dp["y"], dp["z"], dp.get("yaw_deg", 0.0), 140.0))
        portal_door_idx.setdefault(int(dp["portal_index"]), []).append(idx)

    mlo.entities = mlo_ents

    rooms_out: list[gta5.MloRoomDefinition] = []
    rm0 = gta5.MloRoomDefinition()
    rm0.name = "limbo"
    rm0.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
    rm0.blend = 1.0
    rm0.timecycle_name = gta5.CombinedHashString("")
    rm0.secondary_timecycle_name = gta5.CombinedHashString("")
    rm0.flags = 0
    rm0.portal_count = sum(1 for p in spec["portals"] if p["room_from"] == 0 or p["room_to"] == 0)
    rm0.floor_id, rm0.exterior_visibility_depth = 0, -1
    rm0.attached_objects = [0]
    rooms_out.append(rm0)

    for rspec in spec["rooms"]:
        r = gta5.MloRoomDefinition()
        r.name = rspec["name"]
        r.bounding_box = pymateria.AABB3f(
            pymateria.Vector3f(rspec["x_min"] - 0.12, rspec["y_min"] - 0.12, rspec["z_min"] - 0.08),
            pymateria.Vector3f(rspec["x_max"] + 0.12, rspec["y_max"] + 0.12, rspec["z_max"] + 0.12),
        )
        r.blend = 1.0
        r.timecycle_name = gta5.CombinedHashString(rspec.get("timecycle", "int_cleanapt"))
        r.secondary_timecycle_name = gta5.CombinedHashString("")
        r.flags = 0
        rid = int(rspec["room_index"])
        r.portal_count = sum(1 for p in spec["portals"] if p["room_from"] == rid or p["room_to"] == rid)
        r.floor_id = int(rspec.get("floor", 1)) - 1
        r.exterior_visibility_depth = -1
        r.attached_objects = [0] + room_extras.get(rid, [])
        rooms_out.append(r)
    mlo.rooms = rooms_out

    portals_out: list[gta5.MloPortalDefinition] = []
    for pspec in spec["portals"]:
        ptl = gta5.MloPortalDefinition()
        ptl.room_from, ptl.room_to = int(pspec["room_from"]), int(pspec["room_to"])
        ptl.flags = int(pspec.get("flags", 0))
        ptl.mirror_priority = 0
        ptl.opacity = 0
        ptl.audio_occlusion = 0
        ptl.corners = [pymateria.Vector3f(*c) for c in pspec["corners"]]
        ptl.attached_objects = portal_door_idx.get(int(pspec["portal_index"]), [])
        portals_out.append(ptl)
    mlo.portals = portals_out

    return arch_shell, mlo


def _make_world_entity(
    aname: str,
    guid: int,
    xyz: tuple[float, float, float],
    yaw_deg_ccw: float,
    ldist: float,
    cdist: float,
    lvl: gta5.ArchetypeLodType,
    pidx: int,
    nch: int,
) -> gta5.ArchetypeEntity:
    e = gta5.ArchetypeEntity()
    e.archetype_name = gta5.CombinedHashString(aname)
    e.flags = 32
    e.guid = int(guid)
    e.position = pymateria.Vector3f(float(xyz[0]), float(xyz[1]), float(xyz[2]))
    qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(float(yaw_deg_ccw))
    e.rotation = pymateria.Quaternion(qx, qy, qz, qw)
    e.scale_xy, e.scale_z, e.parent_index = 1.0, 1.0, int(pidx)
    e.lod_distance, e.child_lod_distance = float(ldist), float(cdist)
    e.lod_level, e.num_children = lvl, int(nch)
    e.priority_level = gta5.PriorityLevel.REQUIRED
    e.ambient_occlusion_multiplier = 255
    e.artificial_ambient_occlusion = 255
    return e


def _make_milo_instance(spec: dict[str, Any], guid: int, xyz: tuple[float, float, float], yaw_deg_ccw: float) -> gta5.ArchetypeEntityMloInstance:
    inst = gta5.ArchetypeEntityMloInstance()
    inst.archetype_name = gta5.CombinedHashString(spec["mlo_name"])
    inst.flags = 1572864
    inst.guid = int(guid)
    inst.position = pymateria.Vector3f(float(xyz[0]), float(xyz[1]), float(xyz[2]))
    qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(float(yaw_deg_ccw))
    inst.rotation = pymateria.Quaternion(qx, qy, qz, qw)
    inst.scale_xy, inst.scale_z, inst.parent_index, inst.lod_distance = 1.0, 1.0, -1, 450.0
    inst.lod_level = gta5.ArchetypeLodType.ORPHANHD
    inst.priority_level = gta5.PriorityLevel.REQUIRED
    inst.ambient_occlusion_multiplier = 255
    inst.artificial_ambient_occlusion = 255
    inst.group_id, inst.floor_id = 0, 0
    inst.num_exit_portals = sum(1 for p in spec["portals"] if p["room_from"] == 0 or p["room_to"] == 0)
    inst.mlo_inst_flags = 0
    return inst


def _write_fxmanifest(resource_dir: Path, ytyp_names: list[str], extra_lines: list[str] | None = None) -> Path:
    lines = [
        "fx_version 'cerulean'",
        "game 'gta5'",
        "",
        "author 'Project Atlas Worktree 03 (atlas-stapleton)'",
        "description 'NYCHA Stapleton Houses reconciled residential blocks, open-air galleries, MLOs & grounds'",
        "version '1.0.0'",
        "",
        "this_is_a_map 'yes'",
        "",
        "files {",
        "    'stream/*.ymf',",
        "    'stream/*.ytd',",
        "    'stream/*.ydr',",
        "    'stream/*.ybn',",
        "    'stream/*.ytyp',",
        "    'stream/*.ymap',",
        "}",
        "",
    ]
    for yt in ytyp_names:
        lines.append(f"data_file 'DLC_ITYP_REQUEST' 'stream/{yt}.ytyp'")
    if extra_lines:
        lines.extend(extra_lines)
    p = resource_dir / "fxmanifest.lua"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _build_metadata_dict_for_validator(
    r: dict[str, Any],
    spec: dict[str, Any],
    ext_names: tuple[str, str, str, str],
    ext_bmin: tuple[float, float, float],
    ext_bmax: tuple[float, float, float],
    render_files: list[str],
) -> dict[str, Any]:
    """Build exact `build_metadata.json` schema consumed by `atlas_foundation.validator.validate_building_resource`."""
    wx, wy, wz = r["fivem_anchor_xyz"]
    yaw = float(r["orientation_deg_ccw"])
    ed = spec["exterior_doorway_local"]
    return {
        "nyc_bin": r["nyc_bin"],
        "building_number": r["building_number"],
        "assigned_worktree": WORKTREE_ID,
        "asset_prefix": ASSET_PREFIX,
        "prototype_variant": r["prototype_variant"],
        "mlo_variant": r["mlo_variant"],
        "world_anchor_fivem_xyz": [wx, wy, wz],
        "heading_deg_ccw": yaw,
        "ext_drawable": ext_names[0],
        "ext_lod1": ext_names[1],
        "ext_lod2": ext_names[2],
        "ext_col": ext_names[3],
        "ext_bbox_local_min": list(ext_bmin),
        "ext_bbox_local_max": list(ext_bmax),
        "foundation_drop_m": round(abs(float(ext_bmin[2])), 3),
        "mlo_plan": {
            "mlo_name": spec["mlo_name"],
            "shell_name": spec["shell_name"],
            "col_name": spec["col_name"],
            "inscribed_interior_bounds_local": list(spec["inscribed_interior_bounds_local"]),
            "exterior_doorway_local": {
                "center_x": ed["x"],
                "y_face": ed["y_ext_face"],
                "x": ed["x"],
                "y": ed["y_ext_face"],
                "y_ext_face": ed["y_ext_face"],
                "y_int_face": ed["y_int_face"],
                "width_m": ed["width_m"],
                "height_m": ed["height_m"],
                "sill_z": ed["sill_z"],
                "z0": 0.0,
                "z1": ed["height_m"],
                "world_xyz": list(blender_local_to_fivem(ed["x"], ed["y_ext_face"] - 0.15, 0.0, (wx, wy, wz), yaw)),
            },
            "rooms": spec["rooms"],
            "portals": spec["portals"],
            "exterior_apertures": spec["exterior_apertures"],
            "clearance_report": spec["clearance_report"],
            "stair_ramp": {
                "x_min": float(spec["bounds_local"]["x_f1_min"]),
                "x_max": float(spec["bounds_local"]["x_f2_max"]),
                "y_start": float(spec["bounds_local"]["y_stair_start"]),
                "y_end": float(spec["bounds_local"]["y_stair_end"]),
                "slope_deg": float(spec["clearance_report"]["stair_slope_deg"]),
            },
            "door_props": spec["door_props"],
            "interior_props_count": len(spec["interior_props"]),
        },
        "render_files": render_files,
    }


def build_stage1_first_building_gate(clean_first: bool = True) -> dict[str, Any]:
    """Stage 1 Gate: Build ONLY Building 3 (`BIN 5108861`, pilot adopted) first and run every check."""
    gate_dir = BUILD_DIR / "b03_gate"
    if clean_first and gate_dir.exists():
        shutil.rmtree(gate_dir)
    stream_dir = gate_dir / "stream"
    cwxml_dir = gate_dir / "cwxml"
    glb_dir = gate_dir / "glb"
    renders_dir = gate_dir / "renders"
    for d in (stream_dir, cwxml_dir, glb_dir, renders_dir):
        d.mkdir(parents=True, exist_ok=True)

    rec = build_reconciliation_and_classification(gate_dir / "reports")
    r3 = next(row for row in rec["six_row_reconciliation"] if row["nyc_bin"] == "5108861")
    wx, wy, wz = r3["fivem_anchor_xyz"]
    yaw = float(r3["orientation_deg_ccw"])

    ytd_path = build_atst_shared_ytd(stream_dir, cwxml_dir=cwxml_dir)
    spec3 = compute_mlo_layout_spec(r3)
    spec3["datum_world_xyz"] = (wx, wy, wz)
    spec3["heading_deg_ccw"] = yaw

    # Rename single-building Stage 1 exterior assets under `atst_b03_*` so unmodified 17-check gate recognizes all files
    vis0, col0 = generate_variant_exterior_buckets(r3, "LOD0")
    vis1, _ = generate_variant_exterior_buckets(r3, "LOD1")
    vis2, _ = generate_variant_exterior_buckets(r3, "LOD2")
    hd_n, l1_n, l2_n, ec_n = "atst_b03_ext_hd", "atst_b03_ext_lod1", "atst_b03_ext_lod2", "atst_b03_ext_col"
    ext_hd_p, ext_bmin, ext_bmax, t0 = build_atst_ydr_from_buckets(hd_n, vis0, stream_dir, cwxml_dir=cwxml_dir)
    ext_l1_p, _, _, t1 = build_atst_ydr_from_buckets(l1_n, vis1, stream_dir, cwxml_dir=cwxml_dir)
    ext_l2_p, _, _, t2 = build_atst_ydr_from_buckets(l2_n, vis2, stream_dir, cwxml_dir=cwxml_dir)
    ext_col_p, ct0 = build_atst_ybn_from_buckets(ec_n, col0, stream_dir, cwxml_dir=cwxml_dir, world_offset=(wx, wy, wz), heading_deg_ccw=yaw)
    export_atst_glb_preview(vis0, glb_dir / f"{hd_n}.glb")

    int_vis, int_col = generate_mlo_shell_and_collision(spec3)
    shell_p, _, _, t_sh = build_atst_ydr_from_buckets(spec3["shell_name"], int_vis, stream_dir, cwxml_dir=cwxml_dir)
    mlo_col_p, ct_sh = build_atst_ybn_from_buckets(spec3["col_name"], int_col, stream_dir, cwxml_dir=cwxml_dir)
    export_atst_glb_preview(int_vis, glb_dir / f"{spec3['shell_name']}.glb")

    # Single-building `.ytyp` + `_ext.ymap` + `_milo_.ymap`
    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString("atst_b03")
    arch_hd = _make_base_arch(hd_n, ATST_YTD_NAME, ext_bmin, ext_bmax, 240.0)
    arch_l1 = _make_base_arch(l1_n, ATST_YTD_NAME, ext_bmin, ext_bmax, 650.0)
    arch_l2 = _make_base_arch(l2_n, ATST_YTD_NAME, ext_bmin, ext_bmax, 1800.0)
    arch_sh, mlo_def = _make_mlo_archetype(spec3)
    mt.archetypes = [arch_hd, arch_l1, arch_l2, arch_sh, mlo_def]
    ytyp_p = stream_dir / "atst_b03.ytyp"
    gta.MapTypes.export_rsc(mt, str(ytyp_p))

    rad = max(abs(ext_bmax[0] - ext_bmin[0]), abs(ext_bmax[1] - ext_bmin[1])) * 0.75 + 8.0
    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString("atst_b03_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = [gta5.CombinedHashString(ec_n)]
    md_ext.entities = [
        _make_world_entity(l2_n, 3030001, (wx, wy, wz), yaw, 1800.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1),
        _make_world_entity(l1_n, 3030002, (wx, wy, wz), yaw, 650.0, 240.0, gta5.ArchetypeLodType.LOD, 0, 1),
        _make_world_entity(hd_n, 3030003, (wx, wy, wz), yaw, 240.0, 0.0, gta5.ArchetypeLodType.HD, 1, 0),
    ]
    md_ext.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz + ext_bmin[2] - 2.0)
    md_ext.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + ext_bmax[2] + 2.0)
    md_ext.streaming_extents_min = pymateria.Vector3f(wx - rad - 350.0, wy - rad - 350.0, wz - 100.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(wx + rad + 350.0, wy + rad + 350.0, wz + 250.0)
    gta5.MapData.export_rsc(md_ext, str(stream_dir / "atst_b03_ext.ymap"))

    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString("atst_b03_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    md_milo.entities = [_make_milo_instance(spec3, 3030010, (wx, wy, wz), yaw)]
    md_milo.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz - 3.0)
    md_milo.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + ROOF_F2_TOP_Z + 3.0)
    md_milo.streaming_extents_min = pymateria.Vector3f(wx - rad - 250.0, wy - rad - 250.0, wz - 80.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(wx + rad + 250.0, wy + rad + 250.0, wz + 150.0)
    milo_ymap_p = stream_dir / "atst_b03_milo_.ymap"
    gta5.MapData.export_rsc(md_milo, str(milo_ymap_p))

    _write_fxmanifest(gate_dir, ["atst_b03"])
    ymf_res = generate_atst_manifest_ymf(stream_dir)

    qc_ext = render_drawable_qc_grid(ext_hd_p, ytd_path, renders_dir / "ext_hd")
    qc_sh = render_drawable_qc_grid(shell_p, ytd_path, renders_dir / "int_shell")
    plot_f1 = render_mlo_floor_plan_plot(milo_ymap_p, ytyp_p, mlo_col_p, shell_p, wz + 0.0, renders_dir / "b03_floor1_plan.png", "B03 (BIN 5108861) Floor 1")
    plot_f2 = render_mlo_floor_plan_plot(milo_ymap_p, ytyp_p, mlo_col_p, shell_p, wz + 3.65, renders_dir / "b03_floor2_plan.png", "B03 (BIN 5108861) Floor 2 + Open Gallery")

    meta = _build_metadata_dict_for_validator(
        r3, spec3, (hd_n, l1_n, l2_n, ec_n), ext_bmin, ext_bmax,
        [plot_f1["out_png"], plot_f2["out_png"]] + qc_ext.get("images", []) + qc_sh.get("images", []),
    )
    (gate_dir / "build_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    overlay_png = render_footprint_mesh_overlay(COMMISSIONED_GPKG_PATH, "5108861", meta, renders_dir / "b03_footprint_overlay.png")

    gate17 = validate_building_resource(
        gate_dir, COMMISSIONED_GPKG_PATH, expected_worktree=WORKTREE_ID, expected_prefix=ASSET_PREFIX, nyc_bin="5108861"
    )
    walk = verify_building_walkability(ext_col_p, mlo_col_p, spec3, (wx, wy, wz), yaw)
    rage_checks = [validate_rsc7_with_rage(p) for p in sorted(stream_dir.glob("*.y*")) if p.suffix in {".ytd", ".ydr", ".ybn"}]

    summary = {
        "stage": "Stage 1 Vertical Slice Gate (BIN 5108861 / Bldg 3)",
        "gate_dir": str(gate_dir),
        "triangles": {"ext_hd": t0, "ext_lod1": t1, "ext_lod2": t2, "ext_col": ct0, "int_shell": t_sh, "mlo_col": ct_sh},
        "manifest_ymf": ymf_res,
        "qc_ext": qc_ext,
        "qc_shell": qc_sh,
        "plot_f1": plot_f1,
        "plot_f2": plot_f2,
        "overlay_png": str(overlay_png),
        "validator_17_checks": gate17,
        "walkability": walk,
        "rage_all_ok": all(rc.get("ok", False) for rc in rage_checks),
    }
    (gate_dir / "stage1_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def _render_site_parcel_overlay(grounds: dict[str, Any], out_png: Path) -> Path:
    """Render composite GIS parcel map showing roads, sidewalks, 9 buildings, courts, lawns & fences."""
    parcel, road_u, sw_u, bldg_u = load_parcel_and_exclusions()
    minx, miny, maxx, maxy = parcel.bounds
    pad = 12.0
    w_m, h_m = (maxx - minx + 2 * pad), (maxy - miny + 2 * pad)
    w_px, h_px = 1400, int(1400 * h_m / max(w_m, 1.0))
    scale = (w_px - 80) / max(w_m, 1.0)

    def _to_px(x: float, y: float) -> tuple[float, float]:
        return 40.0 + (x - (minx - pad)) * scale, h_px - 40.0 - (y - (miny - pad)) * scale

    img = Image.new("RGB", (w_px, h_px), (28, 32, 38))
    draw = ImageDraw.Draw(img)

    def _draw_geom(geom: Any, fill: tuple[int, int, int] | None, outline: tuple[int, int, int], width: int = 2) -> None:
        if geom.is_empty:
            return
        geoms = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
        for p in geoms:
            if not hasattr(p, "exterior"):
                continue
            pts = [_to_px(x, y) for x, y in p.exterior.coords]
            if len(pts) >= 3:
                draw.polygon(pts, fill=fill, outline=outline)
                if width > 1:
                    draw.line(pts + [pts[0]], fill=outline, width=width)

    _draw_geom(road_u, (52, 56, 62), (90, 96, 106), 1)
    _draw_geom(sw_u, (74, 78, 86), (110, 116, 124), 1)
    _draw_geom(parcel, (38, 46, 42), (96, 224, 150), 3)
    _draw_geom(bldg_u, (148, 78, 60), (244, 198, 72), 2)

    for ent in grounds["entities"]:
        ex, ey = ent["xyz"][0], ent["xyz"][1]
        px, py = _to_px(ex, ey)
        aname = ent["arch"]
        if "court" in aname:
            draw.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(56, 124, 210), outline=(230, 240, 255))
        elif "pad" in aname:
            draw.ellipse([px - 8, py - 8, px + 8, py + 8], fill=(196, 98, 72), outline=(255, 224, 180))
        elif "picket" in aname:
            draw.rectangle([px - 2, py - 2, px + 2, py + 2], fill=(220, 220, 230))
        elif "tree" in aname:
            draw.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(64, 168, 78))
        elif "lamp" in aname:
            draw.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(255, 230, 110))

    draw.text((24, 14), "STAPLETON HOUSES BBL 5005450100 — PARCEL, COURTS, PATHS, FENCES & TREES (0 ROAD/SIDEWALK OVERLAP)", fill=(238, 244, 250))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def _write_isolated_doorlocks_lua(out_path: Path, all_specs: list[dict[str, Any]]) -> Path:
    """Export per-building non-leaking door metadata table for optional ox_doorlock integration."""
    lines = [
        "-- Auto-generated isolated per-building Stapleton Houses door registry (ox_doorlock compatible)",
        "-- Unlocked by default (`locked = false`) so open-air galleries and lobbies remain seamlessly walkable.",
        "return {",
    ]
    for s in all_specs:
        wx, wy, wz = s["datum_world_xyz"]
        yaw = float(s["heading_deg_ccw"])
        for dp in s["door_props"]:
            dw = blender_local_to_fivem(dp["x"], dp["y"], dp["z"], (wx, wy, wz), yaw)
            lines.append(
                f"    ['{dp['door_id']}'] = {{ bin = '{s['nyc_bin']}', portal = {dp['portal_index']}, "
                f"model = '{dp['arch']}', coords = vec3({dw[0]:.3f}, {dw[1]:.3f}, {dw[2]:.3f}), "
                f"heading = {((yaw + dp['yaw_deg']) % 360.0):.3f}, locked = false, maxDistance = 2.0 }},"
            )
    lines.append("}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def _validate_single_building_mirror(
    r: dict[str, Any],
    spec: dict[str, Any],
    var_meta: dict[str, Any],
    cons_stream: Path,
    shared_ytd: Path,
    all_specs_ext_col_cache: dict[str, tuple[Path, tuple[float, float, float], float]],
    renders_dir: Path,
) -> dict[str, Any]:
    """Assemble clean single-building mirror under `build/atlas-stapleton/validate_bins/` & run unmodified 17-check gate + walkability."""
    bn = str(r["nyc_bin"])
    bnum = int(r["building_number"])
    wx, wy, wz = r["fivem_anchor_xyz"]
    yaw = float(r["orientation_deg_ccw"])
    mir_dir = BUILD_DIR / "validate_bins" / f"bin_{bn}"
    if mir_dir.exists():
        shutil.rmtree(mir_dir)
    ms = mir_dir / "stream"
    ms.mkdir(parents=True, exist_ok=True)

    hd_n, l1_n, l2_n = var_meta["hd_name"], var_meta["lod1_name"], var_meta["lod2_name"]
    ec_n = f"{ASSET_PREFIX}b{bnum:02d}_ext_col"
    shutil.copy2(shared_ytd, ms / shared_ytd.name)
    for fname in (f"{hd_n}.ydr", f"{l1_n}.ydr", f"{l2_n}.ydr", f"{ec_n}.ybn", f"{spec['shell_name']}.ydr", f"{spec['col_name']}.ybn"):
        shutil.copy2(cons_stream / fname, ms / fname)

    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString(f"{ASSET_PREFIX}b{bnum:02d}")
    ebmin, ebmax = tuple(var_meta["bmin"]), tuple(var_meta["bmax"])
    arch_sh, mlo_def = _make_mlo_archetype(spec)
    mt.archetypes = [
        _make_base_arch(hd_n, ATST_YTD_NAME, ebmin, ebmax, 240.0),
        _make_base_arch(l1_n, ATST_YTD_NAME, ebmin, ebmax, 650.0),
        _make_base_arch(l2_n, ATST_YTD_NAME, ebmin, ebmax, 1800.0),
        arch_sh,
        mlo_def,
    ]
    gta.MapTypes.export_rsc(mt, str(ms / f"{ASSET_PREFIX}b{bnum:02d}.ytyp"))

    rad = max(abs(ebmax[0] - ebmin[0]), abs(ebmax[1] - ebmin[1])) * 0.75 + 8.0
    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString(f"{ASSET_PREFIX}b{bnum:02d}_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = [gta5.CombinedHashString(ec_n)]
    bg = 3200000 + bnum * 100
    md_ext.entities = [
        _make_world_entity(l2_n, bg + 1, (wx, wy, wz), yaw, 1800.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1),
        _make_world_entity(l1_n, bg + 2, (wx, wy, wz), yaw, 650.0, 240.0, gta5.ArchetypeLodType.LOD, 0, 1),
        _make_world_entity(hd_n, bg + 3, (wx, wy, wz), yaw, 240.0, 0.0, gta5.ArchetypeLodType.HD, 1, 0),
    ]
    md_ext.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz + ebmin[2] - 2.0)
    md_ext.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + ebmax[2] + 2.0)
    md_ext.streaming_extents_min = pymateria.Vector3f(wx - rad - 350.0, wy - rad - 350.0, wz - 100.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(wx + rad + 350.0, wy + rad + 350.0, wz + 250.0)
    gta5.MapData.export_rsc(md_ext, str(ms / f"{ASSET_PREFIX}b{bnum:02d}_ext.ymap"))

    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString(f"{ASSET_PREFIX}b{bnum:02d}_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    md_milo.entities = [_make_milo_instance(spec, bg + 10, (wx, wy, wz), yaw)]
    md_milo.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz - 3.0)
    md_milo.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + ROOF_F2_TOP_Z + 3.0)
    md_milo.streaming_extents_min = pymateria.Vector3f(wx - rad - 250.0, wy - rad - 250.0, wz - 80.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(wx + rad + 250.0, wy + rad + 250.0, wz + 150.0)
    milo_p = ms / f"{ASSET_PREFIX}b{bnum:02d}_milo_.ymap"
    gta5.MapData.export_rsc(md_milo, str(milo_p))

    _write_fxmanifest(mir_dir, [f"{ASSET_PREFIX}b{bnum:02d}"])
    generate_atst_manifest_ymf(ms)

    meta = _build_metadata_dict_for_validator(r, spec, (hd_n, l1_n, l2_n, ec_n), ebmin, ebmax, [])
    (mir_dir / "build_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    ov_png = render_footprint_mesh_overlay(COMMISSIONED_GPKG_PATH, bn, meta, renders_dir / f"b{bnum:02d}_{bn}_footprint_overlay.png")
    v17 = validate_building_resource(mir_dir, COMMISSIONED_GPKG_PATH, expected_worktree=WORKTREE_ID, expected_prefix=ASSET_PREFIX, nyc_bin=bn)
    walk = verify_building_walkability(ms / f"{ec_n}.ybn", ms / f"{spec['col_name']}.ybn", spec, (wx, wy, wz), yaw)

    plots = {}
    if bnum in (2, 3):
        plots["f1"] = render_mlo_floor_plan_plot(
            milo_p, ms / f"{ASSET_PREFIX}b{bnum:02d}.ytyp", ms / f"{spec['col_name']}.ybn", ms / f"{spec['shell_name']}.ydr",
            wz + 0.0, renders_dir / f"b{bnum:02d}_{bn}_floor1_plan.png", f"B{bnum:02d} (BIN {bn}) Floor 1 [{r['mlo_variant']}]",
        )
        plots["f2"] = render_mlo_floor_plan_plot(
            milo_p, ms / f"{ASSET_PREFIX}b{bnum:02d}.ytyp", ms / f"{spec['col_name']}.ybn", ms / f"{spec['shell_name']}.ydr",
            wz + 3.65, renders_dir / f"b{bnum:02d}_{bn}_floor2_plan.png", f"B{bnum:02d} (BIN {bn}) Floor 2 + Open Gallery",
        )
    all_specs_ext_col_cache[bn] = (ms / f"{ec_n}.ybn", (wx, wy, wz), yaw)
    return {
        "building_number": bnum,
        "nyc_bin": bn,
        "validator_17": v17,
        "walkability": walk,
        "overlay_png": str(ov_png),
        "plots": plots,
    }


def build_consolidated_stapleton_resource(clean_first: bool = True) -> dict[str, Any]:
    """Stage 2 Full District Compiler: Consolidates all 6 residential MLO buildings, 3 ancillary shells & parcel grounds."""
    res_dir = RESOURCE_DIR
    if clean_first and res_dir.exists():
        shutil.rmtree(res_dir)
    stream_dir = res_dir / "stream"
    cwxml_dir = BUILD_DIR / "cwxml"
    glb_dir = BUILD_DIR / "glb"
    renders_dir = REPORTS_DIR / "renders"
    for d in (stream_dir, cwxml_dir, glb_dir, renders_dir, REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    rec = build_reconciliation_and_classification(REPORTS_DIR)
    rows = rec["six_row_reconciliation"]

    # 1. Shared YTD
    ytd_path = build_atst_shared_ytd(stream_dir, cwxml_dir=cwxml_dir)

    # 2. Compile the 4 exterior building prototype variants ONCE each (instanced across 6 buildings!)
    var_reps: dict[str, dict[str, Any]] = {}
    for r in rows:
        var_reps.setdefault(r["prototype_variant"], r)
    variant_meta: dict[str, dict[str, Any]] = {}
    for var_id, rep_row in var_reps.items():
        variant_meta[var_id] = build_variant_exterior_assets(rep_row, stream_dir, cwxml_dir=cwxml_dir, glb_dir=glb_dir)

    # 3. Compile 6 isolated MLO interiors + world-space `ext_col` `.ybn` per building instance
    all_specs: list[dict[str, Any]] = []
    for r in rows:
        wx, wy, wz = r["fivem_anchor_xyz"]
        yaw = float(r["orientation_deg_ccw"])
        bnum = int(r["building_number"])
        spec = compute_mlo_layout_spec(r)
        spec["datum_world_xyz"] = (wx, wy, wz)
        spec["heading_deg_ccw"] = yaw
        spec["prototype_variant"] = r["prototype_variant"]
        int_vis, int_col = generate_mlo_shell_and_collision(spec)
        build_atst_ydr_from_buckets(spec["shell_name"], int_vis, stream_dir, cwxml_dir=cwxml_dir)
        build_atst_ybn_from_buckets(spec["col_name"], int_col, stream_dir, cwxml_dir=cwxml_dir)
        export_atst_glb_preview(int_vis, glb_dir / f"{spec['shell_name']}.glb")

        # World-space exterior collision per instance so each orientation/datum is exact
        _, col_ext = generate_variant_exterior_buckets(r, "LOD0")
        build_atst_ybn_from_buckets(
            f"{ASSET_PREFIX}b{bnum:02d}_ext_col", col_ext, stream_dir, cwxml_dir=cwxml_dir,
            world_offset=(wx, wy, wz), heading_deg_ccw=yaw,
        )
        all_specs.append(spec)

    # 4. Ancillary parcel buildings (`5108860` Senior W wing @ 3.68m, `5154565` B7 Community Ctr, `5154312` Shed)
    anc_meta = build_ancillary_parcel_shells(stream_dir, cwxml_dir=cwxml_dir)

    # 5. Site Grounds (`courts`, `paths`, `lawns`, `fences`, `lamps`, `trees`, `benches`, `bins`)
    grounds_meta = build_site_grounds_assets(rows, stream_dir, cwxml_dir=cwxml_dir)

    # 6. Consolidated `atst_stapleton.ytyp`
    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString(ASSET_PREFIX + "stapleton")
    ytyp_archs: list[Any] = []
    for var_id, vm in variant_meta.items():
        ebmin, ebmax = tuple(vm["bmin"]), tuple(vm["bmax"])
        ytyp_archs.append(_make_base_arch(vm["hd_name"], ATST_YTD_NAME, ebmin, ebmax, 240.0, phys_dict=""))
        ytyp_archs.append(_make_base_arch(vm["lod1_name"], ATST_YTD_NAME, ebmin, ebmax, 650.0, phys_dict=""))
        ytyp_archs.append(_make_base_arch(vm["lod2_name"], ATST_YTD_NAME, ebmin, ebmax, 1800.0, phys_dict=""))
    for anc in anc_meta:
        abmin, abmax = tuple(anc["bmin"]), tuple(anc["bmax"])
        ytyp_archs.append(_make_base_arch(anc["hd_name"], ATST_YTD_NAME, abmin, abmax, 240.0, phys_dict=""))
        ytyp_archs.append(_make_base_arch(anc["lod1_name"], ATST_YTD_NAME, abmin, abmax, 650.0, phys_dict=""))
    for spec in all_specs:
        arch_sh, mlo_def = _make_mlo_archetype(spec)
        ytyp_archs.extend([arch_sh, mlo_def])
    for ga in grounds_meta["archetypes"]:
        ytyp_archs.append(_make_base_arch(ga["name"], ATST_YTD_NAME, tuple(ga["bmin"]), tuple(ga["bmax"]), ga["lod_dist"], phys_dict=ga["col_name"]))
    mt.archetypes = ytyp_archs
    gta.MapTypes.export_rsc(mt, str(stream_dir / "atst_stapleton.ytyp"))

    # 7. Three Consolidated YMAPs (`ext`, `milo_`, `grounds`)
    ext_ents: list[gta5.ArchetypeEntity] = []
    ext_phys: list[gta5.CombinedHashString] = []
    next_guid = 35000001
    for idx, r in enumerate(rows):
        bnum = int(r["building_number"])
        vm = variant_meta[r["prototype_variant"]]
        wx, wy, wz = r["fivem_anchor_xyz"]
        yaw = float(r["orientation_deg_ccw"])
        i_slod = len(ext_ents)
        ext_ents.append(_make_world_entity(vm["lod2_name"], next_guid, (wx, wy, wz), yaw, 1800.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1))
        next_guid += 1
        i_lod = len(ext_ents)
        ext_ents.append(_make_world_entity(vm["lod1_name"], next_guid, (wx, wy, wz), yaw, 650.0, 240.0, gta5.ArchetypeLodType.LOD, i_slod, 1))
        next_guid += 1
        ext_ents.append(_make_world_entity(vm["hd_name"], next_guid, (wx, wy, wz), yaw, 240.0, 0.0, gta5.ArchetypeLodType.HD, i_lod, 0))
        next_guid += 1
        ext_phys.append(gta5.CombinedHashString(f"{ASSET_PREFIX}b{bnum:02d}_ext_col"))

    for anc in anc_meta:
        ax, ay, az = anc["fivem_xyz"]
        ayaw = anc["yaw_deg"]
        i_l = len(ext_ents)
        ext_ents.append(_make_world_entity(anc["lod1_name"], next_guid, (ax, ay, az), ayaw, 650.0, 240.0, gta5.ArchetypeLodType.LOD, -1, 1))
        next_guid += 1
        ext_ents.append(_make_world_entity(anc["hd_name"], next_guid, (ax, ay, az), ayaw, 240.0, 0.0, gta5.ArchetypeLodType.HD, i_l, 0))
        next_guid += 1
        ext_phys.append(gta5.CombinedHashString(anc["col_name"]))

    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString("atst_stapleton_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = ext_phys
    md_ext.entities = ext_ents
    md_ext.entities_extents_min = pymateria.Vector3f(5970.0, 5230.0, 4.0)
    md_ext.entities_extents_max = pymateria.Vector3f(6290.0, 5600.0, 48.0)
    md_ext.streaming_extents_min = pymateria.Vector3f(5600.0, 4850.0, -80.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(6660.0, 5980.0, 260.0)
    gta5.MapData.export_rsc(md_ext, str(stream_dir / "atst_stapleton_ext.ymap"))

    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString("atst_stapleton_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    md_milo.entities = [
        _make_milo_instance(s, 36000001 + s["building_number"], s["datum_world_xyz"], s["heading_deg_ccw"])
        for s in all_specs
    ]
    md_milo.entities_extents_min = pymateria.Vector3f(5980.0, 5240.0, 5.0)
    md_milo.entities_extents_max = pymateria.Vector3f(6280.0, 5590.0, 26.0)
    md_milo.streaming_extents_min = pymateria.Vector3f(5700.0, 4960.0, -60.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(6560.0, 5870.0, 180.0)
    gta5.MapData.export_rsc(md_milo, str(stream_dir / "atst_stapleton_milo_.ymap"))

    g_ents = [
        _make_world_entity(ge["arch"], 37000001 + idx, tuple(ge["xyz"]), float(ge["yaw_deg"]), float(ge["lod_dist"]), 0.0, gta5.ArchetypeLodType.ORPHANHD, -1, 0)
        for idx, ge in enumerate(grounds_meta["entities"])
    ]
    md_grounds = gta5.MapData()
    md_grounds.name = gta5.CombinedHashString("atst_stapleton_grounds")
    md_grounds.flags = 0
    md_grounds.content_flags = 1 | 2 | 64
    md_grounds.physics_dictionaries = [
        gta5.CombinedHashString(f"{ASSET_PREFIX}site_paths_col"),
        gta5.CombinedHashString(f"{ASSET_PREFIX}site_lawns_col"),
    ]
    md_grounds.entities = g_ents
    md_grounds.entities_extents_min = pymateria.Vector3f(5980.0, 5240.0, 4.0)
    md_grounds.entities_extents_max = pymateria.Vector3f(6280.0, 5595.0, 32.0)
    md_grounds.streaming_extents_min = pymateria.Vector3f(5720.0, 4980.0, -40.0)
    md_grounds.streaming_extents_max = pymateria.Vector3f(6540.0, 5860.0, 120.0)
    gta5.MapData.export_rsc(md_grounds, str(stream_dir / "atst_stapleton_grounds.ymap"))

    # 8. Isolated Doorlock Lua + Manifest + FXManifest + District Metadata
    _write_isolated_doorlocks_lua(res_dir / "data" / "atst_doorlocks.lua", all_specs)
    _write_fxmanifest(res_dir, ["atst_stapleton"], ["data_file 'OX_DOORLOCK_CONFIG' 'data/atst_doorlocks.lua'"])
    ymf_res = generate_atst_manifest_ymf(stream_dir)

    # 9. Render QC grids (`rage screenshot --json`, 0 missing textures) & Site Parcel Overlay
    qc_results = []
    for ydr_stem in [vm["hd_name"] for vm in variant_meta.values()] + [
        f"{ASSET_PREFIX}b02_int_shell", f"{ASSET_PREFIX}b03_int_shell", f"{ASSET_PREFIX}bball_hoop", f"{ASSET_PREFIX}picket_fence_4m",
    ]:
        qc_results.append(render_drawable_qc_grid(stream_dir / f"{ydr_stem}.ydr", ytd_path, renders_dir / f"qc_{ydr_stem}"))
    site_ov_png = _render_site_parcel_overlay(grounds_meta, renders_dir / "stapleton_site_grounds_overlay.png")

    # 10. Per-Building 17-Check Gate + Walkability across ALL 6 Residential BINs + Paired B02/B03 Test + Isolation Audit
    ext_col_cache: dict[str, Any] = {}
    per_building_checks = [
        _validate_single_building_mirror(
            r, s, variant_meta[r["prototype_variant"]], stream_dir, ytd_path, ext_col_cache, renders_dir,
        )
        for r, s in zip(rows, all_specs)
    ]
    isolation_audit = verify_cross_instance_isolation(all_specs, stream_dir)

    paired_b02_b03 = {
        "building_a_b02": {
            "nyc_bin": "5108859",
            "addresses": "212/218 Broad St + 210 Broad St Mgmt Office",
            "f1_rooms": [rm["name"] for rm in all_specs[1]["rooms"] if rm["floor"] == 1],
            "f2_rooms": [rm["name"] for rm in all_specs[1]["rooms"] if rm["floor"] == 2],
            "doors": [dp["door_id"] for dp in all_specs[1]["door_props"]],
            "walkability_ok": per_building_checks[1]["walkability"]["valid"],
            "validator_17_ok": per_building_checks[1]["validator_17"]["all_passed"],
        },
        "building_b_b03": {
            "nyc_bin": "5108861",
            "addresses": "27/29 Warren St (Pilot Adopted)",
            "f1_rooms": [rm["name"] for rm in all_specs[2]["rooms"] if rm["floor"] == 1],
            "f2_rooms": [rm["name"] for rm in all_specs[2]["rooms"] if rm["floor"] == 2],
            "doors": [dp["door_id"] for dp in all_specs[2]["door_props"]],
            "walkability_ok": per_building_checks[2]["walkability"]["valid"],
            "validator_17_ok": per_building_checks[2]["validator_17"]["all_passed"],
        },
        "distinct_f1_programs": all_specs[1]["rooms"][1]["name"] != all_specs[2]["rooms"][1]["name"],
        "zero_shared_doors": set(dp["door_id"] for dp in all_specs[1]["door_props"]).isdisjoint(dp["door_id"] for dp in all_specs[2]["door_props"]),
        "zero_shared_archetypes": all_specs[1]["mlo_name"] != all_specs[2]["mlo_name"],
        "cross_instance_isolation_ok": isolation_audit["valid"],
    }

    # 11. Fragment & V3.2 Exclusion Export + Integration Run
    replaced_bins = [r["nyc_bin"] for r in rows] + [anc["nyc_bin"] for anc in anc_meta]
    frag_path = write_worktree_fragment(
        worktree_id=WORKTREE_ID,
        branch=BRANCH_NAME,
        asset_prefix=ASSET_PREFIX,
        resources=[{
            "resource_name": RESOURCE_NAME,
            "path": f"resources/[atlas]/{RESOURCE_NAME}",
            "enabled": True,
            "ymap_count": 3,
            "buildings": [r["nyc_bin"] for r in rows],
            "ancillary_buildings": [anc["nyc_bin"] for anc in anc_meta],
            "supersedes_pilot": "atlas_pilot_stapleton",
        }],
        replaced_bins=replaced_bins,
        out_dir=None,
    )
    (FRAGMENTS_DIR / WORKTREE_ID / "v32_exclusion_layer.json").write_text(
        json.dumps(
            {
                "worktree_id": WORKTREE_ID,
                "pilot_superseded": "atlas_pilot_stapleton",
                "v32_placeholders_to_disable": rec["v32_reversible_exclusion_records"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    integration_report = integrate_fragments()

    # Check RSC7 integrity & performance budget across every file in stream/
    max_file_bytes = max(p.stat().st_size for p in stream_dir.iterdir() if p.is_file())
    rage_errors = [
        rc for p in sorted(stream_dir.iterdir())
        if p.suffix in {".ytd", ".ydr", ".ybn"}
        for rc in [validate_rsc7_with_rage(p)]
        if not rc.get("ok")
    ]

    summary = {
        "resource_dir": str(res_dir),
        "stream_file_count": len(list(stream_dir.iterdir())),
        "ymap_count": len(list(stream_dir.glob("*.ymap"))),
        "ytd_size_bytes": ytd_path.stat().st_size,
        "max_single_file_bytes": max_file_bytes,
        "manifest_ymf": ymf_res,
        "variants_built": variant_meta,
        "ancillary_built": anc_meta,
        "grounds_metrics": grounds_meta["metrics"],
        "site_overlay_png": str(site_ov_png),
        "qc_grids_all_ok": all(q.get("ok") for q in qc_results),
        "qc_grids": qc_results,
        "per_building_validation": per_building_checks,
        "cross_instance_isolation": isolation_audit,
        "paired_b02_b03_test": paired_b02_b03,
        "rage_errors": rage_errors,
        "fragment_path": str(frag_path),
        "integration_report": integration_report,
    }
    (res_dir / "build_metadata.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (REPORTS_DIR / "stapleton_build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Project Atlas Worktree 03 (atlas-stapleton) Builder")
    parser.add_argument("--stage1-only", action="store_true", help="Build and validate only Building 3 (BIN 5108861) Stage 1 gate")
    args = parser.parse_args()
    out = build_stage1_first_building_gate() if args.stage1_only else build_consolidated_stapleton_resource()
    print(json.dumps({k: v for k, v in out.items() if k in ("stream_file_count", "ymap_count", "ytd_size_bytes", "qc_grids_all_ok", "grounds_metrics")}, indent=2))

