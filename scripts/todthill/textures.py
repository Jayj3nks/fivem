"""Shared Todt Hill Architectural Texture Dictionary Builder (`atth_shared_arch.ytd`).

Encodes all materials with DirectXTex `texconv.exe` (`BC1_UNORM`, full mipmap chain `-m 0`),
capping resolution at <= 512x512 for crisp NYCHA Todt Hill Houses PBR visuals within tight VRAM budget.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from szio.gta5.drawables import EmbeddedTexture, RenderBucket, ShaderInst, ShaderParameter
from szio.gta5.textures import AssetTextureDictionary
from szio.types import DataSource, Vector

from atlas_foundation import CC0_TEXTURES_DIR, TEXCONV_EXE
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual

PH_CONCRETE = 1
PH_BRICK = 7
PH_WOOD = 53
PH_GLASS = 62
PH_METAL = 64

ATTH_MATERIALS: dict[str, dict[str, Any]] = {
    "atth_brick_todthill": {"diff": "atth_brick_diff", "nrm": "atth_brick_nrm", "spec": "atth_brick_spec", "ph": PH_BRICK, "color": (158, 76, 56, 255)},
    "atth_plinth_grey": {"diff": "atth_plinth_diff", "nrm": "atth_concrete_nrm", "spec": "atth_flat_spec", "ph": PH_CONCRETE, "color": (162, 164, 158, 255)},
    "atth_concrete_trim": {"diff": "atth_concrete_diff", "nrm": "atth_concrete_nrm", "spec": "atth_concrete_spec", "ph": PH_CONCRETE, "color": (184, 180, 172, 255)},
    "atth_roof_membrane": {"diff": "atth_roof_diff", "nrm": "atth_flat_nrm", "spec": "atth_flat_spec", "ph": PH_CONCRETE, "color": (84, 86, 90, 255)},
    "atth_window_sash": {"diff": "atth_win_diff", "nrm": "atth_flat_nrm", "spec": "atth_glass_spec", "ph": PH_GLASS, "color": (46, 68, 86, 255)},
    "atth_window_clear": {"diff": "atth_winclear_diff", "nrm": "atth_flat_nrm", "spec": "atth_glass_spec", "ph": PH_GLASS, "color": (128, 168, 196, 110), "bucket": RenderBucket.ALPHA},
    "atth_stair_window": {"diff": "atth_stairwin_diff", "nrm": "atth_flat_nrm", "spec": "atth_glass_spec", "ph": PH_GLASS, "color": (72, 92, 108, 255)},
    "atth_basement_vent": {"diff": "atth_vent_diff", "nrm": "atth_flat_nrm", "spec": "atth_flat_spec", "ph": PH_METAL, "color": (42, 46, 50, 255)},
    "atth_entry_canopy": {"diff": "atth_canopy_diff", "nrm": "atth_flat_nrm", "spec": "atth_glass_spec", "ph": PH_METAL, "color": (36, 92, 132, 255)},
    "atth_metal_dark": {"diff": "atth_metal_diff", "nrm": "atth_flat_nrm", "spec": "atth_glass_spec", "ph": PH_METAL, "color": (44, 48, 52, 255)},
    "atth_brick_int": {"diff": "atth_brick_int_diff", "nrm": "atth_brick_nrm", "spec": "atth_flat_spec", "ph": PH_BRICK, "color": (182, 146, 128, 255)},
    "atth_plaster_int": {"diff": "atth_plaster_diff", "nrm": "atth_plaster_nrm", "spec": "atth_flat_spec", "ph": PH_CONCRETE, "color": (228, 222, 210, 255)},
    "atth_ceiling_int": {"diff": "atth_ceiling_diff", "nrm": "atth_flat_nrm", "spec": "atth_flat_spec", "ph": PH_CONCRETE, "color": (238, 238, 234, 255)},
    "atth_floor_tile": {"diff": "atth_tile_diff", "nrm": "atth_flat_nrm", "spec": "atth_tile_spec", "ph": PH_CONCRETE, "color": (172, 166, 156, 255)},
    "atth_wood_floor": {"diff": "atth_wood_diff", "nrm": "atth_flat_nrm", "spec": "atth_tile_spec", "ph": PH_WOOD, "color": (154, 116, 78, 255)},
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


def make_shader_inst(mat_name: str) -> ShaderInst:
    spec = ATTH_MATERIALS[mat_name]
    is_alpha = spec.get("bucket", RenderBucket.OPAQUE) == RenderBucket.ALPHA
    params = [
        ShaderParameter("DiffuseSampler", spec["diff"]),
        ShaderParameter("BumpSampler", spec["nrm"]),
        ShaderParameter("SpecSampler", spec["spec"]),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((0.75, 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((0.28 if not is_alpha else 0.55, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((24.0 if not is_alpha else 48.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec" if not is_alpha else "normal_spec_tnt",
        preset_filename="normal_spec.sps" if not is_alpha else "normal_spec_tnt.sps",
        render_bucket=RenderBucket.OPAQUE,  # Keep OPAQUE with crisp low-glare sash/glass for Rage shader stability
        parameters=params,
    )


def build_atth_shared_ytd(out_stream_dir: Path, cwxml_dir: Path | None = None, ytd_name: str = "atth_shared_arch") -> Path:
    """Build Todt Hill shared `.ytd` (`BC1_UNORM`/`BC3_UNORM` + full mipmaps)."""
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

        # 1. Todt Hill 1950 warm mottled red-brown brick (calibrated from CC0 brick_wall + 01.jpg..06.jpg)
        brick_diff_p = CC0_TEXTURES_DIR / "brick_wall" / "brick_wall_diffuse.jpg"
        brick_nrm_p = CC0_TEXTURES_DIR / "brick_wall" / "brick_wall_normal_dx.jpg"
        if brick_diff_p.exists():
            im = Image.open(brick_diff_p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
            arr = np.asarray(im, dtype=np.float32)
            arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.07 + 6.0, 0, 255)
            arr[:, :, 1] = np.clip(arr[:, :, 1] * 0.96, 0, 255)
            arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.92, 0, 255)
            _pack("atth_brick_diff", Image.fromarray(arr.astype(np.uint8)))
            arr_int = np.clip(arr * 0.85 + 38.0, 0, 255).astype(np.uint8)
            _pack("atth_brick_int_diff", Image.fromarray(arr_int))
        else:
            _pack("atth_brick_diff", Image.new("RGB", (64, 64), (156, 78, 58)))
            _pack("atth_brick_int_diff", Image.new("RGB", (64, 64), (182, 146, 128)))
        if brick_nrm_p.exists():
            _pack("atth_brick_nrm", Image.open(brick_nrm_p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS))
        else:
            _pack("atth_brick_nrm", Image.new("RGB", (64, 64), (128, 128, 255)))
        _pack("atth_brick_spec", Image.new("RGB", (64, 64), (36, 58, 48)))

        # 2. Concrete trim & light grey painted basement plinth (from CC0 sidewalk_concrete & stucco_plaster)
        conc_diff_p = CC0_TEXTURES_DIR / "sidewalk_concrete" / "sidewalk_concrete_diffuse.jpg"
        conc_nrm_p = CC0_TEXTURES_DIR / "sidewalk_concrete" / "sidewalk_concrete_normal_dx.jpg"
        if conc_diff_p.exists():
            cim = Image.open(conc_diff_p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
            _pack("atth_concrete_diff", cim)
            parr = np.asarray(cim, dtype=np.float32) * 0.55 + 78.0
            _pack("atth_plinth_diff", Image.fromarray(np.clip(parr, 0, 255).astype(np.uint8)))
        else:
            _pack("atth_concrete_diff", Image.new("RGB", (64, 64), (184, 180, 172)))
            _pack("atth_plinth_diff", Image.new("RGB", (64, 64), (162, 164, 158)))
        if conc_nrm_p.exists():
            _pack("atth_concrete_nrm", Image.open(conc_nrm_p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS))
        else:
            _pack("atth_concrete_nrm", Image.new("RGB", (64, 64), (128, 128, 255)))
        _pack("atth_concrete_spec", Image.new("RGB", (64, 64), (42, 68, 55)))

        # 3. Interior stucco plaster
        pl_diff_p = CC0_TEXTURES_DIR / "stucco_plaster" / "stucco_plaster_diffuse.jpg"
        pl_nrm_p = CC0_TEXTURES_DIR / "stucco_plaster" / "stucco_plaster_normal_dx.jpg"
        if pl_diff_p.exists():
            _pack("atth_plaster_diff", Image.open(pl_diff_p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS))
        else:
            _pack("atth_plaster_diff", Image.new("RGB", (64, 64), (226, 220, 208)))
        if pl_nrm_p.exists():
            _pack("atth_plaster_nrm", Image.open(pl_nrm_p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS))
        else:
            _pack("atth_plaster_nrm", Image.new("RGB", (64, 64), (128, 128, 255)))

        # 4. Crisp 1950 NYCHA white double-hung 6-over-6 sash window (256x256, matches 01.jpg..06.jpg)
        wimg = Image.new("RGB", (256, 256), (34, 48, 62))
        wd = ImageDraw.Draw(wimg)
        for y in range(256):
            tint = int(18 * (1.0 - y / 256.0))
            wd.line([(0, y), (255, y)], fill=(28 + tint, 44 + tint, 58 + tint))
        # Crisp white outer frame + meeting rail + vertical & horizontal muntins
        white = (232, 234, 236)
        wd.rectangle([0, 0, 255, 14], fill=white)
        wd.rectangle([0, 242, 255, 255], fill=white)
        wd.rectangle([0, 0, 14, 255], fill=white)
        wd.rectangle([242, 0, 255, 255], fill=white)
        wd.rectangle([0, 121, 255, 135], fill=white)
        wd.rectangle([124, 0, 132, 255], fill=(214, 218, 222))
        wd.rectangle([0, 62, 255, 67], fill=(208, 212, 216))
        wd.rectangle([0, 188, 255, 193], fill=(208, 212, 216))
        _pack("atth_win_diff", wimg)
        _pack("atth_winclear_diff", Image.new("RGB", (64, 64), (164, 194, 214)))
        _pack("atth_glass_spec", Image.new("RGB", (64, 64), (185, 210, 140)))

        # 5. Vertical stairhall wired-glass stacked lights (256x256)
        sw = Image.new("RGB", (256, 256), (62, 76, 88))
        swd = ImageDraw.Draw(sw)
        swd.rectangle([0, 0, 255, 16], fill=white)
        swd.rectangle([0, 240, 255, 255], fill=white)
        swd.rectangle([0, 0, 16, 255], fill=white)
        swd.rectangle([240, 0, 255, 255], fill=white)
        for gy in (64, 128, 192):
            swd.rectangle([0, gy - 4, 255, gy + 4], fill=white)
        _pack("atth_stairwin_diff", sw)

        # 6. Exposed basement barred utility vent/window (256x256, matches 01.jpg/02.jpg/05.jpg)
        vt = Image.new("RGB", (256, 256), (26, 30, 34))
        vd = ImageDraw.Draw(vt)
        vd.rectangle([0, 0, 255, 18], fill=(138, 140, 136))
        vd.rectangle([0, 238, 255, 255], fill=(138, 140, 136))
        vd.rectangle([0, 0, 18, 255], fill=(138, 140, 136))
        vd.rectangle([238, 0, 255, 255], fill=(138, 140, 136))
        for bx in range(44, 220, 36):
            vd.rectangle([bx - 3, 18, bx + 3, 238], fill=(82, 86, 90))
        for by in range(52, 220, 48):
            vd.rectangle([18, by - 3, 238, by + 3], fill=(72, 76, 80))
        _pack("atth_vent_diff", vt)

        # 7. Terrazzo lobby floor, oak wood apartment floor, roof membrane, NYCHA blue canopy, dark metal
        timg = Image.new("RGB", (256, 256), (174, 168, 156))
        td_draw = ImageDraw.Draw(timg)
        for g in range(0, 256, 64):
            td_draw.line([(g, 0), (g, 255)], fill=(128, 124, 118), width=2)
            td_draw.line([(0, g), (255, g)], fill=(128, 124, 118), width=2)
        _pack("atth_tile_diff", timg)
        _pack("atth_tile_spec", Image.new("RGB", (64, 64), (95, 120, 90)))

        wood = Image.new("RGB", (256, 256), (152, 114, 76))
        wod = ImageDraw.Draw(wood)
        for row in range(0, 256, 32):
            shade = 146 + ((row // 32) % 3) * 7
            wod.rectangle([0, row, 255, row + 30], fill=(shade, int(shade * 0.74), int(shade * 0.50)))
            wod.line([(0, row + 31), (255, row + 31)], fill=(102, 74, 48), width=1)
        _pack("atth_wood_diff", wood)

        roof = Image.new("RGB", (256, 256), (92, 94, 98))
        rd_draw = ImageDraw.Draw(roof)
        for rx in range(0, 256, 64):
            rd_draw.rectangle([rx, 0, rx + 62, 255], outline=(76, 78, 82), width=1)
        _pack("atth_roof_diff", roof)

        _pack("atth_canopy_diff", Image.new("RGB", (128, 128), (34, 94, 136)))
        _pack("atth_metal_diff", Image.new("RGB", (128, 128), (44, 48, 52)))
        _pack("atth_ceiling_diff", Image.new("RGB", (64, 64), (236, 236, 232)))
        _pack("atth_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atth_flat_spec", Image.new("RGB", (32, 32), (48, 76, 60)))

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, ytd_name)
    return out_stream_dir / f"{ytd_name}.ytd"
