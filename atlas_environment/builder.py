"""Deterministic tile-bounded environment builder for Project Atlas `atlas-environment`.

Generates consolidated low-slot RSC7 `.ymap`s, custom multi-LOD `.ydr` / `.ybn`
assets, mipmapped `atenv_shared_env.ytd`, connected utility pole & wire spans,
border-continuous sidewalks/ramps, exclusion polygons, and reversible replacement records.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any

import numpy as np
import szio.gta5 as sg5
from shapely import prepared
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, mapping
from shapely.ops import transform as shp_transform, unary_union
from pyproj import Transformer
from szio.gta5.archetypes import Archetype, ArchetypeAssetType, ArchetypeType, AssetMapTypes
from szio.gta5.entities import Entity, EntityFlags, EntityLodLevel, EntityPriorityLevel
from szio.gta5.maps import (
    AssetMapData,
    MAP_DISTANT_LOD_LIGHT_DTYPE,
    MapContentFlags,
    MapDistantLodLights,
    MapFlags,
    MapLodLightCategory,
)
from szio.types import Quaternion, Vector

from atlas_environment.auditor import TileGISContext
from atlas_environment.config import (
    BUILD_DIR,
    FRAGMENTS_DIR,
    PRIORITY_ROUTE_TILES,
    REPORTS_DIR,
    RESOURCE_CWXML_DIR,
    RESOURCE_DIR,
    RESOURCE_STREAM_DIR,
    SI5M_SERVER_RES_DIR,
    SID_TILES_DIR,
    epsg32118_to_fivem,
    sample_dem_elevation_m,
    sid_ue_cm_to_epsg32118,
    stable_seed,
    tile_bounds_epsg32118,
    yaw_deg_to_gta_entity_quat,
)
from atlas_environment.meshes import (
    build_atenv_shared_ytd,
    build_sg_shore_apron_asset,
    build_sign_asset,
    build_tile_seam_bridge_asset,
    build_tile_wire_network_asset,
    build_utility_pole_asset,
)
from atlas_foundation.asset_pipeline import export_asset_dual, generate_manifest_ymf
from atlas_foundation.integrate import write_worktree_fragment

_32118_TO_WGS84 = Transformer.from_crs("EPSG:32118", "EPSG:4326", always_xy=True)

NATIVE_TREES_ROADSIDE = (
    "prop_tree_maple_02",
    "prop_tree_maple_03",
    "prop_tree_birch_03",
    "prop_tree_birch_03b",
    "prop_rus_olive",
)
NATIVE_TREES_CONIFER = ("prop_tree_pine_01", "prop_tree_cedar_s_02", "prop_tree_cedar_s_06")
NATIVE_LIGHTS_ARTERIAL = ("prop_streetlight_01", "prop_streetlight_01b", "prop_streetlight_03")
NATIVE_LIGHTS_RESIDENTIAL = ("prop_streetlight_06", "prop_streetlight_11b", "prop_streetlight_03e")
NATIVE_TRAFFIC_SIGNALS = ("prop_traffic_01a", "prop_traffic_01b", "prop_traffic_03a")

# Exact seam edge ownership across rebuilt wave-1 tiles so zero double-polygons occur across shared borders
OWNED_SEAM_EDGES: dict[str, tuple[str, ...]] = {
    "tile_015_017": ("W", "S", "N", "E"),  # owns West (014_017<->015_017) and South (015_016<->015_017)
    "tile_014_017": ("W", "S", "N"),       # East owned by 015_017
    "tile_014_015": ("W", "S", "N"),       # East owned by 015_015
    "tile_015_015": ("W", "S", "N", "E"),  # owns West (014_015<->015_015) and South/North/East
}


class _ExclusionMask:
    """Fast prepared spatial exclusion zones in EPSG:32118 for deterministic placement."""

    def __init__(self, tile_id: str, ctx: TileGISContext) -> None:
        self.tile_id = tile_id
        self.ctx = ctx
        self.rb_tree_excl = ctx.roadbed_union.buffer(1.40) if ctx.roadbed_union else None
        self.rb_furn_excl = ctx.roadbed_union.buffer(0.42) if ctx.roadbed_union else None
        self.bldg_excl = ctx.building_union.buffer(0.80) if ctx.building_union else None
        self.wat_excl = ctx.water_union.buffer(1.20) if ctx.water_union else None
        self.park_lot_excl = ctx.parking_union.buffer(0.40) if ctx.parking_union else None
        self.ped_mid_excl = ctx.sidewalk_union.buffer(-0.92) if ctx.sidewalk_union else None
        self.ent_excl = (
            unary_union([Point(ex, ey).buffer(3.15) for ex, ey, _ in ctx.entrance_points])
            if ctx.entrance_points
            else None
        )
        # Ferry MLO + Gangway + Ollis Vessel exclusion zone on tile_015_017 shoreline
        self.ferry_excl = box(293735.0, 53340.0, 294025.0, 53535.0) if tile_id == "tile_015_017" else None

        self._p_rb_tree = prepared.prep(self.rb_tree_excl) if self.rb_tree_excl else None
        self._p_rb_furn = prepared.prep(self.rb_furn_excl) if self.rb_furn_excl else None
        self._p_bldg = prepared.prep(self.bldg_excl) if self.bldg_excl else None
        self._p_wat = prepared.prep(self.wat_excl) if self.wat_excl else None
        self._p_plot = prepared.prep(self.park_lot_excl) if self.park_lot_excl else None
        self._p_ped_mid = prepared.prep(self.ped_mid_excl) if self.ped_mid_excl else None
        self._p_ent = prepared.prep(self.ent_excl) if self.ent_excl else None
        self._p_ferry = prepared.prep(self.ferry_excl) if self.ferry_excl else None

    def allows_tree(self, pt: Point) -> bool:
        if self._p_rb_tree and self._p_rb_tree.contains(pt):
            return False
        if self._p_bldg and self._p_bldg.contains(pt):
            return False
        if self._p_wat and self._p_wat.contains(pt):
            return False
        if self._p_plot and self._p_plot.contains(pt):
            return False
        if self._p_ent and self._p_ent.contains(pt):
            return False
        if self._p_ferry and self._p_ferry.contains(pt):
            return False
        # Do not drop large trees inside narrow central sidewalk lane
        if self._p_ped_mid and self._p_ped_mid.contains(pt):
            return False
        return True

    def allows_pole_or_furniture(self, pt: Point, allow_park_lot: bool = False) -> bool:
        if self._p_rb_furn and self._p_rb_furn.contains(pt):
            return False
        if self._p_bldg and self._p_bldg.contains(pt):
            return False
        if self._p_wat and self._p_wat.contains(pt):
            return False
        if not allow_park_lot and self._p_plot and self._p_plot.contains(pt):
            return False
        if self._p_ent and self._p_ent.contains(pt):
            return False
        if self._p_ferry and self._p_ferry.contains(pt):
            return False
        if self._p_ped_mid and self._p_ped_mid.contains(pt):
            return False
        return True


def _ground_surface_z(em: float, nm: float, ctx: TileGISContext, for_tree: bool = False) -> float | None:
    dem = sample_dem_elevation_m(em, nm, SID_TILES_DIR)
    if dem is None:
        return None
    if for_tree:
        # Root flare seated cleanly +0.01m relative to grade (no floating above tree pit or buried canopy)
        return float(dem) + 0.01
    pt = Point(em, nm)
    if ctx.sidewalk_union and ctx.sidewalk_union.contains(pt):
        return float(dem) + 0.160
    return float(dem)


def _snap_to_curb_verge(
    ctx: TileGISContext,
    excl: _ExclusionMask,
    em: float,
    nm: float,
    tx: float,
    ty: float,
    side_sign: float,
    street_half_w: float,
) -> tuple[float, float] | None:
    """Place a roadside pole/light/sign in the outer sidewalk curb verge (0.45..0.75 m back from curb)."""
    nx, ny = -ty * side_sign, tx * side_sign
    for offset in (0.60, 0.45, 0.85, 1.25, 1.75):
        cand_e = em + nx * (street_half_w + offset)
        cand_n = nm + ny * (street_half_w + offset)
        pt = Point(cand_e, cand_n)
        if excl.allows_pole_or_furniture(pt):
            return (cand_e, cand_n)
    return None


def _make_ymap_entity(
    arch_name: str,
    fivem_xyz: tuple[float, float, float],
    yaw_deg_ccw: float,
    guid: int,
    lod_dist: float = 180.0,
) -> Entity:
    qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(yaw_deg_ccw)
    return Entity(
        archetype_name=arch_name,
        position=Vector((float(fivem_xyz[0]), float(fivem_xyz[1]), float(fivem_xyz[2]))),
        rotation=Quaternion((float(qw), float(qx), float(qy), float(qz))),
        scale_xy=1.0,
        scale_z=1.0,
        flags=EntityFlags(32),
        guid=int(guid),
        parent_index=-1,
        lod_dist=float(lod_dist),
        child_lod_dist=0.0,
        lod_level=EntityLodLevel.ORPHANHD,
        priority_level=EntityPriorityLevel.REQUIRED,
        num_children=0,
        ambient_occlusion_multiplier=255,
        artificial_ambient_occlusion=255,
        tint_value=0,
        extensions=[],
    )


def _plan_tile_placements(tile_id: str, ctx: TileGISContext) -> dict[str, Any]:
    """Deterministically plan trees, utility poles, wires, lights, signals, signs, and furniture."""
    rng = random.Random(stable_seed(tile_id, "placements"))
    excl = _ExclusionMask(tile_id, ctx)
    min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tile_id)
    in_tile = box(min_e + 1.5, min_n + 1.5, max_e - 1.5, max_n - 1.5)

    poles: list[dict[str, Any]] = []
    wire_edges: list[tuple[int, int]] = []
    lights: list[dict[str, Any]] = []
    signs_and_signals: list[dict[str, Any]] = []
    furniture: list[dict[str, Any]] = []
    trees: list[dict[str, Any]] = []

    # 1. CSCL segment scan (sorted deterministically) for utility poles, streetlights, and speed/stop signs
    seg_rows = []
    for geom, rec in ctx.centerline_items:
        line = min(geom.geoms, key=lambda l: l.length) if geom.geom_type == "MultiLineString" else geom
        if line.length < 8.0:
            continue
        pid = str(rec.get("physicalid") or "")
        rw = str(rec.get("rw_type") or "1")
        try:
            sw_m = max(6.0, float(rec.get("streetwidth") or 30.0) * 0.3048006096)
        except (TypeError, ValueError):
            sw_m = 9.5
        seg_rows.append((pid, round(line.centroid.x, 2), round(line.centroid.y, 2), line, rw, sw_m, rec))
    seg_rows.sort(key=lambda r: (r[0], r[1], r[2]))

    def _far_enough(items: list[dict[str, Any]], em: float, nm: float, min_dist: float) -> bool:
        for it in items:
            if math.hypot(em - it["e"], nm - it["n"]) < min_dist:
                return False
        return True

    # Place utility poles along neighborhood & collector streets & connect spans cleanly
    for _, _, _, line, rw, sw_m, rec in seg_rows:
        if rw in ("2", "3", "4", "9"):  # skip highway ramps/bridges/ferry paths for wooden utility poles
            continue
        half_w = sw_m * 0.5
        seg_chain: list[int] = []
        n_steps = max(1, int(line.length // 38.0))
        side = 1.0 if rng.random() < 0.5 else -1.0
        for s_idx in range(n_steps + 1):
            dist_along = min(line.length - 4.0, max(4.0, s_idx * 38.0 + 4.0))
            p_c = line.interpolate(dist_along)
            pa = line.interpolate(max(0.0, dist_along - 1.0))
            pb = line.interpolate(min(line.length, dist_along + 1.0))
            ang_rad = math.atan2(pb.y - pa.y, pb.x - pa.x)
            tx, ty = math.cos(ang_rad), math.sin(ang_rad)
            road_ang = math.degrees(ang_rad)
            snapped = _snap_to_curb_verge(ctx, excl, p_c.x, p_c.y, tx, ty, side, half_w)
            if not snapped:
                snapped = _snap_to_curb_verge(ctx, excl, p_c.x, p_c.y, tx, ty, -side, half_w)
            if not snapped:
                continue
            pe, pn = snapped
            if not in_tile.contains(Point(pe, pn)) or not _far_enough(poles, pe, pn, 19.0):
                continue
            gz = _ground_surface_z(pe, pn, ctx, for_tree=False)
            if gz is None:
                continue
            fx, fy, fz = epsg32118_to_fivem(pe, pn, gz)
            pidx = len(poles)
            poles.append(
                {
                    "e": pe,
                    "n": pn,
                    "z": gz,
                    "fivem_xyz": (fx, fy, fz),
                    "yaw_deg": road_ang,
                }
            )
            seg_chain.append(pidx)
        for a, b in zip(seg_chain, seg_chain[1:]):
            d = math.hypot(poles[a]["e"] - poles[b]["e"], poles[a]["n"] - poles[b]["n"])
            if 12.0 <= d <= 58.0:
                span_line = LineString([(poles[a]["e"], poles[a]["n"]), (poles[b]["e"], poles[b]["n"])])
                if not (excl.bldg_excl and span_line.intersects(excl.bldg_excl)):
                    wire_edges.append((a, b))

    # Connect nearby unlinked corridor pole endpoints (12..58 m unobstructed) and prune isolated 0-degree poles
    deg = [0] * len(poles)
    existing_pairs = {tuple(sorted(e)) for e in wire_edges}
    for a, b in wire_edges:
        deg[a] += 1
        deg[b] += 1
    for i in range(len(poles)):
        if deg[i] >= 2:
            continue
        best_j = None
        best_d = 58.0
        for j in range(len(poles)):
            if i == j or tuple(sorted((i, j))) in existing_pairs:
                continue
            d = math.hypot(poles[i]["e"] - poles[j]["e"], poles[i]["n"] - poles[j]["n"])
            if 12.0 <= d <= best_d:
                span_line = LineString([(poles[i]["e"], poles[i]["n"]), (poles[j]["e"], poles[j]["n"])])
                if not (excl.bldg_excl and span_line.intersects(excl.bldg_excl)):
                    best_d = d
                    best_j = j
        if best_j is not None:
            pair = (i, best_j)
            wire_edges.append(pair)
            existing_pairs.add(tuple(sorted(pair)))
            deg[i] += 1
            deg[best_j] += 1

    # Prune remaining isolated poles so ZERO poles lack connected wires!
    kept_map: dict[int, int] = {}
    connected_poles: list[dict[str, Any]] = []
    for idx, p in enumerate(poles):
        if deg[idx] > 0:
            kept_map[idx] = len(connected_poles)
            connected_poles.append(p)
    connected_wires = [(kept_map[a], kept_map[b]) for a, b in wire_edges if a in kept_map and b in kept_map]

    # 2. Streetlights (oriented perpendicular to road, in curb verge, plus seam-approach infill & night LOD lights)
    for _, _, _, line, rw, sw_m, rec in seg_rows:
        half_w = sw_m * 0.5
        is_arterial = sw_m >= 12.0 or "TER" in str(rec.get("full_street_name") or "") or "BAY" in str(rec.get("full_street_name") or "") or "BLVD" in str(rec.get("full_street_name") or "")
        pool = NATIVE_LIGHTS_ARTERIAL if is_arterial else NATIVE_LIGHTS_RESIDENTIAL
        step = 30.0
        n_steps = max(1, int(line.length // step))
        for s_idx in range(n_steps + 1):
            dist_along = min(line.length - 2.0, max(2.0, s_idx * step + 4.0))
            p_c = line.interpolate(dist_along)
            pa = line.interpolate(max(0.0, dist_along - 1.0))
            pb = line.interpolate(min(line.length, dist_along + 1.0))
            ang_rad = math.atan2(pb.y - pa.y, pb.x - pa.x)
            tx, ty = math.cos(ang_rad), math.sin(ang_rad)
            side = 1.0 if s_idx % 2 == 0 else -1.0
            snapped = _snap_to_curb_verge(ctx, excl, p_c.x, p_c.y, tx, ty, side, half_w)
            if not snapped:
                snapped = _snap_to_curb_verge(ctx, excl, p_c.x, p_c.y, tx, ty, -side, half_w)
            if not snapped:
                continue
            le, ln = snapped
            if not in_tile.contains(Point(le, ln)) or not _far_enough(lights, le, ln, 22.0) or not _far_enough(connected_poles, le, ln, 4.5):
                continue
            gz = _ground_surface_z(le, ln, ctx, for_tree=False)
            if gz is None:
                continue
            exact_ang, _ = ctx.nearest_centerline_angle_deg(le, ln, max_dist_m=30.0)
            road_ang = exact_ang if exact_ang is not None else math.degrees(ang_rad)
            yaw_deg = road_ang + (90.0 if side > 0 else -90.0)
            lights.append(
                {
                    "arch": pool[s_idx % len(pool)],
                    "e": le,
                    "n": ln,
                    "z": gz,
                    "fivem_xyz": epsg32118_to_fivem(le, ln, gz),
                    "yaw_deg": yaw_deg,
                }
            )

    # Seam-approach streetlight ensure pass: guarantee border crossings within ~28m of lights for night visibility
    border_probe_pts: list[tuple[float, float]] = []
    for sv in np.arange(min_n + 8.0, max_n - 8.0, 12.0):
        border_probe_pts.extend([(min_e + 4.0, float(sv)), (max_e - 4.0, float(sv))])
    for sv in np.arange(min_e + 8.0, max_e - 8.0, 12.0):
        border_probe_pts.extend([(float(sv), min_n + 4.0), (float(sv), max_n - 4.0)])
    for be, bn in border_probe_pts:
        bpt = Point(be, bn).buffer(3.0)
        if not ((ctx.roadbed_union and ctx.roadbed_union.intersects(bpt)) or (ctx.sidewalk_union and ctx.sidewalk_union.intersects(bpt))):
            continue
        if not _far_enough(lights, be, bn, 28.0):
            continue
        ang_b, d_b = ctx.nearest_centerline_angle_deg(be, bn, max_dist_m=32.0)
        if ang_b is None:
            continue
        tx, ty = math.cos(math.radians(ang_b)), math.sin(math.radians(ang_b))
        snapped = _snap_to_curb_verge(ctx, excl, be, bn, tx, ty, 1.0, 6.0) or _snap_to_curb_verge(ctx, excl, be, bn, tx, ty, -1.0, 6.0)
        if not snapped:
            continue
        le, ln = snapped
        if not in_tile.contains(Point(le, ln)) or not _far_enough(lights, le, ln, 18.0):
            continue
        gz = _ground_surface_z(le, ln, ctx, for_tree=False)
        if gz is None:
            continue
        lights.append(
            {
                "arch": NATIVE_LIGHTS_ARTERIAL[0],
                "e": le,
                "n": ln,
                "z": gz,
                "fivem_xyz": epsg32118_to_fivem(le, ln, gz),
                "yaw_deg": ang_b + 90.0,
            }
        )

    # 3. Intersections: Traffic Signals + Oriented NYC Street Signs + Stop/Speed25 Signs
    node_buckets: dict[tuple[int, int], list[tuple[float, float, float, str, float]]] = {}
    for _, _, _, line, rw, sw_m, rec in seg_rows:
        st_name = str(rec.get("full_street_name") or "STATEN ISLAND ST")
        for end_i, seg_a, seg_b in ((0, line.coords[0], line.coords[1]), (-1, line.coords[-2], line.coords[-1])):
            nx_pt = line.coords[end_i]
            key = (int(round(nx_pt[0] / 4.0)), int(round(nx_pt[1] / 4.0)))
            ang = math.degrees(math.atan2(seg_b[1] - seg_a[1], seg_b[0] - seg_a[0]))
            node_buckets.setdefault(key, []).append((float(nx_pt[0]), float(nx_pt[1]), ang, st_name, sw_m))

    intersections = [
        vals for vals in node_buckets.values()
        if len({v[3] for v in vals}) >= 2 or len(vals) >= 3
    ]
    intersections.sort(key=lambda vs: (vs[0][0], vs[0][1]))

    for idx_int, legs in enumerate(intersections):
        cx = sum(v[0] for v in legs) / len(legs)
        cy = sum(v[1] for v in legs) / len(legs)
        if not in_tile.contains(Point(cx, cy)):
            continue
        major_sw = max(v[4] for v in legs)
        # Try placing signal/street sign at clean curb corners around intersection
        leg0_ang = legs[0][2]
        placed_at_node = 0
        for corner_ang in (leg0_ang + 45.0, leg0_ang + 135.0, leg0_ang - 135.0, leg0_ang - 45.0):
            rad = math.radians(corner_ang)
            r_off = major_sw * 0.5 + 2.2
            cand_e, cand_n = cx + math.cos(rad) * r_off, cy + math.sin(rad) * r_off
            if not in_tile.contains(Point(cand_e, cand_n)):
                continue
            pt = Point(cand_e, cand_n)
            if not excl.allows_pole_or_furniture(pt):
                continue
            if not _far_enough(signs_and_signals, cand_e, cand_n, 4.5):
                continue
            gz = _ground_surface_z(cand_e, cand_n, ctx, for_tree=False)
            if gz is None:
                continue
            # Snap orientation strictly to the actual nearest CSCL segment tangent at candidate point
            exact_ang, _ = ctx.nearest_centerline_angle_deg(cand_e, cand_n, max_dist_m=30.0)
            base_ang = exact_ang if exact_ang is not None else leg0_ang
            if placed_at_node == 0 and idx_int % 2 == 0 and major_sw >= 10.0:
                arch = NATIVE_TRAFFIC_SIGNALS[idx_int % len(NATIVE_TRAFFIC_SIGNALS)]
                yaw = base_ang + 90.0
            elif placed_at_node == 0:
                arch = "atenv_sign_street"
                yaw = base_ang
            else:
                arch = "atenv_sign_stop" if (idx_int + placed_at_node) % 2 == 0 else "atenv_sign_speed25"
                # Front face -Y points back along nearest road tangent toward approaching traffic
                yaw = base_ang + 90.0
            signs_and_signals.append(
                {
                    "arch": arch,
                    "e": cand_e,
                    "n": cand_n,
                    "z": gz,
                    "fivem_xyz": epsg32118_to_fivem(cand_e, cand_n, gz),
                    "yaw_deg": yaw,
                }
            )
            placed_at_node += 1
            if placed_at_node >= 2:
                break

    # 4. Verified NYC Forestry & Street Trees (exclusion-enforced, 0 lane / entrance overlaps)
    tree_records: list[tuple[float, float, str]] = []
    from atlas_environment.config import load_raw_layer_epsg32118

    for fname in ("street_trees_2015.json", "forestry_trees.json"):
        key_g = "latlon" if "2015" in fname else "location"
        for g, rec in load_raw_layer_epsg32118(tile_id, fname, geom_key=key_g):
            pt = g.centroid
            sp = str(rec.get("genusspecies") or rec.get("spc_common") or "").lower()
            if "pine" in sp or "spruce" in sp or "cedar" in sp:
                arch = NATIVE_TREES_CONIFER[len(tree_records) % len(NATIVE_TREES_CONIFER)]
            else:
                arch = NATIVE_TREES_ROADSIDE[len(tree_records) % len(NATIVE_TREES_ROADSIDE)]
            tree_records.append((pt.x, pt.y, arch))
    tree_records.sort(key=lambda r: (round(r[0], 2), round(r[1], 2)))

    for te, tn, arch in tree_records:
        pt = Point(te, tn)
        if not in_tile.contains(pt):
            continue
        if not excl.allows_tree(pt):
            # Relocate cleanly away from roadbed out to clear verge if slightly encroaching
            if ctx.roadbed_union and excl.rb_tree_excl and excl.rb_tree_excl.contains(pt):
                near = ctx.roadbed_union.boundary.interpolate(ctx.roadbed_union.boundary.project(pt))
                vx, vy = pt.x - near.x, pt.y - near.y
                vn = math.hypot(vx, vy)
                if vn > 1e-4:
                    te_rel = near.x + vx / vn * 1.65
                    tn_rel = near.y + vy / vn * 1.65
                    pt2 = Point(te_rel, tn_rel)
                    if in_tile.contains(pt2) and excl.allows_tree(pt2):
                        te, tn, pt = te_rel, tn_rel, pt2
                    else:
                        continue
                else:
                    continue
            else:
                continue
        if not _far_enough(trees, te, tn, 3.4) or not _far_enough(connected_poles, te, tn, 2.2) or not _far_enough(lights, te, tn, 2.2):
            continue
        gz = _ground_surface_z(te, tn, ctx, for_tree=True)
        if gz is None:
            continue
        trees.append(
            {
                "arch": arch,
                "e": te,
                "n": tn,
                "z": gz,
                "fivem_xyz": epsg32118_to_fivem(te, tn, gz),
                "yaw_deg": rng.uniform(0.0, 360.0),
            }
        )
        if len(trees) >= 750:
            break

    # 5. Hydrants, Benches, Bins, Bus Shelters strictly in arterial sidewalk verges
    for idx_l, lt in enumerate(lights):
        if idx_l % 4 != 0:
            continue
        # Offset slightly parallel to street from light
        ang, d = ctx.nearest_centerline_angle_deg(lt["e"], lt["n"], max_dist_m=28.0)
        if ang is None:
            continue
        tx, ty = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        fe, fn = lt["e"] + tx * 2.8, lt["n"] + ty * 2.8
        pt = Point(fe, fn)
        if not in_tile.contains(pt) or not excl.allows_pole_or_furniture(pt):
            continue
        if not _far_enough(trees, fe, fn, 2.0) or not _far_enough(signs_and_signals, fe, fn, 2.5):
            continue
        gz = _ground_surface_z(fe, fn, ctx, for_tree=False)
        if gz is None:
            continue
        f_arch = ("prop_fire_hydrant_1", "prop_bin_02a", "prop_bench_01a", "prop_busstop_05")[(idx_l // 4) % 4]
        furniture.append(
            {
                "arch": f_arch,
                "e": fe,
                "n": fn,
                "z": gz,
                "fivem_xyz": epsg32118_to_fivem(fe, fn, gz),
                "yaw_deg": lt["yaw_deg"],
            }
        )

    return {
        "tile_id": tile_id,
        "poles": connected_poles,
        "wire_edges": connected_wires,
        "lights": lights,
        "signs_and_signals": signs_and_signals,
        "trees": trees,
        "furniture": furniture,
        "exclusion_mask": excl,
    }


def _export_custom_archetypes(out_stream_dir: Path, cwxml_dir: Path, specs: list[dict[str, Any]]) -> None:
    archetypes: list[Archetype] = []
    for sp in specs:
        bmin, bmax = sp["bb_min"], sp["bb_max"]
        center = (0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1]), 0.5 * (bmin[2] + bmax[2]))
        rad = math.dist(bmin, bmax) * 0.5
        archetypes.append(
            Archetype(
                name=sp["name"],
                type=ArchetypeType.BASE,
                flags=0,
                lod_dist=float(sp.get("lod_dist", 240.0)),
                special_attribute=0,
                hd_texture_dist=140.0,
                texture_dictionary="atenv_shared_env",
                clip_dictionary="",
                drawable_dictionary="",
                physics_dictionary=sp["name"] if sp.get("ybn_path") else "",
                bb_min=Vector(bmin),
                bb_max=Vector(bmax),
                bs_center=Vector(center),
                bs_radius=float(rad),
                asset_name=sp["name"],
                asset_type=ArchetypeAssetType.DRAWABLE,
                extensions=[],
            )
        )
    mt = AssetMapTypes(name="atenv_environment", archetypes=archetypes)
    export_asset_dual(mt, out_stream_dir, cwxml_dir, "atenv_environment")


def build_environment_wave1(tiles: tuple[str, ...] = PRIORITY_ROUTE_TILES) -> dict[str, Any]:
    """Build complete `atlas_environment` RSC7 resource, fragments, exclusions, and replacement record."""
    RESOURCE_DIR.mkdir(parents=True, exist_ok=True)
    RESOURCE_STREAM_DIR.mkdir(parents=True, exist_ok=True)
    RESOURCE_CWXML_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    FRAGMENTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Build shared mipmapped `.ytd`
    ytd_path = build_atenv_shared_ytd(RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR)

    # 2. Build shared reusable modular props + St George shore apron
    custom_specs: list[dict[str, Any]] = []
    spec_pole = build_utility_pole_asset(RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR)
    spec_pole["lod_dist"] = 260.0
    custom_specs.append(spec_pole)

    spec_stop = build_sign_asset("atenv_sign_stop", "atenv_sign_stop", 0.72, 0.72, 2.75, RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR)
    spec_spd = build_sign_asset("atenv_sign_speed25", "atenv_sign_speed25", 0.60, 0.75, 2.75, RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR)
    spec_st = build_sign_asset("atenv_sign_street", "atenv_sign_street", 0.96, 0.24, 3.05, RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR, double_blade=True)
    for sp in (spec_stop, spec_spd, spec_st):
        sp["lod_dist"] = 160.0
        custom_specs.append(sp)

    spec_apron = build_sg_shore_apron_asset(RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR)
    spec_apron["lod_dist"] = 450.0
    custom_specs.append(spec_apron)

    # 3. Build per-tile seams, wires, placements, and consolidated YMAPs
    all_lod_lights: list[tuple[float, float, float]] = []
    exclusion_features: list[dict[str, Any]] = []
    replacement_records: list[dict[str, Any]] = []
    per_tile_summary: dict[str, Any] = {}
    ymap_names: list[str] = []

    guid_counter = 808_100_000
    for tid in tiles:
        ctx = TileGISContext(tid)
        tshort = tid.replace("tile_", "t")
        seam_spec = build_tile_seam_bridge_asset(
            tid,
            ctx,
            RESOURCE_STREAM_DIR,
            RESOURCE_CWXML_DIR,
            owned_edges=OWNED_SEAM_EDGES.get(tid, ("W", "S")),
        )
        seam_spec["lod_dist"] = 450.0
        custom_specs.append(seam_spec)

        planned = _plan_tile_placements(tid, ctx)
        wire_spec = build_tile_wire_network_asset(
            tid,
            planned["poles"],
            planned["wire_edges"],
            RESOURCE_STREAM_DIR,
            RESOURCE_CWXML_DIR,
        )
        if wire_spec:
            wire_spec["lod_dist"] = 300.0
            custom_specs.append(wire_spec)

        # Build consolidated tile entities list
        entities: list[Entity] = []
        phys_dicts: set[str] = {"atenv_upole_std", "atenv_sign_stop", "atenv_sign_speed25", "atenv_sign_street", seam_spec["name"]}

        guid_counter += 1
        entities.append(_make_ymap_entity(seam_spec["name"], seam_spec["origin_fivem"], 0.0, guid_counter, lod_dist=450.0))
        if wire_spec:
            guid_counter += 1
            entities.append(_make_ymap_entity(wire_spec["name"], wire_spec["origin_fivem"], 0.0, guid_counter, lod_dist=300.0))
        if tid == "tile_015_017":
            phys_dicts.add("atenv_sg_shore_apron")
            guid_counter += 1
            entities.append(_make_ymap_entity("atenv_sg_shore_apron", (6914.5, 7829.6, 2.30), 37.0, guid_counter, lod_dist=450.0))

        for grp, ldist in (
            ("poles", 240.0),
            ("lights", 220.0),
            ("signs_and_signals", 160.0),
            ("furniture", 140.0),
            ("trees", 220.0),
        ):
            for it in planned[grp]:
                arch = it.get("arch", "atenv_upole_std")
                guid_counter += 1
                entities.append(_make_ymap_entity(arch, it["fivem_xyz"], it["yaw_deg"], guid_counter, lod_dist=ldist))
                if grp == "lights":
                    lx, ly, lz = it["fivem_xyz"]
                    all_lod_lights.append((lx, ly, lz + 6.4))

        # Tight bounding box around entities
        pos_arr = np.array([[e.position.x, e.position.y, e.position.z] for e in entities], dtype=float)
        emin = pos_arr.min(axis=0) - np.array([15.0, 15.0, 8.0])
        emax = pos_arr.max(axis=0) + np.array([15.0, 15.0, 18.0])
        ymap_name = f"atenv_{tshort}_env"
        ymap_names.append(ymap_name)
        md = AssetMapData(
            name=ymap_name,
            flags=MapFlags(0),
            content_flags=MapContentFlags(1 | 2),
            streaming_extents=(
                Vector((float(emin[0] - 280.0), float(emin[1] - 280.0), float(emin[2] - 80.0))),
                Vector((float(emax[0] + 280.0), float(emax[1] + 280.0), float(emax[2] + 150.0))),
            ),
            entities_extents=(
                Vector((float(emin[0]), float(emin[1]), float(emin[2]))),
                Vector((float(emax[0]), float(emax[1]), float(emax[2]))),
            ),
            entities=entities,
            physics_dictionaries=sorted(phys_dicts),
        )
        export_asset_dual(md, RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR, ymap_name)

        # Export tile exclusion polygons in WGS84
        excl = planned["exclusion_mask"]
        for layer_name, geom in (
            ("trees_roadbed_excl_140cm", excl.rb_tree_excl),
            ("furniture_roadbed_excl_42cm", excl.rb_furn_excl),
            ("entrance_clear_excl_315cm", excl.ent_excl),
            ("ferry_complex_excl", excl.ferry_excl),
        ):
            if geom is not None and not geom.is_empty:
                g_sim = geom.simplify(0.25)
                g_wgs = shp_transform(_32118_TO_WGS84.transform, g_sim)
                exclusion_features.append(
                    {
                        "type": "Feature",
                        "properties": {"tile_id": tid, "layer": layer_name, "owner": "atlas-environment"},
                        "geometry": mapping(g_wgs),
                    }
                )

        # Reversible replacement record referencing old V2/V3 prop maps (original assets untouched)
        replacement_records.append(
            {
                "tile_id": tid,
                "new_ymap": f"resources/[atlas]/atlas_environment/stream/{ymap_name}.ymap",
                "supersedes_prop_ymaps": [
                    f"resources/[clean]/si_clean_north_shore/stream/si_v3_{tshort}_props_0.ymap",
                    f"resources/[world]/si_district_north_shore/stream/si_{tshort}_props_0.ymap",
                ],
                "reversible": True,
                "originals_deleted": False,
            }
        )

        per_tile_summary[tid] = {
            "ymap": ymap_name,
            "entities_total": len(entities),
            "trees": len(planned["trees"]),
            "utility_poles_connected": len(planned["poles"]),
            "wire_spans": len(planned["wire_edges"]),
            "streetlights": len(planned["lights"]),
            "signs_and_signals": len(planned["signs_and_signals"]),
            "street_furniture": len(planned["furniture"]),
            "ada_curb_ramps": seam_spec["ramp_count"],
        }

    # 4. Write shared `.ytyp`, consolidated `atenv_streetlights_lod.ymap` (distant night visibility), `_manifest.ymf`, `fxmanifest.lua`
    _export_custom_archetypes(RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR, custom_specs)

    if all_lod_lights:
        arr = np.zeros(len(all_lod_lights), dtype=MAP_DISTANT_LOD_LIGHT_DTYPE)
        pts_l = np.array(all_lod_lights, dtype=np.float32)
        arr["Position"] = pts_l
        arr["RGBI"] = np.tile(np.array((255, 212, 148, 255), dtype=np.uint8), (len(all_lod_lights), 1))
        lmin = pts_l.min(axis=0)
        lmax = pts_l.max(axis=0)
        md_lights = AssetMapData(
            name="atenv_streetlights_lod",
            flags=MapFlags(0),
            content_flags=MapContentFlags(256),
            streaming_extents=(
                Vector((float(lmin[0] - 400.0), float(lmin[1] - 400.0), float(lmin[2] - 100.0))),
                Vector((float(lmax[0] + 400.0), float(lmax[1] + 400.0), float(lmax[2] + 200.0))),
            ),
            entities_extents=(
                Vector((float(lmin[0] - 10.0), float(lmin[1] - 10.0), float(lmin[2] - 10.0))),
                Vector((float(lmax[0] + 10.0), float(lmax[1] + 10.0), float(lmax[2] + 10.0))),
            ),
            distant_lod_lights=MapDistantLodLights(
                lights=arr,
                num_street_lights=len(all_lod_lights),
                category=MapLodLightCategory.MEDIUM,
            ),
        )
        export_asset_dual(md_lights, RESOURCE_STREAM_DIR, RESOURCE_CWXML_DIR, "atenv_streetlights_lod")
        ymap_names.append("atenv_streetlights_lod")

    fx_lines = [
        "fx_version 'cerulean'",
        "game 'gta5'",
        "this_is_a_map 'yes'",
        "",
        "-- Project Atlas Worktree 08 (atlas-environment)",
        "-- Priority tiles: tile_015_017, tile_014_017, tile_014_015, tile_015_015",
        "",
        "files {",
        "    'stream/atenv_environment.ytyp',",
        "    'stream/_manifest.ymf',",
        "}",
        "",
        "data_file 'DLC_ITYP_REQUEST' 'stream/atenv_environment.ytyp'",
        "",
    ]
    (RESOURCE_DIR / "fxmanifest.lua").write_text("\n".join(fx_lines), encoding="utf-8")
    ymf_res = generate_manifest_ymf(RESOURCE_STREAM_DIR)

    # 5. Export fragment, exclusions GeoJSON, and reversible replacement record
    (FRAGMENTS_DIR / "exclusion_polygons.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": exclusion_features}, indent=2),
        encoding="utf-8",
    )
    (FRAGMENTS_DIR / "replacement_record.json").write_text(
        json.dumps(
            {
                "worktree": "atlas-environment",
                "asset_prefix": "atenv_",
                "ymap_slots_used": len(ymap_names),
                "replacements": replacement_records,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    frag_res = write_worktree_fragment(
        worktree_id="atlas-environment",
        branch="atlas-environment",
        asset_prefix="atenv_",
        resources=[
            {
                "resource_name": "atlas_environment",
                "resource_path": "resources/[atlas]/atlas_environment",
                "enabled": True,
                "tiles": list(tiles),
                "ymaps": ymap_names,
                "ymap_slots_used": len(ymap_names),
                "archetypes": [s["name"] for s in custom_specs],
                "exclusion_geojson": "fragments/atlas-environment/exclusion_polygons.geojson",
                "replacement_record": "fragments/atlas-environment/replacement_record.json",
            }
        ],
        replaced_bins=[],
    )

    build_report = {
        "resource_dir": str(RESOURCE_DIR),
        "ytd_path": str(ytd_path),
        "ytd_size_mb": round(ytd_path.stat().st_size / (1024 * 1024), 3),
        "ymap_slots_used": len(ymap_names),
        "ymap_names": ymap_names,
        "custom_archetypes_count": len(custom_specs),
        "custom_archetypes": [s["name"] for s in custom_specs],
        "night_lod_lights_count": len(all_lod_lights),
        "manifest_ymf": ymf_res,
        "fragment": frag_res,
        "tiles": per_tile_summary,
    }
    (REPORTS_DIR / "environment_build_report.json").write_text(
        json.dumps(build_report, indent=2, default=str), encoding="utf-8"
    )
    return build_report
