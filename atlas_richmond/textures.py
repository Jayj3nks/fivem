"""Project Atlas Worktree 04 (atlas-richmond) — Shared Architectural Material & Texture Dictionary.

Builds `atrm_shared_arch.ytd` (BC1_UNORM / full mipmaps via Microsoft `texconv.exe`, <= 512px)
tailored to the verified material palettes of BOTH developments:
  - Richmond Terrace Houses: pale buff broad brick, warm brown end/corner return brick,
    dark red-brown base/basement brick, light gravel roof, silver aluminum coping, paired/single windows.
  - Cassidy-Lafayette Houses: uniform russet-tan brown brick, dark bronze screened balcony mesh,
    bright white EPDM roof, black steel fire escapes, single window + PTAC AC louver.
  - Shared concrete foundations/retaining walls, glazed vestibule doors, and interior apartment/lobby PBRs.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from atlas_foundation import CC0_TEXTURES_DIR, TEXCONV_EXE
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual
from szio.gta5.drawables import EmbeddedTexture, ShaderInst, ShaderParameter, RenderBucket
from szio.gta5.textures import AssetTextureDictionary
from szio.types import DataSource, Vector

# GTA V physical material IDs
PH_CONCRETE = 1
PH_BRICK = 7
PH_WOOD = 53
PH_GLASS = 62
PH_METAL = 64

ATRM_MATERIALS: dict[str, dict[str, Any]] = {
    # Richmond Terrace Exterior Materials
    "atrm_rt_brick_buff": {"diff": "atrm_rt_brick_buff_diff", "nrm": "atrm_brick_nrm", "spec": "atrm_brick_spec", "ph": PH_BRICK, "color": (196, 184, 162, 255)},
    "atrm_rt_brick_brown": {"diff": "atrm_rt_brick_brown_diff", "nrm": "atrm_brick_nrm", "spec": "atrm_brick_spec", "ph": PH_BRICK, "color": (138, 102, 78, 255)},
    "atrm_rt_brick_base": {"diff": "atrm_rt_brick_base_diff", "nrm": "atrm_brick_nrm", "spec": "atrm_brick_spec", "ph": PH_BRICK, "color": (94, 52, 42, 255)},
    "atrm_roof_rt": {"diff": "atrm_roof_rt_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_flat_spec", "ph": PH_CONCRETE, "color": (152, 150, 145, 255)},

    # Cassidy-Lafayette Exterior Materials
    "atrm_cl_brick_brown": {"diff": "atrm_cl_brick_brown_diff", "nrm": "atrm_brick_nrm", "spec": "atrm_brick_spec", "ph": PH_BRICK, "color": (158, 118, 88, 255)},
    "atrm_cl_screen": {"diff": "atrm_cl_screen_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_metal_spec", "ph": PH_METAL, "color": (68, 56, 48, 255)},
    "atrm_roof_cl": {"diff": "atrm_roof_cl_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_flat_spec", "ph": PH_CONCRETE, "color": (214, 216, 218, 255)},

    # Shared Exterior Architectural Trim, Windows, Concrete, Metal
    "atrm_concrete": {"diff": "atrm_concrete_diff", "nrm": "atrm_concrete_nrm", "spec": "atrm_concrete_spec", "ph": PH_CONCRETE, "color": (176, 172, 164, 255)},
    "atrm_coping_metal": {"diff": "atrm_coping_metal_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_metal_spec", "ph": PH_METAL, "color": (210, 214, 218, 255)},
    "atrm_fire_escape": {"diff": "atrm_fire_escape_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_metal_spec", "ph": PH_METAL, "color": (42, 44, 48, 255)},
    "atrm_win_paired": {"diff": "atrm_win_paired_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_glass_spec", "ph": PH_GLASS, "color": (38, 52, 66, 255)},
    "atrm_win_single": {"diff": "atrm_win_single_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_glass_spec", "ph": PH_GLASS, "color": (38, 52, 66, 255)},
    "atrm_win_base": {"diff": "atrm_win_base_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_glass_spec", "ph": PH_GLASS, "color": (32, 38, 44, 255)},
    "atrm_door_vestibule": {"diff": "atrm_door_vestibule_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_glass_spec", "ph": PH_METAL, "color": (52, 58, 66, 255)},

    # Interior MLO Materials
    "atrm_int_tile": {"diff": "atrm_int_tile_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_tile_spec", "ph": PH_CONCRETE, "color": (178, 172, 160, 255)},
    "atrm_int_wood": {"diff": "atrm_int_wood_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_tile_spec", "ph": PH_WOOD, "color": (154, 114, 76, 255)},
    "atrm_int_plaster": {"diff": "atrm_int_plaster_diff", "nrm": "atrm_plaster_nrm", "spec": "atrm_flat_spec", "ph": PH_CONCRETE, "color": (228, 222, 212, 255)},
    "atrm_int_brick": {"diff": "atrm_int_brick_diff", "nrm": "atrm_brick_nrm", "spec": "atrm_brick_spec", "ph": PH_BRICK, "color": (172, 138, 112, 255)},
    "atrm_int_ceiling": {"diff": "atrm_int_ceiling_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_flat_spec", "ph": PH_CONCRETE, "color": (236, 236, 232, 255)},
    "atrm_int_elev": {"diff": "atrm_int_elev_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_metal_spec", "ph": PH_METAL, "color": (164, 168, 174, 255)},
    "atrm_int_furn": {"diff": "atrm_int_furn_diff", "nrm": "atrm_flat_nrm", "spec": "atrm_flat_spec", "ph": PH_WOOD, "color": (122, 92, 68, 255)},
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


def _grade_brick_from_cc0(base_img: Image.Image, target_rgb: tuple[int, int, int], contrast: float = 1.05) -> Image.Image:
    """Re-grade CC0 brick texture luminance onto verified brick chromaticity while preserving mortar lines."""
    arr = np.asarray(base_img, dtype=np.float32)
    lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]) / 255.0
    mean_l = max(float(lum.mean()), 1e-4)
    # Center contrast around mortar/brick mean
    rel = np.clip((lum / mean_l - 1.0) * contrast + 1.0, 0.35, 1.45)
    out = np.zeros_like(arr)
    for c in range(3):
        out[..., c] = np.clip(rel * target_rgb[c], 0, 255)
    return Image.fromarray(out.astype(np.uint8), mode="RGB")


def _make_window_tex(paired: bool = False, basement: bool = False) -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (30, 44, 58) if not basement else (24, 28, 34))
    d = ImageDraw.Draw(img)
    # Subtle sky reflection gradient inside glass
    for y in range(h):
        t = int(18 * (1.0 - y / h))
        d.line([(0, y), (w - 1, y)], fill=(28 + t, 44 + t, 60 + t))
    frame_c = (46, 48, 52)
    sash_c = (64, 68, 74)
    # Outer dark anodized frame
    d.rectangle([0, 0, w - 1, 12], fill=frame_c)
    d.rectangle([0, h - 14, w - 1, h - 1], fill=frame_c)
    d.rectangle([0, 0, 10, h - 1], fill=frame_c)
    d.rectangle([w - 11, 0, w - 1, h - 1], fill=frame_c)
    # Bottom PTAC / sill louver bar (characteristic of NYCHA apartments)
    if not basement:
        d.rectangle([10, h - 42, w - 11, h - 14], fill=(56, 58, 60))
        for gx in range(18, w - 18, 12):
            d.line([(gx, h - 38), (gx, h - 18)], fill=(34, 36, 38), width=2)
    if paired:
        # Center vertical brick/metal mullion dividing 2 double-hung windows
        d.rectangle([118, 0, 138, h - 1], fill=frame_c)
        # Meeting rails for left & right sashes
        d.rectangle([10, 106, 118, 116], fill=sash_c)
        d.rectangle([138, 106, w - 11, 116], fill=sash_c)
    elif basement:
        # Security grid bars
        for gx in range(44, w - 30, 44):
            d.rectangle([gx, 10, gx + 6, h - 12], fill=(40, 42, 46))
        for gy in range(60, h - 40, 60):
            d.rectangle([10, gy, w - 11, gy + 6], fill=(40, 42, 46))
    else:
        # Single double-hung meeting rail + inner muntin
        d.rectangle([10, 106, w - 11, 116], fill=sash_c)
        d.rectangle([124, 10, 132, h - 42], fill=sash_c)
    return img


def build_atrm_shared_ytd(out_stream_dir: Path, cwxml_dir: Path | None = None, ytd_name: str = "atrm_shared_arch") -> Path:
    """Build `atrm_shared_arch.ytd` with BC1_UNORM + full mipmaps (`texconv -m 0`)."""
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

        # 1. Brick family derived from verified CC0 brick_wall (512x512 crisp relief!)
        bw_dir = CC0_TEXTURES_DIR / "brick_wall"
        bw_diff = Image.open(bw_dir / "brick_wall_diffuse.jpg").convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        bw_nrm = Image.open(bw_dir / "brick_wall_normal_dx.jpg").convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        _pack("atrm_brick_nrm", bw_nrm)
        _pack("atrm_brick_spec", Image.new("RGB", (64, 64), (36, 56, 48)))

        _pack("atrm_rt_brick_buff_diff", _grade_brick_from_cc0(bw_diff, (186, 174, 154), contrast=0.85))
        _pack("atrm_rt_brick_brown_diff", _grade_brick_from_cc0(bw_diff, (138, 102, 78), contrast=0.90))
        _pack("atrm_rt_brick_base_diff", _grade_brick_from_cc0(bw_diff, (94, 52, 42), contrast=1.05))
        _pack("atrm_cl_brick_brown_diff", _grade_brick_from_cc0(bw_diff, (158, 118, 88), contrast=0.90))
        _pack("atrm_int_brick_diff", _grade_brick_from_cc0(bw_diff, (170, 144, 120), contrast=0.75))

        # 2. Concrete & plaster from CC0
        conc_dir = CC0_TEXTURES_DIR / "sidewalk_concrete"
        conc_d = Image.open(conc_dir / "sidewalk_concrete_diffuse.jpg").convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        conc_n = Image.open(conc_dir / "sidewalk_concrete_normal_dx.jpg").convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        _pack("atrm_concrete_diff", conc_d)
        _pack("atrm_concrete_nrm", conc_n)
        _pack("atrm_concrete_spec", Image.new("RGB", (64, 64), (48, 72, 58)))

        pl_dir = CC0_TEXTURES_DIR / "stucco_plaster"
        pl_d = Image.open(pl_dir / "stucco_plaster_diffuse.jpg").convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        pl_n = Image.open(pl_dir / "stucco_plaster_normal_dx.jpg").convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        _pack("atrm_int_plaster_diff", _grade_brick_from_cc0(pl_d, (226, 220, 208), contrast=0.6))
        _pack("atrm_plaster_nrm", pl_n)

        # 3. Cassidy-Lafayette screened balcony mesh texture (woven bronze-brown screen + balcony rail bars)
        scr = Image.new("RGB", (256, 256), (48, 40, 34))
        sd = ImageDraw.Draw(scr)
        for y in range(0, 256, 8):
            sd.line([(0, y), (255, y)], fill=(72, 60, 50), width=2)
        for x in range(0, 256, 8):
            sd.line([(x, 0), (x, 255)], fill=(66, 54, 46), width=2)
        # Horizontal balcony deck edge & mid-rail
        sd.rectangle([0, 0, 255, 18], fill=(104, 96, 88))
        sd.rectangle([0, 126, 255, 136], fill=(34, 30, 28))
        sd.rectangle([0, 240, 255, 255], fill=(92, 84, 78))
        _pack("atrm_cl_screen_diff", scr)

        # 4. Windows & Lobby Doors
        _pack("atrm_win_paired_diff", _make_window_tex(paired=True, basement=False))
        _pack("atrm_win_single_diff", _make_window_tex(paired=False, basement=False))
        _pack("atrm_win_base_diff", _make_window_tex(paired=False, basement=True))

        door = Image.new("RGB", (256, 256), (36, 48, 58))
        dd = ImageDraw.Draw(door)
        # Glazed aluminum double entry doors + transom + kickplate
        dd.rectangle([0, 0, 255, 12], fill=(168, 172, 178))
        dd.rectangle([0, 48, 255, 58], fill=(168, 172, 178))
        dd.rectangle([0, 0, 14, 255], fill=(168, 172, 178))
        dd.rectangle([242, 0, 255, 255], fill=(168, 172, 178))
        dd.rectangle([122, 48, 134, 255], fill=(168, 172, 178))
        dd.rectangle([14, 160, 122, 170], fill=(184, 188, 192))
        dd.rectangle([134, 160, 242, 170], fill=(184, 188, 192))
        dd.rectangle([14, 224, 122, 255], fill=(120, 124, 130))
        dd.rectangle([134, 224, 242, 255], fill=(120, 124, 130))
        _pack("atrm_door_vestibule_diff", door)

        # 5. Roofs, Metals, Fire Escapes
        rt_roof = Image.new("RGB", (256, 256), (144, 142, 138))
        rd = ImageDraw.Draw(rt_roof)
        for y in range(0, 256, 32):
            rd.line([(0, y), (255, y)], fill=(128, 126, 122), width=1)
        _pack("atrm_roof_rt_diff", rt_roof)

        cl_roof = Image.new("RGB", (256, 256), (212, 214, 216))
        cd = ImageDraw.Draw(cl_roof)
        for y in range(0, 256, 32):
            cd.line([(0, y), (255, y)], fill=(192, 194, 198), width=2)
        _pack("atrm_roof_cl_diff", cl_roof)

        _pack("atrm_coping_metal_diff", Image.new("RGB", (128, 128), (206, 210, 214)))
        _pack("atrm_fire_escape_diff", Image.new("RGB", (128, 128), (38, 40, 44)))

        # 6. Interior textures (lobby tile, oak floor, elevator brushed steel, furniture walnut)
        timg = Image.new("RGB", (256, 256), (178, 172, 160))
        td = ImageDraw.Draw(timg)
        for g in range(0, 256, 64):
            td.line([(g, 0), (g, 255)], fill=(132, 128, 122), width=2)
            td.line([(0, g), (255, g)], fill=(132, 128, 122), width=2)
        _pack("atrm_int_tile_diff", timg)

        wood = Image.new("RGB", (256, 256), (150, 112, 74))
        wod = ImageDraw.Draw(wood)
        for row in range(0, 256, 32):
            sh = 144 + ((row // 32) % 3) * 8
            wod.rectangle([0, row, 255, row + 30], fill=(sh, int(sh * 0.74), int(sh * 0.50)))
            wod.line([(0, row + 31), (255, row + 31)], fill=(96, 68, 46), width=1)
        _pack("atrm_int_wood_diff", wood)

        elev = Image.new("RGB", (256, 256), (162, 166, 172))
        ed = ImageDraw.Draw(elev)
        ed.rectangle([0, 0, 255, 16], fill=(92, 96, 102))
        ed.rectangle([0, 0, 16, 255], fill=(92, 96, 102))
        ed.rectangle([240, 0, 255, 255], fill=(92, 96, 102))
        ed.rectangle([125, 16, 131, 255], fill=(42, 44, 48))
        _pack("atrm_int_elev_diff", elev)

        _pack("atrm_int_furn_diff", Image.new("RGB", (128, 128), (118, 88, 66)))
        _pack("atrm_int_ceiling_diff", Image.new("RGB", (64, 64), (236, 236, 232)))
        _pack("atrm_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atrm_flat_spec", Image.new("RGB", (32, 32), (48, 76, 60)))
        _pack("atrm_metal_spec", Image.new("RGB", (32, 32), (140, 160, 110)))
        _pack("atrm_glass_spec", Image.new("RGB", (32, 32), (190, 210, 140)))
        _pack("atrm_tile_spec", Image.new("RGB", (32, 32), (96, 120, 90)))

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, ytd_name)
    return out_stream_dir / f"{ytd_name}.ytd"


def make_atrm_shader(mat_name: str) -> ShaderInst:
    spec = ATRM_MATERIALS[mat_name]
    params = [
        ShaderParameter("DiffuseSampler", spec["diff"]),
        ShaderParameter("BumpSampler", spec["nrm"]),
        ShaderParameter("SpecSampler", spec["spec"]),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((0.75, 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((0.22, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((24.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec",
        preset_filename="normal_spec.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=params,
    )
