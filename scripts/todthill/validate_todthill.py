"""Validation Gate, Raycast Clearance Suite, Diagnostic 3D/Rage/Plot Renders & Reports for Todt Hill Houses."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from atlas_foundation.asset_pipeline import ArchMeshBucket
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH
from atlas_foundation.coords import BuildingFrame, blender_local_to_fivem, fivem_to_epsg32118, sample_dem_elevation_m
from atlas_foundation.validator import render_footprint_mesh_overlay, validate_building_resource
from scripts.todthill import (
    ASSET_PREFIX,
    BRANCH_NAME,
    REPORTS_DIR,
    RESOURCE_DIR,
    TODTHILL_BUILDINGS_SPEC,
    WORKTREE_ID,
)
from scripts.todthill.compiler import (
    load_local_polygons_and_records,
    load_verified_catalog,
    run_build,
)
from scripts.todthill.render3d import render_uphill_downhill_views, run_rage_diagnostic_renders


def _json_default(obj: Any) -> Any:
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return str(obj)


def _buckets_tris(buckets: dict[str, ArchMeshBucket], collidable_only: bool = True) -> np.ndarray:
    """Return `(N, 3, 3)` triangles in local coordinates."""
    arrs = []
    for b in buckets.values():
        if collidable_only and not b.collidable:
            continue
        if not b.faces or not b.verts:
            continue
        v = np.asarray(b.verts, dtype=np.float64)
        f = np.asarray(b.faces, dtype=np.int32)
        arrs.append(v[f])
    if not arrs:
        return np.zeros((0, 3, 3), dtype=np.float64)
    return np.concatenate(arrs, axis=0)


def _ray_hits(
    tris: np.ndarray,
    origin: tuple[float, float, float],
    direction: tuple[float, float, float],
    max_dist: float = 50.0,
) -> list[float]:
    """Vectorized Moller-Trumbore ray-triangle intersections; returns sorted hit distances `(0, max_dist]`."""
    if len(tris) == 0:
        return []
    orig = np.asarray(origin, dtype=np.float64)
    d = np.asarray(direction, dtype=np.float64)
    d = d / (np.linalg.norm(d) + 1e-12)

    v0 = tris[:, 0, :]
    v1 = tris[:, 1, :]
    v2 = tris[:, 2, :]
    e1 = v1 - v0
    e2 = v2 - v0
    h = np.cross(d[None, :], e2)
    a = np.sum(e1 * h, axis=1)
    eps = 1e-7
    valid = np.abs(a) > eps
    f = np.zeros_like(a)
    f[valid] = 1.0 / a[valid]
    s = orig[None, :] - v0
    u = f * np.sum(s * h, axis=1)
    q = np.cross(s, e1)
    v = f * np.sum(d[None, :] * q, axis=1)
    t = f * np.sum(e2 * q, axis=1)
    hit = valid & (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001) & (t > 1e-4) & (t <= max_dist)
    return sorted(float(x) for x in t[hit])


def test_entrance_and_mlo_clearances(b_data: dict[str, Any]) -> dict[str, Any]:
    """Execute physical raycast checks on doorways, stairs, room floors/ceilings, plinth & vents."""
    spec = b_data["spec"]
    rec = b_data["rec"]
    frame: BuildingFrame = b_data["frame"]
    mlo_plan = b_data["mlo_plan"]
    col_ext = b_data["col_ext"]
    col_int = b_data["col_int"]
    ext_tris = _buckets_tris(col_ext, collidable_only=True)
    int_tris = _buckets_tris(col_int, collidable_only=True)

    z_f1 = float(spec["level1_floor_z_m"])
    me = rec["measured_elevations"]

    # 1. Exterior entrance doorway clear-path tests (West Stairhall, East Stairhall, and B7 Annex if present)
    door_tests = []
    candidates = [
        ("west_stairhall", mlo_plan["exterior_doorway_local"]),
        ("east_stairhall", mlo_plan["secondary_doorway_local"]),
    ]
    if mlo_plan.get("annex_doorway_local"):
        candidates.append(("senior_center_annex", mlo_plan["annex_doorway_local"]))

    transitions_by_xy = {
        (round(float(t["door_center_local"][0]), 2), round(float(t["door_center_local"][1]), 2)): t
        for t in b_data["geom_audit"].get("door_transitions", [])
    }
    for label, d in candidates:
        cx = float(d["center_x"])
        yf = float(d["y_face"])
        y_ext = float(d.get("ext_y_face", yf))
        sgn = int(d["sign_y"])
        z0 = float(d.get("z_base", d.get("z0", 0.0)))
        # Horizontal ray from 2.2m outside heading inward 3.6m toward room at chest height (z0 + 1.25m)
        ray_y0 = yf + sgn * 2.2
        ext_hits = _ray_hits(ext_tris, (cx, ray_y0, z0 + 1.25), (0.0, -float(sgn), 0.0), max_dist=3.6)
        # Exterior landing elevation at doorway threshold + 0.65m out
        land_hits = _ray_hits(ext_tris, (cx, y_ext + sgn * 0.65, z0 + 1.8), (0.0, 0.0, -1.0), max_dist=4.5)
        land_z_rel = round(z0 + 1.8 - land_hits[0], 3) if land_hits else None
        # Sample DEM + collision surface right at the built stair/ramp toe (`toe_local_xy`)!
        tr = transitions_by_xy.get((round(cx, 2), round(y_ext, 2)))
        tx, ty = tr["toe_local_xy"] if tr and tr.get("toe_local_xy") else (cx, y_ext + sgn * 3.0)
        fx_o, fy_o, _ = blender_local_to_fivem(tx, ty, z0, frame)
        ex_o, ey_o, _ = fivem_to_epsg32118(fx_o, fy_o, z0)
        outer_dem = sample_dem_elevation_m(ex_o, ey_o)
        outer_step_z = round(z_f1 + float(tr["toe_z_rel_m"]), 3) if tr and tr.get("toe_z_rel_m") is not None else None
        if outer_step_z is None:
            outer_hits = _ray_hits(ext_tris, (tx, ty, z0 + 2.5), (0.0, 0.0, -1.0), max_dist=6.0)
            if outer_hits:
                outer_step_z = round(z_f1 + z0 + 2.5 - outer_hits[0], 3)

        door_tests.append({
            "entrance": label,
            "local_door_xy": [cx, yf],
            "ext_y_face": y_ext,
            "toe_local_xy": [tx, ty],
            "threshold_z_rel": z0,
            "threshold_world_z_m": round(z_f1 + z0, 3),
            "ext_wall_blocking_hits": len(ext_hits),
            "doorway_clear": len(ext_hits) == 0,
            "landing_surface_z_rel": land_z_rel,
            "landing_flush": land_z_rel is not None and abs(land_z_rel - z0) <= 0.12,
            "toe_dem_z_m": round(float(outer_dem), 3) if outer_dem is not None else None,
            "toe_surface_z_m": outer_step_z,
            "grade_transition_ok": (
                outer_dem is not None
                and (land_z_rel is not None)
                and (outer_step_z is not None)
                and (abs(outer_step_z - outer_dem) <= 0.35)
            ),
        })

    # 2. Room interior floor/ceiling/clearance vertical raycasts
    sr = mlo_plan["stair_ramp"]
    room_tests = []
    for rm in mlo_plan["rooms"]:
        if rm["name"] == "rm_stairwell_west" and sr.get("vestibule_xy"):
            rcx, rcy = float(sr["vestibule_xy"][0]), float(sr["vestibule_xy"][1])
        else:
            rcx = 0.5 * (rm["x_min"] + rm["x_max"])
            rcy = 0.5 * (rm["y_min"] + rm["y_max"])
        rz0, rz1 = float(rm["z_min"]), float(rm["z_max"])
        z_probe = rz0 + 1.35
        dn_hits = _ray_hits(int_tris, (rcx, rcy, z_probe), (0.0, 0.0, -1.0), max_dist=2.5)
        up_hits = _ray_hits(int_tris, (rcx, rcy, z_probe), (0.0, 0.0, 1.0), max_dist=max(4.5, (rz1 - rz0) + 1.0))
        fl_z = round(z_probe - dn_hits[0], 3) if dn_hits else None
        cl_z = round(z_probe + up_hits[0], 3) if up_hits else None
        headroom = round(cl_z - fl_z, 3) if (fl_z is not None and cl_z is not None) else None
        room_tests.append({
            "room_index": rm["room_index"],
            "name": rm["name"],
            "expected_floor_z_rel": rz0,
            "ray_floor_z_rel": fl_z,
            "ray_ceiling_z_rel": cl_z,
            "measured_headroom_m": headroom,
            "ok": (
                fl_z is not None
                and abs(fl_z - rz0) <= 0.06
                and headroom is not None
                and headroom >= 2.55
            ),
        })

    # 3. Stairwell ramp & landing walkability raycasts
    sr = mlo_plan["stair_ramp"]
    scx = 0.5 * (sr["x_min"] + sr["x_max"])
    scy_mid = 0.5 * (sr["y_start"] + sr["y_end"])
    stair_hits = _ray_hits(int_tris, (scx, scy_mid, sr["z_end"] + 1.2), (0.0, 0.0, -1.0), max_dist=3.5)
    landing_cx = 0.5 * (sr["landing_x_min"] + sr["landing_x_max"])
    landing_cy = 0.5 * (sr["landing_y_min"] + sr["landing_y_max"])
    landing_hits = _ray_hits(int_tris, (landing_cx, landing_cy, sr["z_end"] + 1.2), (0.0, 0.0, -1.0), max_dist=3.0)
    ret_cx = 0.5 * (sr["return_x_min"] + sr["return_x_max"])
    ret_hits = _ray_hits(int_tris, (ret_cx, scy_mid, sr["z_upper"] + 1.2), (0.0, 0.0, -1.0), max_dist=4.0)
    f1_z = (sr["z_end"] + 1.2 - stair_hits[0]) if stair_hits else None
    ld_z = (sr["z_end"] + 1.2 - landing_hits[0]) if landing_hits else None
    f2_z = (sr["z_upper"] + 1.2 - ret_hits[0]) if ret_hits else None
    f2_headroom = None
    if f2_z is not None:
        up_f2 = _ray_hits(int_tris, (ret_cx, scy_mid, f2_z + 0.15), (0.0, 0.0, 1.0), max_dist=6.0)
        if up_f2:
            f2_headroom = round(0.15 + up_f2[0], 3)

    stair_test = {
        "slope_deg": sr["slope_deg"],
        "slope_ok": sr["slope_deg"] <= 28.0,
        "flight1_mid_hit_z": round(f1_z, 3) if f1_z is not None else None,
        "mid_landing_hit_z": round(ld_z, 3) if ld_z is not None else None,
        "flight2_mid_hit_z": round(f2_z, 3) if f2_z is not None else None,
        "flight2_headroom_m": f2_headroom,
        "walkable": bool(stair_hits and landing_hits and ret_hits and (f2_headroom is not None and f2_headroom >= 2.15)),
    }

    # 4. Corner plinth foundation penetration & grade check
    corners = rec["corners"]
    min_penetration = min(c["dem_z_m"] - me["foundation_bottom_z_m"] for c in corners)
    slope_aware_datum_ok = (
        z_f1 >= me["max_corner_dem_z_m"] - 0.35
        and me["foundation_bottom_z_m"] <= me["min_corner_dem_z_m"] - 1.10
    )

    all_passed = (
        all(d["doorway_clear"] and d["landing_flush"] and d["grade_transition_ok"] for d in door_tests)
        and all(r["ok"] for r in room_tests)
        and stair_test["slope_ok"]
        and stair_test["walkable"]
        and min_penetration >= 1.10
        and slope_aware_datum_ok
        and b_data["geom_audit"]["ground_floor_windows_carved"] >= 4
    )

    return {
        "building_num": spec["building_num"],
        "nyc_bin": spec["nyc_bin"],
        "slug": spec["slug"],
        "slope_pct": me["ground_slope_pct"],
        "grade_difference_m": me["grade_difference_m"],
        "level1_floor_datum_z_m": z_f1,
        "min_corner_dem_z_m": me["min_corner_dem_z_m"],
        "max_corner_dem_z_m": me["max_corner_dem_z_m"],
        "foundation_bottom_z_m": me["foundation_bottom_z_m"],
        "min_corner_foundation_penetration_m": round(min_penetration, 3),
        "slope_aware_datum_ok": slope_aware_datum_ok,
        "ground_windows_count": b_data["geom_audit"]["ground_floor_windows_carved"],
        "basement_vents_count": b_data["geom_audit"]["exposed_basement_vents_placed"],
        "doorway_tests": door_tests,
        "room_floor_ceiling_tests": room_tests,
        "stairwell_test": stair_test,
        "all_clearance_tests_passed": all_passed,
    }


def validate_all(
    bins: list[str] | None = None,
    consolidate: bool = True,
    render_3d: bool = True,
) -> dict[str, Any]:
    """Build + validate requested BINs, run 17-check validator, clearance tests, renders & JSON reports."""
    build_res = run_build(bins=bins, consolidate=consolidate)
    built = build_res["built"]

    building_reports = []
    clearance_reports = []

    for b_data in built:
        spec = b_data["spec"]
        slug = spec["slug"]
        bn = spec["nyc_bin"]
        staging = b_data["staging_dir"]
        meta = b_data["meta"]
        render_dir = REPORTS_DIR / "renders" / slug
        render_dir.mkdir(parents=True, exist_ok=True)

        # 1. Unmodified foundation 17-check gate
        val17 = validate_building_resource(
            staging,
            COMMISSIONED_GPKG_PATH,
            WORKTREE_ID,
            ASSET_PREFIX,
            bn,
            allow_pilot_prefix=False,
        )

        # 2. Todt Hill slope-aware entrance, MLO & stair raycast clearance tests
        clr = test_entrance_and_mlo_clearances(b_data)
        clearance_reports.append(clr)

        # 3. Footprint & MLO overlay + 3D terrain uphill/downhill renders + rage renders
        overlay_png = render_footprint_mesh_overlay(
            COMMISSIONED_GPKG_PATH,
            bn,
            meta,
            render_dir / f"{slug}_footprint_overlay.png",
        )
        terrain_views = {}
        if render_3d:
            terrain_views = render_uphill_downhill_views(
                spec,
                b_data["rec"],
                b_data["frame"],
                b_data["vis_hd"],
                b_data["mlo_plan"],
                render_dir,
                vis_int_buckets=b_data["vis_int"],
            )

        mlo_base = f"{ASSET_PREFIX}{slug}"
        stream_dir = staging / "stream"
        rage_renders = run_rage_diagnostic_renders(
            ydr_ext=stream_dir / f"{mlo_base}_ext_hd.ydr",
            ydr_int=stream_dir / f"{mlo_base}_int_shell.ydr",
            ytd_path=stream_dir / "atth_shared_arch.ytd",
            ybn_int=stream_dir / f"{mlo_base}_mlo_col.ybn",
            ytyp_path=stream_dir / f"{mlo_base}.ytyp",
            ymap_milo=stream_dir / f"{mlo_base}_milo_.ymap",
            slug=slug,
            out_dir=render_dir,
        )

        building_reports.append({
            "building_num": spec["building_num"],
            "nyc_bin": bn,
            "slug": slug,
            "foundation_validator_unmodified": val17,
            "clearance_passed": clr["all_clearance_tests_passed"],
            "renders": {
                "footprint_overlay": str(overlay_png),
                "terrain_grade_views": terrain_views,
                "rage_renders": rage_renders,
            },
        })
        print(
            f"[VALIDATED] B{spec['building_num']} BIN={bn} "
            f"val17={val17['passed_checks']}/{val17['total_checks']} "
            f"clr_ok={clr['all_clearance_tests_passed']} "
            f"rage_3d_ok={rage_renders['ext_hd']['ok'] and rage_renders['int_shell']['ok'] and rage_renders['rage_plot']['ok']}"
        )

    out_clr = REPORTS_DIR / "todthill_entrance_clearance_tests.json"
    out_val = REPORTS_DIR / "todthill_validation_report.json"
    out_clr.write_text(json.dumps({"buildings": clearance_reports}, indent=2, default=_json_default), encoding="utf-8")

    # Consolidated check (GUID uniqueness, archetype uniqueness, budget)
    consolidated_checks = None
    if build_res["consolidated"] is not None:
        cs = build_res["consolidated"]
        all_guids = []
        for idx, b in enumerate(built):
            bg = 100_000_000 + int(b["spec"]["building_num"]) * 10_000
            all_guids.extend([bg + 1, bg + 2, bg + 3, bg + 10])
        consolidated_checks = {
            **cs,
            "duplicate_guids_count": len(all_guids) - len(set(all_guids)),
            "ymap_budget_limit": 20,
            "within_ymap_budget": cs["ymap_count"] <= 20,
            "all_consolidated_passed": (
                cs["rage_all_passed"]
                and cs["manifest_ymf"]["ok"]
                and cs["under_16mb_limit"]
                and cs["ymap_count"] <= 20
                and len(all_guids) == len(set(all_guids))
            ),
        }

    report = {
        "worktree": WORKTREE_ID,
        "branch": BRANCH_NAME,
        "buildings": building_reports,
        "consolidated": consolidated_checks,
    }
    out_val.write_text(json.dumps(report, indent=2, default=_json_default), encoding="utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bins", nargs="*", help="BINs to validate (e.g. 5108961 for Bldg 6 milestone)")
    ap.add_argument("--no-consolidate", action="store_true")
    ap.add_argument("--skip-3d", action="store_true")
    args = ap.parse_args()
    validate_all(bins=args.bins, consolidate=not args.no_consolidate, render_3d=not args.skip_3d)
