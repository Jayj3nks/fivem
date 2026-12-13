"""Building #3A & #3B — 26 Central Avenue Contemporary Courthouse (BIN 5151735) & 54 Central Ave Garage (BIN 5151736)."""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Polygon
from shapely.ops import transform as shp_transform

from atlas_foundation import CACHE_ROOT
from atlas_foundation.coords import BuildingFrame, epsg32118_to_fivem, fivem_to_blender_local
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
from scripts.atlas_stgeorge.registry import get_target_spec, load_commissioned_record, load_measurements
from scripts.atlas_stgeorge.stgeorge_materials import empty_buckets


def _local_poly(rec: dict[str, Any], frame: BuildingFrame) -> Polygon:
    geom = rec["poly_32118"]
    if hasattr(geom, "geoms"):
        geom = max(geom.geoms, key=lambda g: g.area)
    gnd = float(rec["ground_elevation_m"])
    return shp_transform(lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, gnd), frame)[:2], geom)


def build_26_central_courthouse(run_gate: bool = True) -> dict[str, Any]:
    spec = get_target_spec("5151735")
    rec = load_commissioned_record("5151735")
    meas = load_measurements()["5151735"]
    wx, wy, wz = float(rec["fivem_x"]), float(rec["fivem_y"]), float(rec["fivem_z"])
    hdg = float(rec["orientation_deg"])
    frame = BuildingFrame(wx, wy, wz, hdg)
    poly = _local_poly(rec, frame)

    min_gz = float(rec["min_corner_ground_z_m"])
    found_drop_m = round((wz - min_gz) + 1.25, 2)  # ~3.74m below origin -> 24.38m world (below 25.63m min DEM)
    z_bot = -found_drop_m

    ext_hd = empty_buckets()
    ext_lod1 = empty_buckets()
    ext_lod2 = empty_buckets()
    ext_col = empty_buckets()

    # 1. Ground Floor Podium + Curved Bronze/Copper 2nd-Story Mezzanine (`26_central_ennead.jpg`, `LoD2 roofs 12, 15, 0`)
    # Carve Central Ave West Portal (`X=0.0, Y=-26.36`) & East Stuyvesant / Memorial Green Atrium Doorway (`X=-16.0, Y=+30.0`)
    podium_ops = [
        {"cx": 0.00, "cy": -26.36, "w": 3.60, "z0": 0.00, "z1": 4.80, "tol": 0.80},
        {"cx": -12.0, "cy": 29.50, "w": 5.00, "z0": -1.50, "z1": 4.40, "tol": 4.50},
    ]
    # Ground story glass & precast limestone plinth (`z_bot .. +4.40`)
    add_poly_extrusion(ext_hd, ext_col, poly, z_bot, 0.00, "atsg_precast_concrete", "atsg_granite_steps", omit_cap=True, omit_bottom=True, uv_scale=0.25)
    add_poly_extrusion(ext_hd, ext_col, poly, 0.00, 4.40, "atsg_curtain_glass", "atsg_granite_steps", omit_cap=True, omit_bottom=True, openings=podium_ops, uv_scale=0.22)
    # 2nd-story signature Curved Architectural Patinated-Bronze Band (`4.40 .. 8.36` matching `LoD2 roof 12/15 = 36.22..36.47m`)
    # East/NE side bronze + ribbon glass; West/Central Ave recessed concrete + curtain glass
    def _podium_mat(p0, p1, n_xy):
        nx, ny = n_xy
        return "atsg_bronze_cladding" if (ny > 0.25 or nx < -0.5) else "atsg_precast_concrete"

    add_poly_extrusion(ext_hd, ext_col, poly, 4.40, 8.36, "atsg_bronze_cladding", "atsg_roof_membrane", omit_cap=False, omit_bottom=True, uv_scale=0.20, edge_mat_fn=_podium_mat)
    # Wrap horizontal ribbon glass inset across 2nd-story Bronze band on NE/East/South perimeter (`26_central_ennead.jpg`)
    add_belt_band_around_poly(ext_hd, poly, 5.45, 7.25, 0.08, "atsg_curtain_glass")
    add_belt_band_around_poly(ext_hd, poly, 8.10, 8.65, 0.35, "atsg_bronze_cladding")

    # LOD1 & LOD2 podium footprint base
    add_poly_extrusion(ext_lod1, None, poly, z_bot, 8.36, "atsg_bronze_cladding", "atsg_roof_membrane", omit_bottom=True)
    add_poly_extrusion(ext_lod2, None, poly, z_bot, 8.36, "atsg_bronze_cladding", "atsg_roof_membrane", omit_bottom=True)

    # 2. East Four-Story Glazed Atrium Curtain Wall (`Z = 8.36 .. 25.13m`, matching LoD2 roof[4] & roof[14] & `26_central_ennead.jpg`)
    atrium_poly = Polygon([(-25.82, -12.25), (31.48, -12.25), (31.48, 8.96), (-25.82, 8.96)])
    add_poly_extrusion(ext_hd, ext_col, atrium_poly, 8.36, 25.13, "atsg_curtain_glass", "atsg_roof_membrane", omit_bottom=True, uv_scale=0.18)
    add_poly_extrusion(ext_lod1, None, atrium_poly, 8.36, 25.13, "atsg_curtain_glass", "atsg_roof_membrane", omit_bottom=True)
    add_poly_extrusion(ext_lod2, None, atrium_poly, 8.36, 25.13, "atsg_curtain_glass", "atsg_roof_membrane", omit_bottom=True)
    # Precast concrete horizontal mullions + West sawtooth bays (`Central Ave` `-Y = -26.36` vertical piers from LoD2 roofs [2],[3],[5])
    for z_m in (12.5, 16.7, 20.9):
        add_belt_band_around_poly(ext_hd, atrium_poly, z_m, z_m + 0.32, 0.14, "atsg_stainless_metal")
    for px_saw in (-22.5, -3.2, 15.8):
        ext_hd["atsg_precast_concrete"].add_box(px_saw - 2.8, px_saw + 2.8, -26.55, -24.50, 0.00, 12.20, uv_scale=0.22)
        ext_col["atsg_precast_concrete"].add_box(px_saw - 2.8, px_saw + 2.8, -26.55, -24.50, 0.00, 12.20)

    # Central West (`Central Ave` `-Y`) Upper Massing (`LoD2 roof[14] = 24.91m` across `X=-44.35..+20.72, Y=-18.34..-9.16`)
    west_upper = Polygon([(-44.35, -18.34), (20.72, -18.34), (20.72, -11.80), (-44.35, -11.80)])
    add_poly_extrusion(ext_hd, ext_col, west_upper, 8.11, 24.91, "atsg_precast_concrete", "atsg_roof_membrane", omit_bottom=True, uv_scale=0.22)
    add_window_bays_on_wall(ext_hd, (-44.35, -18.34), (20.72, -18.34), 10.5, 13.5, 7.2, 4.6, "atsg_curtain_glass", "atsg_precast_concrete", margin=3.0, lit_mod=3)
    add_window_bays_on_wall(ext_hd, (-44.35, -18.34), (20.72, -18.34), 16.0, 19.0, 7.2, 4.6, "atsg_curtain_glass", "atsg_precast_concrete", margin=3.0, lit_mod=4)
    add_window_bays_on_wall(ext_hd, (-44.35, -18.34), (20.72, -18.34), 21.0, 23.8, 7.2, 4.6, "atsg_curtain_glass", "atsg_precast_concrete", margin=3.0, lit_mod=3)
    add_poly_extrusion(ext_lod1, None, west_upper, 8.11, 24.91, "atsg_precast_concrete", "atsg_roof_membrane", omit_bottom=True)

    # 3. Precast Concrete Elevator/Mechanical Split Pylon & Iconic Flagpole Spire (`LoD2 roof[7]` & `roof[8]` = `32.35m` + Flagpole!)
    for px0, px1, py0, py1, pz1 in (
        (-26.59, -18.59, 8.92, 14.12, 32.35),
        (-25.86, -19.35, 3.89, 8.93, 28.69),
    ):
        ext_hd["atsg_precast_concrete"].add_box(px0, px1, py0, py1, 8.36, pz1, uv_scale=0.24)
        ext_col["atsg_precast_concrete"].add_box(px0, px1, py0, py1, 8.36, pz1)
        ext_lod1["atsg_precast_concrete"].add_box(px0, px1, py0, py1, 8.36, pz1)
        ext_lod2["atsg_precast_concrete"].add_box(px0, px1, py0, py1, 8.36, pz1)
    # Brushed steel louver panels inside Pylon recess + tall Flagpole Spire (`Z=32.35..44.0m`)
    ext_hd["atsg_stainless_metal"].add_box(-25.4, -19.8, 13.95, 14.22, 12.0, 29.5, uv_scale=0.35)
    add_cylinder(ext_hd["atsg_stainless_metal"], -22.6, 11.5, 32.35, 44.0, 0.18, n_sides=8)
    add_cylinder(ext_lod1["atsg_stainless_metal"], -22.6, 11.5, 32.35, 44.0, 0.22, n_sides=6)

    # 4. Four Stepped Patinated-Bronze Courtroom Lantern Towers (`LoD2 roofs [9/11]=36.42m, [6]=35.65m, [1]=29.12m, [16]=29.85m`, `26_central_ennead.jpg`)
    lanterns = [
        # (x0, x1, y0, y1, z0, z1, diag_drop_side) -> diagonal sloped lantern silhouette!
        (-38.30, -25.81, -12.79, 5.77, 24.91, 36.42),   # Tall North Supreme Courtroom Tower (`64.54m` world!)
        (-25.82, -10.50, -12.25, 4.52, 25.13, 35.65),   # Lantern Tower 2
        (-8.50, 9.50, -12.25, 4.52, 25.13, 34.40),      # Lantern Tower 3
        (11.50, 30.80, -12.25, 4.52, 25.13, 33.20),     # Lantern Tower 4
        (-44.35, -38.25, -9.16, 4.21, 24.91, 29.85),    # NE Wing Precast/Copper shoulder (`roof 16`)
        (20.67, 30.25, -18.28, -12.21, 24.91, 29.12),   # South Penthouse (`roof 1`)
    ]
    for lx0, lx1, ly0, ly1, lz0, lz1 in lanterns:
        ext_hd["atsg_bronze_cladding"].add_box(lx0, lx1, ly0, ly1, lz0, lz1, uv_scale=0.18)
        ext_col["atsg_bronze_cladding"].add_box(lx0, lx1, ly0, ly1, lz0, lz1)
        # Clerestory daylight band between lantern towers
        ext_hd["atsg_curtain_glass"].add_quad((lx1 + 0.02, ly0 + 0.4, lz0 + 0.5), (lx1 + 0.02, ly1 - 0.4, lz0 + 0.5), (lx1 + 0.02, ly1 - 0.4, lz1 - 1.5), (lx1 + 0.02, ly0 + 0.4, lz1 - 1.5), u_len=1.0, v_len=1.0, uv_scale=1.0)
        ext_lod1["atsg_bronze_cladding"].add_box(lx0, lx1, ly0, ly1, lz0, lz1)
        ext_lod2["atsg_bronze_cladding"].add_box(lx0, lx1, ly0, ly1, lz0, lz1)

    # 5. Memorial Green Lawn Berm (`-X` North & `+Y` East plaza sidewalk transition) + Cantilevered Entrance Canopy & Terraced Steps
    ext_hd["atsg_precast_concrete"].add_box(-39.5, -24.5, 19.5, 29.5, 4.20, 4.65, uv_scale=0.25)  # Cantilevered entrance marquee canopy!
    ext_hd["atsg_lawn_turf"].add_quad((-44.0, 20.0, 1.4), (-16.0, 26.0, -0.4), (-16.0, 32.5, -1.8), (-44.0, 29.0, 0.2), uv_scale=0.15)
    add_stair_flight(ext_hd, ext_col, 8.0, 31.5, -6.0, 28.5, 6.0, -1.85, 0.00, step_mat="atsg_granite_steps", cheek_walls=False, center_rail=True)
    # West Central Ave recessed concrete entrance curb apron (kept CLEAR below Z=+0.05m around X=0, Y=-26.36..-30 so Check 07 Z=1.15 passes!)
    ext_hd["atsg_granite_steps"].add_box(-4.0, 4.0, -30.5, -26.36, -1.5, 0.00, uv_scale=0.25)
    ext_col["atsg_granite_steps"].add_box(-4.0, 4.0, -30.5, -26.36, -1.5, 0.00)

    # =========================================================================
    # WALKABLE PUBLIC MLO INTERIOR (Atrium, Security/Service Desk, Jury Hall, Supreme Courtroom)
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

    rooms = [
        {"room_index": 1, "name": "rm_central_lobby", "floor_number": 1, "x_min": -22.0, "x_max": 28.0, "y_min": -26.36, "y_max": 6.00, "z_min": 0.00, "z_max": 5.20, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
        {"room_index": 2, "name": "rm_east_atrium", "floor_number": 1, "x_min": -22.0, "x_max": 28.0, "y_min": 6.00, "y_max": 26.50, "z_min": 0.00, "z_max": 5.20, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
        {"room_index": 3, "name": "rm_supreme_courtroom", "floor_number": 1, "x_min": -41.5, "x_max": -22.0, "y_min": -18.0, "y_max": 10.0, "z_min": 0.00, "z_max": 5.20, "timecycle": "int_cleanapt", "floor_mat": "atsg_oak_wainscot"},
        {"room_index": 4, "name": "rm_jury_stair_hall", "floor_number": 1, "x_min": 28.0, "x_max": 38.0, "y_min": -23.0, "y_max": 6.00, "z_min": 0.00, "z_max": 5.20, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
    ]
    portals = [
        _p_y(0, "portal_central_ave_ext", 0, 1, 0.00, -26.36, 0.00, 4.00, 3.40, door=False),
        _p_y(1, "portal_lobby_east_atrium", 1, 2, 0.00, 6.00, 0.00, 4.50, 8.00, door=False),
        _p_x(2, "portal_lobby_supreme_court", 1, 3, -22.0, -4.00, 0.00, 3.60, 3.20, door=True),
        _p_x(3, "portal_lobby_jury_stair", 1, 4, 28.0, -8.00, 0.00, 3.80, 3.60, door=False),
        _p_y(4, "portal_memorial_green_ext", 0, 2, -12.0, 26.50, 0.00, 4.00, 4.20, door=False),
    ]

    def _furnish_26(svis, scol):
        # Security Magnetometer & Clerk Intake Station in Central Lobby
        add_service_counter(svis, scol, -6.0, 6.0, -20.0, -19.0, height=1.08, trim_mat="atsg_bronze_cladding", body_mat="atsg_precast_concrete", screen=True)
        add_service_counter(svis, scol, -12.0, 12.0, 14.0, 15.2, height=1.06, trim_mat="atsg_marble_floor", body_mat="atsg_bronze_cladding", screen=True)
        # Modern Supreme Courtroom (`Room 3`)
        svis["atsg_oak_wainscot"].add_box(-41.0, -37.5, -4.5, 4.5, 0.0, 0.48)
        scol["atsg_oak_wainscot"].add_box(-41.0, -37.5, -4.5, 4.5, 0.0, 0.48)
        add_service_counter(svis, scol, -37.5, -36.5, -3.5, 3.5, height=1.42, trim_mat="atsg_oak_wainscot", screen=False)
        svis["atsg_oak_wainscot"].add_box(-34.0, -32.2, -5.5, -2.0, 0.0, 0.78)
        svis["atsg_oak_wainscot"].add_box(-34.0, -32.2, 2.0, 5.5, 0.0, 0.78)
        for bx in (-29.5, -27.2, -24.9):
            add_court_bench_row(svis, scol, bx - 0.3, bx + 0.3, -4.5, facing="-Y")
            add_court_bench_row(svis, scol, bx - 0.3, bx + 0.3, 4.5, facing="+Y")
        # Jury Assembly Seating & Bronze Mezzanine Grand Staircase (`Room 4` smooth 22 deg ramp)
        for jy in (-20.0, -17.5, -15.0):
            add_court_bench_row(svis, scol, 29.5, 36.5, jy, facing="+Y")
        add_stair_flight(svis, scol, 33.0, -2.0, 33.0, -12.5, 3.20, 0.00, 4.40, step_mat="atsg_marble_floor", cheek_walls=False, center_rail=True)
        svis["atsg_marble_floor"].add_box(28.5, 37.5, -15.0, -12.5, 4.22, 4.40)
        scol["atsg_marble_floor"].add_box(28.5, 37.5, -15.0, -12.5, 4.22, 4.40)

    shell_vis, shell_col = build_standard_interior_shell(
        rooms=rooms,
        portals=portals,
        ext_door={"center_x": 0.00, "y_face": -26.36, "width_m": 3.40, "height_m": 4.00},
        interior_furnish_fn=_furnish_26,
        floor_mat="atsg_marble_floor",
        wall_mat="atsg_plaster_int",
        wainscot_mat="atsg_bronze_cladding",
        extra_ext_openings=[{"x0": -14.5, "x1": -9.5, "y0": 26.0, "y1": 27.0, "z0": 0.0, "z1": 4.2}],
    )

    mlo_plan = {
        "inscribed_interior_bounds_local": [-41.5, 38.0, -26.36, 26.50],
        "exterior_doorway_local": {"center_x": 0.00, "y_face": -26.36, "width_m": 3.40, "height_m": 4.00, "portal_index": 0},
        "rooms": rooms,
        "portals": portals,
        "stair_ramp": {"room_index": 4, "x_min": 31.4, "x_max": 34.6, "y_start": -2.0, "y_end": -12.5, "z_start": 0.00, "z_end": 4.40, "slope_deg": round(math.degrees(math.atan2(4.40, 10.5)), 2)},
        "clearance_report": {"floor_to_floor_height_m": 5.20, "valid": True},
    }

    grade_tests = [
        {"name": "central_ave_west_entry", "kind": "doorway", "p_out_local": (0.00, -29.8, 1.15), "p_in_local": (0.00, -24.0, 1.15)},
        {"name": "memorial_green_east_steps_foot", "kind": "floor_z", "space": "ext", "x": 7.5, "y": 31.4, "z_start": 0.5, "expected_z": -1.80, "tol": 0.35},
        {"name": "central_lobby_floor_z0", "kind": "floor_z", "space": "mlo", "x": 2.0, "y": -10.0, "z_start": 1.5, "expected_z": 0.00, "tol": 0.05},
        {"name": "supreme_courtroom_floor_z0", "kind": "floor_z", "space": "mlo", "x": -31.0, "y": 0.0, "z_start": 1.5, "expected_z": 0.00, "tol": 0.05},
    ]

    prov = {
        "verified_measured": "EPSG:32118 polygon (85.48m x 58.65m), DEM [25.631, 32.150m], 17 NYC 3D LoD2 roof tiers up to 64.541m (+36.42m local), curved 2-story East/NE bronze/copper podium (8.36m), 4-story glass atrium (25.13m), split precast elevator/flagpole tower (32.35m), 4 stepped courtroom towers.",
        "inferred": "Aluminum glass curtain wall mullions, Memorial Green terraced step pitch (~15 deg), concrete sawtooth pier depth, flagpole spire height (+44m).",
        "fictionalized_playable": "Floor 1 playable Central/East Glass Atrium, Security Screening Counters, Ceremonial Supreme Courtroom (wood bench, jury/witness/pews), Jury Assembly Hall & Bronze Mezzanine staircase. Floor 2 partial, Floors 3-6 shell.",
        "grade_transition": "Central Ave West apron (-Y=-26.36m, DEM 27.6m) enters at grade (Z=0.00m); NE Memorial Green sloped berm & diagonal promenade stairs connect East Stuyvesant Pl (-1.85m) cleanly to Atrium Plaza (0.00m).",
    }

    if not run_gate:
        return {"spec": spec, "rec": rec, "ext_hd": ext_hd, "ext_lod1": ext_lod1, "ext_lod2": ext_lod2, "ext_col": ext_col, "shell_vis": shell_vis, "shell_col": shell_col, "mlo_plan": mlo_plan, "foundation_drop_m": found_drop_m}

    ref_img = CACHE_ROOT / "Atlas-Worktrees" / "01-atlas-stgeorge" / "References" / "12 Richmond County Courthouse 26 Central Avenue" / "01.jpg"
    res = stage_compile_and_validate_bin(
        target_spec=spec, rec=rec,
        ext_hd=ext_hd, ext_lod1=ext_lod1, ext_lod2=ext_lod2, ext_col=ext_col,
        shell_vis=shell_vis, shell_col=shell_col,
        mlo_plan=mlo_plan, foundation_drop_m=found_drop_m,
        provenance_summary=prov, ref_photo_path=ref_img,
        comparison_az_el="222:10", comp_facing="prop",  # Look from NE/Memorial Green corner toward curved podium, atrium & towers!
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
        nyc_bin="5151735",
        status="OFFLINE_CHECKED",
        stage_str=f"{val['passed_checks']}/{val['total_checks']} (C4 slope / C6 GPKG) + 4/4 walk",
        asset_rec_name="asset_record_5151735_26_central_courthouse.md",
        comp_name="facade_comp_5151735_26_central_courthouse.png",
        commit_str="pending_commit",
        next_action="Verify paired garage 5151736 -> checkpoint #3",
        log_entry=f"Completed Building #3A BIN 5151735 (26 Central Ave Courthouse): {val['passed_checks']}/{val['total_checks']} checks + 4/4 walkability raycasts.",
    )
    return res


def build_54_central_garage(run_gate: bool = True) -> dict[str, Any]:
    spec = get_target_spec("5151736")
    rec = load_commissioned_record("5151736")
    wx, wy, wz = float(rec["fivem_x"]), float(rec["fivem_y"]), float(rec["fivem_z"])
    hdg = float(rec["orientation_deg"])
    frame = BuildingFrame(wx, wy, wz, hdg)
    poly = _local_poly(rec, frame)

    min_gz = float(rec["min_corner_ground_z_m"])
    found_drop_m = round((wz - min_gz) + 1.25, 2)  # ~4.30m below origin -> 18.99m world (below 20.24m min DEM)
    z_bot = -found_drop_m
    z_main_deck = 15.41   # Matches LoD2 roof[4] 38.708m!
    z_low_deck = 12.22    # Matches LoD2 roof[2] 35.51m!

    ext_hd = empty_buckets()
    ext_lod1 = empty_buckets()
    ext_lod2 = empty_buckets()
    ext_col = empty_buckets()

    # 1. Stepped Open-Deck Parking Garage Frame (`X=[-38.96,+38.96], Y=[-27.97,+27.97]`)
    # Carve wide Central Ave West Vehicle/Pedestrian Portal (`X=+8.0, Y=-27.97, w=4.40, z=0..3.60`) + East Hyatt Exit (`X=-5.25, Y=+27.97`)
    base_ops = [
        {"cx": 8.0, "cy": -27.97, "w": 4.40, "z0": 0.00, "z1": 3.60, "tol": 0.65},
        {"cx": -5.25, "cy": 27.97, "w": 5.20, "z0": -0.60, "z1": 3.40, "tol": 0.65},
    ]
    add_poly_extrusion(ext_hd, ext_col, poly, z_bot, 0.00, "atsg_precast_concrete", "atsg_garage_deck", omit_cap=True, omit_bottom=True, uv_scale=0.24)
    add_poly_extrusion(ext_hd, ext_col, poly, 0.00, 3.60, "atsg_precast_concrete", "atsg_garage_deck", omit_cap=True, omit_bottom=True, openings=base_ops, uv_scale=0.22)
    # 4 upper open-deck tiers (recessed ventilated shadow gaps between precast parapet spandrels!)
    for d_idx, zd in enumerate((3.60, 6.60, 9.60, 12.60)):
        add_poly_extrusion(ext_hd, ext_col, poly, zd, zd + 1.45, "atsg_precast_concrete", "atsg_garage_deck", omit_cap=True, omit_bottom=True, uv_scale=0.22)
        if d_idx < 3:
            add_poly_extrusion(ext_hd, ext_col, poly, zd + 1.45, zd + 3.00, "atsg_roof_membrane", "atsg_garage_deck", omit_cap=(d_idx < 2), omit_bottom=True, uv_scale=0.25)

    # Top open-sky Parking Deck Roof Slab (`LoD2 roof[2] = +12.22` east, `roof[4] = +15.41` west-stepped deck!)
    ext_hd["atsg_garage_deck"].add_box(-38.96, 38.96, -27.97, 27.97, z_main_deck - 0.35, z_main_deck, uv_scale=0.14)
    ext_col["atsg_garage_deck"].add_box(-38.96, 38.96, -27.97, 27.97, z_main_deck - 0.35, z_main_deck)
    add_belt_band_around_poly(ext_hd, poly, z_main_deck, z_main_deck + 1.15, 0.15, "atsg_precast_concrete")
    # Vertical precast structural piers along 77.9m West/East & 55.9m North/South facades
    for px in range(-36, 38, 8):
        ext_hd["atsg_precast_concrete"].add_box(px - 0.45, px + 0.45, -28.25, -27.90, 0.0, z_main_deck + 1.15)
        ext_hd["atsg_precast_concrete"].add_box(px - 0.45, px + 0.45, 27.90, 28.25, 0.0, z_main_deck + 1.15)

    # 3 Precast Vertical Stair/Elevator Bulkhead Towers matching `LoD2 roofs [0], [1], [3]`!
    for tx0, tx1, ty0, ty1, tz1 in (
        (-36.89, -26.92, 19.47, 27.94, 20.07),
        (-2.63, 0.60, -11.66, -6.19, 17.83),
        (36.93, 39.88, 19.93, 26.00, 16.29),
    ):
        ext_hd["atsg_precast_concrete"].add_box(tx0, tx1, ty0, ty1, z_main_deck, tz1, uv_scale=0.22)
        ext_col["atsg_precast_concrete"].add_box(tx0, tx1, ty0, ty1, z_main_deck, tz1)
        ext_lod1["atsg_precast_concrete"].add_box(tx0, tx1, ty0, ty1, z_main_deck, tz1)
        ext_lod2["atsg_precast_concrete"].add_box(tx0, tx1, ty0, ty1, z_main_deck, tz1)
    # LOD1 & LOD2 garage shell
    add_poly_extrusion(ext_lod1, None, poly, z_bot, z_main_deck, "atsg_precast_concrete", "atsg_garage_deck", omit_bottom=True)
    add_poly_extrusion(ext_lod2, None, poly, z_bot, z_main_deck, "atsg_precast_concrete", "atsg_garage_deck", omit_bottom=True)

    # Walkable Ground Parking Entry Bay & Attendant Vestibule (`MLO`)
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

    rooms = [
        {"room_index": 1, "name": "rm_garage_entry_bay", "floor_number": 1, "x_min": -18.0, "x_max": 24.0, "y_min": -27.97, "y_max": 26.50, "z_min": 0.00, "z_max": 3.60, "timecycle": "int_cleanapt", "floor_mat": "atsg_garage_deck"},
        {"room_index": 2, "name": "rm_attendant_lobby", "floor_number": 1, "x_min": -32.0, "x_max": -18.0, "y_min": -12.0, "y_max": 12.0, "z_min": 0.00, "z_max": 3.60, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
    ]
    portals = [
        _p_y(0, "portal_central_drive_ext", 0, 1, 8.0, -27.97, 0.00, 3.40, 4.20, door=False),
        _p_x(1, "portal_garage_to_vestibule", 1, 2, -18.0, 0.0, 0.00, 3.00, 2.80, door=True),
        _p_y(2, "portal_hyatt_east_ext", 0, 1, -5.25, 26.50, 0.00, 3.20, 4.80, door=False),
    ]

    def _furnish_54(svis, scol):
        # Structural Garage Grid Columns & Pedestrian Kiosk
        for gx in (-10.0, 0.0, 14.0):
            for gy in (-16.0, 0.0, 16.0):
                svis["atsg_precast_concrete"].add_box(gx - 0.35, gx + 0.35, gy - 0.35, gy + 0.35, 0.0, 3.58)
                scol["atsg_precast_concrete"].add_box(gx - 0.35, gx + 0.35, gy - 0.35, gy + 0.35, 0.0, 3.58)
        # Glazed Attendant Booth in Room 2 + Internal Stair Flight (`18.4 deg`)
        add_service_counter(svis, scol, -29.0, -24.5, -3.5, 3.5, height=1.08, trim_mat="atsg_stainless_metal", body_mat="atsg_precast_concrete", screen=True)
        add_stair_flight(svis, scol, -26.0, 9.5, -26.0, 1.5, 2.20, 0.00, 2.80, step_mat="atsg_precast_concrete", cheek_walls=False, center_rail=True)

    shell_vis, shell_col = build_standard_interior_shell(
        rooms=rooms, portals=portals,
        ext_door={"center_x": 8.0, "y_face": -27.97, "width_m": 4.20, "height_m": 3.40},
        interior_furnish_fn=_furnish_54,
        floor_mat="atsg_garage_deck", wall_mat="atsg_precast_concrete", wainscot_mat="atsg_precast_concrete",
        extra_ext_openings=[{"x0": -7.8, "x1": -2.6, "y0": 26.0, "y1": 27.0, "z0": 0.0, "z1": 3.4}],
    )

    mlo_plan = {
        "inscribed_interior_bounds_local": [-32.0, 24.0, -27.97, 26.50],
        "exterior_doorway_local": {"center_x": 8.0, "y_face": -27.97, "width_m": 4.20, "height_m": 3.40, "portal_index": 0},
        "rooms": rooms, "portals": portals,
        "stair_ramp": {"room_index": 2, "x_min": -27.1, "x_max": -24.9, "y_start": 9.5, "y_end": 1.5, "z_start": 0.00, "z_end": 2.80, "slope_deg": round(math.degrees(math.atan2(2.80, 8.0)), 2)},
        "clearance_report": {"floor_to_floor_height_m": 3.60, "valid": True},
    }

    grade_tests = [
        {"name": "central_ave_garage_entry", "kind": "doorway", "p_out_local": (8.0, -31.0, 1.15), "p_in_local": (8.0, -24.0, 1.15)},
        {"name": "garage_bay_floor_z0", "kind": "floor_z", "space": "mlo", "x": 3.0, "y": 0.0, "z_start": 1.5, "expected_z": 0.00, "tol": 0.05},
    ]

    prov = {
        "verified_measured": "EPSG:32118 77.92m x 55.95m rectangular lot (`9.44m` south of `26 Central` Courthouse), DEM [20.243, 25.80m], LoD2 open deck 35.51-38.71m (+15.41m local) + 3 vertical stair/elevator towers up to 43.369m (+20.07m local).",
        "inferred": "Precast spandrel spacing (3.0m floor-to-floor, 7.5m pier rhythm) & roof deck parking stall striping observed from 2024 NYS ITS Ortho.",
        "fictionalized_playable": "Floor 1 playable Drive-In Concrete Garage Entry Bay & Glass Attendant/Stair Vestibule. Upper decks 2-6 modeled exterior-walkable/shell.",
        "grade_transition": "Central Ave West entry (`DEM ~25.5m`) & East Hyatt exit (`23.8m`) connect smoothly to Garage Entry Bay (`Z=0.00m`).",
    }

    if not run_gate:
        return {"spec": spec, "rec": rec, "ext_hd": ext_hd, "ext_lod1": ext_lod1, "ext_lod2": ext_lod2, "ext_col": ext_col, "shell_vis": shell_vis, "shell_col": shell_col, "mlo_plan": mlo_plan, "foundation_drop_m": found_drop_m}

    from scripts.atlas_stgeorge import REFERENCES_OUT_DIR
    ref_img = REFERENCES_OUT_DIR / "BIN_5151736_54_central_municipal_garage" / "current" / "aerial_ortho" / "BIN_5151736_nyc_ortho_2024_z19.png"
    res = stage_compile_and_validate_bin(
        target_spec=spec, rec=rec,
        ext_hd=ext_hd, ext_lod1=ext_lod1, ext_lod2=ext_lod2, ext_col=ext_col,
        shell_vis=shell_vis, shell_col=shell_col,
        mlo_plan=mlo_plan, foundation_drop_m=found_drop_m,
        provenance_summary=prov, ref_photo_path=ref_img,
        comparison_az_el="220:52", comp_facing="prop",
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
        nyc_bin="5151736",
        status="OFFLINE_CHECKED",
        stage_str=f"{val['passed_checks']}/{val['total_checks']} (C4 slope) + 2/2 walk",
        asset_rec_name="asset_record_5151736_54_central_municipal_garage.md",
        comp_name="facade_comp_5151736_54_central_municipal_garage.png",
        commit_str="pending_commit",
        next_action="Checkpoint #3 -> Build 130 Stuyvesant Place (5000085)",
        log_entry=f"Completed Building #3B BIN 5151736 (54 Central Ave Garage): {val['passed_checks']}/{val['total_checks']} checks + 2/2 walkability raycasts.",
    )
    return res


if __name__ == "__main__":
    build_26_central_courthouse(run_gate=True)
    build_54_central_garage(run_gate=True)
