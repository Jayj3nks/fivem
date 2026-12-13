"""Shared texture synthesis, DDS/YTD compilation, and shader registry for Curtis High School (`atcu_`)."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from szio.gta5.drawables import (
    EmbeddedTexture,
    RenderBucket,
    ShaderInst,
    ShaderParameter,
)
from szio.gta5.textures import AssetTextureDictionary
from szio.types import DataSource, Vector

from atlas_foundation import CC0_TEXTURES_DIR, TEXCONV_EXE
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual

YTD_NAME = "atcu_shared_arch"

# Physics material IDs matching asset_pipeline.py
PH_CONCRETE = 1
PH_BRICK = 7
PH_WOOD = 53
PH_GLASS = 62
PH_METAL = 64

# Authoritative Curtis High School shared shader & viewport preview color table
CURTIS_MATERIALS: dict[str, dict[str, Any]] = {
    "atcu_brick_buff": {
        "diff": "atcu_brick_buff_diff", "nrm": "atcu_brick_nrm", "spec": "atcu_brick_spec",
        "color": (178, 142, 104, 255), "ph_id": PH_BRICK, "bump": 0.85, "spec_int": 0.16,
    },
    "atcu_limestone": {
        "diff": "atcu_limestone_diff", "nrm": "atcu_limestone_nrm", "spec": "atcu_stone_spec",
        "color": (205, 198, 182, 255), "ph_id": PH_CONCRETE, "bump": 0.65, "spec_int": 0.18,
    },
    "atcu_roof_copper": {
        "diff": "atcu_roof_copper_diff", "nrm": "atcu_copper_nrm", "spec": "atcu_metal_spec",
        "color": (86, 138, 118, 255), "ph_id": PH_METAL, "bump": 0.70, "spec_int": 0.34,
    },
    "atcu_roof_slate": {
        "diff": "atcu_roof_slate_diff", "nrm": "atcu_slate_nrm", "spec": "atcu_stone_spec",
        "color": (58, 62, 68, 255), "ph_id": PH_CONCRETE, "bump": 0.80, "spec_int": 0.24,
    },
    "atcu_roof_tpo": {
        "diff": "atcu_roof_tpo_diff", "nrm": "atcu_flat_nrm", "spec": "atcu_flat_spec",
        "color": (166, 168, 172, 255), "ph_id": PH_CONCRETE, "bump": 0.25, "spec_int": 0.12,
    },
    "atcu_window_gothic": {
        "diff": "atcu_window_gothic_diff", "nrm": "atcu_window_nrm", "spec": "atcu_glass_spec",
        "color": (42, 58, 72, 255), "ph_id": PH_GLASS, "bump": 0.55, "spec_int": 0.75,
    },
    "atcu_window_chapel": {
        "diff": "atcu_window_chapel_diff", "nrm": "atcu_window_nrm", "spec": "atcu_glass_spec",
        "color": (56, 72, 86, 255), "ph_id": PH_GLASS, "bump": 0.60, "spec_int": 0.75,
    },
    "atcu_door_crimson": {
        "diff": "atcu_door_crimson_diff", "nrm": "atcu_door_nrm", "spec": "atcu_metal_spec",
        "color": (122, 24, 30, 255), "ph_id": PH_WOOD, "bump": 0.65, "spec_int": 0.32,
    },
    "atcu_frieze_curtis": {
        "diff": "atcu_frieze_curtis_diff", "nrm": "atcu_frieze_nrm", "spec": "atcu_stone_spec",
        "color": (196, 189, 174, 255), "ph_id": PH_CONCRETE, "bump": 0.75, "spec_int": 0.20,
    },
    "atcu_gable_louver": {
        "diff": "atcu_gable_louver_diff", "nrm": "atcu_louver_nrm", "spec": "atcu_metal_spec",
        "color": (68, 114, 96, 255), "ph_id": PH_METAL, "bump": 0.85, "spec_int": 0.22,
    },
    "atcu_glass_curtain": {
        "diff": "atcu_glass_curtain_diff", "nrm": "atcu_window_nrm", "spec": "atcu_glass_spec",
        "color": (46, 74, 88, 255), "ph_id": PH_GLASS, "bump": 0.40, "spec_int": 0.85,
    },
    "atcu_turf_field": {
        "diff": "atcu_turf_field_diff", "nrm": "atcu_grass_nrm", "spec": "atcu_flat_spec",
        "color": (52, 134, 58, 255), "ph_id": PH_CONCRETE, "bump": 0.35, "spec_int": 0.10,
    },
    "atcu_track_asphalt": {
        "diff": "atcu_track_asphalt_diff", "nrm": "atcu_asphalt_nrm", "spec": "atcu_flat_spec",
        "color": (72, 52, 54, 255), "ph_id": PH_CONCRETE, "bump": 0.50, "spec_int": 0.14,
    },
    "atcu_plaza_paver": {
        "diff": "atcu_plaza_paver_diff", "nrm": "atcu_plaza_nrm", "spec": "atcu_stone_spec",
        "color": (176, 172, 164, 255), "ph_id": PH_CONCRETE, "bump": 0.50, "spec_int": 0.16,
    },
    "atcu_asphalt_drive": {
        "diff": "atcu_asphalt_drive_diff", "nrm": "atcu_asphalt_nrm", "spec": "atcu_flat_spec",
        "color": (66, 68, 72, 255), "ph_id": PH_CONCRETE, "bump": 0.55, "spec_int": 0.15,
    },
    "atcu_lawn_grass": {
        "diff": "atcu_lawn_grass_diff", "nrm": "atcu_grass_nrm", "spec": "atcu_flat_spec",
        "color": (72, 122, 58, 255), "ph_id": PH_CONCRETE, "bump": 0.55, "spec_int": 0.10,
    },
    "atcu_hedge_green": {
        "diff": "atcu_hedge_green_diff", "nrm": "atcu_grass_nrm", "spec": "atcu_flat_spec",
        "color": (48, 86, 40, 255), "ph_id": PH_CONCRETE, "bump": 0.70, "spec_int": 0.10,
    },
    "atcu_bleacher_alum": {
        "diff": "atcu_bleacher_alum_diff", "nrm": "atcu_copper_nrm", "spec": "atcu_metal_spec",
        "color": (182, 186, 192, 255), "ph_id": PH_METAL, "bump": 0.55, "spec_int": 0.65,
    },
    "atcu_iron_fence": {
        "diff": "atcu_iron_fence_diff", "nrm": "atcu_flat_nrm", "spec": "atcu_metal_spec",
        "color": (38, 42, 46, 255), "ph_id": PH_METAL, "bump": 0.35, "spec_int": 0.45,
    },
    "atcu_pool_water": {
        "diff": "atcu_pool_water_diff", "nrm": "atcu_flat_nrm", "spec": "atcu_glass_spec",
        "color": (44, 148, 178, 255), "ph_id": PH_GLASS, "bump": 0.25, "spec_int": 0.80,
    },
    "atcu_int_terrazzo": {
        "diff": "atcu_int_terrazzo_diff", "nrm": "atcu_plaza_nrm", "spec": "atcu_stone_spec",
        "color": (188, 180, 166, 255), "ph_id": PH_CONCRETE, "bump": 0.20, "spec_int": 0.42,
    },
    "atcu_int_wainscot": {
        "diff": "atcu_int_wainscot_diff", "nrm": "atcu_limestone_nrm", "spec": "atcu_flat_spec",
        "color": (212, 204, 186, 255), "ph_id": PH_CONCRETE, "bump": 0.35, "spec_int": 0.22,
    },
    "atcu_int_wood_gym": {
        "diff": "atcu_int_wood_gym_diff", "nrm": "atcu_wood_nrm", "spec": "atcu_stone_spec",
        "color": (176, 134, 84, 255), "ph_id": PH_WOOD, "bump": 0.35, "spec_int": 0.45,
    },
    "atcu_int_carpet_aud": {
        "diff": "atcu_int_carpet_aud_diff", "nrm": "atcu_flat_nrm", "spec": "atcu_flat_spec",
        "color": (118, 28, 34, 255), "ph_id": PH_WOOD, "bump": 0.40, "spec_int": 0.08,
    },
    "atcu_int_ceiling": {
        "diff": "atcu_int_ceiling_diff", "nrm": "atcu_flat_nrm", "spec": "atcu_flat_spec",
        "color": (230, 228, 222, 255), "ph_id": PH_CONCRETE, "bump": 0.20, "spec_int": 0.08,
    },
}


def encode_dds(png_path: Path, out_dir: Path, fmt: str = "BC1_UNORM") -> Path:
    """Convert PNG to mipmapped DDS using texconv.exe."""
    cmd = [
        str(TEXCONV_EXE),
        "-f",
        fmt,
        "-m",
        "0",
        "-y",
        "-nologo",
        "-o",
        str(out_dir),
        str(png_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    dds = out_dir / f"{png_path.stem}.dds"
    if res.returncode != 0 or not dds.exists():
        raise RuntimeError(f"texconv failed for {png_path}: {res.stderr}\n{res.stdout}")
    return dds


def make_curtis_shader(mat_name: str) -> ShaderInst:
    """Create a FiveM ShaderInst referencing textures inside `atcu_shared_arch.ytd`."""
    spec = CURTIS_MATERIALS[mat_name]
    params = [
        ShaderParameter("DiffuseSampler", spec["diff"]),
        ShaderParameter("BumpSampler", spec["nrm"]),
        ShaderParameter("SpecSampler", spec["spec"]),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((float(spec["bump"]), 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((float(spec["spec_int"]), 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((24.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec",
        preset_filename="normal_spec.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=params,
    )


def _load_cc0_graded(folder: str, kind: str, dim: tuple[int, int], tint_rgb: tuple[float, float, float] | None = None) -> Image.Image:
    p = CC0_TEXTURES_DIR / folder / f"{folder}_{kind}.jpg"
    if p.exists():
        im = Image.open(p).convert("RGB").resize(dim, Image.Resampling.LANCZOS)
        if tint_rgb is not None:
            arr = np.asarray(im, dtype=np.float32)
            mean = arr.mean(axis=(0, 1)) + 1e-3
            scaled = arr * (np.array(tint_rgb, dtype=np.float32) / mean)
            # Keep texture contrast but blend mildly toward historical palette
            blended = 0.78 * scaled + 0.22 * np.array(tint_rgb, dtype=np.float32)
            im = Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8))
        return im
    base = tuple(int(c) for c in (tint_rgb or (160, 150, 140)))
    return Image.new("RGB", dim, base)


def _make_buff_brick_textures() -> tuple[Image.Image, Image.Image]:
    """Generate warm Curtis Collegiate Gothic buff-tan Roman brick diffuse + normal."""
    diff = _load_cc0_graded("brick_wall", "diffuse", (512, 512), tint_rgb=(176.0, 142.0, 102.0))
    # Add fine pressed Roman brick course accent
    arr = np.asarray(diff, dtype=np.float32).copy()
    for y in range(0, 512, 16):
        arr[y : y + 2, :, :] *= 0.84
    diff = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    nrm = _load_cc0_graded("brick_wall", "normal_dx", (512, 512), tint_rgb=None)
    return diff, nrm


def _make_limestone_textures() -> tuple[Image.Image, Image.Image]:
    """Generate Indiana limestone coursed ashlar diffuse + grooved normal."""
    diff = _load_cc0_graded("stucco_plaster", "diffuse", (512, 512), tint_rgb=(206.0, 198.0, 180.0))
    draw = ImageDraw.Draw(diff)
    nrm = Image.new("RGB", (512, 512), (128, 128, 255))
    nd = ImageDraw.Draw(nrm)
    for row_i, y in enumerate(range(0, 512, 64)):
        draw.line([(0, y), (511, y)], fill=(166, 158, 142), width=3)
        nd.line([(0, max(0, y - 1)), (511, max(0, y - 1))], fill=(128, 95, 240), width=2)
        nd.line([(0, min(511, y + 1)), (511, min(511, y + 1))], fill=(128, 160, 240), width=2)
        x_off = (row_i % 2) * 128
        for x in range(x_off, 512, 256):
            draw.line([(x, y), (x, min(511, y + 63))], fill=(172, 164, 148), width=2)
            nd.line([(max(0, x - 1), y), (max(0, x - 1), min(511, y + 63))], fill=(95, 128, 240), width=2)
            nd.line([(min(511, x + 1), y), (min(511, x + 1), min(511, y + 63))], fill=(160, 128, 240), width=2)
    return diff, nrm


def _make_standing_seam_copper() -> tuple[Image.Image, Image.Image]:
    rng = np.random.default_rng(1904)
    noise = rng.normal(0.0, 8.0, (512, 512, 3))
    base = np.zeros((512, 512, 3), dtype=np.float32)
    base[:, :, 0] = 84
    base[:, :, 1] = 136
    base[:, :, 2] = 114
    arr = np.clip(base + noise, 40, 200)
    # Standing seam vertical ribs every 32px
    nrm_arr = np.full((512, 512, 3), [128, 128, 255], dtype=np.uint8)
    for x in range(0, 512, 32):
        arr[:, max(0, x - 2) : x, :] *= 0.78
        arr[:, x : min(512, x + 2), :] *= 1.12
        nrm_arr[:, max(0, x - 2) : x, 0] = 84
        nrm_arr[:, x : min(512, x + 2), 0] = 172
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), Image.fromarray(nrm_arr)


def _make_windows() -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    # 1. Standard Collegiate Gothic classroom multi-pane sash (256x256)
    g = Image.new("RGB", (256, 256), (34, 48, 60))
    gd = ImageDraw.Draw(g)
    for y in range(256):
        grad = int(16 * (1.0 - y / 256.0))
        warm = int(6 * (y / 256.0))
        gd.line([(0, y), (255, y)], fill=(30 + grad + warm, 46 + grad, 60 + grad))
    # Subtle warm interior depth rectangles
    gd.rectangle([24, 40, 112, 115], fill=(64, 72, 68))
    gd.rectangle([144, 40, 232, 115], fill=(58, 68, 66))
    # Dark bronze/charcoal stone surround + heavy mullions (3x3 panes)
    frame_col = (44, 42, 40)
    trim_col = (182, 174, 158)
    gd.rectangle([0, 0, 255, 14], fill=trim_col)
    gd.rectangle([0, 240, 255, 255], fill=trim_col)
    gd.rectangle([0, 0, 12, 255], fill=trim_col)
    gd.rectangle([244, 0, 255, 255], fill=trim_col)
    for x in (84, 168):
        gd.rectangle([x - 4, 12, x + 4, 242], fill=frame_col)
    for y in (88, 172):
        gd.rectangle([12, y - 4, 244, y + 4], fill=frame_col)
    # Stone meeting transom
    gd.rectangle([10, 122, 246, 134], fill=(168, 160, 144))

    # 2. Chapel / Auditorium Tall Gothic Tracery Window (256x512)
    c = Image.new("RGB", (256, 512), (42, 54, 68))
    cd = ImageDraw.Draw(c)
    for y in range(512):
        amp = int(20 * (1.0 - y / 512.0))
        cd.line([(0, y), (255, y)], fill=(44 + amp, 54 + amp, 70 + amp))
    # Diamond leaded grid
    for k in range(-512, 512, 32):
        cd.line([(0, k), (255, k + 255)], fill=(32, 34, 38), width=2)
        cd.line([(255, k), (0, k + 255)], fill=(32, 34, 38), width=2)
    # Stone gothic mullions & upper trefoil arch traceries
    for x in (0, 82, 170, 250):
        cd.rectangle([x, 0, min(255, x + 10), 511], fill=(178, 170, 154))
    for y in (120, 256, 388):
        cd.rectangle([0, y - 5, 255, y + 5], fill=(174, 166, 150))
    cd.arc([16, 12, 240, 130], 180, 360, fill=(192, 184, 168), width=8)

    # 3. 2017 Modern Annex glass curtain wall (256x256)
    m = Image.new("RGB", (256, 256), (40, 66, 80))
    md = ImageDraw.Draw(m)
    for y in range(256):
        sky = int(28 * abs(0.5 - y / 256.0))
        md.line([(0, y), (255, y)], fill=(38 + sky, 68 + sky, 84 + sky))
    md.rectangle([0, 96, 255, 132], fill=(56, 62, 66))
    for x in (0, 64, 128, 192, 250):
        md.rectangle([x, 0, min(255, x + 5), 255], fill=(82, 88, 92))
    md.rectangle([0, 0, 255, 5], fill=(82, 88, 92))
    md.rectangle([0, 250, 255, 255], fill=(82, 88, 92))

    # Window normal map highlighting mullions
    wn = Image.new("RGB", (256, 256), (128, 128, 255))
    wnd = ImageDraw.Draw(wn)
    for x in (84, 168):
        wnd.rectangle([x - 4, 12, x + 4, 242], fill=(128, 155, 245))
    for y in (88, 172, 128):
        wnd.rectangle([12, y - 4, 244, y + 4], fill=(155, 128, 245))
    return g, c, m, wn


def _make_crimson_doors() -> tuple[Image.Image, Image.Image]:
    d = Image.new("RGB", (256, 256), (122, 24, 30))
    dd = ImageDraw.Draw(d)
    # Double door surround + recessed panels + upper gothic glass + bronze handles
    dd.rectangle([0, 0, 255, 10], fill=(72, 16, 20))
    dd.rectangle([124, 0, 132, 255], fill=(42, 10, 12))
    for x0, x1 in ((18, 114), (142, 238)):
        dd.rectangle([x0, 22, x1, 108], fill=(38, 48, 58), outline=(146, 36, 42), width=3)
        dd.rectangle([x0, 130, x1, 236], fill=(96, 18, 22), outline=(146, 36, 42), width=3)
        dd.rectangle([x0 + 14, 146, x1 - 14, 220], fill=(110, 22, 26), outline=(80, 14, 18), width=2)
    # Brass push bars
    dd.rectangle([88, 116, 116, 124], fill=(196, 168, 92))
    dd.rectangle([140, 116, 168, 124], fill=(196, 168, 92))
    n = Image.new("RGB", (256, 256), (128, 128, 255))
    nd = ImageDraw.Draw(n)
    nd.rectangle([124, 0, 132, 255], fill=(95, 128, 240))
    return d, n


def _make_frieze_and_louver() -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    # Carved Indiana Limestone Frieze: "CURTIS HIGH SCHOOL"
    fr = Image.new("RGB", (512, 128), (198, 190, 174))
    fd = ImageDraw.Draw(fr)
    fd.rectangle([6, 6, 505, 121], outline=(156, 148, 134), width=4)
    fd.rectangle([14, 14, 497, 113], outline=(168, 160, 146), width=2)
    try:
        font_lg = ImageFont.truetype("C:/Windows/Fonts/timesbd.ttf", 36)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/times.ttf", 18)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()
    fd.text((256, 54), "CURTIS HIGH SCHOOL", fill=(86, 80, 72), font=font_lg, anchor="mm")
    fd.text((256, 94), "ERECTED A.D. MDCCCCIV", fill=(108, 100, 90), font=font_sm, anchor="mm")

    fr_n = Image.new("RGB", (512, 128), (128, 128, 255))
    fnd = ImageDraw.Draw(fr_n)
    fnd.text((256, 54), "CURTIS HIGH SCHOOL", fill=(110, 155, 240), font=font_lg, anchor="mm")

    # Copper Louver Vent (256x256)
    lv = Image.new("RGB", (256, 256), (62, 102, 86))
    lvd = ImageDraw.Draw(lv)
    lvn = Image.new("RGB", (256, 256), (128, 128, 255))
    lvnd = ImageDraw.Draw(lvn)
    for y in range(0, 256, 16):
        lvd.rectangle([0, y, 255, y + 8], fill=(82, 134, 114))
        lvd.rectangle([0, y + 9, 255, y + 15], fill=(30, 52, 44))
        lvnd.rectangle([0, y, 255, y + 8], fill=(128, 175, 240))
        lvnd.rectangle([0, y + 9, 255, y + 15], fill=(128, 78, 230))
    return fr, fr_n, lv, lvn


def _make_warriors_turf_field() -> Image.Image:
    """Create 1024x512 crisp football/soccer/baseball synthetic turf texture matching 05.jpg & 2024 ortho."""
    im = Image.new("RGB", (1024, 512), (48, 126, 52))
    d = ImageDraw.Draw(im)

    # Alternating mowed 5-yard synthetic turf stripes across main pitch (u = 80..944, v = 38..474)
    x0, x1 = 96, 928
    y0, y1 = 44, 468
    span = x1 - x0  # 832 px -> 12 ten-yard blocks = ~69.3 px per 10 yds, 34.6 px per 5 yds
    step5 = span / 24.0  # 120 yards total (10yd endzone + 100yd field + 10yd endzone)
    for i in range(24):
        sx0 = int(round(x0 + i * step5))
        sx1 = int(round(x0 + (i + 1) * step5))
        if i < 2 or i >= 22:
            col = (146, 28, 34) if i % 2 == 0 else (132, 24, 28)  # Crimson WARRIORS endzones!
        else:
            col = (54, 136, 58) if i % 2 == 0 else (44, 118, 48)
        d.rectangle([sx0, y0, sx1, y1], fill=col)

    # Outer crisp white field border
    d.rectangle([x0, y0, x1, y1], outline=(242, 244, 240), width=4)
    # 5-yard white chalk lines & yard hash marks
    for i in range(2, 23):
        lx = int(round(x0 + i * step5))
        d.line([(lx, y0), (lx, y1)], fill=(238, 240, 236), width=2 if i in (2, 22) else 1)
        if 2 < i < 22:
            for yh in (y0 + 135, y1 - 135):
                d.line([(lx - 4, yh), (lx + 4, yh)], fill=(235, 238, 232), width=2)

    # Midfield Crimson/Gold Curtis Warrior shield crest
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    d.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], fill=(142, 24, 30), outline=(235, 210, 120), width=4)
    try:
        font_ez = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 40)
        font_c = ImageFont.truetype("C:/Windows/Fonts/timesbd.ttf", 48)
    except Exception:
        font_ez = ImageFont.load_default()
        font_c = ImageFont.load_default()
    d.text((cx, cy), "C", fill=(246, 244, 236), font=font_c, anchor="mm")

    # White WARRIORS lettering in both crimson endzones (rotated cleanly)
    ez_w_txt = Image.new("RGBA", (380, 64), (0, 0, 0, 0))
    ed = ImageDraw.Draw(ez_w_txt)
    ed.text((190, 32), "WARRIORS", fill=(246, 244, 240, 255), font=font_ez, anchor="mm")
    rot_left = ez_w_txt.rotate(90, expand=True)
    rot_right = ez_w_txt.rotate(-90, expand=True)
    im.paste(rot_left, (x0 + 4, cy - rot_left.height // 2), rot_left)
    im.paste(rot_right, (x1 - rot_right.width - 4, cy - rot_right.height // 2), rot_right)

    # Blue/gold soccer midfield box hints (subtle) & tan baseball dirt arc at SE corner
    d.arc([780, 355, 980, 520], 180, 285, fill=(176, 146, 108), width=18)
    return im


def _make_track_asphalt() -> Image.Image:
    im = _load_cc0_graded("asphalt_fresh", "diffuse", (256, 256), tint_rgb=(96, 56, 58))
    d = ImageDraw.Draw(im)
    for y in range(16, 256, 32):
        d.line([(0, y), (255, y)], fill=(228, 226, 222), width=2)
    return im


def _make_interiors() -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    # Terrazzo floor with subtle brass divider grid
    terr = Image.new("RGB", (256, 256), (186, 178, 164))
    rng = np.random.default_rng(42)
    arr = np.asarray(terr, dtype=np.int16).copy()
    speck = rng.integers(-22, 22, (256, 256, 1))
    arr = np.clip(arr + speck, 110, 230).astype(np.uint8)
    terr = Image.fromarray(arr)
    td = ImageDraw.Draw(terr)
    for g in range(0, 256, 64):
        td.line([(g, 0), (g, 255)], fill=(148, 134, 102), width=2)
        td.line([(0, g), (255, g)], fill=(148, 134, 102), width=2)

    # School Corridor Wainscot (upper cream plaster + glazed buff ceramic dado + dark oak chair rail)
    wain = Image.new("RGB", (256, 256), (222, 214, 198))
    wd = ImageDraw.Draw(wain)
    wd.rectangle([0, 140, 255, 255], fill=(184, 170, 142))
    wd.rectangle([0, 132, 255, 140], fill=(104, 74, 48))
    for y in range(148, 256, 20):
        wd.line([(0, y), (255, y)], fill=(162, 148, 122), width=1)

    # Hardwood maple gymnasium/classroom plank floor
    wood = Image.new("RGB", (256, 256), (176, 134, 84))
    wod = ImageDraw.Draw(wood)
    for idx, y in enumerate(range(0, 256, 16)):
        shade = 166 + (idx % 4) * 7
        wod.rectangle([0, y, 255, y + 14], fill=(shade, int(shade * 0.76), int(shade * 0.48)))
        wod.line([(0, y + 15), (255, y + 15)], fill=(122, 88, 52), width=1)

    # Maroon Auditorium carpet
    rng2 = np.random.default_rng(77)
    carr = np.zeros((256, 256, 3), dtype=np.int16)
    carr[:, :] = [116, 28, 34]
    carr += rng2.integers(-8, 9, (256, 256, 3))
    carp = Image.fromarray(np.clip(carr, 0, 255).astype(np.uint8))
    return terr, wain, wood, carp


def build_curtis_shared_ytd(out_stream_dir: Path, cwxml_dir: Path | None = None) -> Path:
    """Compile the single shared `atcu_shared_arch.ytd` for all Curtis High School drawables."""
    out_stream_dir.mkdir(parents=True, exist_ok=True)
    embedded: dict[str, EmbeddedTexture] = {}

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        png_dir = tmp / "png"
        dds_dir = tmp / "dds"
        png_dir.mkdir()
        dds_dir.mkdir()

        def _pack(name: str, img: Image.Image, fmt: str = "BC1_UNORM") -> None:
            p = png_dir / f"{name}.png"
            img.save(p)
            dds = encode_dds(p, dds_dir, fmt=fmt)
            embedded[name] = EmbeddedTexture(
                name=name,
                width=img.width,
                height=img.height,
                data=DataSource.create(dds.read_bytes(), name=f"{name}.dds"),
            )

        brick_diff, brick_nrm = _make_buff_brick_textures()
        stone_diff, stone_nrm = _make_limestone_textures()
        cop_diff, cop_nrm = _make_standing_seam_copper()
        slate_diff = _load_cc0_graded("roof_shingles", "diffuse", (256, 256), tint_rgb=(58.0, 62.0, 68.0))
        slate_nrm = _load_cc0_graded("roof_shingles", "normal_dx", (256, 256), tint_rgb=None)
        win_g, win_c, win_m, win_n = _make_windows()
        door_d, door_n = _make_crimson_doors()
        fr_d, fr_n, lv_d, lv_n = _make_frieze_and_louver()
        turf_d = _make_warriors_turf_field()
        track_d = _make_track_asphalt()
        plaza_d = _load_cc0_graded("sidewalk_concrete", "diffuse", (256, 256), tint_rgb=(176.0, 172.0, 164.0))
        plaza_n = _load_cc0_graded("sidewalk_concrete", "normal_dx", (256, 256), tint_rgb=None)
        asph_d = _load_cc0_graded("asphalt_worn", "diffuse", (256, 256), tint_rgb=(68.0, 70.0, 74.0))
        asph_n = _load_cc0_graded("asphalt_worn", "normal_dx", (256, 256), tint_rgb=None)
        grass_d = _load_cc0_graded("lawn_grass", "diffuse", (256, 256), tint_rgb=(74.0, 124.0, 60.0))
        grass_n = _load_cc0_graded("lawn_grass", "normal_dx", (256, 256), tint_rgb=None)
        hedge_d = _load_cc0_graded("lawn_grass", "diffuse", (128, 128), tint_rgb=(46.0, 86.0, 40.0))
        terr_d, wain_d, wood_d, carp_d = _make_interiors()

        # Pool water with crisp black swimming lane stripes
        pool_d = Image.new("RGB", (256, 256), (44, 152, 182))
        pd = ImageDraw.Draw(pool_d)
        for x in range(32, 256, 48):
            pd.rectangle([x - 2, 16, x + 2, 238], fill=(22, 48, 62))

        _pack("atcu_brick_buff_diff", brick_diff)
        _pack("atcu_brick_nrm", brick_nrm)
        _pack("atcu_brick_spec", Image.new("RGB", (32, 32), (34, 48, 38)))

        _pack("atcu_limestone_diff", stone_diff)
        _pack("atcu_limestone_nrm", stone_nrm)
        _pack("atcu_stone_spec", Image.new("RGB", (32, 32), (48, 68, 52)))

        _pack("atcu_roof_copper_diff", cop_diff)
        _pack("atcu_copper_nrm", cop_nrm)
        _pack("atcu_metal_spec", Image.new("RGB", (32, 32), (140, 150, 120)))

        _pack("atcu_roof_slate_diff", slate_diff)
        _pack("atcu_slate_nrm", slate_nrm)

        _pack("atcu_roof_tpo_diff", Image.new("RGB", (128, 128), (164, 166, 170)))
        _pack("atcu_window_gothic_diff", win_g)
        _pack("atcu_window_chapel_diff", win_c)
        _pack("atcu_glass_curtain_diff", win_m)
        _pack("atcu_window_nrm", win_n)
        _pack("atcu_glass_spec", Image.new("RGB", (32, 32), (195, 210, 160)))

        _pack("atcu_door_crimson_diff", door_d)
        _pack("atcu_door_nrm", door_n)
        _pack("atcu_frieze_curtis_diff", fr_d)
        _pack("atcu_frieze_nrm", fr_n)
        _pack("atcu_gable_louver_diff", lv_d)
        _pack("atcu_louver_nrm", lv_n)

        _pack("atcu_turf_field_diff", turf_d)
        _pack("atcu_track_asphalt_diff", track_d)
        _pack("atcu_plaza_paver_diff", plaza_d)
        _pack("atcu_plaza_nrm", plaza_n)
        _pack("atcu_asphalt_drive_diff", asph_d)
        _pack("atcu_asphalt_nrm", asph_n)
        _pack("atcu_lawn_grass_diff", grass_d)
        _pack("atcu_grass_nrm", grass_n)
        _pack("atcu_hedge_green_diff", hedge_d)
        _pack("atcu_bleacher_alum_diff", Image.new("RGB", (128, 128), (182, 186, 192)))
        _pack("atcu_iron_fence_diff", Image.new("RGB", (64, 64), (36, 40, 44)))
        _pack("atcu_pool_water_diff", pool_d)

        _pack("atcu_int_terrazzo_diff", terr_d)
        _pack("atcu_int_wainscot_diff", wain_d)
        _pack("atcu_int_wood_gym_diff", wood_d)
        _pack("atcu_wood_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atcu_int_carpet_aud_diff", carp_d)
        _pack("atcu_int_ceiling_diff", Image.new("RGB", (64, 64), (230, 228, 222)))
        _pack("atcu_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atcu_flat_spec", Image.new("RGB", (32, 32), (42, 62, 50)))

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, YTD_NAME)
    return out_stream_dir / f"{YTD_NAME}.ytd"
