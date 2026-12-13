"""Site-specific architectural PBR texture dictionary builders (`.ytd`) for atlas-southbeach.

Each of the three independent developments (South Beach Houses, Berry Houses, New Lane Area)
receives a single consolidated shared `.ytd` packed via DirectXTex `texconv.exe` (`BC1_UNORM` /
`BC3_UNORM` with full mipmap chains `-m 0`), strictly capped at 512px (256px for sashes/tiles)
to stay well within VRAM budgets while faithfully differentiating each site's real masonry,
window frames, canopies, signage, and interior finishes.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from szio.gta5.drawables import EmbeddedTexture
from szio.gta5.textures import AssetTextureDictionary
from szio.types import DataSource

from atlas_foundation import CC0_TEXTURES_DIR, TEXCONV_EXE
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual

# GTA V physical material IDs
PH_CONCRETE = 1
PH_BRICK = 7
PH_GRASS = 42
PH_WOOD = 53
PH_GLASS = 62
PH_METAL = 64


# Material bucket specs shared across our builder; texture names resolve against each site's shared YTD.
SITE_MATERIAL_SPECS: dict[str, dict[str, Any]] = {
    "brick_main": {"diff": "sb_brick_diff", "nrm": "sb_brick_nrm", "spec": "sb_brick_spec", "ph": PH_BRICK, "color": (140, 72, 56, 255)},
    "concrete_trim": {"diff": "sb_concrete_diff", "nrm": "sb_concrete_nrm", "spec": "sb_concrete_spec", "ph": PH_CONCRETE, "color": (178, 174, 166, 255)},
    "roof_membrane": {"diff": "sb_roof_diff", "nrm": "sb_flat_nrm", "spec": "sb_flat_spec", "ph": PH_CONCRETE, "color": (132, 136, 140, 255)},
    "window_glass": {"diff": "sb_glass_diff", "nrm": "sb_flat_nrm", "spec": "sb_glass_spec", "ph": PH_GLASS, "color": (42, 62, 78, 255)},
    "entry_metal": {"diff": "sb_metal_diff", "nrm": "sb_flat_nrm", "spec": "sb_glass_spec", "ph": PH_METAL, "color": (46, 54, 62, 255)},
    "canopy_trim": {"diff": "sb_canopy_diff", "nrm": "sb_flat_nrm", "spec": "sb_concrete_spec", "ph": PH_CONCRETE, "color": (214, 212, 206, 255)},
    "signage_panel": {"diff": "sb_sign_diff", "nrm": "sb_flat_nrm", "spec": "sb_flat_spec", "ph": PH_METAL, "color": (32, 102, 72, 255)},
    "site_paving": {"diff": "sb_paver_diff", "nrm": "sb_concrete_nrm", "spec": "sb_flat_spec", "ph": PH_CONCRETE, "color": (162, 148, 134, 255)},
    "brick_int": {"diff": "sb_lobby_brick_diff", "nrm": "sb_brick_nrm", "spec": "sb_brick_spec", "ph": PH_BRICK, "color": (196, 178, 152, 255)},
    "plaster_int": {"diff": "sb_plaster_diff", "nrm": "sb_plaster_nrm", "spec": "sb_flat_spec", "ph": PH_CONCRETE, "color": (228, 222, 210, 255)},
    "ceiling_int": {"diff": "sb_ceiling_diff", "nrm": "sb_flat_nrm", "spec": "sb_flat_spec", "ph": PH_CONCRETE, "color": (238, 238, 234, 255)},
    "floor_tile": {"diff": "sb_tile_diff", "nrm": "sb_flat_nrm", "spec": "sb_tile_spec", "ph": PH_CONCRETE, "color": (184, 178, 166, 255)},
    "wood_floor": {"diff": "sb_wood_diff", "nrm": "sb_flat_nrm", "spec": "sb_tile_spec", "ph": PH_WOOD, "color": (154, 118, 82, 255)},
}


SITE_PALETTES: dict[str, dict[str, Any]] = {
    "south_beach": {
        "brick_tint": (0.86, 0.72, 0.68),  # Deep 1950s red-brown NYCHA brick
        "brick_bias": (-6, -12, -14),
        "frame_rgb": (48, 52, 58),  # Dark charcoal/bronze window frames (07 South Beach/01.jpg)
        "glass_rgb": (28, 46, 62),
        "has_ptac": False,
        "canopy_rgb": (224, 222, 216),  # White/concrete curved canopy
        "metal_rgb": (42, 74, 112),  # Blue-slate NYCHA metal entry doors (01.jpg)
        "roof_rgb": (146, 150, 154),  # Light gray elastomeric membrane (2024 ortho)
        "paver_rgb": (156, 108, 92),  # Reddish brick patio pavers + concrete
        "sign_bg": (28, 66, 110),
        "sign_text": "SOUTH BEACH HOUSES",
        "sign_sub": "NYCHA STATEN ISLAND",
        "lobby_wall_rgb": (214, 198, 176),
    },
    "berry": {
        "brick_tint": (0.94, 0.80, 0.74),  # Warm red-brown 1950/1960 brick (02 Berry/01.jpg, 02.jpg)
        "brick_bias": (4, -6, -8),
        "frame_rgb": (222, 224, 226),  # Distinct WHITE 2x2 double-hung metal windows (02 Berry/01.jpg, 02.jpg)
        "glass_rgb": (32, 48, 62),
        "has_ptac": False,
        "canopy_rgb": (212, 212, 208),  # Light concrete canopy fascia
        "metal_rgb": (64, 70, 76),  # Dark steel doors & black pipe railings
        "roof_rgb": (132, 136, 140),
        "paver_rgb": (166, 162, 154),
        "sign_bg": (148, 34, 42),  # Red & gold Berry Houses sign (02 Berry/03.jpg)
        "sign_text": "BERRY HOUSES",
        "sign_sub": "GEN. CHARLES W. BERRY",
        "lobby_wall_rgb": (222, 212, 196),
    },
    "new_lane": {
        "brick_tint": (1.06, 0.96, 0.86),  # Lighter warm tan-brown wire-cut brick (05 New Lane/01..04.jpg)
        "brick_bias": (24, 14, 2),
        "frame_rgb": (58, 52, 48),  # Dark bronze anodized aluminum frames (05 New Lane/01..04.jpg)
        "glass_rgb": (32, 76, 86),  # Distinct teal/blue-green tinted glass
        "has_ptac": True,  # Through-wall PTAC AC louver below sill!
        "canopy_rgb": (92, 62, 50),  # Dark bronze canopy + white "70 NEW LANE" pediment
        "metal_rgb": (168, 48, 36),  # Red service doors + bronze vestibule frame (05 New Lane/01.jpg)
        "roof_rgb": (118, 122, 126),
        "paver_rgb": (176, 174, 168),  # Clean poured concrete ramp & senior patio
        "sign_bg": (22, 110, 68),  # Green & gold "WELCOME TO NEW LANE SHORES" sign (04.jpg)
        "sign_text": "NEW LANE SHORES",
        "sign_sub": "70 NEW LANE SENIOR",
        "lobby_wall_rgb": (230, 218, 198),  # Warm senior center oak/cream interior tone
    },
}


def _encode_dds(png_path: Path, out_dir: Path, fmt: str = "BC1_UNORM") -> Path:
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
    dds = out_dir / (png_path.stem + ".dds")
    if res.returncode != 0 or not dds.exists():
        raise RuntimeError(f"texconv failed for {png_path}: {res.stderr} {res.stdout}")
    return dds


def _grade_rgb(img: Image.Image, mult: tuple[float, float, float], bias: tuple[int, int, int]) -> Image.Image:
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    arr[..., 0] = np.clip(arr[..., 0] * mult[0] + bias[0], 0, 255)
    arr[..., 1] = np.clip(arr[..., 1] * mult[1] + bias[1], 0, 255)
    arr[..., 2] = np.clip(arr[..., 2] * mult[2] + bias[2], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), mode="RGB")


def _make_window_sash(frame_rgb: tuple[int, int, int], glass_rgb: tuple[int, int, int], has_ptac: bool) -> Image.Image:
    wimg = Image.new("RGB", (256, 256), glass_rgb)
    wd = ImageDraw.Draw(wimg)
    glass_end = 212 if has_ptac else 255
    for y in range(glass_end):
        tint = int(18 * (1.0 - y / max(glass_end, 1)))
        wd.line([(0, y), (255, y)], fill=(min(255, glass_rgb[0] + tint), min(255, glass_rgb[1] + tint), min(255, glass_rgb[2] + tint)))
    # Outer window frame + meeting rail + vertical center mullion
    wd.rectangle([0, 0, 255, 14], fill=frame_rgb)
    wd.rectangle([0, glass_end - 14, 255, glass_end], fill=frame_rgb)
    wd.rectangle([0, 0, 14, glass_end], fill=frame_rgb)
    wd.rectangle([242, 0, 255, glass_end], fill=frame_rgb)
    mid_y = glass_end // 2
    wd.rectangle([0, mid_y - 5, 255, mid_y + 5], fill=frame_rgb)
    wd.rectangle([123, 0, 133, glass_end], fill=frame_rgb)
    # Child safety guard bars on lower half (visible on NYCHA windows in all 3 site photos!)
    for bar_y in (mid_y + 22, mid_y + 46, mid_y + 70):
        if bar_y < glass_end - 16:
            wd.line([(16, bar_y), (240, bar_y)], fill=(140, 145, 150), width=2)
    if has_ptac:
        # Stone sill band + recessed through-wall PTAC AC louver grille
        wd.rectangle([0, 212, 255, 224], fill=(176, 168, 156))
        wd.rectangle([42, 224, 214, 255], fill=(64, 62, 60))
        for lx in range(48, 210, 8):
            wd.line([(lx, 228), (lx, 252)], fill=(34, 34, 34), width=2)
    return wimg


def _make_site_sign(bg_rgb: tuple[int, int, int], title: str, subtitle: str) -> Image.Image:
    simg = Image.new("RGB", (256, 128), bg_rgb)
    sd = ImageDraw.Draw(simg)
    gold = (228, 198, 108)
    sd.rectangle([6, 6, 249, 121], outline=gold, width=4)
    sd.text((22, 34), title, fill=(248, 246, 236))
    sd.text((22, 68), subtitle, fill=gold)
    return simg


def build_site_shared_ytd(
    site_key: str,
    out_stream_dir: Path,
    cwxml_dir: Path | None,
    ytd_name: str,
) -> Path:
    """Build a site-specific shared `.ytd` for South Beach Houses, Berry Houses, or New Lane Area."""
    if site_key not in SITE_PALETTES:
        raise ValueError(f"Unknown site_key '{site_key}'")
    pal = SITE_PALETTES[site_key]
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

        # 1. CC0 Brick, Concrete, Plaster base textures graded to match each site's photographic palette
        cc0_items = [
            ("brick_wall", "sb_brick", 512, pal["brick_tint"], pal["brick_bias"]),
            ("sidewalk_concrete", "sb_concrete", 512, (1.0, 1.0, 1.0), (0, 0, 0)),
            ("stucco_plaster", "sb_plaster", 512, (1.02, 1.0, 0.96), (0, 0, 0)),
        ]
        for folder, stem, dim, mult, bias in cc0_items:
            fdir = CC0_TEXTURES_DIR / folder
            diff_p = fdir / f"{folder}_diffuse.jpg"
            nrm_p = fdir / f"{folder}_normal_dx.jpg"
            if diff_p.exists():
                im = Image.open(diff_p).convert("RGB").resize((dim, dim), Image.Resampling.LANCZOS)
                if mult != (1.0, 1.0, 1.0) or bias != (0, 0, 0):
                    im = _grade_rgb(im, mult, bias)
                _pack(f"{stem}_diff", im)
            else:
                _pack(f"{stem}_diff", Image.new("RGB", (64, 64), (150, 90, 72)))
            if nrm_p.exists():
                im = Image.open(nrm_p).convert("RGB").resize((dim, dim), Image.Resampling.LANCZOS)
                _pack(f"{stem}_nrm", im)
            else:
                _pack(f"{stem}_nrm", Image.new("RGB", (64, 64), (128, 128, 255)))
            _pack(f"{stem}_spec", Image.new("RGB", (64, 64), (42, 68, 55)))

        # 2. Site-specific windows, signage, canopies, pavers, lobby wainscot
        _pack("sb_glass_diff", _make_window_sash(pal["frame_rgb"], pal["glass_rgb"], pal["has_ptac"]))
        _pack("sb_glass_spec", Image.new("RGB", (64, 64), (195, 215, 145)))

        # Terrazzo / VCT lobby floor tile (256x256)
        timg = Image.new("RGB", (256, 256), (176, 170, 158))
        tdraw = ImageDraw.Draw(timg)
        for g in range(0, 256, 64):
            tdraw.line([(g, 0), (g, 255)], fill=(132, 128, 120), width=2)
            tdraw.line([(0, g), (255, g)], fill=(132, 128, 120), width=2)
        _pack("sb_tile_diff", timg)
        _pack("sb_tile_spec", Image.new("RGB", (64, 64), (95, 120, 90)))

        # Wood parquet flooring (256x256)
        wood = Image.new("RGB", (256, 256), (152, 114, 78))
        wod = ImageDraw.Draw(wood)
        for row in range(0, 256, 32):
            shade = 148 + ((row // 32) % 3) * 7
            wod.rectangle([0, row, 255, row + 30], fill=(shade, int(shade * 0.75), int(shade * 0.51)))
            wod.line([(0, row + 31), (255, row + 31)], fill=(98, 70, 46), width=1)
        _pack("sb_wood_diff", wood)

        # Courtyard paving / brick patio texture (256x256)
        paver = Image.new("RGB", (256, 256), pal["paver_rgb"])
        pd = ImageDraw.Draw(paver)
        for py in range(0, 256, 32):
            pd.line([(0, py), (255, py)], fill=(112, 102, 94), width=2)
        for px in range(0, 256, 64):
            pd.line([(px, 0), (px, 255)], fill=(112, 102, 94), width=2)
        _pack("sb_paver_diff", paver)

        # Lobby glazed brick / wainscot wall
        lw = Image.new("RGB", (128, 128), pal["lobby_wall_rgb"])
        lwd = ImageDraw.Draw(lw)
        for ly in range(0, 128, 16):
            lwd.line([(0, ly), (127, ly)], fill=(168, 156, 138), width=1)
        _pack("sb_lobby_brick_diff", lw)

        _pack("sb_roof_diff", Image.new("RGB", (128, 128), pal["roof_rgb"]))
        _pack("sb_metal_diff", Image.new("RGB", (128, 128), pal["metal_rgb"]))
        _pack("sb_canopy_diff", Image.new("RGB", (128, 128), pal["canopy_rgb"]))
        _pack("sb_sign_diff", _make_site_sign(pal["sign_bg"], pal["sign_text"], pal["sign_sub"]))
        _pack("sb_ceiling_diff", Image.new("RGB", (64, 64), (236, 236, 232)))
        _pack("sb_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("sb_flat_spec", Image.new("RGB", (32, 32), (48, 76, 60)))

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, ytd_name)
    return out_stream_dir / f"{ytd_name}.ytd"
