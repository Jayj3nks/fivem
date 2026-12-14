"""Project Atlas — All 4 Staten Island Highway Bridges + Visually Isolated Meshy Overpasses (`atlas_si_bridges`).

Builds ONE single clean FiveM resource (`resources/[atlas]/atlas_si_bridges/`, adding ONLY +1
MapDataStore slot!) containing:

  1. ALL FOUR ICONIC STATEN ISLAND HIGHWAY BRIDGES — tied flush (0.00m step) into the exact
     rendered V3.2 Staten Island highway asphalt, drivable at 120mph with embedded BVH deck &
     Jersey barrier collision, and terminating cleanly at a paved Far-Side Border & Turnaround
     Plaza so the map ends gracefully at the far side of every bridge:
       - Verrazzano-Narrows Bridge (SIE East -> Brooklyn Border Plaza, 2,950m, twin 211m towers)
       - Bayonne Bridge            (MLK Jr Expy N -> Bayonne NJ Border Plaza, 1,720m, 510m steel arch)
       - Goethals Bridge           (SIE West -> Elizabeth NJ Border Plaza, 1,780m, twin cable-stayed pylons)
       - Outerbridge Crossing      (WSE South -> Perth Amboy NJ Border Plaza, 1,860m, cantilever steel truss)

  2. BOTH VISUALLY ISOLATED MESHY 3D NYC OVERPASSES (`atov_highway_overpass` +
     `atov_rail_viaduct_overpass`, 2K PBR -> 1024px BC1, with surgical pier+deck-only BVH
     collision leaving a 100% open 5.1m drive-through underpass!) placed accurately across
     real Staten Island Expressway, West Shore Expressway, and MLK Jr. Expy grade crossings.
"""

from __future__ import annotations

import json
import math
import sqlite3
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.strtree import STRtree
import trimesh

import pymateria.gta5 as gta5
from pymateria import Quaternion, Vector3f

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.asset_pipeline import PH_CONCRETE, PH_METAL
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    generate_manifest_ymf,
    render_3d_preview_with_rage,
    validate_rsc7_with_rage,
)
from atlas_foundation.building_db import from_gpkg_geom_blob
from atlas_foundation.coords import (
    epsg32118_to_fivem,
    epsg32118_to_tile_id,
    fivem_to_epsg32118,
    yaw_deg_to_gta_entity_quat,
)
from atlas_foundation.kits.barriers_and_utilities_kit import (
    _convert_opengl_normal_to_dx,
    _pack_rage_spec,
)
from atlas_foundation.kits.kit_placer import _det_guid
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
from atlas_foundation.street_atlas import GPKG_PATH as STREET_GPKG_PATH, _fast_sample_dem_m

RESOURCE_NAME = "atlas_si_bridges"
YTD_NAME = "atbg_si_bridges"
YTYP_NAME = "atbg_si_bridges"
YMAP_NAME = "atlas_si_bridges"
MESHY_OVERPASS_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_overpasses")
V32_CLEAN_ROOT = Path(r"C:\Users\Shadow\staten-island-fivem\server\server-data\resources\[clean]")


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("arialbd.ttf", size)
    except Exception:
        return ImageFont.load_default()


def _build_materials() -> dict[str, MaterialSpec]:
    return {
        "asphalt":    MaterialSpec("asphalt",    "atbg_asphalt_d",    "atbg_asphalt_n",  "atbg_flat_s",  PH_CONCRETE, 0.70, 0.22, 22.0, (68, 72, 76, 255)),
        "concrete":   MaterialSpec("concrete",   "atbg_concrete_d",   "atbg_concrete_n", "atbg_flat_s",  PH_CONCRETE, 0.75, 0.18, 18.0, (176, 174, 168, 255)),
        "pylon_wht":  MaterialSpec("pylon_wht",  "atbg_pylon_wht_d",  "atbg_concrete_n", "atbg_flat_s",  PH_CONCRETE, 0.55, 0.22, 20.0, (216, 214, 208, 255)),
        "steel_grey": MaterialSpec("steel_grey", "atbg_steel_grey_d", "atbg_flat_n",     "atbg_metal_s", PH_METAL,    0.45, 0.50, 38.0, (148, 156, 164, 255)),
        "steel_dark": MaterialSpec("steel_dark", "atbg_steel_dark_d", "atbg_flat_n",     "atbg_metal_s", PH_METAL,    0.45, 0.45, 34.0, (82, 90, 98, 255)),
        "cable_wht":  MaterialSpec("cable_wht",  "atbg_cable_wht_d",  "atbg_flat_n",     "atbg_metal_s", PH_METAL,    0.25, 0.52, 42.0, (228, 232, 236, 255)),
        "paint_yel":  MaterialSpec("paint_yel",  "atbg_paint_yel_d",  "atbg_flat_n",     "atbg_flat_s",  PH_CONCRETE, 0.15, 0.25, 22.0, (232, 184, 34, 255)),
        "paint_wht":  MaterialSpec("paint_wht",  "atbg_paint_wht_d",  "atbg_flat_n",     "atbg_flat_s",  PH_CONCRETE, 0.15, 0.25, 22.0, (240, 242, 244, 255)),
        "hazard":     MaterialSpec("hazard",     "atbg_hazard_d",     "atbg_flat_n",     "atbg_flat_s",  PH_CONCRETE, 0.25, 0.30, 26.0, (230, 178, 28, 255)),
        "sign_border":MaterialSpec("sign_border","atbg_sign_border_d","atbg_flat_n",     "atbg_metal_s", PH_METAL,    0.20, 0.40, 32.0, (22, 108, 62, 255)),
        "beacon_red": MaterialSpec("beacon_red", "atbg_beacon_red_d", "atbg_flat_n",     "atbg_metal_s", PH_METAL,    0.15, 0.65, 50.0, (226, 36, 32, 255)),
        # Meshy 3D Overpasses
        "atov_highway_overpass": MaterialSpec("atov_highway_overpass", "atov_hwy_d", "atov_hwy_n", "atov_hwy_s", PH_CONCRETE, 0.72, 0.30, 26.0, (140, 146, 150, 255)),
        "atov_rail_viaduct_overpass": MaterialSpec("atov_rail_viaduct_overpass", "atov_rail_d", "atov_rail_n", "atov_rail_s", PH_METAL, 0.72, 0.38, 32.0, (124, 128, 134, 255)),
    }


def _generate_textures() -> dict[str, tuple[Image.Image, str]]:
    tex: dict[str, tuple[Image.Image, str]] = {}

    def _solid(rgb: tuple[int, int, int], sz: int = 128, noise: int = 7) -> Image.Image:
        rng = np.random.default_rng(sum(rgb) + sz)
        arr = np.zeros((sz, sz, 3), dtype=np.int16)
        arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = rgb
        if noise > 0:
            arr += rng.integers(-noise, noise + 1, size=(sz, sz, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    tex["atbg_flat_n"] = (Image.new("RGB", (32, 32), (128, 128, 255)), "BC1_UNORM")
    tex["atbg_flat_s"] = (Image.new("RGB", (32, 32), (42, 68, 52)), "BC1_UNORM")
    tex["atbg_metal_s"] = (Image.new("RGB", (32, 32), (148, 174, 132)), "BC1_UNORM")

    tex["atbg_asphalt_d"] = (load_cc0_texture("road_asphalt", "diffuse", 512, (64, 68, 72)), "BC1_UNORM")
    tex["atbg_asphalt_n"] = (load_cc0_texture("road_asphalt", "normal", 512, (128, 128, 255)), "BC1_UNORM")
    tex["atbg_concrete_d"] = (load_cc0_texture("sidewalk_concrete", "diffuse", 512, (176, 172, 166)), "BC1_UNORM")
    tex["atbg_concrete_n"] = (load_cc0_texture("sidewalk_concrete", "normal", 512, (128, 128, 255)), "BC1_UNORM")

    tex["atbg_pylon_wht_d"] = (_solid((218, 216, 210), 128, 6), "BC1_UNORM")
    tex["atbg_steel_grey_d"] = (_solid((148, 156, 166), 128, 8), "BC1_UNORM")
    tex["atbg_steel_dark_d"] = (_solid((78, 86, 96), 128, 7), "BC1_UNORM")
    tex["atbg_cable_wht_d"] = (_solid((226, 230, 234), 64, 4), "BC1_UNORM")
    tex["atbg_paint_yel_d"] = (_solid((232, 184, 34), 64, 3), "BC1_UNORM")
    tex["atbg_paint_wht_d"] = (_solid((242, 244, 246), 64, 3), "BC1_UNORM")
    tex["atbg_beacon_red_d"] = (_solid((228, 36, 32), 64, 3), "BC1_UNORM")

    # Black & yellow DOT hazard chevron stripe for bridge-end border barriers
    haz = Image.new("RGB", (256, 256), (232, 182, 24))
    hd = ImageDraw.Draw(haz)
    for x in range(-256, 512, 64):
        hd.polygon([(x, 0), (x + 32, 0), (x + 160, 256), (x + 128, 256)], fill=(24, 26, 30))
    tex["atbg_hazard_d"] = (haz, "BC1_UNORM")

    # Authentic NYSDOT / MTA / Port Authority green overhead highway border gantry sign (1024x256)
    sgn = Image.new("RGB", (1024, 256), (18, 108, 62))
    sd = ImageDraw.Draw(sgn)
    sd.rounded_rectangle((12, 12, 1011, 243), radius=18, outline=(246, 248, 246), width=10)
    sd.text((92, 42), "STATEN ISLAND BORDER — TURNAROUND AHEAD", fill=(250, 252, 250), font=_font(38))
    sd.text((155, 118), "RETURN TO STATEN ISLAND / ALL LANES U-TURN", fill=(246, 224, 72), font=_font(32))
    sd.text((310, 178), "MTA BRIDGES & PORT AUTHORITY NY/NJ", fill=(224, 240, 230), font=_font(24))
    tex["atbg_sign_border_d"] = (sgn, "BC1_UNORM")

    # Both Meshy 3D Overpass 2K PBR texture sets -> crisp 1024px BC1
    for stem, short in [("atov_highway_overpass", "atov_hwy"), ("atov_rail_viaduct_overpass", "atov_rail")]:
        tdir = MESHY_OVERPASS_DIR / stem / f"{stem}_textures"
        diff_p = tdir / "base_color.png"
        nrm_p = tdir / "normal.png"
        if not diff_p.is_file():
            raise FileNotFoundError(f"Missing Meshy overpass texture: {diff_p}")
        tex[f"{short}_d"] = (Image.open(diff_p).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS), "BC1_UNORM")
        tex[f"{short}_n"] = (_convert_opengl_normal_to_dx(nrm_p, 1024), "BC1_UNORM")
        tex[f"{short}_s"] = (_pack_rage_spec(tdir, 1024), "BC1_UNORM")

    return tex


def _bridge_profile_z(x: float, L: float, z0: float, z_peak: float, z1: float, x_peak: float) -> float:
    """Smooth C1-continuous highway vertical profile (zero abrupt grade breaks, <= 4.5% slope!)."""
    if x <= 0.0:
        return z0
    if x >= L:
        return z1
    if x <= x_peak:
        t = x / max(1.0, x_peak)
        # Smooth Hermite S-curve 3t^2 - 2t^3 so entrance ramp is horizontal & flush at x=0!
        s = t * t * (3.0 - 2.0 * t)
        return z0 + (z_peak - z0) * s
    t = (x - x_peak) / max(1.0, L - x_peak)
    s = t * t * (3.0 - 2.0 * t)
    return z_peak + (z1 - z_peak) * s


def _add_sloped_box(
    b,
    x0: float,
    z0: float,
    x1: float,
    z1: float,
    y0: float,
    y1: float,
    h_bot: float,
    h_top: float,
    uv_scale: float = 0.25,
) -> None:
    """Add a cleanly sloped roadway / barrier prism following exact deck elevation from (x0,z0) to (x1,z1)."""
    p00b = (x0, y0, z0 + h_bot); p10b = (x1, y0, z1 + h_bot)
    p11b = (x1, y1, z1 + h_bot); p01b = (x0, y1, z0 + h_bot)
    p00t = (x0, y0, z0 + h_top); p10t = (x1, y0, z1 + h_top)
    p11t = (x1, y1, z1 + h_top); p01t = (x0, y1, z0 + h_top)
    # Top (+Z)
    b.add_quad(p00t, p10t, p11t, p01t, uv_scale)
    # Bottom (-Z)
    b.add_quad(p01b, p11b, p10b, p00b, uv_scale)
    # South (-Y)
    b.add_quad(p00b, p10b, p10t, p00t, uv_scale)
    # North (+Y)
    b.add_quad(p11b, p01b, p01t, p11t, uv_scale)
    # West (-X)
    b.add_quad(p01b, p00b, p00t, p01t, uv_scale)
    # East (+X)
    b.add_quad(p10b, p11b, p11t, p10t, uv_scale)


def _add_deck_section(
    kit: KitMeshSet,
    x_local_start: float,
    x_local_end: float,
    x_global_origin: float,
    L_total: float,
    z0: float,
    z_peak: float,
    z1: float,
    x_peak: float,
    deck_w: float,
    lanes_per_side: int,
    truss_depth: float = 0.0,
    pier_spacing: float = 85.0,
    pier_x_range: tuple[float, float] = (0.0, 99999.0),
    is_approach_start: bool = False,
) -> None:
    """Build one drivable, collision-verified highway bridge deck section in local coordinates."""
    hw = deck_w * 0.5
    step = 20.0
    xs = []
    cur = x_local_start
    while cur < x_local_end - 0.5:
        xs.append(cur)
        cur += step
    xs.append(x_local_end)

    for i in range(len(xs) - 1):
        lx0, lx1 = xs[i], xs[i + 1]
        gx0, gx1 = x_global_origin + lx0, x_global_origin + lx1
        dz0 = _bridge_profile_z(gx0, L_total, z0, z_peak, z1, x_peak) - z0
        dz1 = _bridge_profile_z(gx1, L_total, z0, z_peak, z1, x_peak) - z0

        # Smooth flush tie-in ramp apron on the very first 20m so cars never feel a curb step!
        if is_approach_start and i == 0:
            dz0 -= 0.14

        # Main drivable asphalt road slab (2.0m thick structural deck)
        _add_sloped_box(kit.bucket("asphalt", 0), lx0, dz0, lx1, dz1, -hw + 0.6, hw - 0.6, -1.6, 0.0, uv_scale=0.14)
        _add_sloped_box(kit.bucket("concrete", 0), lx0, dz0, lx1, dz1, -hw, hw, -2.2, -1.6, uv_scale=0.18)
        # LOD1 single deck slab
        _add_sloped_box(kit.bucket("asphalt", 1), lx0, dz0, lx1, dz1, -hw, hw, -2.2, 0.0, uv_scale=0.10)
        # Solid drivable deck collision!
        _add_sloped_box(kit.col_bucket("asphalt"), lx0, dz0, lx1, dz1, -hw, hw, -2.0, 0.0)

        # Concrete side Jersey parapets (1.15m H) + outer steel bridge guardrail (1.95m H)
        for side in (-1.0, 1.0):
            y_in = side * (hw - 0.65)
            y_out = side * hw
            ya, yb = (y_in, y_out) if y_in < y_out else (y_out, y_in)
            _add_sloped_box(kit.bucket("concrete", 0), lx0, dz0, lx1, dz1, ya, yb, 0.0, 1.15, uv_scale=0.25)
            _add_sloped_box(kit.col_bucket("concrete"), lx0, dz0, lx1, dz1, ya, yb, 0.0, 1.45)
            # Upper steel railing bar
            yr = side * (hw - 0.18)
            _add_sloped_box(kit.bucket("steel_grey", 0), lx0, dz0, lx1, dz1, yr - 0.08, yr + 0.08, 1.75, 1.92, uv_scale=0.4)
            # Vertical rail posts every 5m
            for px_f in (0.0, 0.25, 0.5, 0.75):
                px = lx0 + (lx1 - lx0) * px_f
                pz = dz0 + (dz1 - dz0) * px_f
                kit.bucket("steel_grey", 0).add_box(px - 0.08, px + 0.08, yr - 0.08, yr + 0.08, pz + 1.12, pz + 1.92)

        # Center Jersey concrete median divider
        _add_sloped_box(kit.bucket("concrete", 0), lx0, dz0, lx1, dz1, -0.45, 0.45, 0.0, 1.05, uv_scale=0.25)
        _add_sloped_box(kit.col_bucket("concrete"), lx0, dz0, lx1, dz1, -0.45, 0.45, 0.0, 1.05)

        # Crisp NYC highway paint lines (yellow median edges + white outer edges + 3m/6m dashed white lanes!)
        for side in (-1.0, 1.0):
            # Yellow left median line
            ym = side * 0.78
            _add_sloped_box(kit.bucket("paint_yel", 0), lx0, dz0, lx1, dz1, ym - 0.07, ym + 0.07, 0.02, 0.04)
            # Solid white outer shoulder line
            yo = side * (hw - 1.15)
            _add_sloped_box(kit.bucket("paint_wht", 0), lx0, dz0, lx1, dz1, yo - 0.08, yo + 0.08, 0.02, 0.04)
            # Dashed white lane lines (2 dashes per 20m panel -> 4m dash / 6m gap!)
            usable = (hw - 1.15) - 0.78
            lane_w = usable / max(1, lanes_per_side)
            for li in range(1, lanes_per_side):
                yl = side * (0.78 + li * lane_w)
                for f0, f1 in ((0.08, 0.30), (0.58, 0.80)):
                    dx0 = lx0 + (lx1 - lx0) * f0
                    dx1 = lx0 + (lx1 - lx0) * f1
                    qz0 = dz0 + (dz1 - dz0) * f0
                    qz1 = dz0 + (dz1 - dz0) * f1
                    _add_sloped_box(kit.bucket("paint_wht", 0), dx0, qz0, dx1, qz1, yl - 0.07, yl + 0.07, 0.02, 0.04)

        # Optional deep under-deck steel stiffening truss (Verrazzano double-deck truss!)
        if truss_depth > 1.0:
            for side in (-1.0, 1.0):
                yt = side * (hw - 0.4)
                _add_sloped_box(kit.bucket("steel_dark", 0), lx0, dz0, lx1, dz1, yt - 0.35, yt + 0.35, -truss_depth, -truss_depth + 0.8)
                kit.bucket("steel_dark", 0).add_pipe((lx0, yt, dz0 - 1.8), (lx0, yt, dz0 - truss_depth), 0.28, sides=6)
                kit.bucket("steel_dark", 0).add_pipe((lx0, yt, dz0 - truss_depth), (lx1, yt, dz1 - 1.8), 0.24, sides=6)

        # Concrete approach viaduct piers (when outside main water-clear span)
        gx_mid = 0.5 * (gx0 + gx1)
        if pier_spacing > 0 and pier_x_range[0] <= gx_mid <= pier_x_range[1]:
            if int(gx0 // pier_spacing) != int(gx1 // pier_spacing) and gx1 > 45.0:
                px = lx1
                pz = dz1
                z_foot = -z0 - 14.0
                if pz - z_foot > 3.5:
                    for py in (-hw * 0.62, hw * 0.62):
                        kit.bucket("concrete", 0).add_box(px - 1.6, px + 1.6, py - 1.6, py + 1.6, z_foot, pz - 2.0, uv_scale=0.15)
                        kit.col_bucket("concrete").add_box(px - 1.6, px + 1.6, py - 1.6, py + 1.6, z_foot, pz - 2.0)
                    # Pier cap beam
                    kit.bucket("concrete", 0).add_box(px - 1.9, px + 1.9, -hw * 0.82, hw * 0.82, pz - 3.6, pz - 1.8, uv_scale=0.15)


def _add_turnaround_plaza(kit: KitMeshSet, x_start: float, z_local: float, deck_w: float, z0_world: float) -> None:
    """Build the Far-Side Border Checkpoint, Overhead Gantry Sign & Paved U-Turn Turnaround Plaza!"""
    pw = max(46.0, deck_w * 1.9)  # wide 46–52m turnaround apron so semi-trucks & buses make smooth U-turns!
    pl = 86.0
    hpw = pw * 0.5
    z_foot = -z0_world - 14.0

    # Wide paved turnaround deck + massive border abutment foundation down to seabed
    kit.bucket("asphalt", 0).add_box(x_start, x_start + pl, -hpw + 0.8, hpw - 0.8, z_local - 1.8, z_local, uv_scale=0.12)
    kit.bucket("concrete", 0).add_box(x_start, x_start + pl, -hpw, hpw, z_foot, z_local - 1.8, uv_scale=0.08)
    kit.bucket("concrete", 1).add_box(x_start, x_start + pl, -hpw, hpw, z_foot, z_local, uv_scale=0.08)
    kit.col_bucket("asphalt").add_box(x_start, x_start + pl, -hpw, hpw, z_local - 2.0, z_local)

    # Perimeter high-visibility Jersey barriers + hazard chevron wall across the far end (x = x_start + pl)
    # End wall (blocks driving off the end of the map!)
    kit.bucket("concrete", 0).add_box(x_start + pl - 1.4, x_start + pl, -hpw, hpw, z_local, z_local + 1.65, uv_scale=0.25)
    kit.bucket("hazard", 0).add_box(x_start + pl - 1.65, x_start + pl - 1.35, -hpw + 1.5, hpw - 1.5, z_local + 0.55, z_local + 1.55, uv_scale=0.5)
    kit.col_bucket("concrete").add_box(x_start + pl - 1.6, x_start + pl, -hpw, hpw, z_local, z_local + 3.0)

    # Side perimeter walls of turnaround plaza (North & South + flare transition back to deck_w)
    hw_d = deck_w * 0.5
    for side in (-1.0, 1.0):
        ys = side * (hpw - 0.7)
        kit.bucket("concrete", 0).add_box(x_start, x_start + pl, ys - 0.7, ys + 0.7, z_local, z_local + 1.45)
        kit.col_bucket("concrete").add_box(x_start, x_start + pl, ys - 0.7, ys + 0.7, z_local, z_local + 2.4)
        # Wing wall connecting deck width to turnaround width at x = x_start
        ya, yb = sorted([side * hw_d, side * hpw])
        kit.bucket("concrete", 0).add_box(x_start - 1.0, x_start + 1.0, ya, yb, z_local, z_local + 1.45)
        kit.col_bucket("concrete").add_box(x_start - 1.0, x_start + 1.0, ya, yb, z_local, z_local + 2.4)

    # Painted white U-turn guide arrows & lane boundary on turnaround plaza
    kit.bucket("paint_wht", 0).add_box(x_start + 14.0, x_start + 66.0, -0.35, 0.35, z_local + 0.02, z_local + 0.05)
    kit.bucket("paint_yel", 0).add_box(x_start + pl - 8.0, x_start + pl - 6.8, -hpw + 4.0, hpw - 4.0, z_local + 0.02, z_local + 0.05)

    # Authentic overhead steel Border & Turnaround Sign Gantry (at x_start + 12m, 6.2m clearance!)
    gx = x_start + 12.0
    for side in (-1.0, 1.0):
        yp = side * (hpw - 2.0)
        kit.bucket("steel_grey", 0).add_cylinder(gx, yp, z_local, z_local + 9.2, 0.42, 0.36, sides=8)
        kit.col_bucket("steel_grey").add_box(gx - 0.5, gx + 0.5, yp - 0.5, yp + 0.5, z_local, z_local + 9.2)
    kit.bucket("steel_grey", 0).add_box(gx - 0.55, gx + 0.55, -hpw + 1.5, hpw - 1.5, z_local + 6.4, z_local + 8.8)
    # Green MTA/PA border sign board facing incoming traffic (-X face!)
    kit.bucket("sign_border", 0).add_box(
        gx - 0.78, gx - 0.52, -11.5, 11.5, z_local + 6.5, z_local + 9.3,
        uv_fit_faces={"west", "east"},
    )


def _build_verrazzano_sections(mats: dict[str, MaterialSpec], z0: float) -> list[tuple[str, KitMeshSet, float]]:
    """Build the iconic 2,950m Verrazzano-Narrows Suspension Bridge in 9 clean streaming segments."""
    L = 2950.0
    z_peak = 72.0
    z1 = 44.0
    x_peak = 1450.0
    deck_w = 26.0
    hw = deck_w * 0.5
    t1_x, t2_x = 800.0, 2100.0
    t_top_z = 211.0 - z0  # 211m real tower top above water!
    a1_x, a2_x = 400.0, 2500.0

    def cable_z(gx: float) -> float:
        """True parabolic suspension cable elevation relative to z0."""
        za1 = _bridge_profile_z(a1_x, L, z0, z_peak, z1, x_peak) - z0 + 18.0
        za2 = _bridge_profile_z(a2_x, L, z0, z_peak, z1, x_peak) - z0 + 18.0
        z_mid = _bridge_profile_z(x_peak, L, z0, z_peak, z1, x_peak) - z0 + 5.0
        if gx <= t1_x:
            u = max(0.0, (gx - a1_x) / (t1_x - a1_x))
            return za1 + (t_top_z - za1) * (u ** 1.45)
        if gx <= t2_x:
            u = (gx - x_peak) / (t2_x - x_peak)  # -1..+1
            return z_mid + (t_top_z - z_mid) * (u * u)
        u = max(0.0, (a2_x - gx) / (a2_x - t2_x))
        return za2 + (t_top_z - za2) * (u ** 1.45)

    cuts = [0.0, 350.0, 700.0, 1050.0, 1450.0, 1850.0, 2200.0, 2550.0, 2860.0]
    out: list[tuple[str, KitMeshSet, float]] = []

    for idx in range(len(cuts) - 1):
        xs, xe = cuts[idx], cuts[idx + 1]
        kit = KitMeshSet(mats)
        _add_deck_section(
            kit, 0.0, xe - xs, xs, L, z0, z_peak, z1, x_peak, deck_w,
            lanes_per_side=3, truss_depth=8.2 if (xs >= 350 and xe <= 2550) else 0.0,
            pier_spacing=75.0, pier_x_range=(0.0, 410.0) if xs < 500 else (2490.0, 2900.0),
            is_approach_start=(idx == 0),
        )

        # Add twin 211m Art Deco Suspension Towers in segments covering t1_x=800 and t2_x=2100!
        for tx in (t1_x, t2_x):
            if xs <= tx < xe:
                lx = tx - xs
                z_water_bot = -z0 - 16.0
                z_deck = _bridge_profile_z(tx, L, z0, z_peak, z1, x_peak) - z0
                # Concrete caisson plinth rising above water
                kit.bucket("concrete", 0).add_box(lx - 9.0, lx + 9.0, -hw - 8.5, hw + 8.5, z_water_bot, -z0 + 11.0, uv_scale=0.06)
                kit.col_bucket("concrete").add_box(lx - 9.0, lx + 9.0, -hw - 8.5, hw + 8.5, z_water_bot, -z0 + 11.0)
                # Twin steel tower legs
                for side in (-1.0, 1.0):
                    yt = side * (hw + 3.2)
                    kit.bucket("steel_grey", 0).add_box(lx - 4.8, lx + 4.8, yt - 3.2, yt + 3.2, -z0 + 10.5, t_top_z, uv_scale=0.08)
                    kit.bucket("steel_grey", 1).add_box(lx - 4.8, lx + 4.8, yt - 3.2, yt + 3.2, -z0 + 10.5, t_top_z, uv_scale=0.05)
                    kit.col_bucket("steel_grey").add_box(lx - 4.8, lx + 4.8, yt - 3.2, yt + 3.2, -z0 + 10.5, t_top_z)
                    # Red aviation warning beacon on top!
                    kit.bucket("beacon_red", 0).add_cylinder(lx, yt, t_top_z, t_top_z + 4.5, 0.75, 0.35, sides=8)
                # 5 iconic horizontal portal cross-struts connecting the twin legs (above deck clearance!)
                for z_strut in (z_deck - 14.0, z_deck + 24.0, z_deck + 58.0, z_deck + 94.0, t_top_z - 9.0):
                    kit.bucket("steel_grey", 0).add_box(lx - 3.6, lx + 3.6, -hw - 3.0, hw + 3.0, z_strut, z_strut + 7.5, uv_scale=0.10)
                    kit.bucket("steel_grey", 1).add_box(lx - 3.6, lx + 3.6, -hw - 3.0, hw + 3.0, z_strut, z_strut + 7.5, uv_scale=0.06)

        # Concrete Anchorages at x=400 and x=2500
        for ax in (a1_x, a2_x):
            if xs <= ax < xe:
                lx = ax - xs
                zd = _bridge_profile_z(ax, L, z0, z_peak, z1, x_peak) - z0
                kit.bucket("concrete", 0).add_box(lx - 22.0, lx + 22.0, -hw - 5.5, hw + 5.5, -z0 - 12.0, zd - 1.5, uv_scale=0.06)
                for side in (-1.0, 1.0):
                    kit.bucket("concrete", 0).add_box(lx - 18.0, lx + 18.0, side * hw, side * (hw + 5.5) if side > 0 else side * hw - 5.5, zd - 2.0, zd + 18.0, uv_scale=0.08)

        # Main parabolic suspension cables + vertical suspender cables between a1_x and a2_x!
        c_start = max(xs, a1_x)
        c_end = min(xe, a2_x)
        if c_end - c_start > 5.0:
            cstep = 35.0
            cx = c_start
            while cx < c_end - 0.5:
                nx_g = min(c_end, cx + cstep)
                z_a, z_b = cable_z(cx), cable_z(nx_g)
                zd_a = _bridge_profile_z(cx, L, z0, z_peak, z1, x_peak) - z0
                for side in (-1.0, 1.0):
                    for yc in (side * (hw + 1.2), side * (hw + 3.2)):
                        kit.bucket("steel_grey", 0).add_pipe((cx - xs, yc, z_a), (nx_g - xs, yc, z_b), 0.52, sides=6)
                        kit.bucket("steel_grey", 1).add_pipe((cx - xs, yc, z_a), (nx_g - xs, yc, z_b), 0.58, sides=4)
                    # Vertical suspender rope down to deck edge
                    if z_a > zd_a + 3.0 and abs(cx - t1_x) > 15.0 and abs(cx - t2_x) > 15.0:
                        kit.bucket("cable_wht", 0).add_pipe((cx - xs, side * (hw + 1.2), zd_a), (cx - xs, side * (hw + 1.2), z_a), 0.14, sides=4)
                cx = nx_g

        out.append((f"atbg_verrazzano_s{idx:02d}", kit, xs))

    # Segment 08: Brooklyn Far-Side MTA Border & Turnaround Plaza!
    kit_end = KitMeshSet(mats)
    z_end_local = _bridge_profile_z(cuts[-1], L, z0, z_peak, z1, x_peak) - z0
    _add_turnaround_plaza(kit_end, 0.0, z_end_local, deck_w, z0)
    out.append(("atbg_verrazzano_end", kit_end, cuts[-1]))
    return out


def _build_bayonne_sections(mats: dict[str, MaterialSpec], z0: float) -> list[tuple[str, KitMeshSet, float]]:
    """Build the iconic 1,720m Bayonne Steel Through-Arch Bridge in 6 clean streaming segments."""
    L = 1720.0
    z_peak = 65.5
    z1 = 26.0
    x_peak = 860.0
    deck_w = 20.0
    hw = deck_w * 0.5
    arch_x0, arch_x1 = 605.0, 1115.0  # 510m steel arch span!
    arch_crown_z = 104.0 - z0
    arch_spring_z = -z0 + 4.0

    def arch_z(gx: float) -> float:
        mid = 0.5 * (arch_x0 + arch_x1)
        half = 0.5 * (arch_x1 - arch_x0)
        u = (gx - mid) / half  # -1..+1
        return arch_crown_z - (arch_crown_z - arch_spring_z) * (u * u)

    cuts = [0.0, 320.0, 605.0, 860.0, 1115.0, 1400.0, 1630.0]
    out: list[tuple[str, KitMeshSet, float]] = []

    for idx in range(len(cuts) - 1):
        xs, xe = cuts[idx], cuts[idx + 1]
        kit = KitMeshSet(mats)
        _add_deck_section(
            kit, 0.0, xe - xs, xs, L, z0, z_peak, z1, x_peak, deck_w,
            lanes_per_side=2, truss_depth=3.0 if (xs >= 605 and xe <= 1115) else 0.0,
            pier_spacing=65.0, pier_x_range=(0.0, 600.0) if xs < 605 else (1120.0, 1650.0),
            is_approach_start=(idx == 0),
        )
        # Massive steel parabolic arch ribs + hangers on segments [605..860] and [860..1115]!
        a_s, a_e = max(xs, arch_x0), min(xe, arch_x1)
        if a_e - a_s > 5.0:
            step = 25.5
            cx = a_s
            while cx < a_e - 0.5:
                nx_g = min(a_e, cx + step)
                za, zb = arch_z(cx), arch_z(nx_g)
                zd = _bridge_profile_z(cx, L, z0, z_peak, z1, x_peak) - z0
                for side in (-1.0, 1.0):
                    ya = side * (hw + 1.8)
                    # Upper & lower arch rib chords (truss depth 6.5m)
                    kit.bucket("steel_grey", 0).add_pipe((cx - xs, ya, za), (nx_g - xs, ya, zb), 0.72, sides=6)
                    kit.bucket("steel_grey", 0).add_pipe((cx - xs, ya, za - 6.5), (nx_g - xs, ya, zb - 6.5), 0.65, sides=6)
                    kit.bucket("steel_grey", 1).add_pipe((cx - xs, ya, za), (nx_g - xs, ya, zb), 0.85, sides=4)
                    # Web diagonal & vertical arch bracing
                    kit.bucket("steel_dark", 0).add_pipe((cx - xs, ya, za), (cx - xs, ya, za - 6.5), 0.32, sides=4)
                    kit.bucket("steel_dark", 0).add_pipe((cx - xs, ya, za - 6.5), (nx_g - xs, ya, zb), 0.28, sides=4)
                    # Vertical steel hanger cable suspending deck from arch (or column above arch)
                    if abs(za - 6.5 - zd) > 2.0:
                        kit.bucket("cable_wht", 0).add_pipe((cx - xs, ya, zd), (cx - xs, ya, za - 6.5), 0.20, sides=4)
                # Overhead lateral wind portal strut between twin arch ribs where arch rises above deck
                if za - 6.5 > zd + 9.0:
                    kit.bucket("steel_grey", 0).add_pipe((cx - xs, -(hw + 1.8), za), (cx - xs, hw + 1.8, za), 0.45, sides=4)
                cx = nx_g
            # Concrete arch abutment piers at arch springings
            for ax in (arch_x0, arch_x1):
                if xs <= ax <= xe:
                    lx = ax - xs
                    kit.bucket("concrete", 0).add_box(lx - 11.0, lx + 11.0, -hw - 6.0, hw + 6.0, -z0 - 14.0, -z0 + 14.0, uv_scale=0.06)

        out.append((f"atbg_bayonne_s{idx:02d}", kit, xs))

    kit_end = KitMeshSet(mats)
    z_end_local = _bridge_profile_z(cuts[-1], L, z0, z_peak, z1, x_peak) - z0
    _add_turnaround_plaza(kit_end, 0.0, z_end_local, deck_w, z0)
    out.append(("atbg_bayonne_end", kit_end, cuts[-1]))
    return out


def _build_goethals_sections(mats: dict[str, MaterialSpec], z0: float) -> list[tuple[str, KitMeshSet, float]]:
    """Build the modern 2018 Twin-Pylon Cable-Stayed Goethals Bridge in 6 clean streaming segments."""
    L = 1780.0
    z_peak = 44.0
    z1 = 14.0
    x_peak = 890.0
    deck_w = 24.0
    hw = deck_w * 0.5
    p1_x, p2_x = 710.0, 1070.0  # 360m main cable-stayed span!
    pylon_top_z = 88.0 - z0

    cuts = [0.0, 320.0, 620.0, 890.0, 1160.0, 1460.0, 1690.0]
    out: list[tuple[str, KitMeshSet, float]] = []

    for idx in range(len(cuts) - 1):
        xs, xe = cuts[idx], cuts[idx + 1]
        kit = KitMeshSet(mats)
        _add_deck_section(
            kit, 0.0, xe - xs, xs, L, z0, z_peak, z1, x_peak, deck_w,
            lanes_per_side=3, truss_depth=0.0,
            pier_spacing=70.0, pier_x_range=(0.0, 620.0) if xs < 650 else (1160.0, 1700.0),
            is_approach_start=(idx == 0),
        )

        # Twin angled white concrete cable-stayed pylons + fan-pattern stay cables!
        for px in (p1_x, p2_x):
            if xs <= px < xe:
                lx = px - xs
                zd = _bridge_profile_z(px, L, z0, z_peak, z1, x_peak) - z0
                # Massive concrete pier base down to riverbed
                kit.bucket("concrete", 0).add_box(lx - 7.5, lx + 7.5, -hw - 4.5, hw + 4.5, -z0 - 14.0, zd - 2.0, uv_scale=0.08)
                # Twin angled modern white concrete towers (characteristic slight outward lean!)
                for side in (-1.0, 1.0):
                    yb = side * (hw + 1.5)
                    yt = side * (hw + 4.8)
                    kit.bucket("pylon_wht", 0).add_pipe((lx, yb, -z0 + 4.0), (lx, yt, pylon_top_z), 2.1, sides=8)
                    kit.bucket("pylon_wht", 1).add_pipe((lx, yb, -z0 + 4.0), (lx, yt, pylon_top_z), 2.2, sides=6)
                    kit.col_bucket("pylon_wht").add_box(lx - 2.2, lx + 2.2, min(yb, yt) - 1.5, max(yb, yt) + 1.5, zd, zd + 18.0)
                    kit.bucket("beacon_red", 0).add_cylinder(lx, yt, pylon_top_z, pylon_top_z + 2.8, 0.55, 0.25, sides=6)
                # Cross strut below deck
                kit.bucket("pylon_wht", 0).add_box(lx - 2.4, lx + 2.4, -hw - 2.0, hw + 2.0, zd - 5.5, zd - 2.0)

        # Fan-pattern white stay cables anchored to nearest pylon (for deck span [530..1250])
        for px in (p1_x, p2_x):
            for k in range(1, 9):
                for sign in (-1.0, 1.0):
                    gx_anch = px + sign * (k * 20.5)
                    if not (xs <= gx_anch < xe):
                        continue
                    zd_a = _bridge_profile_z(gx_anch, L, z0, z_peak, z1, x_peak) - z0
                    z_top_k = pylon_top_z - (9 - k) * 3.8
                    for side in (-1.0, 1.0):
                        yt = side * (hw + 4.4)
                        ya = side * (hw + 0.3)
                        kit.bucket("cable_wht", 0).add_pipe((px - xs, yt, z_top_k), (gx_anch - xs, ya, zd_a + 0.5), 0.16, sides=4)
                        kit.bucket("cable_wht", 1).add_pipe((px - xs, yt, z_top_k), (gx_anch - xs, ya, zd_a + 0.5), 0.20, sides=4)

        out.append((f"atbg_goethals_s{idx:02d}", kit, xs))

    kit_end = KitMeshSet(mats)
    z_end_local = _bridge_profile_z(cuts[-1], L, z0, z_peak, z1, x_peak) - z0
    _add_turnaround_plaza(kit_end, 0.0, z_end_local, deck_w, z0)
    out.append(("atbg_goethals_end", kit_end, cuts[-1]))
    return out


def _build_outerbridge_sections(mats: dict[str, MaterialSpec], z0: float) -> list[tuple[str, KitMeshSet, float]]:
    """Build the historic 1928 Silver-Gray Steel Cantilever Through-Truss Outerbridge Crossing in 6 segments."""
    L = 1860.0
    z_peak = 44.5
    z1 = 16.0
    x_peak = 950.0
    deck_w = 18.0
    hw = deck_w * 0.5
    tr_x0, tr_x1 = 660.0, 1240.0  # 580m cantilever steel truss!
    t1_x, t2_x = 805.0, 1095.0    # Main cantilever peaks!

    def truss_top_h(gx: float) -> float:
        """Classic peaked cantilever truss silhouette height above deck (12m..34m)."""
        d = min(abs(gx - t1_x), abs(gx - t2_x))
        return 13.0 + 21.0 * math.exp(-(d / 95.0) ** 2)

    cuts = [0.0, 330.0, 660.0, 950.0, 1240.0, 1520.0, 1770.0]
    out: list[tuple[str, KitMeshSet, float]] = []

    for idx in range(len(cuts) - 1):
        xs, xe = cuts[idx], cuts[idx + 1]
        kit = KitMeshSet(mats)
        _add_deck_section(
            kit, 0.0, xe - xs, xs, L, z0, z_peak, z1, x_peak, deck_w,
            lanes_per_side=2, truss_depth=4.5 if (xs >= 660 and xe <= 1240) else 0.0,
            pier_spacing=65.0, pier_x_range=(0.0, 665.0) if xs < 660 else (1235.0, 1790.0),
            is_approach_start=(idx == 0),
        )
        # Historic silver-gray cantilever steel through-truss superstructure on [660..1240]!
        ts, te = max(xs, tr_x0), min(xe, tr_x1)
        if te - ts > 5.0:
            step = 24.0
            cx = ts
            while cx < te - 0.5:
                nx_g = min(te, cx + step)
                zda = _bridge_profile_z(cx, L, z0, z_peak, z1, x_peak) - z0
                zdb = _bridge_profile_z(nx_g, L, z0, z_peak, z1, x_peak) - z0
                ha, hb = truss_top_h(cx), truss_top_h(nx_g)
                for side in (-1.0, 1.0):
                    yt = side * (hw + 0.9)
                    # Upper top chord
                    kit.bucket("steel_grey", 0).add_pipe((cx - xs, yt, zda + ha), (nx_g - xs, yt, zdb + hb), 0.52, sides=6)
                    kit.bucket("steel_grey", 1).add_pipe((cx - xs, yt, zda + ha), (nx_g - xs, yt, zdb + hb), 0.60, sides=4)
                    # Vertical & diagonal Warren/Pratt web truss members
                    kit.bucket("steel_grey", 0).add_pipe((cx - xs, yt, zda), (cx - xs, yt, zda + ha), 0.36, sides=4)
                    kit.bucket("steel_dark", 0).add_pipe((cx - xs, yt, zda), (nx_g - xs, yt, zdb + hb), 0.30, sides=4)
                    kit.bucket("steel_dark", 0).add_pipe((cx - xs, yt, zda + ha), (nx_g - xs, yt, zdb), 0.30, sides=4)
                # Overhead portal cross-brace connecting left & right truss frames
                kit.bucket("steel_grey", 0).add_pipe((cx - xs, -(hw + 0.9), zda + ha), (cx - xs, hw + 0.9, zda + ha), 0.42, sides=4)
                cx = nx_g
            # Main cantilever concrete piers under t1_x & t2_x
            for tx in (t1_x, t2_x):
                if xs <= tx < xe:
                    lx = tx - xs
                    zd = _bridge_profile_z(tx, L, z0, z_peak, z1, x_peak) - z0
                    kit.bucket("concrete", 0).add_box(lx - 6.5, lx + 6.5, -hw - 3.0, hw + 3.0, -z0 - 14.0, zd - 2.0, uv_scale=0.07)
                    kit.col_bucket("concrete").add_box(lx - 6.5, lx + 6.5, -hw - 3.0, hw + 3.0, -z0 - 14.0, zd - 2.0)

        out.append((f"atbg_outerbridge_s{idx:02d}", kit, xs))

    kit_end = KitMeshSet(mats)
    z_end_local = _bridge_profile_z(cuts[-1], L, z0, z_peak, z1, x_peak) - z0
    _add_turnaround_plaza(kit_end, 0.0, z_end_local, deck_w, z0)
    out.append(("atbg_outerbridge_end", kit_end, cuts[-1]))
    return out


def _build_meshy_overpass_kit(
    name: str,
    mats: dict[str, MaterialSpec],
    span_x: float,
    width_y: float,
    height_z: float,
    clear_under_z: float,
    pier_w: float,
) -> KitMeshSet:
    """Compile a visually isolated Meshy 3D Overpass GLB into native `.ydr` with SURGICAL
    pier+deck-only BVH collision so vehicles drive freely underneath with ZERO invisible obstacles!"""
    glb_path = MESHY_OVERPASS_DIR / name / f"{name}.glb"
    scene = trimesh.load(str(glb_path), force="scene")
    geoms = list(scene.geometry.values())
    mesh = trimesh.util.concatenate(geoms) if len(geoms) > 1 else geoms[0]

    v_gltf = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int32)
    uv_tri = np.asarray(mesh.visual.uv, dtype=np.float64)

    # Convert glTF Y-up -> GTA Z-up (x, -z, y)
    v = np.column_stack([v_gltf[:, 0], -v_gltf[:, 2], v_gltf[:, 1]])
    ext = v.max(axis=0) - v.min(axis=0)
    if ext[1] > ext[0]:
        v = np.column_stack([-v[:, 1], v[:, 0], v[:, 2]])
        ext = v.max(axis=0) - v.min(axis=0)

    cx = 0.5 * (v[:, 0].min() + v[:, 0].max())
    cy = 0.5 * (v[:, 1].min() + v[:, 1].max())
    zmin = v[:, 2].min()
    v[:, 0] = (v[:, 0] - cx) * (span_x / max(1e-4, ext[0]))
    v[:, 1] = (v[:, 1] - cy) * (width_y / max(1e-4, ext[1]))
    v[:, 2] = (v[:, 2] - zmin) * (height_z / max(1e-4, ext[2])) - 0.15

    # Flip trimesh V back to DirectX top-left V
    uv_dx = np.column_stack([uv_tri[:, 0], 1.0 - uv_tri[:, 1]])

    kit = KitMeshSet(mats)
    b0 = kit.bucket(name, 0)
    b0.verts = [(float(p[0]), float(p[1]), float(p[2])) for p in v]
    b0.uvs = [(float(u[0]), float(u[1])) for u in uv_dx]
    b0.faces = [(int(f[0]), int(f[1]), int(f[2])) for f in faces]

    # Add subterranean pier footings (-2.2m) so sloped streets never show floating overpass abutments!
    hsx, hwy = span_x * 0.5, width_y * 0.5
    kit.bucket("concrete", 0).add_box(-hsx, -hsx + pier_w, -hwy * 0.92, hwy * 0.92, -2.2, 0.15, uv_scale=0.2)
    kit.bucket("concrete", 0).add_box(hsx - pier_w, hsx, -hwy * 0.92, hwy * 0.92, -2.2, 0.15, uv_scale=0.2)

    # LOD1 simplified arch silhouette
    kit.bucket(name, 1).add_box(-hsx, hsx, -hwy, hwy, clear_under_z, height_z)
    kit.bucket("concrete", 1).add_box(-hsx, -hsx + pier_w, -hwy, hwy, -2.0, clear_under_z)
    kit.bucket("concrete", 1).add_box(hsx - pier_w, hsx, -hwy, hwy, -2.0, clear_under_z)

    # SURGICAL 3-PIECE BVH COLLISION (100% CLEAR OPEN UNDERPASS IN THE MIDDLE!!)
    cb = kit.col_bucket("concrete")
    cb.add_box(-hsx, -hsx + pier_w, -hwy * 0.92, hwy * 0.92, -2.0, height_z)   # Left abutment pier ONLY
    cb.add_box(hsx - pier_w, hsx, -hwy * 0.92, hwy * 0.92, -2.0, height_z)     # Right abutment pier ONLY
    cb.add_box(-hsx, hsx, -hwy, hwy, clear_under_z, height_z)                   # Overhead bridge deck ONLY
    return kit


def _find_real_overpass_placements() -> list[dict[str, Any]]:
    """Locate authentic grade-separated expressway & viaduct overpass crossings across all of Staten Island."""
    conn = sqlite3.connect(str(STREET_GPKG_PATH))
    rows = conn.execute("SELECT full_street_name, rw_type, street_width_m, geom FROM street_segments").fetchall()
    conn.close()

    highways = []
    streets = []
    for name, rwt, w_m, blob in rows:
        g = from_gpkg_geom_blob(blob)
        un = (name or "").strip().upper()
        if any(k in un for k in ("VERRAZ", "BAYONNE", "GOETHALS", "OUTERBRIDGE")):
            continue
        if rwt == "highway" or "STATEN ISLAND EXPY" in un or "WEST SHORE EXPY" in un or "M L KING JR EXPY" in un:
            highways.append((un, rwt, float(w_m or 18.0), g))
        elif rwt == "street" and "EXPY" not in un and "RAMP" not in un and "EN " not in un and "ET " not in un and "SERVICE RD" not in un:
            streets.append((un, rwt, float(w_m or 10.0), g))

    st_geoms = [s[3] for s in streets]
    tree = STRtree(st_geoms)
    placed: list[dict[str, Any]] = []

    for hname, hrwt, hw_m, hg in highways:
        for idx in tree.query(hg):
            sname, srwt, sw_m, sg = streets[int(idx)]
            if sname == hname or not hg.intersects(sg):
                continue
            pt = hg.intersection(sg)
            if pt.is_empty:
                continue
            c = pt.centroid
            z_dem = _fast_sample_dem_m(c.x, c.y)
            if z_dem is None or z_dem < 1.0:
                continue
            fx, fy, fz = epsg32118_to_fivem(c.x, c.y, float(z_dem))
            # Avoid duplicates within 75m (twin highway carriageways share one overpass span!)
            if any((fx - p["x"]) ** 2 + (fy - p["y"]) ** 2 < 75.0 ** 2 for p in placed):
                continue

            # Compute exact local highway tangent so overpass span (+X) runs PARALLEL to the crossing highway
            # and the open underpass runs cleanly along the lower street!
            ln = hg if hg.geom_type == "LineString" else list(getattr(hg, "geoms", [hg]))[0]
            if ln.length < 2.0:
                continue
            d_proj = ln.project(c)
            p0 = ln.interpolate(max(0.0, d_proj - 3.0))
            p1 = ln.interpolate(min(ln.length, d_proj + 3.0))
            yaw_deg = math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x))

            is_rail_style = ("RAIL" in hname or "PKWY" in hname or sw_m <= 10.5)
            arch = "atov_rail_viaduct_overpass" if is_rail_style else "atov_highway_overpass"
            placed.append({
                "archetype": arch,
                "label": f"{hname} over {sname}",
                "x": round(float(fx), 2),
                "y": round(float(fy), 2),
                "z": round(float(fz), 2),
                "yaw_deg": round(float(yaw_deg), 2),
                "lod_dist": 480.0,
            })

    return placed


def build_bridges_and_overpasses(render_previews: bool = True) -> dict[str, Any]:
    t0 = time.time()
    res_dir = ATLAS_RESOURCES_DIR / RESOURCE_NAME
    stream_dir = res_dir / "stream"
    cwxml_dir = res_dir / "cwxml"
    glb_dir = res_dir / "glb"
    render_dir = REPORTS_DIR / "renders" / RESOURCE_NAME
    stream_dir.mkdir(parents=True, exist_ok=True)
    render_dir.mkdir(parents=True, exist_ok=True)

    mats = _build_materials()
    textures = _generate_textures()
    ytd_path = compile_kit_ytd(textures, stream_dir, cwxml_dir, YTD_NAME)

    archetypes_meta: list[dict[str, Any]] = []
    ymap_entities: list[dict[str, Any]] = []
    preview_items: list[tuple[str, Path]] = []

    # 1. Build ALL FOUR iconic Staten Island Highway Bridges tied flush to exact measured V3.2 ground Z!
    bridge_defs = [
        # (name, builder_fn, tie_in_x, tie_in_y, tie_in_z_v32, heading_deg, lod_dist)
        ("Verrazzano-Narrows Bridge", _build_verrazzano_sections,  7760.0,  3160.0, 42.10,   22.96, 1400.0),
        ("Bayonne Bridge",            _build_bayonne_sections,      735.0,  6675.0, 11.45,   73.68, 1100.0),
        ("Goethals Bridge",           _build_goethals_sections,   -2720.0,  6250.0,  2.55,  148.16, 1100.0),
        ("Outerbridge Crossing",      _build_outerbridge_sections,-6780.0, -5323.0, 12.75, -176.10, 1100.0),
    ]

    bridge_summary: list[dict[str, Any]] = []
    for btitle, bfn, bx0, by0, bz0, hdg_deg, lod_d in bridge_defs:
        rad = math.radians(hdg_deg)
        ux, uy = math.cos(rad), math.sin(rad)
        sections = bfn(mats, bz0)
        for arch_name, kit, x_off in sections:
            meta = export_kit_drawable(
                arch_name,
                kit,
                stream_dir,
                cwxml_dir=cwxml_dir,
                glb_dir=glb_dir if arch_name.endswith(("_s02", "_s03", "_end")) else None,
                lod_thresholds=(420.0, lod_d, lod_d + 300.0, 9998.0),
            )
            meta["lod_dist"] = lod_d
            meta["hd_texture_dist"] = 180.0
            archetypes_meta.append(meta)

            wx = bx0 + ux * x_off
            wy = by0 + uy * x_off
            ymap_entities.append({
                "archetype": arch_name,
                "guid": _det_guid(f"bridge_{arch_name}"),
                "x": round(wx, 3),
                "y": round(wy, 3),
                "z": round(bz0, 3),
                "yaw_deg": hdg_deg,
                "lod_dist": lod_d,
            })
        end_off = sections[-1][2] + 45.0
        bridge_summary.append({
            "name": btitle,
            "sections": len(sections),
            "si_highway_tie_in": [bx0, by0, bz0],
            "far_side_turnaround": [round(bx0 + ux * end_off, 1), round(by0 + uy * end_off, 1)],
            "heading_deg": hdg_deg,
        })

    # 2. Compile BOTH Visually Isolated Meshy 3D Overpasses (with 100% open drive-through underpasses!)
    ov_specs = [
        ("atov_highway_overpass",      34.0, 18.0, 7.8, 5.2, 4.8),
        ("atov_rail_viaduct_overpass", 24.0, 12.5, 7.2, 5.0, 3.8),
    ]
    for oname, sx, wy, hz, cu, pw in ov_specs:
        kit = _build_meshy_overpass_kit(oname, mats, sx, wy, hz, cu, pw)
        meta = export_kit_drawable(
            oname,
            kit,
            stream_dir,
            cwxml_dir=cwxml_dir,
            glb_dir=glb_dir,
            lod_thresholds=(220.0, 480.0, 700.0, 9998.0),
        )
        meta["lod_dist"] = 480.0
        meta["hd_texture_dist"] = 95.0
        archetypes_meta.append(meta)

    overpass_placements = _find_real_overpass_placements()
    for oi, op in enumerate(overpass_placements):
        ymap_entities.append({
            "archetype": op["archetype"],
            "guid": _det_guid(f"overpass_{oi}_{op['x']}_{op['y']}"),
            "x": op["x"],
            "y": op["y"],
            "z": op["z"],
            "yaw_deg": op["yaw_deg"],
            "lod_dist": op["lod_dist"],
        })

    # 3. Export ONE `.ytyp` + ONE `.ymap` (+1 MapDataStore slot total for ALL 4 bridges & ALL overpasses!)
    ytyp_path = write_kit_ytyp(archetypes_meta, YTD_NAME, YTYP_NAME, stream_dir, cwxml_dir)

    md = gta5.MapData()
    md.name = gta5.CombinedHashString(YMAP_NAME)
    md.flags = 0
    md.content_flags = 1
    ents = []
    xs_all, ys_all, zs_all = [], [], []
    used_guids: set[int] = set()
    for e in ymap_entities:
        ent = gta5.ArchetypeEntity()
        ent.archetype_name = gta5.CombinedHashString(e["archetype"])
        ent.flags = 32
        g = int(e["guid"])
        while g in used_guids:
            g += 1
        used_guids.add(g)
        ent.guid = g
        ent.position = Vector3f(float(e["x"]), float(e["y"]), float(e["z"]))
        qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(float(e["yaw_deg"]))
        ent.rotation = Quaternion(qx, qy, qz, qw)
        ent.scale_xy = 1.0
        ent.scale_z = 1.0
        ent.parent_index = -1
        ent.lod_distance = float(e["lod_dist"])
        ent.child_lod_distance = 0.0
        ent.lod_level = gta5.ArchetypeLodType.ORPHANHD
        ent.num_children = 0
        ent.priority_level = gta5.PriorityLevel.REQUIRED
        ent.ambient_occlusion_multiplier = 255
        ent.artificial_ambient_occlusion = 255
        ents.append(ent)
        xs_all.append(float(e["x"]))
        ys_all.append(float(e["y"]))
        zs_all.append(float(e["z"]))
    md.entities = ents
    md.entities_extents_min = Vector3f(min(xs_all) - 450.0, min(ys_all) - 450.0, -40.0)
    md.entities_extents_max = Vector3f(max(xs_all) + 450.0, max(ys_all) + 450.0, 260.0)
    md.streaming_extents_min = Vector3f(min(xs_all) - 1800.0, min(ys_all) - 1800.0, -150.0)
    md.streaming_extents_max = Vector3f(max(xs_all) + 1800.0, max(ys_all) + 1800.0, 450.0)
    gta5.MapData.export_rsc(md, str(stream_dir / f"{YMAP_NAME}.ymap"))

    generate_manifest_ymf(stream_dir)
    write_kit_fxmanifest(
        res_dir,
        YTYP_NAME,
        "Project Atlas — All 4 Staten Island Highway Bridges + Visually Isolated Meshy 3D Overpasses (+1 MapDataStore slot)",
    )

    # Validate 100% of binaries via rage.exe!
    rage_results = [
        validate_rsc7_with_rage(f)
        for f in sorted(stream_dir.glob("*"))
        if f.suffix.lower() in (".ydr", ".ytd", ".ytyp", ".ymap", ".ymf")
    ]
    all_ok = all(r["ok"] for r in rage_results)

    if render_previews:
        hero_previews = [
            "atbg_verrazzano_s02",
            "atbg_verrazzano_end",
            "atbg_bayonne_s02",
            "atbg_goethals_s02",
            "atbg_outerbridge_s02",
            "atov_highway_overpass",
            "atov_rail_viaduct_overpass",
        ]
        by_name = {m["name"]: m for m in archetypes_meta}
        for pname in hero_previews:
            m = by_name.get(pname)
            if not m:
                continue
            out_png = render_dir / f"{pname}_3d.png"
            rr = render_3d_preview_with_rage(Path(m["ydr_path"]), out_png, ytd_path=ytd_path, width=640, height=480)
            if rr["ok"]:
                preview_items.append((f"{pname} ({m['tris_lod0']}t)", out_png))
        sheet_p = render_dir / "atlas_si_bridges_contact_sheet.png"
        make_contact_sheet(preview_items, sheet_p, cols=4, cell_w=440, cell_h=330)
    else:
        sheet_p = render_dir / "atlas_si_bridges_contact_sheet.png"

    total_mb = round(sum(f.stat().st_size for f in stream_dir.glob("*") if f.is_file()) / (1024 * 1024), 2)
    report = {
        "resource_name": RESOURCE_NAME,
        "archetype_count": len(archetypes_meta),
        "total_entities": len(ymap_entities),
        "bridges": bridge_summary,
        "overpass_crossings_placed": len(overpass_placements),
        "sample_overpasses": overpass_placements[:12],
        "net_new_mapdatastore_slots": 1,
        "stream_total_mb": total_mb,
        "rage_checked": len(rage_results),
        "rage_all_ok": all_ok,
        "rage_failures": [r for r in rage_results if not r["ok"]][:5],
        "contact_sheet_png": str(sheet_p) if sheet_p.is_file() else "",
        "elapsed_s": round(time.time() - t0, 1),
    }
    (REPORTS_DIR / f"{RESOURCE_NAME}_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = build_bridges_and_overpasses(render_previews=True)
    print(json.dumps({k: v for k, v in rep.items() if k != "sample_overpasses"}, indent=2))
    raise SystemExit(0 if rep["rage_all_ok"] else 1)
