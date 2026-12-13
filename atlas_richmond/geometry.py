"""Project Atlas Worktree 04 (atlas-richmond) — Architectural & MLO Geometry Pipeline.

Delivers:
  - Faithful architectural geometry differentiation between:
      * Richmond Terrace Houses (1963, LaPierre Litchfield & Partners):
        Z-stepped 8-story slabs, dark red-brown masonry plinth w/ downhill basement windows,
        light pale-buff broad facades, warm medium-brown end walls & 1.8 m corner returns,
        no inter-floor concrete belt courses, light aluminum parapet coping + safety rail,
        LoD2 masonry bulkhead, cantilevered flat canopies, multi-wing Community Center (71 Jersey)
        and split-level walkout Management/Maintenance wing (121/111 Jersey).
      * Cassidy-Lafayette Houses (1971, Federal Turnkey Elderly):
        Serrated 6-story footprints with uniform warm russet-brown brick, extended vertical
        party-wall brick fins (+0.75 m above parapet), recessed screened loggia balcony tiers
        with exposed slab edges, exterior black steel fire escapes, bright white EPDM roof,
        3 LoD2 penthouses per 6-story wing, unified H-complex (BIN 5001762 + 1-story 125 Cassidy
        Senior Center bridge w/ masonry piers & white fascia), and octagonal pavilion (BIN 5166134).
  - Ancillary structures (`BIN 5166134` octagonal pavilion, `BIN 5146062` Bldg 7 garage) +
    surveyed parcel retaining walls (`retaining_walls.json`).
  - Dual compilation via `pymateria` + `szio` (`ATRM_MATERIALS` shared `.ytd`, `.ydr` LOD0/1/2,
    `.ybn` static & MLO BVH collisions, CW-XML, and `.glb` previews).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pymateria.gta5 as gta5
from shapely.geometry import LineString, MultiPolygon, Polygon, box
from shapely.ops import unary_union
from szio.gta5 import (
    AssetBoundBvh,
    AssetBoundComposite,
    AssetDrawable,
    BoundPrimitive,
    BoundPrimitiveType,
    BoundVertex,
    CollisionMaterial,
    CollisionMaterialFlags,
    Geometry,
    LodLevel,
    Model,
    ShaderGroup,
    STANDARD_VERTEX_ATTR_DTYPES,
    VertexDataType,
)
from szio.types import Matrix, Vector
import trimesh

from atlas_foundation import EXISTING_RAW_GIS_DIR
from atlas_foundation.asset_pipeline import (
    ArchMeshBucket,
    WORLD_COLLISION_FLAGS,
    WORLD_COLLISION_INCLUDE_FLAGS,
    _compute_normals_and_tangents,
    _triangulate_polygon_2d,
)
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual
from atlas_foundation.coords import (
    BuildingFrame,
    epsg32118_to_fivem,
    fivem_to_blender_local,
    sample_dem_elevation_m,
)

from atlas_richmond.textures import ATRM_MATERIALS, make_atrm_shader

NYC_LOD2_TILES_DIR = Path(r"C:\Users\Shadow\Desktop\Staten_Island\datasets\raw\nyc_3d_surveyed\tiles")

_LOD2_CACHE: dict[str, dict[str, Any]] = {}


def load_lod2_building(nyc_bin: str) -> dict[str, Any] | None:
    """Load NYC OTI 3D LoD2 surveyed record (`roof_surfaces`, etc.) for `nyc_bin`."""
    if not _LOD2_CACHE:
        for tid in ("tile_013_017", "tile_014_017"):
            p = NYC_LOD2_TILES_DIR / f"{tid}.json"
            if p.exists():
                bmap = json.loads(p.read_text(encoding="utf-8")).get("buildings", {})
                if isinstance(bmap, dict):
                    _LOD2_CACHE.update(bmap)
    return _LOD2_CACHE.get(str(nyc_bin))


def _make_buckets() -> dict[str, ArchMeshBucket]:
    return {k: ArchMeshBucket(k, [], [], []) for k in ATRM_MATERIALS}


def _add_uv_panel(
    b: ArchMeshBucket,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    p3: tuple[float, float, float],
) -> None:
    """Emit a quad with full [0..1] UVs (used for architectural windows/screens/doors)."""
    base = len(b.verts)
    b.verts.extend([p0, p1, p2, p3])
    b.uvs.extend([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
    b.faces.append((base, base + 1, base + 2))
    b.faces.append((base, base + 2, base + 3))


def build_atrm_ydr_from_buckets(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    daylight_ao: tuple[int, int, int, int] = (232, 232, 232, 255),
) -> tuple[Path, tuple[float, float, float], tuple[float, float, float], int]:
    """Compile `ArchMeshBucket` dict using `ATRM_MATERIALS` into native `.ydr` + `.ydr.xml`."""
    shaders = []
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

        shader_idx = len(shaders)
        shaders.append(make_atrm_shader(mat_name))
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

    if not all_pts:
        raise RuntimeError(f"Drawable {name} has 0 triangles!")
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


def build_atrm_ybn_from_buckets(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    world_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    heading_deg_ccw: float = 0.0,
    room_id: int = 0,
) -> tuple[Path, int]:
    """Compile simplified collision mesh buckets using `ATRM_MATERIALS` ph IDs into native `.ybn`."""
    rad = math.radians(heading_deg_ccw)
    c_r, s_r = math.cos(rad), math.sin(rad)
    ox, oy, oz = world_offset

    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[int, CollisionMaterial] = {}

    for mat_name, b in buckets.items():
        if not b.collidable or not b.faces:
            continue
        ph_id = int(ATRM_MATERIALS[mat_name]["ph"])
        cm = mat_cache.get(ph_id)
        if cm is None:
            cm = CollisionMaterial(ph_id, 0, int(room_id), 0, 0, CollisionMaterialFlags(0))
            mat_cache[ph_id] = cm
        base = len(b_verts)
        transform_pts = abs(heading_deg_ccw) > 1e-9 or abs(ox) > 1e-9 or abs(oy) > 1e-9 or abs(oz) > 1e-9
        for vx, vy, vz in b.verts:
            if transform_pts:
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
        raise RuntimeError(f"Collision builder for {name} received 0 triangles!")

    xs = [v.co[0] for v in b_verts]
    ys = [v.co[1] for v in b_verts]
    zs = [v.co[2] for v in b_verts]
    bb_min = Vector((min(xs), min(ys), min(zs)))
    bb_max = Vector((max(xs), max(ys), max(zs)))
    center = Vector((0.5 * (bb_min[0] + bb_max[0]), 0.5 * (bb_min[1] + bb_max[1]), 0.5 * (bb_min[2] + bb_max[2])))
    sr = math.dist(bb_min, bb_max) * 0.5
    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    first_mat = next(iter(mat_cache.values()))

    bvh = AssetBoundBvh(
        material=first_mat,
        centroid=center,
        radius_around_centroid=sr,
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
        radius_around_centroid=sr,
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


def export_atrm_glb_preview(buckets: dict[str, ArchMeshBucket], out_glb: Path) -> Path:
    """Export combined architectural buckets to `.glb` using `ATRM_MATERIALS` diffuse tints."""
    scene = trimesh.Scene()
    for mat_name, b in buckets.items():
        if not b.faces:
            continue
        rgba = ATRM_MATERIALS[mat_name]["color"]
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


def _partition_tiers(
    nyc_bin: str,
    spec: dict[str, Any],
    local_poly: Polygon,
    lod2_rec: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split `local_poly` into exact watertight architectural wing tiers + LoD2 rooftop penthouses."""
    datum = float(spec["floor_datum_z_m"])
    main_h = round(float(spec["roof_z_m"]) - datum, 3)
    main_floors = int(spec["floors"])
    penthouses: list[dict[str, Any]] = []

    # Extract LoD2 rooftop bulkheads / penthouses above main roof
    if lod2_rec:
        for rs in lod2_rec.get("roof_surfaces", []):
            if len(rs) < 3:
                continue
            z_avg = sum(float(p[2]) for p in rs) / len(rs)
            z_loc = round(z_avg - datum, 3)
            # Rooftop penthouses sit at least 1.4m higher than main residential roof
            if z_loc > main_h + 1.4:
                # Caller passes frame when converting; handle here via passed pre-local surfaces OR keep world-free fallback
                pass

    def _to_polys(geom) -> list[Polygon]:
        if geom.is_empty:
            return []
        if isinstance(geom, Polygon):
            return [geom] if geom.area > 4.0 else []
        if isinstance(geom, MultiPolygon):
            return [g for g in geom.geoms if g.area > 4.0]
        if hasattr(geom, "geoms"):
            out = []
            for g in geom.geoms:
                out.extend(_to_polys(g))
            return out
        return []

    tiers: list[dict[str, Any]] = []
    if nyc_bin == "5108499":
        # 81 Jersey Tower (23.91 m, 8F) + attached North Community Center (4.30 m, 1F) + West 1F Wing (3.10 m, 1F)
        low_n_mask = box(-25.0, 2.6, 15.0, 25.0)
        low_w_mask = box(-40.0, -20.0, -19.8, 10.0)
        for p in _to_polys(local_poly.intersection(low_n_mask)):
            tiers.append({"poly": p, "height_m": 4.30, "floors": 1, "kind": "community"})
        for p in _to_polys(local_poly.intersection(low_w_mask).difference(low_n_mask)):
            tiers.append({"poly": p, "height_m": 3.10, "floors": 1, "kind": "community"})
        for p in _to_polys(local_poly.difference(unary_union([low_n_mask, low_w_mask]))):
            tiers.append({"poly": p, "height_m": main_h, "floors": main_floors, "kind": "tower"})
    elif nyc_bin == "5001762":
        # H-complex: West 6F wing (17.51 m) + Center 125 Senior Bridge (4.09 m) + East 6F wing (17.78 m)
        bridge_mask = box(-15.5, -25.0, 15.5, 15.0)
        west_mask = box(-40.0, -35.0, -15.5, 40.0)
        east_mask = box(15.5, -35.0, 40.0, 40.0)
        for p in _to_polys(local_poly.intersection(bridge_mask)):
            tiers.append({"poly": p, "height_m": 4.09, "floors": 1, "kind": "senior_bridge"})
        for p in _to_polys(local_poly.intersection(west_mask)):
            tiers.append({"poly": p, "height_m": 17.51, "floors": 6, "kind": "wing"})
        for p in _to_polys(local_poly.intersection(east_mask)):
            tiers.append({"poly": p, "height_m": 17.78, "floors": 6, "kind": "wing"})
    else:
        tiers.append({"poly": local_poly, "height_m": main_h, "floors": main_floors, "kind": "main"})

    return tiers, penthouses


def _match_doorways_to_edges(
    ring_pts: list[tuple[float, float]],
    ext_doorways: list[dict[str, Any]],
) -> dict[int, list[dict[str, Any]]]:
    """Assign each exterior doorway uniquely to the best matching exterior polygon edge."""
    assigned: dict[int, list[dict[str, Any]]] = {}
    n_pts = len(ring_pts)
    for dw in ext_doorways:
        dx, dy = float(dw["outer_center_x"]), float(dw["outer_center_y"])
        best_i = -1
        best_d = 1e9
        best_proj = 0.0
        for i in range(n_pts):
            x0, y0 = ring_pts[i]
            x1, y1 = ring_pts[(i + 1) % n_pts]
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < float(dw["width_m"]) + 0.50:
                continue
            ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
            t = ((dx - x0) * ux + (dy - y0) * uy)
            t_clamped = max(0.0, min(elen, t))
            px, py = x0 + ux * t_clamped, y0 + uy * t_clamped
            d = math.hypot(px - dx, py - dy)
            if d < best_d:
                best_d = d
                best_i = i
                best_proj = t_clamped
        if best_i >= 0 and best_d < 3.0:
            assigned.setdefault(best_i, []).append({**dw, "_t_proj": best_proj})
    return assigned


def _emit_vestibule_and_apron(
    vis: dict[str, ArchMeshBucket],
    col: dict[str, ArchMeshBucket],
    dw: dict[str, Any],
    ax: float,
    ay: float,
    bx: float,
    by: float,
    nx: float,
    ny: float,
    ux: float,
    uy: float,
    ent_dem_delta_m: float,
    is_rt: bool,
    spec: dict[str, Any],
    detail_level: str,
) -> None:
    """Connect exterior carved doorway `(ax..bx)` to MLO portal wall AND to exterior terrain grade."""
    z0 = float(dw["z0"])
    dh = float(dw["height_m"])
    dw_w = float(dw["width_m"])
    dz1 = z0 + dh
    axis = dw["axis"]
    inner_val = float(dw["inner_wall_coord"])

    # Determine inner MLO portal corners aligned orthogonally to portal axis
    mx_out, my_out = 0.5 * (ax + bx), 0.5 * (ay + by)
    if axis == "y":
        cx_in, cy_in = mx_out, inner_val
        ix0, iy0 = cx_in - dw_w * 0.5, cy_in
        ix1, iy1 = cx_in + dw_w * 0.5, cy_in
    else:
        cx_in, cy_in = inner_val, my_out
        ix0, iy0 = cx_in, cy_in - dw_w * 0.5
        ix1, iy1 = cx_in, cy_in + dw_w * 0.5

    # Match (a, b) ordering along (ix0, ix1) so vestibule sides never cross!
    if ((ax - bx) * (ix0 - ix1) + (ay - by) * (iy0 - iy1)) < 0:
        ix0, iy0, ix1, iy1 = ix1, iy1, ix0, iy0

    # Walkable vestibule tunnel (floor + ceiling soffit + left/right reveal walls)
    vis["atrm_int_tile"].add_quad((ax, ay, z0), (bx, by, z0), (ix1, iy1, z0), (ix0, iy0, z0))
    col["atrm_int_tile"].add_quad((ax, ay, z0), (bx, by, z0), (ix1, iy1, z0), (ix0, iy0, z0))
    vis["atrm_int_ceiling"].add_quad((ix0, iy0, dz1), (ix1, iy1, dz1), (bx, by, dz1), (ax, ay, dz1))
    col["atrm_int_ceiling"].add_quad((ix0, iy0, dz1), (ix1, iy1, dz1), (bx, by, dz1), (ax, ay, dz1))
    vis["atrm_door_vestibule"].add_quad((ax, ay, z0), (ix0, iy0, z0), (ix0, iy0, dz1), (ax, ay, dz1))
    col["atrm_door_vestibule"].add_quad((ax, ay, z0), (ix0, iy0, z0), (ix0, iy0, dz1), (ax, ay, dz1))
    vis["atrm_door_vestibule"].add_quad((ix1, iy1, z0), (bx, by, z0), (bx, by, dz1), (ix1, iy1, dz1))
    col["atrm_door_vestibule"].add_quad((ix1, iy1, z0), (bx, by, z0), (bx, by, dz1), (ix1, iy1, dz1))

    # Flat walkable exterior threshold apron (extends 2.2m outward at door Z so horizontal walk-in is clear!)
    apron_d = 2.20
    px0, py0 = ax - ux * 0.65, ay - uy * 0.65
    px1, py1 = bx + ux * 0.65, by + uy * 0.65
    qx0, qy0 = px0 + nx * apron_d, py0 + ny * apron_d
    qx1, qy1 = px1 + nx * apron_d, py1 + ny * apron_d
    vis["atrm_concrete"].add_quad((px0, py0, z0), (px1, py1, z0), (qx1, qy1, z0), (qx0, qy0, z0))
    col["atrm_concrete"].add_quad((px0, py0, z0), (px1, py1, z0), (qx1, qy1, z0), (qx0, qy0, z0))
    # Anchor exterior apron sides solidly into soil below (-1.6m below threshold)
    apron_bot = z0 - 1.60
    vis["atrm_concrete"].add_quad((qx0, qy0, apron_bot), (qx1, qy1, apron_bot), (qx1, qy1, z0), (qx0, qy0, z0))
    vis["atrm_concrete"].add_quad((px0, py0, apron_bot), (qx0, qy0, apron_bot), (qx0, qy0, z0), (px0, py0, z0))
    vis["atrm_concrete"].add_quad((qx1, qy1, apron_bot), (px1, py1, apron_bot), (px1, py1, z0), (qx1, qy1, z0))

    # Retaining cheek walls + approach ramp if street DEM differs from doorway z0 (e.g. RT B03 +1.18m, B05 +1.86m)
    local_grade_delta = ent_dem_delta_m - z0
    if abs(z0) < 0.5 and abs(local_grade_delta) > 0.25:
        ramp_len = max(2.2, abs(local_grade_delta) * 2.4)
        rx0, ry0 = qx0 + nx * ramp_len, qy0 + ny * ramp_len
        rx1, ry1 = qx1 + nx * ramp_len, qy1 + ny * ramp_len
        rz = z0 + local_grade_delta
        vis["atrm_concrete"].add_quad((qx0, qy0, z0), (qx1, qy1, z0), (rx1, ry1, rz), (rx0, ry0, rz))
        col["atrm_concrete"].add_quad((qx0, qy0, z0), (qx1, qy1, z0), (rx1, ry1, rz), (rx0, ry0, rz))
        # Left & right terraced cheek retaining walls embedded deep into slope
        cheek_h = max(0.45, rz + 0.35)
        cheek_bot = z0 - 2.20
        for sign, cx, cy, dx_c, dy_c in ((-1, qx0, qy0, rx0, ry0), (1, qx1, qy1, rx1, ry1)):
            kx, ky = ux * sign * 0.28, uy * sign * 0.28
            vis["atrm_concrete"].add_quad((cx, cy, cheek_bot), (dx_c, dy_c, cheek_bot), (dx_c, dy_c, cheek_h), (cx, cy, cheek_h))
            vis["atrm_concrete"].add_quad((dx_c + kx, dy_c + ky, cheek_bot), (cx + kx, cy + ky, cheek_bot), (cx + kx, cy + ky, cheek_h), (dx_c + kx, dy_c + ky, cheek_h))
            vis["atrm_concrete"].add_quad((cx, cy, cheek_h), (dx_c, dy_c, cheek_h), (dx_c + kx, dy_c + ky, cheek_h), (cx + kx, cy + ky, cheek_h))
            col["atrm_concrete"].add_quad((cx, cy, cheek_bot), (dx_c, dy_c, cheek_bot), (dx_c, dy_c, cheek_h), (cx, cy, cheek_h))

    if detail_level in ("LOD0", "LOD1"):
        # Cantilevered lobby marquee canopy (RT silver aluminum fascia or CL slim russet/white hood)
        can_d = float(spec.get("canopy_depth", 1.75)) if abs(z0) < 0.5 else 1.35
        can_mat = "atrm_coping_metal" if is_rt else "atrm_roof_cl"
        cx0, cy0 = ax - ux * 0.55, ay - uy * 0.55
        cx1, cy1 = bx + ux * 0.55, by + uy * 0.55
        ox0, oy0 = cx0 + nx * can_d, cy0 + ny * can_d
        ox1, oy1 = cx1 + nx * can_d, cy1 + ny * can_d
        cz0, cz1 = dz1 + 0.08, dz1 + 0.34
        vis[can_mat].add_quad((ox0, oy0, cz0), (ox1, oy1, cz0), (ox1, oy1, cz1), (ox0, oy0, cz1))
        vis[can_mat].add_quad((cx0, cy0, cz1), (cx1, cy1, cz1), (ox1, oy1, cz1), (ox0, oy0, cz1))
        vis[can_mat].add_quad((ox0, oy0, cz0), (ox1, oy1, cz0), (cx1, cy1, cz0), (cx0, cy0, cz0))
        vis["atrm_door_vestibule"].add_quad((ax, ay, z0), (bx, by, z0), (bx, by, z0 + 0.06), (ax, ay, z0 + 0.06))


def _emit_brick_wall_panel(
    vis: dict[str, ArchMeshBucket],
    p0: tuple[float, float],
    p1: tuple[float, float],
    z0: float,
    z1: float,
    is_rt: bool,
    nx: float,
    ny: float,
    is_end_face: bool,
) -> None:
    """Emit masonry facade panel with RT two-tone zoning (base/buff/brown returns) or CL uniform brown."""
    x0, y0 = p0
    x1, y1 = p1
    if z1 <= z0 + 0.03:
        return
    if not is_rt:
        vis["atrm_cl_brick_brown"].add_quad((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1))
        return

    # Richmond Terrace Houses verified two-tone masonry zoning (`01.jpg`, `02.jpg`, `03.jpg`)
    base_top_z = 2.95
    if z0 < base_top_z:
        zb1 = min(z1, base_top_z)
        vis["atrm_rt_brick_base"].add_quad((x0, y0, z0), (x1, y1, z0), (x1, y1, zb1), (x0, y0, zb1))
    if z1 > base_top_z:
        zu0 = max(z0, base_top_z)
        if is_end_face:
            vis["atrm_rt_brick_brown"].add_quad((x0, y0, zu0), (x1, y1, zu0), (x1, y1, z1), (x0, y0, z1))
        else:
            elen = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / max(elen, 1e-6), (y1 - y0) / max(elen, 1e-6)
            ret = min(1.85, elen * 0.16)
            if elen > 5.0 and ret >= 1.2:
                rx0, ry0 = x0 + ux * ret, y0 + uy * ret
                rx1, ry1 = x1 - ux * ret, y1 - uy * ret
                vis["atrm_rt_brick_brown"].add_quad((x0, y0, zu0), (rx0, ry0, zu0), (rx0, ry0, z1), (x0, y0, z1))
                vis["atrm_rt_brick_buff"].add_quad((rx0, ry0, zu0), (rx1, ry1, zu0), (rx1, ry1, z1), (rx0, ry0, z1))
                vis["atrm_rt_brick_brown"].add_quad((rx1, ry1, zu0), (x1, y1, zu0), (x1, y1, z1), (rx1, ry1, z1))
            else:
                vis["atrm_rt_brick_buff"].add_quad((x0, y0, zu0), (x1, y1, zu0), (x1, y1, z1), (x0, y0, z1))


def generate_richmond_exterior_geometry(
    nyc_bin: str,
    spec: dict[str, Any],
    frame: BuildingFrame,
    local_poly: Polygon,
    found_drop_m: float,
    ent_dem_delta_m: float = 0.0,
    mlo_plan: dict[str, Any] | None = None,
    detail_level: str = "LOD0",
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Generate exterior visual (`LOD0`/`LOD1`/`LOD2`) and simplified exterior collision buckets."""
    vis = _make_buckets()
    col = _make_buckets()

    style = spec["style_family"]
    is_rt = style.startswith("rt_")
    datum = float(spec["floor_datum_z_m"])
    main_h = round(float(spec["roof_z_m"]) - datum, 3)
    parapet_h = 0.92 if is_rt else 0.78

    lod2_rec = load_lod2_building(nyc_bin)
    tiers, _ = _partition_tiers(nyc_bin, spec, local_poly, lod2_rec)

    # Full perimeter exterior ring (used to match exterior doorways cleanly!)
    ext_ring = list(local_poly.exterior.coords)
    if not local_poly.exterior.is_ccw:
        ext_ring = list(reversed(ext_ring))
    ext_ring_pts = ext_ring[:-1]
    ext_doorways = list(mlo_plan.get("exterior_doorways", [])) if mlo_plan else []
    door_map = _match_doorways_to_edges(ext_ring_pts, ext_doorways)

    def _find_edge_doors(x0: float, y0: float, x1: float, y1: float) -> list[dict[str, Any]]:
        """Check if sub-tier edge `(x0,y0)->(x1,y1)` lies along an exterior edge with doorways."""
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 1.5:
            return []
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        hits = []
        for idx, dws in door_map.items():
            ex0, ey0 = ext_ring_pts[idx]
            ex1, ey1 = ext_ring_pts[(idx + 1) % len(ext_ring_pts)]
            e_len = math.hypot(ex1 - ex0, ey1 - ey0)
            eux, euy = (ex1 - ex0) / e_len, (ey1 - ey0) / e_len
            if ux * eux + uy * euy < 0.96:
                continue
            for dw in dws:
                dx, dy = float(dw["outer_center_x"]), float(dw["outer_center_y"])
                perp = abs((dx - x0) * (-uy) + (dy - y0) * ux)
                t_sub = (dx - x0) * ux + (dy - y0) * uy
                if perp < 0.35 and 0.4 <= t_sub <= elen - 0.4:
                    hits.append({**dw, "_t_sub": t_sub})
        return sorted(hits, key=lambda d: d["_t_sub"])

    # Determine dominant long axis of building for RT two-tone end wall identification
    # (Broad facades ~ +Y/-Y normal; short end walls ~ +X/-X normal)
    for tier in tiers:
        tpoly: Polygon = tier["poly"]
        th = float(tier["height_m"])
        tfloors = int(tier["floors"])
        tf2f = th / max(1, tfloors)
        tkind = tier["kind"]
        top_z = th + parapet_h

        tring = list(tpoly.exterior.coords)
        if not tpoly.exterior.is_ccw:
            tring = list(reversed(tring))
        tpts = tring[:-1]
        nt = len(tpts)

        for i in range(nt):
            x0, y0 = tpts[i]
            x1, y1 = tpts[(i + 1) % nt]
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < 0.08:
                continue
            ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
            nx, ny = uy, -ux

            # Check whether this edge faces exterior world or borders an adjacent lower tier inside `local_poly`
            inside_other = local_poly.buffer(0.05).contains_properly(
                LineString([(0.5 * (x0 + x1) + nx * 0.35, 0.5 * (y0 + y1) + ny * 0.35), (0.5 * (x0 + x1) + nx * 0.55, 0.5 * (y0 + y1) + ny * 0.55)])
            )
            wall_z_bot = -found_drop_m
            if inside_other:
                # Step-up seam wall above lower wing! Skip if this IS the lower wing side (`th <= 5.5`)
                if th <= 5.5:
                    continue
                wall_z_bot = 2.95

            is_end_face = abs(nx) > 0.72 and elen < 22.0
            edge_doors = _find_edge_doors(x0, y0, x1, y1) if wall_z_bot < 0.0 else []

            if edge_doors:
                # Carve all doorways cleanly along this edge (`_t_sub` sorted!)
                cursor = 0.0
                for dw in edge_doors:
                    dw_w = float(dw["width_m"])
                    dz0 = float(dw["z0"])
                    dz1 = dz0 + float(dw["height_m"])
                    t_c = max(cursor + dw_w * 0.5 + 0.25, min(elen - dw_w * 0.5 - 0.25, float(dw["_t_sub"])))
                    ta, tb = t_c - dw_w * 0.5, t_c + dw_w * 0.5
                    ax, ay = x0 + ux * ta, y0 + uy * ta
                    bx, by = x0 + ux * tb, y0 + uy * tb
                    cx0, cy0 = x0 + ux * cursor, y0 + uy * cursor

                    # Segment left of doorway
                    if ta > cursor + 0.04:
                        vis["atrm_concrete"].add_quad((cx0, cy0, wall_z_bot), (ax, ay, wall_z_bot), (ax, ay, wall_z_bot + 0.55), (cx0, cy0, wall_z_bot + 0.55))
                        _emit_brick_wall_panel(vis, (cx0, cy0), (ax, ay), wall_z_bot + 0.55, top_z, is_rt, nx, ny, is_end_face)
                        col["atrm_concrete"].add_quad((cx0, cy0, wall_z_bot), (ax, ay, wall_z_bot), (ax, ay, top_z), (cx0, cy0, top_z))

                    # Sub-sill below doorway (`wall_z_bot` .. `dz0`) & lintel above doorway (`dz1` .. `top_z`)
                    if dz0 > wall_z_bot + 0.04:
                        vis["atrm_rt_brick_base" if is_rt else "atrm_cl_brick_brown"].add_quad((ax, ay, wall_z_bot), (bx, by, wall_z_bot), (bx, by, dz0), (ax, ay, dz0))
                        col["atrm_concrete"].add_quad((ax, ay, wall_z_bot), (bx, by, wall_z_bot), (bx, by, dz0), (ax, ay, dz0))
                    _emit_brick_wall_panel(vis, (ax, ay), (bx, by), dz1, top_z, is_rt, nx, ny, is_end_face)
                    col["atrm_concrete"].add_quad((ax, ay, dz1), (bx, by, dz1), (bx, by, top_z), (ax, ay, top_z))

                    _emit_vestibule_and_apron(
                        vis, col, dw, ax, ay, bx, by, nx, ny, ux, uy, ent_dem_delta_m, is_rt, spec, detail_level
                    )
                    cursor = tb

                if elen > cursor + 0.04:
                    cx0, cy0 = x0 + ux * cursor, y0 + uy * cursor
                    vis["atrm_concrete"].add_quad((cx0, cy0, wall_z_bot), (x1, y1, wall_z_bot), (x1, y1, wall_z_bot + 0.55), (cx0, cy0, wall_z_bot + 0.55))
                    _emit_brick_wall_panel(vis, (cx0, cy0), (x1, y1), wall_z_bot + 0.55, top_z, is_rt, nx, ny, is_end_face)
                    col["atrm_concrete"].add_quad((cx0, cy0, wall_z_bot), (x1, y1, wall_z_bot), (x1, y1, top_z), (cx0, cy0, top_z))
            else:
                # Solid masonry wall + concrete foundation strip below datum
                if wall_z_bot < 0.0:
                    foot_top = min(0.30, wall_z_bot + 0.85) if not is_rt else 0.25
                    vis["atrm_concrete"].add_quad((x0, y0, wall_z_bot), (x1, y1, wall_z_bot), (x1, y1, foot_top), (x0, y0, foot_top))
                    _emit_brick_wall_panel(vis, (x0, y0), (x1, y1), foot_top, top_z, is_rt, nx, ny, is_end_face)
                else:
                    _emit_brick_wall_panel(vis, (x0, y0), (x1, y1), wall_z_bot, top_z, is_rt, nx, ny, is_end_face)
                col["atrm_concrete"].add_quad((x0, y0, wall_z_bot), (x1, y1, wall_z_bot), (x1, y1, top_z), (x0, y0, top_z))

            # Parapet coping / white fascia / safety railing / architectural details
            if detail_level in ("LOD0", "LOD1") and elen >= 2.0 and not inside_other:
                if is_rt:
                    # Crisp aluminum parapet coping (`atrm_coping_metal`, 0.24 m tall)
                    vis["atrm_coping_metal"].add_quad(
                        (x0 + nx * 0.06, y0 + ny * 0.06, top_z - 0.24),
                        (x1 + nx * 0.06, y1 + ny * 0.06, top_z - 0.24),
                        (x1 + nx * 0.06, y1 + ny * 0.06, top_z + 0.02),
                        (x0 + nx * 0.06, y0 + ny * 0.06, top_z + 0.02),
                    )
                    if detail_level == "LOD0" and tfloors >= 6:
                        # Iconic Richmond Terrace piped rooftop railing atop parapet!
                        vis["atrm_coping_metal"].add_quad(
                            (x0 + nx * 0.04, y0 + ny * 0.04, top_z + 0.34),
                            (x1 + nx * 0.04, y1 + ny * 0.04, top_z + 0.34),
                            (x1 + nx * 0.04, y1 + ny * 0.04, top_z + 0.40),
                            (x0 + nx * 0.04, y0 + ny * 0.04, top_z + 0.40),
                        )
                else:
                    if tkind == "senior_bridge":
                        # 125 Cassidy Senior Center bright white roof fascia (`02.jpg`)
                        vis["atrm_roof_cl"].add_quad(
                            (x0 + nx * 0.08, y0 + ny * 0.08, top_z - 0.55),
                            (x1 + nx * 0.08, y1 + ny * 0.08, top_z - 0.55),
                            (x1 + nx * 0.08, y1 + ny * 0.08, top_z + 0.05),
                            (x0 + nx * 0.08, y0 + ny * 0.08, top_z + 0.05),
                        )
                    else:
                        vis["atrm_concrete"].add_quad(
                            (x0 + nx * 0.06, y0 + ny * 0.06, top_z - 0.18),
                            (x1 + nx * 0.06, y1 + ny * 0.06, top_z - 0.18),
                            (x1 + nx * 0.06, y1 + ny * 0.06, top_z),
                            (x0 + nx * 0.06, y0 + ny * 0.06, top_z),
                        )

            # LOD0 Facade Fenestration, Screened Balconies & Fire Escapes
            if detail_level != "LOD0" or elen < 2.2:
                continue

            # Identify Cassidy-Lafayette serrated balcony notch faces (short recessed pockets 2.3..4.4m on 6F wings)
            is_cl_balcony_face = (not is_rt) and (tkind != "senior_bridge") and (2.2 <= elen <= 4.35) and (tfloors >= 6)
            if is_cl_balcony_face:
                # Screened multi-story loggia balcony + exposed concrete slab edges (`01.jpg`)
                pad = 0.25
                bx0, by0 = x0 + ux * pad + nx * 0.04, y0 + uy * pad + ny * 0.04
                bx1, by1 = x1 - ux * pad + nx * 0.04, y1 - uy * pad + ny * 0.04
                for fl in range(tfloors):
                    fz0 = fl * tf2f + 0.15
                    fz1 = min((fl + 1) * tf2f - 0.22, fz0 + 2.45)
                    _add_uv_panel(vis["atrm_cl_screen"], (bx0, by0, fz0), (bx1, by1, fz0), (bx1, by1, fz1), (bx0, by0, fz1))
                    # Concrete slab nose below balcony screen
                    vis["atrm_concrete"].add_quad(
                        (x0 + nx * 0.09, y0 + ny * 0.09, fl * tf2f),
                        (x1 + nx * 0.09, y1 + ny * 0.09, fl * tf2f),
                        (x1 + nx * 0.09, y1 + ny * 0.09, fl * tf2f + 0.22),
                        (x0 + nx * 0.09, y0 + ny * 0.09, fl * tf2f + 0.22),
                    )
                # Extended party-wall brick fin flanking the balcony (`+0.75 m` above parapet!)
                vis["atrm_cl_brick_brown"].add_box(
                    x0 - 0.14, x0 + 0.14, y0 - 0.14, y0 + 0.14,
                    th, top_z + 0.72, omit_faces={"bottom"},
                )
                continue

            # Regular window bays (`atrm_win_paired`, `atrm_win_single`, `atrm_win_base`)
            bay_spacing = 3.25 if (is_rt and not is_end_face) else 2.95
            nbays = max(1, int(elen // bay_spacing))
            win_hw = 0.92 if (is_rt and not is_end_face and elen >= 6.0 and tkind != "community") else (0.58 if is_rt else 0.64)
            win_mat = "atrm_win_paired" if (is_rt and not is_end_face and win_hw > 0.80) else "atrm_win_single"
            w_off = 0.045
            s_off = 0.09

            for b in range(nbays):
                t_mid = (b + 0.5) / nbays
                t_pos = t_mid * elen
                # Avoid corners & corner returns
                if t_pos < win_hw + 0.55 or (elen - t_pos) < win_hw + 0.55:
                    continue
                mx, my = x0 + ux * t_pos, y0 + uy * t_pos

                # Downhill basement windows on Richmond Terrace masonry plinth!
                if is_rt and wall_z_bot < -1.85 and not is_end_face:
                    bw0, bw1 = max(-found_drop_m + 0.65, -2.15), max(-found_drop_m + 1.45, -1.35)
                    if bw1 - bw0 >= 0.65:
                        wx0, wy0 = mx - ux * 0.55, my - uy * 0.55
                        wx1, wy1 = mx + ux * 0.55, my + uy * 0.55
                        _add_uv_panel(vis["atrm_win_base"], (wx0 + nx * w_off, wy0 + ny * w_off, bw0), (wx1 + nx * w_off, wy1 + ny * w_off, bw0), (wx1 + nx * w_off, wy1 + ny * w_off, bw1), (wx0 + nx * w_off, wy0 + ny * w_off, bw1))

                for fl in range(tfloors):
                    wz0 = fl * tf2f + 0.92
                    wz1 = min(wz0 + 1.54, (fl + 1) * tf2f - 0.35)
                    # Skip windows overlapped by exterior doors or inside upper step-up zone
                    if wz1 - wz0 < 0.75 or wz0 < wall_z_bot + 0.4:
                        continue
                    skip_door = False
                    for dw in edge_doors:
                        if abs(t_pos - float(dw["_t_sub"])) < float(dw["width_m"]) * 0.85 and wz0 < float(dw["z0"]) + float(dw["height_m"]) + 0.35:
                            skip_door = True
                            break
                    if skip_door:
                        continue

                    wx0, wy0 = mx - ux * win_hw, my - uy * win_hw
                    wx1, wy1 = mx + ux * win_hw, my + uy * win_hw
                    _add_uv_panel(
                        vis[win_mat],
                        (wx0 + nx * w_off, wy0 + ny * w_off, wz0),
                        (wx1 + nx * w_off, wy1 + ny * w_off, wz0),
                        (wx1 + nx * w_off, wy1 + ny * w_off, wz1),
                        (wx0 + nx * w_off, wy0 + ny * w_off, wz1),
                    )
                    # Concrete window sill (RT & CL both have limestone/concrete window sills; RT has NO floor belt courses!)
                    vis["atrm_concrete"].add_quad(
                        (wx0 + nx * s_off, wy0 + ny * s_off, wz0 - 0.09),
                        (wx1 + nx * s_off, wy1 + ny * s_off, wz0 - 0.09),
                        (wx1 + nx * s_off, wy1 + ny * s_off, wz0),
                        (wx0 + nx * s_off, wy0 + ny * s_off, wz0),
                    )

            # Exterior black steel fire escapes (`atrm_fire_escape`) on long CL wing facades (`01.jpg`)
            if (not is_rt) and tfloors >= 6 and 8.5 <= elen <= 22.0 and not inside_other:
                fe_t = elen * 0.34
                fx, fy = x0 + ux * fe_t, y0 + uy * fe_t
                fe_hw, fe_d = 1.15, 0.95
                for fl in range(1, tfloors):
                    fz = fl * tf2f + 0.12
                    fx0, fy0 = fx - ux * fe_hw + nx * 0.08, fy - uy * fe_hw + ny * 0.08
                    fx1, fy1 = fx + ux * fe_hw + nx * 0.08, fy + uy * fe_hw + ny * 0.08
                    ox0, oy0 = fx0 + nx * fe_d, fy0 + ny * fe_d
                    ox1, oy1 = fx1 + nx * fe_d, fy1 + ny * fe_d
                    # Front rail & platform bottom
                    _add_uv_panel(vis["atrm_fire_escape"], (ox0, oy0, fz), (ox1, oy1, fz), (ox1, oy1, fz + 0.98), (ox0, oy0, fz + 0.98))
                    vis["atrm_fire_escape"].add_quad((fx0, fy0, fz), (fx1, fy1, fz), (ox1, oy1, fz), (ox0, oy0, fz))

        # Roof deck triangulation for this tier (`tpoly`)
        roof_mat = "atrm_roof_rt" if is_rt else "atrm_roof_cl"
        for (ax, ay), (bx, by), (cx, cy) in _triangulate_polygon_2d(tpoly):
            vis[roof_mat].add_tri((ax, ay, th), (bx, by, th), (cx, cy, th))
            col[roof_mat].add_tri((ax, ay, th), (bx, by, th), (cx, cy, th))

    # Extrude EXACT LoD2 rooftop bulkheads / penthouses!
    if detail_level in ("LOD0", "LOD1") and lod2_rec:
        bulk_mat = "atrm_rt_brick_brown" if is_rt else "atrm_cl_brick_brown"
        roof_mat = "atrm_roof_rt" if is_rt else "atrm_roof_cl"
        for rs in lod2_rec.get("roof_surfaces", []):
            if len(rs) < 3:
                continue
            z_avg = sum(float(p[2]) for p in rs) / len(rs)
            z_top = round(z_avg - datum, 3)
            if z_top <= main_h + 1.25:
                continue
            lpts = [fivem_to_blender_local(*epsg32118_to_fivem(float(p[0]), float(p[1]), datum), frame)[:2] for p in rs]
            bp = Polygon(lpts).buffer(0)
            if isinstance(bp, MultiPolygon):
                bp = max(bp.geoms, key=lambda g: g.area)
            if bp.is_empty or bp.area < 4.0:
                continue
            z_base = main_h - 0.15
            bring = list(bp.exterior.coords)
            if not bp.exterior.is_ccw:
                bring = list(reversed(bring))
            bpts = bring[:-1]
            for j in range(len(bpts)):
                bx0, by0 = bpts[j]
                bx1, by1 = bpts[(j + 1) % len(bpts)]
                vis[bulk_mat].add_quad((bx0, by0, z_base), (bx1, by1, z_base), (bx1, by1, z_top), (bx0, by0, z_top))
                col[bulk_mat].add_quad((bx0, by0, z_base), (bx1, by1, z_base), (bx1, by1, z_top), (bx0, by0, z_top))
                if detail_level == "LOD0":
                    vis["atrm_coping_metal" if is_rt else "atrm_concrete"].add_quad((bx0, by0, z_top - 0.16), (bx1, by1, z_top - 0.16), (bx1, by1, z_top + 0.04), (bx0, by0, z_top + 0.04))
            for (ax, ay), (bx, by), (cx, cy) in _triangulate_polygon_2d(bp):
                vis[roof_mat].add_tri((ax, ay, z_top), (bx, by, z_top), (cx, cy, z_top))
                col[roof_mat].add_tri((ax, ay, z_top), (bx, by, z_top), (cx, cy, z_top))

    return vis, col


def generate_atrm_mlo_interior_geometry(
    mlo_plan: dict[str, Any],
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Generate walkable inward-facing rooms, multi-axis stairways, and built-in MLO fixtures."""
    vis = _make_buckets()
    col = _make_buckets()
    portals = mlo_plan["portals"]

    def _wall_with_cuts(bv: ArchMeshBucket, bc: ArchMeshBucket, p0, p1, z0: float, z1: float, room_idx: int) -> None:
        x0, y0 = p0
        x1, y1 = p1
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.05:
            return
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        cuts: list[tuple[float, float, float, float]] = []
        for pt in portals:
            if pt["room_from"] != room_idx and pt["room_to"] != room_idx:
                continue
            c0, c1, c2, _ = pt["corners"]
            pmx, pmy = 0.5 * (c0[0] + c1[0]), 0.5 * (c0[1] + c1[1])
            if abs((pmx - x0) * (-uy) + (pmy - y0) * ux) < 0.45:
                pz0, pz1 = float(c0[2]), float(c2[2])
                # Skip portals strictly above/below this wall slice
                if pz1 <= z0 + 0.1 or pz0 >= z1 - 0.1:
                    continue
                t0 = (c0[0] - x0) * ux + (c0[1] - y0) * uy
                t1 = (c1[0] - x0) * ux + (c1[1] - y0) * uy
                ta, tb = max(0.0, min(t0, t1)), min(elen, max(t0, t1))
                if tb - ta > 0.35:
                    cuts.append((ta, tb, pz0, pz1))
        if not cuts:
            bv.add_quad((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1))
            bc.add_quad((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1))
            return
        cuts.sort()
        cursor = 0.0
        for ta, tb, pz0, pz1 in cuts:
            if ta > cursor + 0.05:
                ax, ay, bx, by = x0 + ux * cursor, y0 + uy * cursor, x0 + ux * ta, y0 + uy * ta
                bv.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1))
                bc.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1))
            ax, ay, bx, by = x0 + ux * ta, y0 + uy * ta, x0 + ux * tb, y0 + uy * tb
            if pz0 > z0 + 0.05:
                bv.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, pz0), (ax, ay, pz0))
                bc.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, pz0), (ax, ay, pz0))
            if z1 > pz1 + 0.05:
                bv.add_quad((ax, ay, pz1), (bx, by, pz1), (bx, by, z1), (ax, ay, z1))
                bc.add_quad((ax, ay, pz1), (bx, by, pz1), (bx, by, z1), (ax, ay, z1))
            cursor = max(cursor, tb)
        if elen > cursor + 0.05:
            ax, ay = x0 + ux * cursor, y0 + uy * cursor
            bv.add_quad((ax, ay, z0), (x1, y1, z0), (x1, y1, z1), (ax, ay, z1))
            bc.add_quad((ax, ay, z0), (x1, y1, z0), (x1, y1, z1), (ax, ay, z1))

    for rm in mlo_plan["rooms"]:
        x0, x1, y0, y1 = rm["x_min"], rm["x_max"], rm["y_min"], rm["y_max"]
        z0, z1 = rm["z_min"], rm["z_max"]
        rid = int(rm["room_index"])
        fm, wm, cm = rm["floor_material"], rm["wall_material"], rm["ceiling_material"]
        vis[fm].add_quad((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))
        col[fm].add_quad((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))
        vis[cm].add_quad((x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1))
        col[cm].add_quad((x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1))
        for wp0, wp1 in (((x1, y0), (x0, y0)), ((x0, y0), (x0, y1)), ((x0, y1), (x1, y1)), ((x1, y1), (x1, y0))):
            _wall_with_cuts(vis[wm], col[wm], wp0, wp1, z0, z1, rid)

    # Support one or more stairs (`axis="y"` OR `axis="x"` for split-level 5113003!)
    for sr in mlo_plan.get("stair_ramps", []):
        axis = sr.get("axis", "y")
        sz0, sz1 = float(sr["z_start"]), float(sr["z_end"])
        if axis == "x":
            sx0, sx1 = float(sr["x_min"]), float(sr["x_max"])
            sy0, sy1 = float(sr["y_start"]), float(sr["y_end"])
            col["atrm_concrete"].add_quad((sx0, sy0, sz0), (sx0, sy1, sz0), (sx1, sy1, sz1), (sx1, sy0, sz1))
            n_steps = max(8, int(abs(sz1 - sz0) / 0.20))
            for s in range(n_steps):
                t0, t1 = s / n_steps, (s + 1) / n_steps
                xa, xb = sx0 + (sx1 - sx0) * t0, sx0 + (sx1 - sx0) * t1
                zb = sz0 + (sz1 - sz0) * t1
                vis["atrm_concrete"].add_box(min(xa, xb), max(xa, xb), sy0, sy1, min(sz0, zb), max(sz0, zb))
        else:
            sx0, sx1 = float(sr["x_min"]), float(sr["x_max"])
            sy0, sy1 = float(sr["y_start"]), float(sr["y_end"])
            col["atrm_concrete"].add_quad((sx0, sy0, sz0), (sx1, sy0, sz0), (sx1, sy1, sz1), (sx0, sy1, sz1))
            n_steps = max(8, int(abs(sz1 - sz0) / 0.19))
            for s in range(n_steps):
                t0, t1 = s / n_steps, (s + 1) / n_steps
                ya, yb = sy0 + (sy1 - sy0) * t0, sy0 + (sy1 - sy0) * t1
                zb = sz0 + (sz1 - sz0) * t1
                vis["atrm_concrete"].add_box(sx0, sx1, min(ya, yb), max(ya, yb), min(sz0, zb), max(sz0, zb))

    # Built-in MLO architectural fixtures (elevator doors, mailbox banks, counters, desks, beds, sofas)
    for fx in mlo_plan.get("fixtures", []):
        x0, x1, y0, y1, z0, z1 = fx["box"]
        mat = fx.get("mat", "atrm_int_furn")
        vis[mat].add_box(x0, x1, y0, y1, z0, z1, omit_faces={"bottom"})
        col[mat].add_box(x0, x1, y0, y1, z0, z1, omit_faces={"bottom"})

    return vis, col


def generate_ancillary_structure_geometry(
    nyc_bin: str,
    local_poly: Polygon,
    height_m: float,
    found_drop_m: float,
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Generate clean ancillary parcel structures (`5166134` octagonal pavilion, `5146062` garage)."""
    vis = _make_buckets()
    col = _make_buckets()
    ring = list(local_poly.exterior.coords)
    if not local_poly.exterior.is_ccw:
        ring = list(reversed(ring))
    pts = ring[:-1]
    is_pavilion = nyc_bin == "5166134"
    wall_mat = "atrm_cl_brick_brown" if is_pavilion else "atrm_rt_brick_brown"
    roof_mat = "atrm_roof_cl" if is_pavilion else "atrm_roof_rt"

    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.08:
            continue
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = uy, -ux
        vis["atrm_concrete"].add_quad((x0, y0, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, 0.30), (x0, y0, 0.30))
        vis[wall_mat].add_quad((x0, y0, 0.30), (x1, y1, 0.30), (x1, y1, height_m), (x0, y0, height_m))
        col["atrm_concrete"].add_quad((x0, y0, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, height_m), (x0, y0, height_m))
        if elen >= 2.0:
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            mat = "atrm_win_paired" if is_pavilion else "atrm_int_elev"
            _add_uv_panel(vis[mat], (mx - ux * 0.9 + nx * 0.05, my - uy * 0.9 + ny * 0.05, 0.5), (mx + ux * 0.9 + nx * 0.05, my + uy * 0.9 + ny * 0.05, 0.5), (mx + ux * 0.9 + nx * 0.05, my + uy * 0.9 + ny * 0.05, min(height_m - 0.4, 2.4)), (mx - ux * 0.9 + nx * 0.05, my - uy * 0.9 + ny * 0.05, min(height_m - 0.4, 2.4)))

    if is_pavilion:
        # Pitched octagonal hip roof up to height_m + 1.8m!
        cx, cy = local_poly.centroid.x, local_poly.centroid.y
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            vis[roof_mat].add_tri((x0, y0, height_m), (x1, y1, height_m), (cx, cy, height_m + 1.85))
            col[roof_mat].add_tri((x0, y0, height_m), (x1, y1, height_m), (cx, cy, height_m + 1.85))
    else:
        for (ax, ay), (bx, by), (cx, cy) in _triangulate_polygon_2d(local_poly):
            vis[roof_mat].add_tri((ax, ay, height_m), (bx, by, height_m), (cx, cy, height_m))
            col[roof_mat].add_tri((ax, ay, height_m), (bx, by, height_m), (cx, cy, height_m))
    return vis, col


def generate_rt_site_retaining_walls(
    origin_fm: tuple[float, float, float],
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket], dict[str, Any]]:
    """Build concrete terraced retaining walls from surveyed `tile_014_017/retaining_walls.json` near RT."""
    from atlas_foundation.building_db import geom_wgs84_to_epsg32118
    from atlas_foundation.coords import fivem_to_epsg32118

    vis = _make_buckets()
    col = _make_buckets()
    fp = EXISTING_RAW_GIS_DIR / "tile_014_017" / "retaining_walls.json"
    origin_e, origin_n, _ = fivem_to_epsg32118(*origin_fm)
    origin_z = origin_fm[2]
    count = 0
    total_len = 0.0
    if fp.exists():
        # Filter cleanly to the surveyed walls inside the Richmond Terrace development parcel
        for it in json.loads(fp.read_text(encoding="utf-8")):
            g = it.get("the_geom")
            if not g:
                continue
            mg = geom_wgs84_to_epsg32118(g)
            lines = [mg] if mg.geom_type == "LineString" else list(mg.geoms)
            # Parcel bbox in EPSG:32118 around Richmond Terrace Houses
            c0 = mg.centroid
            if not (292500 <= c0.x <= 292760 and 53000 <= c0.y <= 53420):
                continue
            count += 1
            for ln in lines:
                coords = list(ln.coords)
                for k in range(len(coords) - 1):
                    e0, n0 = coords[k][:2]
                    e1, n1 = coords[k + 1][:2]
                    seg = math.hypot(e1 - e0, n1 - n0)
                    if seg < 0.2:
                        continue
                    total_len += seg
                    z0 = (sample_dem_elevation_m(e0, n0) or origin_z) - origin_z
                    z1 = (sample_dem_elevation_m(e1, n1) or origin_z) - origin_z
                    fm0 = epsg32118_to_fivem(e0, n0, 0.0)
                    fm1 = epsg32118_to_fivem(e1, n1, 0.0)
                    x0, y0 = fm0[0] - origin_fm[0], fm0[1] - origin_fm[1]
                    x1, y1 = fm1[0] - origin_fm[0], fm1[1] - origin_fm[1]
                    ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
                    nx, ny = -uy * 0.22, ux * 0.22
                    # Masonry-faced concrete retaining wall embedded -1.4m below grade to +1.05m above!
                    zb0, zt0 = z0 - 1.40, z0 + 1.05
                    zb1, zt1 = z1 - 1.40, z1 + 1.05
                    a0, b0 = (x0 - nx, y0 - ny), (x1 - nx, y1 - ny)
                    a1, b1 = (x0 + nx, y0 + ny), (x1 + nx, y1 + ny)
                    vis["atrm_concrete"].add_quad((a0[0], a0[1], zb0), (b0[0], b0[1], zb1), (b0[0], b0[1], zt1), (a0[0], a0[1], zt0))
                    vis["atrm_concrete"].add_quad((b1[0], b1[1], zb1), (a1[0], a1[1], zb0), (a1[0], a1[1], zt0), (b1[0], b1[1], zt1))
                    vis["atrm_coping_metal"].add_quad((a0[0], a0[1], zt0), (b0[0], b0[1], zt1), (b1[0], b1[1], zt1), (a1[0], a1[1], zt0))
                    col["atrm_concrete"].add_quad((a0[0], a0[1], zb0), (b0[0], b0[1], zb1), (b0[0], b0[1], zt1), (a0[0], a0[1], zt0))
                    col["atrm_concrete"].add_quad((b1[0], b1[1], zb1), (a1[0], a1[1], zb0), (a1[0], a1[1], zt0), (b1[0], b1[1], zt1))
                    col["atrm_concrete"].add_quad((a0[0], a0[1], zt0), (b0[0], b0[1], zt1), (b1[0], b1[1], zt1), (a1[0], a1[1], zt0))

    return vis, col, {"wall_segments": count, "total_length_m": round(total_len, 2)}
