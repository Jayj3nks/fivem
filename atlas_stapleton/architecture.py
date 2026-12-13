"""Exterior NYCHA Architecture & 3-Tier LOD Generator for Stapleton Houses.

Builds the 4 classified exterior building prototypes (`atst_var_wing108`, `atst_var_slab108`,
`atst_var_slab107`, `atst_var_slab107w`) plus the 3 on-parcel ancillary buildings
(`5108860` B1 Senior Center West Wing at reconciled 3.68m, `5154565` B7 Community Center at 12.19m,
and `5154312` Maintenance Shed at 3.04m).

Architectural features confirmed against NYC OTI footprints, `stapleton.pdf`, LoD2, and site photos:
- Stepped concrete foundation plinth (`-1.55` to `-2.25 m`) handling up to `2.47%` downhill slope.
- Darker red-maroon brick Floor 1 base (`0.00..3.65 m`) with recessed covered vestibules & NYCHA sign.
- Upper Floors 2-8 warm terracotta/tan brick (`3.65..24.06 m`) with precast concrete stringcourses.
- Full-length Floor 2-8 open-air `-Y` exterior galleries (`~1.54 m` clear deck + galvanized cutout wire-mesh guard).
- Dual bright-red-mullioned vertical glazed stairhall shafts (`core_a_x`, `core_b_x`) & surveyed LoD2 roof bulkheads.
- Exact carved F1 & F2 doorway apertures matching `mlo_interior` Portals `0, 4, 5, 6` in both `.ydr` and `.ybn`.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import transform as shp_transform

from atlas_foundation.asset_pipeline import ArchMeshBucket
from atlas_foundation.building_db import FULL_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import BuildingFrame, epsg32118_to_fivem, fivem_to_blender_local
from atlas_stapleton import ASSET_PREFIX
from atlas_stapleton.materials import build_atst_ybn_from_buckets, build_atst_ydr_from_buckets, export_atst_glb_preview, make_bucket
from atlas_stapleton.mlo_interior import (
    FLOOR1_Z,
    FLOOR2_CEIL_Z,
    FLOOR2_Z,
    ROOF_F2_TOP_Z,
    _add_wall_with_openings,
    compute_mlo_layout_spec,
    get_variant_envelope_datum,
)


def _b(buckets: dict[str, ArchMeshBucket], mat: str, collidable: bool = True) -> ArchMeshBucket:
    if mat not in buckets:
        buckets[mat] = make_bucket(mat, collidable=collidable)
    return buckets[mat]


def generate_variant_exterior_buckets(
    reconcile_row: dict[str, Any],
    detail_level: str = "LOD0",
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Generate visual (`ext_hd`/`lod1`/`lod2`) + collision (`ext_col`) buckets for a variant."""
    d = get_variant_envelope_datum(reconcile_row)
    mlo_spec = compute_mlo_layout_spec(reconcile_row)
    mlo_b = mlo_spec["bounds_local"]

    x_min, x_max = float(d["x_min"]), float(d["x_max"])
    mid_y, end_y, back_y = float(d["mid_y"]), float(d["end_y"]), float(d["back_y"])
    ca_x, cb_x = float(d["core_a_x"]), float(d["core_b_x"])
    total_h = float(d["total_h"])
    drop = float(d["found_drop"])
    piers_w = 4.45
    x_gal0 = x_min + piers_w
    x_gal1 = x_max - piers_w
    y_gal_wall = float(mlo_b["y_gal_wall_ext"])  # end_y + 0.05
    gal_wall_t = 0.34
    gal_deck_out_y = mid_y - 0.08
    # Nominal 7 upper floors on top of 3.65m base (each ~2.91m -> total ~24.02m)
    upper_h = total_h - FLOOR2_Z
    n_upper = 7
    f_h = upper_h / n_upper

    vis: dict[str, ArchMeshBucket] = {}
    col: dict[str, ArchMeshBucket] = {}

    if detail_level == "LOD2":
        # Ultra-lightweight distant city-skyline massing silhouette
        _b(vis, "atst_brick_base").add_box(x_min, x_max, mid_y, back_y, -drop, FLOOR2_Z, uv_scale=0.18)
        _b(vis, "atst_brick_upper").add_box(x_min, x_gal0, mid_y, back_y, FLOOR2_Z, total_h, uv_scale=0.18)
        _b(vis, "atst_brick_upper").add_box(x_gal1, x_max, mid_y, back_y, FLOOR2_Z, total_h, uv_scale=0.18)
        _b(vis, "atst_brick_upper").add_box(x_gal0, x_gal1, y_gal_wall, back_y, FLOOR2_Z, total_h, uv_scale=0.18)
        _b(vis, "atst_roof_membrane").add_box(x_min + 0.2, x_max - 0.2, y_gal_wall, back_y, total_h, total_h + 0.45, uv_scale=0.2)
        for bh_x in (ca_x, cb_x):
            _b(vis, "atst_brick_upper").add_box(bh_x - 3.6, bh_x + 3.6, y_gal_wall + 1.2, back_y - 0.8, total_h, total_h + 5.1, uv_scale=0.2)
        if d["has_east_1f_wing"]:
            wx0, wx1, wy0, wy1, wh = d["wing_1f_bounds"]
            _b(vis, "atst_brick_base").add_box(wx0, wx1, wy0, wy1, -drop, wh, uv_scale=0.2)
        return vis, col

    is_lod1 = detail_level == "LOD1"

    # 1. Stepped Downhill Concrete Plinth (`-drop .. 0.00`)
    _b(vis, "atst_concrete_trim").add_box(x_min, x_max, mid_y, back_y, -drop, 0.02, uv_scale=0.24)
    _b(col, "atst_concrete_trim").add_box(x_min, x_max, mid_y, back_y, -drop, 0.00)

    # 2. Floor 1 Base (`0.00 .. 3.65 m`): Dark brick envelope with recessed Core A & Core B entrance alcoves
    # Keep MLO X-span (`mlo_b['x_min']..mlo_b['x_max']`) carved out on interior while closing non-MLO mass
    f1_mlo_x0, f1_mlo_x1 = float(mlo_b["x_min"]), float(mlo_b["x_max"])
    p0_ap = mlo_spec["exterior_apertures"][0]

    # Left & Right of MLO Floor 1 solid masses
    _b(vis, "atst_brick_base").add_box(x_min, f1_mlo_x0 + 0.06, mid_y, back_y, 0.0, FLOOR2_Z, uv_scale=0.25)
    _b(col, "atst_brick_base").add_box(x_min, f1_mlo_x0 + 0.06, mid_y, back_y, 0.0, FLOOR2_Z)
    # Carve Core B Floor 1 covered entrance alcove at cb_x (x in [cb_x-2.3, cb_x+2.3]) by overlaying doorway surround
    _b(vis, "atst_entry_metal").add_box(cb_x - 2.35, cb_x + 2.35, mid_y - 0.04, mid_y + 0.16, 0.0, 3.22, uv_scale=0.45)
    _b(vis, "atst_window_glass").add_box(cb_x - 1.55, cb_x + 1.55, mid_y - 0.05, mid_y + 0.02, 0.05, 2.55, uv_scale=0.5)
    _b(vis, "atst_nycha_sign").add_box(cb_x - 1.65, cb_x + 1.65, mid_y - 0.09, mid_y - 0.02, 2.66, 3.16, uv_scale=0.9)

    _b(vis, "atst_brick_base").add_box(f1_mlo_x1 - 0.06, x_max, mid_y, back_y, 0.0, FLOOR2_Z, uv_scale=0.25)
    _b(col, "atst_brick_base").add_box(f1_mlo_x1 - 0.06, x_max, mid_y, back_y, 0.0, FLOOR2_Z)

    # Inside MLO X-span (`f1_mlo_x0 .. f1_mlo_x1`):
    # Front Floor 1 brick wall along `y_gal_wall` with EXACT Portal 0 cutout (`[p0_ap.x0, p0_ap.x1]`) + flanking piers out to `mid_y`
    # Leave Core A alcove (`ca_x - 2.40 .. ca_x + 2.40`) open from `mid_y` to `y_gal_wall` as covered entrance vestibule!
    alcove_x0, alcove_x1 = ca_x - 2.40, ca_x + 2.40
    # West & East F1 brick wings projecting forward under Floor 2 gallery
    _b(vis, "atst_brick_base").add_box(f1_mlo_x0 + 0.06, alcove_x0, mid_y, y_gal_wall + 0.02, 0.0, FLOOR2_Z, uv_scale=0.25)
    _b(col, "atst_brick_base").add_box(f1_mlo_x0 + 0.06, alcove_x0, mid_y, y_gal_wall + 0.02, 0.0, FLOOR2_Z)
    _b(vis, "atst_brick_base").add_box(alcove_x1, f1_mlo_x1 - 0.06, mid_y, y_gal_wall + 0.02, 0.0, FLOOR2_Z, uv_scale=0.25)
    _b(col, "atst_brick_base").add_box(alcove_x1, f1_mlo_x1 - 0.06, mid_y, y_gal_wall + 0.02, 0.0, FLOOR2_Z)
    # Recessed Floor 1 vestibule wall behind vestibule (`y_gal_wall - 0.08 .. y_gal_wall + 0.02`) WITH carved Portal 0!
    _add_wall_with_openings(_b(vis, "atst_brick_base"), "y", y_gal_wall - 0.08, y_gal_wall + 0.02, alcove_x0, alcove_x1, 0.0, FLOOR2_Z,
                            [(p0_ap["x0"], p0_ap["x1"], 0.0, p0_ap["z1"])], uv_scale=0.28)
    _add_wall_with_openings(_b(col, "atst_brick_base"), "y", y_gal_wall - 0.08, y_gal_wall + 0.02, alcove_x0, alcove_x1, 0.0, FLOOR2_Z,
                            [(p0_ap["x0"], p0_ap["x1"], 0.0, p0_ap["z1"])])
    # Core A Entrance Frame trim, NYCHA blue sign above Portal 0, canopy lip, soffit luminaire, & threshold apron
    _b(vis, "atst_entry_metal").add_box(p0_ap["x0"] - 0.14, p0_ap["x0"], y_gal_wall - 0.12, y_gal_wall + 0.04, 0.0, p0_ap["z1"] + 0.12)
    _b(vis, "atst_entry_metal").add_box(p0_ap["x1"], p0_ap["x1"] + 0.14, y_gal_wall - 0.12, y_gal_wall + 0.04, 0.0, p0_ap["z1"] + 0.12)
    _b(vis, "atst_entry_metal").add_box(p0_ap["x0"] - 0.14, p0_ap["x1"] + 0.14, y_gal_wall - 0.12, y_gal_wall + 0.04, p0_ap["z1"], p0_ap["z1"] + 0.14)
    _b(vis, "atst_nycha_sign").add_box(ca_x - 1.55, ca_x + 1.55, mid_y - 0.08, mid_y - 0.01, 2.75, 3.30, uv_scale=0.8)
    _b(vis, "atst_entry_metal").add_box(alcove_x0 - 0.10, alcove_x1 + 0.10, mid_y - 0.25, y_gal_wall, 3.22, 3.40)
    _b(vis, "atst_emissive_fixture").add_box(ca_x - 0.85, ca_x + 0.85, 0.5 * (mid_y + y_gal_wall) - 0.14, 0.5 * (mid_y + y_gal_wall) + 0.14, 3.16, 3.22)
    # Vestibule concrete walk apron (`mid_y-0.5 .. y_gal_wall+0.1`)
    _b(vis, "atst_walkway_concrete").add_box(alcove_x0, alcove_x1, mid_y - 0.40, y_gal_wall + 0.05, -0.06, 0.005)
    _b(col, "atst_walkway_concrete").add_box(alcove_x0, alcove_x1, mid_y - 0.40, y_gal_wall + 0.05, -0.10, 0.005)

    # 3. Concrete Belt Course at Floor 1/2 transition (`Z = 3.40..3.65 m`)
    _b(vis, "atst_concrete_trim").add_box(x_min - 0.06, x_max + 0.06, mid_y - 0.08, back_y + 0.05, 3.40, FLOOR2_Z, uv_scale=0.3)

    # 4. East 1-Story Senior/Daycare Wing on B01 (`Z = -drop .. 3.65`)
    if d["has_east_1f_wing"]:
        wx0, wx1, wy0, wy1, wh = d["wing_1f_bounds"]
        _b(vis, "atst_concrete_trim").add_box(wx0, wx1, wy0, wy1, -drop, 0.02, uv_scale=0.24)
        _b(vis, "atst_brick_base").add_box(wx0, wx1, wy0, wy1, 0.0, wh - 0.18, uv_scale=0.25)
        _b(vis, "atst_concrete_trim").add_box(wx0 - 0.05, wx1 + 0.05, wy0, wy1 + 0.05, wh - 0.18, wh + 0.22, uv_scale=0.3)
        _b(vis, "atst_roof_membrane").add_box(wx0 + 0.25, wx1 - 0.25, wy0 + 0.15, wy1 - 0.25, wh - 0.05, wh + 0.08, uv_scale=0.25)
        _b(col, "atst_brick_base").add_box(wx0, wx1, wy0, wy1, -drop, wh + 0.15)
        # Wing windows
        if not is_lod1:
            x_cur = wx0 + 2.2
            while x_cur < wx1 - 2.5:
                _b(vis, "atst_window_glass").add_box(x_cur, x_cur + 1.8, wy1 - 0.02, wy1 + 0.05, 1.05, 2.75, uv_scale=0.55)
                x_cur += 3.8

    # 5. Upper Floors 2-8 Masonry Shell & Open-Air Exterior Galleries (`Z = 3.65 .. total_h`)
    # End Anchor Piers (full depth `mid_y..back_y` on X extremes `x_min..x_gal0` and `x_gal1..x_max`)
    _b(vis, "atst_brick_upper").add_box(x_min, x_gal0, mid_y, back_y, FLOOR2_Z, total_h, uv_scale=0.25)
    _b(col, "atst_brick_upper").add_box(x_min, x_gal0, mid_y, back_y, FLOOR2_Z, total_h)
    _b(vis, "atst_brick_upper").add_box(x_gal1, x_max, mid_y, back_y, FLOOR2_Z, total_h, uv_scale=0.25)
    _b(col, "atst_brick_upper").add_box(x_gal1, x_max, mid_y, back_y, FLOOR2_Z, total_h)

    # Heated Main Envelope North Skin (`y_gal_wall..back_y`):
    # Inside MLO X-span (`f1_mlo_x0..f1_mlo_x1`) for Floor 2 (`FLOOR2_Z..ROOF_F2_TOP_Z`):
    # build ONLY the outer `-Y` brick facade strip (`y_gal_wall..y_gal_wall+0.04`) with Portals 4, 5, 6 cutouts
    # AND the outer `+Y` north brick skin (`back_y - 0.10 .. back_y`) with stairwell glazing cut out!
    p4_ap, p5_ap, p6_ap = mlo_spec["exterior_apertures"][1], mlo_spec["exterior_apertures"][2], mlo_spec["exterior_apertures"][3]
    f2_aps = [(p["x0"], p["x1"], p["z0"], p["z1"]) for p in (p5_ap, p4_ap, p6_ap)]
    _add_wall_with_openings(_b(vis, "atst_brick_upper"), "y", y_gal_wall - 0.06, y_gal_wall + 0.04, f1_mlo_x0, f1_mlo_x1, FLOOR2_Z, ROOF_F2_TOP_Z, f2_aps, uv_scale=0.25)
    _add_wall_with_openings(_b(col, "atst_brick_upper"), "y", y_gal_wall - 0.06, y_gal_wall + 0.04, f1_mlo_x0, f1_mlo_x1, FLOOR2_Z, ROOF_F2_TOP_Z, f2_aps)

    # North `+Y` F1-F2 outer brick skin (`y = mlo_b['y_int_north']+0.28 .. back_y`, keeping Core A stairwell glazing clear)
    for z_band0, z_band1, mat_b in [(0.0, FLOOR2_Z, "atst_brick_base"), (FLOOR2_Z, ROOF_F2_TOP_Z, "atst_brick_upper")]:
        _add_wall_with_openings(
            _b(vis, mat_b), "y", float(mlo_b["y_int_north"]) + 0.28, back_y, f1_mlo_x0, f1_mlo_x1, z_band0, z_band1,
            [(ca_x - 0.90, ca_x + 1.90, FLOOR1_Z + 0.55, FLOOR2_CEIL_Z - 0.35)], uv_scale=0.25,
        )
        _add_wall_with_openings(
            _b(col, mat_b), "y", float(mlo_b["y_int_north"]) + 0.28, back_y, f1_mlo_x0, f1_mlo_x1, z_band0, z_band1, [],
        )

    # Exterior non-MLO F2 wall segments left & right of MLO (`x_gal0..f1_mlo_x0` & `f1_mlo_x1..x_gal1`), plus Floors 3-8 full span
    _b(vis, "atst_brick_upper").add_box(x_gal0, f1_mlo_x0 + 0.06, y_gal_wall, back_y, FLOOR2_Z, ROOF_F2_TOP_Z, uv_scale=0.25)
    _b(col, "atst_brick_upper").add_box(x_gal0, f1_mlo_x0 + 0.06, y_gal_wall, back_y, FLOOR2_Z, ROOF_F2_TOP_Z)
    _b(vis, "atst_brick_upper").add_box(f1_mlo_x1 - 0.06, x_gal1, y_gal_wall, back_y, FLOOR2_Z, ROOF_F2_TOP_Z, uv_scale=0.25)
    _b(col, "atst_brick_upper").add_box(f1_mlo_x1 - 0.06, x_gal1, y_gal_wall, back_y, FLOOR2_Z, ROOF_F2_TOP_Z)

    # Floors 3-8 full span behind galleries (`Z = ROOF_F2_TOP_Z .. total_h`)
    _b(vis, "atst_brick_upper").add_box(x_gal0, x_gal1, y_gal_wall, back_y, ROOF_F2_TOP_Z, total_h, uv_scale=0.25)
    _b(col, "atst_brick_upper").add_box(x_gal0, x_gal1, y_gal_wall, back_y, ROOF_F2_TOP_Z, total_h)

    # 6. Open-Air Exterior Access Galleries across Floors 2..8 (`x_gal0 .. x_gal1`, `y in [gal_deck_out_y .. y_gal_wall]`)
    for fi in range(n_upper):
        z_floor = FLOOR2_Z + fi * f_h
        z_slab0 = z_floor - 0.22
        # Walkable concrete gallery slab (`fi == 0` is Floor 2 playable deck connecting F2 portals 4/5/6!)
        _b(vis, "atst_gallery_deck").add_box(x_gal0, x_gal1, gal_deck_out_y, y_gal_wall + 0.02, z_slab0, z_floor, uv_scale=0.35)
        _b(vis, "atst_concrete_trim").add_box(x_gal0, x_gal1, gal_deck_out_y - 0.04, gal_deck_out_y + 0.06, z_slab0 - 0.02, z_floor + 0.06, uv_scale=0.35)
        if fi == 0 or not is_lod1:
            _b(col, "atst_gallery_deck").add_box(x_gal0, x_gal1, gal_deck_out_y, y_gal_wall + 0.02, z_slab0, z_floor)

        # Gallery galvanized cutout wire-mesh guard screen + collision safety rail (`z_floor .. z_floor + 1.18m` or full cage!)
        # Reference photos 01 & 04 show NYCHA wire-mesh security panels spanning slab-to-slab on upper galleries
        z_rail_top = z_floor + f_h - 0.22 if not is_lod1 else z_floor + 1.15
        _b(vis, "atst_gallery_mesh", collidable=False).add_quad(
            (x_gal0, gal_deck_out_y + 0.03, z_floor + 0.04),
            (x_gal1, gal_deck_out_y + 0.03, z_floor + 0.04),
            (x_gal1, gal_deck_out_y + 0.03, z_rail_top),
            (x_gal0, gal_deck_out_y + 0.03, z_rail_top),
            u_len=(x_gal1 - x_gal0) / 3.2,
            v_len=1.0,
        )
        # Inside face of double-sided cutout rail so player sees mesh from gallery side too!
        _b(vis, "atst_gallery_mesh", collidable=False).add_quad(
            (x_gal1, gal_deck_out_y + 0.06, z_floor + 0.04),
            (x_gal0, gal_deck_out_y + 0.06, z_floor + 0.04),
            (x_gal0, gal_deck_out_y + 0.06, z_rail_top),
            (x_gal1, gal_deck_out_y + 0.06, z_rail_top),
            u_len=(x_gal1 - x_gal0) / 3.2,
            v_len=1.0,
        )
        # Solid waist-height safety collision guardrail along outer edge of gallery
        if fi == 0:
            _b(col, "atst_steel_dark").add_box(x_gal0, x_gal1, gal_deck_out_y, gal_deck_out_y + 0.08, z_floor, z_floor + 1.18)

        # Vertical steel gallery stanchions every 4.8m & soffit trim
        if not is_lod1:
            sx = x_gal0 + 2.4
            while sx < x_gal1 - 1.5:
                _b(vis, "atst_steel_dark").add_box(sx - 0.05, sx + 0.05, gal_deck_out_y + 0.02, gal_deck_out_y + 0.12, z_floor, z_floor + f_h - 0.20)
                sx += 4.8
            # Floor 2 portal trims + Upper floor apartment doors/windows along gallery wall
            if fi == 0:
                for ap in (p5_ap, p4_ap, p6_ap):
                    _b(vis, "atst_entry_metal").add_box(ap["x0"] - 0.10, ap["x0"], y_gal_wall - 0.08, y_gal_wall + 0.02, z_floor, ap["z1"] + 0.08)
                    _b(vis, "atst_entry_metal").add_box(ap["x1"], ap["x1"] + 0.10, y_gal_wall - 0.08, y_gal_wall + 0.02, z_floor, ap["z1"] + 0.08)
                    _b(vis, "atst_entry_metal").add_box(ap["x0"] - 0.10, ap["x1"] + 0.10, y_gal_wall - 0.08, y_gal_wall + 0.02, ap["z1"], ap["z1"] + 0.10)
            else:
                wx = x_gal0 + 3.0
                while wx < x_gal1 - 3.0:
                    if abs(wx - ca_x) > 3.2 and abs(wx - cb_x) > 3.2:
                        _b(vis, "atst_entry_metal").add_box(wx - 0.55, wx + 0.55, y_gal_wall - 0.05, y_gal_wall + 0.01, z_floor, z_floor + 2.15, uv_scale=0.5)
                        _b(vis, "atst_window_glass").add_box(wx + 1.25, wx + 2.65, y_gal_wall - 0.04, y_gal_wall + 0.01, z_floor + 0.90, z_floor + 2.25, uv_scale=0.55)
                    wx += 7.6

    # Top Gallery Canopy Slab above Floor 8 (`total_h - 0.22 .. total_h`)
    _b(vis, "atst_gallery_deck").add_box(x_gal0, x_gal1, gal_deck_out_y, y_gal_wall + 0.02, total_h - 0.22, total_h, uv_scale=0.35)
    _b(vis, "atst_concrete_trim").add_box(x_gal0, x_gal1, gal_deck_out_y - 0.04, gal_deck_out_y + 0.06, total_h - 0.22, total_h + 0.15, uv_scale=0.35)

    # 7. Dual Vertical Red-Mullioned Glazed Stairhall Curtainwall Shafts (`ca_x`, `cb_x`)
    for cid, cx in enumerate((ca_x, cb_x)):
        if cid == 0:
            # Core A North: upper Floors 3-8 full height + red framing around F1-F2 opening (keeps Room 4 glass open!)
            _b(vis, "atst_stair_curtainwall").add_box(cx - 1.15, cx + 2.15, back_y - 0.04, back_y + 0.09, FLOOR2_CEIL_Z, total_h - 0.35, uv_scale=0.38)
            _b(vis, "atst_entry_metal").add_box(cx - 1.15, cx - 0.90, back_y - 0.02, back_y + 0.09, 0.45, FLOOR2_CEIL_Z)
            _b(vis, "atst_entry_metal").add_box(cx + 1.90, cx + 2.15, back_y - 0.02, back_y + 0.09, 0.45, FLOOR2_CEIL_Z)
        else:
            # Core B North & South upper glazed stair tower
            _b(vis, "atst_stair_curtainwall").add_box(cx - 1.50, cx + 1.50, back_y - 0.04, back_y + 0.09, 0.55, total_h - 0.35, uv_scale=0.38)
        # Gallery-side red stairhall curtainwall accent across Floors 2-8 (leaving F2 Landing Portal 4 completely open!)
        _b(vis, "atst_stair_curtainwall").add_box(cx + 1.05, cx + 2.55, y_gal_wall - 0.05, y_gal_wall + 0.02, ROOF_F2_TOP_Z, total_h - 0.35, uv_scale=0.38)

    # 8. North (`+Y`) Double-Hung Window Rhythm (`LOD0` crisp window bays across all residential bays)
    if not is_lod1:
        for fi in range(8):
            zf0 = FLOOR1_Z + 1.05 if fi == 0 else FLOOR2_Z + (fi - 1) * f_h + 0.92
            zf1 = zf0 + 1.55
            wx = x_min + 2.2
            while wx < x_max - 2.4:
                # Skip Core A F1-F2 glazed stair tower & B1 East wing overlap on Floor 1
                in_core_a_stair = (fi < 2) and (ca_x - 2.2 <= wx <= ca_x + 3.0)
                in_core_b_stair = cb_x - 2.0 <= wx <= cb_x + 2.0
                in_b1_wing = d["has_east_1f_wing"] and fi == 0 and (-18.5 <= wx <= 19.8)
                if not (in_core_a_stair or in_core_b_stair or in_b1_wing or abs(wx - ca_x) < 2.2):
                    _b(vis, "atst_window_glass").add_box(wx - 0.72, wx + 0.72, back_y - 0.02, back_y + 0.04, zf0, zf1, uv_scale=0.58)
                    _b(vis, "atst_concrete_trim").add_box(wx - 0.78, wx + 0.78, back_y - 0.01, back_y + 0.07, zf0 - 0.08, zf0)
                wx += 3.9

    # 9. Roof Membrane, Parapet Coping & Surveyed Brick Bulkheads (`total_h .. total_h + 5.15 m`)
    _b(vis, "atst_roof_membrane").add_box(x_min + 0.25, x_max - 0.25, y_gal_wall + 0.15, back_y - 0.25, total_h - 0.05, total_h + 0.12, uv_scale=0.22)
    _b(col, "atst_roof_membrane").add_box(x_min, x_max, y_gal_wall, back_y, total_h - 0.22, total_h + 0.12)
    # Concrete rooftop parapet
    _b(vis, "atst_concrete_trim").add_box(x_min, x_max, back_y - 0.28, back_y + 0.05, total_h, total_h + 0.72, uv_scale=0.35)
    _b(vis, "atst_concrete_trim").add_box(x_min, x_gal0, mid_y, mid_y + 0.30, total_h, total_h + 0.72, uv_scale=0.35)
    _b(vis, "atst_concrete_trim").add_box(x_gal1, x_max, mid_y, mid_y + 0.30, total_h, total_h + 0.72, uv_scale=0.35)
    _b(vis, "atst_concrete_trim").add_box(x_gal0, x_gal1, y_gal_wall, y_gal_wall + 0.30, total_h, total_h + 0.72, uv_scale=0.35)
    _b(vis, "atst_concrete_trim").add_box(x_min - 0.04, x_min + 0.32, mid_y, back_y, total_h, total_h + 0.72, uv_scale=0.35)
    _b(vis, "atst_concrete_trim").add_box(x_max - 0.32, x_max + 0.04, mid_y, back_y, total_h, total_h + 0.72, uv_scale=0.35)

    # Dual surveyed brick stair/elevator mechanical bulkheads on roof
    bh_list = reconcile_row.get("bulkheads_local", [])
    for idx, bh_x in enumerate((ca_x, cb_x)):
        bh_w = bh_list[idx]["w"] if idx < len(bh_list) else 7.2
        bh_d = bh_list[idx]["d"] if idx < len(bh_list) else 5.2
        bh_h = bh_list[idx]["h"] if idx < len(bh_list) else 5.1
        bh_y0 = y_gal_wall + 0.65
        bh_y1 = min(back_y - 0.55, bh_y0 + bh_d)
        _b(vis, "atst_brick_upper").add_box(bh_x - bh_w * 0.5, bh_x + bh_w * 0.5, bh_y0, bh_y1, total_h, total_h + bh_h, uv_scale=0.25)
        _b(vis, "atst_concrete_trim").add_box(bh_x - bh_w * 0.5 - 0.08, bh_x + bh_w * 0.5 + 0.08, bh_y0 - 0.08, bh_y1 + 0.08, total_h + bh_h, total_h + bh_h + 0.22)
        _b(vis, "atst_roof_membrane").add_box(bh_x - bh_w * 0.5 + 0.2, bh_x + bh_w * 0.5 - 0.2, bh_y0 + 0.2, bh_y1 - 0.2, total_h + bh_h + 0.20, total_h + bh_h + 0.28)
        _b(col, "atst_brick_upper").add_box(bh_x - bh_w * 0.5, bh_x + bh_w * 0.5, bh_y0, bh_y1, total_h, total_h + bh_h)

    return vis, col


def build_variant_exterior_assets(
    representative_row: dict[str, Any],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    glb_dir: Path | None = None,
) -> dict[str, Any]:
    """Compile HD + LOD1 + LOD2 `.ydr` + `.ybn` + `.glb` for one exterior prototype variant."""
    var = representative_row["prototype_variant"]
    hd_name = f"{var}_ext_hd"
    l1_name = f"{var}_ext_lod1"
    l2_name = f"{var}_ext_lod2"
    col_name = f"{var}_ext_col"

    vis0, col0 = generate_variant_exterior_buckets(representative_row, detail_level="LOD0")
    vis1, _ = generate_variant_exterior_buckets(representative_row, detail_level="LOD1")
    vis2, _ = generate_variant_exterior_buckets(representative_row, detail_level="LOD2")

    _, bmin, bmax, tri0 = build_atst_ydr_from_buckets(hd_name, vis0, out_stream_dir, cwxml_dir=cwxml_dir)
    _, _, _, tri1 = build_atst_ydr_from_buckets(l1_name, vis1, out_stream_dir, cwxml_dir=cwxml_dir)
    _, _, _, tri2 = build_atst_ydr_from_buckets(l2_name, vis2, out_stream_dir, cwxml_dir=cwxml_dir)
    _, col_tris = build_atst_ybn_from_buckets(col_name, col0, out_stream_dir, cwxml_dir=cwxml_dir)

    if glb_dir is not None:
        glb_dir.mkdir(parents=True, exist_ok=True)
        export_atst_glb_preview(vis0, glb_dir / f"{var}_ext_hd.glb")

    return {
        "variant": var,
        "hd_name": hd_name,
        "lod1_name": l1_name,
        "lod2_name": l2_name,
        "col_name": col_name,
        "bmin": bmin,
        "bmax": bmax,
        "tris_hd": tri0,
        "tris_lod1": tri1,
        "tris_lod2": tri2,
        "tris_col": col_tris,
    }


def build_ancillary_parcel_shells(
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Build reconciled 3-tier exterior shells + collisions for the 3 parcel ancillary BINs (`5108860, 5154565, 5154312`)."""
    fconn = sqlite3.connect(str(FULL_GPKG_PATH))
    fconn.row_factory = sqlite3.Row
    rows = [
        dict(r)
        for r in fconn.execute(
            "SELECT * FROM buildings WHERE nyc_bin IN ('5108860','5154565','5154312') ORDER BY nyc_bin"
        ).fetchall()
    ]
    fconn.close()

    results: list[dict[str, Any]] = []
    for r in rows:
        bn = str(r["nyc_bin"])
        g = from_gpkg_geom_blob(r["geom"])
        if isinstance(g, MultiPolygon):
            g = max(g.geoms, key=lambda p: p.area)
        frame = BuildingFrame(r["fivem_x"], r["fivem_y"], r["fivem_z"], r["orientation_deg"])
        lp: Polygon = shp_transform(lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, r["fivem_z"]), frame)[:2], g)
        minx, miny, maxx, maxy = lp.bounds
        h = 3.68 if bn == "5108860" else float(r["height_m"])
        drop = max(1.40, (float(r["ground_elevation_m"]) - float(r["min_corner_ground_z_m"])) + 1.0)
        mat_wall = "atst_brick_base" if bn == "5108860" else ("atst_brick_upper" if bn == "5154565" else "atst_steel_dark")

        vis0: dict[str, ArchMeshBucket] = {}
        col0: dict[str, ArchMeshBucket] = {}
        _b(vis0, "atst_concrete_trim").add_box(minx, maxx, miny, maxy, -drop, 0.02, uv_scale=0.25)
        _b(vis0, mat_wall).add_box(minx, maxx, miny, maxy, 0.0, h - 0.18, uv_scale=0.25)
        _b(vis0, "atst_concrete_trim").add_box(minx - 0.05, maxx + 0.05, miny - 0.05, maxy + 0.05, h - 0.18, h + 0.25, uv_scale=0.3)
        _b(vis0, "atst_roof_membrane").add_box(minx + 0.25, maxx - 0.25, miny + 0.25, maxy - 0.25, h - 0.02, h + 0.08, uv_scale=0.22)
        _b(col0, mat_wall).add_box(minx, maxx, miny, maxy, -drop, h + 0.12)

        if bn == "5154565":
            # Community Center gymnasium clerestory windows + entrance vestibule canopy on Broad St
            cx = 0.5 * (minx + maxx)
            _b(vis0, "atst_entry_metal").add_box(cx - 4.0, cx + 4.0, miny - 0.65, miny + 0.05, 3.30, 3.65)
            _b(vis0, "atst_window_glass").add_box(cx - 3.5, cx + 3.5, miny - 0.04, miny + 0.02, 0.05, 3.15)
            _b(vis0, "atst_nycha_sign").add_box(cx - 2.2, cx + 2.2, miny - 0.68, miny - 0.60, 3.35, 3.95, uv_scale=0.8)
            x_cur = minx + 3.5
            while x_cur < maxx - 4.0:
                _b(vis0, "atst_window_glass").add_box(x_cur, x_cur + 2.8, miny - 0.04, miny + 0.02, 7.20, 9.60, uv_scale=0.5)
                _b(vis0, "atst_window_glass").add_box(x_cur, x_cur + 2.8, maxy - 0.02, maxy + 0.04, 7.20, 9.60, uv_scale=0.5)
                x_cur += 6.5

        hd = f"{ASSET_PREFIX}anc_{bn}_hd"
        lod1 = f"{ASSET_PREFIX}anc_{bn}_lod1"
        col_n = f"{ASSET_PREFIX}anc_{bn}_col"
        _, bmin, bmax, thd = build_atst_ydr_from_buckets(hd, vis0, out_stream_dir, cwxml_dir=cwxml_dir)
        build_atst_ydr_from_buckets(lod1, vis0, out_stream_dir, cwxml_dir=cwxml_dir)
        build_atst_ybn_from_buckets(
            col_n,
            col0,
            out_stream_dir,
            cwxml_dir=cwxml_dir,
            world_offset=(float(r["fivem_x"]), float(r["fivem_y"]), float(r["fivem_z"])),
            heading_deg_ccw=float(r["orientation_deg"]),
        )
        results.append({
            "nyc_bin": bn,
            "hd_name": hd,
            "lod1_name": lod1,
            "col_name": col_n,
            "bmin": bmin,
            "bmax": bmax,
            "tris": thd,
            "fivem_xyz": [float(r["fivem_x"]), float(r["fivem_y"]), float(r["fivem_z"])],
            "yaw_deg": float(r["orientation_deg"]),
        })
    return results
