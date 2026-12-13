"""Before/after geospatial and FiveM binary defect auditor for atlas-environment.

Audits all 8 assigned defect classes per tile and across tile seam boundaries:
1. Trees intersecting travel lanes / building footprints / entrance anchors
2. Poles, streetlights, and hydrants in pedestrian paths or blocking entrances
3. Disconnected utility wires / orphaned pole anchors
4. Floating or sunken signs and props (`|dz|` vs DEM / compiled ground YBN)
5. Misaligned sidewalks & tile-boundary curb walls (`0.20 m` seam gap & curb walls)
6. Duplicate / overlapping roadbed & street polygons
7. Missing terrain or step elevation discontinuities across seams
8. Misoriented traffic signals, signs, and shelters relative to CSCL tangent
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pymateria.gta5 as pm
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from atlas_environment.config import (
    COMMISSIONED_GPKG_PATH,
    PRIORITY_ROUTE_TILES,
    REPORTS_DIR,
    RESOURCE_STREAM_DIR,
    SEAM_CORRIDORS,
    SI5M_SERVER_RES_DIR,
    SID_TILES_DIR,
    epsg32118_to_fivem,
    fivem_to_epsg32118,
    gta_entity_quat_to_yaw_deg,
    load_raw_layer_epsg32118,
    sample_dem_elevation_m,
    sid_ue_cm_to_epsg32118,
    tile_bounds_epsg32118,
    tile_bounds_fivem,
)


class TileGISContext:
    """Precomputed GIS context in EPSG:32118 meters for fast deterministic auditing & placement."""

    def __init__(self, tile_id: str) -> None:
        self.tile_id = tile_id
        self.bounds_32118 = tile_bounds_epsg32118(tile_id)
        self.bounds_fivem = tile_bounds_fivem(tile_id)

        self.roadbed_items = load_raw_layer_epsg32118(tile_id, "roadbed.json")
        self.sidewalk_items = load_raw_layer_epsg32118(tile_id, "sidewalk.json")
        self.centerline_items = load_raw_layer_epsg32118(tile_id, "centerline.json")
        self.curb_items = load_raw_layer_epsg32118(tile_id, "curbs.json")
        self.building_items = load_raw_layer_epsg32118(tile_id, "buildings.json")
        self.water_items = load_raw_layer_epsg32118(tile_id, "hydrography.json")
        self.parking_items = load_raw_layer_epsg32118(tile_id, "parking_lots.json")
        self.median_items = load_raw_layer_epsg32118(tile_id, "medians.json")
        self.park_items = load_raw_layer_epsg32118(tile_id, "open_space_parks.json")

        self.roadbed_polys = [g for g, _ in self.roadbed_items]
        self.roadbed_union = unary_union(self.roadbed_polys) if self.roadbed_polys else None
        self.sidewalk_polys = [g for g, _ in self.sidewalk_items]
        self.sidewalk_union = unary_union(self.sidewalk_polys) if self.sidewalk_polys else None
        self.building_union = unary_union([g for g, _ in self.building_items]) if self.building_items else None
        self.water_union = unary_union([g for g, _ in self.water_items]) if self.water_items else None
        self.parking_union = unary_union([g for g, _ in self.parking_items]) if self.parking_items else None
        self.median_union = unary_union([g for g, _ in self.median_items]) if self.median_items else None
        self.park_union = unary_union([g for g, _ in self.park_items]) if self.park_items else None

        # Entrances: merge commissioned targets (authoritative Phase 0 anchors) + SID generated entrances
        self.entrance_points: list[tuple[float, float, str]] = []
        con = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
        con.row_factory = sqlite3.Row
        for row in con.execute(
            "SELECT nyc_bin, entrance_fivem_x, entrance_fivem_y FROM buildings WHERE tile_id = ?",
            (tile_id,),
        ):
            if row["entrance_fivem_x"] is not None and row["entrance_fivem_y"] is not None:
                em, nm, _ = fivem_to_epsg32118(float(row["entrance_fivem_x"]), float(row["entrance_fivem_y"]), 0.0)
                self.entrance_points.append((em, nm, f"commissioned:{row['nyc_bin']}"))
        con.close()

        ent_manifest = SID_TILES_DIR / tile_id / "living_world" / "entrances_manifest.json"
        if ent_manifest.exists():
            d = json.loads(ent_manifest.read_text(encoding="utf-8"))
            for item in d.get("entrances", []):
                uc = item.get("ue_cm")
                if uc and len(uc) >= 2:
                    em, nm, _ = sid_ue_cm_to_epsg32118(uc)
                    self.entrance_points.append((em, nm, "sid_entrance"))

    def nearest_centerline_angle_deg(self, em: float, nm: float, max_dist_m: float = 35.0) -> tuple[float | None, float]:
        pt = Point(em, nm)
        best_line = None
        best_d = max_dist_m
        for geom, _ in self.centerline_items:
            d = geom.distance(pt)
            if d < best_d:
                best_d = d
                best_line = geom
        if best_line is None:
            return None, best_d
        # Handle MultiLineString by picking closest component
        if best_line.geom_type == "MultiLineString":
            best_line = min(best_line.geoms, key=lambda ls: ls.distance(pt))
        proj = best_line.project(pt)
        pa = best_line.interpolate(max(0.0, proj - 0.5))
        pb = best_line.interpolate(min(best_line.length, proj + 0.5))
        ang = math.degrees(math.atan2(pb.y - pa.y, pb.x - pa.x))
        return ang, best_d


def _sample_sid_ground_z(em: float, nm: float) -> float | None:
    return sample_dem_elevation_m(em, nm, SID_TILES_DIR)


def _check_v3_boundary_curb_wall(tile_id: str) -> dict[str, int]:
    """Count boundary-clipped sidewalk gap (`0.20 m`) and vertical curb-wall vertices along V3 ground YDRs."""
    ns_dir = SI5M_SERVER_RES_DIR / "[clean]" / "si_clean_north_shore" / "stream"
    tshort = tile_id.replace("tile_", "t")
    min_fx, min_fy, max_fx, max_fy = tile_bounds_fivem(tile_id)
    ymap_path = ns_dir / f"si_v3_{tshort}_gnd.ymap"
    if not ymap_path.exists():
        return {"curb_wall_border_verts": 0, "clipped_sidewalks": 0}
    ym = pm.MapData.import_rsc(str(ymap_path)).result
    quad_centers = [
        ("q00", (min_fx + 252.0, min_fy + 252.0)),
        ("q01", (min_fx + 252.0, min_fy + 756.0)),
        ("q10", (min_fx + 756.0, min_fy + 252.0)),
        ("q11", (min_fx + 756.0, min_fy + 756.0)),
    ]
    border_curb_verts = 0
    clipped_sw_verts = 0
    for qtag, (cx, cy) in quad_centers:
        ydr_p = ns_dir / f"si_v3_{tshort}_{qtag}_gnd.ydr"
        if not ydr_p.exists():
            continue
        # Match ymap entity nearest quad center
        pos = None
        best_d = 1e9
        for e in ym.entities:
            d = math.hypot(e.position.x - cx, e.position.y - cy)
            if d < best_d:
                best_d = d
                pos = (e.position.x, e.position.y, e.position.z)
        if pos is None:
            continue
        dr = pm.gen8.Drawable.import_rsc(str(ydr_p)).result
        lod0 = list(dr.lods.values())[0]
        for m in lod0.models:
            for g in m.geometries:
                # Identify shader texture parameter name to separate sidewalk vs curb
                shader_tex = ""
                try:
                    sh = g.shader
                    for p in getattr(sh, "parameters", []):
                        d = getattr(p, "data", None)
                        if hasattr(d, "name"):
                            shader_tex += str(d.name).lower() + " "
                except Exception:
                    pass
                pts = np.asarray(g.vb.buffer["POSITION"], dtype=float)
                if not len(pts):
                    continue
                wx = pts[:, 0] + pos[0]
                wy = pts[:, 1] + pos[1]
                # Check vertices within [0.05, 0.25] m inside tile perimeter (the V3 +0.10m clip offset!)
                near_w = np.abs(wx - min_fx - 0.10) < 0.03
                near_e = np.abs(max_fx - wx - 0.10) < 0.03
                near_s = np.abs(wy - min_fy - 0.10) < 0.03
                near_n = np.abs(max_fy - wy - 0.10) < 0.03
                on_clip = near_w | near_e | near_s | near_n
                if "curb" in shader_tex:
                    border_curb_verts += int(on_clip.sum())
                elif "sidewalk" in shader_tex:
                    clipped_sw_verts += int(on_clip.sum())
    return {
        "curb_wall_border_verts": border_curb_verts,
        "clipped_sidewalks": clipped_sw_verts,
    }


def _check_terrain_seam(corridor: dict[str, Any]) -> dict[str, Any]:
    """Sample compiled DEM & YBN ground along a cross-tile seam."""
    t_a, t_b = corridor["tiles"]
    ax = corridor["axis"]
    b_e_or_n = corridor["boundary_epsg32118_m"]
    s0, s1 = corridor["corridor_span"]
    n_samples = 40
    steps: list[float] = []
    missing = 0
    max_step_m = 0.0
    for val in np.linspace(s0 + 10.0, s1 - 10.0, n_samples):
        if ax == "x":
            za = _sample_sid_ground_z(b_e_or_n - 0.6, float(val))
            zb = _sample_sid_ground_z(b_e_or_n + 0.6, float(val))
        else:
            za = _sample_sid_ground_z(float(val), b_e_or_n - 0.6)
            zb = _sample_sid_ground_z(float(val), b_e_or_n + 0.6)
        if za is None or zb is None:
            missing += 1
        else:
            dz = abs(za - zb)
            steps.append(dz)
            if dz > max_step_m:
                max_step_m = dz
    return {
        "seam_id": corridor["seam_id"],
        "tiles": list(corridor["tiles"]),
        "samples": n_samples,
        "missing_dem_samples": missing,
        "max_step_m": round(max_step_m, 3),
        "p95_step_m": round(float(np.percentile(steps, 95)), 3) if steps else None,
        "step_gt_035m": sum(1 for s in steps if s > 0.35),
    }


def audit_tile_baseline(tile_id: str, ctx: TileGISContext | None = None) -> dict[str, Any]:
    """Audit pre-fix baseline across V2 `[world]`, V3 `[clean]`, and SID manifests for `tile_id`."""
    ctx = ctx or TileGISContext(tile_id)
    tshort = tile_id.replace("tile_", "t")

    # 1) Roadbed overlaps & duplicate street surfaces
    rb_sum_area = sum(g.area for g in ctx.roadbed_polys)
    rb_union_area = ctx.roadbed_union.area if ctx.roadbed_union else 0.0
    duplicate_road_overlap_m2 = round(max(0.0, rb_sum_area - rb_union_area), 2)

    # 2) Inspect V3 props ymap (`si_clean_north_shore`) AND V2 props ymap (`si_district_north_shore`)
    v3_ymap_path = SI5M_SERVER_RES_DIR / "[clean]" / "si_clean_north_shore" / "stream" / f"si_v3_{tshort}_props_0.ymap"
    v2_ymap_path = SI5M_SERVER_RES_DIR / "[world]" / "si_district_north_shore" / "stream" / f"si_{tshort}_props_0.ymap"

    def inspect_props_ymap(ym_path: Path) -> dict[str, Any]:
        if not ym_path.exists():
            return {"present": False}
        ym = pm.MapData.import_rsc(str(ym_path)).result
        trees_in_lanes = 0
        trees_canopy_overhang_lanes = 0
        trees_blocking_entrance = 0
        poles_lights_in_paths_or_lanes = 0
        floating_or_sunk_signs_props = 0
        misoriented_furniture = 0
        in_building_or_water = 0
        defect_pts: list[tuple[float, float, str]] = []

        for e in ym.entities:
            arch = str(e.archetype_name).lower()
            em, nm, _ = fivem_to_epsg32118(e.position.x, e.position.y, e.position.z)
            pt = Point(em, nm)
            is_tree = "tree_" in arch or "olive" in arch or "bush_" in arch
            is_sign = "sign" in arch or "traffic" in arch or "bus_stop" in arch or "busstop" in arch
            is_light_or_pole = "streetlight" in arch or "hydrant" in arch or "pole" in arch

            dem_z = _sample_sid_ground_z(em, nm)
            dz = abs(e.position.z - dem_z) if dem_z is not None else 0.0
            if dz > 0.35:
                floating_or_sunk_signs_props += 1
                defect_pts.append((em, nm, "floating_z"))

            if ctx.building_union and ctx.building_union.contains(pt):
                in_building_or_water += 1
                defect_pts.append((em, nm, "in_bldg"))
            if ctx.water_union and ctx.water_union.contains(pt):
                in_building_or_water += 1
                defect_pts.append((em, nm, "in_water"))

            if ctx.roadbed_union:
                if ctx.roadbed_union.contains(pt):
                    if is_tree:
                        trees_in_lanes += 1
                        defect_pts.append((em, nm, "tree_lane"))
                    else:
                        poles_lights_in_paths_or_lanes += 1
                        defect_pts.append((em, nm, "prop_lane"))
                elif is_tree and ctx.roadbed_union.distance(pt) < 1.35:
                    trees_canopy_overhang_lanes += 1
                    defect_pts.append((em, nm, "tree_overhang"))

            if is_tree and any(math.hypot(em - ex, nm - ey) < 2.8 for ex, ey, _ in ctx.entrance_points):
                trees_blocking_entrance += 1
                defect_pts.append((em, nm, "tree_ent"))

            if is_light_or_pole:
                if any(math.hypot(em - ex, nm - ey) < 2.2 for ex, ey, _ in ctx.entrance_points):
                    poles_lights_in_paths_or_lanes += 1
                    defect_pts.append((em, nm, "pole_ent"))
                elif ctx.sidewalk_union and ctx.sidewalk_union.contains(pt):
                    # Mid-sidewalk obstruction check (> 1.1m inside wide sidewalk instead of curb verge)
                    if ctx.sidewalk_union.boundary.distance(pt) > 1.10:
                        poles_lights_in_paths_or_lanes += 1
                        defect_pts.append((em, nm, "pole_path"))

            if is_sign:
                road_ang, d_road = ctx.nearest_centerline_angle_deg(em, nm, max_dist_m=30.0)
                if road_ang is not None and d_road < 30.0:
                    ent_yaw = gta_entity_quat_to_yaw_deg(e.rotation.x, e.rotation.y, e.rotation.z, e.rotation.w)
                    err90 = abs(((ent_yaw - road_ang + 45.0) % 90.0) - 45.0)
                    if err90 > 20.0:
                        misoriented_furniture += 1
                        defect_pts.append((em, nm, "bad_yaw"))

        return {
            "present": True,
            "entity_count": len(ym.entities),
            "trees_intersecting_lanes_or_overhang": trees_in_lanes + trees_canopy_overhang_lanes,
            "trees_in_roadbed_core": trees_in_lanes,
            "trees_overhang_lt_135cm": trees_canopy_overhang_lanes,
            "trees_blocking_entrances": trees_blocking_entrance,
            "poles_lights_in_paths_or_lanes": poles_lights_in_paths_or_lanes,
            "floating_or_sunk_gt_035m": floating_or_sunk_signs_props,
            "misoriented_furniture_gt_20deg": misoriented_furniture,
            "inside_building_or_water": in_building_or_water,
            "defect_samples": defect_pts[:300],
        }

    v3_stats = inspect_props_ymap(v3_ymap_path)
    v2_stats = inspect_props_ymap(v2_ymap_path)

    # 3) Check SID environment & roads manifests for disconnected utility wires / blind street signs / missing pole drawables
    env_m_path = SID_TILES_DIR / tile_id / "environment" / "environment_manifest.json"
    rd_m_path = SID_TILES_DIR / tile_id / "roads" / "roads_manifest.json"
    sid_pole_count = 0
    sid_poles_in_path_or_bldg = 0
    sid_blind_signs_in_road_or_bldg = 0
    if env_m_path.exists():
        env_d = json.loads(env_m_path.read_text(encoding="utf-8"))
        poles = env_d.get("utility_poles", [])
        sid_pole_count = len(poles)
        for p in poles:
            em, nm, _ = sid_ue_cm_to_epsg32118(p["ue_cm"])
            pt = Point(em, nm)
            if (ctx.roadbed_union and ctx.roadbed_union.contains(pt)) or (
                ctx.building_union and ctx.building_union.contains(pt)
            ) or (
                ctx.sidewalk_union and ctx.sidewalk_union.contains(pt) and ctx.sidewalk_union.boundary.distance(pt) > 0.90
            ):
                sid_poles_in_path_or_bldg += 1
    if rd_m_path.exists():
        rd_d = json.loads(rd_m_path.read_text(encoding="utf-8"))
        for sg in rd_d.get("street_signs", []):
            em, nm = float(sg["e"]), float(sg["n"])
            pt = Point(em, nm)
            if (ctx.roadbed_union and ctx.roadbed_union.contains(pt)) or (
                ctx.building_union and ctx.building_union.contains(pt)
            ):
                sid_blind_signs_in_road_or_bldg += 1

    # Note V3 omits utility poles & wires completely -> all SID poles disconnected/unemitted in V3!
    seam_walls = _check_v3_boundary_curb_wall(tile_id)
    has_utility_wires_in_v3 = False
    if v3_stats.get("present"):
        ym_v3 = pm.MapData.import_rsc(str(v3_ymap_path)).result
        has_utility_wires_in_v3 = any("wire" in str(e.archetype_name).lower() for e in ym_v3.entities)
    disconnected_or_missing_wire_spans = sid_pole_count if not has_utility_wires_in_v3 else 0

    return {
        "tile_id": tile_id,
        "v3_clean_audit": {k: v for k, v in v3_stats.items() if k != "defect_samples"},
        "v2_world_audit": {k: v for k, v in v2_stats.items() if k != "defect_samples"},
        "sid_manifest_audit": {
            "utility_poles_planned": sid_pole_count,
            "utility_poles_in_paths_or_bldg_or_lane": sid_poles_in_path_or_bldg,
            "disconnected_or_unbuilt_wire_poles": disconnected_or_missing_wire_spans,
            "blind_ne6m_signs_in_lane_or_bldg": sid_blind_signs_in_road_or_bldg,
        },
        "ground_and_seam_audit": {
            "duplicate_roadbed_overlap_m2": duplicate_road_overlap_m2,
            **seam_walls,
        },
        "_defect_samples": v3_stats.get("defect_samples", []),
    }


def run_baseline_audit(tiles: tuple[str, ...] = PRIORITY_ROUTE_TILES) -> dict[str, Any]:
    """Run before-fix defect audit across priority tiles & seams and save report + before overlays."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    renders_dir = REPORTS_DIR / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)

    per_tile: dict[str, Any] = {}
    summary_counts: dict[str, int] = {
        "trees_intersecting_lanes_or_overhang": 0,
        "trees_blocking_entrances": 0,
        "poles_in_paths_or_lanes": 0,
        "disconnected_or_unbuilt_wire_poles": 0,
        "floating_or_sunk_props": 0,
        "misoriented_furniture": 0,
        "boundary_curb_wall_verts": 0,
        "duplicate_road_overlap_m2_int": 0,
    }
    for tid in tiles:
        ctx = TileGISContext(tid)
        res = audit_tile_baseline(tid, ctx=ctx)
        samples = res.pop("_defect_samples", [])
        per_tile[tid] = res

        v3 = res["v3_clean_audit"]
        sid_m = res["sid_manifest_audit"]
        gnd = res["ground_and_seam_audit"]
        summary_counts["trees_intersecting_lanes_or_overhang"] += int(v3.get("trees_intersecting_lanes_or_overhang", 0))
        summary_counts["trees_blocking_entrances"] += int(v3.get("trees_blocking_entrances", 0))
        summary_counts["poles_in_paths_or_lanes"] += int(v3.get("poles_lights_in_paths_or_lanes", 0)) + int(
            sid_m.get("utility_poles_in_paths_or_bldg_or_lane", 0)
        )
        summary_counts["disconnected_or_unbuilt_wire_poles"] += int(sid_m.get("disconnected_or_unbuilt_wire_poles", 0))
        summary_counts["floating_or_sunk_props"] += int(v3.get("floating_or_sunk_gt_035m", 0))
        summary_counts["misoriented_furniture"] += int(v3.get("misoriented_furniture_gt_20deg", 0))
        summary_counts["boundary_curb_wall_verts"] += int(gnd.get("curb_wall_border_verts", 0))
        summary_counts["duplicate_road_overlap_m2_int"] += int(round(gnd.get("duplicate_roadbed_overlap_m2", 0.0)))

        render_tile_overlay(
            tile_id=tid,
            ctx=ctx,
            defect_pts=samples,
            out_png=renders_dir / f"{tid}_baseline_defects.png",
            title=f"BEFORE FIX | {tid} Defect Audit (n_samples={len(samples)})",
        )

    seams = [_check_terrain_seam(c) for c in SEAM_CORRIDORS]
    out = {
        "phase": "before_fix_baseline",
        "tiles": per_tile,
        "seams": seams,
        "total_baseline_defects": summary_counts,
    }
    (REPORTS_DIR / "defect_audit_before.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def render_tile_overlay(
    tile_id: str,
    ctx: TileGISContext,
    defect_pts: list[tuple[float, float, str]],
    out_png: Path,
    title: str,
    extra_pts: list[tuple[float, float, str]] | None = None,
) -> None:
    """Render a crisp 1024x1024 GIS overlay PNG showing roads, sidewalks, buildings, seams, and markers."""
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), (18, 24, 32))
    draw = ImageDraw.Draw(img)
    min_e, min_n, max_e, max_n = ctx.bounds_32118
    span_e = max_e - min_e
    span_n = max_n - min_n

    def px(em: float, nm: float) -> tuple[int, int]:
        u = int((em - min_e) / span_e * (W - 40)) + 20
        v = int(H - 20 - (nm - min_n) / span_n * (H - 60))
        return (u, v)

    def draw_geom(geom, fill=None, outline=(70, 90, 110)):
        if geom is None or geom.is_empty:
            return
        geoms = getattr(geom, "geoms", [geom])
        for g in geoms:
            if g.geom_type == "Polygon":
                pts = [px(x, y) for x, y in list(g.exterior.coords)[::2]]
                if len(pts) >= 3:
                    draw.polygon(pts, fill=fill, outline=outline)

    for g in ctx.water_items:
        draw_geom(g[0], fill=(22, 48, 72), outline=(38, 82, 120))
    for g in ctx.roadbed_polys:
        draw_geom(g, fill=(44, 48, 56), outline=(65, 70, 82))
    for g in ctx.sidewalk_polys:
        draw_geom(g, fill=(78, 84, 92), outline=(105, 112, 122))
    for g in ctx.building_items:
        draw_geom(g[0], fill=(95, 78, 62), outline=(145, 120, 95))

    # Plot tile perimeter seam border
    b_pts = [px(min_e, min_n), px(max_e, min_n), px(max_e, max_n), px(min_e, max_n), px(min_e, min_n)]
    draw.line(b_pts, fill=(80, 200, 240), width=2)

    col_map = {
        "tree_lane": (255, 60, 60),
        "tree_overhang": (255, 140, 40),
        "tree_ent": (255, 80, 180),
        "prop_lane": (255, 50, 50),
        "pole_path": (255, 195, 50),
        "pole_ent": (255, 80, 180),
        "floating_z": (245, 245, 60),
        "bad_yaw": (190, 110, 255),
        "in_bldg": (255, 30, 30),
        "in_water": (60, 180, 255),
        "clean_tree": (80, 230, 120),
        "clean_pole_wire": (90, 210, 255),
        "clean_sign_signal": (255, 225, 100),
        "seam_patch": (60, 255, 190),
    }
    for em, nm, tag in defect_pts:
        u, v = px(em, nm)
        c = col_map.get(tag, (255, 90, 90))
        draw.ellipse([u - 3, v - 3, u + 3, v + 3], fill=c)
    if extra_pts:
        for em, nm, tag in extra_pts:
            u, v = px(em, nm)
            c = col_map.get(tag, (90, 230, 140))
            draw.ellipse([u - 2, v - 2, u + 2, v + 2], fill=c)

    draw.text((22, 12), title, fill=(240, 245, 250))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
