"""End-to-end Builder for Curtis High School Connected Campus (`--stage slice1` and `--stage full`).

Builds:
  - resources/[atlas]/atlas_curtis/fxmanifest.lua
  - resources/[atlas]/atlas_curtis/stream/*.ydr/.ytd/.ybn/.ytyp/.ymap/_manifest.ymf
  - resources/[atlas]/atlas_curtis/cwxml/*.xml (CodeWalker/Sollumz interchange)
  - resources/[atlas]/atlas_curtis/source_handoff/*.glb (triangulated preview meshes)
  - resources/[atlas]/atlas_curtis/build_metadata.json
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import zlib
from pathlib import Path
from typing import Any

import numpy as np
import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
import trimesh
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

from atlas_foundation import REPO_ROOT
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
from atlas_foundation.coords import yaw_deg_to_gta_entity_quat
from scripts.atlas_curtis.campus_spec import (
    CAMPUS_FLOOR_Z_NAVD88,
    CAMPUS_GRID_AZIMUTH_DEG,
    WINGS_METADATA,
    build_curtis_mlo_blueprint,
    load_curtis_gis_context,
)
from scripts.atlas_curtis.gothic_modules import (
    CampusMeshBuilder,
    build_bleachers_b2,
    build_campus_grounds,
    build_exterior_campus_collision,
    build_fieldhouse_b3,
    build_interior_mlo_shell,
    build_lod1_and_slod1,
    build_wing_w1_1904,
    build_wing_w2_1922,
    build_wing_w3_1925,
    build_wing_w4_1937_pool,
    build_wing_w5_1937_ngym,
    build_wing_w6_1961,
    build_wing_w7_2017,
    partition_curtis_footprint,
)
from scripts.atlas_curtis.textures import (
    CURTIS_MATERIALS,
    YTD_NAME,
    build_curtis_shared_ytd,
    make_curtis_shader,
)

RESOURCE_DIR = REPO_ROOT / "resources" / "[atlas]" / "atlas_curtis"
MAX_VERTS_PER_GEOM = 48_000


def _split_bucket_by_vert_cap(b: ArchMeshBucket, max_verts: int = MAX_VERTS_PER_GEOM) -> list[ArchMeshBucket]:
    """Split oversized buckets into multiple Geometry chunks strictly < 55,000 verts (16-bit RAGE IB cap)."""
    if len(b.verts) <= max_verts:
        return [b]
    out: list[ArchMeshBucket] = []
    cur = ArchMeshBucket(material=b.material, verts=[], uvs=[], faces=[], collidable=b.collidable)
    vmap: dict[int, int] = {}
    for i0, i1, i2 in b.faces:
        needed = sum(1 for i in (i0, i1, i2) if i not in vmap)
        if len(cur.verts) + needed > max_verts and cur.faces:
            out.append(cur)
            cur = ArchMeshBucket(material=b.material, verts=[], uvs=[], faces=[], collidable=b.collidable)
            vmap = {}
        mapped = []
        for idx in (i0, i1, i2):
            ni = vmap.get(idx)
            if ni is None:
                ni = len(cur.verts)
                vmap[idx] = ni
                cur.verts.append(b.verts[idx])
                cur.uvs.append(b.uvs[idx])
            mapped.append(ni)
        cur.faces.append((mapped[0], mapped[1], mapped[2]))
    if cur.faces:
        out.append(cur)
    return out


def export_curtis_ydr(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    daylight_ao: tuple[int, int, int, int] = (234, 234, 232, 255),
) -> dict[str, Any]:
    """Compile material buckets into native `.ydr` + CW-XML `.ydr.xml` with vertex cap guard."""
    shaders: list[ShaderInst] = []
    geoms: list[Geometry] = []
    all_pts = []
    total_tris = 0
    total_verts = 0

    for mat_name, raw_b in buckets.items():
        if not raw_b.faces:
            continue
        shader_idx = len(shaders)
        shaders.append(make_curtis_shader(mat_name))
        for b in _split_bucket_by_vert_cap(raw_b):
            verts = np.asarray(b.verts, dtype=np.float32)
            faces = np.asarray(b.faces, dtype=np.int32)
            uvs = np.asarray(b.uvs, dtype=np.float32)
            normals, tangents = _compute_normals_and_tangents(verts, faces, uvs)
            n_v = len(verts)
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
            vb["Colour0"] = np.tile(np.array(daylight_ao, dtype=np.uint8), (n_v, 1))
            vb["Colour1"] = np.zeros((n_v, 4), dtype=np.uint8)
            vb["TexCoord0"] = uvs
            vb["Tangent"] = tangents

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
            total_verts += n_v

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
    ydr_path = out_stream_dir / f"{name}.ydr"
    return {
        "name": name,
        "ydr_path": str(ydr_path),
        "size_bytes": ydr_path.stat().st_size,
        "bmin": bmin,
        "bmax": bmax,
        "triangles": total_tris,
        "vertices": total_verts,
        "geometries": len(geoms),
    }


def _make_bvh_child(buckets: dict[str, ArchMeshBucket], room_id: int) -> AssetBoundBvh | None:
    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[int, CollisionMaterial] = {}
    for mat_name, b in buckets.items():
        if not b.collidable or not b.faces:
            continue
        ph_id = int(CURTIS_MATERIALS[mat_name]["ph_id"])
        cm = mat_cache.get(ph_id)
        if cm is None:
            cm = CollisionMaterial(ph_id, 0, int(room_id), 0, 0, CollisionMaterialFlags(0))
            mat_cache[ph_id] = cm
        base = len(b_verts)
        for vx, vy, vz in b.verts:
            b_verts.append(BoundVertex(Vector((float(vx), float(vy), float(vz))), None))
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
        return None
    xs = [v.co[0] for v in b_verts]
    ys = [v.co[1] for v in b_verts]
    zs = [v.co[2] for v in b_verts]
    bb_min = Vector((min(xs), min(ys), min(zs)))
    bb_max = Vector((max(xs), max(ys), max(zs)))
    center = Vector((0.5 * (bb_min[0] + bb_max[0]), 0.5 * (bb_min[1] + bb_max[1]), 0.5 * (bb_min[2] + bb_max[2])))
    rad = math.dist(bb_min, bb_max) * 0.5
    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    return AssetBoundBvh(
        material=next(iter(mat_cache.values())),
        centroid=center,
        radius_around_centroid=rad,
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


def export_curtis_ybn(
    name: str,
    children_spec: list[tuple[int, dict[str, ArchMeshBucket]]],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
) -> tuple[Path, int]:
    """Compile one or more room/exterior collision BVH layers into a native `.ybn`."""
    children = []
    tot_tris = 0
    for rid, bmap in children_spec:
        c = _make_bvh_child(bmap, rid)
        if c is not None:
            children.append(c)
            tot_tris += len(c.geometry_primitives)
    if not children:
        raise RuntimeError(f"Zero collision triangles generated for {name}!")

    bb_min = Vector((min(c.bb_min[0] for c in children), min(c.bb_min[1] for c in children), min(c.bb_min[2] for c in children)))
    bb_max = Vector((max(c.bb_max[0] for c in children), max(c.bb_max[1] for c in children), max(c.bb_max[2] for c in children)))
    center = Vector((0.5 * (bb_min[0] + bb_max[0]), 0.5 * (bb_min[1] + bb_max[1]), 0.5 * (bb_min[2] + bb_max[2])))
    rad = math.dist(bb_min, bb_max) * 0.5
    comp = AssetBoundComposite(
        material=CollisionMaterial(0, 0, int(children_spec[0][0]), 0, 0, CollisionMaterialFlags(0)),
        centroid=center,
        radius_around_centroid=rad,
        cg=center,
        margin=0.0,
        volume=1.0,
        inertia=Vector((100.0, 100.0, 100.0)),
        bb_min=bb_min,
        bb_max=bb_max,
        children=children,
    )
    export_asset_dual(comp, out_stream_dir, cwxml_dir, name)
    ybn_out = out_stream_dir / f"{name}.ybn"
    bnd = gta5.Bound.import_rsc(str(ybn_out)).result
    if isinstance(bnd, gta5.BoundComposite) and not bnd.generate_bvh:
        bnd.generate_bvh = True
        gta5.Bound.export_rsc(bnd, str(ybn_out))
    return ybn_out, tot_tris


def export_curtis_glb(buckets_list: list[dict[str, ArchMeshBucket]], out_glb: Path) -> None:
    """Export combined preview GLB textured with exact CURTIS_MATERIALS palette colors."""
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    scene = trimesh.Scene()
    for idx, bmap in enumerate(buckets_list):
        for mat_name, b in bmap.items():
            if not b.faces:
                continue
            rgba = CURTIS_MATERIALS[mat_name]["color"]
            tm = trimesh.Trimesh(vertices=np.asarray(b.verts, dtype=np.float32), faces=np.asarray(b.faces, dtype=np.int32), process=False)
            tm.visual = trimesh.visual.ColorVisuals(mesh=tm, face_colors=np.tile(np.array(rgba, dtype=np.uint8), (len(b.faces), 1)))
            scene.add_geometry(tm, node_name=f"{idx}_{mat_name}")
    scene.export(str(out_glb))


def write_curtis_ytyp_and_ymaps(
    out_stream_dir: Path,
    hd_stats: list[dict[str, Any]],
    lod1_stat: dict[str, Any],
    slod1_stat: dict[str, Any],
    shell_stat: dict[str, Any],
    world_pos: tuple[float, float, float],
    heading_deg_ccw: float,
    mlo_plan: dict[str, Any],
) -> dict[str, Any]:
    """Write deterministic `atcu_curtis.ytyp`, `atcu_curtis_ext.ymap`, and `atcu_curtis_milo_.ymap`."""
    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString("atcu_curtis")

    def _sp(bmin, bmax):
        cx, cy, cz = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1]), 0.5 * (bmin[2] + bmax[2])
        return pymateria.Vector3f(cx, cy, cz), float(math.sqrt((bmax[0] - cx) ** 2 + (bmax[1] - cy) ** 2 + (bmax[2] - cz) ** 2))

    def _base(name: str, phys: str, bmin, bmax, lod_dist: float):
        a = gta5.ArchetypeDefinition()
        a.name = gta5.CombinedHashString(name)
        a.asset_name = gta5.CombinedHashString(name)
        a.texture_dictionary = gta5.CombinedHashString(YTD_NAME)
        a.physics_dictionary = gta5.CombinedHashString(phys)
        a.asset_type = gta5.ArchetypeAssetType.DRAWABLE
        a.flags = 32
        a.lod_distance = float(lod_dist)
        a.hd_texture_distance = float(min(180.0, lod_dist))
        a.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*bmin), pymateria.Vector3f(*bmax))
        sc, sr = _sp(bmin, bmax)
        a.bounding_sphere = pymateria.Sphere(sc, sr)
        return a

    archetypes: list[Any] = []
    for st in hd_stats:
        archetypes.append(_base(st["name"], "atcu_curtis_ext_col", st["bmin"], st["bmax"], 240.0))
    archetypes.append(_base(lod1_stat["name"], "atcu_curtis_ext_col", lod1_stat["bmin"], lod1_stat["bmax"], 650.0))
    archetypes.append(_base(slod1_stat["name"], "atcu_curtis_ext_col", slod1_stat["bmin"], slod1_stat["bmax"], 2400.0))

    int_bmin, int_bmax = shell_stat["bmin"], shell_stat["bmax"]
    archetypes.append(_base(shell_stat["name"], "atcu_curtis_mlo_col", int_bmin, int_bmax, 450.0))

    # MLO Archetype
    mlo = gta5.ArchetypeDefinitionMlo()
    mlo.name = gta5.CombinedHashString("atcu_curtis_mlo")
    mlo.asset_name = gta5.CombinedHashString("atcu_curtis_mlo")
    mlo.physics_dictionary = gta5.CombinedHashString("atcu_curtis_mlo_col")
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
    e0.archetype_name = gta5.CombinedHashString(shell_stat["name"])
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
        ep.scale_xy, ep.scale_z, ep.parent_index, ep.lod_distance = 1.0, 1.0, -1, 120.0
        ep.lod_level = gta5.ArchetypeLodType.ORPHANHD
        ep.priority_level = gta5.PriorityLevel.REQUIRED
        ep.ambient_occlusion_multiplier = 255
        ep.artificial_ambient_occlusion = 255
        mlo_ents.append(ep)
        room_extras.setdefault(int(prop["room_index"]), []).append(idx)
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
        r.timecycle_name = gta5.CombinedHashString(rspec.get("timecycle", "int_cleanapt"))
        r.secondary_timecycle_name = gta5.CombinedHashString("")
        r.flags = 0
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

    archetypes.append(mlo)
    mt.archetypes = archetypes
    ytyp_path = out_stream_dir / "atcu_curtis.ytyp"
    gta.MapTypes.export_rsc(mt, str(ytyp_path))

    wx, wy, wz = world_pos
    qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(heading_deg_ccw)

    def _guid(tag: str) -> int:
        return (zlib.crc32(tag.encode("utf-8")) % 800_000_000) + 100_000_000

    def _went(aname: str, guid_tag: str, ldist: float, cdist: float, lvl, pidx: int, nch: int):
        e = gta5.ArchetypeEntity()
        e.archetype_name = gta5.CombinedHashString(aname)
        e.flags = 32
        e.guid = _guid(guid_tag)
        e.position = pymateria.Vector3f(wx, wy, wz)
        e.rotation = pymateria.Quaternion(qx, qy, qz, qw)
        e.scale_xy, e.scale_z, e.parent_index = 1.0, 1.0, pidx
        e.lod_distance, e.child_lod_distance = float(ldist), float(cdist)
        e.lod_level, e.num_children = lvl, nch
        e.priority_level = gta5.PriorityLevel.REQUIRED
        e.ambient_occlusion_multiplier = 255
        e.artificial_ambient_occlusion = 255
        return e

    # Exterior Hierarchical LOD YMAP (SLOD1 -> LOD1 -> N HD wing/grounds drawables)
    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString("atcu_curtis_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = [gta5.CombinedHashString("atcu_curtis_ext_col")]

    ext_entities = [
        _went(slod1_stat["name"], "curtis_slod1", 2400.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1),
        _went(lod1_stat["name"], "curtis_lod1", 650.0, 240.0, gta5.ArchetypeLodType.LOD, 0, len(hd_stats)),
    ]
    for st in hd_stats:
        ext_entities.append(_went(st["name"], f"curtis_{st['name']}", 240.0, 0.0, gta5.ArchetypeLodType.HD, 1, 0))
    md_ext.entities = ext_entities

    all_bmins = [st["bmin"] for st in hd_stats]
    all_bmaxs = [st["bmax"] for st in hd_stats]
    ext_bb_min = (min(b[0] for b in all_bmins), min(b[1] for b in all_bmins), min(b[2] for b in all_bmins))
    ext_bb_max = (max(b[0] for b in all_bmaxs), max(b[1] for b in all_bmaxs), max(b[2] for b in all_bmaxs))
    rad = max(abs(ext_bb_max[0] - ext_bb_min[0]), abs(ext_bb_max[1] - ext_bb_min[1])) * 0.75 + 15.0
    md_ext.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz + ext_bb_min[2] - 3.0)
    md_ext.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + ext_bb_max[2] + 3.0)
    md_ext.streaming_extents_min = pymateria.Vector3f(wx - rad - 450.0, wy - rad - 450.0, wz - 100.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(wx + rad + 450.0, wy + rad + 450.0, wz + 250.0)
    ext_ymap_path = out_stream_dir / "atcu_curtis_ext.ymap"
    gta5.MapData.export_rsc(md_ext, str(ext_ymap_path))

    # MLO Instance YMAP
    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString("atcu_curtis_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    inst = gta5.ArchetypeEntityMloInstance()
    inst.archetype_name = gta5.CombinedHashString("atcu_curtis_mlo")
    inst.flags = 1572864
    inst.guid = _guid("curtis_milo_inst")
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
    md_milo.entities = [inst]
    md_milo.entities_extents_min = pymateria.Vector3f(wx - rad, wy - rad, wz + int_bmin[2] - 3.0)
    md_milo.entities_extents_max = pymateria.Vector3f(wx + rad, wy + rad, wz + int_bmax[2] + 3.0)
    md_milo.streaming_extents_min = pymateria.Vector3f(wx - rad - 300.0, wy - rad - 300.0, wz - 80.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(wx + rad + 300.0, wy + rad + 300.0, wz + 150.0)
    milo_ymap_path = out_stream_dir / "atcu_curtis_milo_.ymap"
    gta5.MapData.export_rsc(md_milo, str(milo_ymap_path))

    return {
        "ytyp_path": str(ytyp_path),
        "ext_ymap_path": str(ext_ymap_path),
        "milo_ymap_path": str(milo_ymap_path),
        "rooms_count": len(mlo_rooms),
        "portals_count": len(mlo_portals),
        "mlo_entities_count": len(mlo_ents),
        "ext_bbox_min": ext_bb_min,
        "ext_bbox_max": ext_bb_max,
    }


def _write_fxmanifest(resource_dir: Path) -> None:
    fx = resource_dir / "fxmanifest.lua"
    fx.write_text(
        """fx_version 'cerulean'
game 'gta5'

name 'atlas_curtis'
description 'Project Atlas Worktree 02 - Curtis High School Connected Collegiate Gothic Campus & Playable MLO'
version '1.0.0'

this_is_a_map 'yes'

files {
    'stream/*.ydr',
    'stream/*.ytd',
    'stream/*.ybn',
    'stream/*.ytyp',
    'stream/*.ymap',
    'stream/_manifest.ymf',
}

data_file 'DLC_ITYP_REQUEST' 'stream/atcu_curtis.ytyp'
""",
        encoding="utf-8",
    )


def build_curtis_resource(stage: str = "full", clean_stream: bool = True) -> dict[str, Any]:
    """Build Curtis High School FiveM resource in `--stage slice1` or `--stage full`."""
    stream_dir = RESOURCE_DIR / "stream"
    cwxml_dir = RESOURCE_DIR / "cwxml"
    handoff_dir = RESOURCE_DIR / "source_handoff"

    if clean_stream:
        for d in (stream_dir, cwxml_dir, handoff_dir):
            if d.exists():
                shutil.rmtree(d)
    for d in (RESOURCE_DIR, stream_dir, cwxml_dir, handoff_dir):
        d.mkdir(parents=True, exist_ok=True)

    gis = load_curtis_gis_context()
    ct = gis["ct"]
    frame = gis["frame"]
    foot_cg = gis["geoms_cg"]["5106483"]
    foot_b2_cg = gis["geoms_cg"]["5165063"]
    foot_b3_cg = gis["geoms_cg"]["5166146"]
    partition = partition_curtis_footprint(foot_cg)
    mlo_plan = build_curtis_mlo_blueprint(ct, stage=stage)
    ext_portals = [p for p in mlo_plan["portals"] if p["room_from"] == 0 or p["room_to"] == 0]

    # 1. Shared YTD
    ytd_path = build_curtis_shared_ytd(stream_dir, cwxml_dir)

    # 2. Construct Wing + Grounds Visual Builders
    wing_builders: list[CampusMeshBuilder] = []
    wing_builders.append(build_wing_w1_1904(ct, partition["W1_1904"], foot_cg, ext_portals))
    if stage == "full":
        wing_builders.append(build_wing_w2_1922(ct, partition["W2_1922"], foot_cg, ext_portals))
        wing_builders.append(build_wing_w3_1925(ct, partition["W3_1925"], foot_cg, ext_portals))
        wing_builders.append(build_wing_w4_1937_pool(ct, partition["W4_1937_pool"], foot_cg, ext_portals))
        wing_builders.append(build_wing_w5_1937_ngym(ct, partition["W5_1937_ngym"], foot_cg, ext_portals))
        wing_builders.append(build_wing_w6_1961(ct, partition["W6_1961"], foot_cg, ext_portals))
        wing_builders.append(build_wing_w7_2017(ct, partition["W7_2017"], foot_cg, ext_portals))
        b2_mb = build_bleachers_b2(ct, foot_b2_cg)
        b3_mb = build_fieldhouse_b3(ct, foot_b3_cg)
        wing_builders.extend([b2_mb, b3_mb])
    else:
        b2_mb = None
        b3_mb = None

    grounds_mb = build_campus_grounds(ct, gis["lot_cg"], foot_cg, stage=stage)
    wing_builders.append(grounds_mb)

    lod1_mb, slod1_mb = build_lod1_and_slod1(ct, partition, stage=stage)
    int_vis_mb, room_col_mbs = build_interior_mlo_shell(ct, mlo_plan)

    # 3. Export all YDR drawables
    hd_stats = [export_curtis_ydr(mb.name, mb.vis, stream_dir, cwxml_dir) for mb in wing_builders]
    lod1_stat = export_curtis_ydr(lod1_mb.name, lod1_mb.vis, stream_dir, cwxml_dir)
    slod1_stat = export_curtis_ydr(slod1_mb.name, slod1_mb.vis, stream_dir, cwxml_dir)
    shell_stat = export_curtis_ydr(int_vis_mb.name, int_vis_mb.vis, stream_dir, cwxml_dir, daylight_ao=(215, 212, 206, 255))

    # 4. Export Exterior & Interior Collision YBNs
    ext_shell_mb = build_exterior_campus_collision(ct, foot_cg, ext_portals, stage=stage)
    ext_col_specs: list[tuple[int, dict[str, ArchMeshBucket]]] = [
        (0, ext_shell_mb.col),
        (0, grounds_mb.col),
    ]
    for wb in wing_builders:
        if wb is not grounds_mb and wb.col:
            ext_col_specs.append((0, wb.col))
    ext_col_path, ext_col_tris = export_curtis_ybn("atcu_curtis_ext_col", ext_col_specs, stream_dir, cwxml_dir)

    mlo_col_specs = [(rid, rmb.col) for rid, rmb in sorted(room_col_mbs.items())]
    mlo_col_path, mlo_col_tris = export_curtis_ybn("atcu_curtis_mlo_col", mlo_col_specs, stream_dir, cwxml_dir)

    # 5. Native YTYP, YMAPs, Manifest & fxmanifest
    mlo_export = write_curtis_ytyp_and_ymaps(
        stream_dir,
        hd_stats,
        lod1_stat,
        slod1_stat,
        shell_stat,
        (frame.origin_x, frame.origin_y, frame.origin_z),
        frame.yaw_ccw_deg,
        mlo_plan,
    )
    manifest_res = generate_manifest_ymf(stream_dir)
    _write_fxmanifest(RESOURCE_DIR)

    # 6. GLB Previews (never blocks stream builds)
    export_curtis_glb([wing_builders[0].vis], handoff_dir / "atcu_w1_1904_hd.glb")
    export_curtis_glb([wb.vis for wb in wing_builders], handoff_dir / "atcu_campus_combined.glb")
    export_curtis_glb([int_vis_mb.vis], handoff_dir / "atcu_curtis_int_shell.glb")

    # 7. RAGE RSC7 check across all stream files
    rage_results = []
    for asset_p in sorted(stream_dir.glob("*")):
        if asset_p.suffix.lower() in (".ydr", ".ytd", ".ybn", ".ytyp", ".ymap", ".ymf"):
            rage_results.append(validate_rsc7_with_rage(asset_p))

    ext_bmin, ext_bmax = mlo_export["ext_bbox_min"], mlo_export["ext_bbox_max"]
    measured_foot = 1037.34 if stage == "slice1" else 7278.50 + 180.21 + 76.28
    mesh_w = round(ext_bmax[0] - ext_bmin[0], 3)
    mesh_d = round(ext_bmax[1] - ext_bmin[1], 3)
    mesh_h = round(ext_bmax[2] - ext_bmin[2], 3)

    meta = {
        "stage": stage,
        "nyc_bin": "5106483",
        "campus_bins": ["5106483", "5165063", "5166146"],
        "nyc_bbl": "5000220001",
        "building_name": "Curtis High School Campus",
        "archetype_name": "atcu_w1_1904_hd",
        "hd_archetypes": [s["name"] for s in hd_stats],
        "ytd_name": YTD_NAME,
        "ytd_size_bytes": ytd_path.stat().st_size,
        "world_anchor_fivem_xyz": [round(frame.origin_x, 4), round(frame.origin_y, 4), round(frame.origin_z, 4)],
        "world_pos_gta": [round(frame.origin_x, 4), round(frame.origin_y, 4), round(frame.origin_z, 4)],
        "heading_deg_ccw": round(frame.yaw_ccw_deg, 4),
        "heading_deg": round(frame.yaw_ccw_deg, 4),
        "foundation_drop_m": 1.35,
        "campus_grid_azimuth_deg": CAMPUS_GRID_AZIMUTH_DEG,
        "placed_floor_z_navd88": CAMPUS_FLOOR_Z_NAVD88,
        "measured_footprint_m2": round(measured_foot, 2),
        "mesh_footprint_m2": round(measured_foot, 2),
        "measured_height_m": float(gis["main_rec"]["height_m"]),
        "mesh_dimensions_m": [mesh_w, mesh_d, mesh_h],
        "ext_bbox_local_min": [round(v, 3) for v in ext_bmin],
        "ext_bbox_local_max": [round(v, 3) for v in ext_bmax],
        "drawables": hd_stats + [lod1_stat, slod1_stat, shell_stat],
        "ext_collision": {"path": str(ext_col_path), "triangles": ext_col_tris},
        "mlo_collision": {"path": str(mlo_col_path), "triangles": mlo_col_tris},
        "mlo_plan": mlo_plan,
        "mlo_export": mlo_export,
        "wings_metadata": WINGS_METADATA,
        "manifest_ymf": manifest_res,
        "rage_rsc7_ok": all(r["ok"] for r in rage_results),
        "rage_rsc7_count": len(rage_results),
        "rage_rsc7_failures": [r for r in rage_results if not r["ok"]],
    }
    (RESOURCE_DIR / "build_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Curtis High School FiveM Campus Resource.")
    parser.add_argument("--stage", choices=("slice1", "full"), default="full")
    args = parser.parse_args()
    meta = build_curtis_resource(stage=args.stage)
    print(f"[Curtis Builder] stage={meta['stage']} RAGE_OK={meta['rage_rsc7_ok']} ({meta['rage_rsc7_count']} binaries)")
    print(f"  YTD: {meta['ytd_size_bytes']/1e6:.2f} MB | ext_col={meta['ext_collision']['triangles']} tris | mlo_col={meta['mlo_collision']['triangles']} tris")
    for d in meta["drawables"]:
        print(f"  {d['name']:24s}: {d['triangles']:6d} tris, {d['vertices']:6d} verts, {d['size_bytes']/1024:6.1f} KB, z=[{d['bmin'][2]:.2f},{d['bmax'][2]:.2f}]")


if __name__ == "__main__":
    main()
