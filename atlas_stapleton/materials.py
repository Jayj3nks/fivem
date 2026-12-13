"""Shared NYCHA Stapleton Houses materials, textures (`.ytd`), shaders, and RSC7 mesh compilers.

Reuses verified CC0 base textures (`brick_wall`, `sidewalk_concrete`, `stucco_plaster`,
`asphalt_worn`, `lawn_grass`) plus procedural Stapleton-specific architectural textures
(dark Floor 1 brick base, red-framed stairhall curtain wall, cutout wire-mesh gallery
guardrails, cutout black steel picket fence, cutout court chain-link fencing, court markings,
terrazzo stair treads, and NYCHA Stapleton signage).

All `.ytd` textures are encoded to DDS (`BC1_UNORM` / `BC3_UNORM` RGBA) with full mipmaps
(`texconv -m 0`) and stay compactly under the budget (`< 3.5 MB` for the entire district).
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageEnhance, ImageOps
from szio.gta5 import (
    AssetBoundBvh,
    AssetBoundComposite,
    AssetDrawable,
    AssetTextureDictionary,
    BoundPrimitive,
    BoundPrimitiveType,
    BoundVertex,
    CollisionMaterial,
    CollisionMaterialFlags,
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
from szio.types import DataSource, Matrix, Vector

from atlas_foundation import CC0_TEXTURES_DIR
from atlas_foundation.asset_pipeline import (
    WORLD_COLLISION_FLAGS,
    WORLD_COLLISION_INCLUDE_FLAGS,
    ArchMeshBucket,
    _compute_normals_and_tangents,
    _encode_dds,
    export_asset_dual,
)

ATST_YTD_NAME = "atst_shared_arch"

# GTA V vertex Colour0 encodes ambient occlusion, NOT RGB albedo:
# R = daylight sun AO (232 = crisp outdoor sun, 185 = sheltered interior)
# G = artificial/night AO (8 = dark at night unless lit, 195 = warm interior bounce)
# B = sky fill, A = 255
EXTERIOR_DAYLIGHT_AO: tuple[int, int, int, int] = (232, 8, 225, 255)
INTERIOR_DAYLIGHT_AO: tuple[int, int, int, int] = (182, 196, 218, 255)
EMISSIVE_DAYLIGHT_AO: tuple[int, int, int, int] = (255, 255, 255, 255)

ATST_MATERIALS: dict[str, dict[str, Any]] = {
    # Exterior masonry & envelope
    "atst_brick_upper": {
        "shader": "normal_spec.sps",
        "diff": "atst_brick_upper_diff",
        "nrm": "atst_brick_nrm",
        "spec": "atst_brick_spec",
        "ph": 7,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (166, 94, 74, 255),
    },
    "atst_brick_base": {
        "shader": "normal_spec.sps",
        "diff": "atst_brick_base_diff",
        "nrm": "atst_brick_nrm",
        "spec": "atst_brick_spec",
        "ph": 7,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (110, 62, 54, 255),
    },
    "atst_concrete_trim": {
        "shader": "normal_spec.sps",
        "diff": "atst_concrete_diff",
        "nrm": "atst_concrete_nrm",
        "spec": "atst_concrete_spec",
        "ph": 1,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (176, 172, 164, 255),
    },
    "atst_gallery_deck": {
        "shader": "normal_spec.sps",
        "diff": "atst_gallery_deck_diff",
        "nrm": "atst_concrete_nrm",
        "spec": "atst_concrete_spec",
        "ph": 1,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (150, 148, 142, 255),
    },
    "atst_roof_membrane": {
        "shader": "normal_spec.sps",
        "diff": "atst_roof_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_flat_spec",
        "ph": 1,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (60, 62, 66, 255),
    },
    "atst_window_glass": {
        "shader": "normal_spec.sps",
        "diff": "atst_glass_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_glass_spec",
        "ph": 62,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (38, 56, 74, 255),
    },
    "atst_stair_curtainwall": {
        "shader": "normal_spec.sps",
        "diff": "atst_stair_curtain_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_glass_spec",
        "ph": 62,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (148, 36, 36, 255),
    },
    "atst_entry_metal": {
        "shader": "normal_spec.sps",
        "diff": "atst_metal_red_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_glass_spec",
        "ph": 64,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (118, 34, 34, 255),
    },
    "atst_steel_dark": {
        "shader": "normal_spec.sps",
        "diff": "atst_steel_dark_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_glass_spec",
        "ph": 64,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (46, 48, 52, 255),
    },
    # Cutout screens & fencing (BC3 RGBA cutout)
    "atst_gallery_mesh": {
        "shader": "cutout.sps",
        "diff": "atst_gallery_mesh_diff",
        "nrm": None,
        "spec": None,
        "ph": 64,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (152, 158, 166, 255),
    },
    "atst_picket_fence": {
        "shader": "cutout.sps",
        "diff": "atst_picket_fence_diff",
        "nrm": None,
        "spec": None,
        "ph": 64,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (28, 30, 34, 255),
    },
    "atst_court_fence": {
        "shader": "cutout.sps",
        "diff": "atst_court_fence_diff",
        "nrm": None,
        "spec": None,
        "ph": 64,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (162, 168, 174, 255),
    },
    # Signage & low-glare emissive strips
    "atst_nycha_sign": {
        "shader": "default.sps",
        "diff": "atst_nycha_sign_diff",
        "nrm": None,
        "spec": None,
        "ph": 64,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (24, 62, 128, 255),
    },
    "atst_emissive_fixture": {
        "shader": "emissive.sps",
        "diff": "atst_emissive_diff",
        "nrm": None,
        "spec": None,
        "ph": 64,
        "ao": EMISSIVE_DAYLIGHT_AO,
        "emissive": 2.2,
        "color": (255, 240, 205, 255),
    },
    # Playable interior surfaces
    "atst_brick_int": {
        "shader": "normal_spec.sps",
        "diff": "atst_brick_int_diff",
        "nrm": "atst_brick_nrm",
        "spec": "atst_brick_spec",
        "ph": 7,
        "ao": INTERIOR_DAYLIGHT_AO,
        "color": (182, 134, 108, 255),
    },
    "atst_plaster_int": {
        "shader": "normal_spec.sps",
        "diff": "atst_plaster_diff",
        "nrm": "atst_plaster_nrm",
        "spec": "atst_flat_spec",
        "ph": 1,
        "ao": INTERIOR_DAYLIGHT_AO,
        "color": (222, 214, 198, 255),
    },
    "atst_ceiling_int": {
        "shader": "normal_spec.sps",
        "diff": "atst_ceiling_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_flat_spec",
        "ph": 1,
        "ao": INTERIOR_DAYLIGHT_AO,
        "color": (236, 236, 232, 255),
    },
    "atst_tile_lobby": {
        "shader": "normal_spec.sps",
        "diff": "atst_tile_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_tile_spec",
        "ph": 1,
        "ao": INTERIOR_DAYLIGHT_AO,
        "color": (166, 160, 150, 255),
    },
    "atst_wood_floor": {
        "shader": "normal_spec.sps",
        "diff": "atst_wood_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_tile_spec",
        "ph": 53,
        "ao": INTERIOR_DAYLIGHT_AO,
        "color": (152, 114, 78, 255),
    },
    "atst_stair_tread": {
        "shader": "normal_spec.sps",
        "diff": "atst_stair_tread_diff",
        "nrm": "atst_concrete_nrm",
        "spec": "atst_tile_spec",
        "ph": 1,
        "ao": INTERIOR_DAYLIGHT_AO,
        "color": (132, 134, 136, 255),
    },
    # Site grounds: courts, lawns, walkways, playgrounds
    "atst_walkway_concrete": {
        "shader": "normal_spec.sps",
        "diff": "atst_concrete_diff",
        "nrm": "atst_concrete_nrm",
        "spec": "atst_concrete_spec",
        "ph": 1,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (182, 178, 170, 255),
    },
    "atst_lawn_grass": {
        "shader": "normal_spec.sps",
        "diff": "atst_grass_diff",
        "nrm": "atst_grass_nrm",
        "spec": "atst_flat_spec",
        "ph": 31,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (74, 114, 56, 255),
    },
    "atst_court_asphalt": {
        "shader": "normal_spec.sps",
        "diff": "atst_asphalt_diff",
        "nrm": "atst_asphalt_nrm",
        "spec": "atst_flat_spec",
        "ph": 4,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (66, 68, 72, 255),
    },
    "atst_court_blue": {
        "shader": "normal_spec.sps",
        "diff": "atst_court_blue_diff",
        "nrm": "atst_asphalt_nrm",
        "spec": "atst_tile_spec",
        "ph": 4,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (52, 92, 146, 255),
    },
    "atst_court_blacktop": {
        "shader": "normal_spec.sps",
        "diff": "atst_court_blacktop_diff",
        "nrm": "atst_asphalt_nrm",
        "spec": "atst_tile_spec",
        "ph": 4,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (44, 48, 54, 255),
    },
    "atst_playground_safety": {
        "shader": "normal_spec.sps",
        "diff": "atst_playground_diff",
        "nrm": "atst_flat_nrm",
        "spec": "atst_flat_spec",
        "ph": 1,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (162, 82, 64, 255),
    },
    "atst_hoop_backboard": {
        "shader": "default.sps",
        "diff": "atst_backboard_diff",
        "nrm": None,
        "spec": None,
        "ph": 64,
        "ao": EXTERIOR_DAYLIGHT_AO,
        "color": (240, 240, 242, 255),
    },
}


def make_atst_shader(mat_name: str) -> ShaderInst:
    """Create a validated GTA V `ShaderInst` (`normal_spec.sps`, `cutout.sps`, `emissive.sps`, or `default.sps`)."""
    spec = ATST_MATERIALS[mat_name]
    preset = spec["shader"]

    if preset == "normal_spec.sps":
        return ShaderInst(
            name="normal_spec",
            preset_filename="normal_spec.sps",
            render_bucket=RenderBucket.OPAQUE,
            parameters=[
                ShaderParameter("DiffuseSampler", spec["diff"]),
                ShaderParameter("BumpSampler", spec["nrm"]),
                ShaderParameter("SpecSampler", spec["spec"]),
                ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
                ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
                ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
                ShaderParameter("bumpiness", Vector((0.75, 0.0, 0.0, 0.0))),
                ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
                ShaderParameter("specularIntensityMult", Vector((0.24, 0.0, 0.0, 0.0))),
                ShaderParameter("specularFalloffMult", Vector((24.0, 0.0, 0.0, 0.0))),
                ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
            ],
        )

    if preset == "cutout.sps":
        return ShaderInst(
            name="cutout",
            preset_filename="cutout.sps",
            render_bucket=RenderBucket.CUTOUT,
            parameters=[
                ShaderParameter("DiffuseSampler", spec["diff"]),
                ShaderParameter("matMaterialColorScale", Vector((1.0, 0.0, 0.0, 1.0))),
                ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
                ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
                ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
                ShaderParameter("globalAnimUV1", Vector((0.0, 1.0, 0.0, 0.0))),
                ShaderParameter("globalAnimUV0", Vector((1.0, 0.0, 0.0, 0.0))),
            ],
        )

    if preset == "emissive.sps":
        mult = float(spec.get("emissive", 2.0))
        return ShaderInst(
            name="emissive",
            preset_filename="emissive.sps",
            render_bucket=RenderBucket.OPAQUE,
            parameters=[
                ShaderParameter("DiffuseSampler", spec["diff"]),
                ShaderParameter("matMaterialColorScale", Vector((1.0, 0.0, 0.0, 1.0))),
                ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
                ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
                ShaderParameter("emissiveMultiplier", Vector((mult, 0.0, 0.0, 0.0))),
                ShaderParameter("globalAnimUV1", Vector((0.0, 1.0, 0.0, 0.0))),
                ShaderParameter("globalAnimUV0", Vector((1.0, 0.0, 0.0, 0.0))),
            ],
        )

    return ShaderInst(
        name="default",
        preset_filename="default.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=[
            ShaderParameter("DiffuseSampler", spec["diff"]),
            ShaderParameter("matMaterialColorScale", Vector((1.0, 0.0, 0.0, 1.0))),
            ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
            ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
            ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
            ShaderParameter("globalAnimUV1", Vector((0.0, 1.0, 0.0, 0.0))),
            ShaderParameter("globalAnimUV0", Vector((1.0, 0.0, 0.0, 0.0))),
        ],
    )


def _tint_rgb(img: Image.Image, target_tint: tuple[float, float, float]) -> Image.Image:
    """Multiply RGB channels gently while preserving brick/concrete variation."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    arr[..., 0] = np.clip(arr[..., 0] * target_tint[0], 0.0, 1.0)
    arr[..., 1] = np.clip(arr[..., 1] * target_tint[1], 0.0, 1.0)
    arr[..., 2] = np.clip(arr[..., 2] * target_tint[2], 0.0, 1.0)
    return Image.fromarray((arr * 255.0).astype(np.uint8), mode="RGB")


def _load_cc0(folder: str, kind: str, dim: int, fallback_rgb: tuple[int, int, int]) -> Image.Image:
    p = CC0_TEXTURES_DIR / folder / f"{folder}_{kind}.jpg"
    if p.exists():
        return Image.open(p).convert("RGB").resize((dim, dim), Image.Resampling.LANCZOS)
    return Image.new("RGB", (dim, dim), fallback_rgb)


def _make_gallery_mesh_rgba(dim: int = 256) -> Image.Image:
    """Cutout RGBA wire-mesh guard screen with galvanized steel rails (matching 01/03/04.jpg)."""
    img = Image.new("RGBA", (dim, dim), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Top & bottom steel rails + side stiles
    d.rectangle([0, 0, dim - 1, 14], fill=(164, 170, 178, 255))
    d.rectangle([0, dim - 16, dim - 1, dim - 1], fill=(164, 170, 178, 255))
    d.rectangle([0, 0, 10, dim - 1], fill=(148, 154, 162, 255))
    d.rectangle([dim - 11, 0, dim - 1, dim - 1], fill=(148, 154, 162, 255))
    # Mid horizontal tie rail
    d.rectangle([0, dim // 2 - 4, dim - 1, dim // 2 + 4], fill=(154, 160, 168, 255))
    # Crisp 2px galvanized square/diamond mesh grid (visible after mipmapping)
    step = 16
    for i in range(-dim, dim * 2, step):
        d.line([(i, 14), (i + dim, dim - 16)], fill=(176, 182, 190, 235), width=2)
        d.line([(i, dim - 16), (i + dim, 14)], fill=(176, 182, 190, 235), width=2)
    return img


def _make_picket_fence_rgba(dim: int = 256) -> Image.Image:
    """Cutout black painted NYCHA steel perimeter picket fence (1.10 m tall, matching 01/02/04.jpg)."""
    img = Image.new("RGBA", (dim, dim), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # End posts & top/bottom horizontal steel rails
    d.rectangle([0, 24, dim - 1, 38], fill=(28, 30, 34, 255))
    d.rectangle([0, dim - 26, dim - 1, dim - 12], fill=(28, 30, 34, 255))
    d.rectangle([0, 10, 14, dim - 1], fill=(24, 26, 30, 255))
    d.rectangle([dim - 15, 10, dim - 1, dim - 1], fill=(24, 26, 30, 255))
    # Vertical pickets every 24 px with spear/flat cap above top rail
    for x in range(24, dim - 16, 22):
        d.rectangle([x - 3, 14, x + 3, dim - 12], fill=(32, 34, 38, 255))
    return img


def _make_court_fence_rgba(dim: int = 256) -> Image.Image:
    """Cutout galvanized chain-link sport court perimeter fence (3.0 m tall)."""
    img = Image.new("RGBA", (dim, dim), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, dim - 1, 10], fill=(168, 174, 180, 255))
    d.rectangle([0, dim - 10, dim - 1, dim - 1], fill=(168, 174, 180, 255))
    d.rectangle([0, 0, 8, dim - 1], fill=(150, 156, 162, 255))
    d.rectangle([dim - 9, 0, dim - 1, dim - 1], fill=(150, 156, 162, 255))
    for i in range(-dim, dim * 2, 16):
        d.line([(i, 8), (i + dim, dim - 8)], fill=(170, 176, 184, 215), width=2)
        d.line([(i, dim - 8), (i + dim, 8)], fill=(170, 176, 184, 215), width=2)
    return img


def _make_stair_curtainwall_rgb(dim: int = 256) -> Image.Image:
    """Signature painted red mullioned stairhall glazing visible across Floors 1-8."""
    img = Image.new("RGB", (dim, dim), (24, 34, 46))
    d = ImageDraw.Draw(img)
    for y in range(dim):
        shade = int(14 * (1.0 - y / dim))
        d.line([(0, y), (dim - 1, y)], fill=(26 + shade, 38 + shade, 52 + shade))
    red_frame = (138, 34, 34)
    red_inner = (118, 28, 28)
    # Outer vertical red stiles & top/bottom rails
    d.rectangle([0, 0, 18, dim - 1], fill=red_frame)
    d.rectangle([dim - 19, 0, dim - 1, dim - 1], fill=red_frame)
    d.rectangle([0, 0, dim - 1, 16], fill=red_frame)
    d.rectangle([0, dim - 17, dim - 1, dim - 1], fill=red_frame)
    # Center vertical mullion & intermediate horizontal transom
    d.rectangle([dim // 2 - 7, 0, dim // 2 + 7, dim - 1], fill=red_inner)
    d.rectangle([0, dim // 2 - 6, dim - 1, dim // 2 + 6], fill=red_inner)
    return img


def _make_nycha_sign_rgb(dim: int = 256) -> Image.Image:
    """Blue NYCHA Stapleton Houses building plaque / exterior directory graphic."""
    img = Image.new("RGB", (dim * 2, dim), (24, 58, 122))
    d = ImageDraw.Draw(img)
    d.rectangle([6, 6, dim * 2 - 7, dim - 7], outline=(236, 238, 242), width=6)
    d.rectangle([18, 18, dim * 2 - 19, 64], fill=(236, 238, 242))
    # Geometric NYCHA-style bar bands representing crisp high-res placard graphics
    d.rectangle([28, 28, dim * 2 - 29, 54], fill=(22, 54, 114))
    d.rectangle([36, 92, dim * 2 - 36, 128], fill=(242, 244, 246))
    d.rectangle([72, 152, dim * 2 - 72, 180], fill=(214, 166, 48))
    d.rectangle([110, 200, dim * 2 - 110, 222], fill=(224, 228, 234))
    return img.resize((dim * 2, dim), Image.Resampling.LANCZOS)


def _make_court_surface_rgb(base_rgb: tuple[int, int, int], line_rgb: tuple[int, int, int], dim: int = 256) -> Image.Image:
    """Textured court acrylic surface with crisp perimeter and half-court linework."""
    asphalt = _load_cc0("asphalt_worn", "diffuse", dim, (64, 66, 70))
    gray = ImageOps.grayscale(asphalt)
    arr = np.asarray(gray, dtype=np.float32) / 255.0
    factor = 0.82 + 0.36 * arr
    rgb = np.zeros((dim, dim, 3), dtype=np.uint8)
    for c in range(3):
        rgb[..., c] = np.clip(base_rgb[c] * factor, 0, 255).astype(np.uint8)
    img = Image.fromarray(rgb, mode="RGB")
    d = ImageDraw.Draw(img)
    d.rectangle([6, 6, dim - 7, dim - 7], outline=line_rgb, width=5)
    d.line([(6, dim // 2), (dim - 7, dim // 2)], fill=line_rgb, width=4)
    d.ellipse([dim // 2 - 34, dim // 2 - 34, dim // 2 + 34, dim // 2 + 34], outline=line_rgb, width=4)
    return img


def build_atst_shared_ytd(
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    ytd_name: str = ATST_YTD_NAME,
) -> Path:
    """Build `atst_shared_arch.ytd` with mipmapped DDS textures (`BC1_UNORM` / `BC3_UNORM`)."""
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
            dds = _encode_dds(p, dds_dir, fmt=fmt)
            embedded[name] = EmbeddedTexture(
                name=name,
                width=img.width,
                height=img.height,
                data=DataSource.create(dds.read_bytes(), name=f"{name}.dds"),
            )

        # 1. Brick (Upper Floors 2-8 warm tan-reddish NYCHA brick, Base F1 darker charcoal-maroon, Interior glazed brick)
        brick_diff = _load_cc0("brick_wall", "diffuse", 256, (160, 90, 72))
        brick_nrm = _load_cc0("brick_wall", "normal_dx", 256, (128, 128, 255))
        _pack("atst_brick_upper_diff", _tint_rgb(brick_diff, (1.06, 0.94, 0.88)))
        _pack("atst_brick_base_diff", _tint_rgb(ImageEnhance.Brightness(brick_diff).enhance(0.62), (0.98, 0.78, 0.78)))
        _pack("atst_brick_int_diff", _tint_rgb(ImageEnhance.Brightness(brick_diff).enhance(1.16), (1.08, 1.02, 0.94)))
        _pack("atst_brick_nrm", brick_nrm)
        _pack("atst_brick_spec", Image.new("RGB", (64, 64), (38, 62, 50)))

        # 2. Concrete, gallery deck, interior plaster, lawn grass, asphalt
        conc_diff = _load_cc0("sidewalk_concrete", "diffuse", 256, (176, 172, 164))
        conc_nrm = _load_cc0("sidewalk_concrete", "normal_dx", 256, (128, 128, 255))
        _pack("atst_concrete_diff", conc_diff)
        _pack("atst_gallery_deck_diff", ImageEnhance.Brightness(conc_diff).enhance(0.84))
        _pack("atst_concrete_nrm", conc_nrm)
        _pack("atst_concrete_spec", Image.new("RGB", (64, 64), (36, 56, 48)))

        _pack("atst_plaster_diff", _tint_rgb(_load_cc0("stucco_plaster", "diffuse", 256, (220, 212, 198)), (1.02, 0.99, 0.92)))
        _pack("atst_plaster_nrm", _load_cc0("stucco_plaster", "normal_dx", 256, (128, 128, 255)))

        _pack("atst_grass_diff", _load_cc0("lawn_grass", "diffuse", 256, (72, 112, 54)))
        _pack("atst_grass_nrm", _load_cc0("lawn_grass", "normal_dx", 256, (128, 128, 255)))

        _pack("atst_asphalt_diff", _load_cc0("asphalt_worn", "diffuse", 256, (66, 68, 72)))
        _pack("atst_asphalt_nrm", _load_cc0("asphalt_worn", "normal_dx", 256, (128, 128, 255)))

        # 3. Architectural glass, red stair curtain wall, metal/steel trim
        wimg = Image.new("RGB", (256, 256), (32, 48, 64))
        wd = ImageDraw.Draw(wimg)
        for y in range(256):
            tint = int(16 * (1.0 - y / 256.0))
            wd.line([(0, y), (255, y)], fill=(28 + tint, 44 + tint, 62 + tint))
        wd.rectangle([0, 0, 255, 14], fill=(168, 172, 178))
        wd.rectangle([0, 242, 255, 255], fill=(168, 172, 178))
        wd.rectangle([0, 0, 12, 255], fill=(168, 172, 178))
        wd.rectangle([244, 0, 255, 255], fill=(168, 172, 178))
        wd.rectangle([0, 122, 255, 134], fill=(158, 162, 168))
        wd.rectangle([123, 0, 133, 255], fill=(148, 152, 158))
        _pack("atst_glass_diff", wimg)
        _pack("atst_glass_spec", Image.new("RGB", (64, 64), (186, 206, 138)))
        _pack("atst_stair_curtain_diff", _make_stair_curtainwall_rgb(256))

        _pack("atst_roof_diff", Image.new("RGB", (128, 128), (58, 60, 64)))
        _pack("atst_metal_red_diff", Image.new("RGB", (128, 128), (118, 34, 34)))
        _pack("atst_steel_dark_diff", Image.new("RGB", (128, 128), (44, 46, 50)))

        # 4. Interior tile, wood floor, ceiling, stair treads
        timg = Image.new("RGB", (256, 256), (170, 164, 154))
        td = ImageDraw.Draw(timg)
        for g in range(0, 256, 64):
            td.line([(g, 0), (g, 255)], fill=(128, 124, 118), width=2)
            td.line([(0, g), (255, g)], fill=(128, 124, 118), width=2)
        _pack("atst_tile_diff", timg)
        _pack("atst_tile_spec", Image.new("RGB", (64, 64), (92, 116, 86)))

        wood = Image.new("RGB", (256, 256), (148, 110, 74))
        wod = ImageDraw.Draw(wood)
        for row in range(0, 256, 32):
            shade = 144 + ((row // 32) % 3) * 8
            wod.rectangle([0, row, 255, row + 30], fill=(shade, int(shade * 0.74), int(shade * 0.50)))
            wod.line([(0, row + 31), (255, row + 31)], fill=(96, 68, 44), width=1)
        _pack("atst_wood_diff", wood)

        st_img = Image.new("RGB", (128, 128), (126, 128, 132))
        sd = ImageDraw.Draw(st_img)
        sd.rectangle([0, 0, 127, 14], fill=(214, 178, 52))
        sd.line([(0, 16), (127, 16)], fill=(68, 70, 74), width=2)
        _pack("atst_stair_tread_diff", st_img)

        _pack("atst_ceiling_diff", Image.new("RGB", (64, 64), (234, 234, 228)))
        _pack("atst_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atst_flat_spec", Image.new("RGB", (32, 32), (44, 72, 56)))

        # 5. Cutout RGBA textures (BC3_UNORM): Wire-mesh gallery guard, black steel picket fence, court fence
        _pack("atst_gallery_mesh_diff", _make_gallery_mesh_rgba(256), fmt="BC3_UNORM")
        _pack("atst_picket_fence_diff", _make_picket_fence_rgba(256), fmt="BC3_UNORM")
        _pack("atst_court_fence_diff", _make_court_fence_rgba(256), fmt="BC3_UNORM")

        # 6. Courts, tot-lots, signage, backboard, and low-glare emissive fixture
        _pack("atst_court_blue_diff", _make_court_surface_rgb((52, 92, 146), (236, 238, 242), 256))
        _pack("atst_court_blacktop_diff", _make_court_surface_rgb((44, 48, 54), (222, 176, 56), 256))
        _pack("atst_playground_diff", Image.new("RGB", (128, 128), (156, 82, 66)))
        _pack("atst_nycha_sign_diff", _make_nycha_sign_rgb(128))
        _pack("atst_emissive_diff", Image.new("RGB", (64, 64), (255, 242, 210)))

        bboard = Image.new("RGB", (128, 128), (236, 238, 242))
        bd = ImageDraw.Draw(bboard)
        bd.rectangle([4, 4, 123, 123], outline=(28, 32, 38), width=4)
        bd.rectangle([38, 58, 90, 98], outline=(210, 62, 38), width=4)
        _pack("atst_backboard_diff", bboard)

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, ytd_name)
    return out_stream_dir / f"{ytd_name}.ytd"


def export_atst_glb_preview(buckets: dict[str, ArchMeshBucket], out_glb: Path) -> Path:
    """Export grouped `ATST_MATERIALS` geometry to a colored `.glb` inspection model."""
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    scene = trimesh.Scene()
    for mat_name, b, _ in _merge_buckets_by_material(buckets):
        if not b.faces:
            continue
        mesh = trimesh.Trimesh(
            vertices=np.asarray(b.verts, dtype=np.float32),
            faces=np.asarray(b.faces, dtype=np.int32),
            process=False,
        )
        rgba = ATST_MATERIALS[mat_name]["color"]
        mesh.visual.vertex_colors = np.tile(np.array(rgba, dtype=np.uint8), (len(b.verts), 1))
        scene.add_geometry(mesh, node_name=mat_name)
    scene.export(str(out_glb))
    return out_glb


def make_bucket(mat_name: str, collidable: bool = True) -> ArchMeshBucket:
    """Create an empty `ArchMeshBucket` ready for quad/box/tri accumulation."""
    return ArchMeshBucket(material=mat_name, verts=[], uvs=[], faces=[], collidable=collidable)


def _merge_buckets_by_material(buckets: dict[str, ArchMeshBucket]) -> list[tuple[str, ArchMeshBucket, tuple[int, int, int, int]]]:
    """Merge sub-buckets that share the same material key (e.g. `atst_plaster_int__r2` -> `atst_plaster_int`)."""
    grouped: dict[str, tuple[ArchMeshBucket, tuple[int, int, int, int]]] = {}
    for key, b in buckets.items():
        if not b.faces:
            continue
        mat_name = getattr(b, "material_name", None) or key.split("__")[0]
        if mat_name not in ATST_MATERIALS:
            raise KeyError(f"Unknown Stapleton material '{mat_name}' from bucket key '{key}'")
        ao = tuple(ATST_MATERIALS[mat_name]["ao"])
        if mat_name not in grouped:
            grouped[mat_name] = (make_bucket(mat_name, collidable=b.collidable), ao)
        dst, _ = grouped[mat_name]
        base = len(dst.verts)
        dst.verts.extend(b.verts)
        dst.uvs.extend(b.uvs)
        for f0, f1, f2 in b.faces:
            dst.faces.append((base + f0, base + f1, base + f2))
    return [(m, tup[0], tup[1]) for m, tup in grouped.items()]


def build_atst_ydr_from_buckets(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    daylight_ao_override: tuple[int, int, int, int] | None = None,
) -> tuple[Path, tuple[float, float, float], tuple[float, float, float], int]:
    """Compile `ArchMeshBucket` dict into native `.ydr` (+ `.ydr.xml`) using `ATST_MATERIALS`."""
    shaders: list[ShaderInst] = []
    geoms: list[Geometry] = []
    all_pts = []
    total_tris = 0

    for mat_name, b, default_ao in _merge_buckets_by_material(buckets):
        if not b.faces:
            continue
        ao = daylight_ao_override or default_ao
        verts = np.asarray(b.verts, dtype=np.float32)
        faces = np.asarray(b.faces, dtype=np.int32)
        uvs = np.asarray(b.uvs, dtype=np.float32)
        normals, tangents = _compute_normals_and_tangents(verts, faces, uvs)
        n_v = len(verts)
        colors0 = np.tile(np.array(ao, dtype=np.uint8), (n_v, 1))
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
        shaders.append(make_atst_shader(mat_name))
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
        raise RuntimeError(f"Drawable builder for {name} received 0 triangles!")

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
        lod_thresholds={
            LodLevel.HIGH: 9998.0,
            LodLevel.MEDIUM: 9998.0,
            LodLevel.LOW: 9998.0,
            LodLevel.VERYLOW: 9998.0,
        },
        lights=[],
    )
    export_asset_dual(drawable, out_stream_dir, cwxml_dir, name)
    return out_stream_dir / f"{name}.ydr", bmin, bmax, total_tris


def build_atst_ybn_from_buckets(
    name: str,
    buckets: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    world_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    heading_deg_ccw: float = 0.0,
    default_room_id: int = 0,
    room_id_by_bucket: dict[str, int] | None = None,
) -> tuple[Path, int]:
    """Compile collision mesh buckets into native `.ybn` with optional per-bucket `RoomID` tags."""
    rad = math.radians(heading_deg_ccw)
    c_r, s_r = math.cos(rad), math.sin(rad)
    ox, oy, oz = world_offset

    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[tuple[int, int], CollisionMaterial] = {}

    for key, b in buckets.items():
        if not b.collidable or not b.faces:
            continue
        mat_name = key.split("__")[0]
        ph_id = int(ATST_MATERIALS[mat_name]["ph"])
        rid = default_room_id
        if room_id_by_bucket and key in room_id_by_bucket:
            rid = int(room_id_by_bucket[key])
        elif "__r" in key:
            try:
                rid = int(key.rsplit("__r", 1)[1])
            except ValueError:
                rid = default_room_id

        cm_key = (ph_id, rid)
        cm = mat_cache.get(cm_key)
        if cm is None:
            cm = CollisionMaterial(ph_id, 0, int(rid), 0, 0, CollisionMaterialFlags(0))
            mat_cache[cm_key] = cm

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
    rad = math.dist(bb_min, bb_max) * 0.5
    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    first_mat = next(iter(mat_cache.values()))

    bvh = AssetBoundBvh(
        material=first_mat,
        centroid=center,
        radius_around_centroid=rad,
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
        material=CollisionMaterial(0, 0, int(default_room_id), 0, 0, CollisionMaterialFlags(0)),
        centroid=center,
        radius_around_centroid=rad,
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
