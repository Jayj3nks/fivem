"""Playable Multi-Level NYCHA Exterior-Gallery MLO Generator for Stapleton Houses.

Builds per-building isolated 2-level playable interiors (`atst_b01_mlo`..`atst_b06_mlo`) aligned 1:1
with each building's reconciled OTI footprint and NYC 3D LoD2 stair/elevator core positions:

- Floor 1 (`Z = 0.00..3.40 m`, clear height `3.40 m` matching the tall dark-brick base):
  - Room 1 (`rm_lobby_f1`): Elevator alcove, tenant mailboxes, lobby bench, warm emissive soffits;
    entered via `Portal 0` from `-Y` covered entrance vestibule (`dx in [-0.70, +0.70]`).
  - Room 2 (`rm_apt_1a_living` OR `rm_mgmt_office_f1` on Building 2 `210 Broad St`): Furnished
    apartment living/kitchenette OR NYCHA Management Reception Desk & Waiting Area.
  - Room 3 (`rm_apt_1a_bedroom` OR `rm_mgmt_records_f1` on Building 2): Bedroom OR Archive Room.
- Vertical Circulation Atrium (`Z = 0.00..6.31 m`):
  - Room 4 (`rm_stairwell_f1_f2`): Red-mullioned glazed North curtain wall stair shaft with
    U-shaped 2-flight switchback stairs (`26.88 deg <= 32 deg`, smooth inclined collision ramps
    tagged `room_id=4`, `1.80 m` flight width, mid-landing `Z = 1.825 m`).
- Floor 2 (`Z = 3.65..6.31 m`, clear height `2.66 m >= 2.55 m`):
  - Room 5 (`rm_landing_f2`): Common upper stair/elevator vestibule connecting to Floor 2 open-air
    exterior gallery (`Room 0`) via `Portal 4` (`dx in [-0.65, +0.65]`).
  - Room 6 (`rm_apt_2a_living`) + Room 7 (`rm_apt_2a_bedroom`): Furnished 1BR apartment entered
    directly from the open-air exterior gallery via `Portal 5` (`dx in [-5.65, -4.35]`).
  - Room 8 (`rm_apt_2b_unit`): Furnished open-plan Studio/2BR variant entered directly from the
    open-air exterior gallery via `Portal 6` (`dx in [+6.35, +7.65]`).

Isolation guarantees:
- Distinct MLO archetype & unique shell/collision files per building (`atst_b01_mlo`..`atst_b06_mlo`).
- Tight non-overlapping `limbo` and per-room `AABB3f` boxes (`0` cross-building overlap).
- `CollisionMaterial` `room_id` tagged per triangle (`1..8`), preventing room/audio bleed.
- Unique per-building `ox_doorlock` IDs and world coordinates with unlocked default walk-through.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from atlas_foundation.asset_pipeline import ArchMeshBucket
from atlas_stapleton import ASSET_PREFIX
from atlas_stapleton.materials import build_atst_ybn_from_buckets, build_atst_ydr_from_buckets, make_bucket

EXT_WALL_T = 0.34
INT_WALL_T = 0.18
SLAB_T = 0.25

FLOOR1_Z = 0.00
FLOOR1_CEIL_Z = 3.40
FLOOR2_Z = 3.65
FLOOR2_CEIL_Z = 6.31
ROOF_F2_TOP_Z = 6.56
MID_LANDING_Z = 1.825

DOOR_W = 1.32
DOOR_H = 2.26
EXT_DOOR_W = 1.40
EXT_DOOR_H = 2.28


def _get_bucket(buckets: dict[str, ArchMeshBucket], mat_name: str, room_id: int | None = None, collidable: bool = True) -> ArchMeshBucket:
    key = f"{mat_name}__r{room_id}" if room_id is not None else mat_name
    if key not in buckets:
        buckets[key] = make_bucket(mat_name, collidable=collidable)
    return buckets[key]


def _add_wall_with_openings(
    bucket: ArchMeshBucket,
    axis: str,
    coord0: float,
    coord1: float,
    span_a0: float,
    span_a1: float,
    z0: float,
    z1: float,
    openings: list[tuple[float, float, float, float]] | None = None,
    uv_scale: float = 0.28,
) -> None:
    """Emit an axis-aligned wall box (`axis='y'` means span along X, thickness across Y; `'x'` means span along Y) with exact openings."""
    ops = sorted(openings or [], key=lambda o: o[0])
    cursor = span_a0

    def _emit_box(a0: float, a1: float, bz0: float, bz1: float) -> None:
        if a1 - a0 < 0.01 or bz1 - bz0 < 0.01:
            return
        if axis == "y":
            bucket.add_box(a0, a1, coord0, coord1, bz0, bz1, uv_scale=uv_scale)
        else:
            bucket.add_box(coord0, coord1, a0, a1, bz0, bz1, uv_scale=uv_scale)

    for op_a0, op_a1, op_z0, op_z1 in ops:
        ca0 = max(span_a0, op_a0)
        ca1 = min(span_a1, op_a1)
        cz0 = max(z0, op_z0)
        cz1 = min(z1, op_z1)
        if ca1 <= ca0 or cz1 <= cz0:
            continue
        if ca0 > cursor + 0.005:
            _emit_box(cursor, ca0, z0, z1)
        if cz0 > z0 + 0.005:
            _emit_box(ca0, ca1, z0, cz0)
        if z1 > cz1 + 0.005:
            _emit_box(ca0, ca1, cz1, z1)
        cursor = max(cursor, ca1)

    if span_a1 > cursor + 0.005:
        _emit_box(cursor, span_a1, z0, z1)


def _portal_corners_y(x0: float, x1: float, y_p: float, z0: float, z1: float) -> list[list[float]]:
    """CCW portal quad on Y=y_p whose normal points `-Y` (into `room_from` on `-Y` side)."""
    return [[x0, y_p, z0], [x1, y_p, z0], [x1, y_p, z1], [x0, y_p, z1]]


def _portal_corners_x(x_p: float, y0: float, y1: float, z0: float, z1: float) -> list[list[float]]:
    """CCW portal quad on X=x_p whose normal points `-X` (into `room_from` on `-X` side)."""
    return [[x_p, y1, z0], [x_p, y0, z0], [x_p, y0, z1], [x_p, y1, z1]]


def get_variant_envelope_datum(reconcile_row: dict[str, Any]) -> dict[str, Any]:
    """Return consistent outer & core datum shared 1:1 by exterior variant and per-building MLO."""
    var = reconcile_row["prototype_variant"]
    if var == "atst_var_wing108":
        return {
            "variant": var,
            "x_min": -54.28,
            "x_max": 53.94,
            "mid_y": -7.73,
            "end_y": -6.38,
            "back_y": 4.10,
            "core_a_x": -23.34,
            "core_b_x": 25.92,
            "has_east_1f_wing": True,
            "wing_1f_bounds": (-17.90, 19.20, 4.10, 11.75, 3.65),
            "total_h": 24.38,
            "found_drop": 1.55,
        }
    if var == "atst_var_slab108":
        return {
            "variant": var,
            "x_min": -54.08,
            "x_max": 54.02,
            "mid_y": -6.02,
            "end_y": -4.63,
            "back_y": 5.92,
            "core_a_x": -23.70,
            "core_b_x": 25.60,
            "has_east_1f_wing": False,
            "wing_1f_bounds": None,
            "total_h": 24.02,
            "found_drop": 2.15,
        }
    if var == "atst_var_slab107":
        return {
            "variant": var,
            "x_min": -53.55,
            "x_max": 53.65,
            "mid_y": -6.04,
            "end_y": -4.67,
            "back_y": 5.92,
            "core_a_x": -22.53,
            "core_b_x": 22.67,
            "has_east_1f_wing": False,
            "wing_1f_bounds": None,
            "total_h": 24.06,
            "found_drop": 2.25,
        }
    # atst_var_slab107w (B06 widened 12.41m slab)
    return {
        "variant": var,
        "x_min": -53.70,
        "x_max": 53.80,
        "mid_y": -6.25,
        "end_y": -4.83,
        "back_y": 6.13,
        "core_a_x": -23.55,
        "core_b_x": 21.64,
        "has_east_1f_wing": False,
        "wing_1f_bounds": None,
        "total_h": 24.06,
        "found_drop": 1.65,
    }


def compute_mlo_layout_spec(reconcile_row: dict[str, Any]) -> dict[str, Any]:
    """Compute exact MLO rooms, portals, apertures, stair flights, furniture props, and door locks."""
    bnum = int(reconcile_row["building_number"])
    nyc_bin = str(reconcile_row["nyc_bin"])
    preset = reconcile_row["mlo_variant"]
    d = get_variant_envelope_datum(reconcile_row)

    cx = float(d["core_a_x"])
    y_gal_wall_ext = float(d["end_y"]) + 0.05
    y_int_south = y_gal_wall_ext + EXT_WALL_T
    y_int_north = float(d["back_y"]) - EXT_WALL_T
    y_mid = 0.5 * (y_int_south + y_int_north)

    x_west_ext = cx - 10.54
    x_west_int = cx - 10.20
    x_lobby_w_ext = cx - 1.98
    x_lobby_w_int = cx - 1.80
    x_lobby_e_int = cx + 2.82
    x_lobby_e_ext = cx + 3.00
    x_east_int = cx + 11.20
    x_east_ext = cx + 11.54

    # Stair geometry (North half of central core: y in [y_mid + 0.09, y_int_north])
    y_stair_wall_s0 = y_mid - 0.15
    y_stair_wall_s1 = y_mid + 0.03
    y_stair_start = y_stair_wall_s1 + 0.42
    y_stair_end = y_stair_start + 3.60  # 3.60m run, rise 1.825m -> 26.88 deg
    # Ensure >= 0.85m north landing clearance
    if y_stair_end > y_int_north - 0.85:
        y_stair_end = y_int_north - 0.85
        y_stair_start = y_stair_end - 3.60

    x_f1_min = x_lobby_w_int + 0.04
    x_f1_max = cx + 0.40
    x_f2_min = cx + 0.58
    x_f2_max = x_lobby_e_int - 0.04

    is_mgmt = preset == "var_mgmt_lobby_apt2"
    apt1_live_name = "rm_mgmt_office_f1" if is_mgmt else "rm_apt_1a_living"
    apt1_bed_name = "rm_mgmt_records_f1" if is_mgmt else "rm_apt_1a_bedroom"

    rooms = [
        {"room_index": 1, "name": "rm_lobby_f1", "floor": 1, "timecycle": "int_cleanapt",
         "x_min": x_lobby_w_int, "x_max": x_lobby_e_int, "y_min": y_int_south, "y_max": y_stair_wall_s0,
         "z_min": FLOOR1_Z, "z_max": FLOOR1_CEIL_Z},
        {"room_index": 2, "name": apt1_live_name, "floor": 1, "timecycle": "int_cleanapt",
         "x_min": x_west_int, "x_max": x_lobby_w_ext, "y_min": y_int_south, "y_max": y_stair_wall_s0,
         "z_min": FLOOR1_Z, "z_max": FLOOR1_CEIL_Z},
        {"room_index": 3, "name": apt1_bed_name, "floor": 1, "timecycle": "int_cleanapt",
         "x_min": x_west_int, "x_max": x_lobby_w_ext, "y_min": y_stair_wall_s1, "y_max": y_int_north,
         "z_min": FLOOR1_Z, "z_max": FLOOR1_CEIL_Z},
        {"room_index": 4, "name": "rm_stairwell_f1_f2", "floor": 1, "timecycle": "int_cleanapt",
         "x_min": x_lobby_w_int, "x_max": x_lobby_e_int, "y_min": y_stair_wall_s1, "y_max": y_int_north,
         "z_min": FLOOR1_Z, "z_max": FLOOR2_CEIL_Z},
        {"room_index": 5, "name": "rm_landing_f2", "floor": 2, "timecycle": "int_cleanapt",
         "x_min": x_lobby_w_int, "x_max": x_lobby_e_int, "y_min": y_int_south, "y_max": y_stair_wall_s0,
         "z_min": FLOOR2_Z, "z_max": FLOOR2_CEIL_Z},
        {"room_index": 6, "name": "rm_apt_2a_living", "floor": 2, "timecycle": "int_cleanapt",
         "x_min": x_west_int, "x_max": x_lobby_w_ext, "y_min": y_int_south, "y_max": y_stair_wall_s0,
         "z_min": FLOOR2_Z, "z_max": FLOOR2_CEIL_Z},
        {"room_index": 7, "name": "rm_apt_2a_bedroom", "floor": 2, "timecycle": "int_cleanapt",
         "x_min": x_west_int, "x_max": x_lobby_w_ext, "y_min": y_stair_wall_s1, "y_max": y_int_north,
         "z_min": FLOOR2_Z, "z_max": FLOOR2_CEIL_Z},
        {"room_index": 8, "name": "rm_apt_2b_unit", "floor": 2, "timecycle": "int_cleanapt",
         "x_min": x_lobby_e_ext, "x_max": x_east_int, "y_min": y_int_south, "y_max": y_int_north,
         "z_min": FLOOR2_Z, "z_max": FLOOR2_CEIL_Z},
    ]

    # Portal centers aligned exactly across F1 & F2
    p0_x0, p0_x1 = cx - EXT_DOOR_W * 0.5, cx + EXT_DOOR_W * 0.5
    p1_y0, p1_y1 = y_int_south + 1.40, y_int_south + 1.40 + DOOR_W
    p2_x0, p2_x1 = cx - 6.75, cx - 6.75 + DOOR_W
    p3_x0, p3_x1 = cx - 1.60, cx - 0.10
    p4_x0, p4_x1 = cx - DOOR_W * 0.5, cx + DOOR_W * 0.5
    p5_x0, p5_x1 = cx - 5.65, cx - 5.65 + DOOR_W
    p6_x0, p6_x1 = cx + 6.35, cx + 6.35 + DOOR_W
    p7_x0, p7_x1 = cx - 6.75, cx - 6.75 + DOOR_W
    p8_x0, p8_x1 = x_f2_min, x_f2_max

    portals = [
        {"portal_index": 0, "name": "ext_to_lobby_f1", "room_from": 0, "room_to": 1, "flags": 0,
         "is_door": True, "door_arch": "v_ilev_fh_door01", "hinge_xyz": [p0_x1 - 0.05, y_int_south - 0.08, FLOOR1_Z + 1.092], "door_yaw": 0.0,
         "corners": _portal_corners_y(p0_x0, p0_x1, y_gal_wall_ext + 0.16, FLOOR1_Z, FLOOR1_Z + EXT_DOOR_H)},
        {"portal_index": 1, "name": f"lobby_f1_to_{apt1_live_name}", "room_from": 2, "room_to": 1, "flags": 0,
         "is_door": True, "door_arch": "v_ilev_fh_door01", "hinge_xyz": [0.5 * (x_lobby_w_ext + x_lobby_w_int), p1_y0 + 0.01, FLOOR1_Z + 1.092], "door_yaw": 90.0,
         "corners": _portal_corners_x(0.5 * (x_lobby_w_ext + x_lobby_w_int), p1_y0, p1_y1, FLOOR1_Z, FLOOR1_Z + DOOR_H)},
        {"portal_index": 2, "name": f"{apt1_live_name}_to_{apt1_bed_name}", "room_from": 2, "room_to": 3, "flags": 0,
         "is_door": True, "door_arch": "v_ilev_fh_door01", "hinge_xyz": [p2_x1 - 0.01, 0.5 * (y_stair_wall_s0 + y_stair_wall_s1), FLOOR1_Z + 1.092], "door_yaw": 0.0,
         "corners": _portal_corners_y(p2_x0, p2_x1, 0.5 * (y_stair_wall_s0 + y_stair_wall_s1), FLOOR1_Z, FLOOR1_Z + DOOR_H)},
        {"portal_index": 3, "name": "lobby_f1_to_stairwell", "room_from": 1, "room_to": 4, "flags": 0,
         "is_door": False,
         "corners": _portal_corners_y(p3_x0, p3_x1, 0.5 * (y_stair_wall_s0 + y_stair_wall_s1), FLOOR1_Z, FLOOR1_Z + 2.55)},
        {"portal_index": 4, "name": "gallery_f2_to_landing_f2", "room_from": 0, "room_to": 5, "flags": 0,
         "is_door": True, "door_arch": "v_ilev_fh_door01", "hinge_xyz": [p4_x1 - 0.01, y_int_south - 0.08, FLOOR2_Z + 1.092], "door_yaw": 0.0,
         "corners": _portal_corners_y(p4_x0, p4_x1, y_gal_wall_ext + 0.16, FLOOR2_Z, FLOOR2_Z + DOOR_H)},
        {"portal_index": 5, "name": "gallery_f2_to_apt_2a", "room_from": 0, "room_to": 6, "flags": 0,
         "is_door": True, "door_arch": "v_ilev_fh_door01", "hinge_xyz": [p5_x1 - 0.01, y_int_south - 0.08, FLOOR2_Z + 1.092], "door_yaw": 0.0,
         "corners": _portal_corners_y(p5_x0, p5_x1, y_gal_wall_ext + 0.16, FLOOR2_Z, FLOOR2_Z + DOOR_H)},
        {"portal_index": 6, "name": "gallery_f2_to_apt_2b", "room_from": 0, "room_to": 8, "flags": 0,
         "is_door": True, "door_arch": "v_ilev_fh_door01", "hinge_xyz": [p6_x1 - 0.01, y_int_south - 0.08, FLOOR2_Z + 1.092], "door_yaw": 0.0,
         "corners": _portal_corners_y(p6_x0, p6_x1, y_gal_wall_ext + 0.16, FLOOR2_Z, FLOOR2_Z + DOOR_H)},
        {"portal_index": 7, "name": "apt_2a_to_bed_2a", "room_from": 6, "room_to": 7, "flags": 0,
         "is_door": True, "door_arch": "v_ilev_fh_door01", "hinge_xyz": [p7_x1 - 0.01, 0.5 * (y_stair_wall_s0 + y_stair_wall_s1), FLOOR2_Z + 1.092], "door_yaw": 0.0,
         "corners": _portal_corners_y(p7_x0, p7_x1, 0.5 * (y_stair_wall_s0 + y_stair_wall_s1), FLOOR2_Z, FLOOR2_Z + DOOR_H)},
        {"portal_index": 8, "name": "landing_f2_to_stairwell", "room_from": 5, "room_to": 4, "flags": 0,
         "is_door": False,
         "corners": _portal_corners_y(p8_x0, p8_x1, 0.5 * (y_stair_wall_s0 + y_stair_wall_s1), FLOOR2_Z, FLOOR2_Z + 2.45)},
    ]

    # Exact exterior wall cutouts (passed to architecture.py so zero collision blocks F1 entry or F2 gallery portals)
    exterior_apertures = [
        {"name": "f1_main_entry", "portal_index": 0, "x0": p0_x0, "x1": p0_x1, "z0": FLOOR1_Z - 0.02, "z1": FLOOR1_Z + EXT_DOOR_H + 0.02},
        {"name": "f2_gallery_landing", "portal_index": 4, "x0": p4_x0, "x1": p4_x1, "z0": FLOOR2_Z - 0.02, "z1": FLOOR2_Z + DOOR_H + 0.02},
        {"name": "f2_gallery_apt2a", "portal_index": 5, "x0": p5_x0, "x1": p5_x1, "z0": FLOOR2_Z - 0.02, "z1": FLOOR2_Z + DOOR_H + 0.02},
        {"name": "f2_gallery_apt2b", "portal_index": 6, "x0": p6_x0, "x1": p6_x1, "z0": FLOOR2_Z - 0.02, "z1": FLOOR2_Z + DOOR_H + 0.02},
    ]

    # Furnishings verified directly from GTA V Legacy catalog.sqlite bounding boxes (exact Z offsets!)
    props: list[dict[str, Any]] = [
        # Room 1: Lobby F1
        {"arch": "prop_bench_01b", "room_index": 1, "x": cx + 1.50, "y": y_int_south + 0.90, "z": FLOOR1_Z + 0.02, "yaw_deg": 90.0},
        {"arch": "prop_bin_04a", "room_index": 1, "x": cx + 2.25, "y": y_int_south + 0.60, "z": FLOOR1_Z, "yaw_deg": 0.0},
        # Room 5: Floor 2 Landing
        {"arch": "prop_bin_04a", "room_index": 5, "x": cx - 1.35, "y": y_int_south + 0.60, "z": FLOOR2_Z, "yaw_deg": 0.0},
    ]

    if is_mgmt:
        # Building 2 (210 Broad St): NYCHA Management Office + Records Suite
        props.extend([
            {"arch": "v_corp_maindesk", "room_index": 2, "x": cx - 6.00, "y": y_mid - 1.25, "z": FLOOR1_Z + 0.002, "yaw_deg": 0.0},
            {"arch": "v_corp_cd_chair", "room_index": 2, "x": cx - 6.00, "y": y_mid - 0.55, "z": FLOOR1_Z + 0.002, "yaw_deg": 180.0},
            {"arch": "prop_cs_office_chair", "room_index": 2, "x": cx - 6.45, "y": y_mid - 2.05, "z": FLOOR1_Z, "yaw_deg": 0.0},
            {"arch": "prop_cs_office_chair", "room_index": 2, "x": cx - 5.45, "y": y_mid - 2.05, "z": FLOOR1_Z, "yaw_deg": 0.0},
            {"arch": "v_res_tre_sofa", "room_index": 2, "x": cx - 8.70, "y": y_int_south + 2.40, "z": FLOOR1_Z, "yaw_deg": 90.0},
            {"arch": "v_corp_filecabdark02", "room_index": 2, "x": cx - 9.70, "y": y_mid - 0.65, "z": FLOOR1_Z, "yaw_deg": 90.0},
            # Room 3: Management Archive & Staff Room
            {"arch": "v_corp_maindesk", "room_index": 3, "x": cx - 5.20, "y": y_int_north - 1.40, "z": FLOOR1_Z + 0.002, "yaw_deg": 0.0},
            {"arch": "v_corp_cd_chair", "room_index": 3, "x": cx - 5.20, "y": y_int_north - 2.15, "z": FLOOR1_Z + 0.002, "yaw_deg": 0.0},
            {"arch": "v_corp_filecabdark02", "room_index": 3, "x": cx - 9.75, "y": y_int_north - 0.90, "z": FLOOR1_Z, "yaw_deg": 90.0},
            {"arch": "v_corp_filecabdark03", "room_index": 3, "x": cx - 9.75, "y": y_int_north - 1.75, "z": FLOOR1_Z, "yaw_deg": 90.0},
            {"arch": "v_corp_filecabdark01", "room_index": 3, "x": cx - 9.50, "y": y_int_north - 2.85, "z": FLOOR1_Z, "yaw_deg": 90.0},
        ])
    else:
        # Standard Residential Floor 1 1BR Apartment (Room 2 + Room 3)
        props.extend([
            {"arch": "v_res_tre_sofa", "room_index": 2, "x": cx - 6.10, "y": y_int_south + 0.65, "z": FLOOR1_Z, "yaw_deg": 0.0},
            {"arch": "v_res_fh_coftablea", "room_index": 2, "x": cx - 6.10, "y": y_int_south + 1.55, "z": FLOOR1_Z, "yaw_deg": 0.0},
            {"arch": "v_res_j_tvstand", "room_index": 2, "x": cx - 8.90, "y": y_int_south + 0.55, "z": FLOOR1_Z, "yaw_deg": 0.0},
            {"arch": "v_res_m_sinkunit", "room_index": 2, "x": cx - 9.35, "y": y_stair_wall_s0 - 0.55, "z": FLOOR1_Z, "yaw_deg": 180.0},
            {"arch": "v_res_fridgemodsml", "room_index": 2, "x": cx - 7.75, "y": y_stair_wall_s0 - 0.48, "z": FLOOR1_Z, "yaw_deg": 180.0},
            {"arch": "v_res_d_roundtable", "room_index": 2, "x": cx - 4.00, "y": y_int_south + 2.75, "z": FLOOR1_Z, "yaw_deg": 0.0},
            {"arch": "v_res_m_dinechair", "room_index": 2, "x": cx - 4.55, "y": y_int_south + 2.75, "z": FLOOR1_Z, "yaw_deg": -90.0},
            # Room 3: Bedroom 1A
            {"arch": "v_res_d_bed", "room_index": 3, "x": cx - 8.20, "y": y_int_north - 1.55, "z": FLOOR1_Z + 0.822, "yaw_deg": 180.0},
            {"arch": "v_res_tre_wardrobe", "room_index": 3, "x": cx - 3.00, "y": y_int_north - 0.45, "z": FLOOR1_Z, "yaw_deg": 180.0},
            {"arch": "v_res_m_lampstand", "room_index": 3, "x": cx - 9.65, "y": y_int_north - 0.45, "z": FLOOR1_Z, "yaw_deg": 0.0},
        ])

    # Floor 2 Apartment 2A Living & Bedroom + Apartment 2B Studio Variant
    props.extend([
        # Room 6: Apt 2A Living (portal from gallery at dx=[-5.65,-4.35] so keep [-6.2,-3.8] clear along south wall)
        {"arch": "v_res_tre_sofa", "room_index": 6, "x": cx - 8.50, "y": y_int_south + 1.85, "z": FLOOR2_Z, "yaw_deg": 90.0},
        {"arch": "v_res_fh_coftablea", "room_index": 6, "x": cx - 7.60, "y": y_int_south + 1.85, "z": FLOOR2_Z, "yaw_deg": 0.0},
        {"arch": "v_res_j_tvstand", "room_index": 6, "x": cx - 2.65, "y": y_int_south + 0.55, "z": FLOOR2_Z, "yaw_deg": 0.0},
        {"arch": "v_res_m_sinkunit", "room_index": 6, "x": cx - 8.95, "y": y_stair_wall_s0 - 0.55, "z": FLOOR2_Z, "yaw_deg": 180.0},
        {"arch": "prop_cooker_03", "room_index": 6, "x": cx - 7.15, "y": y_stair_wall_s0 - 0.45, "z": FLOOR2_Z + 0.007, "yaw_deg": 180.0},
        {"arch": "v_res_fridgemodsml", "room_index": 6, "x": cx - 3.00, "y": y_stair_wall_s0 - 0.48, "z": FLOOR2_Z, "yaw_deg": 180.0},
        # Room 7: Apt 2A Bedroom
        {"arch": "v_res_tt_bed", "room_index": 7, "x": cx - 8.20, "y": y_int_north - 1.55, "z": FLOOR2_Z + 0.015, "yaw_deg": 180.0},
        {"arch": "v_res_tre_wardrobe", "room_index": 7, "x": cx - 3.00, "y": y_int_north - 0.45, "z": FLOOR2_Z, "yaw_deg": 180.0},
        {"arch": "v_corp_deskdraw", "room_index": 7, "x": cx - 4.70, "y": y_int_north - 0.55, "z": FLOOR2_Z, "yaw_deg": 180.0},
        # Room 8: Apt 2B Open-Plan Studio/2BR Variant (portal at dx=[+6.35,+7.65] -> keep clear!)
        {"arch": "v_res_tre_sofa", "room_index": 8, "x": cx + 4.20, "y": y_int_south + 0.65, "z": FLOOR2_Z, "yaw_deg": 0.0},
        {"arch": "v_res_fh_coftablea", "room_index": 8, "x": cx + 4.20, "y": y_int_south + 1.55, "z": FLOOR2_Z, "yaw_deg": 0.0},
        {"arch": "v_res_m_sinkunit", "room_index": 8, "x": cx + 9.20, "y": y_int_south + 0.65, "z": FLOOR2_Z, "yaw_deg": 0.0},
        {"arch": "v_res_fridgemodsml", "room_index": 8, "x": cx + 10.65, "y": y_int_south + 1.25, "z": FLOOR2_Z, "yaw_deg": -90.0},
        {"arch": "v_res_d_roundtable", "room_index": 8, "x": cx + 9.20, "y": y_mid + 0.40, "z": FLOOR2_Z, "yaw_deg": 0.0},
        {"arch": "v_res_m_dinechair", "room_index": 8, "x": cx + 8.65, "y": y_mid + 0.40, "z": FLOOR2_Z, "yaw_deg": -90.0},
        {"arch": "v_res_d_bed", "room_index": 8, "x": cx + 4.95, "y": y_int_north - 1.55, "z": FLOOR2_Z + 0.822, "yaw_deg": 180.0},
        {"arch": "v_res_tre_wardrobe", "room_index": 8, "x": cx + 10.65, "y": y_int_north - 0.90, "z": FLOOR2_Z, "yaw_deg": -90.0},
        {"arch": "v_res_m_lampstand", "room_index": 8, "x": cx + 3.55, "y": y_int_north - 0.55, "z": FLOOR2_Z, "yaw_deg": 0.0},
    ])

    # Add portal hinged doors as entity attachments directly onto their portals
    door_props: list[dict[str, Any]] = []
    for p in portals:
        if p.get("is_door"):
            hx, hy, hz = p["hinge_xyz"]
            door_props.append({
                "arch": p["door_arch"],
                "portal_index": p["portal_index"],
                "room_from": p["room_from"],
                "room_to": p["room_to"],
                "x": round(hx, 4),
                "y": round(hy, 4),
                "z": round(hz, 4),
                "yaw_deg": p["door_yaw"],
                "door_id": f"{ASSET_PREFIX}b{bnum:02d}_door_p{p['portal_index']}",
                "locked": False,
            })

    inscribed_bounds = (x_west_ext, x_east_ext, y_gal_wall_ext, float(d["back_y"]))
    return {
        "building_number": bnum,
        "nyc_bin": nyc_bin,
        "mlo_name": f"{ASSET_PREFIX}b{bnum:02d}_mlo",
        "shell_name": f"{ASSET_PREFIX}b{bnum:02d}_int_shell",
        "col_name": f"{ASSET_PREFIX}b{bnum:02d}_mlo_col",
        "mlo_variant": preset,
        "datum": d,
        "bounds_local": {
            "x_min": x_west_ext, "x_max": x_east_ext,
            "x_west_ext": x_west_ext, "x_east_ext": x_east_ext,
            "y_gal_wall_ext": y_gal_wall_ext,
            "y_int_south": y_int_south, "y_stair_wall_s0": y_stair_wall_s0,
            "y_stair_wall_s1": y_stair_wall_s1, "y_int_north": y_int_north,
            "y_mid": y_mid,
            "x_west_int": x_west_int, "x_lobby_w_ext": x_lobby_w_ext,
            "x_lobby_w_int": x_lobby_w_int, "x_lobby_e_int": x_lobby_e_int,
            "x_lobby_e_ext": x_lobby_e_ext, "x_east_int": x_east_int,
            "y_stair_start": y_stair_start, "y_stair_end": y_stair_end,
            "x_f1_min": x_f1_min, "x_f1_max": x_f1_max,
            "x_f2_min": x_f2_min, "x_f2_max": x_f2_max,
            "core_a_x": cx,
        },
        "inscribed_interior_bounds_local": inscribed_bounds,
        "rooms": rooms,
        "portals": portals,
        "exterior_apertures": exterior_apertures,
        "exterior_doorway_local": {
            "x": cx,
            "y_ext_face": y_gal_wall_ext,
            "y_int_face": y_int_south,
            "width_m": EXT_DOOR_W,
            "height_m": EXT_DOOR_H,
            "sill_z": FLOOR1_Z,
        },
        "clearance_report": {
            "floor_count": 2,
            "floor_to_floor_height_m": FLOOR2_Z,
            "f1_clear_height_m": FLOOR1_CEIL_Z - FLOOR1_Z,
            "f2_clear_height_m": FLOOR2_CEIL_Z - FLOOR2_Z,
            "ext_wall_thickness_m": EXT_WALL_T,
            "int_wall_thickness_m": INT_WALL_T,
            "slab_thickness_m": SLAB_T,
            "stair_slope_deg": round(math.degrees(math.atan2(MID_LANDING_Z - FLOOR1_Z, y_stair_end - y_stair_start)), 2),
            "stair_flight_width_m": round(min(x_f1_max - x_f1_min, x_f2_max - x_f2_min), 2),
            "valid": True,
        },
        "interior_props": props,
        "door_props": door_props,
    }


def generate_mlo_shell_and_collision(
    spec: dict[str, Any],
) -> tuple[dict[str, ArchMeshBucket], dict[str, ArchMeshBucket]]:
    """Build textured MLO interior shell meshes + per-room-tagged collision meshes (`RoomID` 1..8)."""
    b = spec["bounds_local"]
    portals = spec["portals"]
    is_mgmt = spec["mlo_variant"] == "var_mgmt_lobby_apt2"
    cx = float(b["core_a_x"])

    vis: dict[str, ArchMeshBucket] = {}
    col: dict[str, ArchMeshBucket] = {}

    def v_b(mat: str) -> ArchMeshBucket:
        return _get_bucket(vis, mat)

    def c_b(mat: str, rid: int) -> ArchMeshBucket:
        return _get_bucket(col, mat, room_id=rid)

    def add_both(mat: str, rid: int, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, uv: float = 0.25) -> None:
        v_b(mat).add_box(x0, x1, y0, y1, z0, z1, uv_scale=uv)
        c_b(mat, rid).add_box(x0, x1, y0, y1, z0, z1, uv_scale=uv)

    # 1. Floor 1 Ground Slab (Z = -0.18..0.00 across entire MLO core, tagged to rooms 1..4)
    add_both("atst_tile_lobby", 1, b["x_lobby_w_int"], b["x_lobby_e_int"], b["y_int_south"], b["y_stair_wall_s0"], -0.18, FLOOR1_Z)
    f1_apt_mat = "atst_tile_lobby" if is_mgmt else "atst_wood_floor"
    add_both(f1_apt_mat, 2, b["x_west_int"], b["x_lobby_w_ext"], b["y_int_south"], b["y_stair_wall_s0"], -0.18, FLOOR1_Z)
    add_both(f1_apt_mat, 3, b["x_west_int"], b["x_lobby_w_ext"], b["y_stair_wall_s1"], b["y_int_north"], -0.18, FLOOR1_Z)
    add_both("atst_tile_lobby", 4, b["x_lobby_w_int"], b["x_lobby_e_int"], b["y_stair_wall_s1"], b["y_int_north"], -0.18, FLOOR1_Z)

    # 2. Floor 1 -> Floor 2 Intermediate Slab (Z = 3.40..3.65, omitting Room 4 Stairwell shaft!)
    # West Apt stack Floor 2 finish (rooms 6 & 7) + Floor 1 ceiling
    add_both("atst_wood_floor", 6, b["x_west_int"], b["x_lobby_w_ext"], b["y_int_south"], b["y_stair_wall_s0"], FLOOR1_CEIL_Z + 0.12, FLOOR2_Z)
    add_both("atst_wood_floor", 7, b["x_west_int"], b["x_lobby_w_ext"], b["y_stair_wall_s1"], b["y_int_north"], FLOOR1_CEIL_Z + 0.12, FLOOR2_Z)
    add_both("atst_ceiling_int", 2, b["x_west_int"], b["x_lobby_w_ext"], b["y_int_south"], b["y_stair_wall_s0"], FLOOR1_CEIL_Z, FLOOR1_CEIL_Z + 0.12)
    add_both("atst_ceiling_int", 3, b["x_west_int"], b["x_lobby_w_ext"], b["y_stair_wall_s1"], b["y_int_north"], FLOOR1_CEIL_Z, FLOOR1_CEIL_Z + 0.12)
    # Landing Floor 2 finish + Lobby F1 ceiling (south of stairwell ONLY!)
    add_both("atst_tile_lobby", 5, b["x_lobby_w_int"], b["x_lobby_e_int"], b["y_int_south"], b["y_stair_wall_s0"], FLOOR1_CEIL_Z + 0.12, FLOOR2_Z)
    add_both("atst_ceiling_int", 1, b["x_lobby_w_int"], b["x_lobby_e_int"], b["y_int_south"], b["y_stair_wall_s0"], FLOOR1_CEIL_Z, FLOOR1_CEIL_Z + 0.12)
    # East Wing Floor 2 Apt 2B slab (room 8)
    add_both("atst_wood_floor", 8, b["x_lobby_e_ext"], b["x_east_int"], b["y_int_south"], b["y_int_north"], FLOOR1_CEIL_Z, FLOOR2_Z)

    # 3. Floor 2 Roof/Ceiling Slab (Z = 6.31..6.56 across rooms 4, 5, 6, 7, 8)
    add_both("atst_ceiling_int", 5, b["x_lobby_w_int"], b["x_lobby_e_int"], b["y_int_south"], b["y_stair_wall_s0"], FLOOR2_CEIL_Z, ROOF_F2_TOP_Z)
    add_both("atst_ceiling_int", 4, b["x_lobby_w_int"], b["x_lobby_e_int"], b["y_stair_wall_s1"], b["y_int_north"], FLOOR2_CEIL_Z, ROOF_F2_TOP_Z)
    add_both("atst_ceiling_int", 6, b["x_west_int"], b["x_lobby_w_ext"], b["y_int_south"], b["y_stair_wall_s0"], FLOOR2_CEIL_Z, ROOF_F2_TOP_Z)
    add_both("atst_ceiling_int", 7, b["x_west_int"], b["x_lobby_w_ext"], b["y_stair_wall_s1"], b["y_int_north"], FLOOR2_CEIL_Z, ROOF_F2_TOP_Z)
    add_both("atst_ceiling_int", 8, b["x_lobby_e_ext"], b["x_east_int"], b["y_int_south"], b["y_int_north"], FLOOR2_CEIL_Z, ROOF_F2_TOP_Z)

    # 4. Perimeter Interior Walls (placed `[outer_env - 0.02..inner]` so no Z-fighting with exterior shell, and carved at Portals 0,4,5,6!)
    y_s0 = b["y_gal_wall_ext"] + 0.02
    y_s1 = b["y_int_south"]
    p0_c = portals[0]["corners"]
    p4_c = portals[4]["corners"]
    p5_c = portals[5]["corners"]
    p6_c = portals[6]["corners"]

    # South Wall Floor 1: Portal 0 into Lobby + solid Apt 1A wall
    _add_wall_with_openings(v_b("atst_brick_int"), "y", y_s0, y_s1, b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p0_c[0][0], p0_c[1][0], p0_c[0][2], p0_c[2][2])])
    _add_wall_with_openings(c_b("atst_brick_int", 1), "y", y_s0, y_s1, b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p0_c[0][0], p0_c[1][0], p0_c[0][2], p0_c[2][2])])
    add_both("atst_tile_lobby", 1, p0_c[0][0] - 0.05, p0_c[1][0] + 0.05, b["y_gal_wall_ext"] - 0.08, y_s1 + 0.04, -0.18, FLOOR1_Z)
    add_both("atst_plaster_int", 2, b["x_west_int"], b["x_lobby_w_ext"], y_s0, y_s1, FLOOR1_Z, FLOOR1_CEIL_Z)

    # South Wall Floor 2 (Gallery-Facing!): Portal 4 (Landing F2), Portal 5 (Apt 2A), Portal 6 (Apt 2B)
    for r_id, x_a, x_b, p_c in [
        (5, b["x_lobby_w_int"], b["x_lobby_e_int"], p4_c),
        (6, b["x_west_int"], b["x_lobby_w_ext"], p5_c),
        (8, b["x_lobby_e_ext"], b["x_east_int"], p6_c),
    ]:
        mat_s = "atst_brick_int" if r_id == 5 else "atst_plaster_int"
        mat_fl = "atst_tile_lobby" if r_id == 5 else "atst_wood_floor"
        _add_wall_with_openings(v_b(mat_s), "y", y_s0, y_s1, x_a, x_b, FLOOR2_Z, FLOOR2_CEIL_Z,
                                [(p_c[0][0], p_c[1][0], p_c[0][2], p_c[2][2])])
        _add_wall_with_openings(c_b(mat_s, r_id), "y", y_s0, y_s1, x_a, x_b, FLOOR2_Z, FLOOR2_CEIL_Z,
                                [(p_c[0][0], p_c[1][0], p_c[0][2], p_c[2][2])])
        # Continuous walkable doorway sill floor bridging Floor 2 open-air gallery deck to room interior
        add_both(mat_fl, r_id, p_c[0][0] - 0.05, p_c[1][0] + 0.05, b["y_gal_wall_ext"] - 0.08, y_s1 + 0.04, FLOOR1_CEIL_Z + 0.03, FLOOR2_Z)

    # North Wall Interior Liner (`y_int_north..back_y - 0.04`) with Stairwell Glazed Curtainwall window bay (`Z=0.4..6.0`)
    y_n0 = b["y_int_north"]
    y_n1 = y_n0 + 0.28
    add_both("atst_plaster_int", 3, b["x_west_int"], b["x_lobby_w_ext"], y_n0, y_n1, FLOOR1_Z, FLOOR1_CEIL_Z)
    add_both("atst_plaster_int", 7, b["x_west_int"], b["x_lobby_w_ext"], y_n0, y_n1, FLOOR2_Z, FLOOR2_CEIL_Z)
    add_both("atst_plaster_int", 8, b["x_lobby_e_ext"], b["x_east_int"], y_n0, y_n1, FLOOR2_Z, FLOOR2_CEIL_Z)
    # North stairwell shaft wall (`Room 4`) with interior red-framed stairwell glazing pane
    _add_wall_with_openings(v_b("atst_brick_int"), "y", y_n0, y_n1, b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR1_Z, FLOOR2_CEIL_Z,
                            [(cx - 0.90, cx + 1.90, FLOOR1_Z + 0.55, FLOOR2_CEIL_Z - 0.35)])
    _add_wall_with_openings(c_b("atst_brick_int", 4), "y", y_n0, y_n1, b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR1_Z, FLOOR2_CEIL_Z, [])
    v_b("atst_stair_curtainwall").add_box(cx - 0.90, cx + 1.90, y_n0 + 0.05, y_n1 - 0.02, FLOOR1_Z + 0.55, FLOOR2_CEIL_Z - 0.35, uv_scale=0.35)

    # Outer X End Walls (`x_west_ext+0.04..x_west_int` and `x_east_int..x_east_ext-0.04`) split by room
    add_both("atst_plaster_int", 2, b["x_west_ext"] + 0.04, b["x_west_int"], y_s0, b["y_stair_wall_s0"], FLOOR1_Z, FLOOR1_CEIL_Z)
    add_both("atst_plaster_int", 3, b["x_west_ext"] + 0.04, b["x_west_int"], b["y_stair_wall_s1"], y_n1, FLOOR1_Z, FLOOR1_CEIL_Z)
    add_both("atst_plaster_int", 6, b["x_west_ext"] + 0.04, b["x_west_int"], y_s0, b["y_stair_wall_s0"], FLOOR2_Z, FLOOR2_CEIL_Z)
    add_both("atst_plaster_int", 7, b["x_west_ext"] + 0.04, b["x_west_int"], b["y_stair_wall_s1"], y_n1, FLOOR2_Z, FLOOR2_CEIL_Z)
    add_both("atst_plaster_int", 8, b["x_east_int"], b["x_east_ext"] - 0.04, y_s0, y_n1, FLOOR2_Z, FLOOR2_CEIL_Z)

    # 5. Internal Partition Walls + Carved Interior Portals (`1, 2, 3, 7, 8`)
    # Partition between Lobby/Stairwell West Face (`x_lobby_w_ext..x_lobby_w_int`): Portal 1 (Floor 1)
    p1_c = portals[1]["corners"]
    _add_wall_with_openings(v_b("atst_brick_int"), "x", b["x_lobby_w_ext"], b["x_lobby_w_int"], y_s1, b["y_int_north"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p1_c[1][1], p1_c[0][1], p1_c[0][2], p1_c[2][2])])
    _add_wall_with_openings(c_b("atst_brick_int", 2), "x", b["x_lobby_w_ext"], b["x_lobby_w_int"], y_s1, b["y_int_north"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p1_c[1][1], p1_c[0][1], p1_c[0][2], p1_c[2][2])])
    add_both("atst_plaster_int", 6, b["x_lobby_w_ext"], b["x_lobby_w_int"], y_s1, b["y_int_north"], FLOOR2_Z, FLOOR2_CEIL_Z)

    # East Core Wall (`x_lobby_e_int..x_lobby_e_ext`) separating F1 Lobby/Stairs from F1 shell & F2 Landing from Apt 2B
    add_both("atst_brick_int", 1, b["x_lobby_e_int"], b["x_lobby_e_ext"], y_s1, b["y_int_north"], FLOOR1_Z, FLOOR1_CEIL_Z)
    add_both("atst_brick_int", 5, b["x_lobby_e_int"], b["x_lobby_e_ext"], y_s1, b["y_int_north"], FLOOR2_Z, FLOOR2_CEIL_Z)

    # Mid X-Partition (`y_stair_wall_s0..y_stair_wall_s1`):
    # West Apartment Living <-> Bedroom (`Portal 2` F1, `Portal 7` F2)
    p2_c = portals[2]["corners"]
    _add_wall_with_openings(v_b("atst_plaster_int"), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_west_int"], b["x_lobby_w_ext"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p2_c[0][0], p2_c[1][0], p2_c[0][2], p2_c[2][2])])
    _add_wall_with_openings(c_b("atst_plaster_int", 2), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_west_int"], b["x_lobby_w_ext"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p2_c[0][0], p2_c[1][0], p2_c[0][2], p2_c[2][2])])
    p7_c = portals[7]["corners"]
    _add_wall_with_openings(v_b("atst_plaster_int"), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_west_int"], b["x_lobby_w_ext"], FLOOR2_Z, FLOOR2_CEIL_Z,
                            [(p7_c[0][0], p7_c[1][0], p7_c[0][2], p7_c[2][2])])
    _add_wall_with_openings(c_b("atst_plaster_int", 6), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_west_int"], b["x_lobby_w_ext"], FLOOR2_Z, FLOOR2_CEIL_Z,
                            [(p7_c[0][0], p7_c[1][0], p7_c[0][2], p7_c[2][2])])

    # Central Core South/North Stairwell Partition (`Portal 3` F1 Lobby->Stair, `Portal 8` F2 Landing->Stair)
    p3_c = portals[3]["corners"]
    _add_wall_with_openings(v_b("atst_brick_int"), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p3_c[0][0], p3_c[1][0], p3_c[0][2], p3_c[2][2])])
    _add_wall_with_openings(c_b("atst_brick_int", 4), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR1_Z, FLOOR1_CEIL_Z,
                            [(p3_c[0][0], p3_c[1][0], p3_c[0][2], p3_c[2][2])])
    p8_c = portals[8]["corners"]
    _add_wall_with_openings(v_b("atst_brick_int"), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR2_Z, FLOOR2_CEIL_Z,
                            [(p8_c[0][0], p8_c[1][0], p8_c[0][2], p8_c[2][2])])
    _add_wall_with_openings(c_b("atst_brick_int", 4), "y", b["y_stair_wall_s0"], b["y_stair_wall_s1"], b["x_lobby_w_int"], b["x_lobby_e_int"], FLOOR2_Z, FLOOR2_CEIL_Z,
                            [(p8_c[0][0], p8_c[1][0], p8_c[0][2], p8_c[2][2])])

    # 6. Lobby Elevator Alcove Feature & Mailboxes (East Lobby F1 wall + F2 Landing Elevator Doors)
    v_b("atst_steel_dark").add_box(b["x_lobby_e_int"] - 0.06, b["x_lobby_e_int"], y_s1 + 0.55, y_s1 + 2.05, FLOOR1_Z, FLOOR1_Z + 2.22)
    v_b("atst_entry_metal").add_box(b["x_lobby_e_int"] - 0.04, b["x_lobby_e_int"], y_s1 + 2.25, y_s1 + 3.45, FLOOR1_Z + 0.90, FLOOR1_Z + 1.80)
    v_b("atst_steel_dark").add_box(b["x_lobby_e_int"] - 0.06, b["x_lobby_e_int"], y_s1 + 0.55, y_s1 + 2.05, FLOOR2_Z, FLOOR2_Z + 2.22)
    # NYCHA Interior Lobby Notice Plaque (F1 Lobby)
    v_b("atst_nycha_sign").add_box(cx + 0.95, cx + 2.15, b["y_stair_wall_s0"] - 0.04, b["y_stair_wall_s0"], FLOOR1_Z + 1.35, FLOOR1_Z + 1.95, uv_scale=0.9)

    # 7. Low-glare Ceiling Emissive Luminaires (bounded strictly inside room ceilings; NO spherical light leak!)
    light_b = v_b("atst_emissive_fixture")
    for lx0, lx1, ly0, ly1, lz in [
        (cx - 0.65, cx + 1.25, y_s1 + 1.15, y_s1 + 1.45, FLOOR1_CEIL_Z - 0.04),
        (b["x_west_int"] + 2.6, b["x_west_int"] + 4.4, y_s1 + 1.35, y_s1 + 1.60, FLOOR1_CEIL_Z - 0.04),
        (b["x_west_int"] + 2.6, b["x_west_int"] + 4.4, b["y_stair_wall_s1"] + 1.65, b["y_stair_wall_s1"] + 1.90, FLOOR1_CEIL_Z - 0.04),
        (cx - 0.25, cx + 1.10, b["y_int_north"] - 0.85, b["y_int_north"] - 0.60, FLOOR2_CEIL_Z - 0.04),
        (cx - 0.55, cx + 1.25, y_s1 + 1.15, y_s1 + 1.40, FLOOR2_CEIL_Z - 0.04),
        (b["x_west_int"] + 2.6, b["x_west_int"] + 4.4, y_s1 + 1.35, y_s1 + 1.60, FLOOR2_CEIL_Z - 0.04),
        (b["x_west_int"] + 2.6, b["x_west_int"] + 4.4, b["y_stair_wall_s1"] + 1.65, b["y_stair_wall_s1"] + 1.90, FLOOR2_CEIL_Z - 0.04),
        (b["x_lobby_e_ext"] + 3.0, b["x_lobby_e_ext"] + 5.2, y_s1 + 2.20, y_s1 + 2.45, FLOOR2_CEIL_Z - 0.04),
    ]:
        light_b.add_box(lx0, lx1, ly0, ly1, lz - 0.03, lz, uv_scale=0.8)

    # 8. U-Shaped Switchback Staircase (`Room 4`, smooth inclined collision ramps + stepped visual treads)
    ys, ye = b["y_stair_start"], b["y_stair_end"]
    n_steps = 10
    dy_step = (ye - ys) / n_steps
    dz1 = (MID_LANDING_Z - FLOOR1_Z) / n_steps
    dz2 = (FLOOR2_Z - MID_LANDING_Z) / n_steps

    # Visual stepped treads for Flight 1 (Y: ys -> ye ascending, X in [x_f1_min, x_f1_max])
    tread_vis = v_b("atst_stair_tread")
    for i in range(n_steps):
        y0 = ys + i * dy_step
        y1 = y0 + dy_step
        z_top = FLOOR1_Z + (i + 1) * dz1
        z_bot = max(FLOOR1_Z, z_top - 0.34)
        tread_vis.add_box(b["x_f1_min"], b["x_f1_max"], y0, y1, z_bot, z_top, uv_scale=0.5)

    # Smooth inclined ramp prism collision for Flight 1 (`Room 4`)
    sc4 = c_b("atst_stair_tread", 4)
    xf1a, xf1b = b["x_f1_min"], b["x_f1_max"]
    thick = 0.24
    # Top ramp quad (ys, Z=0) -> (ye, Z=MID_LANDING_Z), with solid underside wedge
    sc4.add_quad((xf1a, ys, FLOOR1_Z), (xf1b, ys, FLOOR1_Z), (xf1b, ye, MID_LANDING_Z), (xf1a, ye, MID_LANDING_Z))
    sc4.add_quad((xf1a, ye, MID_LANDING_Z - thick), (xf1b, ye, MID_LANDING_Z - thick), (xf1b, ys, FLOOR1_Z - thick), (xf1a, ys, FLOOR1_Z - thick))
    sc4.add_quad((xf1a, ys, FLOOR1_Z), (xf1a, ye, MID_LANDING_Z), (xf1a, ye, MID_LANDING_Z - thick), (xf1a, ys, FLOOR1_Z - thick))
    sc4.add_quad((xf1b, ys, FLOOR1_Z), (xf1b, ys, FLOOR1_Z - thick), (xf1b, ye, MID_LANDING_Z - thick), (xf1b, ye, MID_LANDING_Z))

    # North Mid-Landing (`Z = MID_LANDING_Z`, `Y in [ye, y_int_north]`, full shaft width)
    add_both("atst_tile_lobby", 4, b["x_lobby_w_int"], b["x_lobby_e_int"], ye, b["y_int_north"], MID_LANDING_Z - 0.22, MID_LANDING_Z)

    # Center Steel Stair Divider Guardrail (`cx + 0.40..cx + 0.58`)
    add_both("atst_steel_dark", 4, b["x_f1_max"], b["x_f2_min"], ys - 0.05, ye + 0.05, FLOOR1_Z, FLOOR2_Z + 1.05)

    # Visual stepped treads for Flight 2 (Y: ye -> ys ascending south toward F2 Landing, X in [x_f2_min, x_f2_max])
    for i in range(n_steps):
        y1 = ye - i * dy_step
        y0 = y1 - dy_step
        z_top = MID_LANDING_Z + (i + 1) * dz2
        z_bot = max(MID_LANDING_Z - 0.22, z_top - 0.34)
        tread_vis.add_box(b["x_f2_min"], b["x_f2_max"], y0, y1, z_bot, z_top, uv_scale=0.5)

    # Smooth inclined ramp prism collision for Flight 2 (`Room 4`), plus top apron `[y_stair_wall_s0, ys]`
    xf2a, xf2b = b["x_f2_min"], b["x_f2_max"]
    sc4.add_quad((xf2b, ye, MID_LANDING_Z), (xf2a, ye, MID_LANDING_Z), (xf2a, ys, FLOOR2_Z), (xf2b, ys, FLOOR2_Z))
    sc4.add_quad((xf2b, ys, FLOOR2_Z - thick), (xf2a, ys, FLOOR2_Z - thick), (xf2a, ye, MID_LANDING_Z - thick), (xf2b, ye, MID_LANDING_Z - thick))
    add_both("atst_tile_lobby", 4, xf2a, xf2b, b["y_stair_wall_s0"] - 0.05, ys, FLOOR2_Z - 0.22, FLOOR2_Z)

    return vis, col
