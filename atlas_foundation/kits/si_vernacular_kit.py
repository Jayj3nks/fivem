"""Project Atlas — Tier 3 Staten Island Vernacular Architectural Kit (`atlas_si_vernacular`).

Builds 8 high-craft modular Staten Island building archetypes (prefix `atvn_`) covering the
91.9% of Staten Island's 114,054 buildings where Los Santos / Southern California GTA V stucco
breaks immersion:
  1. atvn_duplex_brick_vinyl — NYC semi-detached brick + vinyl duplex w/ stoop & gable roof
  2. atvn_high_ranch         — Staten Island split-level "High-Ranch" w/ front garage & overhang
  3. atvn_rowhouse_bow       — Attached red-brick NYC bow-window rowhouse w/ stoop & cornice
  4. atvn_victorian_porch    — North Shore Victorian clapboard home w/ wraparound porch & stone base
  5. atvn_bodega_2st         — 2-story NYC corner brick bodega / mixed-use taxpayer w/ striped awning
  6. atvn_bodega_3st         — 3-story NYC Bay St / Victory Blvd brick storefront + iron fire escape
  7. atvn_apt_prewar_5st     — 5-story Prewar NYC red-brick apartment block w/ arched entry & bulkhead
  8. atvn_strip_plaza        — 3-bay Hylan Blvd / Richmond Ave retail strip plaza w/ mansard roof

Engine Guarantees:
  - Multi-LOD (`HIGH`, `MEDIUM`, `LOW`) compiled inside every `.ydr`
  - Embedded local-space simplified BVH collision inside `AssetDrawable.bounds` (rotates/scales 1:1
    with every placed entity; zero world-origin invisible boxes, zero extra per-instance `.ybn` files)
  - Deep `-3.5 m` foundation skirt below `Z=0` so buildings NEVER float on Staten Island hillsides
  - Shared compressed `atvn_si_vernacular.ytd` leveraging verified local CC0 PBR brick, lap siding,
    asphalt roof shingles, and concrete normals + crisp NYC windows, doors, awnings & signage
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.asset_pipeline import PH_BRICK, PH_CONCRETE, PH_GLASS, PH_METAL, PH_WOOD
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    generate_manifest_ymf,
    render_3d_preview_with_rage,
    validate_rsc7_with_rage,
)
from atlas_foundation.kits.mesh_kit_core import (
    KitMeshSet,
    MaterialSpec,
    compile_kit_ytd,
    export_kit_drawable,
    load_cc0_texture,
    make_contact_sheet,
    write_kit_fxmanifest,
    write_kit_ytyp,
)

RESOURCE_NAME = "atlas_si_vernacular"
YTD_NAME = "atvn_si_vernacular"
YTYP_NAME = "atvn_si_vernacular"

VERN_MATERIALS: dict[str, MaterialSpec] = {
    "brick_red": MaterialSpec("brick_red", "atvn_brick_red_d", "atvn_brick_n", "atvn_flat_s", PH_BRICK, 0.85, 0.16, 18.0, (158, 78, 58, 255)),
    "brick_buff": MaterialSpec("brick_buff", "atvn_brick_buff_d", "atvn_brick_n", "atvn_flat_s", PH_BRICK, 0.85, 0.18, 20.0, (182, 146, 108, 255)),
    "siding_cream": MaterialSpec("siding_cream", "atvn_siding_cream_d", "atvn_siding_n", "atvn_flat_s", PH_WOOD, 0.75, 0.22, 22.0, (216, 212, 198, 255)),
    "siding_blue": MaterialSpec("siding_blue", "atvn_siding_blue_d", "atvn_siding_n", "atvn_flat_s", PH_WOOD, 0.75, 0.22, 22.0, (148, 168, 182, 255)),
    "shingle_roof": MaterialSpec("shingle_roof", "atvn_shingle_d", "atvn_shingle_n", "atvn_flat_s", PH_CONCRETE, 0.85, 0.16, 16.0, (74, 72, 70, 255)),
    "roof_flat": MaterialSpec("roof_flat", "atvn_roof_flat_d", "atvn_flat_n", "atvn_flat_s", PH_CONCRETE, 0.50, 0.14, 14.0, (66, 68, 72, 255)),
    "limestone": MaterialSpec("limestone", "atvn_limestone_d", "atvn_concrete_n", "atvn_flat_s", PH_CONCRETE, 0.65, 0.20, 20.0, (194, 188, 176, 255)),
    "stone_base": MaterialSpec("stone_base", "atvn_stone_base_d", "atvn_concrete_n", "atvn_flat_s", PH_CONCRETE, 0.80, 0.16, 16.0, (124, 122, 118, 255)),
    "trim_white": MaterialSpec("trim_white", "atvn_trim_white_d", "atvn_flat_n", "atvn_flat_s", PH_WOOD, 0.30, 0.28, 26.0, (238, 236, 230, 255)),
    "iron_black": MaterialSpec("iron_black", "atvn_iron_black_d", "atvn_flat_n", "atvn_metal_s", PH_METAL, 0.35, 0.48, 38.0, (38, 42, 48, 255)),
    "win_res": MaterialSpec("win_res", "atvn_win_res_d", "atvn_flat_n", "atvn_glass_s", PH_GLASS, 0.20, 0.75, 58.0, (48, 66, 84, 255)),
    "storefront": MaterialSpec("storefront", "atvn_storefront_d", "atvn_flat_n", "atvn_glass_s", PH_GLASS, 0.20, 0.78, 60.0, (54, 76, 94, 255)),
    "door_entry": MaterialSpec("door_entry", "atvn_door_entry_d", "atvn_flat_n", "atvn_flat_s", PH_WOOD, 0.40, 0.30, 24.0, (92, 48, 36, 255)),
    "garage_door": MaterialSpec("garage_door", "atvn_garage_d", "atvn_flat_n", "atvn_metal_s", PH_METAL, 0.45, 0.36, 28.0, (224, 224, 220, 255)),
    "awning_deli": MaterialSpec("awning_deli", "atvn_awning_deli_d", "atvn_flat_n", "atvn_flat_s", PH_CONCRETE, 0.45, 0.15, 16.0, (198, 40, 36, 255)),
    "plaza_sign": MaterialSpec("plaza_sign", "atvn_plaza_sign_d", "atvn_flat_n", "atvn_glass_s", PH_GLASS, 0.20, 0.65, 48.0, (32, 62, 114, 255)),
    "shutter_gate": MaterialSpec("shutter_gate", "atvn_shutter_d", "atvn_flat_n", "atvn_metal_s", PH_METAL, 0.65, 0.44, 32.0, (144, 148, 154, 255)),
}


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("arialbd.ttf", size)
    except Exception:
        return ImageFont.load_default()


def _tint_image(img: Image.Image, mult_rgb: tuple[float, float, float]) -> Image.Image:
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    arr[:, :, 0] *= mult_rgb[0]
    arr[:, :, 1] *= mult_rgb[1]
    arr[:, :, 2] *= mult_rgb[2]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def _generate_vernacular_textures() -> dict[str, tuple[Image.Image, str]]:
    tex: dict[str, tuple[Image.Image, str]] = {}

    tex["atvn_flat_n"] = (Image.new("RGB", (32, 32), (128, 128, 255)), "BC1_UNORM")
    tex["atvn_flat_s"] = (Image.new("RGB", (32, 32), (42, 68, 52)), "BC1_UNORM")
    tex["atvn_metal_s"] = (Image.new("RGB", (32, 32), (146, 168, 124)), "BC1_UNORM")
    tex["atvn_glass_s"] = (Image.new("RGB", (32, 32), (218, 232, 174)), "BC1_UNORM")

    # Verified CC0 PBR textures (512px for crisp close-up brick, siding, shingles, limestone!)
    brick_raw = load_cc0_texture("brick_wall", "diffuse", 512, (162, 82, 62))
    tex["atvn_brick_red_d"] = (brick_raw, "BC1_UNORM")
    tex["atvn_brick_buff_d"] = (_tint_image(brick_raw, (1.18, 1.38, 1.32)), "BC1_UNORM")
    tex["atvn_brick_n"] = (load_cc0_texture("brick_wall", "normal", 512, (128, 128, 255)), "BC1_UNORM")

    siding_raw = load_cc0_texture("lap_siding", "diffuse", 512, (214, 210, 198))
    # Normalize dark wood CC0 lap_siding luminance into bright Staten Island painted clapboard & light-blue vinyl
    # while keeping real plank grain + CC0 normal map depth!
    s_luma = np.asarray(siding_raw.convert("L"), dtype=np.float32)
    s_norm = (s_luma - float(s_luma.mean())) * 0.45
    def _recolor_siding(base_rgb: tuple[float, float, float]) -> Image.Image:
        out = np.stack([base_rgb[0] + s_norm, base_rgb[1] + s_norm, base_rgb[2] + s_norm], axis=-1)
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
    tex["atvn_siding_cream_d"] = (_recolor_siding((224.0, 218.0, 204.0)), "BC1_UNORM")
    tex["atvn_siding_blue_d"] = (_recolor_siding((162.0, 184.0, 202.0)), "BC1_UNORM")
    tex["atvn_siding_n"] = (load_cc0_texture("lap_siding", "normal", 512, (128, 128, 255)), "BC1_UNORM")

    tex["atvn_shingle_d"] = (load_cc0_texture("roof_shingles", "diffuse", 512, (74, 72, 70)), "BC1_UNORM")
    tex["atvn_shingle_n"] = (load_cc0_texture("roof_shingles", "normal", 512, (128, 128, 255)), "BC1_UNORM")

    conc_raw = load_cc0_texture("sidewalk_concrete", "diffuse", 256, (186, 182, 174))
    tex["atvn_limestone_d"] = (_tint_image(conc_raw, (1.08, 1.05, 0.98)), "BC1_UNORM")
    tex["atvn_stone_base_d"] = (_tint_image(conc_raw, (0.72, 0.71, 0.69)), "BC1_UNORM")
    tex["atvn_concrete_n"] = (load_cc0_texture("sidewalk_concrete", "normal", 256, (128, 128, 255)), "BC1_UNORM")

    tex["atvn_roof_flat_d"] = (Image.new("RGB", (64, 64), (66, 68, 72)), "BC1_UNORM")
    tex["atvn_trim_white_d"] = (Image.new("RGB", (64, 64), (238, 236, 230)), "BC1_UNORM")
    tex["atvn_iron_black_d"] = (Image.new("RGB", (64, 64), (36, 40, 46)), "BC1_UNORM")

    # NYC Residential Double-Hung Window w/ White Trim & Warm Interior Reflection (256x256)
    im = Image.new("RGB", (256, 256), (34, 50, 66))
    d = ImageDraw.Draw(im)
    for y in range(256):
        k = int(22 * (1.0 - y / 256.0))
        d.line((0, y, 255, y), fill=(30 + k, 46 + k, 64 + k))
    # Subtle warm interior venetian blind bands in upper sash
    for y in range(22, 108, 10):
        d.line((22, y, 234, y), fill=(72, 82, 92), width=2)
    d.rectangle((0, 0, 255, 255), outline=(234, 232, 226), width=18)
    d.rectangle((14, 120, 242, 136), fill=(228, 226, 220))
    d.rectangle((124, 14, 132, 242), fill=(216, 214, 208))
    tex["atvn_win_res_d"] = (im, "BC1_UNORM")

    # Ground-Floor NYC Glazed Storefront w/ Transom & Warm Lit Interior (512x256)
    im = Image.new("RGB", (512, 256), (44, 58, 70))
    d = ImageDraw.Draw(im)
    for y in range(256):
        w = int(34 * (y / 256.0))
        d.line((0, y, 511, y), fill=(48 + w, 58 + w, 64 + int(w * 0.5)))
    # Kickplate base + aluminum mullions + glass entry door bay
    d.rectangle((0, 216, 511, 255), fill=(48, 52, 58))
    d.rectangle((0, 0, 511, 14), fill=(52, 56, 62))
    d.rectangle((0, 58, 511, 68), fill=(56, 60, 66))
    for mx in (0, 168, 344, 500):
        d.rectangle((mx, 0, mx + 12, 255), fill=(52, 56, 62))
    # Warm lit signage sticker in display window
    d.rounded_rectangle((34, 96, 142, 148), radius=6, fill=(214, 52, 44), outline=(252, 232, 120), width=3)
    d.text((54, 110), "OPEN", fill=(254, 246, 200), font=_font(26))
    tex["atvn_storefront_d"] = (im, "BC1_UNORM")

    # Residential Entry Door (128x256, 6-panel mahogany/maroon NYC front door w/ brass knob)
    im = Image.new("RGB", (128, 256), (94, 46, 36))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 127, 255), outline=(232, 230, 224), width=10)
    for ry0, ry1 in [(24, 92), (108, 168), (182, 232)]:
        d.rectangle((22, ry0, 58, ry1), outline=(66, 30, 22), width=4)
        d.rectangle((70, ry0, 106, ry1), outline=(66, 30, 22), width=4)
    d.ellipse((98, 134, 110, 146), fill=(218, 184, 88))
    tex["atvn_door_entry_d"] = (im, "BC1_UNORM")

    # Staten Island High-Ranch White Paneled Garage Door (256x256)
    im = Image.new("RGB", (256, 256), (226, 226, 222))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 255, 255), outline=(178, 178, 174), width=6)
    for row in range(4):
        y0 = 10 + row * 60
        d.line((6, y0, 250, y0), fill=(154, 154, 150), width=3)
        for col in range(4):
            x0 = 14 + col * 58
            if row == 0:
                d.rectangle((x0, y0 + 10, x0 + 46, y0 + 44), fill=(46, 62, 76), outline=(194, 194, 190), width=3)
            else:
                d.rectangle((x0, y0 + 10, x0 + 46, y0 + 46), outline=(182, 182, 178), width=3)
    tex["atvn_garage_d"] = (im, "BC1_UNORM")

    # Corner Bodega Striped Awning + Deli Sign (512x256)
    im = Image.new("RGB", (512, 256), (200, 38, 34))
    d = ImageDraw.Draw(im)
    for x in range(0, 512, 64):
        d.rectangle((x, 0, x + 31, 178), fill=(200, 38, 34))
        d.rectangle((x + 32, 0, x + 63, 178), fill=(242, 242, 236))
    d.rectangle((0, 178, 511, 255), fill=(18, 96, 48))
    d.text((22, 196), "DELI • GROCERY • PIZZA", fill=(252, 236, 98), font=_font(36))
    tex["atvn_awning_deli_d"] = (im, "BC1_UNORM")

    # Strip Plaza Signboard (512x128)
    im = Image.new("RGB", (512, 128), (24, 54, 108))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 505, 121), outline=(244, 212, 72), width=6)
    d.text((26, 40), "BAGELS • PIZZA • PHARMACY", fill=(252, 248, 234), font=_font(32))
    tex["atvn_plaza_sign_d"] = (im, "BC1_UNORM")

    # Corrugated Roll-Down Shutter (256x256)
    im = Image.new("RGB", (256, 256), (144, 148, 154))
    d = ImageDraw.Draw(im)
    for y in range(0, 256, 16):
        d.rectangle((0, y, 255, y + 6), fill=(166, 170, 176))
        d.rectangle((0, y + 7, 255, y + 12), fill=(124, 128, 134))
        d.line((0, y + 14, 255, y + 14), fill=(86, 90, 96), width=2)
    tex["atvn_shutter_d"] = (im, "BC1_UNORM")

    return tex


# =============================================================================
# ARCHITECTURAL HELPER PRIMITIVES
# =============================================================================
def _add_gable_roof(
    km: KitMeshSet,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_eave: float,
    ridge_h: float,
    gable_mat: str,
    roof_mat: str = "shingle_roof",
    overhang: float = 0.35,
    ridge_along_y: bool = True,
    lod: int = 0,
) -> None:
    """Add a pitched gable roof + triangular gable end walls."""
    rb = km.bucket(roof_mat, lod)
    gb = km.bucket(gable_mat, lod)
    if ridge_along_y:
        xm = 0.5 * (x0 + x1)
        zr = z_eave + ridge_h
        # Left & right pitched shingle slopes
        rb.add_quad((x0 - overhang, y0 - overhang, z_eave), (xm, y0 - overhang, zr), (xm, y1 + overhang, zr), (x0 - overhang, y1 + overhang, z_eave), uv_scale=0.35)
        rb.add_quad((xm, y0 - overhang, zr), (x1 + overhang, y0 - overhang, z_eave), (x1 + overhang, y1 + overhang, z_eave), (xm, y1 + overhang, zr), uv_scale=0.35)
        # Front (south) & rear (north) gable triangles
        gb.add_tri((x0, y0, z_eave), (x1, y0, z_eave), (xm, y0, zr), uv_scale=0.35)
        gb.add_tri((x1, y1, z_eave), (x0, y1, z_eave), (xm, y1, zr), uv_scale=0.35)
    else:
        ym = 0.5 * (y0 + y1)
        zr = z_eave + ridge_h
        rb.add_quad((x0 - overhang, y0 - overhang, z_eave), (x1 + overhang, y0 - overhang, z_eave), (x1 + overhang, ym, zr), (x0 - overhang, ym, zr), uv_scale=0.35)
        rb.add_quad((x1 + overhang, y1 + overhang, z_eave), (x0 - overhang, y1 + overhang, z_eave), (x0 - overhang, ym, zr), (x1 + overhang, ym, zr), uv_scale=0.35)
        gb.add_tri((x0, y1, z_eave), (x0, y0, z_eave), (x0, ym, zr), uv_scale=0.35)
        gb.add_tri((x1, y0, z_eave), (x1, y1, z_eave), (x1, ym, zr), uv_scale=0.35)


def _add_window_row_south(
    km: KitMeshSet,
    xs: list[float],
    y_face: float,
    z0: float,
    win_w: float = 1.15,
    win_h: float = 1.55,
    add_sills: bool = True,
) -> None:
    hw = win_w * 0.5
    for cx in xs:
        km.bucket("win_res").add_quad(
            (cx - hw, y_face - 0.03, z0),
            (cx + hw, y_face - 0.03, z0),
            (cx + hw, y_face - 0.03, z0 + win_h),
            (cx - hw, y_face - 0.03, z0 + win_h),
            uv_fit=True,
        )
        if add_sills:
            km.bucket("limestone").add_box(cx - hw - 0.08, cx + hw + 0.08, y_face - 0.12, y_face + 0.02, z0 - 0.12, z0)
            km.bucket("limestone").add_box(cx - hw - 0.06, cx + hw + 0.06, y_face - 0.10, y_face + 0.02, z0 + win_h, z0 + win_h + 0.14)


def _add_window_row_north(km: KitMeshSet, xs: list[float], y_face: float, z0: float, win_w: float = 1.15, win_h: float = 1.55) -> None:
    hw = win_w * 0.5
    for cx in xs:
        km.bucket("win_res").add_quad(
            (cx + hw, y_face + 0.03, z0),
            (cx - hw, y_face + 0.03, z0),
            (cx - hw, y_face + 0.03, z0 + win_h),
            (cx + hw, y_face + 0.03, z0 + win_h),
            uv_fit=True,
        )


def _add_window_row_side(km: KitMeshSet, ys: list[float], x_face: float, side: str, z0: float, win_w: float = 1.05, win_h: float = 1.45) -> None:
    hw = win_w * 0.5
    for cy in ys:
        if side == "east":
            km.bucket("win_res").add_quad((x_face + 0.03, cy - hw, z0), (x_face + 0.03, cy + hw, z0), (x_face + 0.03, cy + hw, z0 + win_h), (x_face + 0.03, cy - hw, z0 + win_h), uv_fit=True)
        else:
            km.bucket("win_res").add_quad((x_face - 0.03, cy + hw, z0), (x_face - 0.03, cy - hw, z0), (x_face - 0.03, cy - hw, z0 + win_h), (x_face - 0.03, cy + hw, z0 + win_h), uv_fit=True)


def _add_front_stoop(km: KitMeshSet, cx: float, y_wall: float, w: float, top_z: float, steps: int = 4) -> None:
    hw = w * 0.5
    # Landing + concrete steps descending southward (-Y)
    km.bucket("limestone").add_box(cx - hw, cx + hw, y_wall - 1.25, y_wall, -1.2, top_z)
    for i in range(steps):
        sz = top_z * (1.0 - (i + 1) / float(steps))
        sy0 = y_wall - 1.25 - (i + 1) * 0.30
        sy1 = y_wall - 1.25 - i * 0.30
        km.bucket("limestone").add_box(cx - hw, cx + hw, sy0, sy1, -1.2, max(0.08, sz))
    # Black iron handrails
    y_bot = y_wall - 1.25 - steps * 0.30
    for sx in (cx - hw + 0.05, cx + hw - 0.05):
        km.bucket("iron_black").add_pipe((sx, y_wall, top_z + 0.88), (sx, y_wall - 1.25, top_z + 0.88), 0.025, sides=6)
        km.bucket("iron_black").add_pipe((sx, y_wall - 1.25, top_z + 0.88), (sx, y_bot, 0.88), 0.025, sides=6)
        km.bucket("iron_black").add_pipe((sx, y_bot, 0.0), (sx, y_bot, 0.88), 0.025, sides=6)
        km.bucket("iron_black").add_pipe((sx, y_wall - 1.25, top_z), (sx, y_wall - 1.25, top_z + 0.88), 0.025, sides=6)


# =============================================================================
# 8 STATEN ISLAND VERNACULAR BUILDING ARCHETYPES
# =============================================================================
def _build_duplex_brick_vinyl() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 4.2, 7.0  # 8.4m x 14.0m
    # -3.5m deep hillside stone foundation skirt + brick 1st floor + cream vinyl 2nd floor
    km.bucket("stone_base").add_box(-hw, hw, -hd, hd, -3.5, 0.75)
    km.bucket("brick_red").add_box(-hw, hw, -hd, hd, 0.75, 3.85)
    km.bucket("limestone").add_box(-hw - 0.06, hw + 0.06, -hd - 0.06, hd + 0.06, 3.80, 3.98)
    km.bucket("siding_cream").add_box(-hw, hw, -hd, hd, 3.98, 6.85)
    _add_gable_roof(km, -hw, hw, -hd, hd, 6.85, 2.35, "siding_cream", "shingle_roof", overhang=0.38, ridge_along_y=True)
    # Front projecting bay window + entry door + concrete stoop
    km.bucket("brick_red").add_box(-3.1, -0.3, -hd - 0.55, -hd, 0.75, 3.75)
    km.bucket("siding_cream").add_box(-3.1, -0.3, -hd - 0.55, -hd, 3.98, 6.65)
    km.bucket("trim_white").add_box(-3.2, -0.2, -hd - 0.62, -hd, 6.62, 6.82)
    _add_window_row_south(km, [-1.7], -hd - 0.55, 1.45, win_w=2.0, win_h=1.55)
    _add_window_row_south(km, [-1.7], -hd - 0.55, 4.55, win_w=2.0, win_h=1.50)
    _add_window_row_south(km, [2.0], -hd, 4.55, win_w=1.2, win_h=1.50)
    km.bucket("door_entry").add_quad((1.45, -hd - 0.03, 0.85), (2.55, -hd - 0.03, 0.85), (2.55, -hd - 0.03, 3.05), (1.45, -hd - 0.03, 3.05), uv_fit=True)
    _add_front_stoop(km, 2.0, -hd, 1.85, 0.85, steps=4)
    # Side & rear windows
    _add_window_row_north(km, [-2.2, 0.0, 2.2], hd, 1.55)
    _add_window_row_north(km, [-2.2, 0.0, 2.2], hd, 4.55)
    _add_window_row_side(km, [-4.0, 0.0, 4.0], hw, "east", 1.55)
    _add_window_row_side(km, [-4.0, 0.0, 4.0], hw, "east", 4.55)
    # LOD1 & LOD2
    km.bucket("brick_red", 1).add_box(-hw, hw, -hd, hd, -3.5, 3.9)
    km.bucket("siding_cream", 1).add_box(-hw, hw, -hd, hd, 3.9, 6.85)
    _add_gable_roof(km, -hw, hw, -hd, hd, 6.85, 2.35, "siding_cream", "shingle_roof", overhang=0.2, lod=1)
    km.bucket("siding_cream", 2).add_box(-hw, hw, -hd, hd, -3.5, 7.6)
    # Tight embedded BVH collision (shell + bay + stoop)
    km.col_bucket("brick_red").add_box(-hw, hw, -hd, hd, -3.5, 9.2)
    km.col_bucket("limestone").add_box(1.0, 3.0, -hd - 2.4, -hd, -1.2, 0.88)
    return km


def _build_high_ranch() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 5.1, 5.7  # 10.2m x 11.4m
    # Ground-level brick base (integrated garage on left + entry right) + overhanging 2nd floor
    km.bucket("stone_base").add_box(-hw, hw, -hd, hd, -3.5, 0.15)
    km.bucket("brick_red").add_box(-hw, hw, -hd, hd, 0.15, 2.95)
    km.bucket("siding_blue").add_box(-hw, hw, -hd - 0.45, hd, 2.95, 5.85)
    km.bucket("trim_white").add_box(-hw - 0.1, hw + 0.1, -hd - 0.55, hd + 0.1, 5.78, 5.98)
    _add_gable_roof(km, -hw, hw, -hd - 0.45, hd, 5.95, 2.15, "siding_blue", "shingle_roof", overhang=0.35, ridge_along_y=False)
    # White paneled Staten Island garage door on ground left + entry door right
    km.bucket("garage_door").add_quad((-4.2, -hd - 0.03, 0.15), (-0.6, -hd - 0.03, 0.15), (-0.6, -hd - 0.03, 2.45), (-4.2, -hd - 0.03, 2.45), uv_fit=True)
    km.bucket("door_entry").add_quad((0.8, -hd - 0.03, 0.25), (1.85, -hd - 0.03, 0.25), (1.85, -hd - 0.03, 2.40), (0.8, -hd - 0.03, 2.40), uv_fit=True)
    _add_window_row_south(km, [3.4], -hd, 0.95, win_w=1.5, win_h=1.25)
    # Upper floor picture window + bedrooms
    _add_window_row_south(km, [-2.7], -hd - 0.45, 3.65, win_w=2.6, win_h=1.55)
    _add_window_row_south(km, [1.2, 3.4], -hd - 0.45, 3.65, win_w=1.25, win_h=1.50)
    _add_window_row_north(km, [-3.0, 0.0, 3.0], hd, 3.65)
    _add_window_row_side(km, [-2.0, 2.0], hw, "east", 3.65)
    _add_window_row_side(km, [-2.0, 2.0], -hw, "west", 3.65)
    # LOD1 & LOD2
    km.bucket("brick_red", 1).add_box(-hw, hw, -hd, hd, -3.5, 2.95)
    km.bucket("siding_blue", 1).add_box(-hw, hw, -hd - 0.45, hd, 2.95, 5.95)
    _add_gable_roof(km, -hw, hw, -hd - 0.45, hd, 5.95, 2.15, "siding_blue", "shingle_roof", overhang=0.2, ridge_along_y=False, lod=1)
    km.bucket("siding_blue", 2).add_box(-hw, hw, -hd - 0.45, hd, -3.5, 7.2)
    km.col_bucket("brick_red").add_box(-hw, hw, -hd - 0.45, hd, -3.5, 8.1)
    return km


def _build_rowhouse_bow() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 3.1, 6.8  # 6.2m x 13.6m attached brick townhouse
    km.bucket("stone_base").add_box(-hw, hw, -hd, hd, -3.5, 1.10)
    km.bucket("brick_red").add_box(-hw, hw, -hd, hd, 1.10, 8.10)
    km.bucket("roof_flat").add_box(-hw + 0.25, hw - 0.25, -hd + 0.25, hd - 0.25, 7.75, 7.95)
    # Projecting limestone front cornice + belt course
    km.bucket("limestone").add_box(-hw - 0.05, hw + 0.05, -hd - 0.45, -hd + 0.25, 7.80, 8.35)
    km.bucket("limestone").add_box(-hw - 0.03, hw + 0.03, -hd - 0.12, -hd + 0.1, 4.35, 4.55)
    # Projecting 2-story brick bow bay on left
    km.bucket("brick_red").add_box(-2.65, 0.35, -hd - 0.72, -hd, 1.10, 7.80)
    _add_window_row_south(km, [-1.15], -hd - 0.72, 1.85, win_w=2.1, win_h=1.75)
    _add_window_row_south(km, [-1.15], -hd - 0.72, 5.05, win_w=2.1, win_h=1.75)
    _add_window_row_south(km, [1.75], -hd, 5.05, win_w=1.15, win_h=1.70)
    # Recessed right front entry + brownstone/limestone stoop
    km.bucket("door_entry").add_quad((1.20, -hd - 0.03, 1.10), (2.30, -hd - 0.03, 1.10), (2.30, -hd - 0.03, 3.45), (1.20, -hd - 0.03, 3.45), uv_fit=True)
    _add_front_stoop(km, 1.75, -hd, 1.75, 1.10, steps=5)
    _add_window_row_north(km, [-1.4, 1.4], hd, 1.85)
    _add_window_row_north(km, [-1.4, 1.4], hd, 5.05)
    # LOD1 & LOD2
    km.bucket("brick_red", 1).add_box(-hw, hw, -hd, hd, -3.5, 8.15)
    km.bucket("limestone", 1).add_box(-hw, hw, -hd - 0.45, -hd, 7.80, 8.35)
    km.bucket("brick_red", 2).add_box(-hw, hw, -hd, hd, -3.5, 8.20)
    km.col_bucket("brick_red").add_box(-hw, hw, -hd - 0.72, hd, -3.5, 8.35)
    km.col_bucket("limestone").add_box(0.85, 2.65, -hd - 2.75, -hd, -1.2, 1.15)
    return km


def _build_victorian_porch() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 4.6, 6.1  # 9.2m x 12.2m North Shore Queen Anne / Victorian
    # Raised hillside stone basement (-3.5m to +1.05m) + 2.5-story cream clapboard house
    km.bucket("stone_base").add_box(-hw, hw, -hd, hd, -3.5, 1.05)
    km.bucket("siding_cream").add_box(-hw, hw, -hd, hd, 1.05, 7.15)
    _add_gable_roof(km, -hw, hw, -hd, hd, 7.15, 3.20, "siding_cream", "shingle_roof", overhang=0.48, ridge_along_y=True)
    # Cross-gable accent dormer on front-east
    km.bucket("siding_cream").add_box(-0.6, 3.4, -hd - 0.65, -hd + 1.8, 7.15, 8.65)
    _add_gable_roof(km, -0.6, 3.4, -hd - 0.65, -hd + 1.8, 8.65, 1.55, "siding_cream", "shingle_roof", overhang=0.3, ridge_along_y=True)
    _add_window_row_south(km, [1.4], -hd - 0.65, 7.35, win_w=1.2, win_h=1.2)
    # Signature full-width wraparound front porch (-hd - 2.25 to -hd)
    km.bucket("stone_base").add_box(-hw - 0.1, hw + 0.1, -hd - 2.25, -hd, -3.5, 1.02)
    km.bucket("trim_white").add_box(-hw - 0.15, hw + 0.15, -hd - 2.35, -hd, 3.85, 4.08)
    # Sloped porch roof
    km.bucket("shingle_roof").add_quad((-hw - 0.2, -hd - 2.45, 3.95), (hw + 0.2, -hd - 2.45, 3.95), (hw + 0.2, -hd, 4.65), (-hw - 0.2, -hd, 4.65), uv_scale=0.4)
    # White turned porch columns + porch railings
    for cx in (-hw + 0.15, -1.6, 1.6, hw - 0.15):
        km.bucket("trim_white").add_cylinder(cx, -hd - 2.08, 1.02, 3.88, 0.12, 0.10, sides=8)
    km.bucket("trim_white").add_box(-hw + 0.1, -1.6, -hd - 2.14, -hd - 2.02, 1.80, 1.92)
    km.bucket("trim_white").add_box(1.6, hw - 0.1, -hd - 2.14, -hd - 2.02, 1.80, 1.92)
    km.bucket("trim_white").add_box(-hw + 0.1, -1.6, -hd - 2.12, -hd - 2.04, 1.15, 1.80)
    km.bucket("trim_white").add_box(1.6, hw - 0.1, -hd - 2.12, -hd - 2.04, 1.15, 1.80)
    _add_front_stoop(km, 0.0, -hd - 2.25, 2.2, 1.02, steps=5)
    # Windows & front door
    km.bucket("door_entry").add_quad((-0.55, -hd - 0.03, 1.05), (0.55, -hd - 0.03, 1.05), (0.55, -hd - 0.03, 3.35), (-0.55, -hd - 0.03, 3.35), uv_fit=True)
    _add_window_row_south(km, [-2.7, 2.7], -hd, 1.65, win_w=1.25, win_h=1.65, add_sills=False)
    _add_window_row_south(km, [-2.7, 0.0, 2.7], -hd, 4.85, win_w=1.20, win_h=1.55, add_sills=False)
    _add_window_row_north(km, [-2.5, 0.0, 2.5], hd, 1.65)
    _add_window_row_north(km, [-2.5, 0.0, 2.5], hd, 4.85)
    _add_window_row_side(km, [-3.0, 0.0, 3.0], hw, "east", 1.65)
    _add_window_row_side(km, [-3.0, 0.0, 3.0], hw, "east", 4.85)
    _add_window_row_side(km, [-3.0, 0.0, 3.0], -hw, "west", 1.65)
    _add_window_row_side(km, [-3.0, 0.0, 3.0], -hw, "west", 4.85)
    # LOD1 & LOD2
    km.bucket("siding_cream", 1).add_box(-hw, hw, -hd, hd, -3.5, 7.15)
    km.bucket("stone_base", 1).add_box(-hw, hw, -hd - 2.25, -hd, -3.5, 1.05)
    _add_gable_roof(km, -hw, hw, -hd, hd, 7.15, 3.20, "siding_cream", "shingle_roof", overhang=0.25, lod=1)
    km.bucket("siding_cream", 2).add_box(-hw, hw, -hd - 2.25, hd, -3.5, 8.8)
    km.col_bucket("siding_cream").add_box(-hw, hw, -hd, hd, -3.5, 10.35)
    km.col_bucket("stone_base").add_box(-hw - 0.1, hw + 0.1, -hd - 2.30, -hd, -3.5, 1.05)
    return km


def _build_bodega_2st() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 4.4, 7.25  # 8.8m x 14.5m iconic 2-story NYC corner bodega / taxpayer
    km.bucket("stone_base").add_box(-hw, hw, -hd, hd, -3.5, 0.05)
    km.bucket("brick_red").add_box(-hw, hw, -hd, hd, 0.05, 7.65)
    km.bucket("roof_flat").add_box(-hw + 0.3, hw - 0.3, -hd + 0.3, hd - 0.3, 7.15, 7.35)
    # Limestone cornice & mid-floor band
    km.bucket("limestone").add_box(-hw - 0.08, hw + 0.08, -hd - 0.32, hd + 0.08, 7.40, 7.82)
    km.bucket("limestone").add_box(-hw - 0.04, hw + 0.04, -hd - 0.08, hd + 0.04, 3.88, 4.10)
    # Ground-floor glazed storefront + striped DELI/GROCERY/PIZZA awning + shutter box
    km.bucket("storefront").add_quad((-3.9, -hd - 0.04, 0.08), (3.9, -hd - 0.04, 0.08), (3.9, -hd - 0.04, 3.10), (-3.9, -hd - 0.04, 3.10), uv_fit=True)
    km.bucket("iron_black").add_box(-4.05, 4.05, -hd - 0.28, -hd, 3.10, 3.45)
    # Sloped striped awning projecting over sidewalk
    aw = 4.0
    km.bucket("awning_deli").add_quad((-aw, -hd - 1.35, 3.12), (aw, -hd - 1.35, 3.12), (aw, -hd, 3.92), (-aw, -hd, 3.92), uv_rect=(0.0, 0.0, 1.0, 0.68))
    km.bucket("awning_deli").add_quad((-aw, -hd - 1.35, 2.78), (aw, -hd - 1.35, 2.78), (aw, -hd - 1.35, 3.12), (-aw, -hd - 1.35, 3.12), uv_rect=(0.0, 0.69, 1.0, 1.0))
    km.bucket("awning_deli").add_tri((-aw, -hd, 3.12), (-aw, -hd - 1.35, 3.12), (-aw, -hd, 3.92))
    km.bucket("awning_deli").add_tri((aw, -hd - 1.35, 3.12), (aw, -hd, 3.12), (aw, -hd, 3.92))
    # Upper residential apartment windows
    _add_window_row_south(km, [-2.8, 0.0, 2.8], -hd, 4.75, win_w=1.25, win_h=1.75)
    _add_window_row_north(km, [-2.6, 0.0, 2.6], hd, 4.75)
    _add_window_row_side(km, [-4.0, 0.0, 4.0], hw, "east", 4.75)
    # LOD1 & LOD2
    km.bucket("brick_red", 1).add_box(-hw, hw, -hd, hd, -3.5, 7.65)
    km.bucket("awning_deli", 1).add_box(-aw, aw, -hd - 1.35, -hd, 2.80, 3.90)
    km.bucket("brick_red", 2).add_box(-hw, hw, -hd, hd, -3.5, 7.70)
    km.col_bucket("brick_red").add_box(-hw, hw, -hd, hd, -3.5, 7.82)
    return km


def _build_bodega_3st() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 5.6, 7.6  # 11.2m x 15.2m Bay St / Victory Blvd 3-story mixed-use brick building
    km.bucket("stone_base").add_box(-hw, hw, -hd, hd, -3.5, 0.05)
    km.bucket("brick_buff").add_box(-hw, hw, -hd, hd, 0.05, 10.95)
    km.bucket("roof_flat").add_box(-hw + 0.3, hw - 0.3, -hd + 0.3, hd - 0.3, 10.45, 10.65)
    km.bucket("limestone").add_box(-hw - 0.1, hw + 0.1, -hd - 0.38, hd + 0.1, 10.70, 11.20)
    km.bucket("limestone").add_box(-hw - 0.04, hw + 0.04, -hd - 0.08, hd + 0.04, 3.95, 4.18)
    # Left retail bay (open lit storefront + deli awning) & Right bay (closed corrugated steel shutter!)
    km.bucket("storefront").add_quad((-5.1, -hd - 0.04, 0.08), (-0.25, -hd - 0.04, 0.08), (-0.25, -hd - 0.04, 3.15), (-5.1, -hd - 0.04, 3.15), uv_fit=True)
    km.bucket("shutter_gate").add_quad((0.45, -hd - 0.04, 0.08), (5.05, -hd - 0.04, 0.08), (5.05, -hd - 0.04, 3.15), (0.45, -hd - 0.04, 3.15), uv_fit=True)
    km.bucket("iron_black").add_box(0.35, 5.15, -hd - 0.30, -hd, 3.15, 3.55)
    # Striped awning over left storefront
    km.bucket("awning_deli").add_quad((-5.15, -hd - 1.30, 3.15), (-0.20, -hd - 1.30, 3.15), (-0.20, -hd, 3.95), (-5.15, -hd, 3.95), uv_rect=(0.0, 0.0, 1.0, 0.68))
    km.bucket("awning_deli").add_quad((-5.15, -hd - 1.30, 2.82), (-0.20, -hd - 1.30, 2.82), (-0.20, -hd - 1.30, 3.15), (-5.15, -hd - 1.30, 3.15), uv_rect=(0.0, 0.69, 1.0, 1.0))
    # Upper 2nd & 3rd floor windows
    for fz in (4.85, 7.95):
        _add_window_row_south(km, [-3.8, -1.3, 1.3, 3.8], -hd, fz, win_w=1.20, win_h=1.75)
        _add_window_row_north(km, [-3.6, 0.0, 3.6], hd, fz)
    # Iconic black wrought-iron NYC front fire escape spanning 2nd & 3rd floors
    for fz in (4.65, 7.75):
        km.bucket("iron_black").add_box(-2.4, 2.4, -hd - 1.05, -hd, fz, fz + 0.08)
        km.bucket("iron_black").add_box(-2.4, 2.4, -hd - 1.05, -hd - 0.99, fz + 0.98, fz + 1.04)
        for px in (-2.35, -1.5, -0.65, 0.2, 1.05, 1.9, 2.35):
            km.bucket("iron_black").add_box(px - 0.025, px + 0.025, -hd - 1.04, -hd - 1.00, fz + 0.08, fz + 0.98)
    km.bucket("iron_black").add_pipe((-1.6, -hd - 0.72, 4.72), (1.4, -hd - 0.72, 7.80), 0.045, sides=6)
    km.bucket("iron_black").add_pipe((-1.6, -hd - 0.28, 4.72), (1.4, -hd - 0.28, 7.80), 0.045, sides=6)
    # Rooftop stair bulkhead
    km.bucket("brick_buff").add_box(-2.2, 2.2, 1.5, 5.2, 10.65, 12.95)
    km.bucket("roof_flat").add_box(-2.3, 2.3, 1.4, 5.3, 12.95, 13.10)
    # LOD1 & LOD2
    km.bucket("brick_buff", 1).add_box(-hw, hw, -hd, hd, -3.5, 11.05)
    km.bucket("awning_deli", 1).add_box(-5.15, -0.20, -hd - 1.30, -hd, 2.82, 3.95)
    km.bucket("brick_buff", 2).add_box(-hw, hw, -hd, hd, -3.5, 11.10)
    km.col_bucket("brick_buff").add_box(-hw, hw, -hd, hd, -3.5, 11.20)
    return km


def _build_apt_prewar_5st() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 11.0, 8.0  # 22.0m x 16.0m 5-story prewar brick NYC apartment building
    km.bucket("stone_base").add_box(-hw, hw, -hd, hd, -3.5, 0.50)
    km.bucket("limestone").add_box(-hw, hw, -hd, hd, 0.50, 3.70)
    km.bucket("brick_red").add_box(-hw, hw, -hd, hd, 3.70, 16.60)
    km.bucket("roof_flat").add_box(-hw + 0.4, hw - 0.4, -hd + 0.4, hd - 0.4, 15.95, 16.20)
    # Heavy limestone cornice + belt courses
    km.bucket("limestone").add_box(-hw - 0.18, hw + 0.18, -hd - 0.42, hd + 0.42, 16.35, 16.95)
    km.bucket("limestone").add_box(-hw - 0.06, hw + 0.06, -hd - 0.10, hd + 0.10, 3.55, 3.85)
    km.bucket("limestone").add_box(-hw - 0.06, hw + 0.06, -hd - 0.10, hd + 0.10, 13.05, 13.28)
    # Central limestone portico entry + dark glazed lobby doors
    km.bucket("limestone").add_box(-2.4, 2.4, -hd - 0.65, -hd, 0.0, 3.85)
    km.bucket("storefront").add_quad((-1.6, -hd - 0.68, 0.15), (1.6, -hd - 0.68, 0.15), (1.6, -hd - 0.68, 2.95), (-1.6, -hd - 0.68, 2.95), uv_fit=True)
    # Regular 5-story NYC double-hung window grid on all 4 elevations
    xs_front = [-8.5, -5.5, -2.5, 2.5, 5.5, 8.5]
    xs_upper = [-8.5, -5.5, -2.5, 0.0, 2.5, 5.5, 8.5]
    _add_window_row_south(km, xs_front, -hd, 1.35, win_w=1.35, win_h=1.70)
    for fl in range(4):
        fz = 4.45 + fl * 3.05
        _add_window_row_south(km, xs_upper, -hd, fz, win_w=1.35, win_h=1.75)
        _add_window_row_north(km, xs_upper, hd, fz, win_w=1.35, win_h=1.75)
        _add_window_row_side(km, [-5.0, -1.7, 1.7, 5.0], hw, "east", fz, win_w=1.25, win_h=1.70)
        _add_window_row_side(km, [-5.0, -1.7, 1.7, 5.0], -hw, "west", fz, win_w=1.25, win_h=1.70)
    # Rooftop elevator / stair bulkhead
    km.bucket("brick_red").add_box(-3.8, 3.8, -2.2, 3.2, 16.20, 19.40)
    km.bucket("limestone").add_box(-3.95, 3.95, -2.35, 3.35, 19.25, 19.55)
    # LOD1 & LOD2
    km.bucket("limestone", 1).add_box(-hw, hw, -hd, hd, -3.5, 3.75)
    km.bucket("brick_red", 1).add_box(-hw, hw, -hd, hd, 3.75, 16.85)
    km.bucket("brick_red", 1).add_box(-3.8, 3.8, -2.2, 3.2, 16.85, 19.45)
    km.bucket("brick_red", 2).add_box(-hw, hw, -hd, hd, -3.5, 16.90)
    km.col_bucket("brick_red").add_box(-hw, hw, -hd, hd, -3.5, 16.95)
    return km


def _build_strip_plaza() -> KitMeshSet:
    km = KitMeshSet(VERN_MATERIALS)
    hw, hd = 12.0, 6.5  # 24.0m x 13.0m Hylan Blvd / Richmond Ave commercial strip plaza
    # Concrete sidewalk apron projecting 2.4m in front
    km.bucket("stone_base").add_box(-hw, hw, -hd - 2.4, hd, -3.5, 0.12)
    km.bucket("brick_buff").add_box(-hw, hw, -hd, hd, 0.12, 4.85)
    km.bucket("roof_flat").add_box(-hw + 0.3, hw - 0.3, -hd + 0.3, hd - 0.3, 4.65, 4.85)
    # Brick piers & 3 full-bay glazed storefronts
    for bx0, bx1 in [(-11.2, -4.1), (-3.5, 3.5), (4.1, 11.2)]:
        km.bucket("storefront").add_quad((bx0, -hd - 0.04, 0.15), (bx1, -hd - 0.04, 0.15), (bx1, -hd - 0.04, 3.35), (bx0, -hd - 0.04, 3.35), uv_fit=True)
    # Classic Staten Island shingled mansard roof canopy overhang + backlit signboard fascia
    km.bucket("shingle_roof").add_quad((-hw - 0.25, -hd - 1.85, 3.45), (hw + 0.25, -hd - 1.85, 3.45), (hw + 0.25, -hd, 5.25), (-hw - 0.25, -hd, 5.25), uv_scale=0.35)
    km.bucket("trim_white").add_box(-hw - 0.25, hw + 0.25, -hd - 1.85, -hd, 3.30, 3.45)
    km.bucket("plaza_sign").add_quad((-9.8, -hd - 1.52, 3.85), (9.8, -hd - 1.52, 3.85), (9.8, -hd - 1.05, 4.95), (-9.8, -hd - 1.05, 4.95), uv_fit=True)
    # Front canopy columns
    for cx in (-11.6, -3.8, 3.8, 11.6):
        km.bucket("brick_buff").add_box(cx - 0.22, cx + 0.22, -hd - 1.75, -hd - 1.30, 0.12, 3.35)
    # Rooftop HVAC condenser boxes
    for hx in (-6.5, 0.0, 6.5):
        km.bucket("iron_black").add_box(hx - 1.1, hx + 1.1, -1.2, 1.2, 4.85, 5.95)
    # LOD1 & LOD2
    km.bucket("brick_buff", 1).add_box(-hw, hw, -hd, hd, -3.5, 4.85)
    km.bucket("shingle_roof", 1).add_box(-hw - 0.2, hw + 0.2, -hd - 1.85, -hd, 3.35, 5.20)
    km.bucket("brick_buff", 2).add_box(-hw, hw, -hd, hd, -3.5, 5.10)
    # Collision: solid building shell + front columns + canopy roof (sidewalk arcade open for walking!)
    km.col_bucket("brick_buff").add_box(-hw, hw, -hd, hd, -3.5, 5.25)
    km.col_bucket("stone_base").add_box(-hw, hw, -hd - 2.4, -hd, -3.5, 0.14)
    for cx in (-11.6, -3.8, 3.8, 11.6):
        km.col_bucket("brick_buff").add_box(cx - 0.24, cx + 0.24, -hd - 1.78, -hd - 1.28, 0.12, 3.45)
    return km


VERNACULAR_REGISTRY: list[tuple[str, str, str, tuple[float, float], float, Any]] = [
    ("atvn_duplex_brick_vinyl", "NYC Semi-Detached Brick + Vinyl Duplex", "attached_rowhouse_or_duplex", (8.4, 14.0), 320.0, _build_duplex_brick_vinyl),
    ("atvn_high_ranch", "Staten Island Split-Level High-Ranch w/ Garage", "detached_residential", (10.2, 11.4), 320.0, _build_high_ranch),
    ("atvn_rowhouse_bow", "Attached Brick Bow-Window NYC Townhouse", "attached_rowhouse_or_duplex", (6.2, 13.6), 320.0, _build_rowhouse_bow),
    ("atvn_victorian_porch", "North Shore Victorian Clapboard House w/ Wraparound Porch", "detached_residential", (9.2, 12.2), 360.0, _build_victorian_porch),
    ("atvn_bodega_2st", "2-Story NYC Corner Brick Bodega / Mixed-Use Taxpayer", "commercial_mixed", (8.8, 14.5), 360.0, _build_bodega_2st),
    ("atvn_bodega_3st", "3-Story NYC Mixed-Use Brick Storefront + Fire Escape", "commercial_mixed", (11.2, 15.2), 400.0, _build_bodega_3st),
    ("atvn_apt_prewar_5st", "5-Story Prewar NYC Red-Brick Apartment Block", "multifamily_apartment", (22.0, 16.0), 500.0, _build_apt_prewar_5st),
    ("atvn_strip_plaza", "3-Bay Hylan/Richmond Ave Retail Strip Plaza", "commercial_mixed", (24.0, 13.0), 420.0, _build_strip_plaza),
]


def build_si_vernacular_kit(render_previews: bool = True) -> dict[str, Any]:
    res_dir = ATLAS_RESOURCES_DIR / RESOURCE_NAME
    stream_dir = res_dir / "stream"
    cwxml_dir = res_dir / "cwxml"
    glb_dir = res_dir / "glb"
    renders_dir = REPORTS_DIR / "renders" / "si_vernacular_kit"

    stream_dir.mkdir(parents=True, exist_ok=True)
    cwxml_dir.mkdir(parents=True, exist_ok=True)
    glb_dir.mkdir(parents=True, exist_ok=True)

    tex_map = _generate_vernacular_textures()
    ytd_path = compile_kit_ytd(tex_map, stream_dir, cwxml_dir, YTD_NAME)

    archetypes: list[dict[str, Any]] = []
    for name, desc, target_cat, footprint_wh, lod_dist, builder_fn in VERNACULAR_REGISTRY:
        km = builder_fn()
        info = export_kit_drawable(
            name=name,
            kit_mesh=km,
            out_stream_dir=stream_dir,
            cwxml_dir=cwxml_dir,
            glb_dir=glb_dir,
            lod_thresholds=(110.0, 260.0, lod_dist, 9998.0),
        )
        info["description"] = desc
        info["target_arch_category"] = target_cat
        info["nominal_width_m"] = footprint_wh[0]
        info["nominal_depth_m"] = footprint_wh[1]
        info["lod_dist"] = lod_dist
        archetypes.append(info)

    ytyp_path = write_kit_ytyp(archetypes, YTD_NAME, YTYP_NAME, stream_dir, cwxml_dir)
    write_kit_fxmanifest(res_dir, YTYP_NAME, "Project Atlas Tier 3 Staten Island Vernacular Building Kit (8 archetypes)")
    ymf_info = generate_manifest_ymf(stream_dir)

    rage_failures: list[dict[str, Any]] = []
    rsc7_checked = 0
    for fp in sorted(stream_dir.iterdir()):
        if fp.suffix.lower() in (".ydr", ".ytd", ".ytyp", ".ymf"):
            rr = validate_rsc7_with_rage(fp)
            rsc7_checked += 1
            if not rr["ok"]:
                rage_failures.append(rr)

    render_results: list[dict[str, Any]] = []
    sheet_items: list[tuple[str, Path]] = []
    sheet_path = renders_dir / "si_vernacular_contact_sheet.png"
    if render_previews:
        renders_dir.mkdir(parents=True, exist_ok=True)
        for a in archetypes:
            out_png = renders_dir / f"{a['name']}_3d.png"
            rr = render_3d_preview_with_rage(Path(a["ydr_path"]), out_png, ytd_path=ytd_path, width=600, height=450)
            render_results.append({"name": a["name"], **rr})
            sheet_items.append((f"{a['name']} ({a['tris_lod0']}t / col={a['col_tris_embedded']}t)", out_png))
        make_contact_sheet(sheet_items, sheet_path, cols=4, cell_w=460, cell_h=345)

    total_stream_bytes = sum(f.stat().st_size for f in stream_dir.iterdir() if f.is_file())
    summary = {
        "resource_name": RESOURCE_NAME,
        "prefix": "atvn_",
        "ytd_name": YTD_NAME,
        "ytyp_name": YTYP_NAME,
        "archetype_count": len(archetypes),
        "stream_file_count": len([f for f in stream_dir.iterdir() if f.is_file()]),
        "stream_total_kb": round(total_stream_bytes / 1024.0, 2),
        "ytd_size_kb": round(ytd_path.stat().st_size / 1024.0, 2),
        "rsc7_checked": rsc7_checked,
        "rsc7_all_ok": len(rage_failures) == 0,
        "rage_failures": rage_failures,
        "manifest_ymf_ok": bool(ymf_info.get("ok")),
        "renders_ok_count": sum(1 for r in render_results if r.get("ok")),
        "renders_missing_textures": [r["name"] for r in render_results if r.get("missing_textures")],
        "contact_sheet_png": str(sheet_path) if sheet_path.is_file() else "",
        "archetypes": archetypes,
    }
    (res_dir / "kit_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "si_vernacular_kit_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = build_si_vernacular_kit(render_previews=True)
    print(json.dumps({k: v for k, v in res.items() if k != "archetypes"}, indent=2))
