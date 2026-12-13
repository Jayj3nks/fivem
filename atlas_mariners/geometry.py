"""Mariners Harbor Houses — Exterior Architectural Geometry, Multi-Level Roofs, LOD0/1/2 & Collision Builder."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
import trimesh
import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion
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
    RenderBucket,
    ShaderGroup,
    ShaderInst,
    ShaderParameter,
    STANDARD_VERTEX_ATTR_DTYPES,
    VertexDataType,
)
from szio.types import Matrix, Vector

from atlas_foundation.asset_pipeline import (
    ArchMeshBucket,
    WORLD_COLLISION_FLAGS,
    WORLD_COLLISION_INCLUDE_FLAGS,
    _compute_normals_and_tangents,
    _triangulate_polygon_2d,
)
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual
from atlas_mariners.textures import MARINERS_MATERIALS


def _make_mariners_shader(mat_name: str) -> ShaderInst:
    spec = MARINERS_MATERIALS[mat_name]
    params = [
        ShaderParameter("DiffuseSampler", spec["diff"]),
        ShaderParameter("BumpSampler", spec["nrm"]),
        ShaderParameter("SpecSampler", spec["spec"]),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((0.75, 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((0.25, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((24.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec",
        preset_filename="normal_spec.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=params,
    )


def build_mariners_ydr(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    daylight_ao: tuple[int, int, int, int] = (230, 230, 230, 255),
) -> tuple[Path, tuple[float, float, float], tuple[float, float, float], int]:
    """Compile `ArchMeshBucket` dict into native `.ydr` + optional `.ydr.xml` using Mariners materials."""
    shaders: list[ShaderInst] = []
    geoms: list[Geometry] = []
    all_pts = []
    total_tris = 0

    for mat_name, b in buckets.items():
        if not b.faces:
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

        sidx = len(shaders)
        shaders.append(_make_mariners_shader(mat_name))
        geoms.append(
            Geometry(
                vertex_data_type=VertexDataType.DEFAULT,
                vertex_buffer=vb,
                index_buffer=faces.ravel().astype(np.uint32),
                bone_ids=np.array([], dtype=np.uint16),
                shader_index=sidx,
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


def build_mariners_ybn_from_world_buckets(
    name: str,
    col_buckets_list: list[tuple[dict[str, ArchMeshBucket], tuple[float, float, float], float]],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    room_id: int = 0,
) -> tuple[Path, int]:
    """Compile one or more transformed collision bucket sets into a single `.ybn` (BoundComposite + BVH)."""
    import pymateria.gta5 as _pm_g5

    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[int, CollisionMaterial] = {}

    for buckets, (ox, oy, oz), heading_deg_ccw in col_buckets_list:
        rad = math.radians(heading_deg_ccw)
        c_r, s_r = math.cos(rad), math.sin(rad)
        for mat_name, b in buckets.items():
            if not b.collidable or not b.faces:
                continue
            ph_id = int(MARINERS_MATERIALS[mat_name]["ph"])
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

    xs = [v.co[0] for v in b_verts]
    ys = [v.co[1] for v in b_verts]
    zs = [v.co[2] for v in b_verts]
    bb_min = Vector((min(xs), min(ys), min(zs)))
    bb_max = Vector((max(xs), max(ys), max(zs)))
    center = Vector((0.5 * (bb_min[0] + bb_max[0]), 0.5 * (bb_min[1] + bb_max[1]), 0.5 * (bb_min[2] + bb_max[2])))
    rad = math.dist(bb_min, bb_max) * 0.5
    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    first_mat = next(iter(mat_cache.values()))

    bvh = AssetBoundBvh(
        material=first_mat,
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
    comp = AssetBoundComposite(
        material=CollisionMaterial(0, 0, int(room_id), 0, 0, CollisionMaterialFlags(0)),
        centroid=center,
        radius_around_centroid=rad,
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
    bnd = _pm_g5.Bound.import_rsc(str(ybn_out)).result
    if isinstance(bnd, _pm_g5.BoundComposite) and not bnd.generate_bvh:
        bnd.generate_bvh = True
        _pm_g5.Bound.export_rsc(bnd, str(ybn_out))
    return ybn_out, len(b_prims)


def _ccw_ring_pts(poly: Polygon) -> list[tuple[float, float]]:
    ring = list(poly.exterior.coords)
    if not poly.exterior.is_ccw:
        ring = list(reversed(ring))
    return ring[:-1]


def _add_sign_quad(bucket: ArchMeshBucket, p0, p1, p2, p3, quad_idx: int) -> None:
    """Emit a quad UV-mapped to one quadrant of `atmh_sign_diff` (0:Mgmt, 1:CommCtr, 2:DayCare, 3:NYCHA)."""
    u0, u1 = (0.02, 0.48) if (quad_idx % 2 == 0) else (0.52, 0.98)
    v0, v1 = (0.52, 0.98) if (quad_idx < 2) else (0.02, 0.48)
    base = len(bucket.verts)
    bucket.verts.extend([p0, p1, p2, p3])
    bucket.uvs.extend([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    bucket.faces.append((base, base + 1, base + 2))
    bucket.faces.append((base, base + 2, base + 3))


def generate_mariners_exterior(
    cluster_id: str,
    local_poly: Polygon,
    height_m: float,
    stories: int,
    found_drop_m: float,
    mlo_plan: dict[str, Any],
    bulkhead_boxes_local: list[tuple[float, float, float, float, float]],
    low_wing_poly: Polygon | None = None,
    low_wing_height_m: float = 0.0,
    chimney_local: tuple[float, float, float, float] | None = None,
    detail_level: str = "LOD0",
    sign_quad_by_portal: dict[int, int] | None = None,
    high_wing_poly: Polygon | None = None,
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Generate Mariners Harbor exterior visual & simplified collision buckets in building-local space."""
    vis: dict[str, ArchMeshBucket] = {k: ArchMeshBucket(k, [], [], []) for k in MARINERS_MATERIALS}
    col: dict[str, ArchMeshBucket] = {k: ArchMeshBucket(k, [], [], []) for k in MARINERS_MATERIALS}

    parapet_h = 0.78
    plinth_top_z = 0.40
    f2f = height_m / max(1, stories)
    doorways = mlo_plan["exterior_doorways_local"]

    ring_pts = _ccw_ring_pts(local_poly)
    n_pts = len(ring_pts)

    # Determine high-zone polygon vs low-wing zone (if hybrid B06/B09) with zero seam gap or double-diff slivers
    high_poly: Polygon = local_poly
    if high_wing_poly is not None:
        high_poly = high_wing_poly
    elif low_wing_poly is not None:
        hp_raw = local_poly.difference(low_wing_poly)
        if isinstance(hp_raw, Polygon):
            high_poly = hp_raw
        elif hasattr(hp_raw, "geoms"):
            polys = [g for g in hp_raw.geoms if isinstance(g, Polygon)]
            high_poly = max(polys, key=lambda p: p.area) if polys else local_poly

    def _split_perim_edge(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float, float, float, bool]]:
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.05:
            return []
        if low_wing_poly is None:
            return [(x0, y0, x1, y1, False)]
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        edge_line = LineString([(x0, y0), (x1, y1)])
        inter = edge_line.intersection(high_poly.buffer(0.02, join_style=2))
        high_intervals: list[tuple[float, float]] = []

        def _collect(geom: Any) -> None:
            if geom.is_empty:
                return
            if geom.geom_type == "LineString":
                ts = [((px - x0) * ux + (py - y0) * uy) for px, py in geom.coords]
                if not ts:
                    return
                ta = 0.0 if min(ts) < 0.03 else max(0.0, min(ts))
                tb = elen if max(ts) > elen - 0.03 else min(elen, max(ts))
                if tb - ta > 0.05:
                    high_intervals.append((ta, tb))
            elif hasattr(geom, "geoms"):
                for g in geom.geoms:
                    _collect(g)

        _collect(inter)
        high_intervals.sort()
        merged: list[tuple[float, float]] = []
        for ta, tb in high_intervals:
            if merged and ta <= merged[-1][1] + 0.03:
                merged[-1] = (merged[-1][0], max(merged[-1][1], tb))
            else:
                merged.append((ta, tb))

        segs: list[tuple[float, float, float, float, bool]] = []
        cur = 0.0
        for ta, tb in merged:
            if ta > cur + 0.05:
                segs.append((x0 + ux * cur, y0 + uy * cur, x0 + ux * ta, y0 + uy * ta, True))
            segs.append((x0 + ux * ta, y0 + uy * ta, x0 + ux * tb, y0 + uy * tb, False))
            cur = tb
        if elen - cur > 0.05:
            segs.append((x0 + ux * cur, y0 + uy * cur, x1, y1, True))
        if not segs:
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            is_low = Point(mx, my).distance(low_wing_poly) < Point(mx, my).distance(high_poly)
            segs.append((x0, y0, x1, y1, is_low))
        return segs

    perim_segs: list[tuple[float, float, float, float, bool]] = []
    for i in range(n_pts):
        x0, y0 = ring_pts[i]
        x1, y1 = ring_pts[(i + 1) % n_pts]
        perim_segs.extend(_split_perim_edge(x0, y0, x1, y1))

    # Match each exterior doorway to its closest perimeter segment
    door_by_seg: dict[int, list[dict[str, Any]]] = {}
    for dw in doorways:
        best_i, best_d = -1, 1e9
        dcx, dcy = dw["center_x"], dw["center_y"]
        odx, ody = dw["outward_dir"]
        for i, (x0, y0, x1, y1, _is_low) in enumerate(perim_segs):
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < dw["width_m"] + 0.5:
                continue
            ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
            nx, ny = uy, -ux
            if nx * odx + ny * ody < 0.7:
                continue
            t = max(0.0, min(elen, (dcx - x0) * ux + (dcy - y0) * uy))
            px, py = x0 + ux * t, y0 + uy * t
            d = math.hypot(px - dcx, py - dcy)
            if d < best_d:
                best_d = d
                best_i = i
        if best_i >= 0:
            door_by_seg.setdefault(best_i, []).append(dw)

    # 1. Perimeter walls + multi-portal doorway cutouts + windows + sills + roof rails
    for i, (x0, y0, x1, y1, is_low) in enumerate(perim_segs):
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.05:
            continue
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = uy, -ux

        edge_h = low_wing_height_m if is_low else height_m
        edge_stories = 1 if is_low else stories
        edge_f2f = edge_h / max(1, edge_stories)
        top_z = edge_h + parapet_h

        edge_doors = door_by_seg.get(i, [])
        if edge_doors:
            # Sort doors along segment
            cuts = []
            for dw in edge_doors:
                t_proj = (dw["center_x"] - x0) * ux + (dw["center_y"] - y0) * uy
                hw = dw["width_m"] * 0.5
                t_a = max(0.30, min(elen - dw["width_m"] - 0.30, t_proj - hw))
                t_b = t_a + dw["width_m"]
                cuts.append((t_a, t_b, dw))
            cuts.sort(key=lambda x: x[0])

            cursor = 0.0
            for t_a, t_b, dw in cuts:
                dh = dw["height_m"]
                if t_a > cursor + 0.03:
                    sx, sy = x0 + ux * cursor, y0 + uy * cursor
                    ax, ay = x0 + ux * t_a, y0 + uy * t_a
                    vis["atmh_concrete_trim"].add_quad((sx, sy, -found_drop_m), (ax, ay, -found_drop_m), (ax, ay, plinth_top_z), (sx, sy, plinth_top_z))
                    vis["atmh_brick_nycha"].add_quad((sx, sy, plinth_top_z), (ax, ay, plinth_top_z), (ax, ay, top_z), (sx, sy, top_z), uv_scale=0.35)
                    col["atmh_brick_nycha"].add_quad((sx, sy, -found_drop_m), (ax, ay, -found_drop_m), (ax, ay, top_z), (sx, sy, top_z))
                # Concrete threshold landing pad + solid stoop foundation plinth below z=0.0 + canopy
                ax, ay = x0 + ux * t_a, y0 + uy * t_a
                bx, by = x0 + ux * t_b, y0 + uy * t_b
                # Seal plinth riser below threshold z=0.0 across doorway width (never blocks z=+1.15m raycast!)
                vis["atmh_concrete_trim"].add_quad((ax, ay, -found_drop_m), (bx, by, -found_drop_m), (bx, by, 0.0), (ax, ay, 0.0))
                col["atmh_concrete_trim"].add_quad((ax, ay, -found_drop_m), (bx, by, -found_drop_m), (bx, by, 0.0), (ax, ay, 0.0))
                if detail_level in ("LOD0", "LOD1"):
                    tx0, ty0 = ax + nx * 1.45, ay + ny * 1.45
                    tx1, ty1 = bx + nx * 1.45, by + ny * 1.45
                    # Top landing surface (+Z upward normal)
                    vis["atmh_concrete_trim"].add_quad((ax, ay, 0.0), (tx0, ty0, -0.05), (tx1, ty1, -0.05), (bx, by, 0.0))
                    col["atmh_concrete_trim"].add_quad((ax, ay, 0.0), (tx0, ty0, -0.05), (tx1, ty1, -0.05), (bx, by, 0.0))
                    # Solid concrete stoop front & side aprons down to -found_drop_m
                    vis["atmh_concrete_trim"].add_quad((tx0, ty0, -found_drop_m), (tx1, ty1, -found_drop_m), (tx1, ty1, -0.05), (tx0, ty0, -0.05))
                    vis["atmh_concrete_trim"].add_quad((tx0, ty0, -found_drop_m), (tx0, ty0, -0.05), (ax, ay, 0.0), (ax, ay, -found_drop_m))
                    vis["atmh_concrete_trim"].add_quad((bx, by, -found_drop_m), (bx, by, 0.0), (tx1, ty1, -0.05), (tx1, ty1, -found_drop_m))
                    col["atmh_concrete_trim"].add_quad((tx0, ty0, -found_drop_m), (tx1, ty1, -found_drop_m), (tx1, ty1, -0.05), (tx0, ty0, -0.05))
                    col["atmh_concrete_trim"].add_quad((tx0, ty0, -found_drop_m), (tx0, ty0, -0.05), (ax, ay, 0.0), (ax, ay, -found_drop_m))
                    col["atmh_concrete_trim"].add_quad((bx, by, -found_drop_m), (bx, by, 0.0), (tx1, ty1, -0.05), (tx1, ty1, -found_drop_m))
                    # Stone pilasters flanking doorway (Mariners_Harbor_Houses_jeh.jpg style!)
                    pil_w, pil_d = 0.28, 0.14
                    vis["atmh_concrete_trim"].add_quad((ax - ux * pil_w + nx * pil_d, ay - uy * pil_w + ny * pil_d, 0.0), (ax + nx * pil_d, ay + ny * pil_d, 0.0), (ax + nx * pil_d, ay + ny * pil_d, dh + 0.15), (ax - ux * pil_w + nx * pil_d, ay - uy * pil_w + ny * pil_d, dh + 0.15))
                    vis["atmh_concrete_trim"].add_quad((bx + nx * pil_d, by + ny * pil_d, 0.0), (bx + ux * pil_w + nx * pil_d, by + uy * pil_w + ny * pil_d, 0.0), (bx + ux * pil_w + nx * pil_d, by + uy * pil_w + ny * pil_d, dh + 0.15), (bx + nx * pil_d, by + ny * pil_d, dh + 0.15))
                    # Metal entry canopy (fixed outward +Z top and -Z bottom normals)
                    can_d = 1.50
                    cx0, cy0 = ax - ux * 0.38, ay - uy * 0.38
                    cx1, cy1 = bx + ux * 0.38, by + uy * 0.38
                    ox0, oy0 = cx0 + nx * can_d, cy0 + ny * can_d
                    ox1, oy1 = cx1 + nx * can_d, cy1 + ny * can_d
                    cz0, cz1 = dh + 0.08, dh + 0.32
                    vis["atmh_entry_metal"].add_quad((ox0, oy0, cz0), (ox1, oy1, cz0), (ox1, oy1, cz1), (ox0, oy0, cz1))
                    vis["atmh_entry_metal"].add_quad((cx0, cy0, cz1), (ox0, oy0, cz1), (ox1, oy1, cz1), (cx1, cy1, cz1))
                    vis["atmh_entry_metal"].add_quad((ox0, oy0, cz0), (cx0, cy0, cz0), (cx1, cy1, cz0), (ox1, oy1, cz0))
                    # Facility sign fascia if designated
                    if sign_quad_by_portal and dw["portal_index"] in sign_quad_by_portal and detail_level == "LOD0":
                        qid = sign_quad_by_portal[dw["portal_index"]]
                        sx0, sy0 = cx0 + nx * (can_d + 0.03), cy0 + ny * (can_d + 0.03)
                        sx1, sy1 = cx1 + nx * (can_d + 0.03), cy1 + ny * (can_d + 0.03)
                        _add_sign_quad(vis["atmh_sign_board"], (sx0, sy0, cz0 + 0.02), (sx1, sy1, cz0 + 0.02), (sx1, sy1, cz1 + 0.42), (sx0, sy0, cz1 + 0.42), qid)
                # Wall directly above doorway up to parapet
                vis["atmh_brick_nycha"].add_quad((ax, ay, dh), (bx, by, dh), (bx, by, top_z), (ax, ay, top_z), uv_scale=0.35)
                col["atmh_brick_nycha"].add_quad((ax, ay, dh), (bx, by, dh), (bx, by, top_z), (ax, ay, top_z))
                cursor = t_b
            if elen > cursor + 0.03:
                sx, sy = x0 + ux * cursor, y0 + uy * cursor
                vis["atmh_concrete_trim"].add_quad((sx, sy, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, plinth_top_z), (sx, sy, plinth_top_z))
                vis["atmh_brick_nycha"].add_quad((sx, sy, plinth_top_z), (x1, y1, plinth_top_z), (x1, y1, top_z), (sx, sy, top_z), uv_scale=0.35)
                col["atmh_brick_nycha"].add_quad((sx, sy, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, top_z), (sx, sy, top_z))
        else:
            vis["atmh_concrete_trim"].add_quad((x0, y0, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, plinth_top_z), (x0, y0, plinth_top_z))
            vis["atmh_brick_nycha"].add_quad((x0, y0, plinth_top_z), (x1, y1, plinth_top_z), (x1, y1, top_z), (x0, y0, top_z), uv_scale=0.35)
            col["atmh_brick_nycha"].add_quad((x0, y0, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, top_z), (x0, y0, top_z))

        # LOD0: Parapet coping + subtle top spandrel band + window grid + galvanized rooftop safety rail!
        if detail_level == "LOD0" and elen >= 2.2:
            # Parapet coping
            vis["atmh_concrete_trim"].add_quad(
                (x0 + nx * 0.07, y0 + ny * 0.07, top_z - 0.16),
                (x1 + nx * 0.07, y1 + ny * 0.07, top_z - 0.16),
                (x1 + nx * 0.07, y1 + ny * 0.07, top_z),
                (x0 + nx * 0.07, y0 + ny * 0.07, top_z),
            )
            # Subtle dark brick top-floor frieze band
            vis["atmh_brick_dark"].add_quad(
                (x0 + nx * 0.03, y0 + ny * 0.03, edge_h - 0.18),
                (x1 + nx * 0.03, y1 + ny * 0.03, edge_h - 0.18),
                (x1 + nx * 0.03, y1 + ny * 0.03, edge_h),
                (x0 + nx * 0.03, y0 + ny * 0.03, edge_h),
            )

            # Galvanized rooftop perimeter safety railing on 6-story & 3-story roofs!
            if not is_low and elen >= 3.5:
                rail_z0 = top_z
                rail_z1 = top_z + 0.98
                # Top & mid horizontal rails (thin 3D bars!)
                for rz in (rail_z0 + 0.48, rail_z1):
                    vis["atmh_roof_rail"].add_quad(
                        (x0 + nx * 0.04, y0 + ny * 0.04, rz - 0.04),
                        (x1 + nx * 0.04, y1 + ny * 0.04, rz - 0.04),
                        (x1 + nx * 0.04, y1 + ny * 0.04, rz + 0.04),
                        (x0 + nx * 0.04, y0 + ny * 0.04, rz + 0.04),
                    )
                n_posts = max(2, int(elen // 3.0) + 1)
                for p_idx in range(n_posts):
                    tp = (p_idx + 0.15) / max(1, n_posts - 0.7) if n_posts > 1 else 0.5
                    tp = min(0.95, max(0.05, p_idx / max(1, n_posts - 1)))
                    px, py = x0 + (x1 - x0) * tp, y0 + (y1 - y0) * tp
                    vis["atmh_roof_rail"].add_quad(
                        (px - ux * 0.03 + nx * 0.04, py - uy * 0.03 + ny * 0.04, rail_z0),
                        (px + ux * 0.03 + nx * 0.04, py + uy * 0.03 + ny * 0.04, rail_z0),
                        (px + ux * 0.03 + nx * 0.04, py + uy * 0.03 + ny * 0.04, rail_z1),
                        (px - ux * 0.03 + nx * 0.04, py - uy * 0.03 + ny * 0.04, rail_z1),
                    )

            # Window bays matching ~2.2-2.6m NYCHA rhythm (4 bays on ~9.2m end walls!)
            nbays = max(1, int(round(elen / 2.45))) if elen >= 2.6 else 1
            win_hw = 0.68 if not is_low else 0.95
            win_mat = "atmh_window_facility" if is_low else "atmh_window_glass"
            for b in range(nbays):
                t_mid = (b + 0.5) / nbays
                mx, my = x0 + (x1 - x0) * t_mid, y0 + (y1 - y0) * t_mid
                # Ground-floor cellar louver vents under alternating bays
                if b % 2 == 0 and not edge_doors and elen >= 5.0:
                    vx0, vy0 = mx - ux * 0.45 + nx * 0.03, my - uy * 0.45 + ny * 0.03
                    vx1, vy1 = mx + ux * 0.45 + nx * 0.03, my + uy * 0.45 + ny * 0.03
                    vis["atmh_brick_dark"].add_quad((vx0, vy0, 0.05), (vx1, vy1, 0.05), (vx1, vy1, 0.36), (vx0, vy0, 0.36))

                for fl in range(edge_stories):
                    if fl == 0 and edge_doors:
                        if any(math.hypot(mx - dw["center_x"], my - dw["center_y"]) < dw["width_m"] * 0.95 for dw in edge_doors):
                            continue
                    wz0 = fl * edge_f2f + (0.95 if not is_low else 0.85)
                    wz1 = min(wz0 + (1.48 if not is_low else 1.75), (fl + 1) * edge_f2f - 0.32)
                    if wz1 - wz0 < 0.75:
                        continue
                    wx0, wy0 = mx - ux * win_hw, my - uy * win_hw
                    wx1, wy1 = mx + ux * win_hw, my + uy * win_hw
                    wp0 = (wx0 + nx * 0.045, wy0 + ny * 0.045, wz0)
                    wp1 = (wx1 + nx * 0.045, wy1 + ny * 0.045, wz0)
                    wp2 = (wx1 + nx * 0.045, wy1 + ny * 0.045, wz1)
                    wp3 = (wx0 + nx * 0.045, wy0 + ny * 0.045, wz1)
                    base = len(vis[win_mat].verts)
                    vis[win_mat].verts.extend([wp0, wp1, wp2, wp3])
                    vis[win_mat].uvs.extend([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
                    vis[win_mat].faces.append((base, base + 1, base + 2))
                    vis[win_mat].faces.append((base, base + 2, base + 3))
                    # Concrete sill + dark brick lintel header
                    sp0 = (wx0 + nx * 0.09, wy0 + ny * 0.09, wz0 - 0.10)
                    sp1 = (wx1 + nx * 0.09, wy1 + ny * 0.09, wz0 - 0.10)
                    sp2 = (wx1 + nx * 0.09, wy1 + ny * 0.09, wz0)
                    sp3 = (wx0 + nx * 0.09, wy0 + ny * 0.09, wz0)
                    vis["atmh_concrete_trim"].add_quad(sp0, sp1, sp2, sp3)
        elif detail_level == "LOD1" and elen >= 3.5:
            vis["atmh_concrete_trim"].add_quad(
                (x0 + nx * 0.05, y0 + ny * 0.05, top_z - 0.20),
                (x1 + nx * 0.05, y1 + ny * 0.05, top_z - 0.20),
                (x1 + nx * 0.05, y1 + ny * 0.05, top_z),
                (x0 + nx * 0.05, y0 + ny * 0.05, top_z),
            )

    # 2. Stepped upper facade walls where 6-story tower rises above 1-story Day Care / Boiler wing
    if low_wing_poly is not None:
        h_pts = _ccw_ring_pts(high_poly)
        nh = len(h_pts)
        for i in range(nh):
            x0, y0 = h_pts[i]
            x1, y1 = h_pts[(i + 1) % nh]
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < 0.15:
                continue
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            # Only emit step wall along interior edges touching the low wing!
            if Point(mx, my).distance(low_wing_poly) < 0.25 and Point(mx, my).distance(local_poly.exterior) > 0.12:
                vis["atmh_brick_nycha"].add_quad((x0, y0, low_wing_height_m), (x1, y1, low_wing_height_m), (x1, y1, height_m + parapet_h), (x0, y0, height_m + parapet_h), uv_scale=0.35)
                col["atmh_brick_nycha"].add_quad((x0, y0, low_wing_height_m), (x1, y1, low_wing_height_m), (x1, y1, height_m + parapet_h), (x0, y0, height_m + parapet_h))
                if detail_level == "LOD0" and elen >= 3.0:
                    ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
                    nx, ny = uy, -ux
                    vis["atmh_concrete_trim"].add_quad(
                        (x0 + nx * 0.07, y0 + ny * 0.07, height_m + parapet_h - 0.16),
                        (x1 + nx * 0.07, y1 + ny * 0.07, height_m + parapet_h - 0.16),
                        (x1 + nx * 0.07, y1 + ny * 0.07, height_m + parapet_h),
                        (x0 + nx * 0.07, y0 + ny * 0.07, height_m + parapet_h),
                    )
                    # Upper floor windows above low wing roof
                    nb = max(1, int(round(elen / 2.6)))
                    for b in range(nb):
                        t_m = (b + 0.5) / nb
                        wx, wy = x0 + (x1 - x0) * t_m, y0 + (y1 - y0) * t_m
                        for fl in range(2, stories):
                            wz0 = fl * f2f + 0.95
                            wz1 = min(wz0 + 1.48, (fl + 1) * f2f - 0.32)
                            if wz1 - wz0 < 0.75:
                                continue
                            p0 = (wx - ux * 0.65 + nx * 0.045, wy - uy * 0.65 + ny * 0.045, wz0)
                            p1 = (wx + ux * 0.65 + nx * 0.045, wy + uy * 0.65 + ny * 0.045, wz0)
                            p2 = (wx + ux * 0.65 + nx * 0.045, wy + uy * 0.65 + ny * 0.045, wz1)
                            p3 = (wx - ux * 0.65 + nx * 0.045, wy - uy * 0.65 + ny * 0.045, wz1)
                            base = len(vis["atmh_window_glass"].verts)
                            vis["atmh_window_glass"].verts.extend([p0, p1, p2, p3])
                            vis["atmh_window_glass"].uvs.extend([(0, 0), (1, 0), (1, 1), (0, 1)])
                            vis["atmh_window_glass"].faces.append((base, base + 1, base + 2))
                            vis["atmh_window_glass"].faces.append((base, base + 2, base + 3))

    # 3. Flat roof decks (triangulated exact polygons for high zone & optional low wing)
    for (ax, ay), (bx, by), (cx, cy) in _triangulate_polygon_2d(high_poly):
        vis["atmh_roof_membrane"].add_tri((ax, ay, height_m), (bx, by, height_m), (cx, cy, height_m))
        col["atmh_roof_membrane"].add_tri((ax, ay, height_m), (bx, by, height_m), (cx, cy, height_m))

    if low_wing_poly is not None:
        lw_clean = low_wing_poly if high_wing_poly is not None else low_wing_poly.difference(high_poly)
        lw_geoms = list(lw_clean.geoms) if isinstance(lw_clean, MultiPolygon) else [lw_clean]
        for sub in lw_geoms:
            if sub.area < 1.0:
                continue
            for (ax, ay), (bx, by), (cx, cy) in _triangulate_polygon_2d(sub):
                vis["atmh_roof_membrane"].add_tri((ax, ay, low_wing_height_m), (bx, by, low_wing_height_m), (cx, cy, low_wing_height_m))
                col["atmh_roof_membrane"].add_tri((ax, ay, low_wing_height_m), (bx, by, low_wing_height_m), (cx, cy, low_wing_height_m))

    # 4. Rooftop bulkheads (exact 3D LoD2 coordinates!) & Boiler chimney stack (B09)
    for bx0, bx1, by0, by1, bh_h in bulkhead_boxes_local:
        vis["atmh_brick_nycha"].add_box(bx0, bx1, by0, by1, height_m, height_m + bh_h, omit_faces={"bottom"})
        col["atmh_brick_nycha"].add_box(bx0, bx1, by0, by1, height_m, height_m + bh_h, omit_faces={"bottom"})
        if detail_level in ("LOD0", "LOD1"):
            vis["atmh_concrete_trim"].add_box(bx0 - 0.08, bx1 + 0.08, by0 - 0.08, by1 + 0.08, height_m + bh_h, height_m + bh_h + 0.22, omit_faces={"bottom"})
        if detail_level == "LOD0":
            # Mechanical vent hood atop bulkhead
            vcx, vcy = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1)
            vis["atmh_entry_metal"].add_box(vcx - 0.45, vcx + 0.45, vcy - 0.45, vcy + 0.45, height_m + bh_h + 0.22, height_m + bh_h + 0.85, omit_faces={"bottom"})

    if chimney_local is not None:
        cx_s, cy_s, half_w, stack_h = chimney_local
        z_base = low_wing_height_m if low_wing_poly is not None else height_m
        vis["atmh_brick_nycha"].add_box(cx_s - half_w, cx_s + half_w, cy_s - half_w, cy_s + half_w, z_base, stack_h, omit_faces={"bottom"})
        col["atmh_brick_nycha"].add_box(cx_s - half_w, cx_s + half_w, cy_s - half_w, cy_s + half_w, z_base, stack_h, omit_faces={"bottom"})
        if detail_level in ("LOD0", "LOD1"):
            vis["atmh_concrete_trim"].add_box(cx_s - half_w - 0.08, cx_s + half_w + 0.08, cy_s - half_w - 0.08, cy_s + half_w + 0.08, stack_h, stack_h + 0.35, omit_faces={"bottom"})

    return vis, col


def export_mariners_glb(buckets: dict[str, ArchMeshBucket], out_glb: Path) -> Path:
    """Export combined local architectural mesh as `.glb` using Mariners material colors."""
    scene = trimesh.Scene()
    for mat_name, b in buckets.items():
        if not b.faces:
            continue
        rgba = MARINERS_MATERIALS[mat_name]["color"]
        m = trimesh.Trimesh(
            vertices=np.asarray(b.verts, dtype=np.float32),
            faces=np.asarray(b.faces, dtype=np.int32),
            process=False,
        )
        m.visual.face_colors = np.tile(np.array(rgba, dtype=np.uint8), (len(b.faces), 1))
        scene.add_geometry(m, node_name=mat_name)
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    scene.export(str(out_glb))
    return out_glb
