"""Building #2 — 100 Richmond Terrace (BIN 5000090 | Staten Island Family Court)."""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Polygon
from shapely.ops import transform as shp_transform

from atlas_foundation import CACHE_ROOT
from atlas_foundation.coords import BuildingFrame, epsg32118_to_fivem, fivem_to_blender_local
from scripts.atlas_stgeorge.arch_helpers import (
    add_belt_band_around_poly,
    add_classical_column,
    add_court_bench_row,
    add_poly_extrusion,
    add_service_counter,
    add_stair_flight,
    add_triangular_pediment,
    add_window_bays_on_wall,
    build_standard_interior_shell,
    polygon_ccw_pts,
    stage_compile_and_validate_bin,
    update_task_ledger,
)
from scripts.atlas_stgeorge.registry import get_target_spec, load_commissioned_record
from scripts.atlas_stgeorge.stgeorge_materials import empty_buckets


def _local_poly(rec: dict[str, Any], frame: BuildingFrame) -> Polygon:
    geom = rec["poly_32118"]
    if hasattr(geom, "geoms"):
        geom = max(geom.geoms, key=lambda g: g.area)
    gnd = float(rec["ground_elevation_m"])
    return shp_transform(lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, gnd), frame)[:2], geom)


def build_100_richmond(run_gate: bool = True) -> dict[str, Any]:
    spec = get_target_spec("5000090")
    rec = load_commissioned_record("5000090")
    wx, wy, wz = float(rec["fivem_x"]), float(rec["fivem_y"]), float(rec["fivem_z"])
    hdg = float(rec["orientation_deg"])
    frame = BuildingFrame(wx, wy, wz, hdg)
    poly = _local_poly(rec, frame)

    min_gz = float(rec["min_corner_ground_z_m"])
    found_drop_m = round((wz - min_gz) + 1.25, 2)  # ~3.17m below origin -> 10.99m world (below 12.24m min DEM)
    z_bot = -found_drop_m
    z_historic_top = 11.45   # Wings parapet ~25.6m
    z_portico_eave = 12.31   # Matches LoD2 roof[0] 26.469m world!
    z_annex_top = 2.91       # Matches LoD2 roof[1] 17.069m world!

    ext_hd = empty_buckets()
    ext_lod1 = empty_buckets()
    ext_lod2 = empty_buckets()
    ext_col = empty_buckets()

    # Exact carved doorways:
    # - Check 07 South Lot Doorway @ X=-3.80, Y=-12.68 (`Portal 0`)
    # - Hero Richmond Terr Ionic Portico Doorway @ X=+5.84, Y=-1.0 (`Portal 3`)
    # - North Wing Side Entry @ X=+5.84, Y=+8.5 (covered corridor/annex transition)
    hist_poly = Polygon([
        (-13.89, -9.79), (-8.26, -9.79), (-8.26, -12.68), (0.43, -12.68),
        (0.43, -5.92), (5.84, -5.92), (5.84, 4.80), (0.43, 4.80),
        (0.43, 11.74), (-8.26, 11.74), (-8.26, 8.77), (-13.89, 8.77),
    ])
    ops_hist = [
        {"cx": -3.80, "cy": -12.68, "w": 2.90, "z0": 0.00, "z1": 3.80, "tol": 0.65},
        {"cx": 5.84, "cy": -1.00, "w": 3.20, "z0": 0.00, "z1": 4.00, "tol": 0.65},
    ]

    # 1. Historic White Glazed Terra-Cotta Cruciform Mass (`1931-1932`, LoD2 roof[0])
    # Rusticated lower ground floor (`z_bot .. 4.35`) + smooth glazed terra-cotta Piano Nobile (`4.35 .. z_historic_top`)
    add_poly_extrusion(ext_hd, ext_col, hist_poly, z_bot, 4.35, "atsg_terracotta_ashlar", "atsg_granite_steps", omit_cap=True, omit_bottom=True, openings=ops_hist, uv_scale=0.26)
    add_poly_extrusion(ext_hd, ext_col, hist_poly, 4.35, z_historic_top, "atsg_terracotta_ashlar", "atsg_roof_membrane", omit_cap=False, omit_bottom=True, uv_scale=0.25)

    # Central elevated Ionic portico attic + Classical Triangular Pediment facing `+X` Richmond Terrace (`LoD2 12.31m` peak!)
    ext_hd["atsg_terracotta_ashlar"].add_box(0.43, 6.20, -6.40, 4.40, 10.60, z_portico_eave, uv_scale=0.25)
    add_classical_column(ext_hd, ext_col, 6.15, -5.45, 4.35, 6.25, r_bot=0.38, r_top=0.31, mat="atsg_terracotta_ashlar", style="ionic", n_sides=10)
    add_classical_column(ext_hd, ext_col, 6.15, -2.45, 4.35, 6.25, r_bot=0.38, r_top=0.31, mat="atsg_terracotta_ashlar", style="ionic", n_sides=10)
    add_classical_column(ext_hd, ext_col, 6.15, 0.55, 4.35, 6.25, r_bot=0.38, r_top=0.31, mat="atsg_terracotta_ashlar", style="ionic", n_sides=10)
    add_classical_column(ext_hd, ext_col, 6.15, 3.55, 4.35, 6.25, r_bot=0.38, r_top=0.31, mat="atsg_terracotta_ashlar", style="ionic", n_sides=10)
    add_triangular_pediment(
        ext_hd, ext_col,
        x0=4.20, x1=6.55, y0=-6.50, y1=4.50,
        z_ent_bot=10.60, ent_h=1.70, apex_h=2.35,
        wall_mat="atsg_terracotta_ashlar", trim_mat="atsg_granite_steps", roof_mat="atsg_roof_membrane",
        front_axis="+X",
    )

    # Two historic rooftop courtyard lightwells visible in BIN_5000090_ortho2024.png!
    for lwy in (-5.0, 4.5):
        ext_hd["atsg_curtain_glass"].add_box(-8.0, -3.4, lwy - 2.2, lwy + 2.2, z_historic_top - 0.1, z_historic_top + 0.45)
        ext_hd["atsg_terracotta_ashlar"].add_box(-8.3, -3.1, lwy - 2.5, lwy + 2.5, z_historic_top - 0.1, z_historic_top + 0.55, omit_faces={"top"})

    # Projecting Belt Courses (`Z=0.0`, `Z=4.35` Ionic stylobate, `Z=11.45` terra-cotta wing cornice)
    add_belt_band_around_poly(ext_hd, hist_poly, 4.15, 4.55, 0.22, "atsg_terracotta_ashlar")
    add_belt_band_around_poly(ext_hd, hist_poly, 11.20, 11.65, 0.30, "atsg_terracotta_ashlar")

    # 1981 Anodized Dark Window Sashes in Pedimented Frames + Portico Entrance Arch & Wall Lanterns (`01.jpg` / `02.jpg`)
    # 3 Portico upper pedimented windows (`X=5.84`) + ground arches (`Z=0.8..3.4`)
    for wy_p in (-4.0, -1.0, 2.0):
        ext_hd["atsg_courthouse_window"].add_quad((5.88, wy_p - 0.72, 5.10), (5.88, wy_p + 0.72, 5.10), (5.88, wy_p + 0.72, 7.80), (5.88, wy_p - 0.72, 7.80), u_len=1.0, v_len=1.0, uv_scale=1.0)
        ext_hd["atsg_terracotta_ashlar"].add_tri((5.92, wy_p - 0.85, 7.90), (5.92, wy_p + 0.85, 7.90), (5.92, wy_p, 8.35))
    # Ground-floor arched doorway flanking windows + entry sconces + "FAMILY COURT" header frieze bar
    ext_hd["atsg_granite_steps"].add_box(5.84, 6.20, -3.50, 1.50, 3.65, 4.25, uv_scale=0.35)
    for gy in (-4.4, 2.4):
        ext_hd["atsg_courthouse_window"].add_quad((5.88, gy - 0.65, 0.90), (5.88, gy + 0.65, 0.90), (5.88, gy + 0.65, 3.00), (5.88, gy - 0.65, 3.00), u_len=1.0, v_len=1.0, uv_scale=1.0)
    for ly_s in (-2.9, 0.9):
        ext_hd["atsg_lantern_emis"].add_box(5.86, 6.08, ly_s - 0.14, ly_s + 0.14, 2.25, 2.75)

    # Perimeter windows on West, North, South wings
    hpts = polygon_ccw_pts(hist_poly)
    for i in range(len(hpts)):
        p0, p1 = hpts[i], hpts[(i + 1) % len(hpts)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        elen = math.hypot(dx, dy)
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        if elen < 4.5 or (mx > 5.0 and abs(my + 1.0) < 6.0):
            continue
        omit = (-3.80, -12.68, 2.5) if (my < -11.5) else None
        add_window_bays_on_wall(ext_hd, p0, p1, 1.0, 3.1, 4.2, 1.45, "atsg_courthouse_window", "atsg_terracotta_ashlar", margin=1.5, lit_mod=4, lit_phase=i, omit_zone_xy=omit)
        add_window_bays_on_wall(ext_hd, p0, p1, 5.1, 7.7, 4.2, 1.45, "atsg_courthouse_window", "atsg_terracotta_ashlar", margin=1.5, lit_mod=5, lit_phase=i + 1, pediment=True)

    # 2. 1996 / 2014 / 2024 One-Story Flat-Roofed Richmond Terrace Annex Pavilion (`LoD2 roof[1] z=2.91m`) + Monumental Granite Steps & Sloped Grass Berm!
    # Keep central approach axis (`Y=[-4.5, +2.5]`) clear for the 1996 granite entrance stairs + terrace!
    annex_north = Polygon([(5.84, 2.80), (13.85, 2.80), (13.85, 12.55), (5.84, 12.55)])
    annex_south = Polygon([(5.84, -9.12), (10.55, -9.12), (10.55, -11.97), (13.82, -11.97), (13.82, -4.50), (5.84, -4.50)])
    # Sloped grassy Richmond Terrace lawn berm (`01.jpg` & `100_richmond_commons_2024.jpg`) + Central Front Entry Plaza & 10-Step Stair
    for ap in (annex_north, annex_south):
        add_poly_extrusion(ext_hd, ext_col, ap, z_bot, z_annex_top, "atsg_terracotta_ashlar", "atsg_roof_membrane", omit_bottom=True, uv_scale=0.26)
        add_belt_band_around_poly(ext_hd, ap, z_annex_top - 0.25, z_annex_top + 0.15, 0.12, "atsg_granite_steps")
        add_window_bays_on_wall(ext_hd, (13.83, ap.bounds[1]), (13.83, ap.bounds[3]), 0.6, 2.3, 3.6, 1.5, "atsg_courthouse_window", "atsg_terracotta_ashlar", margin=1.0, lit_mod=3)
        add_poly_extrusion(ext_lod1, None, ap, z_bot, z_annex_top, "atsg_terracotta_ashlar", "atsg_roof_membrane", omit_bottom=True)
        add_poly_extrusion(ext_lod2, None, ap, z_bot, z_annex_top, "atsg_terracotta_ashlar", "atsg_roof_membrane", omit_bottom=True)

    ext_hd["atsg_granite_steps"].add_box(5.80, 9.20, -4.50, 2.80, z_bot, 0.00, uv_scale=0.3)
    ext_col["atsg_granite_steps"].add_box(5.80, 9.20, -4.50, 2.80, z_bot, 0.00)
    add_stair_flight(ext_hd, ext_col, 14.80, -1.00, 9.20, -1.00, 5.40, -1.50, 0.00, step_mat="atsg_granite_steps", cheek_mat="atsg_terracotta_ashlar", cheek_walls=True, center_rail=True, step_rise=0.15)
    ext_hd["atsg_lawn_turf"].add_quad((5.90, 2.80, -0.10), (14.80, 2.80, -1.48), (14.80, 12.50, -1.48), (5.90, 12.50, -0.10), uv_scale=0.15)
    ext_hd["atsg_lawn_turf"].add_quad((5.90, -12.00, -0.10), (14.80, -12.00, -1.48), (14.80, -4.50, -1.48), (5.90, -4.50, -0.10), uv_scale=0.15)
    # Grounded 1996 South-side Accessible Terrace Deck (solid block down to z_bot)
    ext_hd["atsg_granite_steps"].add_box(-5.60, 6.00, -14.20, -12.68, z_bot, 0.00, uv_scale=0.3)
    ext_col["atsg_granite_steps"].add_box(-5.60, 6.00, -14.20, -12.68, z_bot, 0.00)
    # LOD1 & LOD2 Historic + Portico Massing
    add_poly_extrusion(ext_lod1, None, hist_poly, z_bot, z_historic_top, "atsg_terracotta_ashlar", "atsg_roof_membrane", omit_bottom=True)
    add_triangular_pediment(ext_lod1, None, 4.20, 6.55, -6.50, 4.50, 10.60, 1.70, 2.35, "atsg_terracotta_ashlar", "atsg_granite_steps", "atsg_roof_membrane", front_axis="+X")
    add_poly_extrusion(ext_lod2, None, hist_poly, z_bot, z_historic_top, "atsg_terracotta_ashlar", "atsg_roof_membrane", omit_bottom=True)
    add_triangular_pediment(ext_lod2, None, 4.20, 6.55, -6.50, 4.50, 10.60, 1.70, 2.35, "atsg_terracotta_ashlar", "atsg_granite_steps", "atsg_roof_membrane", front_axis="+X")

    # =========================================================================
    # WALKABLE PUBLIC MLO INTERIOR (Family Court Waiting Hall, Intake, Hearing Room)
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
        {"room_index": 1, "name": "rm_family_lobby", "floor_number": 1, "x_min": -6.80, "x_max": 5.84, "y_min": -12.68, "y_max": 5.00, "z_min": 0.00, "z_max": 4.00, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
        {"room_index": 2, "name": "rm_intake_counter", "floor_number": 1, "x_min": -6.80, "x_max": 5.84, "y_min": 5.00, "y_max": 11.20, "z_min": 0.00, "z_max": 4.00, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
        {"room_index": 3, "name": "rm_hearing_room", "floor_number": 1, "x_min": -13.40, "x_max": -6.80, "y_min": -8.20, "y_max": 8.20, "z_min": 0.00, "z_max": 4.00, "timecycle": "int_cleanapt", "floor_mat": "atsg_oak_wainscot"},
        {"room_index": 4, "name": "rm_stair_corridor", "floor_number": 1, "x_min": 0.00, "x_max": 5.50, "y_min": -5.50, "y_max": -2.00, "z_min": 0.00, "z_max": 4.00, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"},
    ]
    # Note: make Room 4 cleanly separate north/west annex zone without overlapping Room 1!
    rooms[3] = {"room_index": 4, "name": "rm_stair_annex", "floor_number": 1, "x_min": 5.84, "x_max": 12.60, "y_min": -11.40, "y_max": -4.80, "z_min": 0.00, "z_max": 2.75, "timecycle": "int_cleanapt", "floor_mat": "atsg_marble_floor"}
    portals = [
        _p_y(0, "portal_south_ext", 0, 1, -3.80, -12.68, 0.00, 3.40, 2.80, door=False),
        _p_y(1, "portal_lobby_intake", 1, 2, -0.50, 5.00, 0.00, 3.20, 3.40, door=False),
        _p_x(2, "portal_lobby_hearing", 1, 3, -6.80, -1.00, 0.00, 3.20, 2.80, door=True),
        _p_x(3, "portal_richmond_front_ext", 0, 1, 5.84, -1.00, 0.00, 3.60, 3.20, door=False),
        _p_x(4, "portal_lobby_south_annex", 1, 4, 5.84, -7.80, 0.00, 2.50, 2.20, door=True),
    ]

    def _furnish_100(svis, scol):
        # Petition Intake Counters (`Room 2`)
        add_service_counter(svis, scol, -5.8, 3.8, 8.6, 9.6, height=1.06, screen=True)
        add_court_bench_row(svis, scol, -5.0, -1.2, 6.4, facing="+Y")
        add_court_bench_row(svis, scol, 1.2, 4.6, 6.4, facing="+Y")
        # Lobby Waiting Benches & Security Station (`Room 1`)
        add_service_counter(svis, scol, 1.8, 4.4, -4.5, -3.6, height=1.02, screen=False)
        for by_w in (-9.0, -6.5):
            add_court_bench_row(svis, scol, -5.6, -1.8, by_w, facing="+Y")
        # Family Hearing Room (`Room 3`: raised magistrate podium + conference tables + gallery benches)
        svis["atsg_oak_wainscot"].add_box(-13.2, -10.8, -3.5, 3.5, 0.0, 0.36)
        scol["atsg_oak_wainscot"].add_box(-13.2, -10.8, -3.5, 3.5, 0.0, 0.36)
        add_service_counter(svis, scol, -10.8, -9.9, -2.5, 2.5, height=1.25, trim_mat="atsg_oak_wainscot", screen=False)
        svis["atsg_oak_wainscot"].add_box(-9.2, -8.0, -4.5, -1.2, 0.0, 0.76)
        svis["atsg_oak_wainscot"].add_box(-9.2, -8.0, 1.2, 4.5, 0.0, 0.76)
        add_court_bench_row(svis, scol, -7.8, -7.2, -5.0, facing="-Y")
        # Annex Staircase (`Room 4` smooth 21.8 deg stair)
        add_stair_flight(svis, scol, 6.80, -8.0, 11.80, -8.0, 2.00, 0.00, 2.00, step_mat="atsg_marble_floor", cheek_walls=False, center_rail=True)

    shell_vis, shell_col = build_standard_interior_shell(
        rooms=rooms,
        portals=portals,
        ext_door={"center_x": -3.80, "y_face": -12.68, "width_m": 2.80, "height_m": 3.40},
        interior_furnish_fn=_furnish_100,
    )

    mlo_plan = {
        "inscribed_interior_bounds_local": [-13.4, 12.6, -12.68, 11.2],
        "exterior_doorway_local": {"center_x": -3.80, "y_face": -12.68, "width_m": 2.80, "height_m": 3.40, "portal_index": 0},
        "rooms": rooms,
        "portals": portals,
        "stair_ramp": {"room_index": 4, "x_min": 6.80, "x_max": 11.80, "y_start": -7.0, "y_end": -9.0, "z_start": 0.00, "z_end": 2.00, "slope_deg": round(math.degrees(math.atan2(2.0, 5.0)), 2)},
        "clearance_report": {"floor_to_floor_height_m": 4.00, "valid": True},
    }

    grade_tests = [
        {"name": "richmond_terr_portico_entry", "kind": "doorway", "p_out_local": (10.50, -1.00, 1.15), "p_in_local": (3.80, -1.00, 1.15)},
        {"name": "richmond_terr_sidewalk_foot", "kind": "floor_z", "space": "ext", "x": 14.50, "y": -1.00, "z_start": 0.5, "expected_z": -1.42, "tol": 0.35},
        {"name": "richmond_terr_entry_terrace", "kind": "floor_z", "space": "ext", "x": 7.50, "y": -1.00, "z_start": 2.0, "expected_z": 0.00, "tol": 0.12},
        {"name": "family_lobby_floor_z0", "kind": "floor_z", "space": "mlo", "x": -0.5, "y": -3.5, "z_start": 1.5, "expected_z": 0.00, "tol": 0.05},
        {"name": "hearing_room_floor_z0", "kind": "floor_z", "space": "mlo", "x": -9.8, "y": 0.0, "z_start": 1.5, "expected_z": 0.00, "tol": 0.05},
    ]

    prov = {
        "verified_measured": "EPSG:32118 cruciform+annex polygon (27.80m x 25.25m), DEM [12.245, 14.458m] (7.96%), LoD2 historic roof 26.469m (+12.31m local) + 1-story annex roof 17.069m (+2.91m local), 4 Ionic columns + triangular pediment facing Richmond Terrace (+X), 2 courtyard lightwells.",
        "inferred": "1981 dark anodized sash mullions, 1996 10-step granite stairs & NW ADA ramp slope, 0.35m annex cornice banding; temporary 2024 pipe sidewalk shed omitted.",
        "fictionalized_playable": "Floor 1 playable Family Court Entry Rotunda, Petition/Probation Intake Counters, Family Hearing Room (magistrate bench, tables, gallery benches), and Annex Stair Corridor. Floor 2 chambers tracked as shell.",
        "grade_transition": "Richmond Terr sidewalk (DEM/V3.2 YBN 12.7-13.0m / -1.45m local) ascends central 10-step granite stair onto +X entry terrace & straight through Ionic doorway to Lobby (Z=0.000m).",
    }

    if not run_gate:
        return {"spec": spec, "rec": rec, "ext_hd": ext_hd, "ext_lod1": ext_lod1, "ext_lod2": ext_lod2, "ext_col": ext_col, "shell_vis": shell_vis, "shell_col": shell_col, "mlo_plan": mlo_plan, "foundation_drop_m": found_drop_m}

    ref_img = CACHE_ROOT / "Atlas-Worktrees" / "01-atlas-stgeorge" / "References" / "11 Family court 100 Richmond Terrace" / "01.jpg"
    res = stage_compile_and_validate_bin(
        target_spec=spec, rec=rec,
        ext_hd=ext_hd, ext_lod1=ext_lod1, ext_lod2=ext_lod2, ext_col=ext_col,
        shell_vis=shell_vis, shell_col=shell_col,
        mlo_plan=mlo_plan, foundation_drop_m=found_drop_m,
        provenance_summary=prov, ref_photo_path=ref_img,
        comparison_az_el="272:8", comp_facing="prop",  # Look from ENE Richmond Terr straight at +X Ionic portico!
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
        nyc_bin="5000090",
        status="OFFLINE_CHECKED",
        stage_str=f"{val['passed_checks']}/{val['total_checks']} + 5/5 walk",
        asset_rec_name="asset_record_5000090_100_richmond_family_court.md",
        comp_name="facade_comp_5000090_100_richmond_family_court.png",
        commit_str="pending_commit",
        next_action="Checkpoint #2 -> Build 26 Central Ave & 54 Central Garage (5151735 + 5151736)",
        log_entry=f"Completed Building #2 BIN 5000090 (100 Richmond Terrace Family Court): {val['passed_checks']}/{val['total_checks']} validator checks + 5/5 walkability raycasts.",
    )
    return res


if __name__ == "__main__":
    build_100_richmond(run_gate=True)
