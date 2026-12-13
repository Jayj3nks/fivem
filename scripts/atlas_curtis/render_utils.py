"""Fast software z-buffered perspective & orthographic 3D renderer (pure NumPy + PIL) for Curtis Campus renders."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from scripts.atlas_curtis.campus_spec import CampusTransform
from scripts.atlas_curtis.gothic_modules import CampusMeshBuilder
from scripts.atlas_curtis.textures import CURTIS_MATERIALS


def render_cg_perspective(
    builders: Iterable[CampusMeshBuilder],
    ct: CampusTransform,
    eye_cg: tuple[float, float, float],
    target_cg: tuple[float, float, float],
    out_png: Path,
    width: int = 1200,
    height: int = 800,
    fov_deg: float = 52.0,
    title: str = "",
    sun_dir: tuple[float, float, float] = (0.58, -0.35, 0.73),
    sky_rgb: tuple[int, int, int] = (178, 208, 236),
) -> Path:
    """Render z-buffered sunlit perspective view of CampusMeshBuilder objects in CampusGrid coordinates."""
    eye = np.asarray(eye_cg, dtype=np.float64)
    tgt = np.asarray(target_cg, dtype=np.float64)
    fwd = tgt - eye
    fwd /= max(np.linalg.norm(fwd), 1e-8)
    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    if abs(np.dot(fwd, world_up)) > 0.995:
        world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    right = np.cross(fwd, world_up)
    right /= max(np.linalg.norm(right), 1e-8)
    up = np.cross(right, fwd)

    sun = np.asarray(sun_dir, dtype=np.float64)
    sun /= max(np.linalg.norm(sun), 1e-8)

    f_len = (height * 0.5) / math.tan(math.radians(fov_deg * 0.5))
    cx0, cy0 = width * 0.5, height * 0.5

    # Initialize gradient sky & z-buffer
    y_grad = np.linspace(0.0, 1.0, height)[:, None]
    sky = np.zeros((height, width, 3), dtype=np.uint8)
    sky[:, :, 0] = np.clip(sky_rgb[0] + (1.0 - y_grad) * 28, 0, 255)
    sky[:, :, 1] = np.clip(sky_rgb[1] + (1.0 - y_grad) * 24, 0, 255)
    sky[:, :, 2] = np.clip(sky_rgb[2] + (1.0 - y_grad) * 14, 0, 255)
    img_buf = sky
    z_buf = np.full((height, width), 1e9, dtype=np.float32)

    # Collect & convert triangles
    for mb in builders:
        for mat_name, b in mb.vis.items():
            if not b.faces:
                continue
            base_col = np.array(CURTIS_MATERIALS[mat_name]["color"][:3], dtype=np.float32)
            verts_cg = np.array([(*ct.bf_to_cg_xy(vx, vy), vz) for vx, vy, vz in b.verts], dtype=np.float64)
            faces = np.asarray(b.faces, dtype=np.int32)
            # Vectorized transform to camera space
            rel = verts_cg - eye
            cam_z = rel @ fwd
            cam_x = rel @ right
            cam_y = rel @ up

            p0 = verts_cg[faces[:, 0]]
            p1 = verts_cg[faces[:, 1]]
            p2 = verts_cg[faces[:, 2]]
            e1 = p1 - p0
            e2 = p2 - p0
            norms = np.cross(e1, e2)
            n_len = np.linalg.norm(norms, axis=1, keepdims=True)
            valid = n_len[:, 0] > 1e-7
            norms = np.divide(norms, np.maximum(n_len, 1e-8))
            # Directional sunlit diffuse + sky ambient fill
            ndotl = np.clip(norms @ sun, 0.0, 1.0)
            hemi = 0.5 + 0.5 * norms[:, 2]
            shade = 0.34 + 0.16 * hemi + 0.50 * ndotl

            cz0, cz1, cz2 = cam_z[faces[:, 0]], cam_z[faces[:, 1]], cam_z[faces[:, 2]]
            in_front = (cz0 > 0.35) & (cz1 > 0.35) & (cz2 > 0.35) & valid
            # Backface cull against view vector (normal dot cam_to_tri < 0)
            view_v = ((p0 + p1 + p2) / 3.0) - eye
            front_facing = np.sum(norms * view_v, axis=1) < 0.0
            keep_idx = np.flatnonzero(in_front & front_facing)

            sx0 = cx0 + f_len * (cam_x[faces[keep_idx, 0]] / cz0[keep_idx])
            sy0 = cy0 - f_len * (cam_y[faces[keep_idx, 0]] / cz0[keep_idx])
            sx1 = cx0 + f_len * (cam_x[faces[keep_idx, 1]] / cz1[keep_idx])
            sy1 = cy0 - f_len * (cam_y[faces[keep_idx, 1]] / cz1[keep_idx])
            sx2 = cx0 + f_len * (cam_x[faces[keep_idx, 2]] / cz2[keep_idx])
            sy2 = cy0 - f_len * (cam_y[faces[keep_idx, 2]] / cz2[keep_idx])

            for k_i, ti in enumerate(keep_idx):
                x0, y0, d0 = sx0[k_i], sy0[k_i], cz0[ti]
                x1, y1, d1 = sx1[k_i], sy1[k_i], cz1[ti]
                x2, y2, d2 = sx2[k_i], sy2[k_i], cz2[ti]
                minx = max(0, int(math.floor(min(x0, x1, x2))))
                maxx = min(width - 1, int(math.ceil(max(x0, x1, x2))))
                miny = max(0, int(math.floor(min(y0, y1, y2))))
                maxy = min(height - 1, int(math.ceil(max(y0, y1, y2))))
                if minx > maxx or miny > maxy:
                    continue
                area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
                if abs(area) < 0.25:
                    continue
                xs = np.arange(minx, maxx + 1, dtype=np.float32)[None, :] + 0.5
                ys = np.arange(miny, maxy + 1, dtype=np.float32)[:, None] + 0.5
                w0 = ((x1 - xs) * (y2 - ys) - (y1 - ys) * (x2 - xs)) / area
                w1 = ((x2 - xs) * (y0 - ys) - (y2 - ys) * (x0 - xs)) / area
                w2 = 1.0 - w0 - w1
                inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
                if not np.any(inside):
                    continue
                inv_z = w0 * (1.0 / d0) + w1 * (1.0 / d1) + w2 * (1.0 / d2)
                depth = np.where(inside, 1.0 / np.maximum(inv_z, 1e-6), 1e9)
                sub_z = z_buf[miny : maxy + 1, minx : maxx + 1]
                pass_z = inside & (depth < sub_z)
                if not np.any(pass_z):
                    continue
                sub_z[pass_z] = depth[pass_z]
                rgb = np.clip(base_col * float(shade[ti]), 0, 255).astype(np.uint8)
                sub_img = img_buf[miny : maxy + 1, minx : maxx + 1]
                sub_img[pass_z] = rgb

    im = Image.fromarray(img_buf)
    if title:
        draw = ImageDraw.Draw(im)
        try:
            font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 18)
        except Exception:
            font = ImageFont.load_default()
        draw.rectangle([0, 0, width, 34], fill=(18, 22, 28))
        draw.text((14, 17), title, fill=(244, 242, 238), font=font, anchor="lm")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_png)
    return out_png


def render_east_elevation_silhouette(
    builders: Iterable[CampusMeshBuilder],
    ct: CampusTransform,
    out_png: Path,
    v_range: tuple[float, float] = (-30.0, 30.0),
    z_range: tuple[float, float] = (-4.0, 32.0),
    width: int = 1280,
    height: int = 720,
    view_from: str = "east",
) -> Path:
    """Orthographic silhouette elevation check with surveyed NAVD88 height guide lines."""
    img = Image.new("RGB", (width, height), (242, 246, 250))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 15)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 13)
    except Exception:
        font = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    pad_l, pad_r, pad_t, pad_b = 70, 30, 52, 54
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b
    h_span, v_span = v_range[1] - v_range[0], z_range[1] - z_range[0]
    scale = min(pw / h_span, ph / v_span)
    ox = pad_l + 0.5 * (pw - h_span * scale)
    oy = pad_t + ph

    def _to_px(h_coord: float, z: float) -> tuple[float, float]:
        return (ox + (h_coord - v_range[0]) * scale, oy - (z - z_range[0]) * scale)

    tris = []
    for mb in builders:
        for mat_name, b in mb.vis.items():
            if not b.faces:
                continue
            base_col = np.array(CURTIS_MATERIALS[mat_name]["color"][:3], dtype=np.float32)
            cg_pts = [(*ct.bf_to_cg_xy(vx, vy), vz) for vx, vy, vz in b.verts]
            for i0, i1, i2 in b.faces:
                p0, p1, p2 = cg_pts[i0], cg_pts[i1], cg_pts[i2]
                e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
                e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
                nx = e1[1] * e2[2] - e1[2] * e2[1]
                ny = e1[2] * e2[0] - e1[0] * e2[2]
                nz = e1[0] * e2[1] - e1[1] * e2[0]
                nl = math.sqrt(nx * nx + ny * ny + nz * nz)
                if nl < 1e-7:
                    continue
                nx /= nl
                ny /= nl
                nz /= nl
                if view_from == "east":
                    if nx < -0.05:
                        continue
                    depth = (p0[0] + p1[0] + p2[0]) / 3.0
                    shade = 0.55 + 0.45 * max(0.0, 0.7 * nx + 0.4 * nz - 0.2 * ny)
                    pts2 = [_to_px(p0[1], p0[2]), _to_px(p1[1], p1[2]), _to_px(p2[1], p2[2])]
                else:
                    if nx > 0.05:
                        continue
                    depth = -(p0[0] + p1[0] + p2[0]) / 3.0
                    shade = 0.55 + 0.45 * max(0.0, -0.7 * nx + 0.4 * nz + 0.2 * ny)
                    pts2 = [_to_px(-p0[1], p0[2]), _to_px(-p1[1], p1[2]), _to_px(-p2[1], p2[2])]
                col = tuple(int(np.clip(c * shade, 0, 255)) for c in base_col)
                tris.append((depth, pts2, col))

    tris.sort(key=lambda t: t[0])  # Back-to-front painter sort
    for _, pts2, col in tris:
        draw.polygon(pts2, fill=col, outline=(40, 44, 52))

    # Overlay measured LoD2 / NAVD88 datum reference lines
    refs = [
        (28.68, "1904 Tower Pinnacles 69.03m (+28.68m)", (185, 28, 28)),
        (27.15, "1904 Tower Crown 67.50m (+27.15m)", (217, 70, 20)),
        (24.11, "1904 Gable Peaks 64.46m (+24.11m)", (4, 120, 87)),
        (18.60, "1904 Main Parapet 58.95m (+18.60m)", (29, 78, 216)),
        (0.00, "Plaza Entry Datum 40.35m (0.00m)", (31, 41, 55)),
    ]
    for z_ref, lbl, rcol in refs:
        _, py = _to_px(v_range[0], z_ref)
        if pad_t <= py <= pad_t + ph:
            draw.line([(pad_l, py), (width - pad_r, py)], fill=rcol, width=2)
            draw.text((pad_l + 6, py - 16), lbl, fill=rcol, font=font_sm)

    draw.rectangle([0, 0, width, 38], fill=(18, 24, 34))
    title = (
        "Curtis High School - Vertical Slice 1 East Facade Silhouette Check (vs LoD2 / LP-1214 Heights)"
        if view_from == "east"
        else "Curtis High School - West Field Elevation Silhouette Check"
    )
    draw.text((16, 19), title, fill=(246, 246, 244), font=font, anchor="lm")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png
