"""Shared architectural mesh builders, MLO builders, RAGE renders, and staged validation helpers for St. George."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

from atlas_foundation import RAGE_EXE
from atlas_foundation.asset_pipeline import ArchMeshBucket
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import generate_manifest_ymf, render_3d_preview_with_rage
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH
from atlas_foundation.coords import BuildingFrame, blender_local_to_fivem
from atlas_foundation.mlo_framework import write_native_mlo_ytyp_and_ymap
from atlas_foundation.validator import _load_ybn_triangles, _ray_hits_triangle, render_footprint_mesh_overlay, validate_building_resource
from scripts.atlas_stgeorge import BUILD_DIR, REPORTS_DIR, RESOURCE_PREFIX, SHARED_YTD_NAME
from scripts.atlas_stgeorge.stgeorge_materials import (
    STGEORGE_MATERIALS,
    build_stgeorge_ybn,
    build_stgeorge_ydr,
    build_stgeorge_ytd,
    empty_buckets,
    export_stgeorge_glb,
)


def polygon_ccw_pts(poly: Polygon) -> list[tuple[float, float]]:
    ring = list(poly.exterior.coords)
    if not poly.exterior.is_ccw:
        ring = list(reversed(ring))
    return ring[:-1]


def triangulate_2d(poly: Polygon) -> list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]]:
    from shapely import constrained_delaunay_triangles

    tris = constrained_delaunay_triangles(poly)
    out = []
    geoms = list(tris.geoms) if hasattr(tris, "geoms") else [tris]
    for t in geoms:
        if t.is_empty or t.area < 1e-6 or not poly.contains(t.representative_point()):
            continue
        c = list(t.exterior.coords)[:3]
        ax, ay = c[0]
        bx, by = c[1]
        cx, cy = c[2]
        if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) < 0:
            out.append(((ax, ay), (cx, cy), (bx, by)))
        else:
            out.append(((ax, ay), (bx, by), (cx, cy)))
    return out


def add_poly_extrusion(
    vis: dict[str, ArchMeshBucket],
    col: dict[str, ArchMeshBucket] | None,
    poly: Polygon,
    z0: float,
    z1: float,
    wall_mat: str,
    cap_mat: str | None = None,
    omit_cap: bool = False,
    omit_bottom: bool = False,
    openings: list[dict[str, float]] | None = None,
    uv_scale: float = 0.25,
    edge_mat_fn: Callable[[tuple[float, float], tuple[float, float], tuple[float, float]], str] | None = None,
) -> None:
    """Extrude any 2D polygon (with optional inner courtyard holes and carved rectangular portals)."""
    pts = polygon_ccw_pts(poly)
    n = len(pts)
    open_list = openings or []

    def _emit_wall(bkt: ArchMeshBucket | None, p0: tuple[float, float], p1: tuple[float, float], za: float, zb: float) -> None:
        if bkt is None or zb - za < 1e-4:
            return
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        elen = math.hypot(dx, dy)
        if elen < 1e-4:
            return
        # Outward CCW right-hand edge: p0 -> p1 at base
        bkt.add_quad((p0[0], p0[1], za), (p1[0], p1[1], za), (p1[0], p1[1], zb), (p0[0], p0[1], zb), uv_scale=uv_scale)

    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        elen = math.hypot(dx, dy)
        if elen < 1e-4:
            continue
        nx, ny = dy / elen, -dx / elen
        wmat = edge_mat_fn(p0, p1, (nx, ny)) if edge_mat_fn else wall_mat

        # Find openings overlapping this edge along segment direction
        ux, uy = dx / elen, dy / elen
        edge_ops = []
        for op in open_list:
            cx, cy = op["cx"], op["cy"]
            # signed perp distance to infinite line of edge
            perp = abs((cx - p0[0]) * nx + (cy - p0[1]) * ny)
            if perp > op.get("tol", 0.45):
                continue
            s_center = (cx - p0[0]) * ux + (cy - p0[1]) * uy
            half_w = 0.5 * op["w"]
            sa = max(0.05, s_center - half_w)
            sb = min(elen - 0.05, s_center + half_w)
            if sb - sa > 0.25:
                edge_ops.append((sa, sb, max(z0, op["z0"]), min(z1, op["z1"])))
        edge_ops.sort()

        if not edge_ops:
            _emit_wall(vis[wmat], p0, p1, z0, z1)
            if col is not None:
                _emit_wall(col[wmat], p0, p1, z0, z1)
        else:
            cur_s = 0.0
            for sa, sb, oz0, oz1 in edge_ops:
                if sa > cur_s + 1e-3:
                    pa = (p0[0] + ux * cur_s, p0[1] + uy * cur_s)
                    pb = (p0[0] + ux * sa, p0[1] + uy * sa)
                    _emit_wall(vis[wmat], pa, pb, z0, z1)
                    if col is not None:
                        _emit_wall(col[wmat], pa, pb, z0, z1)
                pa = (p0[0] + ux * sa, p0[1] + uy * sa)
                pb = (p0[0] + ux * sb, p0[1] + uy * sb)
                if oz0 > z0 + 1e-3:
                    _emit_wall(vis[wmat], pa, pb, z0, oz0)
                    if col is not None:
                        _emit_wall(col[wmat], pa, pb, z0, oz0)
                if oz1 < z1 - 1e-3:
                    _emit_wall(vis[wmat], pa, pb, oz1, z1)
                    if col is not None:
                        _emit_wall(col[wmat], pa, pb, oz1, z1)
                cur_s = sb
            if elen > cur_s + 1e-3:
                pa = (p0[0] + ux * cur_s, p0[1] + uy * cur_s)
                _emit_wall(vis[wmat], pa, p1, z0, z1)
                if col is not None:
                    _emit_wall(col[wmat], pa, p1, z0, z1)

    # Interior holes (courtyards / lightwells)
    for interior in poly.interiors:
        hpts = list(interior.coords)
        # Shapely interior rings are CW by default, so reverse to ensure inward-facing wall outward normal into courtyard
        if Polygon(hpts).exterior.is_ccw:
            hpts = list(reversed(hpts))
        hm = len(hpts) - 1
        for i in range(hm):
            _emit_wall(vis[wall_mat], hpts[i], hpts[(i + 1) % hm], z0, z1)
            if col is not None:
                _emit_wall(col[wall_mat], hpts[i], hpts[(i + 1) % hm], z0, z1)

    cmat = cap_mat or wall_mat
    if not omit_cap or not omit_bottom:
        tris = triangulate_2d(poly)
        for a, b, c in tris:
            if not omit_cap:
                for bkt in (vis[cmat], col[cmat] if col else None):
                    if bkt is not None:
                        b0 = len(bkt.verts)
                        bkt.verts.extend([(a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1)])
                        bkt.uvs.extend([(a[0] * uv_scale, a[1] * uv_scale), (b[0] * uv_scale, b[1] * uv_scale), (c[0] * uv_scale, c[1] * uv_scale)])
                        bkt.faces.append((b0, b0 + 1, b0 + 2))
            if not omit_bottom:
                for bkt in (vis[cmat], col[cmat] if col else None):
                    if bkt is not None:
                        b0 = len(bkt.verts)
                        bkt.verts.extend([(a[0], a[1], z0), (c[0], c[1], z0), (b[0], b[1], z0)])
                        bkt.uvs.extend([(a[0] * uv_scale, a[1] * uv_scale), (c[0] * uv_scale, c[1] * uv_scale), (b[0] * uv_scale, b[1] * uv_scale)])
                        bkt.faces.append((b0, b0 + 1, b0 + 2))


def add_window_bays_on_wall(
    vis: dict[str, ArchMeshBucket],
    p0: tuple[float, float],
    p1: tuple[float, float],
    z_sill: float,
    z_head: float,
    bay_spacing: float,
    win_w: float,
    win_mat: str,
    trim_mat: str,
    margin: float = 1.6,
    lit_mod: int = 0,
    lit_phase: int = 0,
    lit_mat: str = "atsg_lantern_emis",
    pediment: bool = False,
    omit_zone_xy: tuple[float, float, float] | None = None,
) -> None:
    """Place modular glazed window bays with recessed mullions, stone sills, and lintels/pediments."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    elen = math.hypot(dx, dy)
    usable = elen - 2.0 * margin
    if usable < win_w:
        return
    ux, uy = dx / elen, dy / elen
    nx, ny = uy, -ux
    n_bays = max(1, int(usable // bay_spacing))
    actual_step = usable / n_bays
    start_s = margin + 0.5 * actual_step

    for idx in range(n_bays):
        sc = start_s + idx * actual_step
        mx, my = p0[0] + ux * sc, p0[1] + uy * sc
        if omit_zone_xy is not None:
            ox, oy, orad = omit_zone_xy
            if math.hypot(mx - ox, my - oy) < orad:
                continue
        hw = 0.5 * win_w
        ax, ay = mx - ux * hw, my - uy * hw
        bx, by = mx + ux * hw, my + uy * hw
        # Window plane sits 0.04m proud on outer face to prevent z-fighting while clean sill projects +0.16m
        off = 0.04
        wmat = lit_mat if (lit_mod > 0 and ((idx + lit_phase) % lit_mod == 0)) else win_mat
        vis[wmat].add_quad(
            (ax + nx * off, ay + ny * off, z_sill),
            (bx + nx * off, by + ny * off, z_sill),
            (bx + nx * off, by + ny * off, z_head),
            (ax + nx * off, ay + ny * off, z_head),
            u_len=1.0,
            v_len=1.0,
            uv_scale=1.0,
        )
        # Trim frame: projecting stone sill + lintel
        _emit_wall_band(vis[trim_mat], (ax - ux * 0.14, ay - uy * 0.14), (bx + ux * 0.14, by + uy * 0.14), nx, ny, z_sill - 0.18, z_sill + 0.02, 0.18)
        _emit_wall_band(vis[trim_mat], (ax - ux * 0.14, ay - uy * 0.14), (bx + ux * 0.14, by + uy * 0.14), nx, ny, z_head, z_head + 0.24, 0.18)
        if pediment:
            # Projecting triangular stone window pediment cap
            pmx, pmy = mx + nx * 0.20, my + ny * 0.20
            lx0, ly0 = ax - ux * 0.18 + nx * 0.20, ay - uy * 0.18 + ny * 0.20
            rx0, ry0 = bx + ux * 0.18 + nx * 0.20, by + uy * 0.18 + ny * 0.20
            vis[trim_mat].add_tri((lx0, ly0, z_head + 0.24), (rx0, ry0, z_head + 0.24), (pmx, pmy, z_head + 0.62))


def _emit_wall_band(
    bkt: ArchMeshBucket,
    pa: tuple[float, float],
    pb: tuple[float, float],
    nx: float,
    ny: float,
    z0: float,
    z1: float,
    depth: float,
) -> None:
    ax0, ay0 = pa
    bx0, by0 = pb
    ax1, ay1 = ax0 + nx * depth, ay0 + ny * depth
    bx1, by1 = bx0 + nx * depth, by0 + ny * depth
    bkt.add_quad((ax1, ay1, z0), (bx1, by1, z0), (bx1, by1, z1), (ax1, ay1, z1), uv_scale=0.35)
    bkt.add_quad((ax0, ay0, z1), (bx0, by0, z1), (bx1, by1, z1), (ax1, ay1, z1), uv_scale=0.35)
    bkt.add_quad((ax1, ay1, z0), (bx1, by1, z0), (bx0, by0, z0), (ax0, ay0, z0), uv_scale=0.35)
    bkt.add_quad((ax0, ay0, z0), (ax1, ay1, z0), (ax1, ay1, z1), (ax0, ay0, z1), uv_scale=0.35)
    bkt.add_quad((bx1, by1, z0), (bx0, by0, z0), (bx0, by0, z1), (bx1, by1, z1), uv_scale=0.35)


def add_belt_band_around_poly(
    vis: dict[str, ArchMeshBucket],
    poly: Polygon,
    z0: float,
    z1: float,
    proj: float,
    mat: str,
) -> None:
    """Add a continuous crisp projecting stone cornice or belt course around a polygon."""
    pts = polygon_ccw_pts(poly)
    n = len(pts)
    for i in range(n):
        p0, p1 = pts[i], pts[(i + 1) % n]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        elen = math.hypot(dx, dy)
        if elen < 0.25:
            continue
        nx, ny = dy / elen, -dx / elen
        _emit_wall_band(vis[mat], p0, p1, nx, ny, z0, z1, proj)


def add_classical_column(
    vis: dict[str, ArchMeshBucket],
    col: dict[str, ArchMeshBucket] | None,
    cx: float,
    cy: float,
    z_base: float,
    height: float,
    r_bot: float = 0.44,
    r_top: float = 0.37,
    mat: str = "atsg_limestone_ashlar",
    style: str = "corinthian",
    n_sides: int = 12,
) -> None:
    """Build classical column: Attic plinth, tapered fluted-shading shaft, ornate capital + abacus."""
    # Pedestal plinth
    pw = r_bot * 1.38
    vis[mat].add_box(cx - pw, cx + pw, cy - pw, cy + pw, z_base, z_base + 0.42, uv_scale=0.3)
    z_shaft0 = z_base + 0.42
    cap_h = 0.92 if style == "corinthian" else 0.58
    z_shaft1 = z_base + height - cap_h

    # Cylindrical shaft
    _add_frustum(vis[mat], cx, cy, z_shaft0, z_shaft1, r_bot, r_top, n_sides, uv_scale=0.25)
    # Capital bell / necking + abacus
    _add_frustum(vis[mat], cx, cy, z_shaft1, z_base + height - 0.18, r_top * 0.96, r_top * 1.48, n_sides, uv_scale=0.35)
    aw = r_top * 1.56
    vis[mat].add_box(cx - aw, cx + aw, cy - aw, cy + aw, z_base + height - 0.18, z_base + height, uv_scale=0.35)

    if col is not None:
        cw = r_bot * 1.05
        col[mat].add_box(cx - cw, cx + cw, cy - cw, cy + cw, z_base, z_base + height)


def _add_frustum(
    bkt: ArchMeshBucket,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    r0: float,
    r1: float,
    n_sides: int,
    uv_scale: float = 0.25,
) -> None:
    for i in range(n_sides):
        a0 = 2.0 * math.pi * i / n_sides
        a1 = 2.0 * math.pi * (i + 1) / n_sides
        p00 = (cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z0)
        p10 = (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z0)
        p11 = (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1)
        p01 = (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1)
        bkt.add_quad(p00, p10, p11, p01, uv_scale=uv_scale)


def add_cylinder(
    bkt: ArchMeshBucket,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    radius: float,
    n_sides: int = 12,
    cap_top: bool = True,
) -> None:
    _add_frustum(bkt, cx, cy, z0, z1, radius, radius, n_sides, uv_scale=0.25)
    if cap_top:
        top_c = (cx, cy, z1)
        for i in range(n_sides):
            a0 = 2.0 * math.pi * i / n_sides
            a1 = 2.0 * math.pi * (i + 1) / n_sides
            bkt.add_tri(top_c, (cx + radius * math.cos(a0), cy + radius * math.sin(a0), z1), (cx + radius * math.cos(a1), cy + radius * math.sin(a1), z1))


def add_triangular_pediment(
    vis: dict[str, ArchMeshBucket],
    col: dict[str, ArchMeshBucket] | None,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_ent_bot: float,
    ent_h: float,
    apex_h: float,
    wall_mat: str,
    trim_mat: str,
    roof_mat: str,
    front_axis: str = "+Y",
) -> None:
    """Classical entablature + recessed stone tympanum triangle + sloped gable roof."""
    z_eave = z_ent_bot + ent_h
    z_apex = z_eave + apex_h
    # Main entablature frieze + cornice block
    vis[wall_mat].add_box(x0, x1, y0, y1, z_ent_bot, z_eave, uv_scale=0.25)
    vis[trim_mat].add_box(x0 - 0.35, x1 + 0.35, y0 - 0.35, y1 + 0.35, z_eave - 0.38, z_eave + 0.08, uv_scale=0.35)
    if col is not None:
        col[wall_mat].add_box(x0, x1, y0, y1, z_ent_bot, z_eave + apex_h * 0.65)

    if front_axis in ("+Y", "-Y"):
        mx = 0.5 * (x0 + x1)
        # Front & back gable tympanum triangles + roof slopes
        vis[wall_mat].add_tri((x0, y0, z_eave), (x1, y0, z_eave), (mx, y0, z_apex))
        vis[wall_mat].add_tri((x1, y1, z_eave), (x0, y1, z_eave), (mx, y1, z_apex))
        # Left & right raking roof planes with overhang
        over = 0.42
        vis[roof_mat].add_quad((x0 - over, y1 + over, z_eave - 0.08), (x0 - over, y0 - over, z_eave - 0.08), (mx, y0 - over, z_apex + 0.08), (mx, y1 + over, z_apex + 0.08))
        vis[roof_mat].add_quad((x1 + over, y0 - over, z_eave - 0.08), (x1 + over, y1 + over, z_eave - 0.08), (mx, y1 + over, z_apex + 0.08), (mx, y0 - over, z_apex + 0.08))
        # Trim raking cornice strip on main pediment face
        yf = y1 if front_axis == "+Y" else y0
        dyf = 0.25 if front_axis == "+Y" else -0.25
        vis[trim_mat].add_quad((x0 - 0.3, yf, z_eave), (mx, yf, z_apex + 0.2), (mx, yf + dyf, z_apex + 0.2), (x0 - 0.3, yf + dyf, z_eave))
        vis[trim_mat].add_quad((mx, yf, z_apex + 0.2), (x1 + 0.3, yf, z_eave), (x1 + 0.3, yf + dyf, z_eave), (mx, yf + dyf, z_apex + 0.2))
    else:
        my = 0.5 * (y0 + y1)
        vis[wall_mat].add_tri((x1, y0, z_eave), (x1, y1, z_eave), (x1, my, z_apex))
        vis[wall_mat].add_tri((x0, y1, z_eave), (x0, y0, z_eave), (x0, my, z_apex))
        over = 0.42
        vis[roof_mat].add_quad((x0 - over, y0 - over, z_eave - 0.08), (x1 + over, y0 - over, z_eave - 0.08), (x1 + over, my, z_apex + 0.08), (x0 - over, my, z_apex + 0.08))
        vis[roof_mat].add_quad((x1 + over, y1 + over, z_eave - 0.08), (x0 - over, y1 + over, z_eave - 0.08), (x0 - over, my, z_apex + 0.08), (x1 + over, my, z_apex + 0.08))
        xf = x1 if front_axis == "+X" else x0
        dxf = 0.25 if front_axis == "+X" else -0.25
        vis[trim_mat].add_quad((xf, y0 - 0.3, z_eave), (xf, my, z_apex + 0.2), (xf + dxf, my, z_apex + 0.2), (xf + dxf, y0 - 0.3, z_eave))
        vis[trim_mat].add_quad((xf, my, z_apex + 0.2), (xf, y1 + 0.3, z_eave), (xf + dxf, y1 + 0.3, z_eave), (xf + dxf, my, z_apex + 0.2))


def add_hipped_roof_box(
    vis: dict[str, ArchMeshBucket],
    col: dict[str, ArchMeshBucket] | None,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_eave: float,
    ridge_h: float,
    roof_mat: str,
    parapet_mat: str | None = None,
    inset_frac: float = 0.42,
) -> None:
    """Build a crisp hipped roof over a rectangular wing, auto-orienting ridge along the longer axis."""
    w = x1 - x0
    d = y1 - y0
    rx_ins = min(w * 0.42, min(w, d) * inset_frac)
    ry_ins = min(d * 0.42, min(w, d) * inset_frac)
    rx0, rx1 = x0 + rx_ins, x1 - rx_ins
    ry0, ry1 = y0 + ry_ins, y1 - ry_ins
    zr = z_eave + ridge_h

    # Outer eaves to inner ridge slopes (CCW outside)
    for bkt in (vis[roof_mat], col[roof_mat] if col else None):
        if bkt is None:
            continue
        bkt.add_quad((x0, y0, z_eave), (x1, y0, z_eave), (rx1, ry0, zr), (rx0, ry0, zr), uv_scale=0.2)
        bkt.add_quad((x1, y0, z_eave), (x1, y1, z_eave), (rx1, ry1, zr), (rx1, ry0, zr), uv_scale=0.2)
        bkt.add_quad((x1, y1, z_eave), (x0, y1, z_eave), (rx0, ry1, zr), (rx1, ry1, zr), uv_scale=0.2)
        bkt.add_quad((x0, y1, z_eave), (x0, y0, z_eave), (rx0, ry0, zr), (rx0, ry1, zr), uv_scale=0.2)
        bkt.add_quad((rx0, ry0, zr), (rx1, ry0, zr), (rx1, ry1, zr), (rx0, ry1, zr), uv_scale=0.2)

    if parapet_mat:
        vis[parapet_mat].add_box(x0 - 0.15, x1 + 0.15, y0 - 0.15, y1 + 0.15, z_eave - 0.25, z_eave + 0.55, uv_scale=0.3)


def add_stair_flight(
    vis: dict[str, ArchMeshBucket],
    col: dict[str, ArchMeshBucket] | None,
    x_low: float,
    y_low: float,
    x_high: float,
    y_high: float,
    width: float,
    z_low: float,
    z_high: float,
    step_mat: str = "atsg_granite_steps",
    cheek_mat: str = "atsg_limestone_ashlar",
    rail_mat: str = "atsg_brass_trim",
    cheek_walls: bool = True,
    center_rail: bool = True,
    step_rise: float = 0.17,
) -> None:
    """Visual discrete stair treads/risers + smooth collision ramp wedge (`<= 28 deg` pitch rule)."""
    dx, dy = x_high - x_low, y_high - y_low
    horiz = math.hypot(dx, dy)
    dz = z_high - z_low
    if horiz < 0.2 or abs(dz) < 0.05:
        return
    ux, uy = dx / horiz, dy / horiz
    nx, ny = -uy, ux  # left perpendicular
    hw = 0.5 * width
    n_steps = max(2, int(round(abs(dz) / step_rise)))

    for s in range(n_steps):
        t0, t1 = s / n_steps, (s + 1) / n_steps
        zs = z_low + dz * t1
        zb = max(z_low - 0.35, z_low + dz * t0 - 0.25)
        sx0, sy0 = x_low + dx * t0, y_low + dy * t0
        sx1, sy1 = x_low + dx * t1, y_low + dy * t1
        # Emit oriented tread box cleanly
        p0 = (sx0 - nx * hw, sy0 - ny * hw)
        p1 = (sx0 + nx * hw, sy0 + ny * hw)
        p2 = (sx1 + nx * hw, sy1 + ny * hw)
        p3 = (sx1 - nx * hw, sy1 - ny * hw)
        # Top tread
        vis[step_mat].add_quad((p0[0], p0[1], zs), (p3[0], p3[1], zs), (p2[0], p2[1], zs), (p1[0], p1[1], zs), uv_scale=0.3)
        # Riser
        vis[step_mat].add_quad((p0[0], p0[1], zb), (p1[0], p1[1], zb), (p1[0], p1[1], zs), (p0[0], p0[1], zs), uv_scale=0.3)
        # Outer cheeks
        vis[step_mat].add_quad((p3[0], p3[1], zb), (p0[0], p0[1], zb), (p0[0], p0[1], zs), (p3[0], p3[1], zs), uv_scale=0.3)
        vis[step_mat].add_quad((p1[0], p1[1], zb), (p2[0], p2[1], zb), (p2[0], p2[1], zs), (p1[0], p1[1], zs), uv_scale=0.3)

    # Smooth collision ramp wedge (underfoot only!)
    if col is not None:
        aL = (x_low - nx * hw, y_low - ny * hw, z_low)
        aR = (x_low + nx * hw, y_low + ny * hw, z_low)
        bR = (x_high + nx * hw, y_high + ny * hw, z_high)
        bL = (x_high - nx * hw, y_high - ny * hw, z_high)
        col[step_mat].add_quad(aL, bL, bR, aR)
        col[step_mat].add_quad((aL[0], aL[1], z_low - 0.5), (aR[0], aR[1], z_low - 0.5), aR, aL)
        col[step_mat].add_quad(bL, (bL[0], bL[1], z_low - 0.5), (bR[0], bR[1], z_low - 0.5), bR)

    if cheek_walls:
        cw = 0.55
        for side in (-1.0, 1.0):
            soff = side * (hw + 0.5 * cw)
            c0 = (x_low + nx * soff, y_low + ny * soff)
            c1 = (x_high + nx * soff, y_high + ny * soff)
            cz_top = max(z_low, z_high) + 0.72
            poly_c = Polygon([
                (c0[0] - nx * 0.5 * cw, c0[1] - ny * 0.5 * cw),
                (c1[0] - nx * 0.5 * cw, c1[1] - ny * 0.5 * cw),
                (c1[0] + nx * 0.5 * cw, c1[1] + ny * 0.5 * cw),
                (c0[0] + nx * 0.5 * cw, c0[1] + ny * 0.5 * cw),
            ])
            add_poly_extrusion(vis, col, poly_c, min(z_low, z_high) - 0.6, cz_top, cheek_mat, cheek_mat, uv_scale=0.3)

    if center_rail:
        for t in (0.08, 0.38, 0.68, 0.94):
            px, py = x_low + dx * t, y_low + dy * t
            pz = z_low + dz * t
            vis[rail_mat].add_box(px - 0.03, px + 0.03, py - 0.03, py + 0.03, pz, pz + 0.92)
        # Sloped handrail bar
        r0 = (x_low + dx * 0.05, y_low + dy * 0.05, z_low + dz * 0.05 + 0.90)
        r1 = (x_low + dx * 0.96, y_low + dy * 0.96, z_low + dz * 0.96 + 0.90)
        vis[rail_mat].add_quad((r0[0] - nx * 0.03, r0[1] - ny * 0.03, r0[2]), (r1[0] - nx * 0.03, r1[1] - ny * 0.03, r1[2]), (r1[0] + nx * 0.03, r1[1] + ny * 0.03, r1[2]), (r0[0] + nx * 0.03, r0[1] + ny * 0.03, r0[2]))


def add_court_bench_row(vis: dict[str, ArchMeshBucket], col: dict[str, ArchMeshBucket] | None, x0: float, x1: float, cy: float, facing: str = "+Y", mat: str = "atsg_oak_wainscot") -> None:
    """Build a detailed public gallery / courtroom wooden spectator pew."""
    vis[mat].add_box(x0, x1, cy - 0.28, cy + 0.28, 0.42, 0.49)
    for lx in (x0 + 0.12, 0.5 * (x0 + x1), x1 - 0.12):
        vis[mat].add_box(lx - 0.06, lx + 0.06, cy - 0.25, cy + 0.25, 0.0, 0.42)
    by0, by1 = (cy - 0.28, cy - 0.21) if facing == "+Y" else (cy + 0.21, cy + 0.28)
    vis[mat].add_box(x0, x1, by0, by1, 0.48, 0.96)
    if col is not None:
        col[mat].add_box(x0, x1, cy - 0.28, cy + 0.28, 0.0, 0.96)


def add_service_counter(vis: dict[str, ArchMeshBucket], col: dict[str, ArchMeshBucket] | None, x0: float, x1: float, y0: float, y1: float, height: float = 1.08, trim_mat: str = "atsg_marble_floor", body_mat: str = "atsg_oak_wainscot", glass_mat: str = "atsg_curtain_glass", screen: bool = True) -> None:
    """Build a civic service counter / intake desk with optional protective transaction partition."""
    vis[body_mat].add_box(x0, x1, y0, y1, 0.0, height - 0.08)
    vis[trim_mat].add_box(x0 - 0.06, x1 + 0.06, y0 - 0.06, y1 + 0.06, height - 0.08, height)
    if screen:
        cy = 0.5 * (y0 + y1)
        vis[glass_mat].add_box(x0 + 0.1, x1 - 0.1, cy - 0.02, cy + 0.02, height, height + 0.95)
    if col is not None:
        col[body_mat].add_box(x0, x1, y0, y1, 0.0, height + (0.95 if screen else 0.0))


def build_standard_interior_shell(
    rooms: list[dict[str, Any]],
    portals: list[dict[str, Any]],
    ext_door: dict[str, Any],
    interior_furnish_fn: Callable[[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]], None] | None = None,
    floor_mat: str = "atsg_marble_floor",
    wall_mat: str = "atsg_plaster_int",
    wainscot_mat: str = "atsg_oak_wainscot",
    ceiling_mat: str = "atsg_coffered_ceiling",
    extra_ext_openings: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Build complete multi-room MLO interior shell (`shell_vis`, `shell_col`) with aligned portals & furnishings."""
    vis = empty_buckets()
    col = empty_buckets()
    wall_t = 0.24

    def _carve_wall(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, axis: str, op_list: list[tuple[float, float, float, float]]) -> None:
        # Extrude vertical slab along axis (`x` or `y` constant wall) subtracting rectangular portal intervals
        # op_list: (s_min, s_max, oz0, oz1) along horizontal span
        ops = sorted(op_list)
        if not ops:
            vis[wall_mat].add_box(x0, x1, y0, y1, z0, z1, uv_scale=0.25)
            vis[wainscot_mat].add_box(x0 - 0.01, x1 + 0.01, y0 - 0.01, y1 + 0.01, z0, min(z1, z0 + 1.15), uv_scale=0.35)
            col[wall_mat].add_box(x0, x1, y0, y1, z0, z1)
            return
        cur = x0 if axis == "y_const" else y0
        s_end = x1 if axis == "y_const" else y1
        for sa, sb, oz0, oz1 in ops:
            sa_c = max(cur, min(s_end, sa))
            sb_c = max(sa_c, min(s_end, sb))
            if sa_c > cur + 0.05:
                if axis == "y_const":
                    vis[wall_mat].add_box(cur, sa_c, y0, y1, z0, z1, uv_scale=0.25)
                    vis[wainscot_mat].add_box(cur, sa_c, y0 - 0.01, y1 + 0.01, z0, min(z1, z0 + 1.15), uv_scale=0.35)
                    col[wall_mat].add_box(cur, sa_c, y0, y1, z0, z1)
                else:
                    vis[wall_mat].add_box(x0, x1, cur, sa_c, z0, z1, uv_scale=0.25)
                    vis[wainscot_mat].add_box(x0 - 0.01, x1 + 0.01, cur, sa_c, z0, min(z1, z0 + 1.15), uv_scale=0.35)
                    col[wall_mat].add_box(x0, x1, cur, sa_c, z0, z1)
            if oz0 > z0 + 0.05:
                if axis == "y_const":
                    vis[wall_mat].add_box(sa_c, sb_c, y0, y1, z0, oz0, uv_scale=0.25)
                    col[wall_mat].add_box(sa_c, sb_c, y0, y1, z0, oz0)
                else:
                    vis[wall_mat].add_box(x0, x1, sa_c, sb_c, z0, oz0, uv_scale=0.25)
                    col[wall_mat].add_box(x0, x1, sa_c, sb_c, z0, oz0)
            if oz1 < z1 - 0.05:
                if axis == "y_const":
                    vis[wall_mat].add_box(sa_c, sb_c, y0, y1, oz1, z1, uv_scale=0.25)
                    col[wall_mat].add_box(sa_c, sb_c, y0, y1, oz1, z1)
                else:
                    vis[wall_mat].add_box(x0, x1, sa_c, sb_c, oz1, z1, uv_scale=0.25)
                    col[wall_mat].add_box(x0, x1, sa_c, sb_c, oz1, z1)
            cur = sb_c
        if s_end > cur + 0.05:
            if axis == "y_const":
                vis[wall_mat].add_box(cur, s_end, y0, y1, z0, z1, uv_scale=0.25)
                vis[wainscot_mat].add_box(cur, s_end, y0 - 0.01, y1 + 0.01, z0, min(z1, z0 + 1.15), uv_scale=0.35)
                col[wall_mat].add_box(cur, s_end, y0, y1, z0, z1)
            else:
                vis[wall_mat].add_box(x0, x1, cur, s_end, z0, z1, uv_scale=0.25)
                vis[wainscot_mat].add_box(x0 - 0.01, x1 + 0.01, cur, s_end, z0, min(z1, z0 + 1.15), uv_scale=0.35)
                col[wall_mat].add_box(x0, x1, cur, s_end, z0, z1)

    # Collect portal opening bounding intervals
    all_portals_raw: list[tuple[float, float, float, float, float, float]] = []
    for p in portals:
        cs = p["corners"]
        pxs = [c[0] for c in cs]
        pys = [c[1] for c in cs]
        pzs = [c[2] for c in cs]
        all_portals_raw.append((min(pxs), max(pxs), min(pys), max(pys), min(pzs), max(pzs)))
    if extra_ext_openings:
        for e in extra_ext_openings:
            all_portals_raw.append((e["x0"], e["x1"], e["y0"], e["y1"], e["z0"], e["z1"]))

    for rm in rooms:
        x0, x1 = rm["x_min"], rm["x_max"]
        y0, y1 = rm["y_min"], rm["y_max"]
        z0, z1 = rm["z_min"], rm["z_max"]
        f_mat = rm.get("floor_mat", floor_mat)
        # Floor slab (top surface EXACT at z0 so Check 08 hits Z=0.000m!)
        vis[f_mat].add_box(x0, x1, y0, y1, z0 - 0.16, z0, uv_scale=0.35)
        col[f_mat].add_box(x0, x1, y0, y1, z0 - 0.16, z0)
        # Coffered ceiling + glowing light fixture panels down center
        vis[ceiling_mat].add_box(x0, x1, y0, y1, z1, z1 + 0.18, uv_scale=0.35)
        col[ceiling_mat].add_box(x0, x1, y0, y1, z1, z1 + 0.18)
        lx0, lx1 = 0.5 * (x0 + x1) - min(1.4, (x1 - x0) * 0.25), 0.5 * (x0 + x1) + min(1.4, (x1 - x0) * 0.25)
        ly0, ly1 = 0.5 * (y0 + y1) - min(1.4, (y1 - y0) * 0.25), 0.5 * (y0 + y1) + min(1.4, (y1 - y0) * 0.25)
        vis["atsg_lantern_emis"].add_quad((lx0, ly0, z1 - 0.01), (lx0, ly1, z1 - 0.01), (lx1, ly1, z1 - 0.01), (lx1, ly0, z1 - 0.01), u_len=1.0, v_len=1.0, uv_scale=1.0)

        # Match portals touching each wall face of this room
        def _ops_for_y(yw: float) -> list[tuple[float, float, float, float]]:
            res = []
            for px0, px1, py0, py1, pz0, pz1 in all_portals_raw:
                if py0 <= yw + 0.65 and py1 >= yw - 0.65 and px1 > x0 and px0 < x1:
                    res.append((px0, px1, pz0, pz1))
            return res

        def _ops_for_x(xw: float) -> list[tuple[float, float, float, float]]:
            res = []
            for px0, px1, py0, py1, pz0, pz1 in all_portals_raw:
                if px0 <= xw + 0.65 and px1 >= xw - 0.65 and py1 > y0 and py0 < y1:
                    res.append((py0, py1, pz0, pz1))
            return res

        _carve_wall(x0, x1, y0 - 0.5 * wall_t, y0 + 0.5 * wall_t, z0, z1, "y_const", _ops_for_y(y0))
        _carve_wall(x0, x1, y1 - 0.5 * wall_t, y1 + 0.5 * wall_t, z0, z1, "y_const", _ops_for_y(y1))
        _carve_wall(x0 - 0.5 * wall_t, x0 + 0.5 * wall_t, y0, y1, z0, z1, "x_const", _ops_for_x(x0))
        _carve_wall(x1 - 0.5 * wall_t, x1 + 0.5 * wall_t, y0, y1, z0, z1, "x_const", _ops_for_x(x1))

    if interior_furnish_fn is not None:
        interior_furnish_fn(vis, col)
    return vis, col


def render_matching_angle_rage(
    ydr_path: Path,
    ytd_path: Path,
    out_png: Path,
    az_el: str = "25:12",
    facing: str = "prop",
    size: str = "960x720",
    bg: str = "#cfe0f0",
) -> bool:
    """Render a clean specific-angle view via `rage screenshot` on light sky backdrop."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        tmp_rpf = tmp / "view.rpf"
        view_dir = tmp / "out"
        view_dir.mkdir()
        cr = subprocess.run([str(RAGE_EXE), "--no-update-check", "create", str(ydr_path.parent), "-o", str(tmp_rpf)], capture_output=True, text=True)
        if cr.returncode != 0:
            return False
        cmd = [
            str(RAGE_EXE),
            "--no-update-check",
            "screenshot",
            "--no-index",
            str(tmp_rpf),
            ydr_path.name,
            "-o",
            str(view_dir),
            "--ytd",
            ytd_path.name,
            "--views",
            az_el,
            "--facing",
            facing,
            "--size",
            size,
            "--background",
            bg,
            "--vertex-colors",
            "--json",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        imgs = sorted(view_dir.glob("*.png"))
        if imgs and res.returncode == 0:
            shutil.copy2(imgs[0], out_png)
            return True
    return False


def build_facade_comparison_sheet(
    ref_image_path: Path,
    render_image_path: Path,
    out_path: Path,
    title: str,
    subtitle: str,
) -> Path:
    """Create side-by-side Verified Reference Photograph vs Rendered Asset comparison sheet."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ref = Image.open(ref_image_path).convert("RGB")
    ren = Image.open(render_image_path).convert("RGB")
    panel_w, panel_h = 720, 540

    def _fit(im: Image.Image) -> Image.Image:
        copy = im.copy()
        copy.thumbnail((panel_w, panel_h), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (panel_w, panel_h), (28, 32, 38))
        canvas.paste(copy, ((panel_w - copy.width) // 2, (panel_h - copy.height) // 2))
        return canvas

    sheet = Image.new("RGB", (panel_w * 2 + 30, panel_h + 90), (20, 24, 30))
    drw = ImageDraw.Draw(sheet)
    drw.text((16, 14), title, fill=(245, 248, 255))
    drw.text((16, 36), subtitle, fill=(175, 198, 224))
    sheet.paste(_fit(ref), (10, 65))
    sheet.paste(_fit(ren), (panel_w + 20, 65))
    drw.text((22, panel_h + 68), f"VERIFIED REFERENCE: {ref_image_path.name}", fill=(255, 220, 110))
    drw.text((panel_w + 32, panel_h + 68), f"COMPILED 3D ASSET (.ydr + .ytd via rage.exe): {render_image_path.name}", fill=(120, 240, 170))
    sheet.save(out_path)
    return out_path


def stage_compile_and_validate_bin(
    target_spec: dict[str, Any],
    rec: dict[str, Any],
    ext_hd: dict[str, ArchMeshBucket],
    ext_lod1: dict[str, ArchMeshBucket],
    ext_lod2: dict[str, ArchMeshBucket],
    ext_col: dict[str, ArchMeshBucket],
    shell_vis: dict[str, ArchMeshBucket],
    shell_col: dict[str, ArchMeshBucket],
    mlo_plan: dict[str, Any],
    foundation_drop_m: float,
    provenance_summary: dict[str, Any],
    ref_photo_path: Path,
    comparison_az_el: str,
    comp_facing: str = "prop",
    grade_tests: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compile a single St. George BIN into isolated staging, run unmodified 17-check validator, RAGE renders, and outputs."""
    bbin = target_spec["nyc_bin"]
    stem = target_spec["stem"]
    slug = target_spec["slug"]
    stage_dir = BUILD_DIR / f"stage_bin_{bbin}"
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stream_dir = stage_dir / "stream"
    cwxml_dir = stage_dir / "cwxml"
    stream_dir.mkdir(parents=True, exist_ok=True)
    cwxml_dir.mkdir(parents=True, exist_ok=True)

    wx, wy, wz = float(rec["fivem_x"]), float(rec["fivem_y"]), float(rec["fivem_z"])
    hdg = float(rec["orientation_deg"])

    # 1. Compile YTD + drawables + collisions
    ytd_path = build_stgeorge_ytd(stream_dir, cwxml_dir, SHARED_YTD_NAME)
    hd_path, bmin, bmax, hd_tris = build_stgeorge_ydr(f"{stem}_ext_hd", ext_hd, stream_dir, cwxml_dir)
    _, _, _, lod1_tris = build_stgeorge_ydr(f"{stem}_ext_lod1", ext_lod1, stream_dir, cwxml_dir)
    _, _, _, lod2_tris = build_stgeorge_ydr(f"{stem}_ext_lod2", ext_lod2, stream_dir, cwxml_dir)
    _, ext_col_tris = build_stgeorge_ybn(
        f"{stem}_ext_col",
        ext_col,
        stream_dir,
        cwxml_dir,
        world_offset=(wx, wy, wz),
        heading_deg_ccw=hdg,
        room_id=0,
    )
    _, _, _, int_tris = build_stgeorge_ydr(f"{stem}_int_shell", shell_vis, stream_dir, cwxml_dir, daylight_ao=(214, 214, 214, 255))
    _, int_col_tris = build_stgeorge_ybn(f"{stem}_mlo_col", shell_col, stream_dir, cwxml_dir, room_id=1)

    # Export GLB preview alongside build
    export_stgeorge_glb(ext_hd, stage_dir / f"{stem}_ext_hd.glb")
    export_stgeorge_glb(shell_vis, stage_dir / f"{stem}_int_shell.glb")

    # 2. MLO YTYP + YMAP + YMF + fxmanifest
    mlo_info = write_native_mlo_ytyp_and_ymap(
        stream_dir,
        mlo_name=stem,
        shell_drawable_name=f"{stem}_int_shell",
        ext_drawable_name=f"{stem}_ext_hd",
        ext_lod1_name=f"{stem}_ext_lod1",
        ext_lod2_name=f"{stem}_ext_lod2",
        ytd_name=SHARED_YTD_NAME,
        ext_col_name=f"{stem}_ext_col",
        world_pos=(wx, wy, wz),
        heading_deg_ccw=hdg,
        ext_bbox_min=bmin,
        ext_bbox_max=bmax,
        mlo_plan=mlo_plan,
        interior_props=[],  # Self-contained bespoke courtroom/civic furniture in int_shell
    )
    ymf_res = generate_manifest_ymf(stream_dir)
    fx_lines = [
        "fx_version 'cerulean'",
        "game 'gta5'",
        "",
        "name 'atlas_stgeorge'",
        f"description 'Project Atlas St. George staged BIN {bbin} ({target_spec['address']})'",
        "version '1.0.0'",
        "",
        "this_is_a_map 'yes'",
        "",
        "files {",
        f"    'stream/{stem}.ytyp',",
        "    'stream/*.ydr',",
        "    'stream/*.ytd',",
        "    'stream/*.ybn',",
        "    'stream/*.ymap',",
        "    'stream/_manifest.ymf',",
        "}",
        "",
        f"data_file 'DLC_ITYP_REQUEST' 'stream/{stem}.ytyp'",
    ]
    (stage_dir / "fxmanifest.lua").write_text("\n".join(fx_lines) + "\n", encoding="utf-8")

    # Save build_metadata.json inside staging (required by atlas_foundation.validator!)
    meta = {
        "nyc_bin": bbin,
        "slug": slug,
        "address": target_spec["address"],
        "official_name": target_spec["official_name"],
        "world_anchor_fivem_xyz": [wx, wy, wz],
        "heading_deg_ccw": hdg,
        "foundation_drop_m": float(foundation_drop_m),
        "ext_bbox_min_local": list(bmin),
        "ext_bbox_max_local": list(bmax),
        "mlo_plan": mlo_plan,
        "mlo_info": mlo_info,
        "provenance": provenance_summary,
        "floor_plan": target_spec["floor_plan"],
        "v32_placeholder": {
            "ymap": target_spec["v32_ymap"],
            "archetype": target_spec["v32_archetype"],
            "guid": target_spec["v32_guid"],
        },
        "stats": {
            "ext_hd_tris": hd_tris,
            "ext_lod1_tris": lod1_tris,
            "ext_lod2_tris": lod2_tris,
            "ext_col_tris": ext_col_tris,
            "int_shell_tris": int_tris,
            "int_col_tris": int_col_tris,
        },
        "ymf": ymf_res,
    }
    (stage_dir / "build_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # 3. Unmodified 17-Check Validator!
    val = validate_building_resource(
        resource_dir=stage_dir,
        gpkg_path=COMMISSIONED_GPKG_PATH,
        expected_worktree="atlas-stgeorge",
        expected_prefix=RESOURCE_PREFIX,
        nyc_bin=bbin,
    )

    # 3b. Multi-Grade Entrance & Floor Walkability Raycast Verification (ext_col + mlo_col)
    ext_ybn_p = stream_dir / f"{stem}_ext_col.ybn"
    int_ybn_p = stream_dir / f"{stem}_mlo_col.ybn"
    frame = BuildingFrame(wx, wy, wz, hdg)
    grade_results = verify_walkability_rays(ext_ybn_p, int_ybn_p, frame, grade_tests or [])
    meta["grade_walk_tests"] = grade_results
    (stage_dir / "build_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # 4. RAGE 6-view renders (exterior + interior shell) + Footprint Overlay + Facade Comparison
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ext_grid_png = REPORTS_DIR / f"render_{bbin}_ext_grid.png"
    int_grid_png = REPORTS_DIR / f"render_{bbin}_int_grid.png"
    r_ext = render_3d_preview_with_rage(hd_path, ext_grid_png, ytd_path=ytd_path)
    r_int = render_3d_preview_with_rage(stream_dir / f"{stem}_int_shell.ydr", int_grid_png, ytd_path=ytd_path)

    overlay_png = REPORTS_DIR / f"overlay_{bbin}_{slug}.png"
    render_footprint_mesh_overlay(COMMISSIONED_GPKG_PATH, bbin, meta, overlay_png)

    match_render_png = REPORTS_DIR / f"render_{bbin}_match.png"
    render_matching_angle_rage(hd_path, ytd_path, match_render_png, az_el=comparison_az_el, facing=comp_facing)
    comp_png = REPORTS_DIR / f"facade_comp_{bbin}_{slug}.png"
    if ref_photo_path.exists() and match_render_png.exists():
        build_facade_comparison_sheet(
            ref_photo_path,
            match_render_png,
            comp_png,
            title=f"{target_spec['target_id']} | BIN {bbin} - {target_spec['address']}",
            subtitle=f"{target_spec['official_name']} | Camera az:el={comparison_az_el} ({comp_facing}) | 17-Check={val['passed_checks']}/{val['total_checks']}",
        )

    # 5. Asset Record Markdown
    _write_asset_record_md(target_spec, rec, meta, val, comp_png, overlay_png, ext_grid_png, int_grid_png)

    return {
        "stage_dir": str(stage_dir),
        "validation": val,
        "rage_ext": r_ext,
        "rage_int": r_int,
        "grade_walk_tests": grade_results,
        "facade_comp_png": str(comp_png),
        "overlay_png": str(overlay_png),
        "ext_grid_png": str(ext_grid_png),
        "int_grid_png": str(int_grid_png),
        "meta": meta,
    }


def verify_walkability_rays(
    ext_ybn: Path,
    int_ybn: Path,
    frame: BuildingFrame,
    tests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Verify horizontal doorway clearance and vertical floor/ramp hits across multiple street grades."""
    ext_tris = _load_ybn_triangles(ext_ybn)
    int_tris = _load_ybn_triangles(int_ybn)
    results = []
    for t in tests:
        kind = t["kind"]
        if kind == "doorway":
            p0_w = np.array(blender_local_to_fivem(*t["p_out_local"], frame), dtype=np.float64)
            p1_w = np.array(blender_local_to_fivem(*t["p_in_local"], frame), dtype=np.float64)
            vec = p1_w - p0_w
            dist = float(np.linalg.norm(vec))
            rdir = vec / max(dist, 1e-6)
            hits = sum(1 for tri in ext_tris if (h := _ray_hits_triangle(p0_w, rdir, tri)) is not None and h < dist)
            # Also verify no blocking int_shell wall across doorway
            p0_l = np.array(t["p_out_local"], dtype=np.float64)
            p1_l = np.array(t["p_in_local"], dtype=np.float64)
            v_l = p1_l - p0_l
            d_l = float(np.linalg.norm(v_l))
            u_l = v_l / max(d_l, 1e-6)
            int_hits = sum(1 for tri in int_tris if (h := _ray_hits_triangle(p0_l, u_l, tri)) is not None and h < d_l)
            ok = (hits == 0 and int_hits == 0)
            results.append({"name": t["name"], "kind": kind, "passed": ok, "ext_hits": hits, "int_hits": int_hits})
        elif kind == "floor_z":
            target_space = t.get("space", "mlo")
            if target_space == "ext":
                ro = np.array(blender_local_to_fivem(t["x"], t["y"], t["z_start"], frame), dtype=np.float64)
                tris = ext_tris
                base_z = frame.origin_z + t["z_start"]
                exp_abs_z = frame.origin_z + t["expected_z"]
            else:
                ro = np.array([t["x"], t["y"], t["z_start"]], dtype=np.float64)
                tris = int_tris
                base_z = t["z_start"]
                exp_abs_z = t["expected_z"]
            rd = np.array([0.0, 0.0, -1.0], dtype=np.float64)
            best_z = None
            for tri in tris:
                h = _ray_hits_triangle(ro, rd, tri)
                if h is not None:
                    z_hit = base_z - h
                    if best_z is None or z_hit > best_z:
                        best_z = z_hit
            tol = t.get("tol", 0.25)
            ok = best_z is not None and abs(best_z - exp_abs_z) <= tol
            got_rel = (best_z - frame.origin_z) if (best_z is not None and target_space == "ext") else best_z
            results.append({"name": t["name"], "kind": kind, "passed": ok, "got_z": round(got_rel, 3) if got_rel is not None else None, "expected_z": round(t["expected_z"], 3)})
    return results


def update_task_ledger(
    nyc_bin: str,
    status: str,
    stage_str: str,
    asset_rec_name: str,
    comp_name: str,
    commit_str: str,
    next_action: str,
    log_entry: str,
) -> None:
    """Update a building row and append an entry in `reports/atlas-stgeorge/TASK_LEDGER.md`."""
    ledger_p = REPORTS_DIR / "TASK_LEDGER.md"
    if not ledger_p.exists():
        return
    txt = ledger_p.read_text(encoding="utf-8")
    out_lines = []
    for line in txt.splitlines():
        if line.startswith("|") and f"`{nyc_bin}`" in line:
            parts = [p.strip() for p in line.split("|")]
            # ['', Order, Target ID, BIN, Building, Status, Stage, AssetRec, Comp, Commit, Next, '']
            if len(parts) >= 11:
                parts[5] = f"`{status}`"
                parts[6] = stage_str
                parts[7] = asset_rec_name
                parts[8] = comp_name
                parts[9] = commit_str
                parts[10] = next_action
                line = "| " + " | ".join(parts[1:-1]) + " |"
        out_lines.append(line)
    utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out_lines.append(f"- `{utc}`: {log_entry}")
    ledger_p.write_text("\n".join(out_lines) + "\n", encoding="utf-8")


def _write_asset_record_md(
    target_spec: dict[str, Any],
    rec: dict[str, Any],
    meta: dict[str, Any],
    val: dict[str, Any],
    comp_png: Path,
    overlay_png: Path,
    ext_grid_png: Path,
    int_grid_png: Path,
) -> None:
    bbin = target_spec["nyc_bin"]
    slug = target_spec["slug"]
    mlo = meta["mlo_plan"]
    prov = meta["provenance"]
    st = meta["stats"]

    lines = [
        f"# Asset Record — {target_spec['target_id']} | BIN `{bbin}` | `{target_spec['address']}`",
        "",
        f"- **Official Name**: {target_spec['official_name']} ({target_spec['year_built']})",
        f"- **BBL**: `{target_spec['bbl']}` | **Canonical Frame Anchor FiveM**: `{meta['world_anchor_fivem_xyz']}` | **Yaw CCW**: `{meta['heading_deg_ccw']:.3f}°`",
        f"- **Reversible V3.2 Placeholder Record**: `{target_spec['v32_ymap']}` | index `{target_spec['v32_idx']}` | archetype `{target_spec['v32_archetype']}` | GUID `{target_spec['v32_guid']}`",
        f"- **Validator Gate (`atlas_foundation.validator`)**: **`{val['passed_checks']}/{val['total_checks']} PASSED` (`all_passed={val['all_passed']}`)**",
        "- **Runtime Playtest**: Pending (single-PC hardware rule prevents concurrent live FiveM client).",
        "",
        "## Geometry, Collision & LOD Budgets",
        f"- Exterior HD (`{target_spec['stem']}_ext_hd.ydr`): `{st['ext_hd_tris']}` tris | bbox `{meta['ext_bbox_min_local']}` .. `{meta['ext_bbox_max_local']}`",
        f"- Exterior LOD1 (`_ext_lod1.ydr`): `{st['ext_lod1_tris']}` tris (`dist=650 m`) | LOD2 (`_ext_lod2.ydr`): `{st['ext_lod2_tris']}` tris (`dist=1800 m`)",
        f"- Exterior Collision (`_ext_col.ybn`): `{st['ext_col_tris']}` tris (`BVH`, doorway portal carved cleanly)",
        f"- MLO Interior (`_int_shell.ydr`): `{st['int_shell_tris']}` tris | MLO Collision (`_mlo_col.ybn`): `{st['int_col_tris']}` tris (`RoomID=0` pruned, entity `0` attached to all rooms)",
        "",
        "## Floor-by-Floor Playable Tracking",
        "| Floor | Label | Tracking Status |",
        "|---|---|---|",
    ]
    for fp in target_spec["floor_plan"]:
        lines.append(f"| Floor {fp['floor']} | {fp['label']} | `{fp['status']}` |")

    lines.extend([
        "",
        "## MLO Rooms & Portals",
        f"- **Check 07 Doorway**: `{mlo['exterior_doorway_local']}`",
        "| Room Idx | Name | Local Bounds `(X, Y, Z)` |",
        "|---|---|---|",
    ])
    for r in mlo["rooms"]:
        lines.append(f"| {r['room_index']} | `{r['name']}` | X=`[{r['x_min']:.2f}, {r['x_max']:.2f}]`, Y=`[{r['y_min']:.2f}, {r['y_max']:.2f}]`, Z=`[{r['z_min']:.2f}, {r['z_max']:.2f}]` |")

    lines.extend([
        "",
        "## Provenance Separation (`verified_measured` vs `inferred` vs `fictionalized_playable`)",
        f"- **Verified Measured**: {prov['verified_measured']}",
        f"- **Inferred Architectural**: {prov['inferred']}",
        f"- **Fictionalized Playable Interior**: {prov['fictionalized_playable']}",
        f"- **Sidewalk-to-Lobby Grade Transition**: {prov['grade_transition']}",
        "",
        "## 17-Check Breakdown",
        "| Check | Pass | Detail |",
        "|---|---|---|",
    ])
    for cname, cres in val["checks"].items():
        mark = "PASS" if cres.get("passed") else "FAIL"
        lines.append(f"| `{cname}` | **{mark}** | {cres.get('detail', '')} |")

    lines.extend([
        "",
        "## Sidewalk-to-Lobby Grade & Walkability Raycasts",
        "| Check Name | Type | Pass | Details |",
        "|---|---|---|---|",
    ])
    for gw in meta.get("grade_walk_tests", []):
        gmark = "PASS" if gw["passed"] else "FAIL"
        lines.append(f"| `{gw['name']}` | `{gw['kind']}` | **{gmark}** | `{ {k:v for k,v in gw.items() if k not in ('name','kind','passed')} }` |")

    lines.extend([
        "",
        "## Generated Visual Evidence",
        f"- Facade Comparison: `{comp_png.name}`",
        f"- Footprint & MLO Overlay: `{overlay_png.name}`",
        f"- RAGE Exterior 6-View Grid: `{ext_grid_png.name}`",
        f"- RAGE Interior 6-View Grid: `{int_grid_png.name}`",
    ])
    (REPORTS_DIR / f"asset_record_{bbin}_{slug}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
