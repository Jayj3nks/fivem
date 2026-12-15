"""Project Atlas — High-Resolution 1:1 Street Image-Layering & Sector Verification Tool (`sector_image_layer_tool.py`).

Renders razor-sharp, 50m-coordinate-gridded 2024 6-inch Orthophoto + Compiled Binary YMAP Overlays +
Nearest Real Ground-Level Street Photos side-by-side for EVERY major corridor across all 8 Staten Island Sectors.

Allows Vision-Capable Sector Subagents (and human reviewers) to:
  1. Layer the exact compiled Native GTA V buildings, MLOs, fences, walls, gravestones, hydrants, signals,
     stop signs, streetlights, and trees DIRECTLY ON TOP of the real 2024 6-inch orthophoto.
  2. Read exact FiveM `(X, Y)` coordinates to 1-meter precision directly off the coordinate-gridded aerial photo!
  3. Trace missing real-world fences, walls, gates, courts, pools, benches, and commercial props 1-for-1 into
     `config/atlas-foundation/sectors/<sector_id>/pinned_1to1.json`, AND add explicit `exclude_zones` wherever
     any prop/tree/grave disagrees with the real image!
  4. Re-render and visually confirm 100% 1-for-1 accuracy directly over the real photograph!
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon, shape
from shapely.ops import polygonize, unary_union

import pymateria.gta5 as gta5

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.coords import epsg32118_to_fivem, fivem_to_epsg32118, wgs84_to_fivem
from atlas_foundation.street_atlas import (
    GPKG_PATH as STREET_GPKG_PATH,
    ORTHO_DIR,
    ORTHO_ORIGIN_E,
    ORTHO_ORIGIN_N,
    ORTHO_TILE_M,
    PHOTOS_DIR,
)

PLANIMETRIC_CACHE = Path(r"C:\Users\Shadow\atlas-gis-cache\planimetric_si")
SECTORS_DIR = REPO_ROOT / "config" / "atlas-foundation" / "sectors"
OUT_ROOT = REPORTS_DIR / "renders" / "sector_layered_sheets"

# 8 Comprehensive Staten Island Sectors -> each with pinpoint high-res 400m-650m inspection windows (0.3-0.5 m/px!)
SECTOR_WINDOWS: dict[str, list[dict[str, Any]]] = {
    "sector_01_clove_zoo_forest": [
        {"id": "01a_clove_condos_stpeters", "title": "1A: 1000/1050/1100 Clove Rd Condos, Pool & St. Peter's Cemetery South", "cx": 3740.0, "cy": 5190.0, "half_m": 260.0},
        {"id": "01b_si_zoo_is27_stpeters",  "title": "1B: Staten Island Zoo / Barrett Park, IS 27 & St. Peter's Cemetery West", "cx": 3280.0, "cy": 5700.0, "half_m": 280.0},
        {"id": "01c_forest_broadway_ps45",  "title": "1C: Forest Ave & Broadway McDonald's, Car Wash, Thompson Park & PS 45", "cx": 3160.0, "cy": 6160.0, "half_m": 260.0},
        {"id": "01d_victory_castleton",     "title": "1D: Victory Blvd & Clove Rd / Castleton Corners Commercial Corridor", "cx": 3620.0, "cy": 4520.0, "half_m": 280.0},
    ],
    "sector_02_stgeorge_stapleton": [
        {"id": "02a_stgeorge_ferry_ballpark", "title": "2A: St. George Ferry, Ballpark, 9/11 Memorial, Borough Hall & Theatre", "cx": 6600.0, "cy": 7760.0, "half_m": 320.0},
        {"id": "02b_jersey_st_brighton",      "title": "2B: Jersey St, New Brighton & Richmond Terrace", "cx": 5750.0, "cy": 7750.0, "half_m": 280.0},
        {"id": "02c_stapleton_bay_st",        "title": "2C: Stapleton Waterfront, Tappen Park & Bay St Corridor", "cx": 6600.0, "cy": 5650.0, "half_m": 300.0},
        {"id": "02d_snug_harbor_campus",      "title": "2D: Snug Harbor Cultural Center & Sailors' Snug Harbor Grounds", "cx": 4420.0, "cy": 7680.0, "half_m": 300.0},
    ],
    "sector_03_portrichmond_mariners": [
        {"id": "03a_port_richmond_ave",     "title": "3A: Port Richmond Ave, Castleton Ave & DEP Waterfront", "cx": 1520.0, "cy": 6680.0, "half_m": 300.0},
        {"id": "03b_forest_ave_west_plaza", "title": "3B: Forest Ave West Commercial Strip & Shopping Plazas", "cx": 1820.0, "cy": 5920.0, "half_m": 300.0},
        {"id": "03c_bayonne_bridge_entry",  "title": "3C: Bayonne Bridge Approach & MLK Expressway Tie-In", "cx": 820.0, "cy": 6620.0, "half_m": 320.0},
        {"id": "03d_mariners_goethals",     "title": "3D: Mariners Harbor & Goethals Bridge Approach", "cx": -2200.0, "cy": 6050.0, "half_m": 340.0},
    ],
    "sector_04_southbeach_fortwadsworth": [
        {"id": "04a_fort_wadsworth_vnb",    "title": "4A: Fort Wadsworth, Battery Weed & Verrazzano Bridge Approach", "cx": 7650.0, "cy": 3280.0, "half_m": 340.0},
        {"id": "04b_south_beach_boardwalk", "title": "4B: South Beach / FDR Boardwalk, Parking Lots & Capodanno Blvd", "cx": 6980.0, "cy": 1650.0, "half_m": 320.0},
        {"id": "04c_midland_beach_hylan",   "title": "4C: Midland Beach, Auto Row & Hylan Blvd East", "cx": 4950.0, "cy": 1150.0, "half_m": 300.0},
        {"id": "04d_rosebank_bay_st",       "title": "4D: Rosebank, Bay St & Verrazzano Side Streets", "cx": 7180.0, "cy": 4250.0, "half_m": 280.0},
    ],
    "sector_05_todthill_newdorp_oakwood": [
        {"id": "05a_new_dorp_lane_hylan",   "title": "5A: New Dorp Lane, Hylan Blvd McDonald's & Commercial Plaza", "cx": 4160.0, "cy": 280.0, "half_m": 300.0},
        {"id": "05b_moravian_cemetery",     "title": "5B: Moravian Cemetery & Todt Hill Rd / Richmond Rd", "cx": 3150.0, "cy": 1100.0, "half_m": 360.0},
        {"id": "05c_historic_richmondtown", "title": "5C: Historic Richmond Town Courthouse & Clarke Ave", "cx": 1520.0, "cy": -100.0, "half_m": 300.0},
        {"id": "05d_dongan_hills_grant",    "title": "5D: Dongan Hills, Grant City & Hylan Blvd Corridor", "cx": 4850.0, "cy": 2250.0, "half_m": 300.0},
    ],
    "sector_06_mall_freshkills_bullshead": [
        {"id": "06a_staten_island_mall",    "title": "6A: Staten Island Mall MLO, Parking Ring & Richmond Ave", "cx": -1040.0, "cy": 920.0, "half_m": 340.0},
        {"id": "06b_richmond_ave_bullshead","title": "6B: Richmond Ave & Victory Blvd (Bulls Head Commercial)", "cx": -750.0, "cy": 3880.0, "half_m": 300.0},
        {"id": "06c_coned_westshore",       "title": "6C: Con Ed Arthur Kill & West Shore Warehouse Industrial", "cx": -3900.0, "cy": 2050.0, "half_m": 340.0},
        {"id": "06d_new_springville_lots",  "title": "6D: New Springville Shopping Plazas & Heartland Village", "cx": -1150.0, "cy": 1850.0, "half_m": 300.0},
    ],
    "sector_07_greatkills_eltingville_annadale": [
        {"id": "07a_great_kills_hylan",     "title": "7A: Great Kills, Hylan Blvd & Great Kills Harbor Marina", "cx": 950.0, "cy": -2750.0, "half_m": 340.0},
        {"id": "07b_eltingville_transit",   "title": "7B: Eltingville Transit Center, Richmond Ave & Amboy Rd", "cx": -1150.0, "cy": -3350.0, "half_m": 320.0},
        {"id": "07c_annadale_huguenot",     "title": "7C: Annadale & Huguenot Village / Amboy Rd Corridor", "cx": -2850.0, "cy": -4350.0, "half_m": 300.0},
        {"id": "07d_wolfes_pond_park",      "title": "7D: Wolfe's Pond Park, Beach & Hylan Blvd South", "cx": -3850.0, "cy": -6450.0, "half_m": 340.0},
    ],
    "sector_08_tottenville_charleston_outerbridge": [
        {"id": "08a_bricktown_charleston",  "title": "8A: Bricktown Centre Shopping Plazas & Veterans Rd West", "cx": -6150.0, "cy": -4780.0, "half_m": 320.0},
        {"id": "08b_outerbridge_approach",  "title": "8B: Outerbridge Crossing Approach & Page Ave Interchange", "cx": -6880.0, "cy": -5380.0, "half_m": 340.0},
        {"id": "08c_tottenville_main_st",   "title": "8C: Tottenville Main St, Amboy Rd & Tottenville High School", "cx": -7380.0, "cy": -7220.0, "half_m": 320.0},
        {"id": "08d_conference_house_park", "title": "8D: Conference House Park & Southern Tip Waterfront", "cx": -8120.0, "cy": -8080.0, "half_m": 320.0},
    ],
}


def _stitch_ortho(e0: float, n0: float, e1: float, n1: float, out_w: int, out_h: int) -> Image.Image:
    canvas = Image.new("RGB", (out_w, out_h), (22, 28, 34))
    tx0 = int(math.floor((e0 - ORTHO_ORIGIN_E) / ORTHO_TILE_M))
    tx1 = int(math.floor((e1 - ORTHO_ORIGIN_E) / ORTHO_TILE_M))
    ty0 = int(math.floor((n0 - ORTHO_ORIGIN_N) / ORTHO_TILE_M))
    ty1 = int(math.floor((n1 - ORTHO_ORIGIN_N) / ORTHO_TILE_M))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            fp = ORTHO_DIR / f"o_{tx:03d}_{ty:03d}.jpg"
            if not fp.is_file():
                continue
            te0, tn0 = ORTHO_ORIGIN_E + tx * ORTHO_TILE_M, ORTHO_ORIGIN_N + ty * ORTHO_TILE_M
            te1, tn1 = te0 + ORTHO_TILE_M, tn0 + ORTHO_TILE_M
            oe0, oe1, on0, on1 = max(e0, te0), min(e1, te1), max(n0, tn0), min(n1, tn1)
            if oe1 <= oe0 or on1 <= on0:
                continue
            im = Image.open(fp).convert("RGB")
            iw, ih = im.size
            sx0 = int(round((oe0 - te0) / ORTHO_TILE_M * iw))
            sx1 = int(round((oe1 - te0) / ORTHO_TILE_M * iw))
            sy0 = int(round((tn1 - on1) / ORTHO_TILE_M * ih))
            sy1 = int(round((tn1 - on0) / ORTHO_TILE_M * ih))
            if sx1 <= sx0 or sy1 <= sy0:
                continue
            dx0 = int(round((oe0 - e0) / (e1 - e0) * out_w))
            dx1 = int(round((oe1 - e0) / (e1 - e0) * out_w))
            dy0 = int(round((n1 - on1) / (n1 - n0) * out_h))
            dy1 = int(round((n1 - on0) / (n1 - n0) * out_h))
            if dx1 <= dx0 or dy1 <= dy0:
                continue
            canvas.paste(im.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.Resampling.BILINEAR), (dx0, dy0))
    return canvas


def _load_nearest_ground_photos(cx: float, cy: float, half_m: float, limit: int = 3) -> list[tuple[Path, str]]:
    """Find up to 3 real cached street-level ground photos inside this window so reviewers see BOTH aerial + eye-level!"""
    out: list[tuple[Path, str]] = []
    if not STREET_GPKG_PATH.is_file() or not PHOTOS_DIR.is_dir():
        return out
    conn = sqlite3.connect(str(STREET_GPKG_PATH))
    rows = conn.execute(
        "SELECT local_image_rel, matched_street_name, fivem_x, fivem_y FROM street_level_photos "
        "WHERE fivem_x BETWEEN ? AND ? AND fivem_y BETWEEN ? AND ? AND local_image_rel IS NOT NULL",
        (cx - half_m, cx + half_m, cy - half_m, cy + half_m),
    ).fetchall()
    conn.close()
    rows.sort(key=lambda r: (float(r[2]) - cx) ** 2 + (float(r[3]) - cy) ** 2)
    seen_st: set[str] = set()
    for rel, st, fx, fy in rows:
        p = PHOTOS_DIR.parent / str(rel)
        if not p.is_file():
            p = PHOTOS_DIR / Path(str(rel)).name
        if not p.is_file():
            continue
        sn = str(st or "Street View")
        if sn in seen_st and len(rows) > limit * 2:
            continue
        seen_st.add(sn)
        out.append((p, f"{sn} ({float(fx):.0f}, {float(fy):.0f})"))
        if len(out) >= limit:
            break
    return out


def render_sector_sheets(sector_ids: list[str] | None = None) -> dict[str, list[str]]:
    targets = sector_ids if sector_ids else sorted(SECTOR_WINDOWS.keys())

    # Pre-index compiled streetscape YMAPs & MLOs once
    ss_dir = ATLAS_RESOURCES_DIR / "atlas_si_streetscape_world" / "stream"
    lw_dir = ATLAS_RESOURCES_DIR / "atlas_si_landmarks_world" / "stream"
    ymap_meta: list[tuple[Path, float, float, float, float]] = []
    for d in (ss_dir, lw_dir):
        if not d.is_dir():
            continue
        for yp in sorted(d.glob("*.ymap")):
            md = gta5.MapData.import_rsc(str(yp)).result
            ymap_meta.append((
                yp,
                float(md.entities_extents_min.x), float(md.entities_extents_min.y),
                float(md.entities_extents_max.x), float(md.entities_extents_max.y),
            ))

    mlo_pts: list[tuple[float, float, str]] = [
        (6585.0, 7775.0, "si_mlo_st_george_terminal"),
        (-1040.0, 920.0, "si_mlo_staten_island_mall"),
    ]
    for rdir in sorted(ATLAS_RESOURCES_DIR.glob("atlas_mlo_*")):
        for yp in (rdir / "stream").rglob("*_exterior.ymap"):
            try:
                md = gta5.MapData.import_rsc(str(yp)).result
                if md.entities:
                    e = md.entities[0]
                    mlo_pts.append((float(e.position.x), float(e.position.y), rdir.name.replace("atlas_mlo_", "")))
            except Exception:
                pass

    # Load Official Planimetric Parking Lots + OSM Cemeteries for crisp visual boundary overlays!
    park_lots: list[Polygon] = []
    pl_p = PLANIMETRIC_CACHE / "nyc_planimetric_parking_si.geojson"
    if pl_p.is_file():
        for f in json.loads(pl_p.read_text(encoding="utf-8")).get("features", []):
            g = shape(f["geometry"])
            for p in ([g] if g.geom_type == "Polygon" else [x for x in getattr(g, "geoms", []) if x.geom_type == "Polygon"]):
                pts = [wgs84_to_fivem(lat, lon, 0.0)[:2] for lon, lat in p.exterior.coords]
                if len(pts) >= 4:
                    park_lots.append(Polygon(pts))

    cemeteries: list[Polygon] = []
    osm_p = PLANIMETRIC_CACHE / "osm_staten_island_microfeatures.json"
    if osm_p.is_file():
        raw = json.loads(osm_p.read_text(encoding="utf-8"))
        els = raw.get("elements", [])
        nodes = {int(e["id"]): wgs84_to_fivem(float(e["lat"]), float(e["lon"]), 0.0)[:2] for e in els if e.get("type") == "node"}
        ways_by_id = {}
        for e in els:
            if e.get("type") == "way":
                pts = [nodes[int(n)] for n in e.get("nodes", []) if int(n) in nodes]
                if len(pts) >= 2:
                    ways_by_id[int(e["id"])] = pts
        for e in els:
            tags = e.get("tags") or {}
            if not (tags.get("landuse") == "cemetery" or tags.get("amenity") == "grave_yard"):
                continue
            if e.get("type") == "way":
                pts = ways_by_id.get(int(e["id"]), [])
                if len(pts) >= 4 and pts[0] == pts[-1]:
                    p = Polygon(pts).buffer(0)
                    for pg in ([p] if p.geom_type == "Polygon" else [x for x in getattr(p, "geoms", []) if x.geom_type == "Polygon"]):
                        if pg.area >= 250.0:
                            cemeteries.append(pg)
            elif e.get("type") == "relation":
                outers, inners = [], []
                for m in e.get("members", []):
                    if m.get("type") != "way":
                        continue
                    wpts = ways_by_id.get(int(m["ref"]))
                    if not wpts or len(wpts) < 2:
                        continue
                    (inners if m.get("role") == "inner" else outers).append(LineString(wpts))
                if outers:
                    in_u = unary_union([p.buffer(0) for p in polygonize(inners)]) if inners else None
                    for op in polygonize(outers):
                        gf = op.buffer(0).difference(in_u) if in_u is not None else op.buffer(0)
                        for pg in ([gf] if gf.geom_type == "Polygon" else [x for x in getattr(gf, "geoms", []) if x.geom_type == "Polygon"]):
                            if pg.area >= 250.0:
                                cemeteries.append(pg)

    rendered: dict[str, list[str]] = {}
    map_sz = 1040
    strip_w = 360
    hdr_h = 56

    for sid in targets:
        windows = SECTOR_WINDOWS.get(sid, [])
        s_out_dir = OUT_ROOT / sid
        s_out_dir.mkdir(parents=True, exist_ok=True)
        out_files: list[str] = []

        for w in windows:
            cx, cy, hm = w["cx"], w["cy"], w["half_m"]
            fx0, fx1, fy0, fy1 = cx - hm, cx + hm, cy - hm, cy + hm
            e0, n0, _ = fivem_to_epsg32118(fx0, fy0, 0.0)
            e1, n1, _ = fivem_to_epsg32118(fx1, fy1, 0.0)
            e_lo, e_hi, n_lo, n_hi = min(e0, e1), max(e0, e1), min(n0, n1), max(n0, n1)

            base_im = _stitch_ortho(e_lo, n_lo, e_hi, n_hi, map_sz, map_sz).convert("RGBA")
            ov = Image.new("RGBA", (map_sz, map_sz), (0, 0, 0, 0))
            dr = ImageDraw.Draw(ov)

            def fm_to_px(fx: float, fy: float) -> tuple[float, float]:
                ee, en, _ = fivem_to_epsg32118(fx, fy, 0.0)
                return ((ee - e_lo) / (e_hi - e_lo) * map_sz, (n_hi - en) / (n_hi - n_lo) * map_sz)

            # 1. Subtle 50m FiveM Coordinate Grid so reviewers can read exact (X, Y) to 1m off the photo!
            gx_start = int(math.ceil(fx0 / 50.0) * 50)
            for gx in range(gx_start, int(fx1) + 1, 50):
                px, _ = fm_to_px(float(gx), cy)
                dr.line([(px, 0), (px, map_sz)], fill=(255, 255, 255, 42), width=1)
                if gx % 100 == 0:
                    dr.text((px + 3, 4), f"X={gx}", fill=(255, 255, 180, 230))
                    dr.text((px + 3, map_sz - 16), f"X={gx}", fill=(255, 255, 180, 230))
            gy_start = int(math.ceil(fy0 / 50.0) * 50)
            for gy in range(gy_start, int(fy1) + 1, 50):
                _, py = fm_to_px(cx, float(gy))
                dr.line([(0, py), (map_sz, py)], fill=(255, 255, 255, 42), width=1)
                if gy % 100 == 0:
                    dr.text((4, py + 2), f"Y={gy}", fill=(255, 255, 180, 230))

            # 2. Official Planimetric Parking Lots (yellow outline) & Official OSM Cemeteries (lavender outline)
            for pl in park_lots:
                b = pl.bounds
                if b[2] < fx0 or b[0] > fx1 or b[3] < fy0 or b[1] > fy1:
                    continue
                pts = [fm_to_px(x, y) for x, y in pl.exterior.coords]
                dr.polygon(pts, fill=(255, 230, 0, 28), outline=(255, 230, 0, 180))
            for cm in cemeteries:
                b = cm.bounds
                if b[2] < fx0 or b[0] > fx1 or b[3] < fy0 or b[1] > fy1:
                    continue
                pts = [fm_to_px(x, y) for x, y in cm.exterior.coords]
                dr.polygon(pts, fill=(190, 130, 255, 36), outline=(210, 160, 255, 230))

            # 3. Overlay EVERY compiled entity in this exact window!
            cnt = {"bldg": 0, "fence": 0, "grave": 0, "tree": 0, "infra": 0, "icon": 0}
            for yp, mnx, mny, mxx, mxy in ymap_meta:
                if mxx < fx0 or mnx > fx1 or mxy < fy0 or mny > fy1:
                    continue
                md = gta5.MapData.import_rsc(str(yp)).result
                for e in md.entities:
                    ex, ey = float(e.position.x), float(e.position.y)
                    if not (fx0 <= ex <= fx1 and fy0 <= ey <= fy1):
                        continue
                    an = str(e.archetype_name.string or "").lower()
                    px, py = fm_to_px(ex, ey)
                    if an.startswith(("lf_house", "db_apart", "si_v3_ref_")):
                        dr.rectangle([px - 4, py - 4, px + 4, py + 4], fill=(0, 215, 255, 150), outline=(0, 120, 180, 230))
                        cnt["bldg"] += 1
                    elif "fnc" in an or "wall" in an or "guardrail" in an or "barier" in an or "bush_neat" in an:
                        dr.ellipse([px - 2.5, py - 2.5, px + 2.5, py + 2.5], fill=(255, 50, 220, 235))
                        cnt["fence"] += 1
                    elif "grave" in an:
                        dr.ellipse([px - 2.2, py - 2.2, px + 2.2, py + 2.2], fill=(255, 255, 255, 235), outline=(120, 60, 190, 255))
                        cnt["grave"] += 1
                    elif an.startswith("prop_tree_"):
                        dr.ellipse([px - 2.5, py - 2.5, px + 2.5, py + 2.5], fill=(80, 255, 90, 165))
                        cnt["tree"] += 1
                    elif an.startswith("atlk_"):
                        dr.rectangle([px - 5, py - 5, px + 5, py + 5], fill=(255, 215, 0, 210), outline=(255, 255, 255, 255))
                        cnt["icon"] += 1
                    else:
                        dr.ellipse([px - 2.0, py - 2.0, px + 2.0, py + 2.0], fill=(255, 145, 0, 210))
                        cnt["infra"] += 1

            # 4. Bright green Polymorph MLO badges
            n_mlo = 0
            for mx, my, mname in mlo_pts:
                if fx0 <= mx <= fx1 and fy0 <= my <= fy1:
                    px, py = fm_to_px(mx, my)
                    dr.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(0, 255, 90, 190), outline=(255, 255, 255, 255), width=2)
                    dr.text((px + 12, py - 6), mname, fill=(140, 255, 160, 255))
                    n_mlo += 1

            comp_map = Image.alpha_composite(base_im, ov).convert("RGB")
            sheet = Image.new("RGB", (map_sz + strip_w, map_sz + hdr_h), (14, 18, 24))
            sheet.paste(comp_map, (0, hdr_h))
            ds = ImageDraw.Draw(sheet)
            ds.text((12, 10), f"[{sid}] {w['title']}", fill=(255, 255, 255))
            ds.text(
                (12, 32),
                f"Cyan=NativeGTA Bldgs({cnt['bldg']}) Green=MLO({n_mlo}) Magenta=Fences({cnt['fence']}) White=Graves({cnt['grave']}) Lime=Trees({cnt['tree']}) Org=Hydrants/Signals/Lamps({cnt['infra']}) YelBox=Parking LavBox=Cemetery",
                fill=(185, 220, 255),
            )

            # Right strip: Up to 3 real eye-level street photos nearest this corridor!
            photos = _load_nearest_ground_photos(cx, cy, hm, limit=3)
            ds.text((map_sz + 10, hdr_h + 6), f"REAL GROUND STREET PHOTOS ({len(photos)}):", fill=(255, 225, 130))
            py_cur = hdr_h + 28
            for pp, plabel in photos:
                try:
                    pim = Image.open(pp).convert("RGB")
                    pw = strip_w - 20
                    ph = min(300, int(round(pim.height * (pw / max(1, pim.width)))))
                    sheet.paste(pim.resize((pw, ph), Image.Resampling.BILINEAR), (map_sz + 10, py_cur))
                    ds.text((map_sz + 12, py_cur + ph + 3), plabel[:44], fill=(200, 225, 255))
                    py_cur += ph + 24
                except Exception:
                    continue

            out_p = s_out_dir / f"{w['id']}.png"
            sheet.save(out_p, optimize=True)
            out_files.append(str(out_p))
            print(f"  + {sid}/{out_p.name} (bldg={cnt['bldg']} fence={cnt['fence']} grave={cnt['grave']} tree={cnt['tree']} infra={cnt['infra']})", flush=True)
        rendered[sid] = out_files
    return rendered


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sectors", nargs="*", default=None)
    args = ap.parse_args()
    render_sector_sheets(args.sectors)
