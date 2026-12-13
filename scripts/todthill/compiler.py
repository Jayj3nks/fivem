"""Native RAGE Asset Compiler (.ydr, .ybn, .ytd, .ytyp, .ymap, _manifest.ymf, .glb, ox_doorlock) for Todt Hill Houses."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
import trimesh
from shapely.geometry import MultiPolygon
from shapely.ops import transform as shp_transform

from szio.gta5.bounds import (
    AssetBoundBvh,
    AssetBoundComposite,
    BoundPrimitive,
    BoundPrimitiveType,
    BoundVertex,
    CollisionMaterial,
    CollisionMaterialFlags,
)
from szio.gta5.drawables import (
    AssetDrawable,
    Geometry,
    LodLevel,
    Model,
    ShaderGroup,
    ShaderInst,
    STANDARD_VERTEX_ATTR_DTYPES,
    VertexDataType,
)
from szio.types import Matrix, Vector

from atlas_foundation.asset_pipeline import (
    ArchMeshBucket,
    WORLD_COLLISION_FLAGS,
    WORLD_COLLISION_INCLUDE_FLAGS,
    _compute_normals_and_tangents,
)
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    export_asset_dual,
    generate_manifest_ymf,
    validate_rsc7_with_rage,
)
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import (
    BuildingFrame,
    epsg32118_to_fivem,
    fivem_to_blender_local,
    yaw_deg_to_gta_entity_quat,
)
from scripts.todthill import (
    ASSET_PREFIX,
    BUILD_DIR,
    BRANCH_NAME,
    REPORTS_DIR,
    RESOURCE_DIR,
    RESOURCE_NAME,
    SPEC_BY_BIN,
    TODTHILL_BUILDINGS_SPEC,
    WORKTREE_ID,
)
from scripts.todthill.geometry_builder import (
    generate_todthill_building_geometry,
    generate_todthill_mlo_interior_geometry,
)
from scripts.todthill.mlo_design import design_todthill_double_cross_mlo
from scripts.todthill.textures import ATTH_MATERIALS, build_atth_shared_ytd, make_shader_inst

VERIFIED_CATALOG_PATH = Path(r"C:\Users\Shadow\staten-island-fivem\reports\landmarks\verified_gta_props_catalog.json")


def load_verified_catalog() -> dict[str, dict[str, Any]]:
    """Load verified GTA V prop dimensions & Z floor offsets from the reference catalog."""
    raw = json.loads(VERIFIED_CATALOG_PATH.read_text(encoding="utf-8"))
    flat: dict[str, dict[str, Any]] = {}
    for entries in raw.get("categories", {}).values():
        if isinstance(entries, list):
            for it in entries:
                if isinstance(it, dict) and it.get("name"):
                    flat[str(it["name"])] = it
        elif isinstance(entries, dict):
            for k, it in entries.items():
                if isinstance(it, dict):
                    flat[str(it.get("name", k))] = it
    for entries in raw.get("bonus_searches", {}).values():
        if isinstance(entries, list):
            for it in entries:
                if isinstance(it, dict) and it.get("name"):
                    flat[str(it["name"])] = it
    for fallback_arch in ("v_ilev_fh_frontdoor", "v_res_tre_sofa_s", "v_res_fh_coftablea", "v_res_tt_bed"):
        flat.setdefault(fallback_arch, {"name": fallback_arch, "z_floor_offset": 0.0})
    return flat


def load_local_polygons_and_records() -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Load surveyed building records JSON + GPKG footprints converted into building-local Z-up coords."""
    rec_path = REPORTS_DIR / "todt_hill_7_building_records.json"
    if not rec_path.exists():
        raise FileNotFoundError(f"Survey records missing at {rec_path}; run `python -m scripts.todthill.survey` first.")
    survey_data = json.loads(rec_path.read_text(encoding="utf-8"))
    survey_list = survey_data["buildings"] if isinstance(survey_data, dict) else survey_data
    rec_by_bin = {r["nyc_bin"]: r for r in survey_list}

    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    gpkg_rows = {
        r["nyc_bin"]: dict(r)
        for r in conn.execute("SELECT * FROM buildings WHERE assigned_worktree = ?", (WORKTREE_ID,)).fetchall()
    }
    conn.close()

    frames_and_polys: dict[str, Any] = {}
    for bn, rec in rec_by_bin.items():
        row = gpkg_rows[bn]
        geom = from_gpkg_geom_blob(row["geom"])
        if isinstance(geom, MultiPolygon):
            geom = max(geom.geoms, key=lambda p: p.area)
        wx, wy, wz = rec["fivem_anchor_f1_xyz"]
        hdg = float(rec["orientation_deg_ccw"])
        frame = BuildingFrame(wx, wy, wz, hdg)
        local_poly = shp_transform(
            lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, wz), frame)[:2],
            geom,
        )
        frames_and_polys[bn] = {"frame": frame, "local_poly": local_poly, "gpkg": row}
    return rec_by_bin, frames_and_polys


def export_todthill_ydr(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    daylight_ao: tuple[int, int, int, int] = (232, 232, 232, 255),
) -> tuple[Path, tuple[float, float, float], tuple[float, float, float], int]:
    """Compile `ArchMeshBucket` geometry with Todt Hill materials into `.ydr` + `.ydr.xml`."""
    shaders: list[ShaderInst] = []
    geoms: list[Geometry] = []
    all_pts = []
    total_tris = 0

    for mat_name, b in buckets.items():
        if not b.faces or not b.verts:
            continue
        verts = np.asarray(b.verts, dtype=np.float32)
        faces = np.asarray(b.faces, dtype=np.int32)
        uvs = np.asarray(b.uvs, dtype=np.float32)
        normals, tangents = _compute_normals_and_tangents(verts, faces, uvs)
        n_v = len(verts)
        colors0 = np.tile(np.array(daylight_ao, dtype=np.uint8), (n_v, 1))
        colors1 = np.zeros((n_v, 4), dtype=np.uint8)

        vb = np.zeros(
            n_v,
            dtype=[
                STANDARD_VERTEX_ATTR_DTYPES["Position"],
                STANDARD_VERTEX_ATTR_DTYPES["Normal"],
                STANDARD_VERTEX_ATTR_DTYPES["Colour0"],
                STANDARD_VERTEX_ATTR_DTYPES["Colour1"],
                STANDARD_VERTEX_ATTR_DTYPES["TexCoord0"],
                STANDARD_VERTEX_ATTR_DTYPES["Tangent"],
            ],
        )
        vb["Position"] = verts
        vb["Normal"] = normals
        vb["Colour0"] = colors0
        vb["Colour1"] = colors1
        vb["TexCoord0"] = uvs
        vb["Tangent"] = tangents

        shader_idx = len(shaders)
        shaders.append(make_shader_inst(mat_name))
        geoms.append(
            Geometry(
                vertex_data_type=VertexDataType.DEFAULT,
                vertex_buffer=vb,
                index_buffer=faces.ravel().astype(np.uint32),
                bone_ids=np.array([], dtype=np.uint16),
                shader_index=shader_idx,
            )
        )
        all_pts.append(verts)
        total_tris += len(faces)

    stacked = np.vstack(all_pts)
    bmin = tuple(float(x) for x in stacked.min(axis=0))
    bmax = tuple(float(x) for x in stacked.max(axis=0))

    drawable = AssetDrawable(
        name=name,
        bounds=None,
        skeleton=None,
        shader_group=ShaderGroup(shaders=shaders, embedded_textures={}),
        models={
            LodLevel.HIGH: [
                Model(
                    bone_index=0,
                    geometries=geoms,
                    mask=0xFF,
                    has_skin=False,
                    matrix_count=0,
                    flags=0,
                )
            ]
        },
        lod_thresholds={LodLevel.HIGH: 9998.0, LodLevel.MEDIUM: 9998.0, LodLevel.LOW: 9998.0, LodLevel.VERYLOW: 9998.0},
        lights=[],
    )
    export_asset_dual(drawable, out_stream_dir, cwxml_dir, name)
    return out_stream_dir / f"{name}.ydr", bmin, bmax, total_tris


def export_todthill_ybn(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    world_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    heading_deg_ccw: float = 0.0,
    room_id: int = 0,
) -> tuple[Path, int]:
    """Compile collision mesh buckets into native GTA V `.ybn` (BoundComposite + BVH)."""
    rad = math.radians(heading_deg_ccw)
    c_r, s_r = math.cos(rad), math.sin(rad)
    ox, oy, oz = world_offset

    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[int, CollisionMaterial] = {}

    for mat_name, b in buckets.items():
        if not b.collidable or not b.faces:
            continue
        ph_id = int(ATTH_MATERIALS[mat_name]["ph"])
        cm = mat_cache.get(ph_id)
        if cm is None:
            cm = CollisionMaterial(ph_id, 0, int(room_id), 0, 0, CollisionMaterialFlags(0))
            mat_cache[ph_id] = cm
        base = len(b_verts)
        for vx, vy, vz in b.verts:
            if abs(heading_deg_ccw) > 1e-9 or abs(ox) > 1e-9 or abs(oy) > 1e-9 or abs(oz) > 1e-9:
                wx = ox + (vx * c_r - vy * s_r)
                wy = oy + (vx * s_r + vy * c_r)
                wz = oz + vz
            else:
                wx, wy, wz = vx, vy, vz
            b_verts.append(BoundVertex(Vector((float(wx), float(wy), float(wz))), None))
        for i0, i1, i2 in b.faces:
            b_prims.append(
                BoundPrimitive(
                    primitive_type=BoundPrimitiveType.TRIANGLE,
                    material=cm,
                    material_color=(0, 0, 0, 0),
                    vertices=(base + i0, base + i1, base + i2),
                    radius=None,
                )
            )

    if not b_prims:
        raise RuntimeError(f"Collision builder for {name} produced 0 triangles!")

    xs = [v.co[0] for v in b_verts]
    ys = [v.co[1] for v in b_verts]
    zs = [v.co[2] for v in b_verts]
    bb_min = Vector((min(xs), min(ys), min(zs)))
    bb_max = Vector((max(xs), max(ys), max(zs)))
    center = Vector((0.5 * (bb_min[0] + bb_max[0]), 0.5 * (bb_min[1] + bb_max[1]), 0.5 * (bb_min[2] + bb_max[2])))
    b_rad = math.dist(bb_min, bb_max) * 0.5
    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    first_mat = next(iter(mat_cache.values()))

    bvh = AssetBoundBvh(
        material=first_mat,
        centroid=center,
        radius_around_centroid=b_rad,
        cg=center,
        margin=0.005,
        volume=1.0,
        inertia=Vector((1.0, 1.0, 1.0)),
        bb_min=bb_min,
        bb_max=bb_max,
        geometry_primitives=b_prims,
        geometry_vertices=b_verts,
        geometry_center=center,
        composite_transform=ident,
        composite_collision_type_flags=WORLD_COLLISION_FLAGS,
        composite_collision_include_flags=WORLD_COLLISION_INCLUDE_FLAGS,
    )
    comp = AssetBoundComposite(
        material=CollisionMaterial(0, 0, int(room_id), 0, 0, CollisionMaterialFlags(0)),
        centroid=center,
        radius_around_centroid=b_rad,
        cg=center,
        margin=0.0,
        volume=1.0,
        inertia=Vector((100.0, 100.0, 100.0)),
        bb_min=bb_min,
        bb_max=bb_max,
        children=[bvh],
    )
    export_asset_dual(comp, out_stream_dir, cwxml_dir, name)
    ybn_out = out_stream_dir / f"{name}.ybn"
    bnd = gta5.Bound.import_rsc(str(ybn_out)).result
    if isinstance(bnd, gta5.BoundComposite) and not bnd.generate_bvh:
        bnd.generate_bvh = True
        gta5.Bound.export_rsc(bnd, str(ybn_out))
    return ybn_out, len(b_prims)


def export_todthill_glb(buckets: dict[str, ArchMeshBucket], out_glb: Path) -> Path:
    """Export standalone colored GLB preview for Blender/web inspection."""
    scene = trimesh.Scene()
    for mat_name, b in buckets.items():
        if not b.faces or not b.verts:
            continue
        col = ATTH_MATERIALS.get(mat_name, {}).get("color", (180, 180, 180, 255))
        tm = trimesh.Trimesh(
            vertices=np.asarray(b.verts, dtype=np.float32),
            faces=np.asarray(b.faces, dtype=np.int32),
            process=False,
        )
        tm.visual.vertex_colors = np.tile(np.array(col, dtype=np.uint8), (len(tm.vertices), 1))
        scene.add_geometry(tm, node_name=mat_name, geom_name=mat_name)
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    out_glb.write_bytes(scene.export(file_type="glb"))
    return out_glb


def _sp(bmin: tuple[float, float, float], bmax: tuple[float, float, float]):
    cx, cy, cz = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1]), 0.5 * (bmin[2] + bmax[2])
    r = float(math.sqrt((bmax[0] - cx) ** 2 + (bmax[1] - cy) ** 2 + (bmax[2] - cz) ** 2))
    return pymateria.Vector3f(cx, cy, cz), r


def _make_archetype_defs_and_mlo(
    b_data: dict[str, Any],
    ytd_name: str,
) -> dict[str, Any]:
    """Create pymateria ArchetypeDefinitions, ArchetypeDefinitionMlo, and entity helpers for 1 building."""
    mlo_base = f"{ASSET_PREFIX}{b_data['spec']['slug']}"
    ext_hd = f"{mlo_base}_ext_hd"
    ext_l1 = f"{mlo_base}_ext_lod1"
    ext_l2 = f"{mlo_base}_ext_lod2"
    ext_col = f"{mlo_base}_ext_col"
    shell_name = f"{mlo_base}_int_shell"
    mlo_plan = b_data["mlo_plan"]
    ext_bmin = b_data["ext_bmin"]
    ext_bmax = b_data["ext_bmax"]

    def _base(name: str, phys: str, bmin, bmax, lod_dist: float):
        a = gta5.ArchetypeDefinition()
        a.name = gta5.CombinedHashString(name)
        a.asset_name = gta5.CombinedHashString(name)
        a.texture_dictionary = gta5.CombinedHashString(ytd_name)
        a.physics_dictionary = gta5.CombinedHashString(phys)
        a.asset_type = gta5.ArchetypeAssetType.DRAWABLE
        a.flags = 32
        a.lod_distance = float(lod_dist)
        a.hd_texture_distance = float(min(180.0, lod_dist))
        a.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*bmin), pymateria.Vector3f(*bmax))
        sc, sr = _sp(bmin, bmax)
        a.bounding_sphere = pymateria.Sphere(sc, sr)
        return a

    ib = mlo_plan["inscribed_interior_bounds_local"]
    min_rm_z = min(float(rm["z_min"]) for rm in mlo_plan["rooms"])
    max_rm_z = max([float(rm["z_max"]) for rm in mlo_plan["rooms"]] + [float(mlo_plan["stair_ramp"]["z_upper"]) + 2.3])
    int_bmin = (ib[0] - 0.5, ib[2] - 0.5, min_rm_z - 0.4)
    int_bmax = (ib[1] + 0.5, ib[3] + 0.5, max_rm_z + 0.4)

    arch_hd = _base(ext_hd, ext_col, ext_bmin, ext_bmax, 240.0)
    arch_l1 = _base(ext_l1, ext_col, ext_bmin, ext_bmax, 650.0)
    arch_l2 = _base(ext_l2, ext_col, ext_bmin, ext_bmax, 1800.0)
    arch_sh = _base(shell_name, shell_name, int_bmin, int_bmax, 450.0)

    mlo = gta5.ArchetypeDefinitionMlo()
    mlo.name = gta5.CombinedHashString(f"{mlo_base}_mlo")
    mlo.asset_name = gta5.CombinedHashString(f"{mlo_base}_mlo")
    mlo.physics_dictionary = gta5.CombinedHashString(f"{mlo_base}_mlo_col")
    mlo.asset_type = gta5.ArchetypeAssetType.ASSETLESS
    mlo.mlo_flags = 0
    mlo.flags = 32
    mlo.lod_distance = 450.0
    mlo.hd_texture_distance = 200.0
    mlo.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
    msc, msr = _sp(int_bmin, int_bmax)
    mlo.bounding_sphere = pymateria.Sphere(msc, msr)

    mlo_ents = []
    e0 = gta5.ArchetypeEntity()
    e0.archetype_name = gta5.CombinedHashString(shell_name)
    e0.flags = 1572864
    e0.guid = 0
    e0.position = pymateria.Vector3f(0.0, 0.0, 0.0)
    e0.rotation = pymateria.Quaternion(0.0, 0.0, 0.0, 1.0)
    e0.scale_xy, e0.scale_z, e0.parent_index, e0.lod_distance = 1.0, 1.0, -1, 450.0
    e0.lod_level = gta5.ArchetypeLodType.ORPHANHD
    e0.priority_level = gta5.PriorityLevel.REQUIRED
    e0.ambient_occlusion_multiplier = 255
    e0.artificial_ambient_occlusion = 255
    mlo_ents.append(e0)

    room_extras: dict[int, list[int]] = {}
    for prop in mlo_plan.get("interior_props", []):
        idx = len(mlo_ents)
        ep = gta5.ArchetypeEntity()
        ep.archetype_name = gta5.CombinedHashString(str(prop["arch"]).lower())
        ep.flags = 1572864
        ep.guid = 0
        ep.position = pymateria.Vector3f(float(prop["x"]), float(prop["y"]), float(prop["z"]))
        qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(float(prop.get("yaw_deg", 0.0)))
        ep.rotation = pymateria.Quaternion(qx, qy, qz, qw)
        ep.scale_xy, ep.scale_z, ep.parent_index, ep.lod_distance = 1.0, 1.0, -1, float(prop.get("lod_dist", 120.0))
        ep.lod_level = gta5.ArchetypeLodType.ORPHANHD
        ep.priority_level = gta5.PriorityLevel.REQUIRED
        ep.ambient_occlusion_multiplier = 255
        ep.artificial_ambient_occlusion = 255
        mlo_ents.append(ep)
        room_extras.setdefault(int(prop.get("room_index", 1)), []).append(idx)
    mlo.entities = mlo_ents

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
        tc = str(rspec.get("timecycle", "int_cleanapt"))
        r.timecycle_name = gta5.CombinedHashString(tc)
        r.secondary_timecycle_name = gta5.CombinedHashString("")
        r.flags = 96
        rid = int(rspec["room_index"])
        r.portal_count = sum(1 for p in mlo_plan["portals"] if p["room_from"] == rid or p["room_to"] == rid)
        r.floor_id, r.exterior_visibility_depth = 0, -1
        r.attached_objects = [0] + room_extras.get(rid, [])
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

    return {
        "archetypes": [arch_hd, arch_l1, arch_l2, arch_sh, mlo],
        "mlo_name": f"{mlo_base}_mlo",
        "ext_hd": ext_hd,
        "ext_l1": ext_l1,
        "ext_l2": ext_l2,
        "ext_col": ext_col,
        "int_bmin": int_bmin,
        "int_bmax": int_bmax,
        "num_exit_portals": rm0.portal_count,
        "rooms_count": len(mlo_rooms),
        "portals_count": len(mlo_portals),
        "mlo_entities_count": len(mlo_ents),
    }


def _build_ox_doorlocks(b_data: dict[str, Any]) -> list[dict[str, Any]]:
    frame: BuildingFrame = b_data["frame"]
    spec = b_data["spec"]
    mlo_plan = b_data["mlo_plan"]
    sgn = int(spec["entrance_sign_y"])
    doors = []
    for prop in mlo_plan.get("interior_props", []):
        if prop["arch"] == "v_ilev_fh_frontdoor":
            wx, wy, wz = frame.origin_x + math.cos(math.radians(frame.yaw_ccw_deg)) * prop["x"] - math.sin(math.radians(frame.yaw_ccw_deg)) * prop["y"], \
                         frame.origin_y + math.sin(math.radians(frame.yaw_ccw_deg)) * prop["x"] + math.cos(math.radians(frame.yaw_ccw_deg)) * prop["y"], \
                         frame.origin_z + prop["z"]
            doors.append({
                "name": f"todthill_b{spec['building_num']}_rm{prop['room_index']}_door",
                "nyc_bin": spec["nyc_bin"],
                "model": prop["arch"],
                "coords": [round(wx, 3), round(wy, 3), round(wz, 3)],
                "heading": round((frame.yaw_ccw_deg + prop.get("yaw_deg", 0.0)) % 360.0, 2),
                "doors": False,
                "auto": True,
                "lockpick": True,
                "groups": {"nycha_staff": 0, "police": 0} if prop["room_index"] == 4 else None,
            })
    return doors


def compile_single_building(
    spec: dict[str, Any],
    rec: dict[str, Any],
    frame: BuildingFrame,
    local_poly: Any,
    catalog: dict[str, Any],
    ytd_source_path: Path | None = None,
    staging_root: Path | None = None,
) -> dict[str, Any]:
    """Generate meshes, MLO plan, standalone staging RSC7s, GLBs, and return compiled descriptor."""
    slug = spec["slug"]
    mlo_base = f"{ASSET_PREFIX}{slug}"
    root = (staging_root or (BUILD_DIR / "buildings")) / slug
    stream_dir = root / "stream"
    cwxml_dir = root / "cwxml"
    stream_dir.mkdir(parents=True, exist_ok=True)
    cwxml_dir.mkdir(parents=True, exist_ok=True)

    # Copy or build shared .ytd
    ytd_name = "atth_shared_arch"
    ytd_dest = stream_dir / f"{ytd_name}.ytd"
    if ytd_source_path and ytd_source_path.exists():
        shutil.copy2(ytd_source_path, ytd_dest)
    else:
        build_atth_shared_ytd(stream_dir, cwxml_dir, ytd_name=ytd_name)

    mlo_plan = design_todthill_double_cross_mlo(spec, rec, local_poly, catalog)
    z_f1 = float(spec["level1_floor_z_m"])

    vis_hd, col_ext, geom_audit = generate_todthill_building_geometry(spec, rec, local_poly, frame, mlo_plan, "LOD0")
    vis_l1, _, _ = generate_todthill_building_geometry(spec, rec, local_poly, frame, mlo_plan, "LOD1")
    vis_l2, _, _ = generate_todthill_building_geometry(spec, rec, local_poly, frame, mlo_plan, "LOD2")
    vis_int, col_int = generate_todthill_mlo_interior_geometry(mlo_plan, local_poly, frame, z_f1)

    _, ext_bmin, ext_bmax, tris_hd = export_todthill_ydr(f"{mlo_base}_ext_hd", vis_hd, stream_dir, cwxml_dir)
    _, _, _, tris_l1 = export_todthill_ydr(f"{mlo_base}_ext_lod1", vis_l1, stream_dir, cwxml_dir)
    _, _, _, tris_l2 = export_todthill_ydr(f"{mlo_base}_ext_lod2", vis_l2, stream_dir, cwxml_dir)
    _, ext_col_tris = export_todthill_ybn(f"{mlo_base}_ext_col", col_ext, stream_dir, cwxml_dir, room_id=0)

    _, _, _, tris_int = export_todthill_ydr(f"{mlo_base}_int_shell", vis_int, stream_dir, cwxml_dir)
    _, int_col_tris = export_todthill_ybn(f"{mlo_base}_mlo_col", col_int, stream_dir, cwxml_dir, room_id=0)

    glb_ext = export_todthill_glb(vis_hd, root / f"{mlo_base}_ext_hd.glb")
    glb_int = export_todthill_glb(vis_int, root / f"{mlo_base}_int_shell.glb")

    b_data = {
        "spec": spec,
        "rec": rec,
        "frame": frame,
        "local_poly": local_poly,
        "mlo_plan": mlo_plan,
        "geom_audit": geom_audit,
        "vis_hd": vis_hd,
        "col_ext": col_ext,
        "vis_int": vis_int,
        "col_int": col_int,
        "ext_bmin": ext_bmin,
        "ext_bmax": ext_bmax,
        "triangles": {
            "exterior_lod0": tris_hd,
            "exterior_lod1": tris_l1,
            "exterior_lod2": tris_l2,
            "exterior_collision": ext_col_tris,
            "interior_shell": tris_int,
            "interior_collision": int_col_tris,
        },
        "staging_dir": root,
    }

    arch_info = _make_archetype_defs_and_mlo(b_data, ytd_name)
    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString(mlo_base)
    mt.archetypes = arch_info["archetypes"]
    ytyp_path = stream_dir / f"{mlo_base}.ytyp"
    gta.MapTypes.export_rsc(mt, str(ytyp_path))

    wx, wy, wz = frame.origin_x, frame.origin_y, frame.origin_z
    hdg = frame.yaw_ccw_deg
    qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(hdg)
    bg = 100_000_000 + int(spec["building_num"]) * 10_000

    def _went(aname: str, guid: int, ldist: float, cdist: float, lvl, pidx: int, nch: int):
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

    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString(f"{mlo_base}_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = [gta5.CombinedHashString(arch_info["ext_col"])]
    md_ext.entities = [
        _went(arch_info["ext_l2"], bg + 1, 1800.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1),
        _went(arch_info["ext_l1"], bg + 2, 650.0, 240.0, gta5.ArchetypeLodType.LOD, 0, 1),
        _went(arch_info["ext_hd"], bg + 3, 240.0, 0.0, gta5.ArchetypeLodType.HD, 1, 0),
    ]
    rad = max(abs(ext_bmax[0] - ext_bmin[0]), abs(ext_bmax[1] - ext_bmin[1])) * 0.75 + 8.0
    md_ext.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz + ext_bmin[2] - 2.0)
    md_ext.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + ext_bmax[2] + 2.0)
    md_ext.streaming_extents_min = pymateria.Vector3f(wx - rad - 350.0, wy - rad - 350.0, wz - 100.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(wx + rad + 350.0, wy + rad + 350.0, wz + 250.0)
    ext_ymap_path = stream_dir / f"{mlo_base}_ext.ymap"
    gta5.MapData.export_rsc(md_ext, str(ext_ymap_path))

    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString(f"{mlo_base}_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    inst = gta5.ArchetypeEntityMloInstance()
    inst.archetype_name = gta5.CombinedHashString(arch_info["mlo_name"])
    inst.flags = 1572864
    inst.guid = bg + 10
    inst.position = pymateria.Vector3f(wx, wy, wz)
    inst.rotation = pymateria.Quaternion(qx, qy, qz, qw)
    inst.scale_xy, inst.scale_z, inst.parent_index, inst.lod_distance = 1.0, 1.0, -1, 450.0
    inst.lod_level = gta5.ArchetypeLodType.ORPHANHD
    inst.priority_level = gta5.PriorityLevel.REQUIRED
    inst.ambient_occlusion_multiplier = 255
    inst.artificial_ambient_occlusion = 255
    inst.group_id, inst.floor_id = 0, 0
    inst.num_exit_portals = arch_info["num_exit_portals"]
    inst.mlo_inst_flags = 0
    md_milo.entities = [inst]
    md_milo.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz + arch_info["int_bmin"][2] - 1.0)
    md_milo.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + arch_info["int_bmax"][2] + 1.0)
    md_milo.streaming_extents_min = pymateria.Vector3f(wx - rad - 250.0, wy - rad - 250.0, wz - 80.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(wx + rad + 250.0, wy + rad + 250.0, wz + 150.0)
    milo_ymap_path = stream_dir / f"{mlo_base}_milo_.ymap"
    gta5.MapData.export_rsc(md_milo, str(milo_ymap_path))

    manifest_res = generate_manifest_ymf(stream_dir)
    fx = (
        "fx_version 'cerulean'\n"
        "game 'gta5'\n"
        "this_is_a_map 'yes'\n\n"
        f"-- Todt Hill Houses Bldg {spec['building_num']} (BIN {spec['nyc_bin']} | {spec['addresses_res']})\n"
        "files {\n"
        f"    'stream/{mlo_base}.ytyp',\n"
        "    'stream/_manifest.ymf',\n"
        "}\n\n"
        f"data_file 'DLC_ITYP_REQUEST' 'stream/{mlo_base}.ytyp'\n"
    )
    (root / "fxmanifest.lua").write_text(fx, encoding="utf-8")

    ox_doors = _build_ox_doorlocks(b_data)
    (root / "ox_doorlock_doors.json").write_text(json.dumps(ox_doors, indent=2), encoding="utf-8")

    all_stream = [p for p in stream_dir.iterdir() if p.is_file()]
    total_kb = round(sum(p.stat().st_size for p in all_stream) / 1024.0, 2)
    max_kb = round(max(p.stat().st_size for p in all_stream) / 1024.0, 2)
    rage_val = [validate_rsc7_with_rage(p) for p in sorted(all_stream)]

    meta = {
        "nyc_bin": spec["nyc_bin"],
        "building_num": spec["building_num"],
        "bbl": rec["bbl"],
        "address": spec["addresses_res"],
        "building_name": rec["building_name"],
        "assigned_worktree": WORKTREE_ID,
        "branch": BRANCH_NAME,
        "resource_dir": str(root),
        "world_anchor_fivem_xyz": [round(wx, 3), round(wy, 3), round(wz, 3)],
        "heading_deg_ccw": round(hdg, 3),
        "height_m": rec["measured_elevations"]["superstructure_height_m"],
        "floor_count": rec["floor_count"],
        "foundation_drop_m": rec["measured_elevations"]["foundation_drop_below_f1_m"],
        "triangles": b_data["triangles"],
        "geometry_audit": geom_audit,
        "stream_footprint": {
            "total_kb": total_kb,
            "max_single_file_kb": max_kb,
            "under_16mb_limit": max_kb < 16384.0,
        },
        "glb_previews": {"exterior_hd": str(glb_ext), "interior_shell": str(glb_int)},
        "mlo_plan": mlo_plan,
        "ox_doorlock": ox_doors,
        "mlo_export": {
            "ytyp_path": str(ytyp_path),
            "ext_ymap_path": str(ext_ymap_path),
            "milo_ymap_path": str(milo_ymap_path),
            "rooms_count": arch_info["rooms_count"],
            "portals_count": arch_info["portals_count"],
            "mlo_entities_count": arch_info["mlo_entities_count"],
        },
        "manifest_ymf": manifest_res,
        "rage_validation": rage_val,
        "rage_all_passed": all(r["ok"] for r in rage_val),
    }
    (root / "build_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    b_data["meta"] = meta
    b_data["arch_info"] = arch_info
    return b_data


def build_consolidated_todthill_resource(built_buildings: list[dict[str, Any]]) -> dict[str, Any]:
    """Assemble all built buildings into the consolidated production resource `resources/[atlas]/atlas_todthill/` (only 2 YMAPs!)."""
    res_dir = RESOURCE_DIR
    stream_dir = res_dir / "stream"
    cwxml_dir = res_dir / "cwxml"
    if stream_dir.exists():
        shutil.rmtree(stream_dir)
    if cwxml_dir.exists():
        shutil.rmtree(cwxml_dir)
    stream_dir.mkdir(parents=True, exist_ok=True)
    cwxml_dir.mkdir(parents=True, exist_ok=True)

    ytd_name = "atth_shared_arch"
    ytd_path = build_atth_shared_ytd(stream_dir, cwxml_dir, ytd_name=ytd_name)

    all_archetypes = []
    ext_entities = []
    ext_phys_dicts = []
    milo_entities = []
    all_ox_doors = []

    min_x, min_y, min_z = float("inf"), float("inf"), float("inf")
    max_x, max_y, max_z = float("-inf"), float("-inf"), float("-inf")

    for idx, b_data in enumerate(built_buildings):
        spec = b_data["spec"]
        slug = spec["slug"]
        mlo_base = f"{ASSET_PREFIX}{slug}"
        src_stream = b_data["staging_dir"] / "stream"
        src_cwxml = b_data["staging_dir"] / "cwxml"

        for suffix in ("_ext_hd.ydr", "_ext_lod1.ydr", "_ext_lod2.ydr", "_ext_col.ybn", "_int_shell.ydr", "_mlo_col.ybn"):
            shutil.copy2(src_stream / f"{mlo_base}{suffix}", stream_dir / f"{mlo_base}{suffix}")
            xml_p = src_cwxml / f"{mlo_base}{suffix}.xml"
            if xml_p.exists():
                shutil.copy2(xml_p, cwxml_dir / f"{mlo_base}{suffix}.xml")

        arch_info = _make_archetype_defs_and_mlo(b_data, ytd_name)
        all_archetypes.extend(arch_info["archetypes"])
        ext_phys_dicts.append(gta5.CombinedHashString(arch_info["ext_col"]))

        frame: BuildingFrame = b_data["frame"]
        wx, wy, wz = frame.origin_x, frame.origin_y, frame.origin_z
        qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(frame.yaw_ccw_deg)
        bg = 100_000_000 + int(spec["building_num"]) * 10_000

        def _went(aname: str, guid: int, ldist: float, cdist: float, lvl, pidx: int, nch: int):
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

        base_ent_idx = len(ext_entities)
        ext_entities.extend([
            _went(arch_info["ext_l2"], bg + 1, 1800.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1),
            _went(arch_info["ext_l1"], bg + 2, 650.0, 240.0, gta5.ArchetypeLodType.LOD, base_ent_idx, 1),
            _went(arch_info["ext_hd"], bg + 3, 240.0, 0.0, gta5.ArchetypeLodType.HD, base_ent_idx + 1, 0),
        ])

        inst = gta5.ArchetypeEntityMloInstance()
        inst.archetype_name = gta5.CombinedHashString(arch_info["mlo_name"])
        inst.flags = 1572864
        inst.guid = bg + 10
        inst.position = pymateria.Vector3f(wx, wy, wz)
        inst.rotation = pymateria.Quaternion(qx, qy, qz, qw)
        inst.scale_xy, inst.scale_z, inst.parent_index, inst.lod_distance = 1.0, 1.0, -1, 450.0
        inst.lod_level = gta5.ArchetypeLodType.ORPHANHD
        inst.priority_level = gta5.PriorityLevel.REQUIRED
        inst.ambient_occlusion_multiplier = 255
        inst.artificial_ambient_occlusion = 255
        inst.group_id, inst.floor_id = 0, 0
        inst.num_exit_portals = arch_info["num_exit_portals"]
        inst.mlo_inst_flags = 0
        milo_entities.append(inst)

        min_x = min(min_x, wx - 55.0)
        max_x = max(max_x, wx + 55.0)
        min_y = min(min_y, wy - 55.0)
        max_y = max(max_y, wy + 55.0)
        min_z = min(min_z, wz + b_data["ext_bmin"][2] - 2.0)
        max_z = max(max_z, wz + b_data["ext_bmax"][2] + 2.0)
        all_ox_doors.extend(b_data["meta"]["ox_doorlock"])

    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString(ASSET_PREFIX + "todthill")
    mt.archetypes = all_archetypes
    ytyp_path = stream_dir / "atth_todthill.ytyp"
    gta.MapTypes.export_rsc(mt, str(ytyp_path))

    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString("atth_todthill_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = ext_phys_dicts
    md_ext.entities = ext_entities
    md_ext.entities_extents_min = pymateria.Vector3f(min_x, min_y, min_z)
    md_ext.entities_extents_max = pymateria.Vector3f(max_x, max_y, max_z)
    md_ext.streaming_extents_min = pymateria.Vector3f(min_x - 350.0, min_y - 350.0, min_z - 100.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(max_x + 350.0, max_y + 350.0, max_z + 250.0)
    ext_ymap = stream_dir / "atth_todthill_ext.ymap"
    gta5.MapData.export_rsc(md_ext, str(ext_ymap))

    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString("atth_todthill_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    md_milo.entities = milo_entities
    md_milo.entities_extents_min = pymateria.Vector3f(min_x, min_y, min_z)
    md_milo.entities_extents_max = pymateria.Vector3f(max_x, max_y, max_z)
    md_milo.streaming_extents_min = pymateria.Vector3f(min_x - 250.0, min_y - 250.0, min_z - 80.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(max_x + 250.0, max_y + 250.0, max_z + 150.0)
    milo_ymap = stream_dir / "atth_todthill_milo_.ymap"
    gta5.MapData.export_rsc(md_milo, str(milo_ymap))

    manifest_res = generate_manifest_ymf(stream_dir)

    fx = (
        "fx_version 'cerulean'\n"
        "game 'gta5'\n"
        "this_is_a_map 'yes'\n\n"
        "-- Project Atlas Worktree 07: NYCHA Todt Hill Houses (BBL 5007060001 | 7 Buildings + Senior Center Annex)\n"
        "files {\n"
        "    'stream/atth_todthill.ytyp',\n"
        "    'stream/_manifest.ymf',\n"
        "}\n\n"
        "data_file 'DLC_ITYP_REQUEST' 'stream/atth_todthill.ytyp'\n"
    )
    (res_dir / "fxmanifest.lua").write_text(fx, encoding="utf-8")
    (res_dir / "ox_doorlock_doors.json").write_text(json.dumps(all_ox_doors, indent=2), encoding="utf-8")

    stream_files = sorted(p for p in stream_dir.iterdir() if p.is_file())
    rage_results = [validate_rsc7_with_rage(p) for p in stream_files]
    total_kb = round(sum(p.stat().st_size for p in stream_files) / 1024.0, 2)
    max_kb = round(max(p.stat().st_size for p in stream_files) / 1024.0, 2)
    ymap_count = sum(1 for p in stream_files if p.suffix.lower() == ".ymap")

    summary = {
        "resource_name": RESOURCE_NAME,
        "resource_dir": str(res_dir),
        "buildings_count": len(built_buildings),
        "archetypes_count": len(all_archetypes),
        "ext_entities_count": len(ext_entities),
        "mlo_instances_count": len(milo_entities),
        "ox_doorlock_count": len(all_ox_doors),
        "ymap_count": ymap_count,
        "total_stream_kb": total_kb,
        "max_single_file_kb": max_kb,
        "under_16mb_limit": max_kb < 16384.0,
        "manifest_ymf": manifest_res,
        "rage_all_passed": all(r["ok"] for r in rage_results),
        "rage_validation": rage_results,
    }
    (res_dir / "build_metadata.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def run_build(bins: list[str] | None = None, consolidate: bool = True) -> dict[str, Any]:
    """Compile requested BINs (or all 7 ordered steepest-first) and optionally consolidate."""
    catalog = load_verified_catalog()
    rec_by_bin, frames_polys = load_local_polygons_and_records()

    # Build shared YTD once to save redundant texconv invocations across buildings
    shared_tmp = BUILD_DIR / "_shared_ytd"
    ytd_master = build_atth_shared_ytd(shared_tmp, shared_tmp / "cwxml", ytd_name="atth_shared_arch")

    targets = [s for s in TODTHILL_BUILDINGS_SPEC if (not bins or s["nyc_bin"] in bins)]
    built = []
    for spec in targets:
        bn = spec["nyc_bin"]
        fp = frames_polys[bn]
        b_data = compile_single_building(
            spec=spec,
            rec=rec_by_bin[bn],
            frame=fp["frame"],
            local_poly=fp["local_poly"],
            catalog=catalog,
            ytd_source_path=ytd_master,
        )
        built.append(b_data)
        print(
            f"[BUILT] B{spec['building_num']} BIN={bn} tris_hd={b_data['triangles']['exterior_lod0']} "
            f"int_tris={b_data['triangles']['interior_shell']} vents={b_data['geom_audit']['exposed_basement_vents_placed']} "
            f"win={b_data['geom_audit']['ground_floor_windows_carved']} rage_ok={b_data['meta']['rage_all_passed']}"
        )

    consolidated_summary = None
    if consolidate and len(built) == len(TODTHILL_BUILDINGS_SPEC):
        consolidated_summary = build_consolidated_todthill_resource(built)
        print(
            f"[CONSOLIDATED] ymaps={consolidated_summary['ymap_count']} archs={consolidated_summary['archetypes_count']} "
            f"total_kb={consolidated_summary['total_stream_kb']} rage_ok={consolidated_summary['rage_all_passed']}"
        )

    return {"built": built, "consolidated": consolidated_summary}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bins", nargs="*", help="Subset of BINs to build (e.g. 5108961 for Bldg 6 milestone)")
    ap.add_argument("--no-consolidate", action="store_true")
    args = ap.parse_args()
    run_build(bins=args.bins, consolidate=not args.no_consolidate)
