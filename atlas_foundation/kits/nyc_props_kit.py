"""Project Atlas — Tier 4 NYC & Staten Island Streetscape Prop Library (`atlas_nyc_props`).

Builds 20 irreplaceable NYC / Staten Island streetscape archetypes (prefix `atnp_`) that
GTA V (Los Santos / Southern California) cannot credibly substitute:
  1.  atnp_hydrant_nyc     — NYC silver/black Dresser cast-iron fire hydrant
  2.  atnp_signal_mast     — NYC DOT M-2 dark-green fluted traffic signal pole + arm + 3-aspect yellow head + NYC street blade
  3.  atnp_ped_signal      — NYC countdown pedestrian signal post (orange hand / walking figure)
  4.  atnp_sign_parking    — NYC stacked red/white Alternate-Side Parking & No Standing sign on U-channel post
  5.  atnp_sign_oneway     — NYC black/white ONE WAY arrow + green street blade post
  6.  atnp_lamp_cobra      — NYC DOT aluminum cobra-head streetlight pole
  7.  atnp_lamp_bishop     — Historic NYC "Bishop's Crook" curved teardrop lamppost (St. George / Bay St)
  8.  atnp_bus_stop        — MTA NYC Bus Stop totem (`S40/S51/S74/S79-SBS` route bar + guidebox)
  9.  atnp_bus_shelter     — NYC DOT dark-steel & glass Bus Shelter (canopy, ad lightbox, bench)
  10. atnp_linknyc         — NYC LinkNYC Wi-Fi Kiosk (brushed aluminum + dual lit display panels)
  11. atnp_trash_dsny      — DSNY NYC green wire-mesh corner litter basket
  12. atnp_mailbox_usps    — USPS blue curved-top street collection mailbox
  13. atnp_relay_usps      — USPS olive-green steel street relay storage box
  14. atnp_bench_parks     — NYC Parks "1939 World's Fair" curved wood-slat & cast-iron bench
  15. atnp_callbox_fdny    — FDNY red cast-iron street fire-alarm callbox pedestal
  16. atnp_bodega_awning   — NYC corner bodega striped fabric awning + lit DELI/GROCERY/PIZZA fascia
  17. atnp_bodega_gate     — NYC corrugated galvanized steel roll-down storefront shutter
  18. atnp_fire_escape     — NYC black wrought-iron exterior fire escape balcony + ladder
  19. atnp_boardwalk_rail  — Staten Island FDR Boardwalk timber deck + concrete post & steel railing module
  20. atnp_tree_plane      — Northeastern London Planetree / Pin Oak deciduous street tree (NO palm trees!)

Every archetype embeds tight local-space BVH collision inside its `.ydr` (`AssetDrawable.bounds`)
so GTA V automatically transforms collision with each placed entity (zero world-origin invisible boxes,
zero overhead canopy/arm collision hazards).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.asset_pipeline import PH_CONCRETE, PH_GLASS, PH_METAL, PH_WOOD
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    generate_manifest_ymf,
    render_3d_preview_with_rage,
    validate_rsc7_with_rage,
)
from atlas_foundation.kits.mesh_kit_core import (
    KitMeshSet,
    MaterialSpec,
    PH_FOLIAGE,
    compile_kit_ytd,
    export_kit_drawable,
    load_cc0_texture,
    make_contact_sheet,
    write_kit_fxmanifest,
    write_kit_ytyp,
)

RESOURCE_NAME = "atlas_nyc_props"
YTD_NAME = "atnp_nyc_props"
YTYP_NAME = "atnp_nyc_props"

PROP_MATERIALS: dict[str, MaterialSpec] = {
    "nyc_iron_silver": MaterialSpec("nyc_iron_silver", "atnp_iron_silver_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.5, 0.55, 42.0, (192, 198, 204, 255)),
    "nyc_iron_black": MaterialSpec("nyc_iron_black", "atnp_iron_black_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.4, 0.45, 36.0, (44, 48, 54, 255)),
    "nyc_pole_green": MaterialSpec("nyc_pole_green", "atnp_pole_green_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.4, 0.40, 32.0, (36, 62, 52, 255)),
    "nyc_alum": MaterialSpec("nyc_alum", "atnp_alum_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.35, 0.60, 48.0, (176, 182, 188, 255)),
    "nyc_sig_yellow": MaterialSpec("nyc_sig_yellow", "atnp_sig_yellow_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.3, 0.45, 34.0, (228, 178, 32, 255)),
    "nyc_sig_face": MaterialSpec("nyc_sig_face", "atnp_sig_face_d", "atnp_flat_n", "atnp_glass_s", PH_GLASS, 0.2, 0.70, 56.0, (40, 40, 40, 255)),
    "nyc_ped_face": MaterialSpec("nyc_ped_face", "atnp_ped_face_d", "atnp_flat_n", "atnp_glass_s", PH_GLASS, 0.2, 0.65, 48.0, (36, 36, 40, 255)),
    "nyc_blade_green": MaterialSpec("nyc_blade_green", "atnp_blade_green_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.2, 0.42, 36.0, (22, 108, 64, 255)),
    "nyc_sign_parking": MaterialSpec("nyc_sign_parking", "atnp_sign_parking_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.2, 0.38, 30.0, (235, 235, 232, 255)),
    "nyc_sign_oneway": MaterialSpec("nyc_sign_oneway", "atnp_sign_oneway_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.2, 0.38, 30.0, (34, 34, 38, 255)),
    "mta_bus_sign": MaterialSpec("mta_bus_sign", "atnp_mta_bus_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.2, 0.45, 34.0, (28, 92, 178, 255)),
    "linknyc_panel": MaterialSpec("linknyc_panel", "atnp_linknyc_d", "atnp_flat_n", "atnp_glass_s", PH_GLASS, 0.2, 0.72, 54.0, (22, 36, 52, 255)),
    "dsny_mesh": MaterialSpec("dsny_mesh", "atnp_dsny_mesh_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.6, 0.32, 24.0, (34, 86, 56, 255)),
    "usps_blue": MaterialSpec("usps_blue", "atnp_usps_blue_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.3, 0.48, 36.0, (28, 66, 134, 255)),
    "usps_blue_plain": MaterialSpec("usps_blue_plain", "atnp_usps_plain_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.3, 0.48, 36.0, (26, 64, 134, 255)),
    "usps_olive": MaterialSpec("usps_olive", "atnp_usps_olive_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.3, 0.34, 26.0, (74, 88, 64, 255)),
    "fdny_red": MaterialSpec("fdny_red", "atnp_fdny_red_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.3, 0.50, 38.0, (194, 32, 30, 255)),
    "fdny_red_plain": MaterialSpec("fdny_red_plain", "atnp_fdny_plain_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.3, 0.50, 38.0, (192, 30, 28, 255)),
    "parks_wood": MaterialSpec("parks_wood", "atnp_parks_wood_d", "atnp_flat_n", "atnp_flat_s", PH_WOOD, 0.55, 0.20, 18.0, (132, 92, 58, 255)),
    "shelter_glass": MaterialSpec("shelter_glass", "atnp_glass_d", "atnp_flat_n", "atnp_glass_s", PH_GLASS, 0.15, 0.80, 64.0, (78, 112, 136, 255)),
    "lamp_glow": MaterialSpec("lamp_glow", "atnp_lamp_glow_d", "atnp_flat_n", "atnp_glass_s", PH_GLASS, 0.1, 0.85, 64.0, (255, 242, 206, 255)),
    "bodega_awning": MaterialSpec("bodega_awning", "atnp_bodega_awn_d", "atnp_flat_n", "atnp_flat_s", PH_CONCRETE, 0.45, 0.15, 16.0, (198, 42, 38, 255)),
    "bodega_gate": MaterialSpec("bodega_gate", "atnp_bodega_gate_d", "atnp_flat_n", "atnp_metal_s", PH_METAL, 0.65, 0.45, 32.0, (142, 146, 152, 255)),
    "concrete_post": MaterialSpec("concrete_post", "atnp_concrete_d", "atnp_concrete_n", "atnp_flat_s", PH_CONCRETE, 0.75, 0.18, 16.0, (176, 172, 164, 255)),
    "tree_bark": MaterialSpec("tree_bark", "atnp_bark_d", "atnp_bark_n", "atnp_flat_s", PH_WOOD, 0.85, 0.12, 12.0, (108, 92, 76, 255)),
    "tree_foliage": MaterialSpec("tree_foliage", "atnp_foliage_d", "atnp_flat_n", "atnp_flat_s", PH_FOLIAGE, 0.70, 0.14, 14.0, (66, 108, 54, 255)),
}


def _font(size: int, bold: bool = True) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def _generate_nyc_prop_textures() -> dict[str, tuple[Image.Image, str]]:
    """Author crisp, power-of-two NYC/Staten Island prop textures (BC1_UNORM w/ mipmaps)."""
    tex: dict[str, tuple[Image.Image, str]] = {}

    def _solid(rgb: tuple[int, int, int], sz: int = 64, noise: int = 6) -> Image.Image:
        import numpy as np
        rng = np.random.default_rng(sum(rgb) + sz)
        arr = np.zeros((sz, sz, 3), dtype=np.int16)
        arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = rgb
        if noise > 0:
            arr += rng.integers(-noise, noise + 1, size=(sz, sz, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB")

    # Flat normals & speculars
    tex["atnp_flat_n"] = (Image.new("RGB", (32, 32), (128, 128, 255)), "BC1_UNORM")
    tex["atnp_flat_s"] = (Image.new("RGB", (32, 32), (42, 68, 52)), "BC1_UNORM")
    tex["atnp_metal_s"] = (Image.new("RGB", (32, 32), (156, 178, 130)), "BC1_UNORM")
    tex["atnp_glass_s"] = (Image.new("RGB", (32, 32), (218, 230, 170)), "BC1_UNORM")

    # Verified CC0 PBR textures (concrete & real tree bark)
    tex["atnp_concrete_d"] = (load_cc0_texture("sidewalk_concrete", "diffuse", 256, (176, 172, 164)), "BC1_UNORM")
    tex["atnp_concrete_n"] = (load_cc0_texture("sidewalk_concrete", "normal", 256, (128, 128, 255)), "BC1_UNORM")
    tex["atnp_bark_d"] = (load_cc0_texture("wood_bark", "diffuse", 256, (108, 92, 76)), "BC1_UNORM")
    tex["atnp_bark_n"] = (load_cc0_texture("wood_bark", "normal", 256, (128, 128, 255)), "BC1_UNORM")

    # Painted metals
    tex["atnp_iron_silver_d"] = (_solid((194, 200, 206), 128, 10), "BC1_UNORM")
    tex["atnp_iron_black_d"] = (_solid((40, 44, 50), 128, 6), "BC1_UNORM")
    tex["atnp_pole_green_d"] = (_solid((34, 64, 52), 128, 6), "BC1_UNORM")
    tex["atnp_alum_d"] = (_solid((178, 184, 190), 128, 8), "BC1_UNORM")
    tex["atnp_sig_yellow_d"] = (_solid((232, 180, 28), 128, 5), "BC1_UNORM")
    tex["atnp_usps_olive_d"] = (_solid((72, 86, 62), 128, 6), "BC1_UNORM")
    tex["atnp_usps_plain_d"] = (_solid((26, 64, 134), 64, 4), "BC1_UNORM")
    tex["atnp_fdny_plain_d"] = (_solid((192, 30, 28), 64, 4), "BC1_UNORM")
    tex["atnp_lamp_glow_d"] = (_solid((255, 244, 210), 64, 3), "BC1_UNORM")

    # 1. NYC Traffic Signal Face (3 vertical lenses: Red / Amber / Green)
    im = Image.new("RGB", (128, 256), (22, 24, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 121, 249), outline=(228, 178, 28), width=6)
    for cy, col, rim in [(52, (215, 36, 32), (110, 20, 18)), (128, (238, 176, 24), (120, 88, 12)), (204, (32, 208, 118), (18, 98, 54))]:
        d.ellipse((32, cy - 30, 96, cy + 30), fill=rim)
        d.ellipse((38, cy - 24, 90, cy + 24), fill=col)
    tex["atnp_sig_face_d"] = (im, "BC1_UNORM")

    # 2. NYC Countdown Pedestrian Signal Face (Orange Hand + White Walk + Digits)
    im = Image.new("RGB", (256, 128), (22, 24, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((4, 4, 251, 123), outline=(48, 52, 58), width=4)
    d.rectangle((14, 14, 122, 114), fill=(16, 16, 18), outline=(56, 56, 60), width=2)
    d.rectangle((134, 14, 242, 114), fill=(16, 16, 18), outline=(56, 56, 60), width=2)
    # Orange hand silhouette on left
    d.rounded_rectangle((46, 50, 90, 96), radius=8, fill=(242, 108, 26))
    for fx in (48, 59, 70, 81):
        d.rectangle((fx, 26, fx + 7, 56), fill=(242, 108, 26))
    # Countdown digits "12" on right
    d.text((152, 34), "12", fill=(246, 122, 30), font=_font(56))
    tex["atnp_ped_face_d"] = (im, "BC1_UNORM")

    # 3. NYC Green Street-Name Blade (512x128)
    im = Image.new("RGB", (512, 128), (18, 106, 60))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, 503, 119), radius=12, outline=(242, 246, 242), width=6)
    d.text((48, 36), "VICTORY BLVD", fill=(248, 250, 248), font=_font(52))
    tex["atnp_blade_green_d"] = (im, "BC1_UNORM")

    # 4. NYC Stacked Red/White Alternate-Side Parking Sign (256x256)
    im = Image.new("RGB", (256, 256), (242, 242, 238))
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, 247, 247), outline=(198, 28, 32), width=6)
    d.rectangle((8, 8, 247, 68), fill=(198, 28, 32))
    d.text((22, 20), "NO PARKING", fill=(252, 252, 252), font=_font(32))
    d.text((34, 84), "8:30AM-10AM", fill=(198, 28, 32), font=_font(28))
    d.text((28, 124), "MON & THURS", fill=(198, 28, 32), font=_font(28))
    d.line((24, 168, 232, 168), fill=(198, 28, 32), width=3)
    d.text((48, 182), "NYC DOT", fill=(28, 34, 42), font=_font(34))
    tex["atnp_sign_parking_d"] = (im, "BC1_UNORM")

    # 5. NYC Black/White ONE WAY Sign (256x128)
    im = Image.new("RGB", (256, 128), (22, 24, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 249, 121), outline=(244, 244, 244), width=5)
    d.polygon([(22, 42), (178, 42), (178, 22), (236, 64), (178, 106), (178, 86), (22, 86)], fill=(244, 244, 244))
    d.text((36, 48), "ONE WAY", fill=(20, 22, 26), font=_font(30))
    tex["atnp_sign_oneway_d"] = (im, "BC1_UNORM")

    # 6. MTA NYC Bus Stop Sign (256x512)
    im = Image.new("RGB", (256, 512), (244, 246, 248))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 249, 505), outline=(26, 86, 174), width=8)
    # Iconic blue bus circle top
    d.ellipse((36, 24, 220, 208), fill=(26, 86, 174))
    d.rounded_rectangle((78, 66, 178, 162), radius=14, fill=(246, 248, 250))
    d.rectangle((88, 78, 168, 118), fill=(26, 86, 174))
    d.ellipse((90, 134, 106, 150), fill=(26, 86, 174))
    d.ellipse((150, 134, 166, 150), fill=(26, 86, 174))
    # Route stripes
    d.rectangle((14, 226, 241, 294), fill=(26, 86, 174))
    d.text((38, 240), "S40  S51", fill=(252, 252, 252), font=_font(40))
    d.rectangle((14, 306, 241, 372), fill=(22, 134, 198))
    d.text((36, 320), "S79-SBS", fill=(252, 252, 252), font=_font(40))
    d.text((32, 396), "BUS STOP", fill=(22, 28, 38), font=_font(36))
    d.text((42, 446), "MTA NYC", fill=(26, 86, 174), font=_font(34))
    tex["atnp_mta_bus_d"] = (im, "BC1_UNORM")

    # 7. NYC LinkNYC Wi-Fi Kiosk Screen (256x512)
    im = Image.new("RGB", (256, 512), (18, 28, 42))
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, 247, 503), outline=(42, 174, 226), width=6)
    d.rectangle((22, 28, 234, 128), fill=(24, 136, 206))
    d.text((42, 54), "LinkNYC", fill=(252, 252, 252), font=_font(42))
    d.text((32, 156), "FREE GIGABIT", fill=(122, 222, 255), font=_font(26))
    d.text((78, 194), "WI-FI", fill=(246, 250, 255), font=_font(34))
    d.rectangle((28, 254, 228, 420), fill=(28, 42, 62), outline=(66, 108, 148), width=3)
    d.text((44, 314), "STATEN ISLAND", fill=(226, 236, 248), font=_font(22))
    d.text((54, 448), "NYC.GOV", fill=(140, 184, 214), font=_font(28))
    tex["atnp_linknyc_d"] = (im, "BC1_UNORM")

    # 8. DSNY Green Wire-Mesh Litter Basket (256x256)
    im = Image.new("RGB", (256, 256), (26, 62, 42))
    d = ImageDraw.Draw(im)
    for k in range(-256, 512, 20):
        d.line((k, 0, k + 256, 256), fill=(46, 114, 72), width=4)
        d.line((k + 256, 0, k, 256), fill=(46, 114, 72), width=4)
    d.rectangle((0, 0, 255, 24), fill=(36, 92, 58))
    d.rectangle((0, 232, 255, 255), fill=(36, 92, 58))
    tex["atnp_dsny_mesh_d"] = (im, "BC1_UNORM")

    # 9. USPS Blue Mailbox (256x256)
    im = Image.new("RGB", (256, 256), (26, 64, 134))
    d = ImageDraw.Draw(im)
    d.rectangle((14, 42, 242, 128), fill=(242, 244, 248))
    d.text((34, 62), "U.S. MAIL", fill=(26, 64, 134), font=_font(38))
    d.rectangle((14, 136, 242, 152), fill=(198, 34, 38))
    tex["atnp_usps_blue_d"] = (im, "BC1_UNORM")

    # 10. FDNY Red Callbox (256x256)
    im = Image.new("RGB", (256, 256), (192, 30, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((16, 16, 239, 239), outline=(246, 232, 180), width=6)
    d.text((54, 46), "FDNY", fill=(252, 244, 210), font=_font(54))
    d.text((64, 118), "FIRE", fill=(252, 252, 252), font=_font(48))
    d.text((48, 178), "POLICE", fill=(252, 252, 252), font=_font(42))
    tex["atnp_fdny_red_d"] = (im, "BC1_UNORM")

    # 11. Parks Wood Slats & Boardwalk Timber (256x256)
    im = Image.new("RGB", (256, 256), (132, 94, 58))
    d = ImageDraw.Draw(im)
    for y in range(0, 256, 32):
        sh = 122 + ((y // 32) % 3) * 10
        d.rectangle((0, y, 255, y + 29), fill=(sh, int(sh * 0.71), int(sh * 0.44)))
        d.line((0, y + 30, 255, y + 30), fill=(64, 44, 28), width=2)
    tex["atnp_parks_wood_d"] = (im, "BC1_UNORM")

    # 12. Bus Shelter Glazing (256x256)
    im = Image.new("RGB", (256, 256), (62, 92, 114))
    d = ImageDraw.Draw(im)
    for y in range(256):
        k = int(26 * (1.0 - y / 256.0))
        d.line((0, y, 255, y), fill=(52 + k, 82 + k, 106 + k))
    d.rectangle((0, 0, 255, 255), outline=(44, 48, 54), width=12)
    tex["atnp_glass_d"] = (im, "BC1_UNORM")

    # 13. NYC Corner Bodega Striped Awning + DELI GROCERY PIZZA Fascia (512x256)
    im = Image.new("RGB", (512, 256), (202, 38, 34))
    d = ImageDraw.Draw(im)
    for x in range(0, 512, 64):
        d.rectangle((x, 0, x + 31, 178), fill=(202, 38, 34))
        d.rectangle((x + 32, 0, x + 63, 178), fill=(242, 242, 236))
    d.rectangle((0, 178, 511, 255), fill=(20, 96, 48))
    d.text((26, 198), "DELI • GROCERY • PIZZA", fill=(252, 236, 98), font=_font(36))
    tex["atnp_bodega_awn_d"] = (im, "BC1_UNORM")

    # 14. NYC Corrugated Roll-Down Storefront Shutter (256x256)
    im = Image.new("RGB", (256, 256), (144, 148, 154))
    d = ImageDraw.Draw(im)
    for y in range(0, 256, 16):
        d.rectangle((0, y, 255, y + 6), fill=(166, 170, 176))
        d.rectangle((0, y + 7, 255, y + 12), fill=(124, 128, 134))
        d.line((0, y + 14, 255, y + 14), fill=(88, 92, 98), width=2)
    tex["atnp_bodega_gate_d"] = (im, "BC1_UNORM")

    # 15. Northeastern Deciduous Oak/Plane Foliage Canopy (256x256)
    import numpy as np
    rng = np.random.default_rng(718)
    im = Image.new("RGB", (256, 256), (48, 84, 38))
    d = ImageDraw.Draw(im)
    palette = [(52, 96, 42), (68, 118, 48), (82, 132, 54), (42, 74, 34), (108, 136, 56)]
    for _ in range(420):
        cx, cy = int(rng.integers(0, 256)), int(rng.integers(0, 256))
        rx, ry = int(rng.integers(6, 18)), int(rng.integers(6, 16))
        col = palette[int(rng.integers(0, len(palette)))]
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=col)
    tex["atnp_foliage_d"] = (im, "BC1_UNORM")

    return tex


# =============================================================================
# 20 NYC & STATEN ISLAND STREETSCAPE PROP BUILDERS
# =============================================================================
def _build_hydrant_nyc() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # Fluted silver cast-iron base & barrel
    km.bucket("nyc_iron_silver").add_cylinder(0, 0, 0.0, 0.14, 0.17, 0.14, sides=12)
    km.bucket("nyc_iron_silver").add_cylinder(0, 0, 0.14, 0.72, 0.125, 0.115, sides=12)
    # Collar flange & black dome bonnet + pentagonal operating nut
    km.bucket("nyc_iron_black").add_cylinder(0, 0, 0.72, 0.77, 0.145, 0.145, sides=12)
    km.bucket("nyc_iron_black").add_cylinder(0, 0, 0.77, 0.87, 0.13, 0.06, sides=12)
    km.bucket("nyc_iron_black").add_cylinder(0, 0, 0.87, 0.93, 0.035, 0.035, sides=5)
    # Front 4.5" steamer nozzle + side 2.5" hose nozzles
    km.bucket("nyc_iron_black").add_pipe((0, -0.10, 0.52), (0, -0.22, 0.52), 0.068, sides=10)
    km.bucket("nyc_iron_black").add_pipe((-0.10, 0, 0.55), (-0.19, 0, 0.55), 0.045, sides=8)
    km.bucket("nyc_iron_black").add_pipe((0.10, 0, 0.55), (0.19, 0, 0.55), 0.045, sides=8)
    # LOD1
    km.bucket("nyc_iron_silver", 1).add_cylinder(0, 0, 0.0, 0.74, 0.13, 0.12, sides=8)
    km.bucket("nyc_iron_black", 1).add_cylinder(0, 0, 0.74, 0.92, 0.13, 0.06, sides=8)
    # Tight collision cylinder (0.17m radius, 0.93m tall)
    km.col_bucket("nyc_iron_silver").add_cylinder(0, 0, 0.0, 0.93, 0.17, 0.15, sides=8)
    return km


def _build_signal_mast() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # Fluted dark-green NYC DOT M-2 pole base + tapered mast
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.0, 0.45, 0.22, 0.16, sides=10)
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.45, 6.40, 0.13, 0.085, sides=10)
    # Cantilevered horizontal mast arm extending +4.2m over roadway (+X)
    km.bucket("nyc_pole_green").add_pipe((0.0, 0.0, 5.75), (4.20, 0.0, 6.05), 0.072, sides=8)
    km.bucket("nyc_pole_green").add_pipe((0.0, 0.0, 6.30), (2.20, 0.0, 5.92), 0.042, sides=6)
    # Yellow 3-aspect hanging traffic signal head at arm end + pole-side auxiliary head
    for hx, hz in [(3.85, 5.10), (0.35, 3.35)]:
        km.bucket("nyc_sig_yellow").add_box(hx - 0.18, hx + 0.18, -0.14, 0.14, hz, hz + 0.96)
        km.bucket("nyc_sig_face").add_quad((hx - 0.16, -0.145, hz + 0.04), (hx + 0.16, -0.145, hz + 0.04), (hx + 0.16, -0.145, hz + 0.92), (hx - 0.16, -0.145, hz + 0.92), uv_fit=True)
        km.bucket("nyc_sig_face").add_quad((hx + 0.16, 0.145, hz + 0.04), (hx - 0.16, 0.145, hz + 0.04), (hx - 0.16, 0.145, hz + 0.92), (hx + 0.16, 0.145, hz + 0.92), uv_fit=True)
    # NYC green street-name blade mounted on mast arm
    km.bucket("nyc_blade_green").add_box(1.20, 2.55, -0.02, 0.02, 5.45, 5.78, uv_fit_faces={"south", "north"})
    # LOD1
    km.bucket("nyc_pole_green", 1).add_cylinder(0, 0, 0.0, 6.40, 0.14, 0.09, sides=6)
    km.bucket("nyc_pole_green", 1).add_pipe((0, 0, 5.85), (4.20, 0, 6.05), 0.07, sides=6)
    km.bucket("nyc_sig_yellow", 1).add_box(3.67, 4.03, -0.14, 0.14, 5.10, 6.06)
    # Collision STRICTLY on vertical pole trunk (NOT overhead mast arm -> zero mid-air truck collisions!)
    km.col_bucket("nyc_pole_green").add_cylinder(0, 0, 0.0, 6.40, 0.18, 0.12, sides=8)
    return km


def _build_ped_signal() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.0, 0.25, 0.14, 0.10, sides=8)
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.25, 2.95, 0.065, 0.06, sides=8)
    # Countdown pedestrian housing
    km.bucket("nyc_iron_black").add_box(-0.26, 0.26, -0.12, 0.12, 2.35, 2.75)
    km.bucket("nyc_ped_face").add_quad((-0.24, -0.125, 2.38), (0.24, -0.125, 2.38), (0.24, -0.125, 2.72), (-0.24, -0.125, 2.72), uv_fit=True)
    # Push-button housing at 1.1m
    km.bucket("nyc_sig_yellow").add_box(-0.07, 0.07, -0.11, -0.06, 1.05, 1.25)
    km.bucket("nyc_pole_green", 1).add_cylinder(0, 0, 0.0, 2.95, 0.07, 0.06, sides=6)
    km.bucket("nyc_iron_black", 1).add_box(-0.26, 0.26, -0.12, 0.12, 2.35, 2.75)
    km.col_bucket("nyc_pole_green").add_cylinder(0, 0, 0.0, 2.95, 0.12, 0.09, sides=8)
    return km


def _build_sign_parking() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    km.bucket("nyc_alum").add_box(-0.03, 0.03, -0.02, 0.02, 0.0, 2.85)
    # Stacked NYC Alternate-Side Parking sign panels
    km.bucket("nyc_sign_parking").add_box(-0.19, 0.19, -0.03, -0.02, 2.15, 2.75, uv_fit_faces={"south", "north"})
    km.bucket("nyc_sign_parking").add_box(-0.19, 0.19, -0.03, -0.02, 1.65, 2.10, uv_fit_faces={"south", "north"})
    km.bucket("nyc_alum", 1).add_box(-0.03, 0.03, -0.02, 0.02, 0.0, 2.85)
    km.bucket("nyc_sign_parking", 1).add_box(-0.19, 0.19, -0.03, -0.02, 1.65, 2.75, uv_fit_faces={"south", "north"})
    km.col_bucket("nyc_alum").add_box(-0.05, 0.05, -0.05, 0.05, 0.0, 2.85)
    return km


def _build_sign_oneway() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    km.bucket("nyc_alum").add_cylinder(0, 0, 0.0, 3.10, 0.035, 0.035, sides=8)
    km.bucket("nyc_sign_oneway").add_box(-0.38, 0.38, -0.04, 0.04, 2.35, 2.72, uv_fit_faces={"south", "north"})
    km.bucket("nyc_blade_green").add_box(-0.46, 0.46, -0.02, 0.02, 2.82, 3.04, uv_fit_faces={"south", "north"})
    km.bucket("nyc_alum", 1).add_cylinder(0, 0, 0.0, 3.10, 0.04, 0.04, sides=6)
    km.bucket("nyc_sign_oneway", 1).add_box(-0.38, 0.38, -0.04, 0.04, 2.35, 2.72, uv_fit_faces={"south", "north"})
    km.col_bucket("nyc_alum").add_cylinder(0, 0, 0.0, 3.10, 0.06, 0.06, sides=6)
    return km


def _build_lamp_cobra() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    km.bucket("nyc_alum").add_cylinder(0, 0, 0.0, 0.40, 0.18, 0.14, sides=10)
    km.bucket("nyc_alum").add_cylinder(0, 0, 0.40, 7.80, 0.11, 0.065, sides=10)
    # Curved davit arm extending +2.4m toward roadway
    pts = [(0.0, 0.0, 7.60), (0.65, 0.0, 8.15), (1.55, 0.0, 8.40), (2.35, 0.0, 8.45)]
    for i in range(len(pts) - 1):
        km.bucket("nyc_alum").add_pipe(pts[i], pts[i + 1], 0.045, sides=8)
    # LED cobra-head housing + warm glow lens
    km.bucket("nyc_alum").add_box(2.15, 2.85, -0.16, 0.16, 8.38, 8.54)
    km.bucket("lamp_glow").add_box(2.22, 2.78, -0.12, 0.12, 8.34, 8.38)
    km.bucket("nyc_alum", 1).add_cylinder(0, 0, 0.0, 8.0, 0.12, 0.07, sides=6)
    km.bucket("nyc_alum", 1).add_pipe((0, 0, 7.8), (2.5, 0, 8.45), 0.05, sides=6)
    km.col_bucket("nyc_alum").add_cylinder(0, 0, 0.0, 7.80, 0.15, 0.10, sides=8)
    return km


def _build_lamp_bishop() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # Historic cast-iron dark-green NYC "Bishop's Crook" lamppost
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.0, 0.85, 0.22, 0.13, sides=12)
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.85, 4.65, 0.085, 0.058, sides=10)
    # Scroll crook curve
    crook = [(0.0, 0.0, 4.65), (0.12, 0.0, 5.15), (0.48, 0.0, 5.42), (0.86, 0.0, 5.30), (0.98, 0.0, 5.02)]
    for i in range(len(crook) - 1):
        km.bucket("nyc_pole_green").add_pipe(crook[i], crook[i + 1], 0.042, sides=8)
    # Hanging teardrop glass luminaire
    km.bucket("nyc_pole_green").add_cylinder(0.98, 0.0, 4.84, 5.02, 0.19, 0.07, sides=10)
    km.bucket("lamp_glow").add_sphere_cluster(0.98, 0.0, 4.64, 0.16, 0.16, 0.22, u_segs=8, v_segs=5)
    km.bucket("nyc_pole_green", 1).add_cylinder(0, 0, 0.0, 5.10, 0.14, 0.07, sides=6)
    km.bucket("lamp_glow", 1).add_box(0.82, 1.14, -0.16, 0.16, 4.44, 4.92)
    km.col_bucket("nyc_pole_green").add_cylinder(0, 0, 0.0, 4.80, 0.18, 0.09, sides=8)
    return km


def _build_bus_stop() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    km.bucket("nyc_alum").add_cylinder(0, 0, 0.0, 3.05, 0.038, 0.038, sides=8)
    # Iconic MTA bus stop route sign + lower acrylic Guide-A-Ride cylinder
    km.bucket("mta_bus_sign").add_box(-0.22, 0.22, -0.025, 0.025, 2.05, 2.98, uv_fit_faces={"south", "north"})
    km.bucket("nyc_iron_black").add_cylinder(0, 0, 1.18, 1.88, 0.085, 0.085, sides=10)
    km.bucket("nyc_alum", 1).add_cylinder(0, 0, 0.0, 3.05, 0.04, 0.04, sides=6)
    km.bucket("mta_bus_sign", 1).add_box(-0.22, 0.22, -0.025, 0.025, 2.05, 2.98, uv_fit_faces={"south", "north"})
    km.col_bucket("nyc_alum").add_cylinder(0, 0, 0.0, 3.05, 0.09, 0.09, sides=6)
    return km


def _build_bus_shelter() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # NYC DOT JCDecaux dark-steel & glass shelter (4.0m wide x 1.6m deep x 2.55m tall)
    # Roof canopy
    km.bucket("nyc_iron_black").add_box(-2.05, 2.05, -0.82, 0.82, 2.40, 2.55)
    # Vertical structural steel posts
    for px in (-1.90, 0.0, 1.90):
        km.bucket("nyc_iron_black").add_box(px - 0.06, px + 0.06, 0.68, 0.78, 0.0, 2.42)
    # Right side illuminated ad panel box
    km.bucket("nyc_iron_black").add_box(1.82, 2.00, -0.68, 0.76, 0.12, 2.38)
    km.bucket("linknyc_panel").add_quad((1.815, -0.60, 0.25), (1.815, 0.66, 0.25), (1.815, 0.66, 2.25), (1.815, -0.60, 2.25), uv_fit=True)
    km.bucket("linknyc_panel").add_quad((2.005, 0.66, 0.25), (2.005, -0.60, 0.25), (2.005, -0.60, 2.25), (2.005, 0.66, 2.25), uv_fit=True)
    # Rear glass windbreak panels
    km.bucket("shelter_glass").add_box(-1.84, -0.06, 0.71, 0.75, 0.24, 2.34, uv_fit_faces={"south", "north"})
    km.bucket("shelter_glass").add_box(0.06, 1.82, 0.71, 0.75, 0.24, 2.34, uv_fit_faces={"south", "north"})
    # Interior steel bench
    km.bucket("nyc_alum").add_box(-1.55, 1.35, 0.22, 0.64, 0.44, 0.50)
    km.bucket("nyc_iron_black").add_box(-1.40, -1.30, 0.34, 0.54, 0.0, 0.44)
    km.bucket("nyc_iron_black").add_box(1.15, 1.25, 0.34, 0.54, 0.0, 0.44)
    # LOD1
    km.bucket("nyc_iron_black", 1).add_box(-2.05, 2.05, -0.82, 0.82, 2.40, 2.55)
    km.bucket("nyc_iron_black", 1).add_box(1.82, 2.00, -0.68, 0.76, 0.0, 2.40)
    km.bucket("shelter_glass", 1).add_box(-1.90, 1.82, 0.70, 0.76, 0.20, 2.40)
    # Collision: rear glass wall + right ad box + roof + bench (front completely OPEN so players walk right in!)
    km.col_bucket("nyc_iron_black").add_box(-1.95, 2.00, 0.66, 0.80, 0.0, 2.55)
    km.col_bucket("nyc_iron_black").add_box(1.80, 2.02, -0.70, 0.78, 0.0, 2.55)
    km.col_bucket("nyc_iron_black").add_box(-2.05, 2.05, -0.82, 0.82, 2.38, 2.56)
    km.col_bucket("nyc_alum").add_box(-1.55, 1.35, 0.22, 0.66, 0.0, 0.50)
    return km


def _build_linknyc() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # Sleek vertical aluminum monolith (2.88m tall x 0.90m wide x 0.28m deep)
    km.bucket("nyc_alum").add_box(-0.45, 0.45, -0.14, 0.14, 0.0, 2.88)
    km.bucket("nyc_iron_black").add_box(-0.42, 0.42, -0.15, 0.15, 0.0, 0.18)
    # Dual front/back 55-inch HD display screens
    km.bucket("linknyc_panel").add_quad((-0.38, -0.146, 0.75), (0.38, -0.146, 0.75), (0.38, -0.146, 2.48), (-0.38, -0.146, 2.48), uv_fit=True)
    km.bucket("linknyc_panel").add_quad((0.38, 0.146, 0.75), (-0.38, 0.146, 0.75), (-0.38, 0.146, 2.48), (0.38, 0.146, 2.48), uv_fit=True)
    km.bucket("nyc_alum", 1).add_box(-0.45, 0.45, -0.14, 0.14, 0.0, 2.88)
    km.col_bucket("nyc_alum").add_box(-0.46, 0.46, -0.15, 0.15, 0.0, 2.88)
    return km


def _build_trash_dsny() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    km.bucket("dsny_mesh").add_cylinder(0, 0, 0.02, 0.86, 0.24, 0.30, sides=12, cap_top=False)
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.0, 0.05, 0.25, 0.25, sides=12)
    km.bucket("nyc_pole_green").add_cylinder(0, 0, 0.84, 0.88, 0.31, 0.31, sides=12, cap_top=False)
    km.bucket("dsny_mesh", 1).add_cylinder(0, 0, 0.0, 0.86, 0.25, 0.30, sides=8)
    km.col_bucket("dsny_mesh").add_cylinder(0, 0, 0.0, 0.88, 0.30, 0.31, sides=8)
    return km


def _build_mailbox_usps() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # 4 corner steel legs
    for lx in (-0.24, 0.24):
        for ly in (-0.22, 0.22):
            km.bucket("usps_blue_plain").add_box(lx - 0.03, lx + 0.03, ly - 0.03, ly + 0.03, 0.0, 0.24)
    # Main body (plain navy blue sides/top/bottom + crisp U.S. MAIL front/back panels)
    km.bucket("usps_blue_plain").add_box(-0.28, 0.28, -0.26, 0.26, 0.24, 1.08, omit_faces={"south", "north"})
    km.bucket("usps_blue").add_quad((-0.28, -0.26, 0.24), (0.28, -0.26, 0.24), (0.28, -0.26, 1.08), (-0.28, -0.26, 1.08), uv_fit=True)
    km.bucket("usps_blue").add_quad((0.28, 0.26, 0.24), (-0.28, 0.26, 0.24), (-0.28, 0.26, 1.08), (0.28, 0.26, 1.08), uv_fit=True)
    km.bucket("usps_blue_plain").add_cylinder(0, 0, 1.08, 1.24, 0.27, 0.20, sides=10)
    km.bucket("nyc_iron_silver").add_box(-0.18, 0.18, -0.32, -0.26, 0.90, 1.04)
    km.bucket("usps_blue_plain", 1).add_box(-0.28, 0.28, -0.26, 0.26, 0.0, 1.22)
    km.col_bucket("usps_blue_plain").add_box(-0.29, 0.29, -0.32, 0.27, 0.0, 1.24)
    return km


def _build_relay_usps() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    for lx in (-0.26, 0.26):
        for ly in (-0.22, 0.22):
            km.bucket("usps_olive").add_box(lx - 0.03, lx + 0.03, ly - 0.03, ly + 0.03, 0.0, 0.18)
    km.bucket("usps_olive").add_box(-0.30, 0.30, -0.26, 0.26, 0.18, 1.26)
    km.bucket("usps_olive").add_box(-0.32, 0.32, -0.28, 0.28, 1.24, 1.32)
    km.bucket("usps_olive", 1).add_box(-0.30, 0.30, -0.26, 0.26, 0.0, 1.32)
    km.col_bucket("usps_olive").add_box(-0.31, 0.31, -0.27, 0.27, 0.0, 1.32)
    return km


def _build_bench_parks() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # 3 dark cast-iron 1939 World's Fair frames/armrests
    for bx in (-0.88, 0.0, 0.88):
        km.bucket("nyc_iron_black").add_box(bx - 0.04, bx + 0.04, -0.30, 0.32, 0.0, 0.44)
        km.bucket("nyc_iron_black").add_box(bx - 0.035, bx + 0.035, 0.24, 0.34, 0.44, 0.86)
        km.bucket("nyc_iron_black").add_box(bx - 0.035, bx + 0.035, -0.26, 0.30, 0.60, 0.66)
    # Curved wooden seat & backrest slats
    for sy, sz in [(-0.24, 0.43), (-0.11, 0.44), (0.02, 0.44), (0.15, 0.45)]:
        km.bucket("parks_wood").add_box(-0.96, 0.96, sy - 0.05, sy + 0.05, sz, sz + 0.035)
    for by, bz in [(0.23, 0.56), (0.26, 0.68), (0.29, 0.80)]:
        km.bucket("parks_wood").add_box(-0.96, 0.96, by - 0.02, by + 0.02, bz - 0.045, bz + 0.045)
    km.bucket("parks_wood", 1).add_box(-0.96, 0.96, -0.28, 0.24, 0.42, 0.48)
    km.bucket("parks_wood", 1).add_box(-0.96, 0.96, 0.22, 0.32, 0.48, 0.86)
    km.bucket("nyc_iron_black", 1).add_box(-0.92, 0.92, -0.28, 0.32, 0.0, 0.42)
    km.col_bucket("parks_wood").add_box(-0.96, 0.96, -0.30, 0.34, 0.0, 0.86)
    return km


def _build_callbox_fdny() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    km.bucket("fdny_red_plain").add_cylinder(0, 0, 0.0, 0.28, 0.16, 0.11, sides=10)
    km.bucket("fdny_red_plain").add_cylinder(0, 0, 0.28, 1.15, 0.085, 0.075, sides=10)
    km.bucket("fdny_red_plain").add_box(-0.18, 0.18, -0.15, 0.15, 1.15, 1.62, omit_faces={"south", "north"})
    km.bucket("fdny_red").add_quad((-0.18, -0.15, 1.15), (0.18, -0.15, 1.15), (0.18, -0.15, 1.62), (-0.18, -0.15, 1.62), uv_fit=True)
    km.bucket("fdny_red").add_quad((0.18, 0.15, 1.15), (-0.18, 0.15, 1.15), (-0.18, 0.15, 1.62), (0.18, 0.15, 1.62), uv_fit=True)
    km.bucket("nyc_iron_black").add_cylinder(0, 0, 1.62, 1.76, 0.14, 0.04, sides=8)
    km.bucket("fdny_red_plain", 1).add_box(-0.18, 0.18, -0.15, 0.15, 0.0, 1.72)
    km.col_bucket("fdny_red_plain").add_box(-0.19, 0.19, -0.16, 0.16, 0.0, 1.76)
    return km


def _build_bodega_awning() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # 4.2m wide NYC corner bodega sloped striped canopy + front valance fascia (mounted at wall y=0, projecting to y=-1.35m)
    w = 2.10
    # Top sloped roof
    km.bucket("bodega_awning").add_quad((-w, -1.35, 0.32), (w, -1.35, 0.32), (w, 0.0, 1.15), (-w, 0.0, 1.15), uv_rect=(0.0, 0.0, 1.0, 0.68))
    # Front fascia valence with "DELI • GROCERY • PIZZA"
    km.bucket("bodega_awning").add_quad((-w, -1.35, 0.0), (w, -1.35, 0.0), (w, -1.35, 0.32), (-w, -1.35, 0.32), uv_rect=(0.0, 0.69, 1.0, 1.0))
    # Side triangular end caps
    km.bucket("bodega_awning").add_tri((-w, 0.0, 0.32), (-w, -1.35, 0.32), (-w, 0.0, 1.15))
    km.bucket("bodega_awning").add_tri((w, -1.35, 0.32), (w, 0.0, 0.32), (w, 0.0, 1.15))
    # Steel underside frame struts
    km.bucket("nyc_iron_black").add_pipe((-w, 0.0, 0.32), (-w, -1.35, 0.32), 0.025, sides=6)
    km.bucket("nyc_iron_black").add_pipe((w, 0.0, 0.32), (w, -1.35, 0.32), 0.025, sides=6)
    km.bucket("bodega_awning", 1).add_quad((-w, -1.35, 0.0), (w, -1.35, 0.0), (w, -1.35, 0.35), (-w, -1.35, 0.35), uv_rect=(0.0, 0.69, 1.0, 1.0))
    km.bucket("bodega_awning", 1).add_quad((-w, -1.35, 0.35), (w, -1.35, 0.35), (w, 0.0, 1.15), (-w, 0.0, 1.15), uv_rect=(0.0, 0.0, 1.0, 0.68))
    # Canopy mounted high (~3m off sidewalk): thin collision strictly on canopy shell
    km.col_bucket("bodega_awning").add_box(-w, w, -1.35, 0.0, 0.30, 1.15)
    return km


def _build_bodega_gate() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # Overhead steel housing box + corrugated shutter curtain (3.2m wide x 2.75m tall)
    km.bucket("nyc_iron_black").add_box(-1.68, 1.68, -0.24, 0.05, 2.48, 2.86)
    km.bucket("bodega_gate").add_box(-1.60, 1.60, -0.06, 0.02, 0.0, 2.48, uv_fit_faces={"south", "north"})
    km.bucket("nyc_iron_black").add_box(-1.66, -1.58, -0.08, 0.04, 0.0, 2.48)
    km.bucket("nyc_iron_black").add_box(1.58, 1.66, -0.08, 0.04, 0.0, 2.48)
    km.bucket("bodega_gate", 1).add_box(-1.66, 1.66, -0.08, 0.04, 0.0, 2.86, uv_fit_faces={"south", "north"})
    km.col_bucket("bodega_gate").add_box(-1.66, 1.66, -0.10, 0.05, 0.0, 2.86)
    return km


def _build_fire_escape() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # Classic NYC black wrought-iron balcony (3.2m wide x 1.05m deep) + perimeter balustrade + angled stair
    km.bucket("nyc_iron_black").add_box(-1.60, 1.60, -1.05, 0.0, 0.0, 0.07)
    # Top rail + mid rail + vertical corner & picket bars
    km.bucket("nyc_iron_black").add_box(-1.60, 1.60, -1.05, -0.99, 0.98, 1.04)
    km.bucket("nyc_iron_black").add_box(-1.60, -1.54, -1.05, 0.0, 0.98, 1.04)
    km.bucket("nyc_iron_black").add_box(1.54, 1.60, -1.05, 0.0, 0.98, 1.04)
    for px in (-1.56, -1.10, -0.64, -0.18, 0.28, 0.74, 1.20, 1.56):
        km.bucket("nyc_iron_black").add_box(px - 0.02, px + 0.02, -1.04, -1.00, 0.07, 0.98)
    # Diagonal steel drop stair stringers
    km.bucket("nyc_iron_black").add_pipe((-1.15, -0.78, 0.04), (1.10, -0.78, 2.90), 0.04, sides=6)
    km.bucket("nyc_iron_black").add_pipe((-1.15, -0.22, 0.04), (1.10, -0.22, 2.90), 0.04, sides=6)
    # Support brackets under floor
    for bx in (-1.35, 0.0, 1.35):
        km.bucket("nyc_iron_black").add_pipe((bx, 0.0, -0.55), (bx, -0.95, 0.0), 0.035, sides=6)
    km.bucket("nyc_iron_black", 1).add_box(-1.60, 1.60, -1.05, 0.0, 0.0, 1.04)
    # Walkable balcony floor + front railing collision
    km.col_bucket("nyc_iron_black").add_box(-1.60, 1.60, -1.05, 0.0, -0.02, 0.08)
    km.col_bucket("nyc_iron_black").add_box(-1.60, 1.60, -1.06, -0.98, 0.08, 1.04)
    return km


def _build_boardwalk_rail() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # 4.0m FDR Boardwalk module: timber deck + concrete piers + dual galvanized pipe rail
    km.bucket("parks_wood").add_box(-2.0, 2.0, -1.5, 1.5, 0.0, 0.14)
    km.bucket("concrete_post").add_box(-1.95, -1.72, -1.48, -1.25, 0.0, 1.15)
    km.bucket("concrete_post").add_box(1.72, 1.95, -1.48, -1.25, 0.0, 1.15)
    km.bucket("nyc_alum").add_pipe((-1.84, -1.36, 1.04), (1.84, -1.36, 1.04), 0.04, sides=8)
    km.bucket("nyc_alum").add_pipe((-1.84, -1.36, 0.58), (1.84, -1.36, 0.58), 0.03, sides=8)
    km.bucket("parks_wood", 1).add_box(-2.0, 2.0, -1.5, 1.5, 0.0, 0.14)
    km.bucket("concrete_post", 1).add_box(-2.0, 2.0, -1.48, -1.25, 0.14, 1.15)
    km.col_bucket("parks_wood").add_box(-2.0, 2.0, -1.5, 1.5, -0.05, 0.14)
    km.col_bucket("concrete_post").add_box(-2.0, 2.0, -1.48, -1.25, 0.14, 1.15)
    return km


def _build_tree_plane() -> KitMeshSet:
    km = KitMeshSet(PROP_MATERIALS)
    # Northeastern London Planetree / Pin Oak (8.8m tall, NO palm fronds!)
    # Root flare + sturdy textured bark trunk + 4 main structural branches
    km.bucket("tree_bark").add_cylinder(0, 0, 0.0, 0.65, 0.34, 0.24, sides=10)
    km.bucket("tree_bark").add_cylinder(0, 0, 0.65, 3.30, 0.24, 0.16, sides=10)
    branches = [
        ((0, 0, 2.95), (1.45, 0.85, 5.40), 0.11),
        ((0, 0, 3.05), (-1.55, 0.65, 5.20), 0.11),
        ((0, 0, 3.10), (0.35, -1.55, 5.30), 0.10),
        ((0, 0, 3.20), (-0.40, 1.45, 5.60), 0.10),
        ((0, 0, 3.25), (0.05, 0.05, 6.80), 0.12),
    ]
    for p0, p1, rad in branches:
        km.bucket("tree_bark").add_pipe(p0, p1, rad, sides=7)
    # Layered organic deciduous leaf canopy clusters
    crowns = [
        (0.0, 0.0, 7.10, 2.35, 2.25, 1.85),
        (1.65, 0.95, 5.75, 1.85, 1.75, 1.55),
        (-1.75, 0.70, 5.55, 1.90, 1.70, 1.50),
        (0.45, -1.70, 5.65, 1.80, 1.85, 1.55),
        (-0.55, 1.65, 5.95, 1.75, 1.80, 1.45),
        (1.10, -1.10, 6.35, 1.55, 1.55, 1.35),
        (-1.20, -1.05, 6.05, 1.60, 1.50, 1.35),
    ]
    for cx, cy, cz, rx, ry, rz in crowns:
        km.bucket("tree_foliage").add_sphere_cluster(cx, cy, cz, rx, ry, rz, u_segs=8, v_segs=5)
    # LOD1 (low-poly crown + trunk)
    km.bucket("tree_bark", 1).add_cylinder(0, 0, 0.0, 4.20, 0.26, 0.15, sides=6)
    km.bucket("tree_foliage", 1).add_sphere_cluster(0.0, 0.0, 6.20, 3.30, 3.20, 2.60, u_segs=7, v_segs=4)
    # Collision STRICTLY on lower trunk (0.26m radius up to 3.4m) — ZERO invisible canopy collision!
    km.col_bucket("tree_bark").add_cylinder(0, 0, 0.0, 3.40, 0.26, 0.19, sides=8)
    return km


PROP_REGISTRY: list[tuple[str, str, float, Any]] = [
    ("atnp_hydrant_nyc", "NYC silver/black Dresser cast-iron fire hydrant", 120.0, _build_hydrant_nyc),
    ("atnp_signal_mast", "NYC DOT M-2 traffic signal pole + arm + yellow head + green street blade", 240.0, _build_signal_mast),
    ("atnp_ped_signal", "NYC countdown pedestrian signal post", 140.0, _build_ped_signal),
    ("atnp_sign_parking", "NYC stacked red/white Alternate-Side Parking regulatory sign", 120.0, _build_sign_parking),
    ("atnp_sign_oneway", "NYC black/white ONE WAY + green street blade post", 130.0, _build_sign_oneway),
    ("atnp_lamp_cobra", "NYC DOT aluminum cobra-head streetlight pole", 260.0, _build_lamp_cobra),
    ("atnp_lamp_bishop", "Historic NYC Bishop's Crook teardrop lamppost", 200.0, _build_lamp_bishop),
    ("atnp_bus_stop", "MTA NYC Bus Stop totem (S40/S51/S79-SBS)", 140.0, _build_bus_stop),
    ("atnp_bus_shelter", "NYC DOT dark-steel & glass Bus Shelter", 200.0, _build_bus_shelter),
    ("atnp_linknyc", "NYC LinkNYC Wi-Fi Kiosk", 160.0, _build_linknyc),
    ("atnp_trash_dsny", "DSNY NYC green wire-mesh corner litter basket", 110.0, _build_trash_dsny),
    ("atnp_mailbox_usps", "USPS iconic blue curved-top collection mailbox", 120.0, _build_mailbox_usps),
    ("atnp_relay_usps", "USPS olive-green steel street relay box", 120.0, _build_relay_usps),
    ("atnp_bench_parks", "NYC Parks 1939 World's Fair curved wood & iron bench", 130.0, _build_bench_parks),
    ("atnp_callbox_fdny", "FDNY red cast-iron corner fire-alarm callbox pedestal", 130.0, _build_callbox_fdny),
    ("atnp_bodega_awning", "NYC corner bodega striped awning + DELI/GROCERY/PIZZA fascia", 180.0, _build_bodega_awning),
    ("atnp_bodega_gate", "NYC corrugated steel roll-down storefront security shutter", 160.0, _build_bodega_gate),
    ("atnp_fire_escape", "NYC black wrought-iron exterior fire escape balcony & drop stair", 200.0, _build_fire_escape),
    ("atnp_boardwalk_rail", "Staten Island FDR Boardwalk timber deck + concrete post & pipe railing", 220.0, _build_boardwalk_rail),
    ("atnp_tree_plane", "Northeastern London Planetree / Pin Oak deciduous street tree", 280.0, _build_tree_plane),
]


def build_nyc_props_kit(render_previews: bool = True) -> dict[str, Any]:
    res_dir = ATLAS_RESOURCES_DIR / RESOURCE_NAME
    stream_dir = res_dir / "stream"
    cwxml_dir = res_dir / "cwxml"
    glb_dir = res_dir / "glb"
    renders_dir = REPORTS_DIR / "renders" / "nyc_props_kit"

    stream_dir.mkdir(parents=True, exist_ok=True)
    cwxml_dir.mkdir(parents=True, exist_ok=True)
    glb_dir.mkdir(parents=True, exist_ok=True)

    # 1. Shared compressed texture dictionary
    tex_map = _generate_nyc_prop_textures()
    ytd_path = compile_kit_ytd(tex_map, stream_dir, cwxml_dir, YTD_NAME)

    # 2. Export all 20 props (dual native .ydr w/ embedded BVH collision + CW-XML + .glb)
    archetypes: list[dict[str, Any]] = []
    for name, desc, lod_dist, builder_fn in PROP_REGISTRY:
        km = builder_fn()
        info = export_kit_drawable(
            name=name,
            kit_mesh=km,
            out_stream_dir=stream_dir,
            cwxml_dir=cwxml_dir,
            glb_dir=glb_dir,
            lod_thresholds=(min(90.0, lod_dist * 0.55), lod_dist, lod_dist * 1.8, 9998.0),
        )
        info["description"] = desc
        info["lod_dist"] = lod_dist
        archetypes.append(info)

    # 3. Native .ytyp, fxmanifest.lua, and _manifest.ymf
    ytyp_path = write_kit_ytyp(archetypes, YTD_NAME, YTYP_NAME, stream_dir, cwxml_dir)
    fx_path = write_kit_fxmanifest(res_dir, YTYP_NAME, "Project Atlas Tier 4 NYC & Staten Island Streetscape Prop Kit (20 archetypes)")
    ymf_info = generate_manifest_ymf(stream_dir)

    # 4. Independent rage-cli validation on EVERY compiled RSC7 binary
    rage_failures: list[dict[str, Any]] = []
    rsc7_checked = 0
    for fp in sorted(stream_dir.iterdir()):
        if fp.suffix.lower() in (".ydr", ".ytd", ".ytyp", ".ymf"):
            rr = validate_rsc7_with_rage(fp)
            rsc7_checked += 1
            if not rr["ok"]:
                rage_failures.append(rr)

    # 5. Automated 3D RAGE renders + labelled contact sheet
    render_results: list[dict[str, Any]] = []
    sheet_items: list[tuple[str, Path]] = []
    sheet_path = renders_dir / "nyc_props_contact_sheet.png"
    if render_previews:
        renders_dir.mkdir(parents=True, exist_ok=True)
        for a in archetypes:
            out_png = renders_dir / f"{a['name']}_3d.png"
            rr = render_3d_preview_with_rage(Path(a["ydr_path"]), out_png, ytd_path=ytd_path, width=512, height=384)
            render_results.append({"name": a["name"], **rr})
            sheet_items.append((f"{a['name']} ({a['tris_lod0']}t / col={a['col_tris_embedded']}t)", out_png))
        make_contact_sheet(sheet_items, sheet_path, cols=5, cell_w=384, cell_h=288)

    total_stream_bytes = sum(f.stat().st_size for f in stream_dir.iterdir() if f.is_file())
    summary = {
        "resource_name": RESOURCE_NAME,
        "prefix": "atnp_",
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
    (REPORTS_DIR / "nyc_props_kit_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = build_nyc_props_kit(render_previews=True)
    print(json.dumps({k: v for k, v in res.items() if k != "archetypes"}, indent=2))
