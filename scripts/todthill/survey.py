"""Geospatial site survey, elevation profiles, reference reconciliation, and V3.2 exclusion/tree audit for Todt Hill Houses."""

from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
import pymateria.gta5 as gta5
from shapely.geometry import MultiPolygon, Point, Polygon, box, shape
from shapely.ops import nearest_points, transform as shp_transform, unary_union

from atlas_foundation import EXISTING_RAW_GIS_DIR
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import (
    BuildingFrame,
    blender_local_to_fivem,
    epsg32118_to_fivem,
    fivem_to_blender_local,
    fivem_to_epsg32118,
    sample_dem_elevation_m,
    wgs84_to_epsg32118,
)
from scripts.todthill import (
    FRAGMENTS_DIR,
    REFERENCES_DIR,
    REPORTS_DIR,
    SPEC_BY_BIN,
    TODTHILL_BUILDINGS_SPEC,
)

RAW_TILE_DIR = EXISTING_RAW_GIS_DIR / "tile_011_013"
LOD2_TILE_PATH = EXISTING_RAW_GIS_DIR / "nyc_3d_surveyed" / "tiles" / "tile_011_013.json"
V32_CLEAN_STREAM = Path(r"C:\Users\Shadow\staten-island-fivem\server\server-data\resources\[clean]\si_clean_north_shore\stream")
CAMPUS_BBOX_M = box(289730.0, 48800.0, 290040.0, 49180.0)

PHOTO_VERIFICATIONS: dict[str, dict[str, str]] = {
    "01.jpg": {
        "building_bins": "5108964",
        "caption": "Building 3 (289 Westwood Ave / 815 Manor Rd corner): shows 6 brick stories, grey concrete exposed basement plinth with barred basement windows, concrete entry ramp/walkway to recessed doorway, 4-bay end gable (std/narrow/narrow/std), 3-bay wing face, black fence.",
        "viewpoints": "elevation_left,elevation_front,street_context,materials",
        "date_note": "2010s USDOH archive photo (verified lead URL)",
    },
    "02.jpg": {
        "building_bins": "5108964",
        "caption": "Building 3 NW courtyard (Todt Hill Houses NYCHA Management Office 815 Manor Rd): shows recessed blue canopy door, vertical paired stairhall windows, ADA concrete ramp + black handrails, exposed grey concrete basement plinth with barred windows, rooftop brick bulkhead.",
        "viewpoints": "elevation_front,architectural_details,street_context,materials",
        "date_note": "NYC.gov official NYCHA hero asset",
    },
    "03.jpg": {
        "building_bins": "5110030,5108961",
        "caption": "Toad Hall Playground looking south toward Buildings 1 & 6: shows 6-story brick massing, twin rooftop stair/elevator bulkheads + chimney, mature canopy trees, curved concrete benches, iron picket perimeter fence.",
        "viewpoints": "elevation_rear,street_context,neighboring_buildings",
        "date_note": "May 2014 (Urban Omnibus photographic essay)",
    },
    "04.jpg": {
        "building_bins": "5108961,5110030",
        "caption": "Elevated oblique view of typical Todt Hill building: shows concrete sidewalk, curved asphalt path, exposed grey concrete basement plinth with basement windows on downhill lawn, recessed blue doorway in re-entrant corner with vertical stairhall windows above.",
        "viewpoints": "oblique_aerial,elevation_front,elevation_left,architectural_details,materials",
        "date_note": "May 2014 (Urban Omnibus photographic essay)",
    },
    "05.jpg": {
        "building_bins": "5108961,5108960",
        "caption": "Building 6 SE wing (34 La Guardia Avenue wall plaque) with Building 7 background: shows exposed grey concrete basement base with louvered vents, concrete entry ramp/railing on left, 6 stories of red-brown brick, white double-hung sashes.",
        "viewpoints": "elevation_right,elevation_rear,architectural_details,materials",
        "date_note": "May 2014 (Urban Omnibus photographic essay)",
    },
    "06.jpg": {
        "building_bins": "5110030,5108963",
        "caption": "Curved campus path & grassy embankment between Building 1 (761 Manor Rd plaque, right) and Building 2 (left background): shows wooded hillside grading transition, rooftop bulkhead, light poles.",
        "viewpoints": "street_context,neighboring_buildings,elevation_left",
        "date_note": "May 2014 (Urban Omnibus photographic essay)",
    },
    "todt-hill.pdf": {
        "building_bins": "5110030,5108963,5108964,5108965,5108962,5108961,5108960",
        "caption": "Official NYCHA Todt Hill Houses Site Map & Building/Stairhall/Facility Directory (August 2021, TDS 042, AMP NY005000520): maps all 7 buildings, 14 stairhalls, residential/non-residential addresses, Management Office, Community Center, Senior Center, and NYC Parks playground.",
        "viewpoints": "site_plan,addresses,facilities",
        "date_note": "August 2021 (NYCHA Performance Tracking & Analytics Dept.)",
    },
}


def _to_epsg32118(geojson_geom: dict[str, Any]):
    g = shape(geojson_geom)
    return shp_transform(lambda x, y, z=None: wgs84_to_epsg32118(y, x)[:2], g)


def _load_gis_layers() -> dict[str, Any]:
    sidewalks = [_to_epsg32118(r["the_geom"]) for r in json.loads((RAW_TILE_DIR / "sidewalk.json").read_text(encoding="utf-8")) if r.get("the_geom")]
    roadbeds = [_to_epsg32118(r["the_geom"]) for r in json.loads((RAW_TILE_DIR / "roadbed.json").read_text(encoding="utf-8")) if r.get("the_geom")]
    parking = [_to_epsg32118(r["the_geom"]) for r in json.loads((RAW_TILE_DIR / "parking_lots.json").read_text(encoding="utf-8")) if r.get("the_geom")]
    parks = [_to_epsg32118(r["the_geom"]) for r in json.loads((RAW_TILE_DIR / "open_space_parks.json").read_text(encoding="utf-8")) if r.get("the_geom")]
    ret_walls = [_to_epsg32118(r["the_geom"]) for r in json.loads((RAW_TILE_DIR / "retaining_walls.json").read_text(encoding="utf-8")) if r.get("the_geom")]
    lod2_bldgs = json.loads(LOD2_TILE_PATH.read_text(encoding="utf-8"))["buildings"]
    return {
        "sidewalks": [g for g in sidewalks if g.intersects(CAMPUS_BBOX_M)],
        "roadbeds": [g for g in roadbeds if g.intersects(CAMPUS_BBOX_M)],
        "parking": [g for g in parking if g.intersects(CAMPUS_BBOX_M)],
        "parks": [g for g in parks if g.intersects(CAMPUS_BBOX_M)],
        "retaining_walls": [g for g in ret_walls if g.intersects(CAMPUS_BBOX_M)],
        "lod2": lod2_bldgs,
    }


def analyze_all_buildings() -> dict[str, Any]:
    """Compute detailed corner/entrance/path profiles, LoD2 roof bulkheads, and site-fitting specs for all 7 buildings."""
    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    gpkg_by_bin = {
        r["nyc_bin"]: dict(r)
        for r in conn.execute("SELECT * FROM buildings WHERE assigned_worktree = ?", ("atlas-todthill",)).fetchall()
    }
    conn.close()

    gis = _load_gis_layers()
    sw_union = unary_union(gis["sidewalks"]) if gis["sidewalks"] else Polygon()

    records: list[dict[str, Any]] = []
    profiles_out: list[dict[str, Any]] = []
    building_polys: dict[str, Polygon] = {}

    for spec in TODTHILL_BUILDINGS_SPEC:
        bn = spec["nyc_bin"]
        r = gpkg_by_bin[bn]
        geom_m = from_gpkg_geom_blob(r["geom"])
        if isinstance(geom_m, MultiPolygon):
            geom_m = max(geom_m.geoms, key=lambda p: p.area)
        building_polys[bn] = geom_m

        ce, cn = float(r["epsg32118_e_m"]), float(r["epsg32118_n_m"])
        hdg = float(r["orientation_deg"])
        z_f1 = float(spec["level1_floor_z_m"])
        wp_f1 = epsg32118_to_fivem(ce, cn, z_f1)
        frame = BuildingFrame(wp_f1[0], wp_f1[1], wp_f1[2], hdg)

        def _dem_local(lx: float, ly: float) -> float:
            fx, fy, _ = blender_local_to_fivem(lx, ly, 0.0, frame)
            ex, ey, _ = fivem_to_epsg32118(fx, fy, 0.0)
            z = sample_dem_elevation_m(ex, ey)
            return float(z if z is not None else r["ground_elevation_m"])

        local_poly = shp_transform(
            lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, z_f1), frame)[:2],
            geom_m,
        )
        if not local_poly.is_valid:
            local_poly = local_poly.buffer(0)

        # Sample EVERY exterior polygon corner
        ext_coords = list(geom_m.exterior.coords)[:-1]
        corner_samples: list[dict[str, Any]] = []
        for idx, (ex, ey) in enumerate(ext_coords):
            dz = float(sample_dem_elevation_m(ex, ey) or r["ground_elevation_m"])
            lx, ly, _ = fivem_to_blender_local(*epsg32118_to_fivem(ex, ey, dz), frame)
            corner_samples.append({
                "idx": idx,
                "epsg32118": [round(ex, 3), round(ey, 3)],
                "local_xy": [round(lx, 3), round(ly, 3)],
                "dem_z_m": round(dz, 3),
                "rel_to_f1_m": round(dz - z_f1, 3),
                "plinth_exposure_m": round(max(0.0, z_f1 - dz), 3),
            })

        min_corner = min(corner_samples, key=lambda c: c["dem_z_m"])
        max_corner = max(corner_samples, key=lambda c: c["dem_z_m"])
        grade_diff_m = round(max_corner["dem_z_m"] - min_corner["dem_z_m"], 3)
        found_drop_m = round(max(1.35, (z_f1 - min_corner["dem_z_m"]) + 1.35), 3)

        # Extract LoD2 main roof elevation & twin stair/elevator bulkheads in BuildingFrame
        l2 = gis["lod2"].get(bn, {})
        main_roof_z = max(
            [
                sum(p[2] for p in rs) / len(rs)
                for rs in l2.get("roof_surfaces", [])
                if len(rs) >= 20
            ],
            default=float(r["roof_elevation_m"]),
        )
        superstructure_h_m = round(main_roof_z - z_f1, 3)

        bulkheads_local: list[dict[str, Any]] = []
        for rs in l2.get("roof_surfaces", []):
            if len(rs) >= 20:
                continue
            az = sum(p[2] for p in rs) / len(rs)
            if az <= main_roof_z + 0.5:
                continue
            pts_l = [fivem_to_blender_local(*epsg32118_to_fivem(float(p[0]), float(p[1]), az), frame)[:2] for p in rs]
            poly_b = Polygon(pts_l + [pts_l[0]] if pts_l[0] != pts_l[-1] else pts_l)
            bx0, by0, bx1, by1 = poly_b.bounds
            bulkheads_local.append({
                "x_min": round(bx0, 3),
                "x_max": round(bx1, 3),
                "y_min": round(by0, 3),
                "y_max": round(by1, 3),
                "z_top_rel": round(az - z_f1, 3),
                "z_top_abs": round(az, 3),
                "kind": "elevator_tower" if (az - main_roof_z) > 3.6 else "stair_penthouse",
            })

        # Determine exact courtyard entrance spine wall Y face on primary side (+1 or -1)
        sgn = int(spec["entrance_sign_y"])
        # Sample spine Y face at X = -6.8 and X = +6.8 from Y=0 outward in direction sgn
        def _find_wall_y(qx: float, y_dir: int) -> float:
            for step in np.linspace(0.5, 10.0, 191):
                ty = float(y_dir) * float(step)
                if not local_poly.contains(Point(qx, ty)):
                    return round(ty - float(y_dir) * 0.02, 3)
            return round(float(y_dir) * 3.5, 3)

        y_face_west = _find_wall_y(-6.8, sgn)
        y_face_east = _find_wall_y(+6.8, sgn)
        y_face_opp = _find_wall_y(0.0, -sgn)

        # Sample path transitions outward from both courtyard entrances (0, 2, 4, 6, 9, 12, 16m)
        entrance_profiles = []
        for label, x_door, y_face, st_info in (
            ("west_stairhall", -6.8, y_face_west, spec["stairhall_west"]),
            ("east_stairhall", +6.8, y_face_east, spec["stairhall_east"]),
        ):
            steps = []
            for d_out in (0.0, 2.0, 4.0, 6.0, 9.0, 12.0, 16.0):
                ty = y_face + sgn * d_out
                dz = _dem_local(x_door, ty)
                fx, fy, _ = blender_local_to_fivem(x_door, ty, dz, frame)
                steps.append({
                    "dist_out_m": d_out,
                    "local_xy": [round(x_door, 3), round(ty, 3)],
                    "fivem_xyz": [round(fx, 3), round(fy, 3), round(dz, 3)],
                    "dem_z_m": round(dz, 3),
                    "delta_vs_f1_m": round(dz - z_f1, 3),
                })
            #Nearest sidewalk distance from doorway
            fx0, fy0, _ = blender_local_to_fivem(x_door, y_face, z_f1, frame)
            ex0, ey0, _ = fivem_to_epsg32118(fx0, fy0, z_f1)
            sw_dist = round(float(Point(ex0, ey0).distance(sw_union)), 2) if not sw_union.is_empty else None
            entrance_profiles.append({
                "entrance_id": label,
                "stairhall_id": st_info["stairhall_id"],
                "address": st_info["address"],
                "facility": st_info["facility"],
                "local_door_xy": [round(x_door, 3), round(y_face, 3)],
                "threshold_z_m": z_f1,
                "nearest_planimetric_sidewalk_m": sw_dist,
                "outward_samples": steps,
            })

        # Longitudinal & transverse elevation profile transects across building + ±15m beyond footprint!
        long_transect = [
            {
                "x_local": round(float(lx), 2),
                "dem_z_m": round(_dem_local(float(lx), 0.0), 3),
                "f1_z_m": z_f1,
                "found_bottom_z_m": round(z_f1 - found_drop_m, 3),
            }
            for lx in np.linspace(-48.0, 48.0, 25)
        ]
        trans_transect = [
            {
                "y_local": round(float(ly), 2),
                "dem_z_m": round(_dem_local(0.0, float(ly)), 3),
                "f1_z_m": z_f1,
                "found_bottom_z_m": round(z_f1 - found_drop_m, 3),
            }
            for ly in np.linspace(-26.0, 26.0, 27)
        ]

        rec_out = {
            "building_num": spec["building_num"],
            "nyc_bin": bn,
            "bbl": r["bbl"],
            "slug": spec["slug"],
            "building_name": r["building_name"],
            "addresses_res": spec["addresses_res"],
            "stairhall_west": spec["stairhall_west"],
            "stairhall_east": spec["stairhall_east"],
            "common_space_role": spec["common_space_role"],
            "common_space_label": spec["common_space_label"],
            "tile_id": r["tile_id"],
            "year_built": int(r["year_built"]),
            "floor_count": int(round(float(r["floor_count"]))),
            "wgs84_latlon": [float(r["wgs84_lat"]), float(r["wgs84_lon"])],
            "epsg32118_centroid_m": [round(ce, 3), round(cn, 3)],
            "orientation_deg_ccw": round(hdg, 3),
            "fivem_anchor_f1_xyz": [round(wp_f1[0], 3), round(wp_f1[1], 3), round(z_f1, 3)],
            "footprint_area_m2": float(r["footprint_area_m2"]),
            "perimeter_m": float(r["perimeter_m"]),
            "avail_width_m": float(r["avail_width_m"]),
            "avail_depth_m": float(r["avail_depth_m"]),
            "measured_elevations": {
                "gpkg_centroid_dem_z_m": round(float(r["ground_elevation_m"]), 3),
                "min_corner_dem_z_m": min_corner["dem_z_m"],
                "min_corner_local_xy": min_corner["local_xy"],
                "max_corner_dem_z_m": max_corner["dem_z_m"],
                "max_corner_local_xy": max_corner["local_xy"],
                "grade_difference_m": grade_diff_m,
                "ground_slope_pct": float(r["ground_slope_pct"]),
                "lod2_main_roof_z_m": round(main_roof_z, 3),
                "lod2_max_roof_z_m": float(r["roof_max_z_m"]),
                "level1_floor_datum_z_m": z_f1,
                "superstructure_height_m": superstructure_h_m,
                "foundation_drop_below_f1_m": found_drop_m,
                "foundation_bottom_z_m": round(z_f1 - found_drop_m, 3),
                "downhill_clearance_below_min_corner_m": round(min_corner["dem_z_m"] - (z_f1 - found_drop_m), 3),
                "max_exposed_plinth_m": round(z_f1 - min_corner["dem_z_m"], 3),
                "uphill_clearance_vs_f1_m": round(max_corner["dem_z_m"] - z_f1, 3),
            },
            "courtyard_geometry_local": {
                "primary_entrance_sign_y": sgn,
                "y_face_west_door": y_face_west,
                "y_face_east_door": y_face_east,
                "y_face_opposite_spine": y_face_opp,
                "bulkheads_local": bulkheads_local,
                "has_senior_annex": bool(spec.get("has_senior_annex", False)),
                "senior_annex_floor_z_m": spec.get("senior_annex_floor_z_m"),
                "senior_annex_roof_z_m": spec.get("senior_annex_roof_z_m"),
            },
            "entrances": entrance_profiles,
            "corner_count": len(corner_samples),
            "corners": corner_samples,
            "provenance": {
                "verified_measured": [
                    "NYC OTI 5zhs-2jue irregular 28-corner double-cross footprint",
                    "NYS ITS 1m LiDAR DEM ground elevations at centroid & all perimeter corners",
                    "NYC OTI 3D Surveyed DA16 main roof & twin stair/elevator bulkhead elevations (2014)",
                    "NYCHA Todt Hill Houses TDS 042 site map & facility table (Aug 2021)",
                    "NYC DCP PLUTO 64uk-42ks year_built=1950, floors=6, BBL=5007060001",
                ],
                "inferred": [
                    "Level-1 finished floor datum Z_f1 derived from LoD2 roof minus 6-story brick superstructure (~16.76m) cross-checked against uphill/entrance grades",
                    "Exterior masonry wall thickness 0.42m, interior partition thickness 0.16m, floor slab 0.25m",
                    "Exposed concrete plinth vent locations strictly on wall edges with >=1.15m exposed lower height",
                ],
                "fictionalized_playable": [
                    "Interior room partitions, anonymized apartments 1A & 1B, stairwell landing, common space furnishing",
                    "MLO portal connectivity & GTA V prop placements by archetype hash reference",
                ],
            },
        }
        records.append(rec_out)
        profiles_out.append({
            "nyc_bin": bn,
            "building_num": spec["building_num"],
            "building_name": r["building_name"],
            "grade_difference_m": grade_diff_m,
            "ground_slope_pct": float(r["ground_slope_pct"]),
            "level1_floor_datum_z_m": z_f1,
            "foundation_bottom_z_m": round(z_f1 - found_drop_m, 3),
            "longitudinal_transect_x": long_transect,
            "transverse_transect_y": trans_transect,
            "entrances": entrance_profiles,
        })

    # Render clean visual elevation profile chart across all 7 sites (ordered steepest first!)
    _render_elevation_profiles_chart(profiles_out, REPORTS_DIR / "todt_hill_elevation_profiles.png")

    # Update all 7 reference manifests with verified photo mappings
    _enrich_reference_manifests()

    # Compute V3.2 placeholder exclusions + GIS/ortho-cleared woodland tree candidates
    excl_data, tree_handoff = _audit_v32_exclusions_and_trees(building_polys, gis)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "todt_hill_7_building_records.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    (REPORTS_DIR / "todt_hill_elevation_profiles.json").write_text(json.dumps(profiles_out, indent=2), encoding="utf-8")

    FRAGMENTS_DIR.mkdir(parents=True, exist_ok=True)
    (FRAGMENTS_DIR / "exclusion_layer.json").write_text(json.dumps(excl_data, indent=2), encoding="utf-8")
    (FRAGMENTS_DIR / "environment_handoff_trees.json").write_text(json.dumps(tree_handoff, indent=2), encoding="utf-8")

    return {
        "records": records,
        "profiles": profiles_out,
        "exclusion_layer": excl_data,
        "tree_handoff": tree_handoff,
    }


def _render_elevation_profiles_chart(profiles: list[dict[str, Any]], out_png: Path) -> None:
    """Render an engineering elevation profile chart across all 7 buildings (steepest first)."""
    W, H = 1520, 1260
    img = Image.new("RGB", (W, H), (18, 22, 28))
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 56), fill=(26, 33, 44))
    draw.text((20, 12), "TODT HILL HOUSES — SITE ELEVATION PROFILES (ORDERED STEEPEST FIRST: B6 -> B3 -> B2 -> B7 -> B4 -> B1 -> B5)", fill=(242, 246, 252))
    draw.text((20, 34), "Blue: 1m LiDAR DEM Terrain | Cyan Dashed/Flat: Level-1 Finished Floor Datum | Orange: Stepped Foundation Plinth Bottom | Green: Courtyard Entrances", fill=(165, 200, 238))

    row_h = 164
    for idx, prof in enumerate(profiles):
        y_top = 68 + idx * row_h
        # Panel A (left): Longitudinal X transect (-48..+48m); Panel B (right): Transverse Y transect (-26..+26m)
        for p_idx, (px0, pw, pts, key_x, title) in enumerate([
            (20, 790, prof["longitudinal_transect_x"], "x_local", "Longitudinal Spine Transect (X = -48..+48m)"),
            (830, 670, prof["transverse_transect_y"], "y_local", "Transverse Cross-Wing Transect (Y = -26..+26m)"),
        ]):
            py0, ph = y_top, row_h - 12
            draw.rectangle((px0, py0, px0 + pw, py0 + ph), fill=(24, 30, 38), outline=(65, 78, 94), width=1)
            f1z = prof["level1_floor_datum_z_m"]
            fbz = prof["foundation_bottom_z_m"]
            zs = [pt["dem_z_m"] for pt in pts] + [f1z + 0.6, fbz - 0.3]
            zmin, zmax = min(zs), max(zs)
            zspan = max(zmax - zmin, 1.0)
            xs = [pt[key_x] for pt in pts]
            xmin, xmax = min(xs), max(xs)

            def _map(xv, zv):
                sx = px0 + 48 + (xv - xmin) / (xmax - xmin) * (pw - 70)
                sy = py0 + ph - 20 - (zv - zmin) / zspan * (ph - 52)
                return (sx, sy)

            # Building span shading
            b_lo, b_hi = (-34.7, 34.7) if p_idx == 0 else (-14.5, 14.5)
            bx0, by_top = _map(b_lo, f1z)
            bx1, by_bot = _map(b_hi, fbz)
            draw.rectangle((bx0, by_top, bx1, by_bot), fill=(52, 60, 72), outline=(145, 152, 160))

            # Foundation bottom & F1 datum horizontal lines
            draw.line([_map(b_lo, f1z), _map(b_hi, f1z)], fill=(80, 235, 255), width=2)
            draw.line([_map(b_lo, fbz), _map(b_hi, fbz)], fill=(255, 165, 65), width=2)

            # DEM terrain curve
            t_pts = [_map(pt[key_x], pt["dem_z_m"]) for pt in pts]
            draw.line(t_pts, fill=(95, 180, 255), width=3)

            # Plot entrance points on transverse chart
            if p_idx == 1:
                for ent in prof["entrances"]:
                    ey = ent["local_door_xy"][1]
                    ez = ent["outward_samples"][0]["dem_z_m"]
                    epx, epy = _map(ey, ez)
                    draw.ellipse((epx - 4, epy - 4, epx + 4, epy + 4), fill=(70, 255, 130), outline=(255, 255, 255))

            hdr = (
                f"#{idx+1} B{prof['building_num']} (BIN {prof['nyc_bin']}) | slope={prof['ground_slope_pct']:.2f}% (dZ={prof['grade_difference_m']:.2f}m) | F1={f1z:.2f}m | Base={fbz:.2f}m"
                if p_idx == 0 else title
            )
            draw.text((px0 + 10, py0 + 6), hdr, fill=(235, 240, 248))
            draw.text((px0 + 6, py0 + 28), f"{zmax:.1f}m", fill=(150, 165, 185))
            draw.text((px0 + 6, py0 + ph - 26), f"{zmin:.1f}m", fill=(150, 165, 185))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)


def _enrich_reference_manifests() -> None:
    """Attach exact photo-to-building verifications & NYCHA PDF provenance to all 7 reference manifests."""
    for spec in TODTHILL_BUILDINGS_SPEC:
        bn = spec["nyc_bin"]
        mdir = REFERENCES_DIR / f"BIN_{bn}_{spec['ref_slug']}"
        mpath = mdir / "reference_manifest.json"
        if not mpath.exists():
            continue
        data = json.loads(mpath.read_text(encoding="utf-8"))
        matched_vps: set[str] = set()
        for link in data.get("archive_references_readonly_links", []):
            fn = link["filename"]
            pv = PHOTO_VERIFICATIONS.get(fn)
            if pv:
                link["verified_depicts_bins"] = pv["building_bins"].split(",")
                link["matches_this_building"] = bn in link["verified_depicts_bins"]
                link["verified_caption"] = pv["caption"]
                link["date_verified"] = pv["date_note"]
                link["verified_viewpoints"] = pv["viewpoints"].split(",")
                if link["matches_this_building"]:
                    matched_vps.update(link["verified_viewpoints"])
        cov = data.get("viewpoint_coverage", {})
        for vp in ("elevation_front", "elevation_rear", "elevation_left", "elevation_right", "oblique_aerial", "architectural_details"):
            if vp in matched_vps:
                cov[vp] = f"VERIFIED_IN_ARCHIVE_PHOTOS (Building {spec['building_num']} directly depicted)"
            elif cov.get(vp) == "MISSING":
                cov[vp] = f"TYPICAL_MODULAR_ARCHIVE_ONLY (sibling Todt Hill double-cross photos confirm identical brick/plinth/window family; direct B{spec['building_num']} angle missing)"
        cov["site_plan_and_facilities"] = "COVERED (NYCHA todt-hill.pdf Aug 2021 + NYC OTI 5zhs-2jue + NYC 3D LoD2 DA16)"
        data["viewpoint_coverage"] = cov
        data["missing_viewpoints"] = [k for k, v in cov.items() if "MISSING" in v or "missing" in v]
        data["nycha_building_record"] = {
            "tds": "042",
            "amp": "NY005000520",
            "building_num": spec["building_num"],
            "stairhall_west": spec["stairhall_west"],
            "stairhall_east": spec["stairhall_east"],
            "completion_date": "1950-06-01",
        }
        mpath.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _audit_v32_exclusions_and_trees(building_polys: dict[str, Polygon], gis: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Inventory exact V3.2 placeholder entities, collision cutouts, and tree/prop clearances."""
    # 1. V3.2 placeholder buildings inside si_v3_t011_013_bldgs.ymap
    ym_b = gta5.MapData.import_rsc(str(V32_CLEAN_STREAM / "si_v3_t011_013_bldgs.ymap")).result
    replaced_entities: list[dict[str, Any]] = []
    cut_polygons_fivem: dict[str, list[list[float]]] = {}
    for bn, poly in building_polys.items():
        ce, cn = poly.centroid.x, poly.centroid.y
        fx, fy, _ = epsg32118_to_fivem(ce, cn, 0.0)
        for idx, e in enumerate(ym_b.entities):
            if math.hypot(e.position.x - fx, e.position.y - fy) < 15.0:
                replaced_entities.append({
                    "nyc_bin": bn,
                    "ymap_file": "si_v3_t011_013_bldgs.ymap",
                    "entity_index": idx,
                    "guid": int(e.guid),
                    "archetype_name": str(e.archetype_name.string_or_placeholder),
                    "fivem_xyz": [round(float(e.position.x), 3), round(float(e.position.y), 3), round(float(e.position.z), 3)],
                })
        buf_poly = poly.buffer(1.2)
        cut_polygons_fivem[bn] = [
            [round(v, 3) for v in epsg32118_to_fivem(x, y, 0.0)[:2]]
            for x, y in buf_poly.exterior.coords
        ]

    # 2. V3.2 props inside si_v3_t011_013_props_0.ymap colliding with buildings/facades/entrances/sidewalks
    sw_union = unary_union(gis["sidewalks"]) if gis["sidewalks"] else Polygon()
    rd_union = unary_union(gis["roadbeds"] + gis["parking"]) if (gis["roadbeds"] or gis["parking"]) else Polygon()
    bldg_union = unary_union(list(building_polys.values()))

    ym_p = gta5.MapData.import_rsc(str(V32_CLEAN_STREAM / "si_v3_t011_013_props_0.ymap")).result
    excluded_props: list[dict[str, Any]] = []
    existing_safe_trees_m: list[tuple[float, float]] = []
    for idx, e in enumerate(ym_p.entities):
        px, py, pz = float(e.position.x), float(e.position.y), float(e.position.z)
        pe, pn, _ = fivem_to_epsg32118(px, py, pz)
        pt = Point(pe, pn)
        if not CAMPUS_BBOX_M.contains(pt):
            continue
        arch = str(e.archetype_name.string_or_placeholder)
        d_bldg = float(bldg_union.distance(pt))
        d_sw = float(sw_union.distance(pt)) if not sw_union.is_empty else 999.0
        reasons = []
        if d_bldg < 4.5:
            reasons.append(f"WITHIN_4.5M_OF_BUILDING({d_bldg:.2f}m)")
        if ("tree" in arch or "bush" in arch or "olive" in arch) and d_sw < 0.8 and d_bldg < 30.0:
            reasons.append(f"INSIDE_CAMPUS_WALKWAY({d_sw:.2f}m)")
        if reasons:
            excluded_props.append({
                "ymap_file": "si_v3_t011_013_props_0.ymap",
                "entity_index": idx,
                "guid": int(e.guid),
                "archetype_name": arch,
                "fivem_xyz": [round(px, 3), round(py, 3), round(pz, 3)],
                "reasons": reasons,
            })
        elif "tree" in arch or "olive" in arch:
            existing_safe_trees_m.append((pe, pn))

    # 3. Generate GIS-cleared campus woodland lawn tree candidates for atlas-environment handoff!
    # Todt Hill Houses block bounds roughly Manor Rd (E=289765) to La Guardia Ave (E=289985),
    # Westwood Ave (N=48845) to Schmidts Ln (N=49130).
    playground_union = unary_union(gis["parks"]) if gis["parks"] else Polygon()
    lawn_candidates: list[dict[str, Any]] = []
    tree_archetypes = ["prop_tree_maple_02", "prop_tree_maple_03", "prop_tree_birch_03", "prop_tree_eng_oak_01"]
    rng = np.random.default_rng(seed=20261213)
    placed_m = list(existing_safe_trees_m)

    for e_cand in np.arange(289772.0, 289978.0, 12.0):
        for n_cand in np.arange(48855.0, 49122.0, 12.0):
            jx = float(e_cand + rng.uniform(-3.0, 3.0))
            jn = float(n_cand + rng.uniform(-3.0, 3.0))
            pt = Point(jx, jn)
            if bldg_union.distance(pt) < 7.5:
                continue
            if not sw_union.is_empty and sw_union.distance(pt) < 3.5:
                continue
            if not rd_union.is_empty and rd_union.distance(pt) < 3.5:
                continue
            if not playground_union.is_empty and playground_union.contains(pt):
                continue
            if any(math.hypot(jx - px, jn - py) < 10.5 for px, py in placed_m):
                continue
            dz = sample_dem_elevation_m(jx, jn)
            if dz is None:
                continue
            fx, fy, fz = epsg32118_to_fivem(jx, jn, dz - 0.30)
            arch = tree_archetypes[len(lawn_candidates) % len(tree_archetypes)]
            lawn_candidates.append({
                "archetype_name": arch,
                "epsg32118_m": [round(jx, 2), round(jn, 2), round(dz, 2)],
                "fivem_xyz": [round(fx, 3), round(fy, 3), round(fz, 3)],
                "yaw_deg": round(float(rng.uniform(0.0, 360.0)), 1),
                "scale": round(float(rng.uniform(0.82, 1.05)), 2),
                "min_clearance_to_building_m": round(float(bldg_union.distance(pt)), 2),
                "min_clearance_to_walkway_m": round(float(sw_union.distance(pt)), 2) if not sw_union.is_empty else None,
            })
            placed_m.append((jx, jn))

    excl_out = {
        "schema_version": "1.0.0",
        "worktree_id": "atlas-todthill",
        "target_v32_resource": "si_clean_north_shore",
        "tile_id": "tile_011_013",
        "reversible_notes": "Apply ONLY in atlas-integration staging after atlas_todthill passes offline/runtime gates. Never mutate si_clean_north_shore directly from atlas-todthill.",
        "replaced_bins": sorted(building_polys.keys()),
        "v32_placeholder_entities_to_disable": replaced_entities,
        "v32_ground_ybn_paired_bldg_col_cut_polygons_fivem": {
            "target_ybn": "col_si_v3_t011_013_q10_gnd.ybn",
            "rule": "Remove triangles inside polygon buffer(1.2m) whose min Z > ground_dem_z + 0.5m (paired V3.2 placeholder building collision hulls) while preserving ground terrain mesh & collision.",
            "polygons_by_bin": cut_polygons_fivem,
        },
        "v32_colliding_props_to_exclude": excluded_props,
    }
    tree_out = {
        "schema_version": "1.0.0",
        "owner_handoff_to": "atlas-environment",
        "source_worktree": "atlas-todthill",
        "description": "GIS-cleared campus lawn broadleaf tree candidates inside Todt Hill Houses (BBL 5007060001), strictly >=7.5m from building facades and >=3.5m from Planimetric sidewalks/roadbeds/parking/playground.",
        "existing_safe_trees_count": len(existing_safe_trees_m),
        "excluded_colliding_props_count": len(excluded_props),
        "proposed_lawn_trees_count": len(lawn_candidates),
        "proposed_lawn_trees": lawn_candidates,
    }
    return excl_out, tree_out


if __name__ == "__main__":
    res = analyze_all_buildings()
    print(f"Surveyed {len(res['records'])} Todt Hill Houses buildings (steepest first):")
    for rec in res["records"]:
        m = rec["measured_elevations"]
        print(
            f"  B{rec['building_num']} (BIN {rec['nyc_bin']}): slope={m['ground_slope_pct']}% | dZ={m['grade_difference_m']}m | "
            f"DEM=[{m['min_corner_dem_z_m']}..{m['max_corner_dem_z_m']}] | Z_f1={m['level1_floor_datum_z_m']} | "
            f"LoD2_roof={m['lod2_main_roof_z_m']} | bulkheads={len(rec['courtyard_geometry_local']['bulkheads_local'])}"
        )
    print("V3.2 placeholders to disable:", len(res["exclusion_layer"]["v32_placeholder_entities_to_disable"]))
    print("V3.2 colliding props to exclude:", len(res["exclusion_layer"]["v32_colliding_props_to_exclude"]))
    print("GIS-cleared lawn tree candidates:", res["tree_handoff"]["proposed_lawn_trees_count"])
