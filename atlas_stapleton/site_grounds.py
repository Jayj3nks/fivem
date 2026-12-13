"""On-Site Courts, Pedestrian Paths, Lawns, Perimeter Fencing & Landscape Props for Stapleton Houses.

Builds reusable NYCHA site furnishings (`atst_bball_hoop`, `atst_court_fence_6m`,
`atst_picket_fence_4m`, `atst_courtyard_lamp`, `atst_court_*`, `atst_pad_*`) plus DEM-draped
concrete walkways (`atst_site_paths`) and perimeter-fenced lawns (`atst_site_lawns`) strictly
clipped inside owned parcel `BBL 5005450100` minus public roads, public sidewalks, and building
footprints (`0.0 m^2` encroachment, `0` blocked building doorways).
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any

from pyproj import Transformer
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, shape
from shapely.ops import transform as shp_transform, unary_union

from atlas_foundation import EXISTING_RAW_GIS_DIR
from atlas_foundation.asset_pipeline import ArchMeshBucket, _triangulate_polygon_2d
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, FULL_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import blender_local_to_fivem, epsg32118_to_fivem, fivem_to_epsg32118, sample_dem_elevation_m
from atlas_stapleton import ASSET_PREFIX, STAPLETON_PARCEL_GEOJSON
from atlas_stapleton.materials import ATST_YTD_NAME, build_atst_ybn_from_buckets, build_atst_ydr_from_buckets, make_bucket
from atlas_stapleton.mlo_interior import compute_mlo_layout_spec, get_variant_envelope_datum


def _dem_z_fivem(fx: float, fy: float, fallback_z: float = 10.5) -> float:
    e, n = fivem_to_epsg32118(fx, fy, 0.0)[:2]
    z = sample_dem_elevation_m(e, n)
    return float(z) if z is not None else float(fallback_z)


def load_parcel_and_exclusions() -> tuple[Polygon, Polygon, Polygon, Polygon]:
    """Return `(parcel_fivem, roads_union, sidewalks_union, buildings_union)` in FiveM 2D coords."""
    tr_4326_to_32118 = Transformer.from_crs("EPSG:4326", "EPSG:32118", always_xy=True)
    parc_geo = json.loads(STAPLETON_PARCEL_GEOJSON.read_text(encoding="utf-8"))
    parc_32118 = shp_transform(
        lambda x, y, z=None: tr_4326_to_32118.transform(x, y),
        shape(parc_geo["features"][0]["geometry"]),
    )
    parc_fivem: Polygon = shp_transform(
        lambda x, y, z=None: epsg32118_to_fivem(x, y, 0.0)[:2],
        parc_32118,
    ).buffer(0)

    roads: list[Any] = []
    sws: list[Any] = []
    for tid in ("tile_014_014", "tile_014_015", "tile_015_014", "tile_015_015"):
        for fn, dst in (("roadbed.json", roads), ("sidewalk.json", sws)):
            p = EXISTING_RAW_GIS_DIR / tid / fn
            if not p.exists():
                continue
            data = json.loads(p.read_text(encoding="utf-8"))
            feats = data.get("features", data) if isinstance(data, dict) else data
            for f in feats:
                if not isinstance(f, dict):
                    continue
                geom_obj = f.get("geometry") or f.get("the_geom")
                if not geom_obj or not isinstance(geom_obj, dict) or not geom_obj.get("type"):
                    continue
                g_src = shape(geom_obj)
                # Socrata `the_geom` & GeoJSON are WGS84 lon/lat when |x| < 180
                b0 = g_src.bounds
                if abs(b0[0]) <= 180.0 and abs(b0[1]) <= 90.0:
                    g_32118 = shp_transform(lambda x, y, z=None: tr_4326_to_32118.transform(x, y), g_src)
                else:
                    g_32118 = g_src
                gf = shp_transform(lambda x, y, z=None: epsg32118_to_fivem(x, y, 0.0)[:2], g_32118)
                if gf.intersects(parc_fivem.buffer(4.0)):
                    dst.append(gf.buffer(0))

    fconn = sqlite3.connect(str(FULL_GPKG_PATH))
    fconn.row_factory = sqlite3.Row
    brows = fconn.execute(
        "SELECT geom FROM buildings WHERE bbl='5005450100' OR nyc_bin IN "
        "('5157567','5108859','5108861','5108862','5108863','5113114','5108860','5154565','5154312')"
    ).fetchall()
    fconn.close()
    bpolys = [
        shp_transform(lambda x, y, z=None: epsg32118_to_fivem(x, y, 0.0)[:2], from_gpkg_geom_blob(r["geom"]).buffer(0))
        for r in brows
    ]
    return (
        parc_fivem,
        unary_union(roads) if roads else Polygon(),
        unary_union(sws) if sws else Polygon(),
        unary_union(bpolys) if bpolys else Polygon(),
    )


def _drape_polygon_to_buckets(
    geom: Polygon | MultiPolygon,
    vis_bucket: ArchMeshBucket,
    col_bucket: ArchMeshBucket,
    z_offset_m: float,
    skirt_drop_m: float,
    anchor_xyz: tuple[float, float, float],
    uv_scale: float = 0.25,
) -> None:
    """Triangulate any 2D Shapely polygon/multipolygon onto local DEM surface relative to `anchor_xyz`."""
    polys = list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]
    ax, ay, az = anchor_xyz
    for poly in polys:
        if poly.area < 0.8:
            continue
        for p0, p1, p2 in _triangulate_polygon_2d(poly):
            q0 = (p0[0] - ax, p0[1] - ay, _dem_z_fivem(p0[0], p0[1], az) + z_offset_m - az)
            q1 = (p1[0] - ax, p1[1] - ay, _dem_z_fivem(p1[0], p1[1], az) + z_offset_m - az)
            q2 = (p2[0] - ax, p2[1] - ay, _dem_z_fivem(p2[0], p2[1], az) + z_offset_m - az)
            vis_bucket.add_tri(q0, q1, q2, uv_scale=uv_scale)
            col_bucket.add_tri(q0, q1, q2, uv_scale=uv_scale)

        # Solid edge bevel skirt along exterior boundary so terrain steps never float
        coords = list(poly.exterior.coords)
        for idx in range(len(coords) - 1):
            c0, c1 = coords[idx], coords[idx + 1]
            if math.dist(c0, c1) < 0.15:
                continue
            z0 = _dem_z_fivem(c0[0], c0[1], az) + z_offset_m - az
            z1 = _dem_z_fivem(c1[0], c1[1], az) + z_offset_m - az
            vis_bucket.add_quad(
                (c0[0] - ax, c0[1] - ay, z0 - skirt_drop_m),
                (c1[0] - ax, c1[1] - ay, z1 - skirt_drop_m),
                (c1[0] - ax, c1[1] - ay, z1),
                (c0[0] - ax, c0[1] - ay, z0),
                uv_scale=uv_scale,
            )


def _build_reusable_site_props(out_stream_dir: Path, cwxml_dir: Path | None) -> list[dict[str, Any]]:
    """Build reusable NYCHA site furniture props (`.ydr` + `.ybn`): hoop, court fence, picket fence, lamp."""
    specs: list[tuple[str, dict[str, ArchMeshBucket], dict[str, ArchMeshBucket], float]] = []

    # 1. NYCHA Outdoor Gooseneck Basketball Hoop (`atst_bball_hoop`)
    hv, hc = {}, {}
    for bkt in (hv, hc):
        bkt["atst_steel_dark"] = make_bucket("atst_steel_dark")
        bkt["atst_hoop_backboard"] = make_bucket("atst_hoop_backboard")
        bkt["atst_entry_metal"] = make_bucket("atst_entry_metal")
    for dst in (hv, hc):
        dst["atst_steel_dark"].add_box(-0.09, 0.09, -0.09, 0.09, -0.40, 3.25, uv_scale=0.5)
        dst["atst_steel_dark"].add_box(-0.07, 0.07, 0.00, 1.15, 3.05, 3.22, uv_scale=0.5)
        dst["atst_hoop_backboard"].add_box(-0.90, 0.90, 1.15, 1.23, 2.90, 4.05, uv_scale=0.5)
    hv["atst_entry_metal"].add_box(-0.24, 0.24, 1.23, 1.68, 3.03, 3.07, uv_scale=0.8)
    specs.append((f"{ASSET_PREFIX}bball_hoop", hv, hc, 220.0))

    # 2. 6m Wide x 3m Tall Chain-Link Court Perimeter Fence (`atst_court_fence_6m`)
    cv = {
        "atst_steel_dark": make_bucket("atst_steel_dark"),
        "atst_court_fence": make_bucket("atst_court_fence", collidable=False),
    }
    cc = {"atst_steel_dark": make_bucket("atst_steel_dark")}
    for px in (-2.96, 0.0, 2.96):
        cv["atst_steel_dark"].add_box(px - 0.04, px + 0.04, -0.04, 0.04, -0.35, 3.05, uv_scale=0.5)
    cv["atst_steel_dark"].add_box(-3.00, 3.00, -0.03, 0.03, 2.96, 3.05, uv_scale=0.5)
    cv["atst_court_fence"].add_quad((-3.0, -0.01, 0.04), (3.0, -0.01, 0.04), (3.0, -0.01, 2.98), (-3.0, -0.01, 2.98), u_len=2.0, v_len=1.0)
    cv["atst_court_fence"].add_quad((3.0, 0.01, 0.04), (-3.0, 0.01, 0.04), (-3.0, 0.01, 2.98), (3.0, 0.01, 2.98), u_len=2.0, v_len=1.0)
    cc["atst_steel_dark"].add_box(-3.00, 3.00, -0.05, 0.05, -0.30, 3.05)
    specs.append((f"{ASSET_PREFIX}court_fence_6m", cv, cc, 240.0))

    # 3. 4m Wide x 1.12m Tall Black Tubular Steel Picket Fence (`atst_picket_fence_4m`)
    pv = {
        "atst_steel_dark": make_bucket("atst_steel_dark"),
        "atst_picket_fence": make_bucket("atst_picket_fence", collidable=False),
    }
    pc = {"atst_steel_dark": make_bucket("atst_steel_dark")}
    for px in (-1.97, 0.0, 1.97):
        pv["atst_steel_dark"].add_box(px - 0.035, px + 0.035, -0.035, 0.035, -0.30, 1.16, uv_scale=0.5)
    pv["atst_picket_fence"].add_quad((-2.0, -0.01, 0.02), (2.0, -0.01, 0.02), (2.0, -0.01, 1.12), (-2.0, -0.01, 1.12), u_len=2.0, v_len=1.0)
    pv["atst_picket_fence"].add_quad((2.0, 0.01, 0.02), (-2.0, 0.01, 0.02), (-2.0, 0.01, 1.12), (2.0, 0.01, 1.12), u_len=2.0, v_len=1.0)
    pc["atst_steel_dark"].add_box(-2.00, 2.00, -0.05, 0.05, -0.30, 1.15)
    specs.append((f"{ASSET_PREFIX}picket_fence_4m", pv, pc, 220.0))

    # 4. 4.2m Slim Courtyard Pedestrian Lamp (`atst_courtyard_lamp`)
    lv = {
        "atst_steel_dark": make_bucket("atst_steel_dark"),
        "atst_emissive_fixture": make_bucket("atst_emissive_fixture", collidable=False),
    }
    lc = {"atst_steel_dark": make_bucket("atst_steel_dark")}
    lv["atst_steel_dark"].add_box(-0.08, 0.08, -0.08, 0.08, -0.35, 0.65)
    lv["atst_steel_dark"].add_box(-0.05, 0.05, -0.05, 0.05, 0.65, 4.15)
    lv["atst_steel_dark"].add_box(-0.18, 0.18, -0.18, 0.18, 4.10, 4.24)
    lv["atst_emissive_fixture"].add_box(-0.14, 0.14, -0.14, 0.14, 3.92, 4.10)
    lc["atst_steel_dark"].add_box(-0.08, 0.08, -0.08, 0.08, -0.35, 4.20)
    specs.append((f"{ASSET_PREFIX}courtyard_lamp", lv, lc, 220.0))

    archetypes_meta = []
    for name, vb, cb, ldist in specs:
        _, bmin, bmax, n_tris = build_atst_ydr_from_buckets(name, vb, out_stream_dir, cwxml_dir=cwxml_dir)
        build_atst_ybn_from_buckets(f"{name}_col", cb, out_stream_dir, cwxml_dir=cwxml_dir)
        archetypes_meta.append({
            "name": name, "col_name": f"{name}_col", "bmin": bmin, "bmax": bmax, "lod_dist": ldist, "tris": n_tris,
        })
    return archetypes_meta


def build_site_grounds_assets(
    reconcile_rows: list[dict[str, Any]],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate Stapleton Courts, Tot-Lots, DEM-draped Walkways, Fenced Lawns, Hoops, Benches & Trees."""
    parcel, road_u, sw_u, bldg_u = load_parcel_and_exclusions()
    safe_walk = parcel.difference(road_u).difference(sw_u).difference(bldg_u.buffer(0.20)).buffer(0)
    safe_amenity = parcel.difference(road_u).difference(sw_u).difference(bldg_u.buffer(1.40)).buffer(0)

    reusable_props = _build_reusable_site_props(out_stream_dir, cwxml_dir)
    arch_defs = list(reusable_props)
    entities: list[dict[str, Any]] = []

    # 1. Athletic Courts & Tot-Lot Playgrounds matching 2024 NYS 6-inch ortho layout
    pad_specs = [
        (f"{ASSET_PREFIX}court_whalf", "atst_court_blue", 6116.0, 5378.0, 14.0, 13.0, 22.44),
        (f"{ASSET_PREFIX}court_efull", "atst_court_blacktop", 6136.0, 5386.0, 26.0, 14.0, 22.44),
        (f"{ASSET_PREFIX}court_sblue", "atst_court_blue", 6136.0, 5343.0, 15.0, 13.0, 22.44),
        (f"{ASSET_PREFIX}pad_stot", "atst_playground_safety", 6118.0, 5337.0, 12.0, 11.0, 22.44),
        (f"{ASSET_PREFIX}pad_ntot", "atst_playground_safety", 6076.0, 5454.0, 12.0, 10.0, -67.55),
    ]
    pad_polys: list[Polygon] = []
    for pname, mat, cx, cy, w, h, yaw in pad_specs:
        gz = _dem_z_fivem(cx, cy, 10.5)
        pad_poly = affinity.rotate(box(cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5), yaw)
        assert safe_amenity.contains(pad_poly), f"Site pad {pname} left owned parcel bounds!"
        pad_polys.append(pad_poly)

        vb = {mat: make_bucket(mat), "atst_concrete_trim": make_bucket("atst_concrete_trim")}
        cb = {mat: make_bucket(mat)}
        vb[mat].add_box(-w * 0.5, w * 0.5, -h * 0.5, h * 0.5, 0.0, 0.08, uv_scale=1.0 / max(w, h))
        vb["atst_concrete_trim"].add_box(-w * 0.5 - 0.12, w * 0.5 + 0.12, -h * 0.5 - 0.12, h * 0.5 + 0.12, -0.75, 0.06, uv_scale=0.35)
        cb[mat].add_box(-w * 0.5, w * 0.5, -h * 0.5, h * 0.5, -0.75, 0.08)
        _, bmin, bmax, n_tris = build_atst_ydr_from_buckets(pname, vb, out_stream_dir, cwxml_dir=cwxml_dir)
        build_atst_ybn_from_buckets(f"{pname}_col", cb, out_stream_dir, cwxml_dir=cwxml_dir)
        arch_defs.append({"name": pname, "col_name": f"{pname}_col", "bmin": bmin, "bmax": bmax, "lod_dist": 320.0, "tris": n_tris})
        entities.append({"arch": pname, "xyz": [cx, cy, gz + 0.03], "yaw_deg": yaw, "lod_dist": 320.0})

    # Add basketball hoops & open-access perimeter chain-link fencing on East/West Basketball Courts
    # West Half Court hoop on North edge
    hw_x, hw_y = blender_local_to_fivem(0.0, 5.6, 0.0, (6116.0, 5378.0, 10.68), 22.44)[:2]
    entities.append({"arch": f"{ASSET_PREFIX}bball_hoop", "xyz": [hw_x, hw_y, _dem_z_fivem(hw_x, hw_y) + 0.08], "yaw_deg": 22.44 + 180.0, "lod_dist": 220.0})
    # East Full Court opposing hoops on West & East ends
    for hx_l, h_yaw in ((-11.8, 22.44 - 90.0), (11.8, 22.44 + 90.0)):
        hx, hy = blender_local_to_fivem(hx_l, 0.0, 0.0, (6136.0, 5386.0, 9.88), 22.44)[:2]
        entities.append({"arch": f"{ASSET_PREFIX}bball_hoop", "xyz": [hx, hy, _dem_z_fivem(hx, hy) + 0.08], "yaw_deg": h_yaw, "lod_dist": 220.0})
    # Chain-link court backstop fences along north & south long edges of East court (ends left open for entrance!)
    for fx_l in (-9.0, -3.0, 3.0, 9.0):
        for fy_l in (-7.2, 7.2):
            fx, fy = blender_local_to_fivem(fx_l, fy_l, 0.0, (6136.0, 5386.0, 9.88), 22.44)[:2]
            entities.append({"arch": f"{ASSET_PREFIX}court_fence_6m", "xyz": [fx, fy, _dem_z_fivem(fx, fy)], "yaw_deg": 22.44, "lod_dist": 240.0})

    # 2. DEM-Draped Campus Pedestrian Walkway Network connecting ALL 6 residential buildings & courts
    spines = [
        LineString([(6030, 5466), (6088, 5448), (6125, 5502), (6148, 5490)]),
        LineString([(6045, 5476), (6080, 5392), (6098, 5342), (6165, 5385)]),
        LineString([(6098, 5342), (6185, 5300), (6206, 5345)]),
        LineString([(6088, 5448), (6116, 5378), (6136, 5386), (6172, 5388)]),
        LineString([(6116, 5378), (6118, 5337), (6136, 5343)]),
    ]
    door_approaches: list[tuple[float, float]] = []
    for r in reconcile_rows:
        wx, wy, wz = r["fivem_anchor_xyz"]
        yaw = float(r["orientation_deg_ccw"])
        d = get_variant_envelope_datum(r)
        # Spur directly from each building's Core A & Core B `-Y` entry apron to central promenade
        for cx_l in (d["core_a_x"], d["core_b_x"]):
            p_door = blender_local_to_fivem(cx_l, float(d["mid_y"]) - 0.1, 0.0, (wx, wy, wz), yaw)[:2]
            p_walk = blender_local_to_fivem(cx_l, float(d["mid_y"]) - 7.5, 0.0, (wx, wy, wz), yaw)[:2]
            spines.append(LineString([p_door, p_walk]))
            door_approaches.append(p_door)
        # Also run concrete perimeter walk immediately outside each `-Y` lobby entrance along building front
        p_w = blender_local_to_fivem(d["core_a_x"] - 3.5, float(d["mid_y"]) - 2.0, 0.0, (wx, wy, wz), yaw)[:2]
        p_e = blender_local_to_fivem(d["core_b_x"] + 3.5, float(d["mid_y"]) - 2.0, 0.0, (wx, wy, wz), yaw)[:2]
        spines.append(LineString([p_w, p_e]))

    pads_union = unary_union(pad_polys).buffer(0.6)
    walk_poly = (
        unary_union([ln.buffer(1.65) for ln in spines])
        .intersection(safe_walk)
        .difference(pads_union)
        .simplify(0.25, preserve_topology=True)
        .intersection(safe_walk)
        .buffer(0)
    )

    site_anchor = (6120.0, 5420.0, _dem_z_fivem(6120.0, 5420.0))
    path_vis = {"atst_walkway_concrete": make_bucket("atst_walkway_concrete")}
    path_col = {"atst_walkway_concrete": make_bucket("atst_walkway_concrete")}
    _drape_polygon_to_buckets(walk_poly, path_vis["atst_walkway_concrete"], path_col["atst_walkway_concrete"], 0.03, 0.45, site_anchor, uv_scale=0.35)
    _, pbmin, pbmax, p_tris = build_atst_ydr_from_buckets(f"{ASSET_PREFIX}site_paths", path_vis, out_stream_dir, cwxml_dir=cwxml_dir)
    build_atst_ybn_from_buckets(f"{ASSET_PREFIX}site_paths_col", path_col, out_stream_dir, cwxml_dir=cwxml_dir, world_offset=site_anchor, heading_deg_ccw=0.0)
    arch_defs.append({"name": f"{ASSET_PREFIX}site_paths", "col_name": f"{ASSET_PREFIX}site_paths_col", "bmin": pbmin, "bmax": pbmax, "lod_dist": 450.0, "tris": p_tris})
    entities.append({"arch": f"{ASSET_PREFIX}site_paths", "xyz": list(site_anchor), "yaw_deg": 0.0, "lod_dist": 450.0})

    # 3. Curated Mowed Courtyard Lawn Panels & Non-Blocking Perimeter Steel Picket Fences
    lawn_boxes = [
        affinity.rotate(box(6062, 5422, 6086, 5444), 22.44),
        affinity.rotate(box(6106, 5450, 6136, 5482), 22.44),
        affinity.rotate(box(6142, 5424, 6166, 5454), 22.44),
        affinity.rotate(box(6092, 5290, 6118, 5318), 22.44),
        affinity.rotate(box(6144, 5304, 6168, 5326), 22.44),
    ]
    door_keepout = unary_union([Point(x, y).buffer(5.0) for x, y in door_approaches])
    lawn_clip = safe_amenity.difference(walk_poly.buffer(1.1)).difference(pads_union).difference(door_keepout).buffer(0)
    lawns = [lb.intersection(lawn_clip).buffer(0) for lb in lawn_boxes]
    lawn_union = (
        unary_union([lw for lw in lawns if not lw.is_empty and lw.area > 40.0])
        .simplify(0.25, preserve_topology=True)
        .intersection(safe_amenity)
        .difference(sw_u)
        .buffer(0)
    )

    lawn_vis = {"atst_lawn_grass": make_bucket("atst_lawn_grass")}
    lawn_col = {"atst_lawn_grass": make_bucket("atst_lawn_grass")}
    _drape_polygon_to_buckets(lawn_union, lawn_vis["atst_lawn_grass"], lawn_col["atst_lawn_grass"], 0.02, 0.45, site_anchor, uv_scale=0.25)
    _, lbmin, lbmax, l_tris = build_atst_ydr_from_buckets(f"{ASSET_PREFIX}site_lawns", lawn_vis, out_stream_dir, cwxml_dir=cwxml_dir)
    build_atst_ybn_from_buckets(f"{ASSET_PREFIX}site_lawns_col", lawn_col, out_stream_dir, cwxml_dir=cwxml_dir, world_offset=site_anchor, heading_deg_ccw=0.0)
    arch_defs.append({"name": f"{ASSET_PREFIX}site_lawns", "col_name": f"{ASSET_PREFIX}site_lawns_col", "bmin": lbmin, "bmax": lbmax, "lod_dist": 450.0, "tris": l_tris})
    entities.append({"arch": f"{ASSET_PREFIX}site_lawns", "xyz": list(site_anchor), "yaw_deg": 0.0, "lod_dist": 450.0})

    # Place Black Picket Fences (`atst_picket_fence_4m`) along straight outer lawn boundaries (leaving >=5m corner/walk gaps!)
    fence_count = 0
    lawn_polys = list(lawn_union.geoms) if isinstance(lawn_union, MultiPolygon) else [lawn_union]
    for lp in lawn_polys:
        if lp.area < 80.0:
            continue
        ring = lp.exterior
        total_l = ring.length
        d_cur = 4.5
        while d_cur + 4.5 < total_l:
            p0 = ring.interpolate(d_cur)
            p1 = ring.interpolate(d_cur + 3.8)
            mid = Point(0.5 * (p0.x + p1.x), 0.5 * (p0.y + p1.y))
            seg_len = math.hypot(p1.x - p0.x, p1.y - p0.y)
            if seg_len > 3.2 and safe_amenity.contains(mid) and walk_poly.distance(mid) > 0.7 and not door_keepout.contains(mid):
                fyaw = math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x))
                fz = _dem_z_fivem(mid.x, mid.y, site_anchor[2])
                entities.append({"arch": f"{ASSET_PREFIX}picket_fence_4m", "xyz": [mid.x, mid.y, fz], "yaw_deg": fyaw, "lod_dist": 220.0})
                fence_count += 1
            d_cur += 7.5  # leave generous open walkthrough gaps!

    # 4. Vanilla Permanent Site Props: Trees, Benches, Bins, Lamps strictly inside safe parcel
    tree_pts = []
    for lp in lawn_polys:
        if lp.area < 90.0:
            continue
        c = lp.representative_point()
        if safe_amenity.contains(c) and c.distance(bldg_u) > 6.5:
            tree_pts.append((c.x, c.y, "prop_tree_birch_03" if len(tree_pts) % 2 == 0 else "prop_tree_birch_03b"))

    for tx, ty, tarch in tree_pts:
        entities.append({"arch": tarch, "xyz": [tx, ty, _dem_z_fivem(tx, ty) - 0.05], "yaw_deg": (tx * 37.0) % 360.0, "lod_dist": 240.0})

    # Place Benches, Bins & Lamps along courtyard spines overlooking courts & entrances
    furniture_spots = [
        (6109.0, 5375.0, 112.4, "prop_bench_01b"),
        (6111.0, 5381.0, 112.4, "prop_bin_04a"),
        (6131.0, 5368.0, 22.4, "prop_bench_01b"),
        (6141.0, 5368.0, 22.4, "prop_bench_01b"),
        (6125.0, 5365.0, 22.4, "prop_bin_04a"),
        (6092.0, 5452.0, -67.5, "prop_bench_01b"),
        (6085.0, 5444.0, 0.0, f"{ASSET_PREFIX}courtyard_lamp"),
        (6108.0, 5392.0, 22.4, f"{ASSET_PREFIX}courtyard_lamp"),
        (6128.0, 5368.0, 22.4, f"{ASSET_PREFIX}courtyard_lamp"),
        (6158.0, 5392.0, 22.4, f"{ASSET_PREFIX}courtyard_lamp"),
        (6105.0, 5340.0, 22.4, f"{ASSET_PREFIX}courtyard_lamp"),
        (6168.0, 5330.0, 22.4, f"{ASSET_PREFIX}courtyard_lamp"),
    ]
    for fx, fy, fyaw, farch in furniture_spots:
        pt = Point(fx, fy)
        if parcel.contains(pt) and not bldg_u.intersects(pt):
            entities.append({"arch": farch, "xyz": [fx, fy, _dem_z_fivem(fx, fy)], "yaw_deg": fyaw, "lod_dist": 220.0})

    return {
        "archetypes": arch_defs,
        "entities": entities,
        "metrics": {
            "parcel_area_m2": round(parcel.area, 2),
            "walkway_area_m2": round(walk_poly.area, 2),
            "lawn_area_m2": round(lawn_union.area, 2),
            "courts_and_pads": len(pad_specs),
            "picket_fence_segments": fence_count,
            "trees": len(tree_pts),
            "total_grounds_entities": len(entities),
            "road_encroachment_m2": round(walk_poly.union(lawn_union).intersection(road_u).area, 4),
            "sidewalk_encroachment_m2": round(walk_poly.union(lawn_union).intersection(sw_u).area, 4),
            "parcel_outside_m2": round(walk_poly.union(lawn_union).difference(parcel).area, 4),
        },
    }
