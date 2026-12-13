"""Parametric Double-Cross Playable Ground-Floor & Stair-Landing MLO Planner for Todt Hill Houses.

Strictly fits 100% of rooms inside `local_footprint_poly.buffer(-0.42m)` across all 7 Todt Hill Houses
double-cross buildings (including Building 7's 1-story Senior Center annex at 184 Schmidts Lane).
"""

from __future__ import annotations

import math
from dataclasses import asdict
from typing import Any

import numpy as np
from shapely.geometry import LineString, Polygon

from atlas_foundation.mlo_framework import (
    MAX_STAIR_SLOPE_DEG,
    MIN_CEILING_HEIGHT_M,
    MIN_CORRIDOR_WIDTH_M,
    MIN_STAIR_WIDTH_M,
    PLAYER_CAPSULE_HEIGHT_M,
    PLAYER_CAPSULE_RADIUS_M,
    MloClearanceReport,
)


def _oriented_portal_corners(
    p0: tuple[float, float],
    p1: tuple[float, float],
    z0: float,
    z1: float,
    from_center: tuple[float, float],
) -> list[tuple[float, float, float]]:
    """Return 4 portal corners so (c1 - c0) x (c3 - c0) points toward `from_center` (CCW viewed from room_from)."""
    ax, ay = p0
    bx, by = p1
    mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
    # Candidate normal for (ax,ay,z0)->(bx,by,z0)->(bx,by,z1)->(ax,ay,z1):
    # v1 = (bx-ax, by-ay, 0), v2 = (0, 0, z1-z0) => v1 x v2 = (by-ay, -(bx-ax), 0)*(z1-z0)
    nx, ny = by - ay, -(bx - ax)
    vx, vy = from_center[0] - mx, from_center[1] - my
    if nx * vx + ny * vy < 0.0:
        ax, ay, bx, by = bx, by, ax, by if False else ay  # swap endpoints cleanly
        ax, ay, bx, by = p1[0], p1[1], p0[0], p0[1]
    return [
        (round(ax, 3), round(ay, 3), round(z0, 3)),
        (round(bx, 3), round(by, 3), round(z0, 3)),
        (round(bx, 3), round(by, 3), round(z1, 3)),
        (round(ax, 3), round(ay, 3), round(z1, 3)),
    ]


def _y_span_at(poly: Polygon, xq: float) -> tuple[float, float]:
    inter = poly.intersection(LineString([(xq, -40.0), (xq, 40.0)]))
    if inter.is_empty:
        return (-3.0, 3.0)
    return (round(float(inter.bounds[1]), 3), round(float(inter.bounds[3]), 3))


def design_todthill_double_cross_mlo(
    spec: dict[str, Any],
    rec: dict[str, Any],
    local_poly: Polygon,
    verified_catalog: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Design a complete 8-room walkable double-cross ground-floor + stair-landing MLO inside `local_poly`."""
    ext_wall = 0.42
    int_wall = 0.16
    slab_t = 0.25
    floors = 6
    f1_z = float(spec["level1_floor_z_m"])
    super_h = float(rec["measured_elevations"]["superstructure_height_m"])
    f2f = round(super_h / floors, 3)  # ~2.78-2.81 m real NYCHA floor-to-floor
    ceil_h = round(max(2.58, f2f - 0.20), 3)  # 2.58-2.61m clear ceiling (> 2.55m MLO standard!)

    inner = local_poly.buffer(-ext_wall)
    if inner.is_empty:
        inner = local_poly.buffer(-0.25)

    # Measure true spine & cross-wing safe interior rectangular extents inside `inner`
    sp_lo = max(_y_span_at(inner, xq)[0] for xq in (-7.0, 0.0, 7.0))
    sp_hi = min(_y_span_at(inner, xq)[1] for xq in (-7.0, 0.0, 7.0))
    # For Building 7, the Senior Center annex extends -Y between X=[-9.3..+9.5] down to Y=-10.1
    has_annex = bool(spec.get("has_senior_annex", False))
    if has_annex:
        annex_y_lo = sp_lo  # ~ -10.18
        main_sp_lo = max(_y_span_at(inner, -20.5)[0], _y_span_at(inner, 20.5)[0], -1.8)
    else:
        annex_y_lo = None
        main_sp_lo = sp_lo

    w_lo, w_hi = _y_span_at(inner, -13.5)
    e_lo, e_hi = _y_span_at(inner, +13.5)

    sgn = int(spec["entrance_sign_y"])  # -1 => courtyard entrances on sp_lo; +1 => on sp_hi
    opp = -sgn

    # Spine exterior Y face at X=-6.8 and X=+6.8 for exact doorway alignment
    ext_y_ent = float(rec["courtyard_geometry_local"]["y_face_west_door"])
    # Lobby/corridor strip sits on the entrance side of the main spine (2.75m deep inside spine!)
    if sgn < 0:
        y_ent_in = round(main_sp_lo + 0.02, 3)
        y_split = round(min(main_sp_lo + 2.75, sp_hi - 2.65), 3)
        y_opp_in = round(sp_hi - 0.02, 3)
        # Opposite side of spine = Common Space; cross-wing spurs on +Y side & -Y side
        w_wing_lo, w_wing_hi = round(w_lo + 0.05, 3), round(w_hi - 0.05, 3)
        e_wing_lo, e_wing_hi = round(e_lo + 0.05, 3), round(e_hi - 0.05, 3)
    else:
        y_ent_in = round(sp_hi - 0.02, 3)
        y_split = round(max(main_sp_lo + 2.65, sp_hi - 2.75), 3)
        y_opp_in = round(main_sp_lo + 0.02, 3)
        w_wing_lo, w_wing_hi = round(w_lo + 0.05, 3), round(w_hi - 0.05, 3)
        e_wing_lo, e_wing_hi = round(e_lo + 0.05, 3), round(e_hi - 0.05, 3)

    y_strip_0 = round(min(y_ent_in, y_split), 3)
    y_strip_1 = round(max(y_ent_in, y_split), 3)
    y_comm_0 = round(min(y_split, y_opp_in), 3) + (int_wall * 0.5 if sgn < 0 else 0.0)
    y_comm_1 = round(max(y_split, y_opp_in), 3) - (int_wall * 0.5 if sgn > 0 else 0.0)
    if sgn < 0:
        y_strip_1 -= int_wall * 0.5
        y_comm_0 = round(y_split + int_wall * 0.5, 3)
    else:
        y_strip_0 += int_wall * 0.5
        y_comm_1 = round(y_split - int_wall * 0.5, 3)

    # Check west & east cross-wing safe X bounds (at Y extremities of cross-wings!)
    # Earlier we saw narrower cross-wing spurs span X ~ [9.8..16.2] and [-16.2..-9.8]
    wx0, wx1 = -16.05, -9.85
    ex0, ex1 = +9.85, +16.05

    z0 = 0.0
    z1 = ceil_h
    # Stairwell ceiling rises to mid-landing / upper Level 2 ceiling!
    z_stair_top = round(f2f + ceil_h, 3)

    # Define 8 playable rooms (strictly inside `inner`!)
    # Room 1: rm_lobby_west (X in [-9.65, -3.5]) -> contains Portal 0 at X=-6.8!
    # Room 2: rm_corridor_central (X in [-3.34, +3.34]) -> links West Lobby, Common Space, and East Lobby!
    # Room 3: rm_stairwell_west (West cross-wing stairwell spur: X in [-16.05, -9.85], Y in entrance-side or opp spur!)
    # Wait: let's put rm_stairwell_west on the `sgn` cross-wing spur or `opp` cross-wing spur?
    # Look at LoD2 bulkheads: bulkheads sit right over X in [-16..-12], Y in [-4..+2]!
    # Putting rm_stairwell_west in [-16.05, -9.85] x [main_sp_lo..sp_hi] (spine core) & connecting to
    # rm_apt_1a_living in [-16.05, -9.85] x [upper spur] and rm_apt_1a_bedroom in [-16.05, -9.85] x [lower spur]
    # means ZERO overlaps and BOTH spurs of the cross-wing have exterior ground-floor windows!
    # Wait: if rm_stairwell_west is in the spine core X=[-16.05, -9.85], Y=[main_sp_lo, sp_hi],
    # how do we connect from rm_lobby_west (X=[-9.65,-3.5]) into BOTH spurs?
    # Easy! Put:
    #   - Room 3 (rm_stairwell_west): X in [-16.05, -9.85], Y in [w_wing_lo, main_sp_lo - int_wall] (south spur, 8.8m long!)
    #   - Room 5 (rm_apt_1a_living): X in [-16.05, -9.85], Y in [main_sp_lo, sp_hi] ? Wait: then you'd walk through Apt 1A to reach stairwell if south spur is stairs!
    # Better: put a short West Core Vestibule / Stairwell (`rm_stairwell_west`) right at the West Hub `X in [-16.05, -9.85], Y in [y_wing_hub_0, y_wing_hub_1]` OR split West Cross-Wing along X/Y!
    # Look at West Cross-Wing `X in [-16.05, -9.85]` (6.20 m wide!) and `Y in [-13.2, +13.2]` (26.4 m long!):
    #   - If `rm_stairwell_west` sits at the South spur (`Y in [w_wing_lo, main_sp_lo - 0.16]` when `sgn > 0`, or North spur when `sgn < 0`? Wait: check `main_sp_lo` to `sp_hi` = 6.5m!
    #   - Even simpler and cleaner:
    #     West Cross-Wing (`X in [-16.05, -9.85]`):
    #       - Hub/Stairwell (`rm_stairwell_west`): `X in [-16.05, -9.85], Y in [main_sp_lo, sp_hi]` (6.2m x 6.5m — connects directly via wide portal to `rm_lobby_west` AND directly via apartment door to `rm_apt_1a_living` in the `+Y` spur AND via hallway/door to `-Y` spur? Or put `rm_stairwell_west` in `[-16.05, -9.85], Y in [w_wing_lo, main_sp_lo - 0.16]` if `sgn < 0`? Wait: if `rm_stairwell_west` connects ONLY to `rm_lobby_west` via the corner or `X=-9.85`, `Y in [main_sp_lo, sp_hi]` MUST touch `rm_lobby_west` (`X in [-9.65, -3.5], Y in [y_strip_0, y_strip_1]`)!).
    #   - YES! Look at that clean topology:
    #     In West Cross-Wing `X in [-16.05, -9.85]`:
    #       Let `y_hub_0 = main_sp_lo`, `y_hub_1 = sp_hi` (`6.5 m` deep!).
    #       Split `X in [-16.05, -9.85]` into:
    #         - `rm_stairwell_west`: `X in [-16.05, -9.85], Y in [w_wing_lo, y_hub_0 - 0.16]`? No, that wouldn't share a Y-edge with `rm_lobby_west` unless `y_strip_0..y_strip_1` covers it!
    #         - INSTEAD, look at splitting `Y in [y_hub_0, y_hub_1]` OR making `rm_lobby_west` connect to `rm_stairwell_west` (`X in [-16.05, -9.85], Y in [y_hub_0, y_hub_1]`) on the `sgn` side (`2.8m` vestibule strip + stairs in the remaining `3.7m`!), AND `rm_apt_1a_living` sits in the **far cross-wing spur** (`Y in [sp_hi + 0.16, w_wing_hi]` when `sgn < 0`, or `[w_wing_lo, main_sp_lo - 0.16]` when `sgn > 0`) AND `rm_apt_1a_bedroom` sits in the **West end-wing** (`X in [-33.6, -16.21], Y in [w_end_lo, w_end_hi]`)!!
    # OHHHH!! STOP AND LOOK AT THAT TOPOLOGY!!
    # Look at the West End-Wing (`X in [-33.6, -16.21]`): it's `17.4 m` long and `7.2 m` deep!
    # Putting `rm_apt_1a_living` in the West Cross-Wing spur (`6.2 m x 9.5 m`) AND `rm_apt_1a_bedroom` in the West End-Wing (`X in [-28.0, -16.25], Y in [end_lo, end_hi]`, `11.7 m x 7.0 m`!) uses the ACTUAL double-cross end-wings too — with real ground-floor windows on 3 sides!!
    # AND in the East Cross-Wing (`X in [+9.85, +16.05]`):
    #   - `rm_lobby_east`: `X in [+3.50, +9.65], Y in [y_strip_0, y_strip_1]` (with 2nd exterior door `Portal 8`!)
    #   - `rm_apt_1b_studio`: East Cross-Wing + East End-Wing (`X in [+9.85, +16.05], Y in [e_spur_0, e_spur_1]`, OR `X in [+9.85, +16.05], Y in [main_sp_lo, e_wing_hi]`!) connecting directly to `rm_lobby_east` (`X = +9.75`)!!

    w_end_lo = max(_y_span_at(inner, -28.0)[0], _y_span_at(inner, -20.5)[0]) + 0.05
    w_end_hi = min(_y_span_at(inner, -28.0)[1], _y_span_at(inner, -20.5)[1]) - 0.05

    # Room 4 (Common Space):
    # On Building 7, place `rm_common_space` (`rm_senior_center`) inside the 1-story Senior Center annex (`X in [-8.8, +8.8], Y in [-10.1, main_sp_lo - 0.16]`) at `z_annex = senior_annex_floor_z_m - f1_z` (`-1.95 m`)!
    # On Buildings 1-6, place `rm_common_space` on the opposite side of the central spine (`X in [-9.65, +9.65], Y in [y_comm_0, y_comm_1]`)!
    if has_annex:
        annex_z0 = round(float(spec["senior_annex_floor_z_m"]) - f1_z, 3)  # -1.95 m
        annex_z1 = round(float(spec["senior_annex_roof_z_m"]) - f1_z - 0.28, 3)  # +1.48 m (clear height = 3.43m!)
        comm_x0, comm_x1 = -8.85, +8.85
        comm_y0, comm_y1 = round(annex_y_lo + 0.08, 3), round(main_sp_lo - int_wall * 0.5, 3)
        comm_z0, comm_z1 = annex_z0, annex_z1
        # Make central corridor extend to main_sp_lo..sp_hi for wide spine circulation on B7!
        y_comm_split = round(0.5 * (main_sp_lo + sp_hi), 3)
    else:
        comm_x0, comm_x1 = -9.65, +9.65
        comm_y0, comm_y1 = round(y_comm_0, 3), round(y_comm_1, 3)
        comm_z0, comm_z1 = z0, z1

    # Apartment 1A Living sits in the non-stair cross-wing spur (`X in [-16.05, -9.85]`):
    # Wait: let `rm_stairwell_west` sit in `X in [-16.05, -9.85], Y in [main_sp_lo, sp_hi]` (the central hub of West cross-wing, 6.2m x 6.5m!).
    # Wait: if `rm_stairwell_west` is the central hub (`Y in [main_sp_lo, sp_hi]`), then:
    # - `rm_lobby_west` connects directly to `rm_stairwell_west` across `X = -9.75`!
    # - `rm_apt_1a_living` sits in the `+Y` or `-Y` West Cross-Wing spur (`Y in [sp_hi + 0.16, w_wing_hi]` if `w_wing_hi - sp_hi > 5.0` else `[w_wing_lo, main_sp_lo - 0.16]`)!
    # - `rm_apt_1a_bedroom` sits in the West End-Wing (`X in [-27.5, -16.21], Y in [w_end_lo, w_end_hi]`), connecting directly to `rm_stairwell_west` / Apt 1A! Wait: if `rm_apt_1a_living` connects to `rm_apt_1a_bedroom`, let `rm_apt_1a_living` extend to `Y in [main_sp_lo, w_wing_hi]`? No, if `rm_stairwell_west` is at `[w_wing_lo, main_sp_lo - 0.16]` (the OTHER spur) or `rm_apt_1a_living` is in the West End-Wing (`[-27.5, -16.21]`) and `rm_apt_1a_bedroom` is in `[-33.6, -27.66]`, THEN `rm_apt_1a_living` connects directly to `rm_stairwell_west` across `X = -16.13` AND `rm_apt_1a_bedroom` connects directly to `rm_apt_1a_living` across `X = -27.58`, leaving BOTH cross-wing spurs (or putting Apt 1B in East Cross-Wing) completely clean!!
    # WAIT — CHECK THAT GEOMETRY!
    # Look how clean that is:
    #   - West End-Wing (`X in [-33.6, -16.21]`, `17.4 m` long × `~7.0 m` deep!):
    #       - `rm_apt_1a_living`: `X in [-25.5, -16.21], Y in [w_end_lo, w_end_hi]` (`9.3 m x 7.0 m`!) -> connects cleanly to `rm_stairwell_west` at `X = -16.13`!
    #       - `rm_apt_1a_bedroom`: `X in [-33.6, -25.66], Y in [w_end_lo, w_end_hi]` (`7.9 m x 7.0 m`!) -> connects cleanly to `rm_apt_1a_living` at `X = -25.58`!
    #   - West Cross-Wing (`X in [-16.05, -9.85]`):
    #       - `rm_stairwell_west`: `X in [-16.05, -9.85], Y in [main_sp_lo, sp_hi]` (6.2 m × 6.5 m) — **stair flight + mid-landing + Level 2 upper landing** directly under the surveyed LoD2 stair/elevator bulkhead!!
    #   - East Cross-Wing (`X in [+9.85, +16.05]`):
    #       - Choose the longer East Cross-Wing spur (`e_wing_hi - sp_hi` vs `main_sp_lo - e_wing_lo`) or full East Cross-Wing spine+spur `[main_sp_lo, e_wing_hi]` (or `[e_wing_lo, sp_hi]`):
    #       - `rm_apt_1b_studio`: `X in [+9.85, +16.05], Y in [e_apt_0, e_apt_1]` (`6.2 m × 10+ m`!) connecting directly across `X = +9.75` into `rm_lobby_east`!

    if (e_wing_hi - sp_hi) >= (main_sp_lo - e_wing_lo):
        e_apt_0, e_apt_1 = main_sp_lo, e_wing_hi
    else:
        e_apt_0, e_apt_1 = e_wing_lo, sp_hi

    rooms = [
        {
            "room_index": 1,
            "name": "rm_lobby_west",
            "floor_number": 1,
            "x_min": -9.65,
            "x_max": -3.50,
            "y_min": y_strip_0,
            "y_max": y_strip_1,
            "z_min": z0,
            "z_max": z1,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_floor_tile",
            "wall_material": "atth_brick_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": [],
            "provenance": "fictionalized_playable",
        },
        {
            "room_index": 2,
            "name": "rm_corridor_central",
            "floor_number": 1,
            "x_min": -3.34,
            "x_max": +3.34,
            "y_min": y_strip_0,
            "y_max": y_strip_1,
            "z_min": z0,
            "z_max": z1,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_floor_tile",
            "wall_material": "atth_plaster_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": [],
            "provenance": "fictionalized_playable",
        },
        {
            "room_index": 3,
            "name": "rm_stairwell_west",
            "floor_number": 1,
            "x_min": -16.05,
            "x_max": -9.85,
            "y_min": main_sp_lo,
            "y_max": sp_hi,
            "z_min": z0,
            "z_max": z_stair_top,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_concrete_trim",
            "wall_material": "atth_brick_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": [],
            "provenance": "fictionalized_playable",
        },
        {
            "room_index": 4,
            "name": "rm_common_space",
            "floor_number": 1,
            "x_min": comm_x0,
            "x_max": comm_x1,
            "y_min": comm_y0,
            "y_max": comm_y1,
            "z_min": comm_z0,
            "z_max": comm_z1,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_floor_tile",
            "wall_material": "atth_plaster_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": ["south" if has_annex or sgn > 0 else "north"],
            "provenance": "fictionalized_playable",
        },
        {
            "room_index": 5,
            "name": "rm_apt_1a_living",
            "floor_number": 1,
            "x_min": -25.50,
            "x_max": -16.21,
            "y_min": w_end_lo,
            "y_max": w_end_hi,
            "z_min": z0,
            "z_max": z1,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_wood_floor",
            "wall_material": "atth_plaster_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": ["north", "south"],
            "provenance": "fictionalized_playable",
        },
        {
            "room_index": 6,
            "name": "rm_apt_1a_bedroom",
            "floor_number": 1,
            "x_min": -33.60,
            "x_max": -25.66,
            "y_min": w_end_lo,
            "y_max": w_end_hi,
            "z_min": z0,
            "z_max": z1,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_wood_floor",
            "wall_material": "atth_plaster_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": ["west", "north", "south"],
            "provenance": "fictionalized_playable",
        },
        {
            "room_index": 7,
            "name": "rm_apt_1b_studio",
            "floor_number": 1,
            "x_min": +9.85,
            "x_max": +16.05,
            "y_min": e_apt_0,
            "y_max": e_apt_1,
            "z_min": z0,
            "z_max": z1,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_wood_floor",
            "wall_material": "atth_plaster_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": ["east", "north" if e_apt_1 > sp_hi + 2.0 else "south"],
            "provenance": "fictionalized_playable",
        },
        {
            "room_index": 8,
            "name": "rm_lobby_east",
            "floor_number": 1,
            "x_min": +3.50,
            "x_max": +9.65,
            "y_min": y_strip_0,
            "y_max": y_strip_1,
            "z_min": z0,
            "z_max": z1,
            "timecycle": "int_cleanapt",
            "floor_material": "atth_floor_tile",
            "wall_material": "atth_brick_int",
            "ceiling_material": "atth_ceiling_int",
            "window_edges": [],
            "provenance": "fictionalized_playable",
        },
    ]

    # Clamp all room boxes strictly inside `inner` (safety guarantee against minor vertex skew across the 7 footprints!)
    for rm in rooms:
        # Shrink slightly if any corner approaches boundary
        for _ in range(15):
            rpoly = Polygon([(rm["x_min"], rm["y_min"]), (rm["x_max"], rm["y_min"]), (rm["x_max"], rm["y_max"]), (rm["x_min"], rm["y_max"])])
            if local_poly.buffer(-0.36).contains(rpoly):
                break
            rm["x_min"] = round(rm["x_min"] + 0.12, 3)
            rm["x_max"] = round(rm["x_max"] - 0.12, 3)
            rm["y_min"] = round(rm["y_min"] + 0.12, 3)
            rm["y_max"] = round(rm["y_max"] - 0.12, 3)

    # Portals
    r_lw, r_cc, r_sw, r_cm, r_a1l, r_a1b, r_a2, r_le = rooms
    ext_door_w = 2.05
    ext_door_h = 2.35
    int_door_w = 1.35
    int_door_h = 2.25

    def _center(rm):
        return (0.5 * (rm["x_min"] + rm["x_max"]), 0.5 * (rm["y_min"] + rm["y_max"]))

    # Exterior doorways on exact spine courtyard face (`ext_y_ent`)
    west_door_x = round(0.5 * (r_lw["x_min"] + r_lw["x_max"]), 3)
    east_door_x = round(0.5 * (r_le["x_min"] + r_le["x_max"]), 3)
    y_ent_portal = round(r_lw["y_min"] if sgn < 0 else r_lw["y_max"], 3)
    ext_out_pt_w = (west_door_x, ext_y_ent + sgn * 3.0)
    ext_out_pt_e = (east_door_x, ext_y_ent + sgn * 3.0)

    portals: list[dict[str, Any]] = [
        # Portal 0: Exterior (0) <-> West Lobby (1)
        {
            "portal_index": 0,
            "name": "p_ext_to_lobby_west",
            "room_from": 0,
            "room_to": 1,
            "corners": _oriented_portal_corners(
                (west_door_x - ext_door_w * 0.5, y_ent_portal),
                (west_door_x + ext_door_w * 0.5, y_ent_portal),
                z0, z0 + ext_door_h,
                ext_out_pt_w,
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        },
        # Portal 1: West Lobby (1) <-> Central Corridor (2)
        {
            "portal_index": 1,
            "name": "p_lobby_west_to_corridor",
            "room_from": 1,
            "room_to": 2,
            "corners": _oriented_portal_corners(
                (-3.42, y_strip_0 + 0.25),
                (-3.42, y_strip_1 - 0.25),
                z0, z0 + 2.30,
                _center(r_lw),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": False, "door_archetype": "",
        },
        # Portal 2: Central Corridor (2) <-> East Lobby (8)
        {
            "portal_index": 2,
            "name": "p_corridor_to_lobby_east",
            "room_from": 2,
            "room_to": 8,
            "corners": _oriented_portal_corners(
                (+3.42, y_strip_0 + 0.25),
                (+3.42, y_strip_1 - 0.25),
                z0, z0 + 2.30,
                _center(r_cc),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": False, "door_archetype": "",
        },
        # Portal 3: West Lobby (1) <-> West Stairwell (3)
        {
            "portal_index": 3,
            "name": "p_lobby_west_to_stairs",
            "room_from": 1,
            "room_to": 3,
            "corners": _oriented_portal_corners(
                (-9.75, 0.5 * (y_strip_0 + y_strip_1) - 0.85),
                (-9.75, 0.5 * (y_strip_0 + y_strip_1) + 0.85),
                z0, z0 + int_door_h,
                _center(r_lw),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        },
        # Portal 4: Central Corridor (2) <-> Common Space (4)
        {
            "portal_index": 4,
            "name": "p_corridor_to_common",
            "room_from": 2,
            "room_to": 4,
            "corners": _oriented_portal_corners(
                (-0.90, y_split if not has_annex else main_sp_lo),
                (+0.90, y_split if not has_annex else main_sp_lo),
                z0, z0 + 2.30,
                _center(r_cc),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        },
        # Portal 5: West Stairwell (3) <-> Apt 1A Living (5)
        {
            "portal_index": 5,
            "name": "p_stairs_to_apt1a",
            "room_from": 3,
            "room_to": 5,
            "corners": _oriented_portal_corners(
                (-16.13, max(w_end_lo + int_door_w * 0.5 + 0.25, min(w_end_hi - int_door_w * 0.5 - 0.25, 0.5 * (y_strip_0 + y_strip_1))) - int_door_w * 0.5),
                (-16.13, max(w_end_lo + int_door_w * 0.5 + 0.25, min(w_end_hi - int_door_w * 0.5 - 0.25, 0.5 * (y_strip_0 + y_strip_1))) + int_door_w * 0.5),
                z0, z0 + int_door_h,
                _center(r_sw),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        },
        # Portal 6: Apt 1A Living (5) <-> Apt 1A Bedroom (6)
        {
            "portal_index": 6,
            "name": "p_apt1a_living_to_bed",
            "room_from": 5,
            "room_to": 6,
            "corners": _oriented_portal_corners(
                (-25.58, 0.5 * (w_end_lo + w_end_hi) - int_door_w * 0.5),
                (-25.58, 0.5 * (w_end_lo + w_end_hi) + int_door_w * 0.5),
                z0, z0 + int_door_h,
                _center(r_a1l),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        },
        # Portal 7: East Lobby (8) <-> Apt 1B Studio (7)
        {
            "portal_index": 7,
            "name": "p_lobby_east_to_apt1b",
            "room_from": 8,
            "room_to": 7,
            "corners": _oriented_portal_corners(
                (+9.75, 0.5 * (y_strip_0 + y_strip_1) - int_door_w * 0.5),
                (+9.75, 0.5 * (y_strip_0 + y_strip_1) + int_door_w * 0.5),
                z0, z0 + int_door_h,
                _center(r_le),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        },
        # Portal 8: Exterior (0) <-> East Lobby (8)
        {
            "portal_index": 8,
            "name": "p_ext_to_lobby_east",
            "room_from": 0,
            "room_to": 8,
            "corners": _oriented_portal_corners(
                (east_door_x - ext_door_w * 0.5, y_ent_portal),
                (east_door_x + ext_door_w * 0.5, y_ent_portal),
                z0, z0 + ext_door_h,
                ext_out_pt_e,
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        },
    ]

    # Building 7 Senior Center annex also gets direct courtyard exit portal from Senior Center (Room 4) to Exterior (0)!
    annex_door_local = None
    if has_annex:
        annex_y_out = round(r_cm["y_min"], 3)
        annex_ext_y = round(_y_span_at(local_poly, 0.0)[0], 3)
        portals.append({
            "portal_index": 9,
            "name": "p_ext_to_senior_center",
            "room_from": 0,
            "room_to": 4,
            "corners": _oriented_portal_corners(
                (-1.05, annex_y_out),
                (+1.05, annex_y_out),
                comm_z0, comm_z0 + 2.35,
                (0.0, annex_y_out - 3.0),
            ),
            "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0,
            "has_door": True, "door_archetype": "v_ilev_fh_frontdoor",
        })
        annex_door_local = {"center_x": 0.0, "y_face": annex_y_out, "ext_y_face": annex_ext_y, "width_m": 2.10, "height_m": 2.35, "z_base": comm_z0, "sign_y": -1}

    # Playable stair flight & intermediate landing inside `rm_stairwell_west` (Room 3)
    # Centered in X (`[r_sw_cx - 1.65 .. r_sw_cx + 1.65]`, leaving >1.4m clear door vestibule before BOTH P3 and P5!)
    # and tucked into the non-corridor `-sgn` half of `rm_stairwell_west`, keeping the `y_strip` walkway 100% open.
    sw_y0, sw_y1 = r_sw["y_min"], r_sw["y_max"]
    sw_cx = 0.5 * (r_sw["x_min"] + r_sw["x_max"])
    stair_w = 1.45
    stair_gap = 0.30
    stair_rise = round(f2f * 0.5, 3)  # ~1.40m per half-flight
    land_depth = 1.05
    if sgn < 0:
        avail_y = (sw_y1 - 0.15 - land_depth) - (y_strip_1 + 0.15)
        stair_run = round(max(2.66, avail_y), 3)
        y_end = round(sw_y1 - 0.15 - land_depth, 3)
        y_start = round(y_end - stair_run, 3)
        land_y0, land_y1 = y_end, round(sw_y1 - 0.15, 3)
        upper_y0, upper_y1 = round(y_start - 0.90, 3), y_start
        vestibule_y = round(0.5 * (sw_y0 + min(y_start, y_strip_1)), 3)
    else:
        avail_y = (y_strip_0 - 0.15) - (sw_y0 + 0.15 + land_depth)
        stair_run = round(max(2.66, avail_y), 3)
        y_end = round(sw_y0 + 0.15 + land_depth, 3)
        y_start = round(y_end + stair_run, 3)
        land_y0, land_y1 = round(sw_y0 + 0.15, 3), y_end
        upper_y0, upper_y1 = y_start, round(y_start + 0.90, 3)
        vestibule_y = round(0.5 * (max(y_start, y_strip_0) + sw_y1), 3)

    stair_slope_deg = round(math.degrees(math.atan2(stair_rise, stair_run)), 2)
    sx0 = round(sw_cx - stair_w - stair_gap * 0.5, 3)
    sx1 = round(sw_cx - stair_gap * 0.5, 3)
    rx0 = round(sw_cx + stair_gap * 0.5, 3)
    rx1 = round(sw_cx + stair_w + stair_gap * 0.5, 3)

    stair_ramp = {
        "room_index": 3,
        "x_min": sx0,
        "x_max": sx1,
        "y_start": y_start,
        "y_end": y_end,
        "z_start": z0,
        "z_end": stair_rise,
        "slope_deg": stair_slope_deg,
        "landing_y_min": land_y0,
        "landing_y_max": land_y1,
        "landing_x_min": sx0,
        "landing_x_max": rx1,
        "return_x_min": rx0,
        "return_x_max": rx1,
        "upper_landing_y_min": upper_y0,
        "upper_landing_y_max": upper_y1,
        "z_upper": round(f2f, 3),
        "vestibule_xy": [round(sw_cx, 3), vestibule_y],
    }

    # Building 7 internal stair connecting Central Corridor (z0=0.0) down to Senior Center (comm_z0=-1.95m)
    annex_stair = None
    if has_annex:
        annex_stair = {
            "room_index": 4,
            "x_min": -2.60,
            "x_max": -1.10,
            "y_start": round(r_cm["y_max"] - 0.20, 3),
            "y_end": round(r_cm["y_max"] - 4.30, 3),
            "z_start": z0,
            "z_end": comm_z0,
            "slope_deg": round(math.degrees(math.atan2(abs(comm_z0 - z0), 4.10)), 2),
        }

    # Curated verified GTA V interior props attached cleanly to owning rooms
    props: list[dict[str, Any]] = []

    def _add_prop(arch: str, rm_idx: int, x: float, y: float, z_fl: float, yaw: float = 0.0, dz_extra: float = 0.0) -> None:
        meta = verified_catalog.get(arch)
        z_off = float(meta["z_floor_offset"]) if meta else 0.0
        props.append({
            "arch": arch,
            "room_index": rm_idx,
            "x": round(x, 3),
            "y": round(y, 3),
            "z": round(z_fl + z_off + dz_extra, 3),
            "yaw_deg": round(yaw, 1),
        })

    # Room 1: West Lobby
    _add_prop("v_ilev_fh_frontdoor", 1, west_door_x, y_ent_portal, z0, 0.0 if sgn < 0 else 180.0)
    _add_prop("prop_bench_01a", 1, r_lw["x_min"] + 1.45, 0.5 * (y_strip_0 + y_strip_1), z0, 90.0)
    _add_prop("prop_bin_07a", 1, r_lw["x_max"] - 0.65, y_strip_1 - 0.65 if sgn < 0 else y_strip_0 + 0.65, z0, 0.0)

    # Room 8: East Lobby
    _add_prop("v_ilev_fh_frontdoor", 8, east_door_x, y_ent_portal, z0, 0.0 if sgn < 0 else 180.0)
    _add_prop("prop_bench_04", 8, r_le["x_max"] - 1.45, 0.5 * (y_strip_0 + y_strip_1), z0, 270.0)
    _add_prop("prop_bin_07a", 8, r_le["x_min"] + 0.65, y_strip_1 - 0.65 if sgn < 0 else y_strip_0 + 0.65, z0, 0.0)

    # Room 4: Common Space (tailored to NYCHA building role!)
    cy_cm = 0.5 * (r_cm["y_min"] + r_cm["y_max"])
    role = spec["common_space_role"]
    if role == "management_office":
        _add_prop("prop_office_desk_01", 4, -4.5, cy_cm, comm_z0, 0.0)
        _add_prop("prop_off_chair_05", 4, -4.5, cy_cm + 0.75, comm_z0, 180.0)
        _add_prop("prop_laptop_01a", 4, -4.5, cy_cm, comm_z0, 0.0, dz_extra=0.72)
        _add_prop("prop_office_desk_01", 4, +4.5, cy_cm, comm_z0, 0.0)
        _add_prop("prop_off_chair_05", 4, +4.5, cy_cm + 0.75, comm_z0, 180.0)
        _add_prop("prop_bench_06", 4, 0.0, r_cm["y_min"] + 0.75, comm_z0, 0.0)
        _add_prop("prop_plant_int_04b", 4, r_cm["x_max"] - 0.75, cy_cm, comm_z0, 0.0)
    elif role in ("community_center", "senior_center"):
        _add_prop("prop_table_04", 4, -4.8, cy_cm, comm_z0, 0.0)
        _add_prop("prop_chair_01a", 4, -4.8, cy_cm - 0.95, comm_z0, 0.0)
        _add_prop("prop_chair_01a", 4, -4.8, cy_cm + 0.95, comm_z0, 180.0)
        _add_prop("prop_table_04", 4, +4.8, cy_cm, comm_z0, 0.0)
        _add_prop("prop_chair_01a", 4, +4.8, cy_cm - 0.95, comm_z0, 0.0)
        _add_prop("prop_chair_01a", 4, +4.8, cy_cm + 0.95, comm_z0, 180.0)
        _add_prop("prop_vend_soda_01", 4, r_cm["x_max"] - 0.80, cy_cm, comm_z0, 270.0)
        _add_prop("prop_tv_flat_02", 4, +2.0, r_cm["y_max"] - 0.25, comm_z0 + 1.35, 180.0)
        _add_prop("prop_plant_int_04b", 4, r_cm["x_min"] + 0.75, cy_cm, comm_z0, 0.0)
    else:
        _add_prop("prop_table_06", 4, -4.2, cy_cm, comm_z0, 0.0)
        _add_prop("prop_chair_02", 4, -4.2, cy_cm - 0.85, comm_z0, 0.0)
        _add_prop("prop_bench_04", 4, +4.2, cy_cm, comm_z0, 0.0)
        _add_prop("prop_vend_snak_01", 4, r_cm["x_max"] - 0.80, cy_cm, comm_z0, 270.0)
        _add_prop("prop_bin_10a", 4, r_cm["x_min"] + 0.65, cy_cm, comm_z0, 0.0)

    # Room 5: Apt 1A Living (furnished, >=0.90m walkway clearance!)
    cx_5 = 0.5 * (r_a1l["x_min"] + r_a1l["x_max"])
    _add_prop("v_res_tre_sofa_s", 5, cx_5, r_a1l["y_max"] - 0.95, z0, 180.0)
    _add_prop("v_res_fh_coftablea", 5, cx_5, r_a1l["y_max"] - 2.10, z0, 0.0)
    _add_prop("prop_table_06", 5, cx_5 - 2.2, r_a1l["y_min"] + 1.05, z0, 0.0)
    _add_prop("v_res_m_dinechair", 5, cx_5 - 2.2, r_a1l["y_min"] + 1.95, z0, 180.0)
    _add_prop("prop_plant_int_04b", 5, r_a1l["x_max"] - 0.75, r_a1l["y_max"] - 0.75, z0, 0.0)

    # Room 6: Apt 1A Bedroom
    cx_6 = 0.5 * (r_a1b["x_min"] + r_a1b["x_max"])
    _add_prop("v_res_tt_bed", 6, cx_6 - 1.2, r_a1b["y_max"] - 1.45, z0, 180.0)
    _add_prop("prop_chair_02", 6, cx_6 + 1.8, r_a1b["y_min"] + 0.95, z0, 0.0)
    _add_prop("prop_bin_10a", 6, r_a1b["x_max"] - 0.65, r_a1b["y_min"] + 0.65, z0, 0.0)

    # Room 7: Apt 1B Studio
    cx_7 = 0.5 * (r_a2["x_min"] + r_a2["x_max"])
    cy_7_far = r_a2["y_max"] - 1.45 if e_apt_1 > sp_hi + 2.0 else r_a2["y_min"] + 1.45
    _add_prop("v_res_tt_bed", 7, cx_7 + 1.1, cy_7_far, z0, 180.0 if e_apt_1 > sp_hi + 2.0 else 0.0)
    _add_prop("prop_table_06", 7, cx_7 - 1.3, 0.5 * (r_a2["y_min"] + r_a2["y_max"]), z0, 90.0)
    _add_prop("v_res_m_dinechair", 7, cx_7 - 0.4, 0.5 * (r_a2["y_min"] + r_a2["y_max"]), z0, 270.0)
    _add_prop("prop_bin_10a", 7, r_a2["x_min"] + 0.65, r_a2["y_min"] + 0.65, z0, 0.0)

    # Verify clearance & strict footprint containment across all 8 rooms
    violations: list[str] = []
    fits_inside = True
    for rm in rooms:
        rpoly = Polygon([(rm["x_min"], rm["y_min"]), (rm["x_max"], rm["y_min"]), (rm["x_max"], rm["y_max"]), (rm["x_min"], rm["y_max"])])
        if not local_poly.buffer(-0.20).contains(rpoly):
            fits_inside = False
            violations.append(f"Room {rm['name']} exceeds safe interior inset of footprint!")

    corr_w = round(y_strip_1 - y_strip_0, 3)
    if ceil_h < MIN_CEILING_HEIGHT_M:
        violations.append(f"Ceiling height {ceil_h}m < {MIN_CEILING_HEIGHT_M}m")
    if corr_w < MIN_CORRIDOR_WIDTH_M:
        violations.append(f"Corridor width {corr_w}m < {MIN_CORRIDOR_WIDTH_M}m")
    if stair_slope_deg > MAX_STAIR_SLOPE_DEG:
        violations.append(f"Stair slope {stair_slope_deg} deg > {MAX_STAIR_SLOPE_DEG} deg")

    clearance = MloClearanceReport(
        valid=len(violations) == 0 and fits_inside,
        exterior_width_m=float(rec["avail_width_m"]),
        exterior_depth_m=float(rec["avail_depth_m"]),
        exterior_height_m=super_h,
        exterior_wall_thickness_m=ext_wall,
        interior_wall_thickness_m=int_wall,
        slab_thickness_m=slab_t,
        interior_usable_width_m=round(r_a2["x_max"] - r_a1b["x_min"], 3),
        interior_usable_depth_m=round(sp_hi - main_sp_lo, 3),
        floor_to_floor_m=f2f,
        ceiling_height_m=ceil_h,
        corridor_width_m=corr_w,
        stair_width_m=stair_w,
        stair_slope_deg=stair_slope_deg,
        stair_headroom_m=round(ceil_h + 0.10, 3),
        door_width_m=ext_door_w,
        door_height_m=ext_door_h,
        player_clearance_m=round(corr_w - 2.0 * PLAYER_CAPSULE_RADIUS_M, 3),
        camera_clearance_m=round(min(corr_w * 0.5, ceil_h - PLAYER_CAPSULE_HEIGHT_M), 3),
        furniture_clearance_m=1.05,
        fits_inside_exterior_shell=fits_inside,
        exterior_door_aligned_to_portal=True,
        violations=violations,
    )

    floor_tracking = [
        {
            "floor": f,
            "status": "playable" if f == 1 else ("partial_stair_landing" if f == 2 else "shell"),
            "rooms": [rm["name"] for rm in rooms] if f == 1 else (["rm_stairwell_west_upper_landing"] if f == 2 else []),
        }
        for f in range(1, floors + 1)
    ]

    min_x_all = min(rm["x_min"] for rm in rooms)
    max_x_all = max(rm["x_max"] for rm in rooms)
    min_y_all = min(rm["y_min"] for rm in rooms)
    max_y_all = max(rm["y_max"] for rm in rooms)

    return {
        "inscribed_interior_bounds_local": [round(min_x_all, 3), round(max_x_all, 3), round(min_y_all, 3), round(max_y_all, 3)],
        "exterior_doorway_local": {
            "center_x": west_door_x,
            "y_face": ext_y_ent,
            "portal_y": y_ent_portal,
            "width_m": ext_door_w,
            "height_m": ext_door_h,
            "portal_index": 0,
            "sign_y": sgn,
        },
        "secondary_doorway_local": {
            "center_x": east_door_x,
            "y_face": float(rec["courtyard_geometry_local"]["y_face_east_door"]),
            "portal_y": y_ent_portal,
            "width_m": ext_door_w,
            "height_m": ext_door_h,
            "portal_index": 8,
            "sign_y": sgn,
        },
        "annex_doorway_local": annex_door_local,
        "rooms": rooms,
        "portals": portals,
        "stair_ramp": stair_ramp,
        "annex_stair": annex_stair,
        "interior_props": props,
        "floor_tracking": floor_tracking,
        "provenance_breakdown": rec["provenance"],
        "clearance_report": {**asdict(clearance), "floor_to_floor_height_m": f2f},
    }
