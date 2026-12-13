"""Multi-tier LoD2 exterior and wall-aligned MLO geometry builders for atlas-southbeach.

Reuses polygon triangulation and normal/tangent math from `atlas_foundation.asset_pipeline`,
while compiling site-specific `.ydr` and `.ybn` assets referencing each development's
shared `.ytd` palette (`SITE_MATERIAL_SPECS`).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from shapely.affinity import translate
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import unary_union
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
    VertexDataType,
)
from szio.types import Matrix, Vector

from atlas_foundation import EXISTING_RAW_GIS_DIR
from atlas_foundation.asset_pipeline import (
    STANDARD_VERTEX_ATTR_DTYPES,
    WORLD_COLLISION_FLAGS,
    WORLD_COLLISION_INCLUDE_FLAGS,
    ArchMeshBucket,
    _compute_normals_and_tangents,
    _triangulate_polygon_2d,
)
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual
from atlas_foundation.coords import BuildingFrame, epsg32118_to_fivem, fivem_to_blender_local
from scripts.atlas_southbeach.textures import SITE_MATERIAL_SPECS

_LOD2_TILE_CACHE: dict[str, dict[str, Any]] = {}


def _get_bucket(buckets: dict[str, ArchMeshBucket], mat: str, collidable: bool = True) -> ArchMeshBucket:
    key = f"{mat}__{'col' if collidable else 'vis'}"
    if key not in buckets:
        buckets[key] = ArchMeshBucket(material=mat, verts=[], uvs=[], faces=[], collidable=collidable)
    return buckets[key]


def _add_quad(
    b: ArchMeshBucket,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    p3: tuple[float, float, float],
    uv0: tuple[float, float] = (0.0, 0.0),
    uv1: tuple[float, float] = (1.0, 0.0),
    uv2: tuple[float, float] = (1.0, 1.0),
    uv3: tuple[float, float] = (0.0, 1.0),
) -> None:
    idx = len(b.verts)
    b.verts.extend([p0, p1, p2, p3])
    b.uvs.extend([uv0, uv1, uv2, uv3])
    b.faces.append((idx, idx + 1, idx + 2))
    b.faces.append((idx, idx + 2, idx + 3))


def _add_tri(
    b: ArchMeshBucket,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    uv0: tuple[float, float] = (0.0, 0.0),
    uv1: tuple[float, float] = (1.0, 0.0),
    uv2: tuple[float, float] = (0.5, 1.0),
) -> None:
    idx = len(b.verts)
    b.verts.extend([p0, p1, p2])
    b.uvs.extend([uv0, uv1, uv2])
    b.faces.append((idx, idx + 1, idx + 2))


def _add_box_oriented(
    buckets: dict[str, ArchMeshBucket],
    mat: str,
    ox: float,
    oy: float,
    ux: float,
    uy: float,
    nx: float,
    ny: float,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    z0: float,
    z1: float,
    collidable: bool = True,
    uv_scale: float = 0.25,
) -> None:
    """Add an oriented box in wall (u, n, z) coordinates with outward winding."""
    b = _get_bucket(buckets, mat, collidable=collidable)

    def _p(u: float, v: float, z: float) -> tuple[float, float, float]:
        return (ox + u * ux + v * nx, oy + u * uy + v * ny, z)

    du = max(abs(u1 - u0) * uv_scale, 0.1)
    dv = max(abs(v1 - v0) * uv_scale, 0.1)
    dz = max(abs(z1 - z0) * uv_scale, 0.1)
    p000, p100, p110, p010 = _p(u0, v0, z0), _p(u1, v0, z0), _p(u1, v1, z0), _p(u0, v1, z0)
    p001, p101, p111, p011 = _p(u0, v0, z1), _p(u1, v0, z1), _p(u1, v1, z1), _p(u0, v1, z1)
    _add_quad(b, p000, p100, p101, p001, (0, 0), (du, 0), (du, dz), (0, dz))
    _add_quad(b, p110, p010, p011, p111, (0, 0), (du, 0), (du, dz), (0, dz))
    _add_quad(b, p010, p000, p001, p011, (0, 0), (dv, 0), (dv, dz), (0, dz))
    _add_quad(b, p100, p110, p111, p101, (0, 0), (dv, 0), (dv, dz), (0, dz))
    _add_quad(b, p001, p101, p111, p011, (0, 0), (du, 0), (du, dv), (0, dv))
    _add_quad(b, p010, p110, p100, p000, (0, 0), (du, 0), (du, dv), (0, dv))


def _add_polygon_cap(
    buckets: dict[str, ArchMeshBucket],
    mat: str,
    poly: Polygon,
    z: float,
    face_up: bool = True,
    collidable: bool = True,
    uv_scale: float = 0.12,
) -> None:
    b = _get_bucket(buckets, mat, collidable=collidable)
    tris = _triangulate_polygon_2d(poly)
    if not tris:
        return
    for p0, p1, p2 in tris:
        q0 = (float(p0[0]), float(p0[1]), float(z))
        q1 = (float(p1[0]), float(p1[1]), float(z))
        q2 = (float(p2[0]), float(p2[1]), float(z))
        u0 = (q0[0] * uv_scale, q0[1] * uv_scale)
        u1 = (q1[0] * uv_scale, q1[1] * uv_scale)
        u2 = (q2[0] * uv_scale, q2[1] * uv_scale)
        if face_up:
            _add_tri(b, q0, q1, q2, u0, u1, u2)
        else:
            _add_tri(b, q0, q2, q1, u0, u2, u1)


def _largest_poly(geom: Any) -> Polygon:
    if isinstance(geom, Polygon):
        return geom if geom.is_valid else geom.buffer(0)
    if isinstance(geom, MultiPolygon):
        p = max(geom.geoms, key=lambda g: g.area)
        return p if p.is_valid else p.buffer(0)
    return Polygon()


def _extract_polys(geom: Any, min_area: float = 0.8) -> list[Polygon]:
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        g = geom if geom.is_valid else geom.buffer(0)
        return [g] if isinstance(g, Polygon) and g.area >= min_area else []
    if hasattr(geom, "geoms"):
        out: list[Polygon] = []
        for sub in geom.geoms:
            out.extend(_extract_polys(sub, min_area=min_area))
        return out
    return []


def extract_lod2_tiers_local(
    tile_id: str,
    nyc_bin: str,
    geom_m: Polygon,
    frame: BuildingFrame,
    gnd_z: float,
    fallback_height_m: float,
) -> dict[str, Any]:
    """Build aligned LoD2 roof tiers and rooftop bulkheads clipped strictly to OTI `local_poly`."""
    local_poly = Polygon(
        [fivem_to_blender_local(*epsg32118_to_fivem(e, n, gnd_z), frame)[:2] for e, n in geom_m.exterior.coords]
    ).buffer(0)
    if isinstance(local_poly, MultiPolygon):
        local_poly = max(local_poly.geoms, key=lambda g: g.area)

    if tile_id not in _LOD2_TILE_CACHE:
        p = EXISTING_RAW_GIS_DIR / f"nyc_3d_surveyed/tiles/{tile_id}.json"
        _LOD2_TILE_CACHE[tile_id] = json.loads(p.read_text(encoding="utf-8"))["buildings"] if p.exists() else {}

    b_lod = _LOD2_TILE_CACHE[tile_id].get(str(nyc_bin))
    if not b_lod or not b_lod.get("roof_surfaces"):
        return {
            "local_poly": local_poly,
            "tiers": [{"poly": local_poly, "rel_h": round(fallback_height_m, 3), "area": round(local_poly.area, 2), "is_low_wing": False}],
            "bulkheads": [],
            "lod2_source": "oti_single_tier_fallback",
        }

    raw_surfs: list[tuple[Polygon, float]] = []
    for rs in b_lod["roof_surfaces"]:
        if len(rs) < 3:
            continue
        sp = Polygon([(pt[0], pt[1]) for pt in rs]).buffer(0)
        if isinstance(sp, MultiPolygon):
            sp = max(sp.geoms, key=lambda g: g.area)
        if sp.area < 4.0:
            continue
        z_abs = sum(pt[2] for pt in rs) / len(rs)
        raw_surfs.append((sp, z_abs))

    maj_raw = [sp for sp, _ in raw_surfs if sp.area >= 55.0] or [sp for sp, _ in raw_surfs]
    u_raw = unary_union(maj_raw)
    dx = geom_m.centroid.x - u_raw.centroid.x
    dy = geom_m.centroid.y - u_raw.centroid.y

    clipped_surfs: list[tuple[Polygon, float]] = []
    for sp, z_abs in raw_surfs:
        sp_shift = translate(sp, xoff=dx, yoff=dy)
        lp = Polygon(
            [fivem_to_blender_local(*epsg32118_to_fivem(e, n, gnd_z), frame)[:2] for e, n in sp_shift.exterior.coords]
        ).buffer(0)
        inter = lp.intersection(local_poly)
        for sub in _extract_polys(inter, min_area=3.5):
            clipped_surfs.append((sub, z_abs))

    maj_raw_list = [(p, z) for p, z in clipped_surfs if p.area >= 50.0]
    if not maj_raw_list:
        maj_raw_list = [(local_poly, gnd_z + fallback_height_m)]

    # Cluster major roof tiers within 0.65m height bands
    maj_raw_list.sort(key=lambda x: x[1])
    clusters: list[list[tuple[Polygon, float]]] = []
    for poly, z_abs in maj_raw_list:
        if not clusters or abs(z_abs - clusters[-1][0][1]) > 0.65:
            clusters.append([(poly, z_abs)])
        else:
            clusters[-1].append((poly, z_abs))

    merged_tiers: list[dict[str, Any]] = []
    for cl in clusters:
        u_poly = unary_union([p for p, _ in cl]).buffer(0.01).buffer(-0.01)
        tot_a = sum(p.area for p, _ in cl)
        mean_z = sum(p.area * z for p, z in cl) / max(tot_a, 1e-3)
        rel_h = round(max(1.0, mean_z - gnd_z), 3)
        for sub in _extract_polys(u_poly, min_area=12.0):
            merged_tiers.append({"poly": sub, "z_abs": mean_z, "rel_h": rel_h})

    # Make tiers strictly non-overlapping by subtracting higher tiers from lower tiers, then fill remainder of local_poly
    merged_tiers.sort(key=lambda t: t["rel_h"], reverse=True)
    acc_higher: Any = Polygon()
    final_tiers: list[dict[str, Any]] = []
    for t in merged_tiers:
        # Grow lower tier slightly to absorb small LoD2-vs-OTI wall step offsets, then clip strictly inside local_poly and subtract higher tiers cleanly
        expanded = t["poly"].buffer(0.35) if not acc_higher.is_empty else t["poly"]
        clean = expanded.intersection(local_poly)
        if not acc_higher.is_empty:
            clean = clean.difference(acc_higher)
        polys = _extract_polys(clean, min_area=2.0)
        if polys:
            merged_t = unary_union(polys)
            final_tiers.append({"poly": merged_t, "rel_h": t["rel_h"], "z_abs": t["z_abs"]})
            acc_higher = unary_union([acc_higher, merged_t]) if not acc_higher.is_empty else merged_t

    # Assign any uncovered sliver/portion of local_poly so full footprint reaches terrain seamlessly with zero roof slits
    rem = local_poly.difference(acc_higher) if not acc_higher.is_empty else local_poly
    for r_poly in _extract_polys(rem, min_area=0.02):
        best_idx = max(
            range(len(final_tiers)),
            key=lambda idx: r_poly.buffer(0.45).intersection(final_tiers[idx]["poly"]).area,
        )
        combined = unary_union([final_tiers[best_idx]["poly"], r_poly]).buffer(0.01).buffer(-0.01)
        final_tiers[best_idx]["poly"] = combined

    tiers_out: list[dict[str, Any]] = []
    for t in final_tiers:
        for psub in _extract_polys(t["poly"], min_area=0.5):
            tiers_out.append({
                "poly": psub,
                "rel_h": t["rel_h"],
                "z_abs": t["z_abs"],
                "area": round(psub.area, 2),
                "is_low_wing": t["rel_h"] < 7.5,
            })
    tiers_out.sort(key=lambda t: t["rel_h"])

    # Collect genuine raised rooftop stair/elevator bulkheads (above parent tier by >= 0.90m)
    bulkheads: list[dict[str, Any]] = []
    for p, z_abs in clipped_surfs:
        if p.area >= 50.0:
            continue
        cent = p.representative_point()
        parent_z = None
        for t in tiers_out:
            if t["poly"].buffer(0.5).contains(cent):
                parent_z = t["z_abs"]
                break
        if parent_z is None:
            parent_z = max(t["z_abs"] for t in tiers_out)
        bh_rise = z_abs - parent_z
        if 0.90 <= bh_rise <= 8.50:
            z_base = round(max(1.0, parent_z - gnd_z), 3)
            z_top = round(z_base + bh_rise, 3)
            # Clean rectangle or polygon shrunk slightly inside parent edge
            b_clean = p.intersection(local_poly.buffer(-0.20))
            for bp in _extract_polys(b_clean, min_area=4.0):
                bulkheads.append({"poly": bp, "z_base": z_base, "z_top": z_top})

    return {
        "local_poly": local_poly,
        "tiers": tiers_out,
        "bulkheads": bulkheads,
        "lod2_source": "nyc_3d_surveyed_shifted_to_2026_oti",
    }


def _cut_wall_segments_around_openings(
    ax: float,
    ay: float,
    bx: float,
    by: float,
    base_z: float,
    top_z: float,
    openings: list[dict[str, Any]],
) -> tuple[list[tuple[float, float, float, float, float, float]], list[dict[str, Any]]]:
    """Split a vertical wall quad along horizontal t in [0,1] around doorway openings.

    Returns (wall_panels, matched_openings) where wall_panel = (p0x, p0y, p1x, p1y, zb, zt).
    """
    elen = math.hypot(bx - ax, by - ay)
    if elen < 1e-4:
        return ([], [])
    ex, ey = (bx - ax) / elen, (by - ay) / elen

    cuts: list[tuple[float, float, dict[str, Any]]] = []
    for op in openings:
        # Project opening endpoint a_xy, b_xy onto edge
        for px, py in (op["a_xy"], op["b_xy"]):
            pass
        ta = ((op["a_xy"][0] - ax) * ex + (op["a_xy"][1] - ay) * ey) / elen
        tb = ((op["b_xy"][0] - ax) * ex + (op["b_xy"][1] - ay) * ey) / elen
        t0, t1 = min(ta, tb), max(ta, tb)
        # Check perpendicular distance of midpoint from wall line
        mx = 0.5 * (op["a_xy"][0] + op["b_xy"][0])
        my = 0.5 * (op["a_xy"][1] + op["b_xy"][1])
        dist = abs((mx - ax) * (-ey) + (my - ay) * ex)
        # Check same facing direction
        op_dot = op["nx"] * ey + op["ny"] * (-ex)
        if dist < 0.45 and t1 > 0.01 and t0 < 0.99 and op_dot > 0.70:
            cuts.append((max(0.0, t0), min(1.0, t1), op))

    if not cuts:
        return ([(ax, ay, bx, by, base_z, top_z)], [])

    cuts.sort(key=lambda c: c[0])
    panels: list[tuple[float, float, float, float, float, float]] = []
    matched: list[dict[str, Any]] = []
    cur = 0.0
    for c0, c1, op in cuts:
        if c0 - cur > 0.02:
            panels.append((ax + ex * (elen * cur), ay + ey * (elen * cur), ax + ex * (elen * c0), ay + ey * (elen * c0), base_z, top_z))
        # Plinth below doorway threshold (-base..op["z0"] - 0.02) and lintel above (op["z1"]..top_z)
        x0, y0 = ax + ex * (elen * c0), ay + ey * (elen * c0)
        x1, y1 = ax + ex * (elen * c1), ay + ey * (elen * c1)
        if op["z0"] - 0.02 > base_z + 0.05:
            panels.append((x0, y0, x1, y1, base_z, op["z0"] - 0.02))
        if top_z > op["z1"] + 0.05:
            panels.append((x0, y0, x1, y1, op["z1"], top_z))
        matched.append(op)
        cur = max(cur, c1)
    if 1.0 - cur > 0.02:
        panels.append((ax + ex * (elen * cur), ay + ey * (elen * cur), bx, by, base_z, top_z))
    return (panels, matched)


def generate_site_exterior_geometry(
    site_key: str,
    local_poly: Polygon,
    tiers_info: dict[str, Any],
    mlo_plan: dict[str, Any],
    found_drop_m: float,
    terrain_door_local_z: float,
    floor_count: int,
    building_label: str,
    neighbor_clearance_m: float = 12.0,
    terrain_toe_local_z: float | None = None,
) -> dict[str, ArchMeshBucket]:
    """Generate complete site-accurate multi-tier exterior drawable & collision geometry."""
    buckets: dict[str, ArchMeshBucket] = {}
    door = mlo_plan["exterior_doorway_local"]
    d_open = {
        "a_xy": door["a_xy"],
        "b_xy": door["b_xy"],
        "nx": door["nx"],
        "ny": door["ny"],
        "z0": 0.0,
        "z1": float(door["height_m"]),
    }

    tiers = tiers_info["tiers"]
    bulkheads = tiers_info["bulkheads"]
    base_z = round(-max(1.60, found_drop_m), 3)
    f2f = float(mlo_plan["clearance_report"]["floor_to_floor_height_m"])

    # Determine tier polygons boundary set so we avoid internal seam clutter & belt courses inside abutting tiers
    for tidx, tier in enumerate(tiers):
        tpoly: Polygon = tier["poly"]
        top_h = float(tier["rel_h"])
        ring = list(tpoly.exterior.coords)
        if not tpoly.exterior.is_ccw:
            ring = list(reversed(ring))

        # Adjacent higher tier union to skip exterior window details on shared internal split faces
        higher_union = unary_union([t["poly"] for t in tiers if t["rel_h"] > top_h + 0.3]) if len(tiers) > 1 else Polygon()

        for i in range(len(ring) - 1):
            ax, ay = ring[i]
            bx, by = ring[i + 1]
            elen = math.hypot(bx - ax, by - ay)
            if elen < 0.15:
                continue
            ex, ey = (bx - ax) / elen, (by - ay) / elen
            nx, ny = ey, -ex  # outward normal
            mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
            # Check if this wall stands flush against an adjacent higher tier
            adj_pt = Point(mx + nx * 0.25, my + ny * 0.25)
            is_internal_step = (not higher_union.is_empty) and higher_union.buffer(0.15).contains(adj_pt)
            # Skip base foundation underground along shared tier seams (start just below lower tier roof)
            seg_base = (top_h - 4.0) if is_internal_step else base_z

            panels, matched = _cut_wall_segments_around_openings(ax, ay, bx, by, seg_base, top_h, [d_open])
            b_brick = _get_bucket(buckets, "brick_main", collidable=True)
            for p0x, p0y, p1x, p1y, zb, zt in panels:
                w_len = math.hypot(p1x - p0x, p1y - p0y)
                h_seg = zt - zb
                u_rep = max(0.25, w_len * 0.28)
                v_rep = max(0.25, h_seg * 0.28)
                _add_quad(
                    b_brick,
                    (p0x, p0y, zb),
                    (p1x, p1y, zb),
                    (p1x, p1y, zt),
                    (p0x, p0y, zt),
                    (0.0, 0.0),
                    (u_rep, 0.0),
                    (u_rep, v_rep),
                    (0.0, v_rep),
                )

            if is_internal_step:
                continue

            # Architectural stone base course (-found..+0.28m below doorway, skipped over doorway width)
            if not matched and elen >= 0.8:
                b_conc_vis = _get_bucket(buckets, "concrete_trim", collidable=False)
                off = 0.025
                _add_quad(
                    b_conc_vis,
                    (ax + nx * off, ay + ny * off, base_z),
                    (bx + nx * off, by + ny * off, base_z),
                    (bx + nx * off, by + ny * off, min(0.32, top_h - 0.3)),
                    (ax + nx * off, ay + ny * off, min(0.32, top_h - 0.3)),
                    (0, 0), (elen * 0.4, 0), (elen * 0.4, 0.6), (0, 0.6),
                )

            # Top concrete belt course & parapet coping
            parapet_h = 0.45
            b_trim_col = _get_bucket(buckets, "concrete_trim", collidable=True)
            _add_box_oriented(
                buckets, "brick_main", mx, my, ex, ey, nx, ny,
                -elen * 0.5, elen * 0.5, -0.26, 0.02, top_h, top_h + parapet_h,
                collidable=True, uv_scale=0.35,
            )
            _add_box_oriented(
                buckets, "concrete_trim", mx, my, ex, ey, nx, ny,
                -elen * 0.5 - 0.02, elen * 0.5 + 0.02, -0.28, 0.05, top_h + parapet_h, top_h + parapet_h + 0.12,
                collidable=True, uv_scale=0.5,
            )

            # Berry Houses & 70 New Lane rooftop safety guardrails (02 Berry/01..02.jpg, 05 New Lane/01..03.jpg)
            if site_key in ("berry", "new_lane") and elen >= 2.2 and top_h > 10.0:
                _add_box_oriented(
                    buckets, "entry_metal", mx, my, ex, ey, nx, ny,
                    -elen * 0.48, elen * 0.48, -0.15, -0.09, top_h + parapet_h + 0.55, top_h + parapet_h + 0.61,
                    collidable=False, uv_scale=0.5,
                )
                n_posts = max(2, int(elen // 3.5) + 1)
                for pu in np.linspace(-elen * 0.45, elen * 0.45, n_posts):
                    _add_box_oriented(
                        buckets, "entry_metal", mx, my, ex, ey, nx, ny,
                        float(pu) - 0.03, float(pu) + 0.03, -0.15, -0.09, top_h + parapet_h + 0.12, top_h + parapet_h + 0.61,
                        collidable=False, uv_scale=0.5,
                    )

            # Facade windows (non-colliding thin baked sash bays offset 0.035m outside wall, skipped in doorway span)
            if elen >= 2.6:
                b_win = _get_bucket(buckets, "window_glass", collidable=False)
                b_sill = _get_bucket(buckets, "concrete_trim", collidable=False)
                n_bays = max(1, int((elen - 0.9) // 3.15))
                if n_bays >= 1:
                    span = n_bays * 3.05
                    bay_w = 1.65 if elen >= 3.2 else max(1.10, elen * 0.50)
                    tier_floors = max(1, int(round(top_h / f2f)))
                    for fl in range(tier_floors):
                        fz0 = fl * f2f + 0.95
                        fz1 = fz0 + (1.65 if site_key != "new_lane" else 1.85)
                        if fz1 > top_h - 0.55:
                            continue
                        for bi in range(n_bays):
                            u_c = -0.5 * span + (bi + 0.5) * (span / n_bays)
                            if fl == 0 and matched:
                                # Skip windows overlapping doorway + 0.85m clearance
                                wx_c, wy_c = mx + u_c * ex, my + u_c * ey
                                if math.hypot(wx_c - door["center_x"], wy_c - door["center_y"]) < 2.35:
                                    continue
                            u0, u1 = u_c - bay_w * 0.5, u_c + bay_w * 0.5
                            woff = 0.035
                            p00 = (mx + u0 * ex + nx * woff, my + u0 * ey + ny * woff, fz0)
                            p10 = (mx + u1 * ex + nx * woff, my + u1 * ey + ny * woff, fz0)
                            p11 = (mx + u1 * ex + nx * woff, my + u1 * ey + ny * woff, fz1)
                            p01 = (mx + u0 * ex + nx * woff, my + u0 * ey + ny * woff, fz1)
                            _add_quad(b_win, p00, p10, p11, p01, (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
                            # Precast concrete window sill underneath
                            soff = 0.055
                            _add_quad(
                                b_sill,
                                (mx + (u0 - 0.06) * ex + nx * soff, my + (u0 - 0.06) * ey + ny * soff, fz0 - 0.11),
                                (mx + (u1 + 0.06) * ex + nx * soff, my + (u1 + 0.06) * ey + ny * soff, fz0 - 0.11),
                                (mx + (u1 + 0.06) * ex + nx * soff, my + (u1 + 0.06) * ey + ny * soff, fz0),
                                (mx + (u0 - 0.06) * ex + nx * soff, my + (u0 - 0.06) * ey + ny * soff, fz0),
                                (0, 0), (1, 0), (1, 0.2), (0, 0.2),
                            )

        # Tier flat membrane roof slab
        _add_polygon_cap(buckets, "roof_membrane", tpoly, top_h, face_up=True, collidable=True, uv_scale=0.10)

    # Rooftop stair & elevator bulkheads
    for bh in bulkheads:
        bpoly: Polygon = bh["poly"]
        zb, zt = bh["z_base"], bh["z_top"]
        ring = list(bpoly.exterior.coords)
        if not bpoly.exterior.is_ccw:
            ring = list(reversed(ring))
        b_br = _get_bucket(buckets, "brick_main", collidable=True)
        for i in range(len(ring) - 1):
            p0x, p0y = ring[i]
            p1x, p1y = ring[i + 1]
            blen = math.hypot(p1x - p0x, p1y - p0y)
            if blen < 0.1:
                continue
            _add_quad(b_br, (p0x, p0y, zb), (p1x, p1y, zb), (p1x, p1y, zt), (p0x, p0y, zt), (0, 0), (blen * 0.3, 0), (blen * 0.3, (zt - zb) * 0.3), (0, (zt - zb) * 0.3))
        _add_polygon_cap(buckets, "roof_membrane", bpoly, zt, face_up=True, collidable=True, uv_scale=0.2)

    # Doorway Jamb Reveals (connecting wall surface v=0 inward to MLO lobby v=v_lobby_face)
    dcx, dcy = door["center_x"], door["center_y"]
    ux, uy = door["ux"], door["uy"]
    nx, ny = door["nx"], door["ny"]
    ix, iy = door["ix"], door["iy"]
    dw, dh = float(door["width_m"]), float(door["height_m"])
    v_lob = float(door["v_lobby_face"])
    b_metal = _get_bucket(buckets, "entry_metal", collidable=True)
    # Left & right doorway reveal panels (face INTO the opening toward center u=0)
    lu, ru = -dw * 0.5, dw * 0.5
    p_l_out_b = (dcx + lu * ux, dcy + lu * uy, 0.0)
    p_l_in_b = (dcx + lu * ux + v_lob * ix, dcy + lu * uy + v_lob * iy, 0.0)
    p_l_in_t = (p_l_in_b[0], p_l_in_b[1], dh)
    p_l_out_t = (p_l_out_b[0], p_l_out_b[1], dh)
    _add_quad(b_metal, p_l_in_b, p_l_out_b, p_l_out_t, p_l_in_t, (0, 0), (0.5, 0), (0.5, 1.5), (0, 1.5))

    p_r_out_b = (dcx + ru * ux, dcy + ru * uy, 0.0)
    p_r_in_b = (dcx + ru * ux + v_lob * ix, dcy + ru * uy + v_lob * iy, 0.0)
    p_r_in_t = (p_r_in_b[0], p_r_in_b[1], dh)
    p_r_out_t = (p_r_out_b[0], p_r_out_b[1], dh)
    _add_quad(b_metal, p_r_out_b, p_r_in_b, p_r_in_t, p_r_out_t, (0, 0), (0.5, 0), (0.5, 1.5), (0, 1.5))
    # Header soffit under lintel + threshold sill plate connecting outside pad to lobby floor!
    _add_quad(b_metal, p_r_out_t, p_l_out_t, p_l_in_t, p_r_in_t, (0, 0), (1.0, 0), (1.0, 0.4), (0, 0.4))
    _add_quad(
        _get_bucket(buckets, "site_paving", collidable=True),
        (dcx + lu * ux, dcy + lu * uy, 0.0),
        (dcx + ru * ux, dcy + ru * uy, 0.0),
        (dcx + ru * ux + v_lob * ix, dcy + ru * uy + v_lob * iy, 0.0),
        (dcx + lu * ux + v_lob * ix, dcy + lu * uy + v_lob * iy, 0.0),
        (0, 0), (1, 0), (1, 0.3), (0, 0.3),
    )

    # Site-Specific Cantilevered Entrance Canopy & Signage (strictly above z=dh+0.12 so zero blockage!)
    canopy_z0 = dh + 0.14
    canopy_w_half = dw * 0.5 + 0.65
    if site_key == "south_beach":
        # Curved concrete cantilevered hood matching 07 South Beach/01.jpg
        can_d = 2.45
        _add_box_oriented(buckets, "canopy_trim", dcx, dcy, ux, uy, nx, ny, -canopy_w_half, canopy_w_half, 0.0, can_d, canopy_z0, canopy_z0 + 0.24, collidable=True)
        _add_box_oriented(buckets, "canopy_trim", dcx, dcy, ux, uy, nx, ny, -canopy_w_half + 0.2, canopy_w_half - 0.2, 0.0, can_d + 0.28, canopy_z0 + 0.04, canopy_z0 + 0.20, collidable=True)
        _add_box_oriented(buckets, "entry_metal", dcx, dcy, ux, uy, nx, ny, -canopy_w_half + 0.15, -canopy_w_half + 0.23, 0.0, can_d * 0.85, canopy_z0 + 0.24, canopy_z0 + 1.15, collidable=False)
        _add_box_oriented(buckets, "entry_metal", dcx, dcy, ux, uy, nx, ny, canopy_w_half - 0.23, canopy_w_half - 0.15, 0.0, can_d * 0.85, canopy_z0 + 0.24, canopy_z0 + 1.15, collidable=False)
        # Framed entrance address plaque
        _add_box_oriented(buckets, "signage_panel", dcx, dcy, ux, uy, nx, ny, -1.10, 1.10, can_d + 0.24, can_d + 0.31, canopy_z0 + 0.02, canopy_z0 + 0.50, collidable=False)
    elif site_key == "berry":
        # Flat concrete canopy + brick cheek pilasters & red Berry Houses sign
        can_d = 2.25
        _add_box_oriented(buckets, "canopy_trim", dcx, dcy, ux, uy, nx, ny, -canopy_w_half, canopy_w_half, 0.0, can_d, canopy_z0, canopy_z0 + 0.28, collidable=True)
        _add_box_oriented(buckets, "signage_panel", dcx, dcy, ux, uy, nx, ny, -1.05, 1.05, can_d, can_d + 0.06, canopy_z0 + 0.02, canopy_z0 + 0.48, collidable=False)
    else:
        # 70 New Lane pitched gable vestibule canopy + "70 NEW LANE" pediment + colonnade piers outside doorway clear span
        can_d = min(3.20, max(2.40, neighbor_clearance_m * 0.4))
        _add_box_oriented(buckets, "canopy_trim", dcx, dcy, ux, uy, nx, ny, -canopy_w_half - 0.2, canopy_w_half + 0.2, 0.0, can_d, canopy_z0, canopy_z0 + 0.26, collidable=True)
        # Gable roof triangle prisms on left and right + fascia sign
        b_can = _get_bucket(buckets, "canopy_trim", collidable=True)
        pL = (dcx - (canopy_w_half + 0.2) * ux + can_d * nx, dcy - (canopy_w_half + 0.2) * uy + can_d * ny, canopy_z0 + 0.26)
        pR = (dcx + (canopy_w_half + 0.2) * ux + can_d * nx, dcy + (canopy_w_half + 0.2) * uy + can_d * ny, canopy_z0 + 0.26)
        pC = (dcx + can_d * nx, dcy + can_d * ny, canopy_z0 + 1.05)
        pLb = (dcx - (canopy_w_half + 0.2) * ux, dcy - (canopy_w_half + 0.2) * uy, canopy_z0 + 0.26)
        pRb = (dcx + (canopy_w_half + 0.2) * ux, dcy + (canopy_w_half + 0.2) * uy, canopy_z0 + 0.26)
        pCb = (dcx, dcy, canopy_z0 + 1.05)
        _add_tri(b_can, pL, pR, pC, (0, 0), (1, 0), (0.5, 0.6))
        _add_quad(b_can, pLb, pL, pC, pCb, (0, 0), (1, 0), (1, 1), (0, 1))
        _add_quad(b_can, pR, pRb, pCb, pC, (0, 0), (1, 0), (1, 1), (0, 1))
        # Bronze support piers strictly outside doorway width (walkable opening unobstructed!)
        _add_box_oriented(buckets, "canopy_trim", dcx, dcy, ux, uy, nx, ny, -canopy_w_half, -canopy_w_half + 0.28, can_d - 0.35, can_d - 0.05, terrain_door_local_z - 0.25, canopy_z0, collidable=True)
        _add_box_oriented(buckets, "canopy_trim", dcx, dcy, ux, uy, nx, ny, canopy_w_half - 0.28, canopy_w_half, can_d - 0.35, can_d - 0.05, terrain_door_local_z - 0.25, canopy_z0, collidable=True)
        _add_box_oriented(buckets, "signage_panel", dcx, dcy, ux, uy, nx, ny, -1.35, 1.35, can_d + 0.02, can_d + 0.08, canopy_z0 + 0.28, canopy_z0 + 0.78, collidable=False)

    # Walkable Exterior Concrete Plaza Landing + ADA Ramp/Steps Bridging to V3.2 Terrain!
    apron_d = 1.90
    apron_hw = dw * 0.5 + 0.55
    # Landing top sits at -0.015m so player walks flush into Z=0.0 doorway without stubbing toe
    _add_box_oriented(
        buckets, "site_paving", dcx, dcy, ux, uy, nx, ny,
        -apron_hw, apron_hw, -0.05, apron_d, min(-0.02, terrain_door_local_z - 0.35), -0.01,
        collidable=True, uv_scale=0.35,
    )
    toe_z = float(terrain_toe_local_z) if terrain_toe_local_z is not None else terrain_door_local_z
    dz = toe_z - (-0.01)
    run_len = min(max(3.0, abs(dz) / math.tan(math.radians(10.5))), max(3.0, neighbor_clearance_m - apron_d - 0.5))
    # Continuous smooth collision ramp extending from apron edge out to ramp toe (-0.04m into V3.2 ground!)
    end_z = round(toe_z - 0.04, 3)
    b_pave = _get_bucket(buckets, "site_paving", collidable=True)
    r_p0 = (dcx - apron_hw * ux + apron_d * nx, dcy - apron_hw * uy + apron_d * ny, -0.01)
    r_p1 = (dcx + apron_hw * ux + apron_d * nx, dcy + apron_hw * uy + apron_d * ny, -0.01)
    r_p2 = (dcx + apron_hw * ux + (apron_d + run_len) * nx, dcy + apron_hw * uy + (apron_d + run_len) * ny, end_z)
    r_p3 = (dcx - apron_hw * ux + (apron_d + run_len) * nx, dcy - apron_hw * uy + (apron_d + run_len) * ny, end_z)
    _add_quad(b_pave, r_p0, r_p3, r_p2, r_p1, (0, 0), (0, run_len * 0.4), (2, run_len * 0.4), (2, 0))
    # Solid side skirts & handrail curbs flanking ramp so edge stays watertight down to terrain
    for side in (-1, 1):
        su = side * apron_hw
        sx0, sy0 = dcx + su * ux + apron_d * nx, dcy + su * uy + apron_d * ny
        sx1, sy1 = dcx + su * ux + (apron_d + run_len) * nx, dcy + su * uy + (apron_d + run_len) * ny
        low_z = min(base_z, end_z - 0.45)
        if side == -1:
            _add_quad(b_pave, (sx0, sy0, low_z), (sx1, sy1, low_z), (sx1, sy1, end_z), (sx0, sy0, -0.01), (0, 0), (1, 0), (1, 1), (0, 1))
        else:
            _add_quad(b_pave, (sx1, sy1, low_z), (sx0, sy0, low_z), (sx0, sy0, -0.01), (sx1, sy1, end_z), (0, 0), (1, 0), (1, 1), (0, 1))
        # Subtle ADA handrail on left/right edges when drop > 0.28m
        if abs(dz) > 0.28 or site_key == "new_lane":
            b_rail = _get_bucket(buckets, "entry_metal", collidable=False)
            ru = side * (apron_hw - 0.08)
            _add_quad(
                b_rail,
                (dcx + ru * ux + apron_d * nx, dcy + ru * uy + apron_d * ny, 0.85),
                (dcx + ru * ux + (apron_d + run_len) * nx, dcy + ru * uy + (apron_d + run_len) * ny, end_z + 0.85),
                (dcx + ru * ux + (apron_d + run_len) * nx, dcy + ru * uy + (apron_d + run_len) * ny, end_z + 0.92),
                (dcx + ru * ux + apron_d * nx, dcy + ru * uy + apron_d * ny, 0.92),
                (0, 0), (1, 0), (1, 0.1), (0, 0.1),
            )

    # Low masonry planters flanking doorway landing (strictly outside clear approach width!)
    for side in (-1, 1):
        pu0 = side * (apron_hw + 0.12)
        pu1 = side * (apron_hw + 0.68)
        _add_box_oriented(
            buckets, "brick_main", dcx, dcy, ux, uy, nx, ny,
            min(pu0, pu1), max(pu0, pu1), 0.05, 1.35, min(-0.02, terrain_door_local_z - 0.35), 0.52,
            collidable=True,
        )

    # New Lane shore-adjacent retaining bluff terrace on eastern bay edge (+X ~ 60.4..64.0, y ~ +1..+23.5, v32 ~ 11.68m = local -2.14m), non-overlapping water.xml
    if site_key == "new_lane":
        bx_min, by_min, bx_max, by_max = local_poly.bounds
        wall_x0 = bx_max + 0.6
        wall_x1 = bx_max + 3.6
        if neighbor_clearance_m > 6.0:
            # Paved bluff terrace walk sitting cleanly flush with V3.2 terrain (-2.14m local / 11.68m NAVD88)
            _add_box_oriented(
                buckets, "site_paving", 0.5 * (wall_x0 + wall_x1), 12.2,
                0.0, 1.0, 1.0, 0.0,
                -11.0, 11.0, -1.5, 1.5,
                base_z - 1.5, -2.02, collidable=True, uv_scale=0.25,
            )
            # Engineered concrete coastal bluff retaining curb & pipe overlook balustrade
            _add_box_oriented(
                buckets, "concrete_trim", wall_x1 + 0.25, 12.2,
                0.0, 1.0, 1.0, 0.0,
                -11.0, 11.0, -0.25, 0.25,
                base_z - 2.2, -1.45, collidable=True, uv_scale=0.25,
            )
            _add_box_oriented(
                buckets, "entry_metal", wall_x1 + 0.25, 12.2,
                0.0, 1.0, 1.0, 0.0,
                -10.9, 10.9, -0.04, 0.04,
                -1.15, -1.08, collidable=False, uv_scale=0.5,
            )

    return buckets


def _wall_with_portals(
    buckets: dict[str, ArchMeshBucket],
    wall_mat: str,
    p0: tuple[float, float],
    p1: tuple[float, float],
    z0: float,
    z1: float,
    portals_in_room: list[dict[str, Any]],
) -> None:
    """Build inward-facing room wall quad(s) with openings punched cleanly at every intersecting portal."""
    ax, ay = p0
    bx, by = p1
    elen = math.hypot(bx - ax, by - ay)
    if elen < 0.05:
        return
    ex, ey = (bx - ax) / elen, (by - ay) / elen
    in_nx, in_ny = -ey, ex  # left/inward normal for CCW room polygon

    cuts: list[tuple[float, float, float, float]] = []
    for pt in portals_in_room:
        c0, c1, c2, _ = pt["corners"]
        px0, py0, pz0 = c0[0], c0[1], float(c0[2])
        px1, py1 = c1[0], c1[1]
        pz1 = float(c2[2])
        pmx, pmy = 0.5 * (px0 + px1), 0.5 * (py0 + py1)
        # Distance from room wall plane (allowing <= 0.45m for Portal 0 or interior partition half-thickness)
        dist = abs((pmx - ax) * in_nx + (pmy - ay) * in_ny)
        p_dir_dot = abs(((px1 - px0) * ex + (py1 - py0) * ey)) / max(math.hypot(px1 - px0, py1 - py0), 1e-4)
        if dist <= 0.50 and p_dir_dot > 0.70:
            t0 = ((px0 - ax) * ex + (py0 - ay) * ey) / elen
            t1 = ((px1 - ax) * ex + (py1 - ay) * ey) / elen
            ta, tb = max(0.0, min(t0, t1)), min(1.0, max(t0, t1))
            if tb - ta > 0.15:
                cuts.append((ta, tb, pz0, pz1))

    b = _get_bucket(buckets, wall_mat, collidable=True)
    if not cuts:
        _add_quad(b, (bx, by, z0), (ax, ay, z0), (ax, ay, z1), (bx, by, z1), (0, 0), (elen * 0.35, 0), (elen * 0.35, (z1 - z0) * 0.35), (0, (z1 - z0) * 0.35))
        return

    cuts.sort(key=lambda c: c[0])
    cur = 0.0
    for c0, c1, pz0, pz1 in cuts:
        if c0 - cur > 0.01:
            xa, ya = ax + ex * (elen * cur), ay + ey * (elen * cur)
            xb, yb = ax + ex * (elen * c0), ay + ey * (elen * c0)
            seg_w = math.hypot(xb - xa, yb - ya)
            _add_quad(b, (xb, yb, z0), (xa, ya, z0), (xa, ya, z1), (xb, yb, z1), (0, 0), (seg_w * 0.35, 0), (seg_w * 0.35, (z1 - z0) * 0.35), (0, (z1 - z0) * 0.35))
        xa, ya = ax + ex * (elen * c0), ay + ey * (elen * c0)
        xb, yb = ax + ex * (elen * c1), ay + ey * (elen * c1)
        seg_w = math.hypot(xb - xa, yb - ya)
        if z1 > pz1 + 0.04:
            _add_quad(b, (xb, yb, pz1), (xa, ya, pz1), (xa, ya, z1), (xb, yb, z1), (0, 0), (seg_w * 0.35, 0), (seg_w * 0.35, (z1 - pz1) * 0.35), (0, (z1 - pz1) * 0.35))
        cur = max(cur, c1)
    if 1.0 - cur > 0.01:
        xa, ya = ax + ex * (elen * cur), ay + ey * (elen * cur)
        seg_w = math.hypot(bx - xa, by - ya)
        _add_quad(b, (bx, by, z0), (xa, ya, z0), (xa, ya, z1), (bx, by, z1), (0, 0), (seg_w * 0.35, 0), (seg_w * 0.35, (z1 - z0) * 0.35), (0, (z1 - z0) * 0.35))


def generate_site_mlo_geometry(mlo_plan: dict[str, Any], is_senior_center: bool = False) -> dict[str, ArchMeshBucket]:
    """Generate interior MLO room shell, partition portal cutouts, stairs, and believable props-as-mesh."""
    buckets: dict[str, ArchMeshBucket] = {}
    rooms = mlo_plan["rooms"]
    portals = mlo_plan["portals"]

    for rm in rooms:
        r_idx = rm["room_index"]
        c0, c1, c2, c3 = rm["corners_xy"]
        z0, z1 = float(rm["z_min"]), float(rm["z_max"])
        rpoly = Polygon([c0, c1, c2, c3])

        # Floor slab (upper walk surface at z0 + solid bottom soffit at z0 - 0.14 so feet stay grounded)
        _add_polygon_cap(buckets, rm["floor_material"], rpoly, z0, face_up=True, collidable=True, uv_scale=0.35)
        _add_polygon_cap(buckets, "concrete_trim", rpoly, z0 - 0.14, face_up=False, collidable=True, uv_scale=0.25)
        # Ceiling plane
        _add_polygon_cap(buckets, rm["ceiling_material"], rpoly, z1, face_up=False, collidable=True, uv_scale=0.30)

        # Inward room walls along CCW boundary with automatic portal cutouts
        r_portals = [pt for pt in portals if pt["room_from"] == r_idx or pt["room_to"] == r_idx]
        ring = [c0, c1, c2, c3, c0]
        for wi in range(4):
            _wall_with_portals(buckets, rm["wall_material"], ring[wi], ring[wi + 1], z0, z1, r_portals)

        # Subtle room accent furnishings along non-portal rear walls (keeping >= 1.8m clearance!)
        if rm["name"] == "rm_lobby_entry":
            # Mailbox wall panel + recessed brass frame mounted flush along rear corner
            mx0 = (c2[0] + c3[0]) * 0.5
            my0 = (c2[1] + c3[1]) * 0.5
            ux_w = (c2[0] - c3[0]) / max(math.hypot(c2[0] - c3[0], c2[1] - c3[1]), 1e-4)
            uy_w = (c2[1] - c3[1]) / max(math.hypot(c2[0] - c3[0], c2[1] - c3[1]), 1e-4)
            nx_in, ny_in = uy_w, -ux_w  # into lobby from c3->c2 wall
            _add_box_oriented(
                buckets, "entry_metal", mx0, my0, ux_w, uy_w, nx_in, ny_in,
                -0.65, 0.65, 0.0, 0.18, 0.85, 1.75, collidable=True, uv_scale=0.5,
            )
        elif "senior" in rm["name"] or "community" in rm["name"] or "office" in rm["name"]:
            # Center table / counter safely sized <= 1.2x0.8m inside center of large room
            rx = sum(p[0] for p in rm["corners_xy"]) * 0.25
            ry = sum(p[1] for p in rm["corners_xy"]) * 0.25
            ux_w = (c1[0] - c0[0]) / max(math.hypot(c1[0] - c0[0], c1[1] - c0[1]), 1e-4)
            uy_w = (c1[1] - c0[1]) / max(math.hypot(c1[0] - c0[0], c1[1] - c0[1]), 1e-4)
            nx_in, ny_in = -uy_w, ux_w
            _add_box_oriented(
                buckets, "wood_floor", rx, ry, ux_w, uy_w, nx_in, ny_in,
                -0.75 if is_senior_center else -0.55, 0.75 if is_senior_center else 0.55,
                -0.38, 0.38, 0.68, 0.76, collidable=True, uv_scale=0.5,
            )
            _add_box_oriented(
                buckets, "entry_metal", rx, ry, ux_w, uy_w, nx_in, ny_in,
                -0.50, 0.50, -0.25, 0.25, 0.0, 0.68, collidable=True, uv_scale=0.5,
            )

    # Walkable smooth stairwell ramp + visual treads inside rm_stairwell_core
    st = mlo_plan["stair_ramp"]
    p00, p10, p11, p01 = st["p00"], st["p10"], st["p11"], st["p01"]
    zs, ze = float(st["z_start"]), float(st["z_end"])
    b_stair_col = _get_bucket(buckets, "concrete_trim", collidable=True)
    _add_quad(
        b_stair_col,
        (p00[0], p00[1], zs),
        (p01[0], p01[1], ze),
        (p11[0], p11[1], ze),
        (p10[0], p10[1], zs),
        (0, 0), (0, 2), (1, 2), (1, 0),
    )
    # Visual non-colliding concrete step risers
    b_stair_vis = _get_bucket(buckets, "concrete_trim", collidable=False)
    n_steps = 8
    for s in range(n_steps):
        t0, t1 = s / n_steps, (s + 1) / n_steps
        sz0, sz1 = zs + (ze - zs) * t0, zs + (ze - zs) * t1
        q00 = (p00[0] + (p01[0] - p00[0]) * t0, p00[1] + (p01[1] - p00[1]) * t0, sz1)
        q10 = (p10[0] + (p11[0] - p10[0]) * t0, p10[1] + (p11[1] - p10[1]) * t0, sz1)
        q11 = (p10[0] + (p11[0] - p10[0]) * t1, p10[1] + (p11[1] - p10[1]) * t1, sz1)
        q01 = (p00[0] + (p01[0] - p00[0]) * t1, p00[1] + (p01[1] - p00[1]) * t1, sz1)
        _add_quad(b_stair_vis, q00, q01, q11, q10, (0, 0), (0, 0.3), (1, 0.3), (1, 0))
        _add_quad(b_stair_vis, (q00[0], q00[1], sz0), (q10[0], q10[1], sz0), q10, q00, (0, 0), (1, 0), (1, 0.2), (0, 0.2))

    return buckets


def _make_site_shader(mat_name: str) -> ShaderInst:
    spec = SITE_MATERIAL_SPECS[mat_name]
    params = [
        ShaderParameter("DiffuseSampler", spec["diff"]),
        ShaderParameter("BumpSampler", spec["nrm"]),
        ShaderParameter("SpecSampler", spec["spec"]),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((0.75, 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((0.28, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((24.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec",
        preset_filename="normal_spec.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=params,
    )


def build_site_ydr(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    daylight_ao: tuple[int, int, int, int] = (232, 232, 232, 255),
) -> tuple[Path, tuple[float, float, float], tuple[float, float, float], int]:
    """Compile site mesh buckets into native GTA V `.ydr` + optional `.ydr.xml`."""
    # Group buckets cleanly by material name so shaders remain compact & deduplicated
    grouped: dict[str, tuple[list[Any], list[Any], list[Any]]] = {}
    for b in buckets.values():
        if not b.faces:
            continue
        if b.material not in grouped:
            grouped[b.material] = ([], [], [])
        gv, gf, gu = grouped[b.material]
        base = len(gv)
        gv.extend(b.verts)
        gu.extend(b.uvs)
        gf.extend([(base + f[0], base + f[1], base + f[2]) for f in b.faces])

    shaders: list[ShaderInst] = []
    geoms: list[Geometry] = []
    all_pts = []
    total_tris = 0

    for mat_name, (verts_l, faces_l, uvs_l) in grouped.items():
        verts = np.asarray(verts_l, dtype=np.float32)
        faces = np.asarray(faces_l, dtype=np.int32)
        uvs = np.asarray(uvs_l, dtype=np.float32)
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
        shaders.append(_make_site_shader(mat_name))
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


def build_site_ybn(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    world_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    heading_deg_ccw: float = 0.0,
    room_id: int = 0,
) -> tuple[Path, int]:
    """Compile collidable buckets into native GTA V `.ybn` (BoundComposite + BVH)."""
    rad = math.radians(heading_deg_ccw)
    c_r, s_r = math.cos(rad), math.sin(rad)
    ox, oy, oz = world_offset

    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[int, CollisionMaterial] = {}

    for b in buckets.values():
        if not b.collidable or not b.faces:
            continue
        ph_id = int(SITE_MATERIAL_SPECS[b.material]["ph"])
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
        raise RuntimeError(f"Collision builder for {name} received 0 triangles!")

    xs = [v.co[0] for v in b_verts]
    ys = [v.co[1] for v in b_verts]
    zs = [v.co[2] for v in b_verts]
    bb_min = Vector((min(xs), min(ys), min(zs)))
    bb_max = Vector((max(xs), max(ys), max(zs)))
    center = Vector((0.5 * (bb_min[0] + bb_max[0]), 0.5 * (bb_min[1] + bb_max[1]), 0.5 * (bb_min[2] + bb_max[2])))
    rad_val = math.dist(bb_min, bb_max) * 0.5
    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    first_mat = next(iter(mat_cache.values()))

    bvh = AssetBoundBvh(
        material=first_mat,
        centroid=center,
        radius_around_centroid=rad_val,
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
        radius_around_centroid=rad_val,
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
    import pymateria.gta5 as _pm_g5
    bnd = _pm_g5.Bound.import_rsc(str(ybn_out)).result
    if isinstance(bnd, _pm_g5.BoundComposite) and not bnd.generate_bvh:
        bnd.generate_bvh = True
        _pm_g5.Bound.export_rsc(bnd, str(ybn_out))
    return ybn_out, len(b_prims)


def export_glb_preview(buckets: dict[str, ArchMeshBucket], out_glb: Path) -> Path:
    """Export intermediate GLB preview for inspection."""
    import trimesh

    scene = trimesh.Scene()
    for b in buckets.values():
        if not b.faces:
            continue
        col = SITE_MATERIAL_SPECS[b.material]["color"]
        tm = trimesh.Trimesh(vertices=np.asarray(b.verts), faces=np.asarray(b.faces), process=False)
        tm.visual.vertex_colors = np.tile(np.array(col, dtype=np.uint8), (len(tm.vertices), 1))
        scene.add_geometry(tm, node_name=b.material)
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    out_glb.write_bytes(scene.export(file_type="glb"))
    return out_glb
