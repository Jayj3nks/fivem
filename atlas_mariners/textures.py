"""Shared Architectural Texture Dictionary (`atmh_shared_arch.ytd`) for Mariners Harbor Houses."""

from __future__ import annotations

import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance
from szio.gta5.drawables import EmbeddedTexture
from szio.gta5.textures import AssetTextureDictionary
from szio.types import DataSource

from atlas_foundation import CC0_TEXTURES_DIR
from atlas_foundation.asset_pipeline import _encode_dds
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import export_asset_dual
from atlas_mariners import ASSET_PREFIX

# Physical material IDs (GTA V RAGE)
PH_CONCRETE = 1
PH_BRICK = 7
PH_WOOD = 53
PH_GLASS = 62
PH_METAL = 64

MARINERS_MATERIALS: dict[str, dict] = {
    "atmh_brick_nycha": {"diff": "atmh_brick_diff", "nrm": "atmh_brick_nrm", "spec": "atmh_brick_spec", "ph": PH_BRICK, "color": (154, 80, 60, 255)},
    "atmh_brick_dark": {"diff": "atmh_brick_dark_diff", "nrm": "atmh_brick_nrm", "spec": "atmh_flat_spec", "ph": PH_BRICK, "color": (86, 52, 46, 255)},
    "atmh_concrete_trim": {"diff": "atmh_concrete_diff", "nrm": "atmh_concrete_nrm", "spec": "atmh_concrete_spec", "ph": PH_CONCRETE, "color": (176, 172, 164, 255)},
    "atmh_roof_membrane": {"diff": "atmh_roof_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_flat_spec", "ph": PH_CONCRETE, "color": (70, 72, 76, 255)},
    "atmh_window_glass": {"diff": "atmh_glass_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_glass_spec", "ph": PH_GLASS, "color": (38, 52, 64, 255)},
    "atmh_window_facility": {"diff": "atmh_glass_fac_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_glass_spec", "ph": PH_GLASS, "color": (64, 92, 112, 255)},
    "atmh_entry_metal": {"diff": "atmh_metal_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_metal_spec", "ph": PH_METAL, "color": (62, 66, 72, 255)},
    "atmh_roof_rail": {"diff": "atmh_rail_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_metal_spec", "ph": PH_METAL, "color": (178, 184, 190, 255)},
    "atmh_sign_board": {"diff": "atmh_sign_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_flat_spec", "ph": PH_METAL, "color": (42, 68, 108, 255)},
    "atmh_brick_int": {"diff": "atmh_brick_diff", "nrm": "atmh_brick_nrm", "spec": "atmh_brick_spec", "ph": PH_BRICK, "color": (164, 96, 76, 255)},
    "atmh_plaster_int": {"diff": "atmh_plaster_diff", "nrm": "atmh_plaster_nrm", "spec": "atmh_flat_spec", "ph": PH_CONCRETE, "color": (226, 220, 208, 255)},
    "atmh_ceiling_int": {"diff": "atmh_ceiling_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_flat_spec", "ph": PH_CONCRETE, "color": (236, 236, 232, 255)},
    "atmh_floor_tile": {"diff": "atmh_tile_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_tile_spec", "ph": PH_CONCRETE, "color": (166, 160, 150, 255)},
    "atmh_wood_floor": {"diff": "atmh_wood_diff", "nrm": "atmh_flat_nrm", "spec": "atmh_tile_spec", "ph": PH_WOOD, "color": (148, 110, 74, 255)},
}


def build_mariners_shared_ytd(
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    ytd_name: str = f"{ASSET_PREFIX}shared_arch",
) -> Path:
    """Compile Mariners Harbor shared architectural `.ytd` (BC1_UNORM + full mipmaps <= 512px)."""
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

        # 1. CC0 base architectural textures tuned to observed Mariners Harbor Houses tones
        cc0_specs = [
            ("brick_wall", "atmh_brick", 512, (1.20, 1.06, 1.06)),
            ("sidewalk_concrete", "atmh_concrete", 512, (1.04, 1.02, 1.00)),
            ("stucco_plaster", "atmh_plaster", 512, (1.0, 1.0, 1.0)),
        ]
        for folder, stem, dim, rgb_scale in cc0_specs:
            fdir = CC0_TEXTURES_DIR / folder
            diff_p = fdir / f"{folder}_diffuse.jpg"
            nrm_p = fdir / f"{folder}_normal_dx.jpg"
            if diff_p.exists():
                im = Image.open(diff_p).convert("RGB").resize((dim, dim), Image.Resampling.LANCZOS)
                if rgb_scale != (1.0, 1.0, 1.0):
                    r, g, b = im.split()
                    r = r.point(lambda v: min(255, int(v * rgb_scale[0])))
                    g = g.point(lambda v: min(255, int(v * rgb_scale[1])))
                    b = b.point(lambda v: min(255, int(v * rgb_scale[2])))
                    im = Image.merge("RGB", (r, g, b))
                    im = ImageEnhance.Color(im).enhance(0.95)
                _pack(f"{stem}_diff", im)
            else:
                _pack(f"{stem}_diff", Image.new("RGB", (128, 128), (154, 80, 60)))

            if nrm_p.exists():
                im = Image.open(nrm_p).convert("RGB").resize((dim, dim), Image.Resampling.LANCZOS)
                _pack(f"{stem}_nrm", im)
            else:
                _pack(f"{stem}_nrm", Image.new("RGB", (64, 64), (128, 128, 255)))
            _pack(f"{stem}_spec", Image.new("RGB", (64, 64), (38, 64, 52)))

        # Darker header/louver brick accent
        b_dark = Image.new("RGB", (128, 128), (82, 52, 46))
        bd = ImageDraw.Draw(b_dark)
        for y in range(0, 128, 16):
            bd.line([(0, y), (127, y)], fill=(58, 38, 34), width=2)
        _pack("atmh_brick_dark_diff", b_dark)

        # 2. Dark bronze/charcoal 2x2 double-hung NYCHA sash window (256x256)
        wimg = Image.new("RGB", (256, 256), (34, 46, 58))
        wd = ImageDraw.Draw(wimg)
        for y in range(256):
            tint = int(16 * (1.0 - y / 256.0))
            wd.line([(0, y), (255, y)], fill=(30 + tint, 44 + tint, 58 + tint))
        # Dark charcoal outer frame + meeting rail + vertical muntin
        frame_c = (48, 50, 54)
        wd.rectangle([0, 0, 255, 16], fill=frame_c)
        wd.rectangle([0, 240, 255, 255], fill=frame_c)
        wd.rectangle([0, 0, 16, 255], fill=frame_c)
        wd.rectangle([240, 0, 255, 255], fill=frame_c)
        wd.rectangle([0, 122, 255, 134], fill=(56, 58, 62))
        wd.rectangle([123, 0, 133, 255], fill=(54, 56, 60))
        _pack("atmh_glass_diff", wimg)
        _pack("atmh_glass_spec", Image.new("RGB", (64, 64), (195, 215, 145)))

        # Bright Day Care / Community Center facility window sash (256x256)
        wf = Image.new("RGB", (256, 256), (62, 92, 114))
        wfd = ImageDraw.Draw(wf)
        for y in range(256):
            tint = int(28 * (1.0 - y / 256.0))
            wfd.line([(0, y), (255, y)], fill=(52 + tint, 82 + tint, 104 + tint))
        wfd.rectangle([0, 0, 255, 14], fill=(165, 170, 176))
        wfd.rectangle([0, 242, 255, 255], fill=(165, 170, 176))
        wfd.rectangle([0, 0, 14, 255], fill=(165, 170, 176))
        wfd.rectangle([242, 0, 255, 255], fill=(165, 170, 176))
        wfd.rectangle([122, 0, 134, 255], fill=(155, 160, 166))
        _pack("atmh_glass_fac_diff", wf)

        # 3. Roof membrane with subtle roll seams (256x256)
        roof = Image.new("RGB", (256, 256), (72, 74, 78))
        rd = ImageDraw.Draw(roof)
        for x in range(0, 256, 64):
            rd.line([(x, 0), (x, 255)], fill=(58, 60, 64), width=2)
        _pack("atmh_roof_diff", roof)

        # 4. Architectural metals (entry doors/canopy & galvanized rooftop safety rail)
        _pack("atmh_metal_diff", Image.new("RGB", (128, 128), (58, 62, 68)))
        _pack("atmh_rail_diff", Image.new("RGB", (128, 128), (182, 188, 194)))
        _pack("atmh_metal_spec", Image.new("RGB", (64, 64), (160, 175, 130)))

        # 5. Terrazzo lobby tile (256x256) + oak parquet wood (256x256) + ceiling (64x64)
        timg = Image.new("RGB", (256, 256), (166, 160, 150))
        td = ImageDraw.Draw(timg)
        for g in range(0, 256, 64):
            td.line([(g, 0), (g, 255)], fill=(122, 118, 112), width=2)
            td.line([(0, g), (255, g)], fill=(122, 118, 112), width=2)
        _pack("atmh_tile_diff", timg)
        _pack("atmh_tile_spec", Image.new("RGB", (64, 64), (90, 115, 85)))

        wood = Image.new("RGB", (256, 256), (148, 110, 74))
        wod = ImageDraw.Draw(wood)
        for row in range(0, 256, 32):
            shade = 142 + ((row // 32) % 3) * 8
            wod.rectangle([0, row, 255, row + 30], fill=(shade, int(shade * 0.74), int(shade * 0.50)))
            wod.line([(0, row + 31), (255, row + 31)], fill=(96, 68, 44), width=1)
        _pack("atmh_wood_diff", wood)
        _pack("atmh_ceiling_diff", Image.new("RGB", (64, 64), (234, 234, 230)))

        # 6. Facility signage atlas (512x256, 4 quadrants: Q0=Mgmt, Q1=CommCtr, Q2=DayCare, Q3=Boiler/NYCHA)
        simg = Image.new("RGB", (512, 256), (26, 54, 94))
        sd = ImageDraw.Draw(simg)
        quads = [
            (0, 0, (24, 58, 108), "NYCHA MARINERS HARBOR", "MANAGEMENT OFFICE | 200 LOCKMAN"),
            (256, 0, (142, 46, 38), "CORNERSTONE COMMUNITY CTR", "MARINERS HARBOR | 157 BRABANT"),
            (0, 128, (32, 104, 78), "MARINERS HARBOR DAY CARE", "EARLY CHILDHOOD | 166 LOCKMAN"),
            (256, 128, (56, 60, 68), "NYCHA MARINERS HARBOR", "FACILITIES & BOILER PLANT"),
        ]
        for qx, qy, bg, l1, l2 in quads:
            sd.rectangle([qx + 4, qy + 4, qx + 252, qy + 124], fill=bg, outline=(235, 238, 242), width=3)
            sd.text((qx + 18, qy + 38), l1, fill=(248, 250, 255))
            sd.text((qx + 18, qy + 68), l2, fill=(215, 228, 244))
        _pack("atmh_sign_diff", simg)

        _pack("atmh_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atmh_flat_spec", Image.new("RGB", (32, 32), (48, 76, 60)))

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, ytd_name)
    return out_stream_dir / f"{ytd_name}.ytd"
