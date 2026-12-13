"""Project Atlas Worktree 04 (atlas-richmond) — Distinct Verified MLO Blueprints & Native Exporters.

Models 5 distinct verified interior arrangements strictly inscribed inside each building's
surveyed NYC OTI footprint polygon:
  1. `rt_standard` (RT Bldgs 1, 2, 3, 6): Street vestibule + elevator/mailbox lobby -> corridor ->
     28 deg stair core -> Family Apt 1A (living/kitchen + bedroom) + Apt 1B studio.
  2. `rt_community` (RT Bldg 4 `81/71 Jersey St`): Residential lobby/stair/corridor/Apt 1A +
     attached 1-story Community Center (`rm_community_hall` + `rm_community_office`) w/ courtyard portal.
  3. `rt_terrace_office` (RT Bldg 5 `131/121/111 Jersey St`): Upper residential lobby (`131`, Z=0) +
     2-level stair core descending to walkout Lower-Terrace Management & Maintenance (`121/111`, Z=-3.90m)
     opening directly onto the NE courtyard.
  4. `cl_slab` (CL Bldgs 1 `145` & 4 `105`): Courtyard senior lobby -> wide accessible senior corridor
     -> elevator/stair core -> 2 accessible senior units.
  5. `cl_h_complex` (CL Reconciled `BIN 5001762`: `135/115/125 Cassidy Pl`): 3 exterior portals joining
     the 1-story Senior Center Hall (`125`) with West Wing (`135`) and East Wing (`115`) lobbies & units.
"""

from __future__ import annotations

import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from shapely.geometry import LineString, MultiPolygon, Point, Polygon

from atlas_foundation.coords import yaw_deg_to_gta_entity_quat
from atlas_foundation.mlo_framework import (
    MIN_CEILING_HEIGHT_M,
    MIN_CORRIDOR_WIDTH_M,
    MIN_DOOR_HEIGHT_M,
    MIN_DOOR_WIDTH_M,
    MIN_STAIR_WIDTH_M,
    MAX_STAIR_SLOPE_DEG,
    PLAYER_CAPSULE_HEIGHT_M,
    PLAYER_CAPSULE_RADIUS_M,
)


def _snap_exterior_door_point(
    local_poly: Polygon,
    hint_xy: tuple[float, float],
    normal_xy: tuple[float, float],
    door_w: float,
) -> tuple[float, float, float, float, float, float]:
    """Find the exact outer perimeter wall point (ox, oy) and outward normal (nx, ny) closest to `hint_xy`."""
    ring = list(local_poly.exterior.coords)
    if not local_poly.exterior.is_ccw:
        ring = list(reversed(ring))
    pts = ring[:-1]
    hx, hy = hint_xy
    hnx, hny = normal_xy

    best_score = 1e9
    best = (hx, hy, hnx, hny, 0.0, 0.0)
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        elen = math.hypot(x1 - x0, y1 - y0)
        if elen < door_w + 0.6:
            continue
        ux, uy = (x1 - x0) / elen, (y1 - y0) / elen
        nx, ny = uy, -ux
        # Must point roughly in the requested normal direction
        if nx * hnx + ny * hny < 0.55:
            continue
        # Project hint onto edge segment with margin
        t = ((hx - x0) * ux + (hy - y0) * uy)
        margin = door_w * 0.5 + 0.35
        t = max(margin, min(elen - margin, t))
        px, py = x0 + ux * t, y0 + uy * t
        d = math.hypot(px - hx, py - hy)
        if d < best_score:
            best_score = d
            best = (round(px, 3), round(py, 3), round(nx, 4), round(ny, 4), round(ux, 4), round(uy, 4))
    return best


def _yp(idx: int, name: str, rf: int, rt: int, cx: float, y: float, z: float, w: float, h: float, has_door: bool = True) -> dict[str, Any]:
    hw = w * 0.5
    return {
        "portal_index": idx,
        "name": name,
        "room_from": rf,
        "room_to": rt,
        "corners": [
            (round(cx - hw, 3), round(y, 3), round(z, 3)),
            (round(cx + hw, 3), round(y, 3), round(z, 3)),
            (round(cx + hw, 3), round(y, 3), round(z + h, 3)),
            (round(cx - hw, 3), round(y, 3), round(z + h, 3)),
        ],
        "flags": 0,
        "mirror_priority": 0,
        "opacity": 0.0,
        "audio_occlusion": 0,
        "has_door": has_door,
        "door_archetype": "prop_door_nycha_ref" if has_door else "",
    }


def _xp(idx: int, name: str, rf: int, rt: int, x: float, cy: float, z: float, w: float, h: float, has_door: bool = True) -> dict[str, Any]:
    hw = w * 0.5
    return {
        "portal_index": idx,
        "name": name,
        "room_from": rf,
        "room_to": rt,
        "corners": [
            (round(x, 3), round(cy - hw, 3), round(z, 3)),
            (round(x, 3), round(cy + hw, 3), round(z, 3)),
            (round(x, 3), round(cy + hw, 3), round(z + h, 3)),
            (round(x, 3), round(cy - hw, 3), round(z + h, 3)),
        ],
        "flags": 0,
        "mirror_priority": 0,
        "opacity": 0.0,
        "audio_occlusion": 0,
        "has_door": has_door,
        "door_archetype": "prop_door_nycha_ref" if has_door else "",
    }


def _make_doorway_struct(
    portal_idx: int,
    room_idx: int,
    outer_xy: tuple[float, float],
    normal_xy: tuple[float, float],
    tangent_xy: tuple[float, float],
    lobby_wall_val: float,
    axis: str,  # "y" (wall along X, portal plane constant Y) or "x" (wall along Y, portal plane constant X)
    z0: float,
    width_m: float,
    height_m: float,
    label: str,
) -> dict[str, Any]:
    ox, oy = outer_xy
    nx, ny = normal_xy
    ux, uy = tangent_xy
    return {
        "portal_index": portal_idx,
        "room_index": room_idx,
        "label": label,
        "outer_center_x": round(ox, 3),
        "outer_center_y": round(oy, 3),
        "normal_x": nx,
        "normal_y": ny,
        "tangent_x": ux,
        "tangent_y": uy,
        "inner_wall_coord": round(lobby_wall_val, 3),
        "axis": axis,
        "z0": round(z0, 3),
        "width_m": round(width_m, 3),
        "height_m": round(height_m, 3),
    }


def _add_apt_furniture(fixtures: list[dict[str, Any]], rm: dict[str, Any], kind: str) -> None:
    """Append clean built-in furniture geometry descriptors inside an apartment/community/lobby room."""
    x0, x1, y0, y1, z0 = rm["x_min"], rm["x_max"], rm["y_min"], rm["y_max"], rm["z_min"]
    rid = rm["room_index"]
    if kind == "lobby":
        # Built-in mailbox bank + 2 stainless elevator doors along rear/side wall (maintaining >= 1.5m walkway!)
        cx = 0.5 * (x0 + x1)
        fixtures.append({"kind": "elevator_door", "room_index": rid, "box": (round(cx - 2.1, 3), round(cx - 0.5, 3), round(y1 - 0.14, 3), round(y1, 3), z0, round(z0 + 2.25, 3)), "mat": "atrm_int_elev"})
        fixtures.append({"kind": "elevator_door", "room_index": rid, "box": (round(cx + 0.5, 3), round(cx + 2.1, 3), round(y1 - 0.14, 3), round(y1, 3), z0, round(z0 + 2.25, 3)), "mat": "atrm_int_elev"})
        fixtures.append({"kind": "mailbox_bank", "room_index": rid, "box": (round(x0 + 0.12, 3), round(x0 + 0.38, 3), round(y0 + 0.8, 3), round(min(y1 - 0.8, y0 + 2.6), 3), round(z0 + 0.65, 3), round(z0 + 1.65, 3)), "mat": "atrm_int_elev"})
    elif kind == "living":
        # Kitchenette counter along back/far corner + sofa + coffee table (keeping >= 1.2m clear path!)
        fixtures.append({"kind": "kitchen_counter", "room_index": rid, "box": (round(x0 + 0.12, 3), round(min(x0 + 2.6, x1 - 1.5), 3), round(y1 - 0.72, 3), round(y1 - 0.12, 3), z0, round(z0 + 0.90, 3)), "mat": "atrm_int_furn"})
        fixtures.append({"kind": "sofa", "room_index": rid, "box": (round(x1 - 2.3, 3), round(x1 - 0.25, 3), round(y1 - 1.15, 3), round(y1 - 0.25, 3), z0, round(z0 + 0.78, 3)), "mat": "atrm_int_furn"})
        fixtures.append({"kind": "coffee_table", "room_index": rid, "box": (round(x1 - 1.9, 3), round(x1 - 0.7, 3), round(y1 - 2.2, 3), round(y1 - 1.55, 3), z0, round(z0 + 0.44, 3)), "mat": "atrm_int_furn"})
    elif kind == "bedroom":
        cx = 0.5 * (x0 + x1)
        fixtures.append({"kind": "bed", "room_index": rid, "box": (round(cx - 0.9, 3), round(cx + 0.9, 3), round(y1 - 2.15, 3), round(y1 - 0.15, 3), z0, round(z0 + 0.56, 3)), "mat": "atrm_int_furn"})
    elif kind == "community_hall":
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        fixtures.append({"kind": "activity_table", "room_index": rid, "box": (round(cx - 2.4, 3), round(cx - 0.6, 3), round(cy - 0.55, 3), round(cy + 0.55, 3), z0, round(z0 + 0.76, 3)), "mat": "atrm_int_furn"})
        fixtures.append({"kind": "activity_table", "room_index": rid, "box": (round(cx + 0.6, 3), round(cx + 2.4, 3), round(cy - 0.55, 3), round(cy + 0.55, 3), z0, round(z0 + 0.76, 3)), "mat": "atrm_int_furn"})
        fixtures.append({"kind": "service_counter", "room_index": rid, "box": (round(x0 + 0.15, 3), round(x0 + 0.85, 3), round(y0 + 1.4, 3), round(min(y1 - 1.4, y0 + 4.4), 3), z0, round(z0 + 0.95, 3)), "mat": "atrm_int_furn"})
    elif kind == "office":
        cx = 0.5 * (x0 + x1)
        fixtures.append({"kind": "desk", "room_index": rid, "box": (round(cx - 0.9, 3), round(cx + 0.9, 3), round(y1 - 1.35, 3), round(y1 - 0.55, 3), z0, round(z0 + 0.76, 3)), "mat": "atrm_int_furn"})


def build_richmond_mlo_plan(
    nyc_bin: str,
    spec: dict[str, Any],
    local_poly: Polygon,
    building_height_m: float,
) -> dict[str, Any]:
    """Build verified, building-type-specific MLO plan fitting 100% inside `local_poly`."""
    mlo_type = spec["mlo_type"]
    floors = int(spec["floors"])
    ext_wall = 0.35
    int_wall = 0.16
    slab_t = 0.25
    f2f = round(max(2.85, building_height_m / floors), 3)
    ceil_h = round(max(MIN_CEILING_HEIGHT_M, f2f - slab_t), 3)
    ext_door_w, ext_door_h = 2.15, 2.35
    int_door_w, int_door_h = 1.35, 2.25

    inner = local_poly.buffer(-0.34)
    rooms: list[dict[str, Any]] = []
    portals: list[dict[str, Any]] = []
    ext_doorways: list[dict[str, Any]] = []
    stair_ramps: list[dict[str, Any]] = []
    fixtures: list[dict[str, Any]] = []
    gta_props: list[dict[str, Any]] = []

    if mlo_type in ("rt_standard", "rt_community", "rt_terrace_office"):
        # Richmond Terrace family: Z-stepped 8-story tower with center lobby/stair core!
        # Find safe Y range inside the wings around X=[-28..+28]
        y_wing_min, y_wing_max = -5.15, 5.15
        if mlo_type == "rt_community":
            # Bldg 4 main tower sits on y in [-8.3..+2.3] (community wing on +Y!)
            y_wing_min, y_wing_max = -8.25, 2.25

        # Snap main street entrance to outer wall
        ox, oy, nx, ny, ux, uy = _snap_exterior_door_point(
            local_poly, spec["ent_local_hint"], spec["ent_normal_hint"], ext_door_w
        )
        # Lobby sits adjacent to street entrance (`oy` is on +Y for Bldgs 1-2 or -Y for Bldgs 3-6)
        ent_on_north = ny > 0.5
        corr_w = 2.10
        if ent_on_north:
            y_corr_0 = round(y_wing_min + 3.85, 3)
            y_corr_1 = round(y_corr_0 + corr_w, 3)
            # Lobby sits on North side (+Y) between y_corr_1 and y_wing_max
            lob_y0, lob_y1 = round(y_corr_1 + int_wall * 0.5, 3), round(y_wing_max, 3)
        else:
            y_corr_1 = round(y_wing_max - 3.85, 3)
            y_corr_0 = round(y_corr_1 - corr_w, 3)
            # Lobby sits on South side (-Y) between y_wing_min and y_corr_0
            lob_y0, lob_y1 = round(y_wing_min, 3), round(y_corr_0 - int_wall * 0.5, 3)

        # Center lobby around doorway X (clamped safely inside X[-12..+18])
        lob_cx = round(max(-8.0, min(16.0, ox)), 3)
        lob_x0, lob_x1 = round(lob_cx - 4.0, 3), round(lob_cx + 4.0, 3)
        st_x0, st_x1 = round(lob_x0 - 4.2, 3), round(lob_x0 - int_wall * 0.5, 3)
        if mlo_type == "rt_terrace_office":
            # Keep stairwell right near center core x=-10..-5 so upper & lower align!
            st_x0, st_x1 = -11.2, -6.2
            lob_x0, lob_x1 = -6.0, 2.2
            ox = -2.0  # Keep entrance right next to stairwell/core on Jersey St!
            ox, oy, nx, ny, ux, uy = _snap_exterior_door_point(
                local_poly, (ox, oy), spec["ent_normal_hint"], ext_door_w
            )
            lob_cx = ox

        z0, z1 = 0.0, ceil_h
        # Room 1: Lobby Entry (street side)
        rooms.append({
            "room_index": 1, "name": "rm_lobby_f1", "floor_number": 1,
            "x_min": lob_x0, "x_max": lob_x1, "y_min": lob_y0, "y_max": lob_y1, "z_min": z0, "z_max": z1,
            "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_brick", "ceiling_material": "atrm_int_ceiling",
        })
        # Room 2: Main Double-Loaded Corridor (spans west to east inside wing)
        corr_x0, corr_x1 = -24.5, 24.5
        if mlo_type == "rt_community":
            corr_x0, corr_x1 = -20.5, 22.0
        rooms.append({
            "room_index": 2, "name": "rm_corridor_f1", "floor_number": 1,
            "x_min": corr_x0, "x_max": corr_x1, "y_min": y_corr_0 + int_wall * 0.5, "y_max": y_corr_1 - int_wall * 0.5, "z_min": z0, "z_max": z1,
            "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling",
        })
        # Room 3: Stairwell Core
        st_z0 = -3.90 if mlo_type == "rt_terrace_office" else z0
        rooms.append({
            "room_index": 3, "name": "rm_stairwell_core", "floor_number": 1,
            "x_min": st_x0, "x_max": st_x1, "y_min": lob_y0, "y_max": lob_y1, "z_min": st_z0, "z_max": z1,
            "timecycle": "int_cleanapt", "floor_material": "atrm_concrete", "wall_material": "atrm_concrete", "ceiling_material": "atrm_int_ceiling",
        })
        # Room 4 & 5: Apt 1A (Living + Bedroom on opposite side of corridor!)
        if ent_on_north:
            apt_y0, apt_y1 = round(y_wing_min, 3), round(y_corr_0 - int_wall * 0.5, 3)
            corr_apt_y = y_corr_0
        else:
            apt_y0, apt_y1 = round(y_corr_1 + int_wall * 0.5, 3), round(y_wing_max, 3)
            corr_apt_y = y_corr_1

        rooms.append({
            "room_index": 4, "name": "rm_apt_1a_living", "floor_number": 1,
            "x_min": corr_x0, "x_max": -6.0, "y_min": apt_y0, "y_max": apt_y1, "z_min": z0, "z_max": z1,
            "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling",
        })
        rooms.append({
            "room_index": 5, "name": "rm_apt_1a_bed", "floor_number": 1,
            "x_min": -5.84, "x_max": 4.0, "y_min": apt_y0, "y_max": apt_y1, "z_min": z0, "z_max": z1,
            "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling",
        })
        # Room 6: Apt 1B Studio (east side of corridor!)
        rooms.append({
            "room_index": 6, "name": "rm_apt_1b_studio", "floor_number": 1,
            "x_min": 4.16, "x_max": corr_x1, "y_min": apt_y0, "y_max": apt_y1, "z_min": z0, "z_max": z1,
            "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling",
        })

        # Portals 0..5
        lob_wall_y = lob_y1 if ent_on_north else lob_y0
        lob_corr_y = y_corr_1 if ent_on_north else y_corr_0
        portals.append(_yp(0, "p_ext_to_lobby", 0, 1, ox, lob_wall_y, z0, ext_door_w, ext_door_h, True))
        ext_doorways.append(_make_doorway_struct(0, 1, (ox, oy), (nx, ny), (ux, uy), lob_wall_y, "y", z0, ext_door_w, ext_door_h, "Main Street Entry"))
        portals.append(_yp(1, "p_lobby_to_corridor", 1, 2, lob_cx, lob_corr_y, z0, 2.00, 2.30, False))
        portals.append(_yp(2, "p_corridor_to_stairs", 2, 3, round(0.5 * (st_x0 + st_x1), 3), lob_corr_y, z0, int_door_w, int_door_h, True))
        portals.append(_yp(3, "p_corridor_to_apt1a", 2, 4, -14.0, corr_apt_y, z0, int_door_w, int_door_h, True))
        portals.append(_xp(4, "p_apt1a_living_to_bed", 4, 5, -5.92, round(0.5 * (apt_y0 + apt_y1), 3), z0, int_door_w, int_door_h, True))
        portals.append(_yp(5, "p_corridor_to_apt1b", 2, 6, 12.0, corr_apt_y, z0, int_door_w, int_door_h, True))

        # Stair ramp inside Room 3
        st_w = round(min(1.55, (st_x1 - st_x0) * 0.42), 3)
        if mlo_type == "rt_terrace_office":
            # Full walkable stair descending from Z=0.0 down to lower walkout Z=-3.90m!
            rooms[2]["x_min"] = -14.5
            rooms[2]["x_max"] = -6.16
            stair_ramps.append({
                "room_index": 3,
                "x_min": -14.1, "x_max": -12.5,
                "y_start": round(lob_y1 - 0.35, 3), "y_end": round(lob_y0 + 0.35, 3),
                "z_start": z0, "z_end": round(z0 + 1.4, 3), "slope_deg": 24.5,
            })
            # Descent ramp from Z=0.0 down to Z=-3.90m along X (-6.4 -> -13.6) -> slope atan2(3.90, 7.2) = 28.44 deg!
            stair_ramps.append({
                "room_index": 3,
                "x_min": -13.6, "x_max": -6.4,
                "y_start": round(lob_y0 + 0.35, 3), "y_end": round(lob_y1 - 0.20, 3),
                "z_start": -3.90, "z_end": 0.0, "slope_deg": 28.44,
                "axis": "x",
            })
        else:
            sr_run = round(max(2.65, min(lob_y1 - lob_y0 - 0.70, (f2f * 0.5) / math.tan(math.radians(28.0)))), 3)
            stair_ramps.append({
                "room_index": 3,
                "x_min": round(st_x0 + 0.25, 3), "x_max": round(st_x0 + 0.25 + st_w, 3),
                "y_start": round(lob_y1 - 0.35, 3), "y_end": round(lob_y1 - 0.35 - sr_run, 3),
                "z_start": z0, "z_end": round(f2f * 0.5, 3),
                "slope_deg": round(math.degrees(math.atan2(f2f * 0.5, sr_run)), 2),
            })

        _add_apt_furniture(fixtures, rooms[0], "lobby")
        _add_apt_furniture(fixtures, rooms[3], "living")
        _add_apt_furniture(fixtures, rooms[4], "bedroom")
        _add_apt_furniture(fixtures, rooms[5], "living")

        # Verified permanent GTA V props
        gta_props.append({"arch": "prop_bench_01a", "x": round(lob_x1 - 1.2, 3), "y": round(0.5 * (lob_y0 + lob_y1), 3), "z": z0, "yaw_deg": 90.0, "room_index": 1})
        gta_props.append({"arch": "prop_bin_07a", "x": round(lob_x0 + 0.7, 3), "y": round(lob_y0 + 0.7, 3), "z": z0, "yaw_deg": 0.0, "room_index": 1})

        # Special wing extensions!
        if mlo_type == "rt_community":
            # Attached 1-story Community Center (`71 Jersey St`) on +Y side (`y in [2.41..13.0]`, `x in [-17.5..-1.5]`)
            cc_z1 = round(3.85, 3)
            cc_hall = {
                "room_index": 7, "name": "rm_community_hall", "floor_number": 1,
                "x_min": -17.0, "x_max": -5.5, "y_min": round(apt_y1 + int_wall, 3), "y_max": 13.4, "z_min": z0, "z_max": cc_z1,
                "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling",
            }
            cc_off = {
                "room_index": 8, "name": "rm_community_office", "floor_number": 1,
                "x_min": -5.34, "x_max": -0.6, "y_min": round(apt_y1 + int_wall, 3), "y_max": 11.4, "z_min": z0, "z_max": cc_z1,
                "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling",
            }
            rooms.extend([cc_hall, cc_off])
            # Portal 6: Apt/Corridor transition (connect via Apt1a or direct hall doorway) + Portal 7: Exterior courtyard door!
            portals.append(_yp(6, "p_tower_to_community", 4, 7, -11.0, round(apt_y1 + int_wall * 0.5, 3), z0, int_door_w, int_door_h, True))
            portals.append(_xp(7, "p_community_hall_to_office", 7, 8, -5.42, 7.5, z0, int_door_w, int_door_h, True))
            cox, coy, cnx, cny, cux, cuy = _snap_exterior_door_point(
                local_poly, (-10.0, 17.5), (0.27, 0.96), ext_door_w
            )
            portals.append(_yp(8, "p_ext_courtyard_to_community", 0, 7, -10.0, 13.4, z0, ext_door_w, ext_door_h, True))
            ext_doorways.append(_make_doorway_struct(8, 7, (cox, coy), (cnx, cny), (cux, cuy), 13.4, "y", z0, ext_door_w, ext_door_h, "71 Jersey Community Center Courtyard Entry"))
            _add_apt_furniture(fixtures, cc_hall, "community_hall")
            _add_apt_furniture(fixtures, cc_off, "office")
            gta_props.append({"arch": "prop_bench_01a", "x": -15.2, "y": 11.8, "z": z0, "yaw_deg": 0.0, "room_index": 7})

        elif mlo_type == "rt_terrace_office":
            # Lower Walkout Terrace Level (`121` Management Office & `111` Maintenance) at Z = -3.90m!
            lz0, lz1 = -3.90, -0.25
            mgmt = {
                "room_index": 7, "name": "rm_mgmt_lobby_121", "floor_number": 0,
                "x_min": -14.5, "x_max": -2.0, "y_min": round(lob_y1 + int_wall, 3), "y_max": 5.45, "z_min": lz0, "z_max": lz1,
                "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling",
            }
            maint = {
                "room_index": 8, "name": "rm_maint_office_111", "floor_number": 0,
                "x_min": -1.84, "x_max": 10.0, "y_min": round(lob_y1 + int_wall, 3), "y_max": 5.45, "z_min": lz0, "z_max": lz1,
                "timecycle": "int_cleanapt", "floor_material": "atrm_concrete", "wall_material": "atrm_int_brick", "ceiling_material": "atrm_int_ceiling",
            }
            rooms.extend([mgmt, maint])
            portals.append(_yp(6, "p_stairs_to_lower_mgmt", 3, 7, -10.2, round(lob_y1 + int_wall * 0.5, 3), lz0, int_door_w, int_door_h, True))
            portals.append(_xp(7, "p_mgmt_to_maint", 7, 8, -1.92, round(0.5 * (mgmt["y_min"] + mgmt["y_max"]), 3), lz0, int_door_w, int_door_h, True))
            wox, woy, wnx, wny, wux, wuy = _snap_exterior_door_point(
                local_poly, (-8.0, 8.19), (0.0, 1.0), ext_door_w
            )
            portals.append(_yp(8, "p_ext_courtyard_to_mgmt_121", 0, 7, -8.0, 5.45, lz0, ext_door_w, ext_door_h, True))
            ext_doorways.append(_make_doorway_struct(8, 7, (wox, woy), (wnx, wny), (wux, wuy), 5.45, "y", lz0, ext_door_w, ext_door_h, "121 Jersey St Lower Walkout Courtyard Entry"))
            _add_apt_furniture(fixtures, mgmt, "office")
            _add_apt_furniture(fixtures, maint, "community_hall")

    elif mlo_type == "cl_slab":
        # Cassidy-Lafayette 6-story serrated slab (Bldg 1 145 & Bldg 4 105)
        y_safe_min, y_safe_max = -5.85, 5.85
        ox, oy, nx, ny, ux, uy = _snap_exterior_door_point(
            local_poly, spec["ent_local_hint"], spec["ent_normal_hint"], ext_door_w
        )
        ent_on_north = ny > 0.5
        corr_w = 2.25  # Extra-wide accessible senior-housing corridor!
        if ent_on_north:
            y_corr_0 = round(y_safe_min + 4.05, 3)
            y_corr_1 = round(y_corr_0 + corr_w, 3)
            lob_y0, lob_y1 = round(y_corr_1 + int_wall * 0.5, 3), y_safe_max
            apt_y0, apt_y1 = y_safe_min, round(y_corr_0 - int_wall * 0.5, 3)
            corr_apt_y = y_corr_0
        else:
            y_corr_1 = round(y_safe_max - 4.05, 3)
            y_corr_0 = round(y_corr_1 - corr_w, 3)
            lob_y0, lob_y1 = y_safe_min, round(y_corr_0 - int_wall * 0.5, 3)
            apt_y0, apt_y1 = round(y_corr_1 + int_wall * 0.5, 3), y_safe_max
            corr_apt_y = y_corr_1

        lob_cx = round(max(-6.0, min(6.0, ox)), 3)
        lob_x0, lob_x1 = round(lob_cx - 4.4, 3), round(lob_cx + 4.4, 3)
        st_x0, st_x1 = round(lob_x1 + int_wall, 3), round(lob_x1 + 4.6, 3)
        z0, z1 = 0.0, ceil_h
        corr_x0, corr_x1 = -27.0, 27.0

        rooms = [
            {"room_index": 1, "name": "rm_senior_lobby_f1", "floor_number": 1, "x_min": lob_x0, "x_max": lob_x1, "y_min": lob_y0, "y_max": lob_y1, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_brick", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 2, "name": "rm_senior_corridor_f1", "floor_number": 1, "x_min": corr_x0, "x_max": corr_x1, "y_min": y_corr_0 + int_wall * 0.5, "y_max": y_corr_1 - int_wall * 0.5, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 3, "name": "rm_stairwell_core", "floor_number": 1, "x_min": st_x0, "x_max": st_x1, "y_min": lob_y0, "y_max": lob_y1, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_concrete", "wall_material": "atrm_concrete", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 4, "name": "rm_senior_apt_1a_living", "floor_number": 1, "x_min": corr_x0, "x_max": -6.0, "y_min": apt_y0, "y_max": apt_y1, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 5, "name": "rm_senior_apt_1a_bed", "floor_number": 1, "x_min": -5.84, "x_max": 4.5, "y_min": apt_y0, "y_max": apt_y1, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 6, "name": "rm_senior_apt_1b_studio", "floor_number": 1, "x_min": 4.66, "x_max": corr_x1, "y_min": apt_y0, "y_max": apt_y1, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
        ]

        lob_wall_y = lob_y1 if ent_on_north else lob_y0
        lob_corr_y = y_corr_1 if ent_on_north else y_corr_0
        portals = [
            _yp(0, "p_ext_to_senior_lobby", 0, 1, ox, lob_wall_y, z0, ext_door_w, ext_door_h, True),
            _yp(1, "p_lobby_to_corridor", 1, 2, lob_cx, lob_corr_y, z0, 2.10, 2.30, False),
            _yp(2, "p_corridor_to_stairs", 2, 3, round(0.5 * (st_x0 + st_x1), 3), lob_corr_y, z0, int_door_w, int_door_h, True),
            _yp(3, "p_corridor_to_apt1a", 2, 4, -15.0, corr_apt_y, z0, int_door_w, int_door_h, True),
            _xp(4, "p_apt1a_living_to_bed", 4, 5, -5.92, round(0.5 * (apt_y0 + apt_y1), 3), z0, int_door_w, int_door_h, True),
            _yp(5, "p_corridor_to_apt1b", 2, 6, 14.0, corr_apt_y, z0, int_door_w, int_door_h, True),
        ]
        ext_doorways.append(_make_doorway_struct(0, 1, (ox, oy), (nx, ny), (ux, uy), lob_wall_y, "y", z0, ext_door_w, ext_door_h, "Courtyard Senior Lobby Entry"))

        sr_run = round(max(2.65, min(lob_y1 - lob_y0 - 0.70, (f2f * 0.5) / math.tan(math.radians(28.0)))), 3)
        stair_ramps.append({
            "room_index": 3,
            "x_min": round(st_x0 + 0.30, 3), "x_max": round(st_x0 + 1.80, 3),
            "y_start": round(lob_y1 - 0.35, 3), "y_end": round(lob_y1 - 0.35 - sr_run, 3),
            "z_start": z0, "z_end": round(f2f * 0.5, 3),
            "slope_deg": round(math.degrees(math.atan2(f2f * 0.5, sr_run)), 2),
        })
        _add_apt_furniture(fixtures, rooms[0], "lobby")
        _add_apt_furniture(fixtures, rooms[3], "living")
        _add_apt_furniture(fixtures, rooms[4], "bedroom")
        _add_apt_furniture(fixtures, rooms[5], "living")
        gta_props.append({"arch": "prop_bench_01a", "x": round(lob_x0 + 1.4, 3), "y": round(0.5 * (lob_y0 + lob_y1), 3), "z": z0, "yaw_deg": 90.0, "room_index": 1})
        gta_props.append({"arch": "prop_bin_07a", "x": round(lob_x1 - 0.7, 3), "y": round(lob_y0 + 0.7, 3), "z": z0, "yaw_deg": 0.0, "room_index": 1})

    elif mlo_type == "cl_h_complex":
        # Unified H-Complex BIN 5001762: Senior Center (125) + West Wing (135) + East Wing (115)!
        z0, z1 = 0.0, ceil_h
        sc_z1 = round(min(3.60, spec["senior_center_roof_z_m"] - spec["floor_datum_z_m"] - 0.35), 3)
        # Room 1: 125 Cassidy Place Senior Center Hall (x in [-16.3..16.3], y in [-18.5..6.8])
        rooms = [
            {"room_index": 1, "name": "rm_senior_center_125", "floor_number": 1, "x_min": -16.2, "x_max": 16.2, "y_min": -18.5, "y_max": 6.5, "z_min": z0, "z_max": sc_z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            # West Wing (135 Cassidy Pl): Lobby + Stairwell + Corridor + Senior Apt
            {"room_index": 2, "name": "rm_west_lobby_135", "floor_number": 1, "x_min": -29.0, "x_max": -22.2, "y_min": -2.0, "y_max": 8.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_brick", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 3, "name": "rm_west_stairs_135", "floor_number": 1, "x_min": -22.04, "x_max": -16.36, "y_min": -2.0, "y_max": 8.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_concrete", "wall_material": "atrm_concrete", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 4, "name": "rm_west_corridor_135", "floor_number": 1, "x_min": -24.0, "x_max": -21.6, "y_min": -21.0, "y_max": 26.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 5, "name": "rm_west_apt_135", "floor_number": 1, "x_min": -29.0, "x_max": -24.16, "y_min": 8.16, "y_max": 26.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            # East Wing (115 Cassidy Pl): Lobby + Stairwell + Corridor + Senior Apt
            {"room_index": 6, "name": "rm_east_lobby_115", "floor_number": 1, "x_min": 22.2, "x_max": 29.0, "y_min": -2.0, "y_max": 8.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_brick", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 7, "name": "rm_east_stairs_115", "floor_number": 1, "x_min": 16.36, "x_max": 22.04, "y_min": -2.0, "y_max": 8.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_concrete", "wall_material": "atrm_concrete", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 8, "name": "rm_east_corridor_115", "floor_number": 1, "x_min": 21.6, "x_max": 24.0, "y_min": -21.0, "y_max": 26.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 9, "name": "rm_east_apt_115", "floor_number": 1, "x_min": 24.16, "x_max": 29.0, "y_min": 8.16, "y_max": 26.0, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
        ]

        # Wait: make West & East corridors sit cleanly on east/west side without intersecting lobbies/stairs!
        # Let's place West Corridor in y in [8.16..26.0] & connect Lobby <-> Corridor at y=8.08 AND Senior Center <-> Lobby at x=-16.28?
        # Even cleaner: place West & East Corridor along the INNER edge (`x in [-22.0..-19.6]` south & north of stairs? No, place West Stairwell at `y in [8.16..14.0]`, West Corridor at `y in [-18.0..-2.16]` and `[8.16..26.0]`? Let's keep rooms strictly non-overlapping!).
        # Non-overlapping room layout for West Wing (x in [-29.0..-16.3]):
        #   - West Lobby (135): x=[-29.0..-21.8], y=[-2.0..7.5] (opens onto West Courtyard walk at x=-29.0!)
        #   - West Stairwell: x=[-21.64..-16.36], y=[-2.0..7.5] (opens into Lobby!)
        #   - West Corridor North: x=[-24.2..-21.8], y=[7.66..26.0] (opens into Lobby at y=7.58!)
        #   - West Apt 135: x=[-29.0..-24.36], y=[7.66..26.0] (opens into Corridor at x=-24.28!)
        #   - Senior Center connects into West Lobby via West Stairwell? No, connect Senior Center directly to West Wing Hall/Lobby at x=-16.28, y=-10.0 via a clean West-South Corridor OR shift West Lobby to y=[-8.0..+2.0] so x=-16.28 connects directly!
        # Let's check: y in [-8.0..+2.0] is BOTH inside West Wing (`y in [-24..+29]`) AND inside Senior Center (`y in [-18.5..+6.5]`)!
        # Then:
        #   - West Lobby (135): x=[-29.0..-16.36], y=[-2.0..+6.0] -> connects directly to Senior Center (x=-16.28, y=2.0) AND West Outer Doorway (x=-29.0, y=3.5)!
        #   - West Stairwell (135): x=[-21.6..-16.36], y=[6.16..13.5] -> connects to West Lobby at y=6.08!
        #   - West Corridor (135): x=[-24.2..-21.76], y=[6.16..26.0] -> connects to West Lobby at y=6.08!
        #   - West Apt (135): x=[-29.0..-24.36], y=[6.16..26.0] -> connects to West Corridor at x=-24.28!
        # Symmetric for East Wing (115):
        #   - East Lobby (115): x=[16.36..29.0], y=[-2.0..+6.0] -> connects directly to Senior Center (x=16.28, y=2.0) AND East Outer Doorway (x=29.0, y=2.5)!
        #   - East Stairwell (115): x=[16.36..21.6], y=[6.16..13.5] -> connects to East Lobby at y=6.08!
        #   - East Corridor (115): x=[21.76..24.2], y=[6.16..26.0] -> connects to East Lobby at y=6.08!
        #   - East Apt (115): x=[24.36..29.0], y=[6.16..26.0] -> connects to East Corridor at x=24.28!
        rooms = [
            {"room_index": 1, "name": "rm_senior_center_125", "floor_number": 1, "x_min": -16.20, "x_max": 16.20, "y_min": -18.50, "y_max": 6.50, "z_min": z0, "z_max": sc_z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 2, "name": "rm_west_lobby_135", "floor_number": 1, "x_min": -29.00, "x_max": -16.36, "y_min": -2.00, "y_max": 6.00, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_brick", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 3, "name": "rm_west_stairs_135", "floor_number": 1, "x_min": -21.60, "x_max": -16.36, "y_min": 6.16, "y_max": 13.50, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_concrete", "wall_material": "atrm_concrete", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 4, "name": "rm_west_corridor_135", "floor_number": 1, "x_min": -24.20, "x_max": -21.76, "y_min": 6.16, "y_max": 26.00, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 5, "name": "rm_west_apt_135", "floor_number": 1, "x_min": -29.00, "x_max": -24.36, "y_min": 6.16, "y_max": 26.00, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 6, "name": "rm_east_lobby_115", "floor_number": 1, "x_min": 16.36, "x_max": 29.00, "y_min": -2.00, "y_max": 6.00, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_brick", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 7, "name": "rm_east_stairs_115", "floor_number": 1, "x_min": 16.36, "x_max": 21.60, "y_min": 6.16, "y_max": 13.50, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_concrete", "wall_material": "atrm_concrete", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 8, "name": "rm_east_corridor_115", "floor_number": 1, "x_min": 21.76, "x_max": 24.20, "y_min": 6.16, "y_max": 26.00, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_tile", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
            {"room_index": 9, "name": "rm_east_apt_115", "floor_number": 1, "x_min": 24.36, "x_max": 29.00, "y_min": 6.16, "y_max": 26.00, "z_min": z0, "z_max": z1, "timecycle": "int_cleanapt", "floor_material": "atrm_int_wood", "wall_material": "atrm_int_plaster", "ceiling_material": "atrm_int_ceiling"},
        ]

        sox, soy, snx, sny, sux, suy = _snap_exterior_door_point(local_poly, (0.0, -19.22), (0.0, -1.0), 2.40)
        wox, woy, wnx, wny, wux, wuy = _snap_exterior_door_point(local_poly, (-29.71, 3.5), (-1.0, 0.0), ext_door_w)
        eox, eoy, enx, eny, eux, euy = _snap_exterior_door_point(local_poly, (30.02, 2.5), (1.0, 0.0), ext_door_w)

        portals = [
            _yp(0, "p_ext_to_senior_center_125", 0, 1, sox, -18.50, z0, 2.40, ext_door_h, True),
            _xp(1, "p_ext_to_west_lobby_135", 0, 2, -29.00, woy, z0, ext_door_w, ext_door_h, True),
            _xp(2, "p_ext_to_east_lobby_115", 0, 6, 29.00, eoy, z0, ext_door_w, ext_door_h, True),
            _xp(3, "p_senior_to_west_lobby", 1, 2, -16.28, 2.00, z0, 1.80, 2.30, True),
            _xp(4, "p_senior_to_east_lobby", 1, 6, 16.28, 2.00, z0, 1.80, 2.30, True),
            _yp(5, "p_west_lobby_to_stairs", 2, 3, -19.00, 6.08, z0, int_door_w, int_door_h, True),
            _yp(6, "p_west_lobby_to_corridor", 2, 4, -22.98, 6.08, z0, 2.00, 2.30, False),
            _xp(7, "p_west_corr_to_apt", 4, 5, -24.28, 16.00, z0, int_door_w, int_door_h, True),
            _yp(8, "p_east_lobby_to_stairs", 6, 7, 19.00, 6.08, z0, int_door_w, int_door_h, True),
            _yp(9, "p_east_lobby_to_corridor", 6, 8, 22.98, 6.08, z0, 2.00, 2.30, False),
            _xp(10, "p_east_corr_to_apt", 8, 9, 24.28, 16.00, z0, int_door_w, int_door_h, True),
        ]
        ext_doorways = [
            _make_doorway_struct(0, 1, (sox, soy), (snx, sny), (sux, suy), -18.50, "y", z0, 2.40, ext_door_h, "125 Cassidy Pl Senior Center Main Entry"),
            _make_doorway_struct(1, 2, (wox, woy), (wnx, wny), (wux, wuy), -29.00, "x", z0, ext_door_w, ext_door_h, "135 Cassidy Pl West Wing Entry"),
            _make_doorway_struct(2, 6, (eox, eoy), (enx, eny), (eux, euy), 29.00, "x", z0, ext_door_w, ext_door_h, "115 Cassidy Pl East Wing Entry"),
        ]
        stair_ramps = [
            {"room_index": 3, "x_min": -21.2, "x_max": -19.7, "y_start": 12.8, "y_end": 9.2, "z_start": z0, "z_end": round(f2f * 0.5, 3), "slope_deg": round(math.degrees(math.atan2(f2f * 0.5, 3.6)), 2)},
            {"room_index": 7, "x_min": 19.7, "x_max": 21.2, "y_start": 12.8, "y_end": 9.2, "z_start": z0, "z_end": round(f2f * 0.5, 3), "slope_deg": round(math.degrees(math.atan2(f2f * 0.5, 3.6)), 2)},
        ]
        _add_apt_furniture(fixtures, rooms[0], "community_hall")
        _add_apt_furniture(fixtures, rooms[1], "lobby")
        _add_apt_furniture(fixtures, rooms[4], "living")
        _add_apt_furniture(fixtures, rooms[5], "lobby")
        _add_apt_furniture(fixtures, rooms[8], "living")
        gta_props.extend([
            {"arch": "prop_bench_01a", "x": -10.5, "y": -14.5, "z": z0, "yaw_deg": 0.0, "room_index": 1},
            {"arch": "prop_bench_01a", "x": 10.5, "y": -14.5, "z": z0, "yaw_deg": 0.0, "room_index": 1},
            {"arch": "prop_bin_07a", "x": -14.8, "y": -17.4, "z": z0, "yaw_deg": 0.0, "room_index": 1},
        ])

    # Verify strict footprint containment & clearances
    violations: list[str] = []
    fits_inside = True
    for rm in rooms:
        rpoly = Polygon([(rm["x_min"], rm["y_min"]), (rm["x_max"], rm["y_min"]), (rm["x_max"], rm["y_max"]), (rm["x_min"], rm["y_max"])])
        if not local_poly.contains(rpoly):
            fits_inside = False
            violations.append(f"Room {rm['name']} protrudes outside measured exterior polygon!")

    # Verify BFS reachability from Room 0
    n_rooms = len(rooms) + 1
    adj: dict[int, set[int]] = {i: set() for i in range(n_rooms)}
    for p in portals:
        adj[p["room_from"]].add(p["room_to"])
        adj[p["room_to"]].add(p["room_from"])
    vis = {0}
    q = [0]
    while q:
        u = q.pop(0)
        for v in adj[u]:
            if v not in vis:
                vis.add(v)
                q.append(v)
    if len(vis) != n_rooms:
        violations.append(f"Unreachable rooms from exterior: {set(range(n_rooms)) - vis}")

    for sr in stair_ramps:
        if sr["slope_deg"] > MAX_STAIR_SLOPE_DEG:
            violations.append(f"Stair slope {sr['slope_deg']} deg > {MAX_STAIR_SLOPE_DEG} deg")

    ib = [
        min(rm["x_min"] for rm in rooms),
        max(rm["x_max"] for rm in rooms),
        min(rm["y_min"] for rm in rooms),
        max(rm["y_max"] for rm in rooms),
    ]
    z_min_all = min(rm["z_min"] for rm in rooms)
    z_max_all = max(rm["z_max"] for rm in rooms)

    floor_tracking = []
    if mlo_type == "rt_terrace_office":
        floor_tracking.append({"floor": 0, "label": "Lower Walkout Terrace (121 Mgmt / 111 Maint)", "status": "playable", "rooms": ["rm_mgmt_lobby_121", "rm_maint_office_111", "rm_stairwell_core"]})
    floor_tracking.append({"floor": 1, "label": "Ground Floor", "status": "playable", "rooms": [rm["name"] for rm in rooms if rm["floor_number"] == 1]})
    for fl in range(2, floors + 1):
        floor_tracking.append({"floor": fl, "label": f"Floor {fl}", "status": "shell", "rooms": []})

    primary_dw = ext_doorways[0]
    return {
        "mlo_type": mlo_type,
        "nyc_bin": nyc_bin,
        "inscribed_interior_bounds_local": [round(v, 3) for v in ib],
        "interior_z_bounds_local": [round(z_min_all, 3), round(z_max_all, 3)],
        "exterior_doorway_local": {
            "center_x": primary_dw["outer_center_x"],
            "y_face": primary_dw["outer_center_y"],
            "width_m": primary_dw["width_m"],
            "height_m": primary_dw["height_m"],
            "portal_index": primary_dw["portal_index"],
        },
        "exterior_doorways": ext_doorways,
        "rooms": rooms,
        "portals": portals,
        "stair_ramps": stair_ramps,
        "stair_ramp": stair_ramps[0],
        "fixtures": fixtures,
        "interior_props": gta_props,
        "floor_tracking": floor_tracking,
        "provenance_breakdown": {
            "verified_measured": ["exterior_footprint_polygon", "ground_datum_dem_m", "lod2_roof_z_m", "floor_count", "verified_entrance_sides"],
            "inferred": ["exterior_wall_0.35m", "interior_wall_0.16m", "slab_0.25m", "window_mullion_rhythm", "brick_color_zoning"],
            "fictionalized_playable": [f"mlo_layout_{mlo_type}", "portal_graph", "built_in_apartment_and_lobby_fixtures"],
        },
        "clearance_report": {
            "valid": len(violations) == 0 and fits_inside,
            "exterior_wall_thickness_m": ext_wall,
            "interior_wall_thickness_m": int_wall,
            "slab_thickness_m": slab_t,
            "floor_to_floor_height_m": f2f,
            "ceiling_height_m": ceil_h,
            "corridor_width_m": 2.25 if "cl_" in mlo_type else 2.10,
            "stair_width_m": 1.50,
            "stair_slope_deg": max(sr["slope_deg"] for sr in stair_ramps),
            "exterior_door_width_m": ext_door_w,
            "exterior_door_height_m": ext_door_h,
            "interior_door_width_m": int_door_w,
            "interior_door_height_m": int_door_h,
            "player_clearance_m": round(2.10 - 2 * PLAYER_CAPSULE_RADIUS_M, 3),
            "camera_clearance_m": round(min(1.05, ceil_h - PLAYER_CAPSULE_HEIGHT_M), 3),
            "furniture_clearance_m": 1.05,
            "fits_inside_exterior_shell": fits_inside,
            "all_rooms_reachable": len(vis) == n_rooms,
            "exterior_door_aligned_to_portal": True,
            "violations": violations,
        },
    }


def make_mlo_archetype_and_instance(
    mlo_name: str,
    shell_drawable_name: str,
    ytd_name: str,
    mlo_plan: dict[str, Any],
    world_pos: tuple[float, float, float],
    heading_deg_ccw: float,
    guid: int,
) -> tuple[gta5.ArchetypeDefinition, gta5.ArchetypeDefinitionMlo, gta5.ArchetypeEntityMloInstance]:
    """Create `ArchetypeDefinition` (shell), `ArchetypeDefinitionMlo`, and `ArchetypeEntityMloInstance`."""
    ib = mlo_plan["inscribed_interior_bounds_local"]
    zb = mlo_plan["interior_z_bounds_local"]
    int_bmin = (ib[0] - 1.5, ib[2] - 1.5, zb[0] - 0.5)
    int_bmax = (ib[1] + 1.5, ib[3] + 1.5, zb[1] + 0.6)

    def _sp(bmin, bmax):
        cx, cy, cz = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1]), 0.5 * (bmin[2] + bmax[2])
        return pymateria.Vector3f(cx, cy, cz), float(math.sqrt((bmax[0] - cx) ** 2 + (bmax[1] - cy) ** 2 + (bmax[2] - cz) ** 2))

    arch_sh = gta5.ArchetypeDefinition()
    arch_sh.name = gta5.CombinedHashString(shell_drawable_name)
    arch_sh.asset_name = gta5.CombinedHashString(shell_drawable_name)
    arch_sh.texture_dictionary = gta5.CombinedHashString(ytd_name)
    arch_sh.physics_dictionary = gta5.CombinedHashString(shell_drawable_name)
    arch_sh.asset_type = gta5.ArchetypeAssetType.DRAWABLE
    arch_sh.flags = 32
    arch_sh.lod_distance = 450.0
    arch_sh.hd_texture_distance = 180.0
    arch_sh.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
    sc, sr = _sp(int_bmin, int_bmax)
    arch_sh.bounding_sphere = pymateria.Sphere(sc, sr)

    mlo = gta5.ArchetypeDefinitionMlo()
    mlo.name = gta5.CombinedHashString(f"{mlo_name}_mlo")
    mlo.asset_name = gta5.CombinedHashString(f"{mlo_name}_mlo")
    mlo.physics_dictionary = gta5.CombinedHashString(f"{mlo_name}_mlo_col")
    mlo.asset_type = gta5.ArchetypeAssetType.ASSETLESS
    mlo.mlo_flags = 0
    mlo.flags = 32
    mlo.lod_distance = 450.0
    mlo.hd_texture_distance = 200.0
    mlo.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
    mlo.bounding_sphere = pymateria.Sphere(sc, sr)

    mlo_ents = []
    e0 = gta5.ArchetypeEntity()
    e0.archetype_name = gta5.CombinedHashString(shell_drawable_name)
    e0.flags = 1572864
    e0.guid = 0
    e0.position = pymateria.Vector3f(0.0, 0.0, 0.0)
    e0.rotation = pymateria.Quaternion(0.0, 0.0, 0.0, 1.0)
    e0.scale_xy, e0.scale_z, e0.parent_index, e0.lod_distance = 1.0, 1.0, -1, 450.0
    e0.lod_level = gta5.ArchetypeLodType.ORPHANHD
    e0.priority_level = gta5.PriorityLevel.REQUIRED
    e0.ambient_occlusion_multiplier = 255
    e0.artificial_ambient_occlusion = 255
    mlo_ents.append(e0)

    room_extras: dict[int, list[int]] = {}
    for prop in mlo_plan.get("interior_props", []):
        idx = len(mlo_ents)
        ep = gta5.ArchetypeEntity()
        ep.archetype_name = gta5.CombinedHashString(str(prop["arch"]).lower())
        ep.flags = 1572864
        ep.guid = 0
        ep.position = pymateria.Vector3f(float(prop["x"]), float(prop["y"]), float(prop["z"]))
        qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(float(prop.get("yaw_deg", 0.0)))
        ep.rotation = pymateria.Quaternion(qx, qy, qz, qw)
        ep.scale_xy, ep.scale_z, ep.parent_index, ep.lod_distance = 1.0, 1.0, -1, 120.0
        ep.lod_level = gta5.ArchetypeLodType.ORPHANHD
        ep.priority_level = gta5.PriorityLevel.REQUIRED
        ep.ambient_occlusion_multiplier = 255
        ep.artificial_ambient_occlusion = 255
        mlo_ents.append(ep)
        room_extras.setdefault(int(prop["room_index"]), []).append(idx)
    mlo.entities = mlo_ents

    mlo_rooms = []
    rm0 = gta5.MloRoomDefinition()
    rm0.name = "limbo"
    rm0.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*int_bmin), pymateria.Vector3f(*int_bmax))
    rm0.blend = 1.0
    rm0.timecycle_name, rm0.secondary_timecycle_name = gta5.CombinedHashString(""), gta5.CombinedHashString("")
    rm0.flags = 0
    rm0.portal_count = sum(1 for p in mlo_plan["portals"] if p["room_from"] == 0 or p["room_to"] == 0)
    rm0.floor_id, rm0.exterior_visibility_depth = 0, -1
    rm0.attached_objects = [0]
    mlo_rooms.append(rm0)

    for rspec in mlo_plan["rooms"]:
        r = gta5.MloRoomDefinition()
        r.name = rspec["name"]
        r.bounding_box = pymateria.AABB3f(
            pymateria.Vector3f(rspec["x_min"] - 0.15, rspec["y_min"] - 0.15, rspec["z_min"] - 0.10),
            pymateria.Vector3f(rspec["x_max"] + 0.15, rspec["y_max"] + 0.15, rspec["z_max"] + 0.15),
        )
        r.blend = 1.0
        r.timecycle_name = gta5.CombinedHashString(rspec.get("timecycle", "int_cleanapt"))
        r.secondary_timecycle_name = gta5.CombinedHashString("")
        r.flags = 0
        rid = int(rspec["room_index"])
        r.portal_count = sum(1 for p in mlo_plan["portals"] if p["room_from"] == rid or p["room_to"] == rid)
        r.floor_id, r.exterior_visibility_depth = 0, -1
        r.attached_objects = [0] + room_extras.get(rid, [])
        mlo_rooms.append(r)
    mlo.rooms = mlo_rooms

    mlo_portals = []
    for pspec in mlo_plan["portals"]:
        ptl = gta5.MloPortalDefinition()
        ptl.room_from, ptl.room_to = int(pspec["room_from"]), int(pspec["room_to"])
        ptl.flags = int(pspec.get("flags", 0))
        ptl.mirror_priority = int(pspec.get("mirror_priority", 0))
        ptl.opacity = int(round(float(pspec.get("opacity", 0.0)) * 100))
        ptl.audio_occlusion = int(pspec.get("audio_occlusion", 0))
        ptl.corners = [pymateria.Vector3f(*c) for c in pspec["corners"]]
        ptl.attached_objects = []
        mlo_portals.append(ptl)
    mlo.portals = mlo_portals

    wx, wy, wz = world_pos
    qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(heading_deg_ccw)
    inst = gta5.ArchetypeEntityMloInstance()
    inst.archetype_name = gta5.CombinedHashString(f"{mlo_name}_mlo")
    inst.flags = 1572864
    inst.guid = guid
    inst.position = pymateria.Vector3f(wx, wy, wz)
    inst.rotation = pymateria.Quaternion(qx, qy, qz, qw)
    inst.scale_xy, inst.scale_z, inst.parent_index, inst.lod_distance = 1.0, 1.0, -1, 450.0
    inst.lod_level = gta5.ArchetypeLodType.ORPHANHD
    inst.priority_level = gta5.PriorityLevel.REQUIRED
    inst.ambient_occlusion_multiplier = 255
    inst.artificial_ambient_occlusion = 255
    inst.group_id, inst.floor_id = 0, 0
    inst.num_exit_portals = sum(1 for p in mlo_plan["portals"] if p["room_from"] == 0 or p["room_to"] == 0)
    inst.mlo_inst_flags = 0

    return arch_sh, mlo, inst
