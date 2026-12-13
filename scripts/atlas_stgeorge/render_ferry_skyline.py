"""Day & Night St. George Skyline Comparison Renderer looking WSW from the Staten Island Ferry Terminal approach."""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

from atlas_foundation.building_db import FULL_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import BuildingFrame, blender_local_to_fivem, epsg32118_to_fivem, sample_dem_elevation_m
from atlas_foundation.asset_pipeline import ArchMeshBucket
from scripts.atlas_stgeorge import REPORTS_DIR
from scripts.atlas_stgeorge.arch_helpers import triangulate_2d
from scripts.atlas_stgeorge.registry import SCRATCH_DIR
from scripts.atlas_stgeorge.stgeorge_materials import STGEORGE_MATERIALS
from scripts.atlas_stgeorge.bldg_18_richmond import build_18_richmond
from scripts.atlas_stgeorge.bldg_100_richmond import build_100_richmond
from scripts.atlas_stgeorge.bldg_26_central import build_26_central_courthouse, build_54_central_garage
from scripts.atlas_stgeorge.bldg_130_stuyvesant import build_130_stuyvesant
from scripts.atlas_stgeorge.bldg_10_borough_hall import build_10_borough_hall


def _collect_world_mesh() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Assemble world-space triangles `(v0, v1, v2)`, base RGB, and emissive flags across all 6 BINs + DEM terrain + Ferry reference."""
    tri_list: list[np.ndarray] = []
    col_list: list[np.ndarray] = []
    emis_list: list[np.ndarray] = []

    builders = [
        build_18_richmond,
        build_100_richmond,
        build_26_central_courthouse,
        build_54_central_garage,
        build_130_stuyvesant,
        build_10_borough_hall,
    ]
    for fn in builders:
        data = fn(run_gate=False)
        rec = data["rec"]
        frame = BuildingFrame(float(rec["fivem_x"]), float(rec["fivem_y"]), float(rec["fivem_z"]), float(rec["orientation_deg"]))
        rad = math.radians(frame.yaw_ccw_deg)
        c_r, s_r = math.cos(rad), math.sin(rad)
        ox, oy, oz = frame.origin_x, frame.origin_y, frame.origin_z

        ext_hd: dict[str, ArchMeshBucket] = data["ext_hd"]
        for mname, bkt in ext_hd.items():
            if not bkt.faces:
                continue
            v_loc = np.asarray(bkt.verts, dtype=np.float64)
            f_idx = np.asarray(bkt.faces, dtype=np.int32)
            vx, vy, vz = v_loc[:, 0], v_loc[:, 1], v_loc[:, 2]
            wx = ox + (vx * c_r - vy * s_r)
            wy = oy + (vx * s_r + vy * c_r)
            wz = oz + vz
            w_verts = np.column_stack([wx, wy, wz])
            tris = w_verts[f_idx]  # (K, 3, 3)

            spec_m = STGEORGE_MATERIALS.get(mname, {})
            rgb = np.array(spec_m.get("color", (180, 180, 180, 255))[:3], dtype=np.float32) / 255.0
            is_emis = 1.0 if spec_m.get("shader") == "emissive" else 0.0
            tri_list.append(tris)
            col_list.append(np.tile(rgb, (len(tris), 1)))
            emis_list.append(np.full(len(tris), is_emis, dtype=np.float32))

    # Add surrounding Staten Island Ferry Terminal (`BIN 5141706`) untouched low-profile harbor foreground + bluff ground grid
    con = sqlite3.connect(str(FULL_GPKG_PATH))
    con.row_factory = sqlite3.Row
    f_row = con.execute("SELECT geom, height_m, ground_elevation_m FROM buildings WHERE nyc_bin = '5141706'").fetchone()
    con.close()
    if f_row is not None:
        fg = from_gpkg_geom_blob(f_row["geom"])
        polys = list(fg.geoms) if hasattr(fg, "geoms") else [fg]
        z0 = float(f_row["ground_elevation_m"] or 2.5)
        z1 = z0 + min(float(f_row["height_m"] or 11.0), 11.5)
        ft_tris = []
        for p in polys:
            ring = list(p.exterior.coords)
            if not p.exterior.is_ccw:
                ring = list(reversed(ring))
            wpts = [epsg32118_to_fivem(px, py, z0)[:2] for px, py in ring[:-1]]
            for i in range(len(wpts)):
                ax, ay = wpts[i]
                bx, by = wpts[(i + 1) % len(wpts)]
                ft_tris.append([[ax, ay, z0 - 2.0], [bx, by, z0 - 2.0], [bx, by, z1]])
                ft_tris.append([[ax, ay, z0 - 2.0], [bx, by, z1], [ax, ay, z1]])
            p_fivem = Polygon(wpts)
            for a, b, c in triangulate_2d(p_fivem):
                ft_tris.append([[a[0], a[1], z1], [b[0], b[1], z1], [c[0], c[1], z1]])
        if ft_tris:
            ft_arr = np.asarray(ft_tris, dtype=np.float64)
            tri_list.append(ft_arr)
            col_list.append(np.tile(np.array([0.48, 0.52, 0.56], dtype=np.float32), (len(ft_arr), 1)))
            emis_list.append(np.zeros(len(ft_arr), dtype=np.float32))

    # Subdivided Upper Harbor water plane (`Z = -0.05m`) so near-plane culling keeps water up to bottom frame!
    wxs = np.linspace(6100.0, 7450.0, 20)
    wys = np.linspace(6900.0, 8600.0, 20)
    water_tris = []
    for iy in range(len(wys) - 1):
        for ix in range(len(wxs) - 1):
            p00 = [wxs[ix], wys[iy], -0.05]
            p10 = [wxs[ix + 1], wys[iy], -0.05]
            p11 = [wxs[ix + 1], wys[iy + 1], -0.05]
            p01 = [wxs[ix], wys[iy + 1], -0.05]
            water_tris.extend([[p00, p10, p11], [p00, p11, p01]])
    w_arr = np.asarray(water_tris, dtype=np.float64)
    tri_list.append(w_arr)
    col_list.append(np.tile(np.array([0.12, 0.25, 0.39], dtype=np.float32), (len(w_arr), 1)))
    emis_list.append(np.zeros(len(w_arr), dtype=np.float32))

    # Coarse terrain mesh across St. George waterfront -> hillside bluff (FiveM coords -> epsg32118 via offset!)
    # Note: epsg32118_to_fivem(287000, 45200) -> (0,0), so FiveM (wx, wy) + (287000, 45200) = EPSG:32118!
    nx_g, ny_g = 36, 36
    gxs = np.linspace(6360.0, 6950.0, nx_g)
    gys = np.linspace(7300.0, 8050.0, ny_g)
    gz = np.zeros((ny_g, nx_g), dtype=np.float64)
    for iy, wy_g in enumerate(gys):
        for ix, wx_g in enumerate(gxs):
            de = sample_dem_elevation_m(287000.0 + wx_g, 45200.0 + wy_g)
            gz[iy, ix] = max(0.0, float(de)) if de is not None else 2.0

    t_tris = []
    t_cols = []
    for iy in range(ny_g - 1):
        for ix in range(nx_g - 1):
            p00 = [gxs[ix], gys[iy], gz[iy, ix] - 0.35]
            p10 = [gxs[ix + 1], gys[iy], gz[iy, ix + 1] - 0.35]
            p11 = [gxs[ix + 1], gys[iy + 1], gz[iy + 1, ix + 1] - 0.35]
            p01 = [gxs[ix], gys[iy + 1], gz[iy + 1, ix] - 0.35]
            t_tris.extend([[p00, p10, p11], [p00, p11, p01]])
            avg_z = 0.25 * (p00[2] + p10[2] + p11[2] + p01[2])
            if avg_z < 1.2:
                c = [0.14, 0.28, 0.42]  # Upper NY Bay Harbor water
            elif wx_g > 6630 and avg_z < 8.5:
                c = [0.36, 0.38, 0.40]  # Waterfront tarmac / ferry slip
            else:
                c = [0.28, 0.35, 0.25]  # St. George landscaped bluff hillside
            t_cols.extend([c, c])
    t_arr = np.asarray(t_tris, dtype=np.float64)
    tri_list.append(t_arr)
    col_list.append(np.asarray(t_cols, dtype=np.float32))
    emis_list.append(np.zeros(len(t_arr), dtype=np.float32))

    return np.vstack(tri_list), np.vstack(col_list), np.concatenate(emis_list)


def render_perspective_scene(
    tris: np.ndarray,
    base_colors: np.ndarray,
    emis_flags: np.ndarray,
    cam_pos: tuple[float, float, float],
    target_pos: tuple[float, float, float],
    fov_deg: float = 42.0,
    width: int = 960,
    height: int = 540,
    night: bool = False,
) -> Image.Image:
    """Fast vectorized CPU z-buffer perspective renderer for multi-building day/night comparison."""
    eye = np.array(cam_pos, dtype=np.float64)
    tgt = np.array(target_pos, dtype=np.float64)
    fwd = tgt - eye
    fwd /= np.linalg.norm(fwd)
    up_w = np.array([0.0, 0.0, 1.0])
    right = np.cross(fwd, up_w)
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)

    f = 0.5 * height / math.tan(math.radians(fov_deg * 0.5))
    cx_img, cy_img = 0.5 * width, 0.5 * height

    # Sky background vertical gradient
    img_arr = np.zeros((height, width, 3), dtype=np.float32)
    ys_grad = np.linspace(0.0, 1.0, height)[:, None, None]
    if not night:
        top_sky = np.array([0.36, 0.58, 0.86], dtype=np.float32)
        bot_sky = np.array([0.78, 0.87, 0.96], dtype=np.float32)
        sun_dir = np.array([0.58, 0.42, 0.69], dtype=np.float64)  # Bright NE/E afternoon sun illuminating ferry-facing facades!
        ambient = 0.42
        sun_col = np.array([1.0, 0.97, 0.90], dtype=np.float32)
    else:
        top_sky = np.array([0.03, 0.05, 0.11], dtype=np.float32)
        bot_sky = np.array([0.09, 0.13, 0.24], dtype=np.float32)
        sun_dir = np.array([0.45, 0.35, 0.82], dtype=np.float64)  # Cool silvery moonlight
        ambient = 0.16
        sun_col = np.array([0.34, 0.42, 0.64], dtype=np.float32)
    img_arr[:, :, :] = top_sky * (1.0 - ys_grad) + bot_sky * ys_grad
    zbuf = np.full((height, width), 1e12, dtype=np.float32)

    # Transform all vertices to camera space (`x_cam = right, y_cam = up, z_cam = fwd`)
    pts = tris.reshape(-1, 3) - eye[None, :]
    xc = pts @ right
    yc = pts @ up
    zc = pts @ fwd
    cam_tris = np.stack([xc, yc, zc], axis=1).reshape(-1, 3, 3)

    # Filter triangles in front of near plane z >= 3.0m
    min_z = cam_tris[:, :, 2].min(axis=1)
    valid = min_z > 3.0
    cam_tris = cam_tris[valid]
    w_tris = tris[valid]
    cols_v = base_colors[valid]
    emis_v = emis_flags[valid]

    # Compute face normals and lighting
    e1 = w_tris[:, 1] - w_tris[:, 0]
    e2 = w_tris[:, 2] - w_tris[:, 0]
    fn = np.cross(e1, e2)
    fn_len = np.linalg.norm(fn, axis=1, keepdims=True)
    fn /= np.maximum(fn_len, 1e-8)

    # Project screen coordinates
    z0, z1, z2 = cam_tris[:, 0, 2], cam_tris[:, 1, 2], cam_tris[:, 2, 2]
    sx0 = cx_img + cam_tris[:, 0, 0] / z0 * f
    sy0 = cy_img - cam_tris[:, 0, 1] / z0 * f
    sx1 = cx_img + cam_tris[:, 1, 0] / z1 * f
    sy1 = cy_img - cam_tris[:, 1, 1] / z1 * f
    sx2 = cx_img + cam_tris[:, 2, 0] / z2 * f
    sy2 = cy_img - cam_tris[:, 2, 1] / z2 * f

    # Compute lit color per triangle (double-sided abs dot for safety + crisp architectural directional contrast)
    ndotl = np.abs(fn @ sun_dir)
    lit_cols = cols_v * (ambient + 0.68 * ndotl[:, None] * sun_col[None, :])
    if night:
        # Make emissive clock dials and illuminated windows glow warmly!
        is_em = emis_v > 0.5
        lit_cols[is_em] = np.clip(cols_v[is_em] * 1.45 + np.array([0.25, 0.18, 0.05]), 0.0, 1.0)
    fog_t = np.clip((cam_tris[:, :, 2].mean(axis=1) - 180.0) / 850.0, 0.0, 0.35)[:, None]
    fog_c = (np.array([0.74, 0.84, 0.94], dtype=np.float32) if not night else np.array([0.07, 0.11, 0.21], dtype=np.float32))[None, :]
    lit_cols = np.clip(lit_cols * (1.0 - fog_t) + fog_c * fog_t, 0.0, 1.0)
    # Emissives cut through fog at night!
    if night:
        is_em = emis_v > 0.5
        lit_cols[is_em] = np.array([1.0, 0.88, 0.52], dtype=np.float32)

    # Sort back-to-front isn't strictly required because we use zbuf, just rasterize bounding boxes cleanly
    min_x = np.maximum(0, np.floor(np.minimum(sx0, np.minimum(sx1, sx2))).astype(np.int32))
    max_x = np.minimum(width - 1, np.ceil(np.maximum(sx0, np.maximum(sx1, sx2))).astype(np.int32))
    min_y = np.maximum(0, np.floor(np.minimum(sy0, np.minimum(sy1, sy2))).astype(np.int32))
    max_y = np.minimum(height - 1, np.ceil(np.maximum(sy0, np.maximum(sy1, sy2))).astype(np.int32))

    area = (sx1 - sx0) * (sy2 - sy0) - (sy1 - sy0) * (sx2 - sx0)
    vis = (np.abs(area) > 0.15) & (max_x >= min_x) & (max_y >= min_y)

    for idx in np.where(vis)[0]:
        x0, x1 = int(min_x[idx]), int(max_x[idx])
        y0, y1 = int(min_y[idx]), int(max_y[idx])
        ar = float(area[idx])
        ax, ay = float(sx0[idx]), float(sy0[idx])
        bx, by = float(sx1[idx]), float(sy1[idx])
        cx_t, cy_t = float(sx2[idx]), float(sy2[idx])

        px = np.arange(x0, x1 + 1, dtype=np.float32)[None, :] + 0.5
        py = np.arange(y0, y1 + 1, dtype=np.float32)[:, None] + 0.5

        w0 = ((bx - px) * (cy_t - py) - (by - py) * (cx_t - px)) / ar
        w1 = ((cx_t - px) * (ay - py) - (cy_t - py) * (ax - px)) / ar
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not np.any(inside):
            continue
        depth = w0 * float(z0[idx]) + w1 * float(z1[idx]) + w2 * float(z2[idx])
        sub_z = zbuf[y0 : y1 + 1, x0 : x1 + 1]
        upd = inside & (depth < sub_z)
        if np.any(upd):
            sub_z[upd] = depth[upd]
            sub_img = img_arr[y0 : y1 + 1, x0 : x1 + 1]
            sub_img[upd] = lit_cols[idx]

    return Image.fromarray(np.clip(img_arr * 255.0, 0, 255).astype(np.uint8), "RGB")


def generate_ferry_skyline_comparison() -> dict[str, str]:
    tris, cols, emis = _collect_world_mesh()
    print(f"Loaded combined world scene: {len(tris)} triangles.")

    # View 1: Classic Staten Island Ferry Harbor Approach (matching St._George_from_Staten_Island_Ferry_7231533884.jpg!)
    cam_harbor = (7160.0, 7830.0, 28.0)
    tgt_civic = (6505.0, 7675.0, 32.0)
    day_harbor = render_perspective_scene(tris, cols, emis, cam_harbor, tgt_civic, fov_deg=42.0, width=960, height=520, night=False)
    night_harbor = render_perspective_scene(tris, cols, emis, cam_harbor, tgt_civic, fov_deg=42.0, width=960, height=520, night=True)

    # View 2: Terminal Plaza Street-Level Approach looking WSW toward Borough Hall + 18 + 130 + 26 Central
    cam_plaza = (6770.0, 7735.0, 23.0)
    tgt_plaza = (6515.0, 7645.0, 33.0)
    day_plaza = render_perspective_scene(tris, cols, emis, cam_plaza, tgt_plaza, fov_deg=48.0, width=960, height=520, night=False)
    night_plaza = render_perspective_scene(tris, cols, emis, cam_plaza, tgt_plaza, fov_deg=48.0, width=960, height=520, night=True)

    # Composite 3-panel Harbour Comparison Sheet + 2-panel Terminal Plaza Day/Night Sheet
    ref_ferry_p = SCRATCH_DIR / "licensed_views" / "St._George_from_Staten_Island_Ferry_7231533884.jpg"
    day_path = REPORTS_DIR / "ferry_approach_day_skyline.png"
    night_path = REPORTS_DIR / "ferry_approach_night_skyline.png"
    day_harbor.save(day_path)
    night_harbor.save(night_path)

    pw, ph = 820, 444
    sheet = Image.new("RGB", (pw * 2 + 30, ph * 2 + 125), (16, 20, 26))
    d = ImageDraw.Draw(sheet)
    d.text((16, 14), "PROJECT ATLAS ST. GEORGE CIVIC DISTRICT - DAY & NIGHT SKYLINE FROM STATEN ISLAND FERRY APPROACH", fill=(242, 246, 255))
    d.text((16, 36), "Ferry Terminal BIN 5141706 (untouched in foreground) | 10 Borough Hall Clock Tower, 18 Copper Roof, 130 Tower, 26 Central & 100 Family Court", fill=(165, 195, 230))

    if ref_ferry_p.exists():
        ref_im = Image.open(ref_ferry_p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        sheet.paste(ref_im, (10, 68))
        d.text((18, 68 + ph + 4), "REF: St. George from Staten Island Ferry (Wikimedia CC BY-SA 2.0, 2012-05-07)", fill=(255, 220, 110))

    sheet.paste(day_harbor.resize((pw, ph), Image.Resampling.LANCZOS), (pw + 20, 68))
    d.text((pw + 28, 68 + ph + 4), "3D DAYLIGHT SKYLINE: Ferry Harbor Approach (206m clearance from Ferry Terminal)", fill=(130, 240, 175))

    sheet.paste(night_harbor.resize((pw, ph), Image.Resampling.LANCZOS), (10, 68 + ph + 32))
    d.text((18, 68 + 2 * ph + 36), "3D NIGHT SKYLINE: Illuminated Borough Hall Clock Tower & Civic Windows", fill=(255, 210, 120))

    sheet.paste(night_plaza.resize((pw, ph), Image.Resampling.LANCZOS), (pw + 20, 68 + ph + 32))
    d.text((pw + 28, 68 + 2 * ph + 36), "3D NIGHT TERMINAL PLAZA: Looking WSW toward Borough Hall, 18 Richmond & 130 Tower", fill=(255, 210, 120))

    sheet_out = REPORTS_DIR / "ferry_approach_day_night_comparison.png"
    sheet.save(sheet_out)

    day_plaza.save(REPORTS_DIR / "terminal_plaza_day_view.png")
    print(f"Saved day/night ferry skyline sheet -> {sheet_out}")
    return {
        "day_harbor": str(day_path),
        "night_harbor": str(night_path),
        "comparison_sheet": str(sheet_out),
    }


if __name__ == "__main__":
    generate_ferry_skyline_comparison()
