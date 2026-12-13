"""St. George Civic District (`atlas-stgeorge`) PBR material library, texture generator & `.ytd`/`.ydr`/`.ybn` compiler."""

from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion
from szio.gta5.drawables import (
    AssetDrawable,
    EmbeddedTexture,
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
from szio.gta5.textures import AssetTextureDictionary
from szio.types import DataSource, Vector

from atlas_foundation import CC0_TEXTURES_DIR, TEXCONV_EXE
from atlas_foundation.asset_pipeline import (
    ArchMeshBucket,
    PH_BRICK,
    PH_CONCRETE,
    PH_GLASS,
    PH_METAL,
    PH_WOOD,
    WORLD_COLLISION_FLAGS,
    WORLD_COLLISION_INCLUDE_FLAGS,
    _compute_normals_and_tangents,
)
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual
from szio.gta5.bounds import (
    AssetBoundBvh,
    AssetBoundComposite,
    BoundPrimitive,
    BoundPrimitiveType,
    BoundVertex,
    CollisionMaterial,
    CollisionMaterialFlags,
)
from szio.types import Matrix
from scripts.atlas_stgeorge import SHARED_YTD_NAME

# Material registry mapping friendly material key -> sampler keys, physical ID & shader mode
STGEORGE_MATERIALS: dict[str, dict[str, Any]] = {
    "atsg_limestone_ashlar": {"diff": "atsg_lime_diff", "nrm": "atsg_lime_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.18, "bump": 0.65, "ph": PH_CONCRETE, "color": (220, 212, 196, 255)},
    "atsg_rusticated_stone": {"diff": "atsg_rust_diff", "nrm": "atsg_rust_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.20, "bump": 0.90, "ph": PH_CONCRETE, "color": (206, 198, 182, 255)},
    "atsg_terracotta_ashlar": {"diff": "atsg_tc_diff", "nrm": "atsg_lime_nrm", "spec": "atsg_glazed_spec", "shader": "normal_spec", "spec_mult": 0.35, "bump": 0.60, "ph": PH_CONCRETE, "color": (234, 230, 222, 255)},
    "atsg_patina_copper": {"diff": "atsg_cop_diff", "nrm": "atsg_seam_nrm", "spec": "atsg_metal_spec", "shader": "normal_spec", "spec_mult": 0.35, "bump": 0.70, "ph": PH_METAL, "color": (114, 160, 142, 255)},
    "atsg_dark_slate": {"diff": "atsg_slate_diff", "nrm": "atsg_slate_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.25, "bump": 0.80, "ph": PH_CONCRETE, "color": (64, 70, 78, 255)},
    "atsg_borough_brick": {"diff": "atsg_brick_diff", "nrm": "atsg_brick_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.16, "bump": 0.85, "ph": PH_BRICK, "color": (152, 78, 62, 255)},
    "atsg_buff_brick": {"diff": "atsg_buff_diff", "nrm": "atsg_brick_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.18, "bump": 0.70, "ph": PH_BRICK, "color": (214, 204, 178, 255)},
    "atsg_bronze_cladding": {"diff": "atsg_bronze_diff", "nrm": "atsg_panel_nrm", "spec": "atsg_metal_spec", "shader": "normal_spec", "spec_mult": 0.55, "bump": 0.55, "ph": PH_METAL, "color": (134, 78, 44, 255)},
    "atsg_precast_concrete": {"diff": "atsg_conc_diff", "nrm": "atsg_conc_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.20, "bump": 0.50, "ph": PH_CONCRETE, "color": (192, 190, 184, 255)},
    "atsg_curtain_glass": {"diff": "atsg_cglass_diff", "nrm": "atsg_panel_nrm", "spec": "atsg_glass_spec", "shader": "normal_spec", "spec_mult": 0.75, "bump": 0.35, "ph": PH_GLASS, "color": (56, 98, 114, 255)},
    "atsg_courthouse_window": {"diff": "atsg_cwin_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_glass_spec", "shader": "normal_spec", "spec_mult": 0.65, "bump": 0.25, "ph": PH_GLASS, "color": (42, 56, 68, 255)},
    "atsg_courthouse_door": {"diff": "atsg_door_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_glazed_spec", "shader": "normal_spec", "spec_mult": 0.35, "bump": 0.45, "ph": PH_WOOD, "color": (92, 56, 42, 255)},
    "atsg_granite_steps": {"diff": "atsg_gran_diff", "nrm": "atsg_conc_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.25, "bump": 0.45, "ph": PH_CONCRETE, "color": (182, 178, 170, 255)},
    "atsg_roof_membrane": {"diff": "atsg_roof_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.15, "bump": 0.25, "ph": PH_CONCRETE, "color": (78, 82, 86, 255)},
    "atsg_garage_deck": {"diff": "atsg_gdeck_diff", "nrm": "atsg_conc_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.15, "bump": 0.40, "ph": PH_CONCRETE, "color": (152, 152, 148, 255)},
    "atsg_stainless_metal": {"diff": "atsg_steel_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_metal_spec", "shader": "normal_spec", "spec_mult": 0.65, "bump": 0.25, "ph": PH_METAL, "color": (174, 180, 186, 255)},
    "atsg_brass_trim": {"diff": "atsg_brass_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_metal_spec", "shader": "normal_spec", "spec_mult": 0.72, "bump": 0.20, "ph": PH_METAL, "color": (188, 158, 82, 255)},
    "atsg_marble_floor": {"diff": "atsg_marble_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_glazed_spec", "shader": "normal_spec", "spec_mult": 0.45, "bump": 0.20, "ph": PH_CONCRETE, "color": (218, 212, 200, 255)},
    "atsg_oak_wainscot": {"diff": "atsg_oak_diff", "nrm": "atsg_panel_nrm", "spec": "atsg_glazed_spec", "shader": "normal_spec", "spec_mult": 0.35, "bump": 0.45, "ph": PH_WOOD, "color": (138, 92, 54, 255)},
    "atsg_plaster_int": {"diff": "atsg_plast_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.12, "bump": 0.20, "ph": PH_CONCRETE, "color": (228, 222, 210, 255)},
    "atsg_coffered_ceiling": {"diff": "atsg_coff_diff", "nrm": "atsg_panel_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.15, "bump": 0.50, "ph": PH_CONCRETE, "color": (234, 228, 214, 255)},
    "atsg_clock_dial": {"diff": "atsg_clock_diff", "shader": "emissive", "emis": 1.65, "ph": PH_GLASS, "color": (246, 236, 208, 255)},
    "atsg_lantern_emis": {"diff": "atsg_emis_diff", "shader": "emissive", "emis": 1.35, "ph": PH_GLASS, "color": (255, 224, 158, 255)},
    "atsg_lawn_turf": {"diff": "atsg_lawn_diff", "nrm": "atsg_flat_nrm", "spec": "atsg_matte_spec", "shader": "normal_spec", "spec_mult": 0.08, "bump": 0.30, "ph": PH_CONCRETE, "color": (68, 112, 56, 255)},
}


def empty_buckets() -> dict[str, ArchMeshBucket]:
    """Return a clean dict of ArchMeshBucket instances for every St. George material."""
    return {k: ArchMeshBucket(k, [], [], []) for k in STGEORGE_MATERIALS}


def _tex_ashlar(base_rgb: tuple[int, int, int], joint_rgb: tuple[int, int, int], step_y: int, step_x: int, seed: int, rusticated: bool = False) -> tuple[Image.Image, Image.Image]:
    rng = np.random.default_rng(seed)
    arr = np.zeros((256, 256, 3), dtype=np.float32)
    arr[:, :] = base_rgb
    noise = rng.normal(0.0, 5.0 if not rusticated else 7.0, size=(256, 256, 1))
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    drw = ImageDraw.Draw(img)

    # Normal map base (128, 128, 255)
    nrm = Image.new("RGB", (256, 256), (128, 128, 255))
    nd = ImageDraw.Draw(nrm)

    jw = 3 if rusticated else 2
    for row_idx, y in enumerate(range(0, 256, step_y)):
        drw.rectangle([0, y, 255, min(255, y + jw - 1)], fill=joint_rgb)
        nd.rectangle([0, y, 255, min(255, y + jw)], fill=(128, 86 if rusticated else 104, 255))
        nd.line([(0, min(255, y + jw + 1)), (255, min(255, y + jw + 1))], fill=(128, 152, 255))
        off = (step_x // 2) if (row_idx % 2) else 0
        for x in range(off, 256, step_x):
            drw.rectangle([x, y, min(255, x + jw - 1), min(255, y + step_y - 1)], fill=joint_rgb)
            nd.rectangle([x, y, min(255, x + jw), min(255, y + step_y - 1)], fill=(96, 128, 255))
    return img, nrm


def _tex_standing_seam_copper() -> tuple[Image.Image, Image.Image]:
    rng = np.random.default_rng(18)
    base = np.zeros((256, 256, 3), dtype=np.float32)
    base[:, :] = (114, 160, 142)  # Authentic St. George weathered verdigris copper
    # Subtle vertical oxidation variation
    col_var = rng.normal(0.0, 6.0, size=(1, 256, 3))
    fine = rng.normal(0.0, 4.0, size=(256, 256, 1))
    arr = np.clip(base + col_var + fine, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    drw = ImageDraw.Draw(img)
    nrm = Image.new("RGB", (256, 256), (128, 128, 255))
    nd = ImageDraw.Draw(nrm)
    for x in range(0, 256, 32):
        drw.line([(x, 0), (x, 255)], fill=(76, 114, 102), width=2)
        drw.line([(x + 2, 0), (x + 2, 255)], fill=(138, 182, 165), width=1)
        nd.line([(x, 0), (x, 255)], fill=(75, 128, 255), width=2)
        nd.line([(x + 2, 0), (x + 2, 255)], fill=(180, 128, 255), width=1)
    for y in range(0, 256, 128):
        drw.line([(0, y), (255, y)], fill=(86, 126, 112), width=1)
    return img, nrm


def _tex_slate_roof() -> tuple[Image.Image, Image.Image]:
    rng = np.random.default_rng(10)
    arr = np.zeros((256, 256, 3), dtype=np.float32)
    arr[:, :] = (64, 70, 78)
    arr = np.clip(arr + rng.normal(0.0, 5.0, size=(256, 256, 1)), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    drw = ImageDraw.Draw(img)
    nrm = Image.new("RGB", (256, 256), (128, 128, 255))
    nd = ImageDraw.Draw(nrm)
    for r, y in enumerate(range(0, 256, 24)):
        drw.line([(0, y), (255, y)], fill=(40, 44, 50), width=2)
        nd.line([(0, y), (255, y)], fill=(128, 92, 255), width=2)
        off = 16 if (r % 2) else 0
        for x in range(off, 256, 32):
            tone = int(58 + ((r * 7 + x) % 18))
            drw.rectangle([x + 1, y + 2, min(255, x + 30), min(255, y + 22)], fill=(tone, tone + 5, tone + 12))
    return img, nrm


def _tex_curtain_glass() -> Image.Image:
    img = Image.new("RGB", (256, 256), (48, 86, 102))
    d = ImageDraw.Draw(img)
    for y in range(256):
        g = int(20 * math.sin(y / 256.0 * math.pi))
        d.line([(0, y), (255, y)], fill=(42 + g, 82 + g, 98 + g))
    # Horizontal brushed aluminum spandrel band + mullions
    d.rectangle([0, 176, 255, 240], fill=(148, 156, 162))
    for y in range(180, 238, 10):
        d.line([(0, y), (255, y)], fill=(110, 118, 124), width=2)
    for x in (0, 126, 252):
        d.rectangle([x, 0, min(255, x + 5), 255], fill=(64, 68, 74))
    for y in (0, 248):
        d.rectangle([0, y, 255, min(255, y + 7)], fill=(64, 68, 74))
    return img


def _tex_courthouse_window() -> Image.Image:
    img = Image.new("RGB", (256, 256), (32, 46, 58))
    d = ImageDraw.Draw(img)
    for y in range(256):
        k = int(16 * (1.0 - y / 255.0))
        d.line([(0, y), (255, y)], fill=(28 + k, 42 + k, 54 + k))
    # Bronze/anodized outer casing + meeting rail + muntins (2x3)
    d.rectangle([0, 0, 255, 16], fill=(56, 50, 44))
    d.rectangle([0, 240, 255, 255], fill=(56, 50, 44))
    d.rectangle([0, 0, 16, 255], fill=(56, 50, 44))
    d.rectangle([240, 0, 255, 255], fill=(56, 50, 44))
    d.rectangle([0, 120, 255, 136], fill=(62, 56, 50))
    d.rectangle([124, 0, 132, 255], fill=(62, 56, 50))
    return img


def _tex_courthouse_door() -> Image.Image:
    img = Image.new("RGB", (256, 256), (92, 56, 42))
    d = ImageDraw.Draw(img)
    # Bronze transom lattice at top
    d.rectangle([16, 10, 240, 74], fill=(42, 48, 56), outline=(56, 38, 28), width=4)
    for x in range(28, 238, 26):
        d.line([(x, 12), (x, 72)], fill=(70, 62, 52), width=3)
    for y in range(22, 70, 20):
        d.line([(18, y), (238, y)], fill=(70, 62, 52), width=3)
    # Double coffered mahogany doors
    d.rectangle([16, 80, 124, 248], fill=(96, 58, 42), outline=(48, 30, 22), width=4)
    d.rectangle([132, 80, 240, 248], fill=(96, 58, 42), outline=(48, 30, 22), width=4)
    for px in (32, 148):
        for py in (96, 174):
            d.rectangle([px, py, px + 76, py + 58], fill=(78, 46, 34), outline=(124, 82, 58), width=3)
    # Brass push pulls
    d.rectangle([112, 152, 120, 186], fill=(196, 170, 96))
    d.rectangle([136, 152, 144, 186], fill=(196, 170, 96))
    return img


def _tex_clock_dial() -> Image.Image:
    img = Image.new("RGB", (256, 256), (242, 232, 206))
    d = ImageDraw.Draw(img)
    d.ellipse([8, 8, 248, 248], fill=(246, 236, 208), outline=(52, 46, 40), width=10)
    d.ellipse([24, 24, 232, 232], outline=(76, 68, 58), width=3)
    for h in range(12):
        ang = math.radians(h * 30.0 - 90.0)
        x0, y0 = 128 + 86 * math.cos(ang), 128 + 86 * math.sin(ang)
        x1, y1 = 128 + 104 * math.cos(ang), 128 + 104 * math.sin(ang)
        d.line([(x0, y0), (x1, y1)], fill=(28, 28, 30), width=5)
    # Classic hands (~10:10)
    d.line([(128, 128), (82, 92)], fill=(20, 20, 24), width=7)
    d.line([(128, 128), (186, 86)], fill=(20, 20, 24), width=5)
    d.ellipse([120, 120, 136, 136], fill=(40, 34, 28))
    return img


def _tex_marble_floor() -> Image.Image:
    rng = np.random.default_rng(77)
    arr = np.zeros((256, 256, 3), dtype=np.float32)
    arr[:, :] = (218, 212, 200)
    # Subtle Diagonal Veining
    yy, xx = np.mgrid[0:256, 0:256]
    vein = np.sin((xx * 0.05 + yy * 0.08) + np.sin(xx * 0.04) * 2.0)
    arr -= np.clip(vein[:, :, None], -1.0, 1.0) * 9.0
    arr = np.clip(arr + rng.normal(0.0, 3.0, size=(256, 256, 1)), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)
    for g in range(0, 256, 64):
        d.line([(g, 0), (g, 255)], fill=(158, 152, 142), width=2)
        d.line([(0, g), (255, g)], fill=(158, 152, 142), width=2)
    return img


def _tex_oak_wainscot() -> Image.Image:
    img = Image.new("RGB", (256, 256), (138, 92, 54))
    d = ImageDraw.Draw(img)
    for y in range(256):
        v = int(6 * math.sin(y * 0.25))
        d.line([(0, y), (255, y)], fill=(138 + v, 92 + v, 54 + v // 2))
    # Raised architectural wood rail panels
    for x in (14, 138):
        d.rectangle([x, 18, x + 104, 238], fill=(124, 80, 44), outline=(88, 56, 30), width=4)
        d.rectangle([x + 14, 34, x + 90, 222], fill=(142, 96, 56), outline=(164, 114, 70), width=2)
    return img


def _tex_coffered_ceiling() -> Image.Image:
    img = Image.new("RGB", (256, 256), (234, 228, 214))
    d = ImageDraw.Draw(img)
    for gx in (0, 128):
        for gy in (0, 128):
            d.rectangle([gx + 8, gy + 8, gx + 120, gy + 120], fill=(214, 206, 192), outline=(176, 168, 156), width=4)
            d.rectangle([gx + 22, gy + 22, gx + 106, gy + 106], fill=(238, 232, 220), outline=(188, 180, 168), width=2)
    return img


def _tex_garage_deck() -> Image.Image:
    rng = np.random.default_rng(54)
    arr = np.clip(np.full((256, 256, 3), 152.0) + rng.normal(0.0, 6.0, size=(256, 256, 1)), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(img)
    for x in range(0, 256, 64):
        d.line([(x, 20), (x, 236)], fill=(224, 198, 72), width=4)
    d.line([(0, 128), (255, 128)], fill=(210, 210, 206), width=2)
    return img


def build_stgeorge_ytd(out_stream_dir: Path, cwxml_dir: Path | None = None, ytd_name: str = SHARED_YTD_NAME) -> Path:
    """Compile the cohesive St. George Civic District texture dictionary via `texconv.exe`."""
    out_stream_dir.mkdir(parents=True, exist_ok=True)
    embedded: dict[str, EmbeddedTexture] = {}

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        def _pack(key: str, img: Image.Image, fmt: str = "BC1_UNORM") -> None:
            w, h = img.size
            if w > 512 or h > 512:
                img = img.resize((512, 512), Image.Resampling.LANCZOS)
            png_p = tmp / f"{key}.png"
            img.save(png_p)
            subprocess.run(
                [str(TEXCONV_EXE), "-f", fmt, "-m", "0", "-y", "-o", str(tmp), str(png_p)],
                capture_output=True,
                check=True,
            )
            dds_p = tmp / f"{key}.dds"
            embedded[key] = EmbeddedTexture(
                name=key,
                width=img.width,
                height=img.height,
                data=DataSource.create(dds_p.read_bytes(), name=f"{key}.dds"),
            )

        lime_diff, lime_nrm = _tex_ashlar((220, 212, 196), (176, 168, 154), 32, 64, 1801, rusticated=False)
        rust_diff, rust_nrm = _tex_ashlar((206, 198, 182), (144, 136, 124), 40, 80, 1802, rusticated=True)
        tc_diff, _ = _tex_ashlar((234, 230, 222), (186, 182, 174), 32, 64, 1001, rusticated=False)
        cop_diff, seam_nrm = _tex_standing_seam_copper()
        slate_diff, slate_nrm = _tex_slate_roof()

        _pack("atsg_lime_diff", lime_diff)
        _pack("atsg_lime_nrm", lime_nrm)
        _pack("atsg_rust_diff", rust_diff)
        _pack("atsg_rust_nrm", rust_nrm)
        _pack("atsg_tc_diff", tc_diff)
        _pack("atsg_cop_diff", cop_diff)
        _pack("atsg_seam_nrm", seam_nrm)
        _pack("atsg_slate_diff", slate_diff)
        _pack("atsg_slate_nrm", slate_nrm)

        # Brick from local CC0 brick_wall tuned into historic Borough Hall red-ochre and 130 buff brick
        bw_diff_p = CC0_TEXTURES_DIR / "brick_wall" / "brick_wall_diffuse.jpg"
        bw_nrm_p = CC0_TEXTURES_DIR / "brick_wall" / "brick_wall_normal_dx.jpg"
        if bw_diff_p.exists() and bw_nrm_p.exists():
            bw = Image.open(bw_diff_p).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS)
            arr_b = np.asarray(bw, dtype=np.float32)
            # Warm Borough Hall red-ochre brick
            red_b = np.clip(arr_b * np.array([1.05, 0.72, 0.62]), 0, 255).astype(np.uint8)
            # Pale buff brick for 130 Stuyvesant
            buff_b = np.clip(175 + (arr_b - arr_b.mean()) * 0.45 + np.array([28, 22, 6]), 0, 255).astype(np.uint8)
            _pack("atsg_brick_diff", Image.fromarray(red_b, "RGB"))
            _pack("atsg_buff_diff", Image.fromarray(buff_b, "RGB"))
            _pack("atsg_brick_nrm", Image.open(bw_nrm_p).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS))
        else:
            b_diff, b_nrm = _tex_ashlar((148, 72, 56), (178, 170, 160), 16, 48, 1002)
            bf_diff, _ = _tex_ashlar((216, 206, 178), (192, 184, 160), 16, 48, 1302)
            _pack("atsg_brick_diff", b_diff)
            _pack("atsg_buff_diff", bf_diff)
            _pack("atsg_brick_nrm", b_nrm)

        # Architectural bronze rainscreen & panel normal
        bronze_diff, panel_nrm = _tex_ashlar((134, 78, 44), (72, 42, 24), 48, 96, 2601, rusticated=False)
        _pack("atsg_bronze_diff", bronze_diff)
        _pack("atsg_panel_nrm", panel_nrm)

        # Precast concrete & granite
        cc_diff_p = CC0_TEXTURES_DIR / "sidewalk_concrete" / "sidewalk_concrete_diffuse.jpg"
        cc_nrm_p = CC0_TEXTURES_DIR / "sidewalk_concrete" / "sidewalk_concrete_normal_dx.jpg"
        if cc_diff_p.exists() and cc_nrm_p.exists():
            ci = Image.open(cc_diff_p).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS)
            arr_c = np.asarray(ci, dtype=np.float32)
            _pack("atsg_conc_diff", Image.fromarray(np.clip(arr_c * 1.05, 0, 255).astype(np.uint8)))
            _pack("atsg_gran_diff", Image.fromarray(np.clip(arr_c * 0.94 + np.array([10, 8, 6]), 0, 255).astype(np.uint8)))
            _pack("atsg_conc_nrm", Image.open(cc_nrm_p).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS))
        else:
            cd, cn = _tex_ashlar((188, 186, 180), (144, 142, 136), 64, 64, 2602)
            _pack("atsg_conc_diff", cd)
            _pack("atsg_gran_diff", cd)
            _pack("atsg_conc_nrm", cn)

        _pack("atsg_cglass_diff", _tex_curtain_glass())
        _pack("atsg_cwin_diff", _tex_courthouse_window())
        _pack("atsg_door_diff", _tex_courthouse_door())
        _pack("atsg_roof_diff", Image.new("RGB", (64, 64), (78, 82, 86)))
        _pack("atsg_gdeck_diff", _tex_garage_deck())
        _pack("atsg_steel_diff", Image.new("RGB", (64, 64), (174, 180, 186)))
        _pack("atsg_brass_diff", Image.new("RGB", (64, 64), (188, 158, 82)))
        _pack("atsg_marble_diff", _tex_marble_floor())
        _pack("atsg_oak_diff", _tex_oak_wainscot())
        _pack("atsg_plast_diff", Image.new("RGB", (64, 64), (228, 222, 210)))
        _pack("atsg_coff_diff", _tex_coffered_ceiling())
        _pack("atsg_clock_diff", _tex_clock_dial())
        _pack("atsg_emis_diff", Image.new("RGB", (64, 64), (255, 224, 158)))

        lw_p = CC0_TEXTURES_DIR / "lawn_grass" / "lawn_grass_diffuse.jpg"
        if lw_p.exists():
            _pack("atsg_lawn_diff", Image.open(lw_p).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS))
        else:
            _pack("atsg_lawn_diff", Image.new("RGB", (64, 64), (68, 112, 56)))

        _pack("atsg_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atsg_matte_spec", Image.new("RGB", (32, 32), (38, 62, 48)))
        _pack("atsg_glazed_spec", Image.new("RGB", (32, 32), (96, 120, 92)))
        _pack("atsg_metal_spec", Image.new("RGB", (32, 32), (165, 188, 145)))
        _pack("atsg_glass_spec", Image.new("RGB", (32, 32), (210, 220, 160)))

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, ytd_name)
    return out_stream_dir / f"{ytd_name}.ytd"


def _make_stgeorge_shader(mat_name: str) -> ShaderInst:
    spec = STGEORGE_MATERIALS[mat_name]
    if spec["shader"] == "emissive":
        params = [
            ShaderParameter("DiffuseSampler", spec["diff"]),
            ShaderParameter("matMaterialColorScale", Vector((1.0, 0.0, 0.0, 1.0))),
            ShaderParameter("HardAlphaBlend", Vector((0.0, 0.0, 0.0, 0.0))),
            ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
            ShaderParameter("emissiveMultiplier", Vector((float(spec.get("emis", 1.5)), 0.0, 0.0, 0.0))),
            ShaderParameter("globalAnimUV1", Vector((0.0, 1.0, 0.0, 0.0))),
            ShaderParameter("globalAnimUV0", Vector((1.0, 0.0, 0.0, 0.0))),
        ]
        return ShaderInst(
            name="emissive",
            preset_filename="emissive.sps",
            render_bucket=RenderBucket.OPAQUE,
            parameters=params,
        )

    params = [
        ShaderParameter("DiffuseSampler", spec["diff"]),
        ShaderParameter("BumpSampler", spec["nrm"]),
        ShaderParameter("SpecSampler", spec["spec"]),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((float(spec.get("bump", 0.65)), 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((float(spec.get("spec_mult", 0.25)), 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((28.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.75, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec",
        preset_filename="normal_spec.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=params,
    )


def build_stgeorge_ydr(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    daylight_ao: tuple[int, int, int, int] = (232, 232, 232, 255),
) -> tuple[Path, tuple[float, float, float], tuple[float, float, float], int]:
    """Compile St. George `ArchMeshBucket` geometry into `.ydr` + optional `.ydr.xml`."""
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

        shader_idx = len(shaders)
        shaders.append(_make_stgeorge_shader(mat_name))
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


def build_stgeorge_ybn(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    world_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    heading_deg_ccw: float = 0.0,
    room_id: int = 0,
) -> tuple[Path, int]:
    """Compile simplified St. George collision geometry into `.ybn` (`BoundComposite` + `BVH`)."""
    ox, oy, oz = world_offset
    rad = math.radians(float(heading_deg_ccw))
    c_r, s_r = math.cos(rad), math.sin(rad)

    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[int, CollisionMaterial] = {}

    for mat_name, b in buckets.items():
        if not b.collidable or not b.faces:
            continue
        ph_id = int(STGEORGE_MATERIALS.get(mat_name, {}).get("ph", PH_CONCRETE))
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
    rad_b = math.dist(bb_min, bb_max) * 0.5
    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    first_mat = next(iter(mat_cache.values()))

    bvh = AssetBoundBvh(
        material=first_mat,
        centroid=center,
        radius_around_centroid=rad_b,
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
        radius_around_centroid=rad_b,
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


def export_stgeorge_glb(buckets: dict[str, ArchMeshBucket], out_glb: Path) -> Path:
    """Export combined local St. George mesh as a `.glb` intermediate using STGEORGE_MATERIALS colors."""
    import trimesh

    scene = trimesh.Scene()
    for mat_name, b in buckets.items():
        if not b.faces:
            continue
        rgba = STGEORGE_MATERIALS.get(mat_name, {}).get("color", (180, 180, 180, 255))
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

