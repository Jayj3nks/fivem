"""Architectural Double-Cross Geometry, Exposed Lower-Level Plinth, Site Landings/Ramps/Retaining Walls & MLO Shell Builder for Todt Hill Houses."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import MultiPolygon, Point, Polygon, box

from atlas_foundation.asset_pipeline import ArchMeshBucket
from atlas_foundation.coords import BuildingFrame, blender_local_to_fivem, fivem_to_epsg32118, sample_dem_elevation_m
from scripts.todthill.textures import ATTH_MATERIALS


def new_atth_buckets() -> dict[str, ArchMeshBucket]:
    return {k: ArchMeshBucket(k, [], [], []) for k in ATTH_MATERIALS}


def _triangulate_polygon_2d(poly: Polygon) -> list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]]:
    if poly.is_empty:
        return []
    polys = list(poly.geoms) if isinstance(poly, MultiPolygon) else [poly]
    out = []
    for sub in polys:
        tris = constrained_delaunay_triangles(sub)
        geoms = list(tris.geoms) if hasattr(tris, "geoms") else [tris]
        for t in geoms:
            if t.is_empty or t.area < 1e-6 or not sub.contains(t.representative_point()):
                continue
            coords = list(t.exterior.coords)[:3]
            ax, ay = coords[0]
            bx, by = coords[1]
            cx, cy = coords[2]
            cross = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if cross < 0:
                out.append(((ax, ay), (cx, cy), (bx, by)))
            else:
                out.append(((ax, ay), (bx, by), (cx, cy)))
    return out


def _add_uv01_quad(bucket: ArchMeshBucket, p0, p1, p2, p3) -> None:
    base = len(bucket.verts)
    bucket.verts.extend([p0, p1, p2, p3])
    bucket.uvs.extend([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
    bucket.faces.append((base, base + 1, base + 2))
    bucket.faces.append((base, base + 2, base + 3))


def _dem_rel(lx: float, ly: float, frame: BuildingFrame, z_f1: float) -> float:
    fx, fy, _ = blender_local_to_fivem(lx, ly, 0.0, frame)
    ex, ey, _ = fivem_to_epsg32118(fx, fy, 0.0)
    z = sample_dem_elevation_m(ex, ey)
    return float(z - z_f1) if z is not None else 0.0


def _collect_carved_windows(
    x0: float, y0: float, x1: float, y1: float,
    ux: float, uy: float, nx: float, ny: float, elen: float,
    mlo_plan: dict[str, Any], frame: BuildingFrame, z_f1: float,
) -> list[tuple[float, float, float, float]]:
    """Find carved transparent ground-floor window spans (t_a, t_b, z_bot, z_top) aligned to MLO rooms."""
    # Check if edge faces outward near any room with window_edges
    mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    # Must be above ground at sill height
    g_mid = _dem_rel(mx + nx * 0.5, my + ny * 0.5, frame, z_f1)
    if g_mid > 0.55:
        return []

    win_spans: list[tuple[float, float, float, float]] = []
    # Sample bays matching upper floor bays
    nbays = max(1, int(elen // 3.4))
    if elen < 3.4:
        return []
    win_hw = 0.68
    for b in range(nbays):
        t_mid = (b + 0.5) / nbays
        t_center = t_mid * elen
        if t_center - win_hw < 0.45 or t_center + win_hw > elen - 0.45:
            continue
        bx, by = x0 + ux * t_center, y0 + uy * t_center
        # Probe inward 0.75m along -normal: is it inside a room with window_edges?
        in_x, in_y = bx - nx * 0.75, by - ny * 0.75
        matched_rm = None
        for rm in mlo_plan["rooms"]:
            if not rm.get("window_edges"):
                continue
            if rm["x_min"] - 0.1 <= in_x <= rm["x_max"] + 0.1 and rm["y_min"] - 0.1 <= in_y <= rm["y_max"] + 0.1:
                matched_rm = rm
                break
        if matched_rm is not None:
            wz0 = float(matched_rm["z_min"]) + 0.90
            wz1 = min(wz0 + 1.40, float(matched_rm["z_max"]) - 0.28)
            if wz1 - wz0 >= 0.85:
                win_spans.append((t_center - win_hw, t_center + win_hw, wz0, wz1))
    return win_spans


def _emit_wall_band_with_openings(
    vis_bucket: ArchMeshBucket,
    col_bucket: ArchMeshBucket,
    x0: float, y0: float, x1: float, y1: float,
    ux: float, uy: float, nx: float, ny: float, elen: float,
    z_bot: float, z_top: float,
    openings: list[tuple[float, float, float, float, str]],  # (ta, tb, oa, ob, kind)
    carve_collision: bool = True,
) -> None:
    """Emit a wall band [z_bot, z_top] carved around (ta, tb, oa, ob) openings."""
    valid = [(max(0.05, ta), min(elen - 0.05, tb), max(z_bot, oa), min(z_top, ob), k) for ta, tb, oa, ob, k in openings if tb > ta + 0.1 and ob > oa + 0.1 and ob > z_bot and oa < z_top]
    if not valid:
        vis_bucket.add_quad((x0, y0, z_bot), (x1, y1, z_bot), (x1, y1, z_top), (x0, y0, z_top))
        col_bucket.add_quad((x0, y0, z_bot), (x1, y1, z_bot), (x1, y1, z_top), (x0, y0, z_top))
        return

    valid.sort(key=lambda item: item[0])
    cursor = 0.0
    for ta, tb, oa, ob, kind in valid:
        if ta > cursor + 0.03:
            ax, ay = x0 + ux * cursor, y0 + uy * cursor
            bx, by = x0 + ux * ta, y0 + uy * ta
            vis_bucket.add_quad((ax, ay, z_bot), (bx, by, z_bot), (bx, by, z_top), (ax, ay, z_top))
            col_bucket.add_quad((ax, ay, z_bot), (bx, by, z_bot), (bx, by, z_top), (ax, ay, z_top))
        ax, ay = x0 + ux * ta, y0 + uy * ta
        bx, by = x0 + ux * tb, y0 + uy * tb
        # Below opening (sill wall)
        if oa > z_bot + 0.03:
            vis_bucket.add_quad((ax, ay, z_bot), (bx, by, z_bot), (bx, by, oa), (ax, ay, oa))
            col_bucket.add_quad((ax, ay, z_bot), (bx, by, z_bot), (bx, by, oa), (ax, ay, oa))
        # Above opening (lintel wall)
        if z_top > ob + 0.03:
            vis_bucket.add_quad((ax, ay, ob), (bx, by, ob), (bx, by, z_top), (ax, ay, z_top))
            col_bucket.add_quad((ax, ay, ob), (bx, by, ob), (bx, by, z_top), (ax, ay, z_top))
        # Keep collision solid across window panes (so players stay inside), carve strictly at doors!
        if kind == "window" or not carve_collision:
            col_bucket.add_quad((ax, ay, oa), (bx, by, oa), (bx, by, ob), (ax, ay, ob))
        cursor = max(cursor, tb)
    if elen > cursor + 0.03:
        ax, ay = x0 + ux * cursor, y0 + uy * cursor
        vis_bucket.add_quad((ax, ay, z_bot), (x1, y1, z_bot), (x1, y1, z_top), (ax, ay, z_top))
        col_bucket.add_quad((ax, ay, z_bot), (x1, y1, z_bot), (x1, y1, z_top), (ax, ay, z_top))


def _emit_door_surround_and_landing(
    vis: dict[str, ArchMeshBucket],
    col: dict[str, ArchMeshBucket],
    door: dict[str, Any],
    ext_y_face: float,
    z_base: float,
    found_drop_m: float,
    frame: BuildingFrame,
    z_f1: float,
    detail_level: str,
) -> dict[str, Any]:
    """Emit masonry vestibule jambs/lintel, NYCHA blue entry canopy, landing pad, stairs/ramp & retaining walls."""
    cx = float(door["center_x"])
    dw = float(door["width_m"])
    dh = float(door["height_m"])
    sgn = int(door.get("sign_y", -1))
    hw = dw * 0.5
    ax, bx = cx - hw, cx + hw
    y_ext = float(ext_y_face)
    y_int = float(door["portal_y"] if "portal_y" in door else door["y_face"])
    y_lo, y_hi = min(y_ext, y_int), max(y_ext, y_int)

    # 1. 0.42m masonry vestibule reveal bridging exterior face <-> interior lobby wall!
    # Left jamb (inward +X normal), Right jamb (inward -X normal), Lintel soffit (-Z normal), Threshold floor (+Z normal)
    vis["atth_brick_todthill"].add_quad((ax, y_lo, z_base), (ax, y_hi, z_base), (ax, y_hi, z_base + dh), (ax, y_lo, z_base + dh))
    vis["atth_brick_todthill"].add_quad((bx, y_hi, z_base), (bx, y_lo, z_base), (bx, y_lo, z_base + dh), (bx, y_hi, z_base + dh))
    vis["atth_concrete_trim"].add_quad((ax, y_lo, z_base + dh), (bx, y_lo, z_base + dh), (bx, y_hi, z_base + dh), (ax, y_hi, z_base + dh))
    vis["atth_concrete_trim"].add_quad((ax, y_lo, z_base), (bx, y_lo, z_base), (bx, y_hi, z_base), (ax, y_hi, z_base))
    col["atth_concrete_trim"].add_quad((ax, y_lo, z_base), (bx, y_lo, z_base), (bx, y_hi, z_base), (ax, y_hi, z_base))

    # 2. NYCHA blue painted steel entry canopy + vertical stairhall window stack directly above (LOD0 / LOD1)
    if detail_level in ("LOD0", "LOD1"):
        can_d = 1.55
        cx0, cx1 = ax - 0.35, bx + 0.35
        cy_wall = y_ext
        cy_out = y_ext + sgn * can_d
        cz0, cz1 = z_base + dh + 0.06, z_base + dh + 0.30
        vis["atth_entry_canopy"].add_box(cx0, cx1, min(cy_wall, cy_out), max(cy_wall, cy_out), cz0, cz1)
        # Side cheek frame mullions (blue metal door surround matching 02.jpg)
        vis["atth_entry_canopy"].add_box(ax - 0.12, ax, min(y_ext, y_ext + sgn * 0.18), max(y_ext, y_ext + sgn * 0.18), z_base, z_base + dh)
        vis["atth_entry_canopy"].add_box(bx, bx + 0.12, min(y_ext, y_ext + sgn * 0.18), max(y_ext, y_ext + sgn * 0.18), z_base, z_base + dh)

    # 3. Level concrete entry landing pad + terrain-fitting stairs/ADA ramp/retaining cheek walls
    land_w = dw + 1.40
    land_d = 2.20
    lx0, lx1 = cx - land_w * 0.5, cx + land_w * 0.5
    ly_wall = y_ext
    ly_edge = y_ext + sgn * land_d
    ly0, ly1 = min(ly_wall, ly_edge), max(ly_wall, ly_edge)

    # Solid concrete landing grounded deep (-found_drop_m) into hillside!
    vis["atth_concrete_trim"].add_box(lx0, lx1, ly0, ly1, -found_drop_m, z_base - 0.01)
    col["atth_concrete_trim"].add_box(lx0, lx1, ly0, ly1, -found_drop_m, z_base - 0.01)

    # Sample local DEM at outer edge of landing + full downhill/uphill transition toe
    g_edge = _dem_rel(cx, ly_edge + sgn * 0.5, frame, z_f1)
    g_path = _dem_rel(cx, ly_edge + sgn * 3.8, frame, z_f1)
    dz_drop = g_path - (z_base - 0.01)

    transition_type = "flush_apron"
    stair_slope_deg = 0.0
    toe_y_local = ly_edge + sgn * 2.20
    toe_z_rel = g_path
    if dz_drop < -0.22:
        # Courtyard ground is DOWNHILL: wide stair flight + retaining cheek curbs + handrails!
        transition_type = "downhill_steps_and_ramp"
        drop_init = abs(dz_drop) + 0.10
        run_len = max(2.2, min(4.2, drop_init / math.tan(math.radians(24.0))))
        sy_start = ly_edge
        sy_end = ly_edge + sgn * run_len
        # Re-sample DEM cleanly right at the true toe `sy_end` so bottom step meets hillside flush!
        g_toe = _dem_rel(cx, sy_end, frame, z_f1)
        z_top = z_base - 0.01
        z_bot = min(z_top - 0.25, g_toe - 0.06)
        drop_h = z_top - z_bot
        stair_slope_deg = round(math.degrees(math.atan2(drop_h, run_len)), 2)
        toe_y_local = sy_end
        toe_z_rel = z_bot

        # Smooth inclined collision ramp (zero snagging!)
        if sgn < 0:
            col["atth_concrete_trim"].add_quad((lx0, sy_end, z_bot), (lx1, sy_end, z_bot), (lx1, sy_start, z_top), (lx0, sy_start, z_top))
        else:
            col["atth_concrete_trim"].add_quad((lx0, sy_start, z_top), (lx1, sy_start, z_top), (lx1, sy_end, z_bot), (lx0, sy_end, z_bot))

        # Crisp visual concrete steps (6-12 steps) + solid side cheeks
        n_steps = max(3, min(14, int(round(drop_h / 0.17))))
        for s in range(n_steps):
            t0, t1 = s / n_steps, (s + 1) / n_steps
            ya = sy_start + (sy_end - sy_start) * t0
            yb = sy_start + (sy_end - sy_start) * t1
            zt = z_top + (z_bot - z_top) * t0
            vis["atth_concrete_trim"].add_box(lx0, lx1, min(ya, yb), max(ya, yb), z_bot - 0.40, zt)

        # Concrete cheek / retaining walls & black iron pipe handrails on both flanks
        if detail_level == "LOD0":
            for rx0, rx1 in ((lx0 - 0.18, lx0), (lx1, lx1 + 0.18)):
                vis["atth_concrete_trim"].add_box(rx0, rx1, min(sy_start, sy_end), max(sy_start, sy_end), z_bot - 0.40, z_top + 0.12)
                col["atth_concrete_trim"].add_box(rx0, rx1, min(sy_start, sy_end), max(sy_start, sy_end), z_bot - 0.40, z_top + 0.12)
                # Iron railing posts & top bar
                vis["atth_metal_dark"].add_box(rx0 + 0.05, rx1 - 0.05, min(sy_start, sy_start + sgn * 0.08), max(sy_start, sy_start + sgn * 0.08), z_top + 0.12, z_top + 0.96)
                vis["atth_metal_dark"].add_box(rx0 + 0.05, rx1 - 0.05, min(sy_end - sgn * 0.08, sy_end), max(sy_end - sgn * 0.08, sy_end), z_bot + 0.12, z_bot + 0.96)
    elif dz_drop > +0.22:
        # Courtyard ground is UPHILL: concrete entry well + uphill steps/ramp + retaining cheek walls!
        transition_type = "uphill_retaining_well_and_steps"
        rise_init = abs(dz_drop) + 0.06
        run_len = max(2.0, min(3.8, rise_init / math.tan(math.radians(22.0))))
        sy_start = ly_edge
        sy_end = ly_edge + sgn * run_len
        g_toe = _dem_rel(cx, sy_end, frame, z_f1)
        z_bot = z_base - 0.01
        z_top = max(z_bot + 0.22, g_toe + 0.04)
        rise_h = z_top - z_bot
        stair_slope_deg = round(math.degrees(math.atan2(rise_h, run_len)), 2)
        toe_y_local = sy_end
        toe_z_rel = z_top

        if sgn < 0:
            col["atth_concrete_trim"].add_quad((lx0, sy_end, z_top), (lx1, sy_end, z_top), (lx1, sy_start, z_bot), (lx0, sy_start, z_bot))
        else:
            col["atth_concrete_trim"].add_quad((lx0, sy_start, z_bot), (lx1, sy_start, z_bot), (lx1, sy_end, z_top), (lx0, sy_end, z_top))

        n_steps = max(3, min(12, int(round(rise_h / 0.17))))
        for s in range(n_steps):
            t0, t1 = s / n_steps, (s + 1) / n_steps
            ya = sy_start + (sy_end - sy_start) * t0
            yb = sy_start + (sy_end - sy_start) * t1
            zt = z_bot + (z_top - z_bot) * t1
            vis["atth_concrete_trim"].add_box(lx0, lx1, min(ya, yb), max(ya, yb), z_bot - 0.35, zt)

        # Retaining walls holding back uphill slope along landing flanks!
        for rx0, rx1 in ((lx0 - 0.24, lx0), (lx1, lx1 + 0.24)):
            vis["atth_concrete_trim"].add_box(rx0, rx1, min(ly_wall, sy_end), max(ly_wall, sy_end), z_bot - 0.50, z_top + 0.15)
            col["atth_concrete_trim"].add_box(rx0, rx1, min(ly_wall, sy_end), max(ly_wall, sy_end), z_bot - 0.50, z_top + 0.15)
    else:
        # Virtually level flush concrete apron bridging landing to courtyard path
        ap_start = ly_edge
        ap_end = ly_edge + sgn * 2.20
        g_toe = _dem_rel(cx, ap_end, frame, z_f1)
        z_a = z_base - 0.01
        z_b = g_toe - 0.04
        toe_y_local = ap_end
        toe_z_rel = z_b
        stair_slope_deg = round(math.degrees(math.atan2(abs(z_b - z_a), 2.20)), 2)
        if sgn < 0:
            vis["atth_concrete_trim"].add_quad((lx0, ap_end, z_b), (lx1, ap_end, z_b), (lx1, ap_start, z_a), (lx0, ap_start, z_a))
            col["atth_concrete_trim"].add_quad((lx0, ap_end, z_b), (lx1, ap_end, z_b), (lx1, ap_start, z_a), (lx0, ap_start, z_a))
        else:
            vis["atth_concrete_trim"].add_quad((lx0, ap_start, z_a), (lx1, ap_start, z_a), (lx1, ap_end, z_b), (lx0, ap_end, z_b))
            col["atth_concrete_trim"].add_quad((lx0, ap_start, z_a), (lx1, ap_start, z_a), (lx1, ap_end, z_b), (lx0, ap_end, z_b))

    return {
        "door_center_local": [round(cx, 3), round(y_ext, 3), round(z_base, 3)],
        "toe_local_xy": [round(cx, 3), round(toe_y_local, 3)],
        "toe_z_rel_m": round(toe_z_rel, 3),
        "landing_edge_dem_rel_m": round(g_edge, 3),
        "path_3_4m_dem_rel_m": round(g_path, 3),
        "transition_type": transition_type,
        "ramp_stair_slope_deg": stair_slope_deg,
    }


def generate_todthill_building_geometry(
    spec: dict[str, Any],
    rec: dict[str, Any],
    local_poly: Polygon,
    frame: BuildingFrame,
    mlo_plan: dict[str, Any],
    detail_level: str = "LOD0",
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket], dict[str, Any]]:
    """Build exterior visual + exterior collision geometry for a Todt Hill Houses building."""
    vis = new_atth_buckets()
    col = new_atth_buckets()

    z_f1 = float(spec["level1_floor_z_m"])
    super_h = float(rec["measured_elevations"]["superstructure_height_m"])
    found_drop_m = float(rec["measured_elevations"]["foundation_drop_below_f1_m"])
    floors = 6
    f2f = super_h / floors
    parapet_h = 0.72
    plinth_top_z = 0.18

    has_annex = bool(spec.get("has_senior_annex", False))
    annex_box = box(-9.28, -11.00, +9.45, -1.80) if has_annex else None
    upper_poly = local_poly.difference(annex_box) if annex_box is not None else local_poly
    if isinstance(upper_poly, MultiPolygon):
        upper_poly = max(upper_poly.geoms, key=lambda p: p.area)

    ring = list(local_poly.exterior.coords)
    if not local_poly.exterior.is_ccw:
        ring = list(reversed(ring))
    ring_pts = ring[:-1]
    n_pts = len(ring_pts)

    # Identify exterior edges hosting the 2 (or 3 on B7) doorways
    doors = [mlo_plan["exterior_doorway_local"], mlo_plan["secondary_doorway_local"]]
    if mlo_plan.get("annex_doorway_local"):
        doors.append(mlo_plan["annex_doorway_local"])

    edge_doors: dict[int, list[dict[str, Any]]] = {}
    for d in doors:
        dcx = float(d["center_x"])
        dy_ext = float(d.get("ext_y_face", d["y_face"]))
        best_i, best_d = -1, 1e9
        for i in range(n_pts):
            x0, y0 = ring_pts[i]
            x1, y1 = ring_pts[(i + 1) % n_pts]
            elen = math.hypot(x1 - x0, y1 - y0)
            if elen < float(d["width_m"]) + 0.5:
                continue
            # Distance from (dcx, dy_ext) to segment
            ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
            t = max(0.0, min(elen, (dcx - x0) * ux + (dy_ext - y0) * uy))
            px, py = x0 + ux * t, y0 + uy * t
            dist = math.hypot(px - dcx, py - dy_ext)
            if dist < best_d:
                best_d = dist
                best_i = i
        if best_i >= 0:
            edge_doors.setdefault(best_i, []).append(d)

    exposed_vents_placed = 0
    ground_windows_carved = 0
    door_transitions: list[dict[str, Any]] = []

    for i in range(n_pts):
        x0, y0 = ring_pts[i]
        x1, y1 = ring_pts[(i + 1) % n_pts]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.05:
            continue
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = uy, -ux  # Outward unit normal
        mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

        # Detect if this edge belongs strictly to Building 7's 1-story Senior Center annex south face (-9.28 <= mx <= +9.45, my < -4.0)
        is_annex_edge = has_annex and (-9.28 <= mx <= 9.45) and (my < -4.0)
        if is_annex_edge:
            # 1-story Senior Center wall (-found_drop_m up to annex roof +1.76m!)
            annex_z_base = float(spec["senior_annex_floor_z_m"]) - z_f1
            annex_z_roof = float(spec["senior_annex_roof_z_m"]) - z_f1
            openings: list[tuple[float, float, float, float, str]] = []
            for d in edge_doors.get(i, []):
                t_proj = ((float(d["center_x"]) - x0) * ux + (float(d.get("ext_y_face", d["y_face"])) - y0) * uy)
                dw = float(d["width_m"])
                openings.append((t_proj - dw * 0.5, t_proj + dw * 0.5, annex_z_base, annex_z_base + float(d["height_m"]), "door"))
            if detail_level == "LOD0" and elen >= 4.0:
                for ta, tb, oa, ob in _collect_carved_windows(x0, y0, x1, y1, ux, uy, nx, ny, elen, mlo_plan, frame, z_f1):
                    # Ensure window doesn't overlap doorway
                    if any(not (tb < dta - 0.3 or ta > dtb + 0.3) for dta, dtb, _, _, _ in openings):
                        continue
                    openings.append((ta, tb, oa, ob, "window"))
                    ground_windows_carved += 1
            _emit_wall_band_with_openings(vis["atth_plinth_grey"], col["atth_concrete_trim"], x0, y0, x1, y1, ux, uy, nx, ny, elen, -found_drop_m, annex_z_base + 0.12, openings, carve_collision=True)
            _emit_wall_band_with_openings(vis["atth_brick_todthill"], col["atth_brick_todthill"], x0, y0, x1, y1, ux, uy, nx, ny, elen, annex_z_base + 0.12, annex_z_roof + 0.45, openings, carve_collision=True)
            if detail_level == "LOD0":
                vis["atth_concrete_trim"].add_quad((x0 + nx * 0.06, y0 + ny * 0.06, annex_z_roof + 0.30), (x1 + nx * 0.06, y1 + ny * 0.06, annex_z_roof + 0.30), (x1 + nx * 0.06, y1 + ny * 0.06, annex_z_roof + 0.45), (x0 + nx * 0.06, y0 + ny * 0.06, annex_z_roof + 0.45))
            continue

        # Standard 6-story edge:
        # 1. Plinth (-found_drop_m .. plinth_top_z=0.18) + carved doors
        plinth_openings: list[tuple[float, float, float, float, str]] = []
        f1_openings: list[tuple[float, float, float, float, str]] = []
        for d in edge_doors.get(i, []):
            t_proj = ((float(d["center_x"]) - x0) * ux + (float(d["y_face"]) - y0) * uy)
            dw = float(d["width_m"])
            dh = float(d["height_m"])
            ta, tb = t_proj - dw * 0.5, t_proj + dw * 0.5
            plinth_openings.append((ta, tb, 0.0, plinth_top_z, "door"))
            f1_openings.append((ta, tb, plinth_top_z, dh, "door"))

        if detail_level == "LOD0":
            for ta, tb, oa, ob in _collect_carved_windows(x0, y0, x1, y1, ux, uy, nx, ny, elen, mlo_plan, frame, z_f1):
                if any(not (tb < dta - 0.35 or ta > dtb + 0.35) for dta, dtb, _, _, _ in f1_openings):
                    continue
                f1_openings.append((ta, tb, oa, ob, "window"))
                ground_windows_carved += 1

        # Lower plinth band (below F1 Z=0.0 is solid concrete down to -found_drop_m!)
        vis["atth_plinth_grey"].add_quad((x0, y0, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, 0.0), (x0, y0, 0.0))
        col["atth_concrete_trim"].add_quad((x0, y0, -found_drop_m), (x1, y1, -found_drop_m), (x1, y1, 0.0), (x0, y0, 0.0))
        # Plinth cap band (0.0 .. 0.18m, carved ONLY at doorways!)
        _emit_wall_band_with_openings(vis["atth_plinth_grey"], col["atth_concrete_trim"], x0, y0, x1, y1, ux, uy, nx, ny, elen, 0.0, plinth_top_z, plinth_openings, carve_collision=True)

        # Ground floor brick band (0.18 .. f2f) carved at doors & playable ground-floor windows!
        _emit_wall_band_with_openings(vis["atth_brick_todthill"], col["atth_brick_todthill"], x0, y0, x1, y1, ux, uy, nx, ny, elen, plinth_top_z, f2f, f1_openings, carve_collision=True)

        # Floors 2..6 brick band + parapet (f2f .. super_h + parapet_h)
        vis["atth_brick_todthill"].add_quad((x0, y0, f2f), (x1, y1, f2f), (x1, y1, super_h + parapet_h), (x0, y0, super_h + parapet_h))
        col["atth_brick_todthill"].add_quad((x0, y0, f2f), (x1, y1, f2f), (x1, y1, super_h + parapet_h), (x0, y0, super_h + parapet_h))

        # Carved ground-floor window frames & sills (reveals bridging 0.42m wall!)
        if detail_level == "LOD0":
            for ta, tb, oa, ob, kind in f1_openings:
                if kind != "window":
                    continue
                ax, ay = x0 + ux * ta, y0 + uy * ta
                bx, by = x0 + ux * tb, y0 + uy * tb
                in_off = -0.40
                ax_i, ay_i = ax + nx * in_off, ay + ny * in_off
                bx_i, by_i = bx + nx * in_off, by + ny * in_off
                # Window sill, head, left/right jamb reveals
                vis["atth_concrete_trim"].add_quad((ax, ay, oa), (bx, by, oa), (bx_i, by_i, oa), (ax_i, ay_i, oa))
                vis["atth_concrete_trim"].add_quad((ax_i, ay_i, ob), (bx_i, by_i, ob), (bx, by, ob), (ax, ay, ob))
                vis["atth_concrete_trim"].add_quad((ax_i, ay_i, oa), (ax, ay, oa), (ax, ay, ob), (ax_i, ay_i, ob))
                vis["atth_concrete_trim"].add_quad((bx, by, oa), (bx_i, by_i, oa), (bx_i, by_i, ob), (bx, by, ob))
                # Outer sill lip
                s_off = 0.09
                vis["atth_concrete_trim"].add_quad((ax + nx * s_off, ay + ny * s_off, oa - 0.08), (bx + nx * s_off, by + ny * s_off, oa - 0.08), (bx + nx * s_off, by + ny * s_off, oa), (ax + nx * s_off, ay + ny * s_off, oa))

        # Evidence-supported exposed basement vents/windows on downhill plinths (LOD0)
        # ONLY where terrain is >= 1.15m below F1 so ZERO buried vents!
        if detail_level == "LOD0" and elen >= 2.8:
            nbays = max(1, int(elen // 3.4))
            for b in range(nbays):
                t_mid = (b + 0.5) / nbays
                t_center = t_mid * elen
                bx, by = x0 + ux * t_center, y0 + uy * t_center
                g_loc = _dem_rel(bx + nx * 0.35, by + ny * 0.35, frame, z_f1)
                if g_loc <= -1.15 and not edge_doors.get(i):
                    vhw = 0.45
                    vx0, vy0 = bx - ux * vhw + nx * 0.04, by - uy * vhw + ny * 0.04
                    vx1, vy1 = bx + ux * vhw + nx * 0.04, by + uy * vhw + ny * 0.04
                    vz0, vz1 = -0.82, -0.26
                    if vz0 > g_loc + 0.25:
                        _add_uv01_quad(vis["atth_basement_vent"], (vx0, vy0, vz0), (vx1, vy1, vz0), (vx1, vy1, vz1), (vx0, vy0, vz1))
                        exposed_vents_placed += 1

        # Upper Floors (2..6) + uncarved Ground Floor exterior windows & Roof Parapet Stone Coping
        if detail_level == "LOD0" and elen >= 2.8:
            # Roof parapet coping (NO intermediate floor concrete belt courses — faithful to 01.jpg..06.jpg!)
            zb, zt = super_h + parapet_h - 0.16, super_h + parapet_h
            vis["atth_concrete_trim"].add_quad((x0 + nx * 0.07, y0 + ny * 0.07, zb), (x1 + nx * 0.07, y1 + ny * 0.07, zb), (x1 + nx * 0.07, y1 + ny * 0.07, zt), (x0 + nx * 0.07, y0 + ny * 0.07, zt))

            nbays = max(1, int(elen // 3.4))
            win_hw = 0.68
            win_off = 0.045
            sill_off = 0.095
            for b in range(nbays):
                t_mid = (b + 0.5) / nbays
                t_center = t_mid * elen
                wx, wy = x0 + ux * t_center, y0 + uy * t_center
                # Check if gable end 4-bay narrow bathroom pair (indices 1,2 when nbays==4 or narrow)
                is_narrow_bath = (nbays >= 3 and (b == 1 or (nbays == 4 and b == 2))) and (9.0 <= elen <= 11.5)
                hw_bay = 0.36 if is_narrow_bath else win_hw

                for fl in range(0, floors):
                    if fl == 0:
                        # Skip if doorway or already carved transparent MLO window!
                        if any(ta - 0.3 <= t_center <= tb + 0.3 for ta, tb, _, _, _ in f1_openings):
                            continue
                        # Skip if buried in uphill slope
                        if _dem_rel(wx + nx * 0.35, wy + ny * 0.35, frame, z_f1) > 0.60:
                            continue
                    wz0 = fl * f2f + 0.90
                    wz1 = min(wz0 + 1.44, (fl + 1) * f2f - 0.34)
                    if wz1 - wz0 < 0.75:
                        continue
                    wx0, wy0 = wx - ux * hw_bay, wy - uy * hw_bay
                    wx1, wy1 = wx + ux * hw_bay, wy + uy * hw_bay
                    _add_uv01_quad(
                        vis["atth_window_sash"],
                        (wx0 + nx * win_off, wy0 + ny * win_off, wz0),
                        (wx1 + nx * win_off, wy1 + ny * win_off, wz0),
                        (wx1 + nx * win_off, wy1 + ny * win_off, wz1),
                        (wx0 + nx * win_off, wy0 + ny * win_off, wz1),
                    )
                    vis["atth_concrete_trim"].add_quad(
                        (wx0 + nx * sill_off, wy0 + ny * sill_off, wz0 - 0.09),
                        (wx1 + nx * sill_off, wy1 + ny * sill_off, wz0 - 0.09),
                        (wx1 + nx * sill_off, wy1 + ny * sill_off, wz0),
                        (wx0 + nx * sill_off, wy0 + ny * sill_off, wz0),
                    )
        elif detail_level == "LOD1" and elen >= 4.0:
            zb, zt = super_h + parapet_h - 0.20, super_h + parapet_h
            vis["atth_concrete_trim"].add_quad((x0 + nx * 0.06, y0 + ny * 0.06, zb), (x1 + nx * 0.06, y1 + ny * 0.06, zb), (x1 + nx * 0.06, y1 + ny * 0.06, zt), (x0 + nx * 0.06, y0 + ny * 0.06, zt))

    # Vertical stacked stairhall windows directly above both courtyard doorways (LOD0)
    if detail_level == "LOD0":
        for d in (mlo_plan["exterior_doorway_local"], mlo_plan["secondary_doorway_local"]):
            dcx = float(d["center_x"])
            dy_ext = float(d["y_face"])
            sgn_d = int(d["sign_y"])
            w_off = dy_ext + sgn_d * 0.05
            for fl in range(1, floors):
                sz0 = fl * f2f + 0.55
                sz1 = sz0 + 1.65
                if sgn_d < 0:
                    _add_uv01_quad(vis["atth_stair_window"], (dcx - 0.52, w_off, sz0), (dcx + 0.52, w_off, sz0), (dcx + 0.52, w_off, sz1), (dcx - 0.52, w_off, sz1))
                else:
                    _add_uv01_quad(vis["atth_stair_window"], (dcx + 0.52, w_off, sz0), (dcx - 0.52, w_off, sz0), (dcx - 0.52, w_off, sz1), (dcx + 0.52, w_off, sz1))

    # Emit entrance surrounds, canopies, level landings, stairs/ramps & retaining cheek walls
    for d in doors:
        z_b = float(d.get("z_base", 0.0))
        y_e = float(d.get("ext_y_face", d["y_face"]))
        tr_info = _emit_door_surround_and_landing(vis, col, d, y_e, z_b, found_drop_m, frame, z_f1, detail_level)
        door_transitions.append(tr_info)

    # Roof deck (6-story main roof + Building 7 1-story Senior Center annex roof!)
    for (ax, ay), (bx, by), (cx_t, cy_t) in _triangulate_polygon_2d(upper_poly):
        vis["atth_roof_membrane"].add_tri((ax, ay, super_h), (bx, by, super_h), (cx_t, cy_t, super_h))
        col["atth_roof_membrane"].add_tri((ax, ay, super_h), (bx, by, super_h), (cx_t, cy_t, super_h))

    if has_annex and annex_box is not None:
        annex_poly = local_poly.intersection(annex_box)
        az_roof = float(spec["senior_annex_roof_z_m"]) - z_f1
        for (ax, ay), (bx, by), (cx_t, cy_t) in _triangulate_polygon_2d(annex_poly):
            vis["atth_roof_membrane"].add_tri((ax, ay, az_roof), (bx, by, az_roof), (cx_t, cy_t, az_roof))
            col["atth_roof_membrane"].add_tri((ax, ay, az_roof), (bx, by, az_roof), (cx_t, cy_t, az_roof))
        # Upper 6-story watertight perimeter walls bridging above the 1-story annex roof (`upper_poly` interior cut edges!)
        uring = list(upper_poly.exterior.coords)
        if not upper_poly.exterior.is_ccw:
            uring = list(reversed(uring))
        for ui in range(len(uring) - 1):
            ux0, uy0 = uring[ui]
            ux1, uy1 = uring[ui + 1]
            uelen = math.hypot(ux1 - ux0, uy1 - uy0)
            if uelen < 0.05:
                continue
            umx, umy = 0.5 * (ux0 + ux1), 0.5 * (uy0 + uy1)
            # Edges belonging strictly to the 2F..6F recessed notch above annex roof (`Y in [-10.7..-1.75]`, `X in [-9.35..+9.50]`)
            if (-9.35 <= umx <= +9.52) and (-10.60 <= umy <= -1.70):
                uux, uuy = (ux1 - ux0) / uelen, (uy1 - uy0) / uelen
                unx, uny = uuy, -uux
                vis["atth_brick_todthill"].add_quad((ux0, uy0, az_roof), (ux1, uy1, az_roof), (ux1, uy1, super_h + parapet_h), (ux0, uy0, super_h + parapet_h))
                col["atth_brick_todthill"].add_quad((ux0, uy0, az_roof), (ux1, uy1, az_roof), (ux1, uy1, super_h + parapet_h), (ux0, uy0, super_h + parapet_h))
                if detail_level == "LOD0" and uelen >= 2.5:
                    pzb, pzt = super_h + parapet_h - 0.16, super_h + parapet_h
                    vis["atth_concrete_trim"].add_quad((ux0 + unx * 0.07, uy0 + uny * 0.07, pzb), (ux1 + unx * 0.07, uy1 + uny * 0.07, pzb), (ux1 + unx * 0.07, uy1 + uny * 0.07, pzt), (ux0 + unx * 0.07, uy0 + uny * 0.07, pzt))
                    nbays_u = max(1, int(uelen // 3.4))
                    for ub in range(nbays_u):
                        utc = ((ub + 0.5) / nbays_u) * uelen
                        uwx, uwy = ux0 + uux * utc, uy0 + uuy * utc
                        for fl in range(1, floors):
                            wz0 = fl * f2f + 0.90
                            wz1 = min(wz0 + 1.44, (fl + 1) * f2f - 0.34)
                            if wz0 < az_roof + 0.35 or wz1 - wz0 < 0.75:
                                continue
                            wx0, wy0 = uwx - uux * 0.68, uwy - uuy * 0.68
                            wx1, wy1 = uwx + uux * 0.68, uwy + uuy * 0.68
                            _add_uv01_quad(vis["atth_window_sash"], (wx0 + unx * 0.045, wy0 + uny * 0.045, wz0), (wx1 + unx * 0.045, wy1 + uny * 0.045, wz0), (wx1 + unx * 0.045, wy1 + uny * 0.045, wz1), (wx0 + unx * 0.045, wy0 + uny * 0.045, wz1))
                            vis["atth_concrete_trim"].add_quad((wx0 + unx * 0.095, wy0 + uny * 0.095, wz0 - 0.09), (wx1 + unx * 0.095, wy1 + uny * 0.095, wz0 - 0.09), (wx1 + unx * 0.095, wy1 + uny * 0.095, wz0), (wx0 + unx * 0.095, wy0 + uny * 0.095, wz0))

    # Surveyed Twin LoD2 Rooftop Stair & Elevator Bulkheads (LOD0 & LOD1)
    if detail_level in ("LOD0", "LOD1"):
        for bh in rec["courtyard_geometry_local"]["bulkheads_local"]:
            bx0, bx1, by0, by1 = bh["x_min"], bh["x_max"], bh["y_min"], bh["y_max"]
            bz_top = float(bh["z_top_rel"])
            vis["atth_brick_todthill"].add_box(bx0, bx1, by0, by1, super_h, bz_top, omit_faces={"bottom"})
            col["atth_brick_todthill"].add_box(bx0, bx1, by0, by1, super_h, bz_top, omit_faces={"bottom"})
            vis["atth_concrete_trim"].add_box(bx0 - 0.08, bx1 + 0.08, by0 - 0.08, by1 + 0.08, bz_top, bz_top + 0.16, omit_faces={"bottom"})

    geom_audit = {
        "exposed_basement_vents_placed": exposed_vents_placed,
        "ground_floor_windows_carved": ground_windows_carved,
        "door_transitions": door_transitions,
    }
    return vis, col, geom_audit


def generate_todthill_mlo_interior_geometry(
    mlo_plan: dict[str, Any],
    local_poly: Polygon,
    frame: BuildingFrame,
    z_f1: float,
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Build inward-facing walkable 8-room interior MLO shell + stair flights + carved portals + ground-floor windows."""
    vis = new_atth_buckets()
    col = new_atth_buckets()
    portals = mlo_plan["portals"]

    def _inward_wall_with_openings(
        bucket_v: ArchMeshBucket,
        bucket_c: ArchMeshBucket,
        p0: tuple[float, float],
        p1: tuple[float, float],
        z0: float,
        z1: float,
        room: dict[str, Any],
    ) -> None:
        x0, y0 = p0
        x1, y1 = p1
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < 0.05:
            return
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        # Inward normal for CW room boundary: wall (x0,y0)->(x1,y1) has inward normal (-uy, ux)
        inx, iny = -uy, ux
        rid = int(room["room_index"])

        # 1. Portal cutouts
        cuts: list[tuple[float, float, float, float, str]] = []
        for pt in portals:
            if pt["room_from"] != rid and pt["room_to"] != rid:
                continue
            c0, c1, c2, _ = pt["corners"]
            pmx, pmy = 0.5 * (c0[0] + c1[0]), 0.5 * (c0[1] + c1[1])
            perp = abs((pmx - x0) * inx + (pmy - y0) * iny)
            if perp < 0.45:
                t0 = (c0[0] - x0) * ux + (c0[1] - y0) * uy
                t1 = (c1[0] - x0) * ux + (c1[1] - y0) * uy
                ta, tb = max(0.0, min(t0, t1)), min(elen, max(t0, t1))
                if tb - ta > 0.35:
                    cuts.append((ta, tb, float(c0[2]), float(c2[2]), "portal"))

        # 2. Ground-floor exterior window cutouts if this room wall is an exterior-facing window wall!
        if room.get("window_edges"):
            # Outward direction is (-inx, -iny); sample 1.1m outward from midpoint to check if exterior boundary is nearby!
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            out_pt = Point(mx - inx * 1.1, my - iny * 1.1)
            if not local_poly.contains(out_pt) and _dem_rel(mx - inx * 0.6, my - iny * 0.6, frame, z_f1) <= 0.55:
                nbays = max(1, int(elen // 3.4))
                win_hw = 0.68
                for b in range(nbays):
                    t_c = ((b + 0.5) / nbays) * elen
                    if t_c - win_hw < 0.45 or t_c + win_hw > elen - 0.45:
                        continue
                    # Don't overlap a portal
                    if any(not (t_c + win_hw < pta - 0.3 or t_c - win_hw > ptb + 0.3) for pta, ptb, _, _, _ in cuts):
                        continue
                    wz0 = z0 + 0.90
                    wz1 = min(wz0 + 1.40, z1 - 0.28)
                    if wz1 - wz0 >= 0.85:
                        cuts.append((t_c - win_hw, t_c + win_hw, wz0, wz1, "window"))

        if not cuts:
            bucket_v.add_quad((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1))
            bucket_c.add_quad((x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1))
            return

        cuts.sort(key=lambda item: item[0])
        cursor = 0.0
        for ta, tb, oa, ob, kind in cuts:
            if ta > cursor + 0.04:
                ax, ay = x0 + ux * cursor, y0 + uy * cursor
                bx, by = x0 + ux * ta, y0 + uy * ta
                bucket_v.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1))
                bucket_c.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1))
            ax, ay = x0 + ux * ta, y0 + uy * ta
            bx, by = x0 + ux * tb, y0 + uy * tb
            if oa > z0 + 0.04:
                bucket_v.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, oa), (ax, ay, oa))
                bucket_c.add_quad((ax, ay, z0), (bx, by, z0), (bx, by, oa), (ax, ay, oa))
            if z1 > ob + 0.04:
                bucket_v.add_quad((ax, ay, ob), (bx, by, ob), (bx, by, z1), (ax, ay, z1))
                bucket_c.add_quad((ax, ay, ob), (bx, by, ob), (bx, by, z1), (ax, ay, z1))
            if kind == "window":
                bucket_c.add_quad((ax, ay, oa), (bx, by, oa), (bx, by, ob), (ax, ay, ob))
            cursor = max(cursor, tb)
        if elen > cursor + 0.04:
            ax, ay = x0 + ux * cursor, y0 + uy * cursor
            bucket_v.add_quad((ax, ay, z0), (x1, y1, z0), (x1, y1, z1), (ax, ay, z1))
            bucket_c.add_quad((ax, ay, z0), (x1, y1, z0), (x1, y1, z1), (ax, ay, z1))

    for rm in mlo_plan["rooms"]:
        x0, x1, y0, y1 = rm["x_min"], rm["x_max"], rm["y_min"], rm["y_max"]
        z0, z1 = rm["z_min"], rm["z_max"]
        fm, wm, cm = rm["floor_material"], rm["wall_material"], rm["ceiling_material"]

        vis[fm].add_quad((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))
        col[fm].add_quad((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))
        vis[cm].add_quad((x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1))
        col[cm].add_quad((x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1))

        walls = [
            ((x1, y0), (x0, y0)),
            ((x0, y0), (x0, y1)),
            ((x0, y1), (x1, y1)),
            ((x1, y1), (x1, y0)),
        ]
        for wp0, wp1 in walls:
            _inward_wall_with_openings(vis[wm], col[wm], wp0, wp1, z0, z1, rm)

    # Interior stairwell flights & mid/upper landings in Room 3 (`rm_stairwell_west`)
    sr = mlo_plan["stair_ramp"]
    sx0, sx1 = sr["x_min"], sr["x_max"]
    sy0, sy1 = sr["y_start"], sr["y_end"]
    sz0, sz1 = sr["z_start"], sr["z_end"]

    def _add_upward_ramp_quad(bkt: ArchMeshBucket, x0: float, x1: float, y_a: float, y_b: float, z_a: float, z_b: float) -> None:
        if y_b >= y_a:
            bkt.add_quad((x0, y_a, z_a), (x1, y_a, z_a), (x1, y_b, z_b), (x0, y_b, z_b))
        else:
            bkt.add_quad((x1, y_a, z_a), (x0, y_a, z_a), (x0, y_b, z_b), (x1, y_b, z_b))

    # Flight 1 smooth collision ramp + visual steps (up to mid-landing)
    _add_upward_ramp_quad(col["atth_concrete_trim"], sx0, sx1, sy0, sy1, sz0, sz1)
    n_steps = 8
    for s in range(n_steps):
        t0, t1 = s / n_steps, (s + 1) / n_steps
        ya, yb = sy0 + (sy1 - sy0) * t0, sy0 + (sy1 - sy0) * t1
        zb = sz0 + (sz1 - sz0) * t1
        vis["atth_concrete_trim"].add_box(sx0, sx1, min(ya, yb), max(ya, yb), sz0, zb)

    # Intermediate Stair Landing slab (walkable!)
    lx0, lx1 = sr["landing_x_min"], sr["landing_x_max"]
    ly0, ly1 = sr["landing_y_min"], sr["landing_y_max"]
    vis["atth_concrete_trim"].add_box(lx0, lx1, ly0, ly1, sz1 - 0.16, sz1)
    col["atth_concrete_trim"].add_box(lx0, lx1, ly0, ly1, sz1 - 0.16, sz1)

    # Return Flight 2 (mid-landing up to Level 2 upper landing Z_upper!)
    rx0, rx1 = sr["return_x_min"], sr["return_x_max"]
    sz_up = sr["z_upper"]
    _add_upward_ramp_quad(col["atth_concrete_trim"], rx0, rx1, sy1, sy0, sz1, sz_up)
    for s in range(n_steps):
        t0, t1 = s / n_steps, (s + 1) / n_steps
        ya, yb = sy1 + (sy0 - sy1) * t0, sy1 + (sy0 - sy1) * t1
        zb = sz1 + (sz_up - sz1) * t1
        vis["atth_concrete_trim"].add_box(rx0, rx1, min(ya, yb), max(ya, yb), sz1 - 0.05, zb)
    # Upper Level 2 landing stub (closed by fire door visual panel at landing back edge)
    uy0 = float(sr.get("upper_landing_y_min", sy0 - 0.90))
    uy1 = float(sr.get("upper_landing_y_max", sy0))
    vis["atth_concrete_trim"].add_box(rx0, rx1, uy0, uy1, sz_up - 0.18, sz_up)
    col["atth_concrete_trim"].add_box(rx0, rx1, uy0, uy1, sz_up - 0.18, sz_up)
    door_y = uy0 + 0.03 if sy1 >= sy0 else uy1 - 0.03
    if sy1 >= sy0:
        vis["atth_metal_dark"].add_quad((rx0 + 0.15, door_y, sz_up), (rx1 - 0.15, door_y, sz_up), (rx1 - 0.15, door_y, sz_up + 2.15), (rx0 + 0.15, door_y, sz_up + 2.15))
    else:
        vis["atth_metal_dark"].add_quad((rx1 - 0.15, door_y, sz_up), (rx0 + 0.15, door_y, sz_up), (rx0 + 0.15, door_y, sz_up + 2.15), (rx1 - 0.15, door_y, sz_up + 2.15))

    # Building 7 Senior Center interior access stair (Central Corridor Z=0.0 down to Annex Z=-1.95m)
    if mlo_plan.get("annex_stair"):
        asr = mlo_plan["annex_stair"]
        ax0, ax1 = asr["x_min"], asr["x_max"]
        ay0, ay1 = asr["y_start"], asr["y_end"]
        az0, az1 = asr["z_start"], asr["z_end"]
        col["atth_concrete_trim"].add_quad((ax1, ay0, az0), (ax0, ay0, az0), (ax0, ay1, az1), (ax1, ay1, az1))
        for s in range(10):
            t0, t1 = s / 10, (s + 1) / 10
            ya, yb = ay0 + (ay1 - ay0) * t0, ay0 + (ay1 - ay0) * t1
            zt = az0 + (az1 - az0) * t0
            vis["atth_concrete_trim"].add_box(ax0, ax1, min(ya, yb), max(ya, yb), az1, zt)

    return vis, col
