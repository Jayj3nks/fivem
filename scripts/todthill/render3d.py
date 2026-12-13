"""3D Software Perspective Terrain+Building Z-Buffer Renderer & `rage.exe` Diagnostic Helpers for Todt Hill Houses."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
import shapely
from shapely.geometry import Polygon, box, shape
from shapely.ops import transform as shp_transform, unary_union

from atlas_foundation import EXISTING_RAW_GIS_DIR, RAGE_EXE
from atlas_foundation.asset_pipeline import ArchMeshBucket
from atlas_foundation.coords import (
    TILE_SIZE_M,
    BuildingFrame,
    blender_local_to_fivem,
    fivem_to_epsg32118,
    tile_bounds_epsg32118,
    tile_id_from_epsg32118,
    wgs84_to_epsg32118,
)
from scripts.todthill.textures import ATTH_MATERIALS

RAW_TILE_DIR = EXISTING_RAW_GIS_DIR / "tile_011_013"
GENERATED_TILES_DIR = Path(r"C:\Users\Shadow\Desktop\Staten_Island\generated\tiles")


def _load_gis_context(frame: BuildingFrame) -> tuple[Any, Any, Any]:
    """Load Planimetric sidewalk, roadbed, parking unions in EPSG:32118 clipped around the building."""
    cx_f, cy_f, _ = blender_local_to_fivem(0.0, 0.0, 0.0, frame)
    ce, cn, _ = fivem_to_epsg32118(cx_f, cy_f, 0.0)
    clip = box(ce - 95.0, cn - 95.0, ce + 95.0, cn + 95.0)

    def _read_union(fname: str):
        p = RAW_TILE_DIR / fname
        if not p.exists():
            return None
        geoms = []
        for row in json.loads(p.read_text(encoding="utf-8")):
            g = row.get("the_geom")
            if not g:
                continue
            pg = shp_transform(lambda x, y, z=None: wgs84_to_epsg32118(y, x)[:2], shape(g))
            if pg.intersects(clip):
                geoms.append(pg.intersection(clip))
        return unary_union(geoms) if geoms else None

    return _read_union("sidewalk.json"), _read_union("roadbed.json"), _read_union("parking_lots.json")


def _sample_dem_grid_vec(es: np.ndarray, ns: np.ndarray) -> np.ndarray:
    """Vectorized bilinear sample of tile_011_013 `elevation_m.npy` (fast numpy lookup)."""
    tid = tile_id_from_epsg32118(float(es.flat[0]), float(ns.flat[0]))
    npy_path = GENERATED_TILES_DIR / tid / "terrain" / "elevation_m.npy"
    arr = np.load(str(npy_path), mmap_mode="r")
    min_e, _, _, max_n = tile_bounds_epsg32118(tid)
    rows, cols = arr.shape
    fx = np.clip((es - min_e) / TILE_SIZE_M * (cols - 1), 0.0, cols - 1.0)
    fy = np.clip((max_n - ns) / TILE_SIZE_M * (rows - 1), 0.0, rows - 1.0)
    c0 = np.floor(fx).astype(np.int32)
    r0 = np.floor(fy).astype(np.int32)
    c1 = np.minimum(c0 + 1, cols - 1)
    r1 = np.minimum(r0 + 1, rows - 1)
    dx = fx - c0
    dy = fy - r0
    return (
        arr[r0, c0] * (1.0 - dx) * (1.0 - dy)
        + arr[r0, c1] * dx * (1.0 - dy)
        + arr[r1, c0] * (1.0 - dx) * dy
        + arr[r1, c1] * dx * dy
    ).astype(np.float32)


def build_terrain_triangles_local(
    frame: BuildingFrame,
    z_f1: float,
    half_x: float = 58.0,
    half_y: float = 46.0,
    step_m: float = 1.5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return `(v0, v1, v2, colors_rgb)` terrain mesh in building-local meters relative to `z_f1`."""
    xs = np.arange(-half_x, half_x + 0.01, step_m, dtype=np.float32)
    ys = np.arange(-half_y, half_y + 0.01, step_m, dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)  # (ny, nx)
    flat_x = gx.ravel()
    flat_y = gy.ravel()

    # Convert local grid to EPSG:32118 in one matrix transform
    ang = math.radians(frame.yaw_ccw_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    fx = frame.origin_x + ca * flat_x - sa * flat_y
    fy = frame.origin_y + sa * flat_x + ca * flat_y
    # Offset between FiveM world and EPSG:32118 computed once at centroid
    e0, n0, _ = fivem_to_epsg32118(frame.origin_x, frame.origin_y, 0.0)
    e1, n1, _ = fivem_to_epsg32118(frame.origin_x + 100.0, frame.origin_y, 0.0)
    # Use exact vectorized FiveM->EPSG:32118 linear map on local tile (error < 0.1mm across 100m!)
    de_dfx = (e1 - e0) / 100.0
    dn_dfx = (n1 - n0) / 100.0
    e2, n2, _ = fivem_to_epsg32118(frame.origin_x, frame.origin_y + 100.0, 0.0)
    de_dfy = (e2 - e0) / 100.0
    dn_dfy = (n2 - n0) / 100.0
    dx_f = fx - frame.origin_x
    dy_f = fy - frame.origin_y
    es = e0 + de_dfx * dx_f + de_dfy * dy_f
    ns = n0 + dn_dfx * dx_f + dn_dfy * dy_f

    gz = (_sample_dem_grid_vec(es, ns) - float(z_f1)).reshape(gx.shape)

    # Triangle grid indices (CCW upward normal)
    ny, nx = gx.shape
    verts = np.stack([gx, gy, gz], axis=-1).reshape(-1, 3)  # (ny*nx, 3)
    rr, cc = np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing="ij")
    i00 = (rr * nx + cc).ravel()
    i10 = (rr * nx + (cc + 1)).ravel()
    i01 = ((rr + 1) * nx + cc).ravel()
    i11 = ((rr + 1) * nx + (cc + 1)).ravel()
    tris_idx = np.concatenate(
        [np.stack([i00, i10, i11], axis=1), np.stack([i00, i11, i01], axis=1)],
        axis=0,
    )
    tri_pts = verts[tris_idx]  # (Nt, 3, 3)

    # Color terrain triangles by Planimetric surface (lawn / sidewalk / roadbed / parking)
    tri_cx = tri_pts[:, :, 0].mean(axis=1)
    tri_cy = tri_pts[:, :, 1].mean(axis=1)
    dx_tc = (ca * tri_cx - sa * tri_cy)
    dy_tc = (sa * tri_cx + ca * tri_cy)
    tc_e = e0 + de_dfx * dx_tc + de_dfy * dy_tc
    tc_n = n0 + dn_dfx * dx_tc + dn_dfy * dy_tc

    sw_u, rd_u, pk_u = _load_gis_context(frame)
    tri_cols = np.full((len(tri_pts), 3), (78, 118, 66), dtype=np.float32)  # Todt Hill sloped grass
    if pk_u is not None and not pk_u.is_empty:
        m = shapely.contains_xy(pk_u, tc_e, tc_n)
        tri_cols[m] = (72, 76, 82)
    if rd_u is not None and not rd_u.is_empty:
        m = shapely.contains_xy(rd_u, tc_e, tc_n)
        tri_cols[m] = (54, 58, 64)
    if sw_u is not None and not sw_u.is_empty:
        m = shapely.contains_xy(sw_u, tc_e, tc_n)
        tri_cols[m] = (182, 180, 172)

    return tri_pts[:, 0, :], tri_pts[:, 1, :], tri_pts[:, 2, :], tri_cols


def _buckets_to_tri_arrays(buckets: dict[str, ArchMeshBucket], skip_transparent: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    v0s, v1s, v2s, cols = [], [], [], []
    for mat, b in buckets.items():
        if skip_transparent and mat == "atth_window_clear":
            continue
        if not b.faces or not b.verts:
            continue
        va = np.asarray(b.verts, dtype=np.float32)
        fa = np.asarray(b.faces, dtype=np.int32)
        rgb = ATTH_MATERIALS.get(mat, {}).get("color", (180, 180, 180, 255))[:3]
        v0s.append(va[fa[:, 0]])
        v1s.append(va[fa[:, 1]])
        v2s.append(va[fa[:, 2]])
        cols.append(np.full((len(fa), 3), rgb, dtype=np.float32))
    if not v0s:
        empty = np.zeros((0, 3), dtype=np.float32)
        return empty, empty, empty, empty
    return np.concatenate(v0s), np.concatenate(v1s), np.concatenate(v2s), np.concatenate(cols)


def render_perspective_zbuffer(
    v0: np.ndarray,
    v1: np.ndarray,
    v2: np.ndarray,
    base_cols: np.ndarray,
    cam_pos: tuple[float, float, float],
    look_at: tuple[float, float, float],
    width: int = 860,
    height: int = 560,
    fov_deg: float = 48.0,
    cull_backfaces: bool = True,
) -> Image.Image:
    """Fast pure-NumPy Z-buffer perspective 3D rasterizer with directional sunlight & sky gradient."""
    cam = np.asarray(cam_pos, dtype=np.float32)
    tgt = np.asarray(look_at, dtype=np.float32)
    fwd = tgt - cam
    fwd = fwd / (np.linalg.norm(fwd) + 1e-8)
    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    right = np.cross(fwd, world_up)
    if np.linalg.norm(right) < 1e-4:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    right = right / np.linalg.norm(right)
    up = np.cross(right, fwd)

    # Sky background gradient
    y_grad = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    sky_top = np.array([128, 174, 224], dtype=np.float32)
    sky_bot = np.array([218, 232, 245], dtype=np.float32)
    cbuf = np.broadcast_to((sky_top * (1.0 - y_grad) + sky_bot * y_grad), (height, width, 3)).copy()
    zbuf = np.full((height, width), np.inf, dtype=np.float32)

    if len(v0) == 0:
        return Image.fromarray(np.clip(cbuf, 0, 255).astype(np.uint8))

    # Surface normals & sunlight shading (in world/local space before cam transform)
    e1 = v1 - v0
    e2 = v2 - v0
    nrm = np.cross(e1, e2)
    nlen = np.linalg.norm(nrm, axis=1, keepdims=True)
    valid = nlen[:, 0] > 1e-6
    nrm = nrm / np.maximum(nlen, 1e-8)

    # Back-face culling relative to camera ray
    centers = (v0 + v1 + v2) / 3.0
    view_dir = cam[None, :] - centers
    if cull_backfaces:
        front_mask = valid & (np.sum(nrm * view_dir, axis=1) > 0.0)
    else:
        front_mask = valid

    # Two-light daylight shading + warm bounce so downhill undersides are legible
    sun_dir = np.array([0.48, -0.52, 0.707], dtype=np.float32)
    sun_dir /= np.linalg.norm(sun_dir)
    fill_dir = np.array([-0.55, 0.65, 0.52], dtype=np.float32)
    fill_dir /= np.linalg.norm(fill_dir)
    ndotl1 = np.maximum(0.0, np.sum(nrm * sun_dir[None, :], axis=1))
    ndotl2 = np.maximum(0.0, np.sum(nrm * fill_dir[None, :], axis=1))
    shade = (0.38 + 0.56 * ndotl1 + 0.18 * ndotl2)[:, None]
    lit_cols = np.clip(base_cols * shade, 0.0, 255.0)

    # Camera space transform (X=right, Y=up, Z=depth forward)
    R = np.stack([right, up, fwd], axis=1)  # (3, 3) columns
    p0 = (v0 - cam[None, :]) @ R
    p1 = (v1 - cam[None, :]) @ R
    p2 = (v2 - cam[None, :]) @ R

    near = 0.6
    in_front = front_mask & (p0[:, 2] > near) & (p1[:, 2] > near) & (p2[:, 2] > near)
    p0, p1, p2, cols = p0[in_front], p1[in_front], p2[in_front], lit_cols[in_front]
    if len(p0) == 0:
        return Image.fromarray(np.clip(cbuf, 0, 255).astype(np.uint8))

    f_len = (height * 0.5) / math.tan(math.radians(fov_deg * 0.5))
    x0 = width * 0.5 + f_len * (p0[:, 0] / p0[:, 2])
    y0 = height * 0.5 - f_len * (p0[:, 1] / p0[:, 2])
    x1 = width * 0.5 + f_len * (p1[:, 0] / p1[:, 2])
    y1 = height * 0.5 - f_len * (p1[:, 1] / p1[:, 2])
    x2 = width * 0.5 + f_len * (p2[:, 0] / p2[:, 2])
    y2 = height * 0.5 - f_len * (p2[:, 1] / p2[:, 2])

    # Viewport frustum cull
    min_x = np.floor(np.minimum(np.minimum(x0, x1), x2)).astype(np.int32)
    max_x = np.ceil(np.maximum(np.maximum(x0, x1), x2)).astype(np.int32)
    min_y = np.floor(np.minimum(np.minimum(y0, y1), y2)).astype(np.int32)
    max_y = np.ceil(np.maximum(np.maximum(y0, y1), y2)).astype(np.int32)
    vis = (max_x >= 0) & (min_x < width) & (max_y >= 0) & (min_y < height)

    # Sort back-to-front or iterate visible triangles with small bbox rasterization
    idx_vis = np.flatnonzero(vis)
    z0, z1, z2 = p0[:, 2], p1[:, 2], p2[:, 2]
    for i in idx_vis:
        bx0 = max(0, int(min_x[i]))
        bx1 = min(width - 1, int(max_x[i]))
        by0 = max(0, int(min_y[i]))
        by1 = min(height - 1, int(max_y[i]))
        if bx1 < bx0 or by1 < by0:
            continue
        ax, ay = x0[i], y0[i]
        bx, by = x1[i], y1[i]
        cx, cy = x2[i], y2[i]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-4:
            continue
        inv_a = 1.0 / area
        xs_px = np.arange(bx0, bx1 + 1, dtype=np.float32)[None, :] + 0.5
        ys_px = np.arange(by0, by1 + 1, dtype=np.float32)[:, None] + 0.5
        w0 = ((bx - xs_px) * (cy - ys_px) - (by - ys_px) * (cx - xs_px)) * inv_a
        w1 = ((cx - xs_px) * (ay - ys_px) - (cy - ys_px) * (ax - xs_px)) * inv_a
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not np.any(inside):
            continue
        # Perspective-correct depth via inverse Z interpolation
        inv_z = w0 / z0[i] + w1 / z1[i] + w2 / z2[i]
        pz = np.where(inv_z > 1e-6, 1.0 / np.maximum(inv_z, 1e-6), np.inf)
        sub_z = zbuf[by0 : by1 + 1, bx0 : bx1 + 1]
        hit = inside & (pz < sub_z)
        if np.any(hit):
            sub_z[hit] = pz[hit]
            sub_c = cbuf[by0 : by1 + 1, bx0 : bx1 + 1]
            sub_c[hit] = cols[i]

    return Image.fromarray(np.clip(cbuf, 0, 255).astype(np.uint8))


def render_uphill_downhill_views(
    spec: dict[str, Any],
    rec: dict[str, Any],
    frame: BuildingFrame,
    vis_buckets: dict[str, ArchMeshBucket],
    mlo_plan: dict[str, Any],
    out_dir: Path,
    vis_int_buckets: dict[str, ArchMeshBucket] | None = None,
) -> dict[str, str]:
    """Render Uphill, Downhill, Courtyard Entrance Close-Up, and Aerial Oblique 3D PNGs + 2x2 sheet."""
    out_dir.mkdir(parents=True, exist_ok=True)
    z_f1 = float(spec["level1_floor_z_m"])
    tv0, tv1, tv2, tcols = build_terrain_triangles_local(frame, z_f1)
    bv0, bv1, bv2, bcols = _buckets_to_tri_arrays(vis_buckets, skip_transparent=True)
    parts_v0, parts_v1, parts_v2, parts_c = [tv0, bv0], [tv1, bv1], [tv2, bv2], [tcols, bcols]
    if vis_int_buckets:
        iv0, iv1, iv2, icols = _buckets_to_tri_arrays(vis_int_buckets, skip_transparent=True)
        parts_v0.append(iv0)
        parts_v1.append(iv1)
        parts_v2.append(iv2)
        parts_c.append(icols)
    v0 = np.concatenate(parts_v0, axis=0)
    v1 = np.concatenate(parts_v1, axis=0)
    v2 = np.concatenate(parts_v2, axis=0)
    cols = np.concatenate(parts_c, axis=0)

    me = rec["measured_elevations"]
    min_lx, min_ly = me["min_corner_local_xy"]
    max_lx, max_ly = me["max_corner_local_xy"]

    def _outward_cam(lx: float, ly: float, dist: float, z_rel: float) -> tuple[float, float, float]:
        r = max(1.0, math.hypot(lx, ly))
        return (lx + dist * (lx / r), ly + dist * (ly / r), z_rel)

    # 1. Downhill Corner / Exposed Plinth View (cam outside min_corner looking up-slope toward corner + base)
    down_cam = _outward_cam(min_lx, min_ly, 22.0, (me["min_corner_dem_z_m"] - z_f1) + 4.5)
    down_tgt = (min_lx * 0.65, min_ly * 0.65, 2.2)

    # 2. Uphill Corner View (cam outside max_corner looking down-slope toward brick base + grade)
    up_cam = _outward_cam(max_lx, max_ly, 22.0, (me["max_corner_dem_z_m"] - z_f1) + 5.0)
    up_tgt = (max_lx * 0.65, max_ly * 0.65, 2.5)

    # 3. Courtyard Entrance Close-Up (facing entrance side / ramps / steps / canopies / B7 annex)
    sgn = int(spec["entrance_sign_y"])
    wdoor = mlo_plan["exterior_doorway_local"]
    ent_cam = (wdoor["center_x"] - 8.5, wdoor["y_face"] + sgn * 16.5, 4.2)
    ent_tgt = (0.0, wdoor["y_face"], 2.4)
    if spec.get("has_senior_annex"):
        # For B7, capture Senior Center Annex on -Y AND the main courtyard!
        ent_cam = (-14.5, -24.5, 4.0)
        ent_tgt = (0.0, -7.0, 1.5)

    # 4. Overall 3/4 Isometric Aerial View (from downhill side so full facade + bulkheads + slope read clearly)
    sx = 1.0 if min_lx >= 0 else -1.0
    sy = 1.0 if min_ly >= 0 else -1.0
    iso_cam = (sx * 54.0, sy * 44.0, 28.0)
    iso_tgt = (0.0, 0.0, 7.5)

    specs = [
        ("downhill", down_cam, down_tgt, f"DOWNHILL GRADE VIEW ({spec['slug']}): Min DEM {me['min_corner_dem_z_m']:.2f}m -> F1 {z_f1:.2f}m (Exposed Plinth {me['max_exposed_plinth_m']:.2f}m)"),
        ("uphill", up_cam, up_tgt, f"UPHILL GRADE VIEW ({spec['slug']}): Max DEM {me['max_corner_dem_z_m']:.2f}m -> F1 {z_f1:.2f}m (Grade Diff {me['grade_difference_m']:.2f}m)"),
        ("entrance", ent_cam, ent_tgt, f"COURTYARD ENTRANCE / RAMP / ANNEX TRANSITION ({spec['addresses_res']})"),
        ("aerial_iso", iso_cam, iso_tgt, f"DOUBLE-CROSS AERIAL OBLIQUE: 6F + Twin LoD2 Bulkheads on LiDAR Hillside"),
    ]

    paths: dict[str, str] = {}
    panels: list[Image.Image] = []
    for tag, cp, tp, caption in specs:
        im = render_perspective_zbuffer(v0, v1, v2, cols, cp, tp, width=800, height=520, fov_deg=48.0, cull_backfaces=True)
        dr = ImageDraw.Draw(im)
        dr.rectangle((0, 0, 800, 26), fill=(18, 22, 28))
        dr.text((10, 6), caption, fill=(240, 245, 250))
        out_p = out_dir / f"{spec['slug']}_{tag}_3d.png"
        im.save(out_p)
        paths[tag] = str(out_p)
        panels.append(im)

    sheet = Image.new("RGB", (1620, 1080), (14, 18, 24))
    sdraw = ImageDraw.Draw(sheet)
    sdraw.text((18, 10), f"TODT HILL HOUSES — BLDG {spec['building_num']} (BIN {spec['nyc_bin']}) | Slope {me['ground_slope_pct']:.3f}% | dZ {me['grade_difference_m']:.3f}m | F1 Datum {z_f1:.2f}m", fill=(255, 225, 110))
    coords = [(10, 36), (810, 36), (10, 560), (810, 560)]
    for im, (px, py) in zip(panels, coords):
        sheet.paste(im, (px, py))
    sheet_p = out_dir / f"{spec['slug']}_grade_views_sheet.png"
    sheet.save(sheet_p)
    paths["sheet"] = str(sheet_p)
    return paths


def run_rage_diagnostic_renders(
    ydr_ext: Path,
    ydr_int: Path,
    ytd_path: Path,
    ybn_int: Path,
    ytyp_path: Path,
    ymap_milo: Path,
    slug: str,
    out_dir: Path,
    rage_exe: Path = RAGE_EXE,
) -> dict[str, Any]:
    """Run `rage.exe screenshot --cull --vertex-colors --no-index` + `rage.exe plot --labels`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {}

    for label, ydr in (("ext_hd", ydr_ext), ("int_shell", ydr_int)):
        out_grid = out_dir / f"{slug}_{label}_rage_grid.png"
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            view_dir = td_path / "views"
            view_dir.mkdir(parents=True, exist_ok=True)
            tmp_rpf = td_path / "diag.rpf"
            cr = subprocess.run(
                [str(rage_exe), "--no-update-check", "create", str(ydr.parent), "-o", str(tmp_rpf)],
                capture_output=True,
                text=True,
            )
            if cr.returncode != 0 or not tmp_rpf.exists():
                results[label] = {"ok": False, "error": cr.stderr[:300]}
                continue
            cmd = [
                str(rage_exe),
                "--no-update-check",
                "screenshot",
                "--no-index",
                "--cull",
                "--vertex-colors",
                str(tmp_rpf),
                ydr.name,
                "-o",
                str(view_dir),
                "--views",
                "front,back,left,right,top,iso",
                "--grid",
                "--size",
                "800x600",
                "--ytd",
                ytd_path.name,
                "--json",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            cands = sorted(view_dir.glob("*grid*.png")) + sorted(view_dir.glob("*iso*.png")) + sorted(view_dir.glob("*.png"))
            if cands:
                shutil.copy2(cands[0], out_grid)
        parsed = {}
        missing_tex = []
        if res.stdout.strip():
            try:
                parsed = json.loads(res.stdout)
                missing_tex = parsed.get("missing_textures", [])
            except Exception:
                pass
        results[label] = {
            "ok": res.returncode == 0 and out_grid.exists() and len(missing_tex) == 0,
            "missing_textures": missing_tex,
            "png": str(out_grid),
            "stderr": res.stderr.strip()[:300],
        }

    # Automated `rage.exe plot` MLO top-down verification
    plot_png = out_dir / f"{slug}_rage_mlo_plot.png"
    plot_cmd = [
        str(rage_exe),
        "--no-update-check",
        "plot",
        str(ymap_milo.parent.parent),
        "--ymap",
        str(ymap_milo),
        "--ytyp",
        str(ytyp_path),
        "--ybn",
        str(ybn_int),
        "--ydr",
        str(ydr_int),
        "--labels",
        "--title",
        f"Todt Hill {slug} MLO Plot",
        "-o",
        str(plot_png),
    ]
    pres = subprocess.run(plot_cmd, capture_output=True, text=True)
    results["rage_plot"] = {
        "ok": pres.returncode == 0 and plot_png.exists() and plot_png.stat().st_size > 1000,
        "png": str(plot_png),
        "stderr": pres.stderr.strip()[:300],
    }
    return results
