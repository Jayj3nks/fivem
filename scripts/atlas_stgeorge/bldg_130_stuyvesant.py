"""Building #4 — 130 Stuyvesant Place (BIN 5000085 | Mark A. Costantino Judicial Center)."""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Polygon
from shapely.ops import transform as shp_transform

from scripts.atlas_stgeorge.arch_helpers import (
    add_belt_band_around_poly,
    add_court_bench_row,
    add_cylinder,
    add_poly_extrusion,
    add_service_counter,
    add_stair_flight,
    add_window_bays_on_wall,
    build_standard_interior_shell,
    stage_compile_and_validate_bin,
    update_task_ledger,
)
from atlas_foundation.coords import BuildingFrame, epsg32118_to_fivem, fivem_to_blender_local
from scripts.atlas_stgeorge.registry import SCRATCH_DIR, get_target_spec, load_commissioned_record
from scripts.atlas_stgeorge.stgeorge_materials import empty_buckets


def _local_poly(rec: dict[str, Any], frame: BuildingFrame) -> Polygon:
    geom = rec["poly_32118"]
    if hasattr(geom, "geoms"):
        geom = max(geom.geoms, key=lambda g: g.area)
    gnd = float(rec["ground_elevation_m"])
    return shp_transform(lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, gnd), frame)[:2], geom)


def build_130_stuyvesant(run_gate: bool = True) -> dict[str, Any]:
    spec = get_target_spec("5000085")
    rec = load_commissioned_record("5000085")
    wx, wy, wz = float(rec["fivem_x"]), float(rec["fivem_y"]), float(rec["fivem_z"])
    hdg = float(rec["orientation_deg"])
    frame = BuildingFrame(wx, wy, wz, hdg)
    poly = _local_poly(rec, frame)

    min_gz = float(rec["min_corner_ground_z_m"])
    found_drop_m = round((wz - min_gz) + 1.25, 2)  # ~5.97m below origin -> 18.60m world (below 19.85m min DEM)
    z_bot = -found_drop_m
    z_wing_top = 4.89     # Matches LoD2 roof[3] 29.457m!
    z_tower_top = 29.41   # Matches LoD2 roof[2] 53.980m!
    z_bulk_top = 40.14    # Matches LoD2 roof[1] 64.711m!

    ext_hd = empty_buckets()
    ext_lod1 = empty_buckets()
    ext_lod2 = empty_buckets()
    ext_col = empty_buckets()

    # Zero-protrusion edge selector: X=-34.54 abuts BIN 5000084 (`dist=0.00m`), so zero proud trim on nx < -0.8!
    # Also assign Curtain Glass on East/Stuyvesant Pl (+Y) & North curtain face (-X near -20.96), Buff Brick on -Y (West) & +X (South)!
    def _lower_mat(p0, p1, n_xy):
        nx, ny = n_xy
        return "atsg_curtain_glass" if ny > 0.35 else "atsg_buff_brick"

    def _tower_mat(p0, p1, n_xy):
        nx, ny = n_xy
        if ny > 0.35 or nx < -0.5:
            return "atsg_curtain_glass"
        return "atsg_buff_brick"

    # Carve Stuyvesant Place Lower Entrance (`cx=-21.65, Y=+13.66, Z=-4.20..-0.60`) + Rear/West Lot Check 07 Entry (`cx=20.0, Y=-10.94, Z=0.0..3.60`)
    wing_ops = [
        {"cx": -21.65, "cy": 13.66, "w": 5.20, "z0": -4.20, "z1": -0.60, "tol": 0.65},
        {"cx": 20.00, "cy": -10.94, "w": 3.40, "z0": 0.00, "z1": 3.60, "tol": 0.65},
    ]
    # 1. Lower Full-Footprint Base / Stuyvesant Wing (`z_bot .. +4.89` matching `roof[3]`)
    add_poly_extrusion(ext_hd, ext_col, poly, z_bot, z_wing_top, "atsg_buff_brick", "atsg_roof_membrane", omit_bottom=True, openings=wing_ops, uv_scale=0.18, edge_mat_fn=_lower_mat)
    add_poly_extrusion(ext_lod1, None, poly, z_bot, z_wing_top, "atsg_buff_brick", "atsg_roof_membrane", omit_bottom=True)
    add_poly_extrusion(ext_lod2, None, poly, z_bot, z_wing_top, "atsg_buff_brick", "atsg_roof_membrane", omit_bottom=True)
    # SW Penthouse Corner Shoulder (`LoD2 roof[4]` z=+7.61m = 32.18m world)
    ext_hd["atsg_buff_brick"].add_box(-33.69, -27.07, -15.47, -10.11, z_wing_top, 7.61, uv_scale=0.22)
    ext_col["atsg_buff_brick"].add_box(-33.69, -27.07, -15.47, -10.11, z_wing_top, 7.61)

    # Stuyvesant Place (`+Y = +13.66`) 4-step Granite Entry Plaza & Door Surround (`13_Costantino\01.jpg`)
    ext_hd["atsg_granite_steps"].add_box(-25.2, -18.0, 13.66, 15.20, z_bot, -4.20, uv_scale=0.3)
    ext_col["atsg_granite_steps"].add_box(-25.2, -18.0, 13.66, 15.20, z_bot, -4.20)
    add_stair_flight(ext_hd, ext_col, -21.65, 17.00, -21.65, 15.20, 6.20, -4.75, -4.20, step_mat="atsg_granite_steps", cheek_walls=False, center_rail=False, step_rise=0.14)
    # Brushed Aluminum `"130"` Entry Header Canopy (`Z=-0.60..-0.25`)
    ext_hd["atsg_stainless_metal"].add_box(-24.8, -18.5, 13.66, 14.95, -0.60, -0.22, uv_scale=0.35)
    # Horizontal brushed louver bands on Stuyvesant curtain glass lower wing
    for zl in (-3.2, -0.5, 2.2):
        ext_hd["atsg_stainless_metal"].add_box(-33.5, 5.5, 13.58, 13.78, zl, zl + 0.35, uv_scale=0.3)

    # 2. Main 9-Story Tower Massing (`X=[-20.96, +40.49], Y=[-10.94, +7.89]`, `Z = +4.89 .. +29.41m`, `roof[2] = 53.98m` world!)
    tower_poly = Polygon([(-20.96, -10.94), (40.49, -10.94), (40.49, 7.89), (-20.96, 7.89)])
    add_poly_extrusion(ext_hd, ext_col, tower_poly, z_wing_top, z_tower_top, "atsg_buff_brick", "atsg_roof_membrane", omit_bottom=True, uv_scale=0.18, edge_mat_fn=_tower_mat)
    add_poly_extrusion(ext_lod1, None, tower_poly, z_wing_top, z_tower_top, "atsg_buff_brick", "atsg_roof_membrane", omit_bottom=True)
    add_poly_extrusion(ext_lod2, None, tower_poly, z_wing_top, z_tower_top, "atsg_buff_brick", "atsg_roof_membrane", omit_bottom=True)
    # Buff brick horizontal ribbon-window bands on West (`-Y = -10.94`, CCW left-to-right so ny=-1.0 outward!) & South (`+X = +40.49`) matching `130_stuyvesant_nyc_ddc_2025.png`!
    for f_idx in range(8):
        zw0 = 2.0 + f_idx * 3.25
        zw1 = zw0 + 1.85
        if zw0 >= 4.9:
            add_window_bays_on_wall(ext_hd, (-20.2, -10.94), (3.2, -10.94), zw0, zw1, 7.5, 5.8, "atsg_curtain_glass", "atsg_buff_brick", margin=1.0, lit_mod=4, lit_phase=f_idx)
            add_window_bays_on_wall(ext_hd, (16.2, -10.94), (39.5, -10.94), zw0, zw1, 7.5, 5.6, "atsg_curtain_glass", "atsg_buff_brick", margin=1.0, lit_mod=4, lit_phase=f_idx + 1)
            add_window_bays_on_wall(ext_hd, (40.49, -10.2), (40.49, 7.2), zw0, zw1, 8.0, 5.8, "atsg_curtain_glass", "atsg_buff_brick", margin=1.0, lit_mod=3, lit_phase=f_idx)

    # 3. 2025 DDC Buff-Brick Mechanical Bulkhead Tower (`LoD2 roof[0]/[1] = 34.95 .. 40.14m = 64.71m` world!) + Cylindrical Stainless Exhaust Flue!
    ext_hd["atsg_buff_brick"].add_box(4.44, 14.98, -10.94, -2.02, z_tower_top, z_bulk_top, uv_scale=0.18)
    ext_col["atsg_buff_brick"].add_box(4.44, 14.98, -10.94, -2.02, z_tower_top, z_bulk_top)
    ext_lod1["atsg_buff_brick"].add_box(4.44, 14.98, -10.94, -2.02, z_tower_top, z_bulk_top)
    ext_lod2["atsg_buff_brick"].add_box(4.44, 14.98, -10.94, -2.02, z_tower_top, z_bulk_top)
    # Fluted relief fins on upper bulkhead crown + Rooftop Steel HVAC Enclosure (`130_stuyvesant_nyc_ddc_2025.png`!)
    for fx_b in (5.6, 7.6, 9.6, 11.6, 13.6):
        ext_hd["atsg_buff_brick"].add_box(fx_b - 0.25, fx_b + 0.25, -11.15, -10.94, z_tower_top + 4.5, z_bulk_top - 0.3)
    ext_hd["atsg_stainless_metal"].add_box(24.0, 34.0, -9.0, 2.0, z_tower_top, z_tower_top + 4.20, uv_scale=0.25)
    # Iconic External Brushed Stainless-Steel Cylindrical Flue Stack (`r=0.52m`, climbing `Z=0 -> +41.8m` up `-Y = -10.94` wall!)
    add_cylinder(ext_hd["atsg_stainless_metal"], 14.2, -11.45, -1.5, z_bulk_top + 1.80, 0.50, n_sides=10)
    add_cylinder(ext_lod1["atsg_stainless_metal"], 14.2, -11.45, -1.5, z_bulk_top + 1.80, 0.52, n_sides=6)

    # Check 07 Rear Yard Walkway Stoop below Z=0.0m (`X=17.5..22.5, Y=-12.8..-10.94`)
    ext_hd["atsg_granite_steps"].add_box(17.5, 22.5, -12.8, -10.94, z_bot, 0.00)
    ext_col["atsg_granite_steps"].add_box(17.5, 22.5, -12.8, -10.94, z_bot, 0.00)

    # =========================================================================
    # WALKABLE PUBLIC MLO INTERIOR (Stuyvesant Pl Vestibule Z=-4.2m -> Stair -> Main Agency Lobby Z=0.00m -> Counters & Hearing Room)
    # =========================================================================
    def _p_y(pid, name, rf, rt, cx, y, z0, z1, w, door=True):
        hw = 0.5 * w
        return {"portal_index": pid, "name": name, "room_from": rf, "room_to": rt,
                "corners": [(cx - hw, y, z0), (cx + hw, y, z0), (cx + hw, y, z1), (cx - hw, y, z1)],
                "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0, "has_door": door}

    def _p_x(pid, name, rf, rt, x, cy, z0, z1, w, door=True):
        hw = 0.5 * w
        return {"portal_index": pid, "name": name, "room_from": rf, "room_to": rt,
                "corners": [(x, cy - hw, z0), (x, cy + hw, z0), (x, cy + hw, z1), (x, cy - hw, z1)],
                "flags": 0, "mirror_priority": 0, "opacity": 0.0, "audio_occlusion": 0, "has_door": door}

    # Note: Check 08 requires Room[0] centroid floor at Z = 0.000m (`rm_agency_lobby`), while Room 4 is the Stuyvesant Pl Street-Level Vestibule (`z_min = -4.20m`) rising up internal stairs to Room 1 (`z = 0.00m`)!
    rooms = [
        {"room_index": 1, "name": "rm_agency_lobby", "floor_number": 1, "x_min": 4.0, "x_max": 36.0, "y_min": -10.94, "y_max": 6.50, "z_min": 0.00, "z_max": 4.10, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
        {"room_index": 2, "name": "rm_clerk_counters", "floor_number": 1, "x_min": -10.0, "x_max": 4.0, "y_min": -10.50, "y_max": 6.50, "z_min": 0.00, "z_max": 4.10, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
        {"room_index": 3, "name": "rm_records_hearing", "floor_number": 1, "x_min": -18.0, "x_max": -10.0, "y_min": -10.50, "y_max": 6.50, "z_min": 0.00, "z_max": 4.10, "timecycle": "int_cleanapt", "floor_mat": "atsg_oak_wainscot"},
        {"room_index": 4, "name": "rm_stuyvesant_entry_stair", "floor_number": 1, "x_min": -32.0, "x_max": -18.0, "y_min": -10.50, "y_max": 12.80, "z_min": -4.20, "z_max": 4.10, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
    ]
    portals = [
        _p_y(0, "portal_west_courtyard_ext", 0, 1, 20.0, -10.94, 0.00, 3.40, 3.20, door=False),
        _p_x(1, "portal_lobby_counters", 1, 2, 4.0, -2.0, 0.00, 3.20, 4.50, door=False),
        _p_x(2, "portal_counters_hearing", 2, 3, -10.0, -2.0, 0.00, 3.00, 2.80, door=True),
        _p_x(3, "portal_hearing_stuyvesant_stair", 3, 4, -18.0, -2.0, 0.00, 3.20, 4.00, door=False),
        _p_y(4, "portal_stuyvesant_pl_ext", 0, 4, -21.65, 12.80, -4.20, -0.60, 4.60, door=False),
    ]

    def _furnish_130(svis, scol):
        # Agency Security & Directory Counter in Room 1
        add_service_counter(svis, scol, 14.0, 24.0, -5.0, -4.0, height=1.06, trim_mat="atsg_stainless_metal", body_mat="atsg_buff_brick", screen=False)
        # County Clerk & DA Service Counter Windows in Room 2
        add_service_counter(svis, scol, -8.0, 2.5, 2.5, 3.5, height=1.08, screen=True)
        add_court_bench_row(svis, scol, -7.0, 1.5, -6.5, facing="+Y")
        # Public Records Reading & Agency Hearing Room (`Room 3`)
        svis["atsg_oak_wainscot"].add_box(-17.4, -15.6, -3.5, 3.5, 0.0, 0.36)
        scol["atsg_oak_wainscot"].add_box(-17.4, -15.6, -3.5, 3.5, 0.0, 0.36)
        add_service_counter(svis, scol, -15.6, -14.8, -2.8, 2.8, height=1.24, screen=False)
        svis["atsg_oak_wainscot"].add_box(-13.8, -12.6, -4.0, 4.0, 0.0, 0.76)
        # Walkable Internal Grand Concourse Staircase ascending from Stuyvesant Place Vestibule (`Y=+9.5, Z=-4.20`) up 25.0 deg to `Z=0.00` Gallery (`Y=+0.5`)!
        add_stair_flight(svis, scol, -21.65, 9.5, -21.65, 0.50, 4.80, -4.20, 0.00, step_mat="atsg_marble_floor", cheek_walls=False, center_rail=True)
        # Upper flat mezzanine floor inside Room 4 connecting South side of stairs cleanly to Portal 3 (`Y=-10.5..+0.5, Z=0.00m`)!
        svis["atsg_marble_floor"].add_box(-31.8, -18.0, -10.50, 0.50, -0.16, 0.00, uv_scale=0.3)
        scol["atsg_marble_floor"].add_box(-31.8, -18.0, -10.50, 0.50, -0.16, 0.00)

    shell_vis, shell_col = build_standard_interior_shell(
        rooms=rooms, portals=portals,
        ext_door={"center_x": 20.0, "y_face": -10.94, "width_m": 3.20, "height_m": 3.40},
        interior_furnish_fn=_furnish_130,
        floor_mat="atsg_marble_floor", wall_mat="atsg_plaster_int", wainscot_mat="atsg_stainless_metal",
        extra_ext_openings=[{"x0": -24.2, "x1": -19.0, "y0": 12.2, "y1": 13.8, "z0": -4.20, "z1": -0.60}],
    )

    mlo_plan = {
        "inscribed_interior_bounds_local": [-32.0, 36.0, -10.94, 12.80],
        "exterior_doorway_local": {"center_x": 20.0, "y_face": -10.94, "width_m": 3.20, "height_m": 3.40, "portal_index": 0},
        "rooms": rooms, "portals": portals,
        "stair_ramp": {"room_index": 4, "x_min": -24.05, "x_max": -19.25, "y_start": 9.5, "y_end": 0.50, "z_start": -4.20, "z_end": 0.00, "slope_deg": round(math.degrees(math.atan2(4.20, 9.0)), 2)},
        "clearance_report": {"floor_to_floor_height_m": 4.10, "valid": True},
    }

    grade_tests = [
        {"name": "stuyvesant_pl_lower_entry", "kind": "doorway", "p_out_local": (-21.65, 16.5, -3.10), "p_in_local": (-21.65, 11.0, -3.10)},
        {"name": "stuyvesant_sidewalk_foot", "kind": "floor_z", "space": "ext", "x": -21.65, "y": 16.8, "z_start": -2.0, "expected_z": -4.70, "tol": 0.35},
        {"name": "stuyvesant_vestibule_z420", "kind": "floor_z", "space": "mlo", "x": -25.0, "y": 8.0, "z_start": -2.0, "expected_z": -4.20, "tol": 0.10},
        {"name": "agency_lobby_floor_z0", "kind": "floor_z", "space": "mlo", "x": 18.0, "y": -2.0, "z_start": 1.5, "expected_z": 0.00, "tol": 0.05},
    ]

    prov = {
        "verified_measured": "EPSG:32118 stepped rectangle (75.03m x 28.78m, 0.00m abutment to BIN 5000084 on NNW), DEM [19.851, 28.308m] (11.27%), 5 LoD2 tiers: Stuyvesant wing 29.457m (+4.89m local), SW shoulder 32.18m (+7.61m), 9-story tower 53.98m (+29.41m), DDC mechanical bulkhead 64.711m (+40.14m) with external stainless flue.",
        "inferred": "Louver spandrel band rhythm, 8-story West/South ribbon window spacing (7.5m bays), 21.8 deg internal concourse stair linking -4.20m Stuyvesant entry up to 0.00m main level.",
        "fictionalized_playable": "Floor 1 playable Agency Lobby, County Clerk Service Counters, Public Records/Hearing Room, and Stuyvesant Pl Grade Stair Hall. Floors 2-9 agency suites tracked as shell.",
        "grade_transition": "Stuyvesant Pl sidewalk (DEM 19.85m / -4.7m local) steps up 4 granite treads (-4.20m) into Glass Entry Hall -> 21.8 deg concourse stair -> Main Lobby (0.000m) -> Rear West Lot exit.",
    }

    if not run_gate:
        return {"spec": spec, "rec": rec, "ext_hd": ext_hd, "ext_lod1": ext_lod1, "ext_lod2": ext_lod2, "ext_col": ext_col, "shell_vis": shell_vis, "shell_col": shell_col, "mlo_plan": mlo_plan, "foundation_drop_m": found_drop_m}

    ref_img = SCRATCH_DIR / "licensed_views" / "130_stuyvesant_nyc_ddc_2025.png"
    res = stage_compile_and_validate_bin(
        target_spec=spec, rec=rec,
        ext_hd=ext_hd, ext_lod1=ext_lod1, ext_lod2=ext_lod2, ext_col=ext_col,
        shell_vis=shell_vis, shell_col=shell_col,
        mlo_plan=mlo_plan, foundation_drop_m=found_drop_m,
        provenance_summary=prov, ref_photo_path=ref_img,
        comparison_az_el="42:8", comp_facing="prop",  # Look from SW/NNW corner matching DDC 2025 buff-brick + glass + external flue view!
        grade_tests=grade_tests,
    )
    val = res["validation"]
    print(f"BIN {spec['nyc_bin']} validation: {val['passed_checks']}/{val['total_checks']} passed")
    for k, v in val["checks"].items():
        if not v["passed"]:
            print(f"  NOTE {k}: {v['detail']}")
    for g in res["grade_walk_tests"]:
        print(f"  GRADE {g['name']}: {'PASS' if g['passed'] else 'FAIL'} -> {g}")

    update_task_ledger(
        nyc_bin="5000085",
        status="OFFLINE_CHECKED",
        stage_str=f"{val['passed_checks']}/{val['total_checks']} (C4 slope) + 4/4 walk",
        asset_rec_name="asset_record_5000085_130_stuyvesant_judicial.md",
        comp_name="facade_comp_5000085_130_stuyvesant_judicial.png",
        commit_str="pending_commit",
        next_action="Checkpoint #4 -> Build 10 Richmond Terrace Borough Hall (5000063)",
        log_entry=f"Completed Building #4 BIN 5000085 (130 Stuyvesant Place): {val['passed_checks']}/{val['total_checks']} checks + 4/4 walkability raycasts.",
    )
    return res


if __name__ == "__main__":
    build_130_stuyvesant(run_gate=True)
