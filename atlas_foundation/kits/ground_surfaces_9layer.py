"""Project Atlas — 9-Surface Photogrammetric Ground Compiler Companion (`ground_surfaces_9layer.py`).

Upgrades every `si_v3_t*_q*_gnd.ydr` (+0 net new MapDataStore slots, +0 new YTDs — reuses textures
already resident in every `si_v3_gnd_*.ytd`!) with crisp real-world NYC photogrammetric surfaces:

  1. Paved Commercial & Condo Parking Lots (`3,060` NYC Planimetric polygons) + Painted White Stalls
  2. Painted NYC Parks Basketball Courts (`491010` + OSM): green deck, blue painted keys, white lines/3pt arcs
  3. Painted NYC Parks Tennis Courts (`491060` + OSM): terracotta/green courts + white service boxes
  4. NYC Parks Handball Courts (`491030`): worn asphalt + white court lines
  5. Rubberized NYC Parks Playgrounds (`491020/491050/495000` + OSM): blue outer + orange inner safety pads
  6. Baseball / Softball Clay Infields (`490000/490020` + OSM): textured clay dirt + white foul lines
  7. Red Running Tracks (`493000` + OSM): red rubber surface + white lane stripes
  8. Real Golf Courses (`Silver Lake`, `LaTourette`, `South Shore`): crisp emerald greens/tees,
     warm bright sand bunkers (`171` bunkers), paved cart paths, fairway grass contrast vs forest roughs!
  9. Paved Park Walking Trails (OSM park footways/paths inside NYC Parks) + Woodland Forest Floor splat!
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy.spatial import Delaunay, cKDTree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, shape
from shapely.ops import unary_union
from shapely.prepared import prep

import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta

from atlas_foundation.coords import epsg32118_to_fivem, wgs84_to_epsg32118

PLANIMETRIC_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\planimetric_si")
A_PLUS_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\a_plus_intel")
ISLAND_POIS_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\island_pois")

PARKING_GEOJSON = PLANIMETRIC_DIR / "nyc_planimetric_parking_si.geojson"
OSM_MICRO_JSON = PLANIMETRIC_DIR / "osm_staten_island_microfeatures.json"
PARKS_OPEN_GEOJSON = A_PLUS_DIR / "nyc_planimetric_open_space_parks_si.geojson"
OSM_PARKS_GOLF_JSON = A_PLUS_DIR / "osm_si_parks_golf_bridges_woods.json"
NYC_PARKS_GEOJSON = ISLAND_POIS_DIR / "nyc_parks_si.geojson"

DAYLIGHT_DIFFUSE = (235, 8, 225, 255)
SAND_DIFFUSE = (248, 232, 198, 255)


def _ll_to_fm(lat: float, lon: float) -> tuple[float, float]:
    e, n = wgs84_to_epsg32118(lat, lon)[:2]
    fx, fy, _ = epsg32118_to_fivem(e, n, 0.0)
    return float(fx), float(fy)


def _geojson_geom_to_fm_polys(geom_dict: dict[str, Any]) -> list[Polygon]:
    g = shape(geom_dict)
    if g.is_empty:
        return []
    polys = list(g.geoms) if isinstance(g, MultiPolygon) else ([g] if isinstance(g, Polygon) else [])
    out: list[Polygon] = []
    for p in polys:
        ext = [_ll_to_fm(pt[1], pt[0]) for pt in p.exterior.coords]
        if len(ext) < 4:
            continue
        holes = []
        for ring in p.interiors:
            hc = [_ll_to_fm(pt[1], pt[0]) for pt in ring.coords]
            if len(hc) >= 4:
                holes.append(hc)
        fp = Polygon(ext, holes)
        if not fp.is_valid:
            fp = fp.buffer(0)
        if fp.is_empty:
            continue
        if isinstance(fp, Polygon) and fp.area >= 12.0:
            out.append(fp)
        elif isinstance(fp, MultiPolygon):
            for sp in fp.geoms:
                if sp.area >= 12.0:
                    out.append(sp)
    return out


def _mrr_axes(poly: Polygon) -> tuple[float, float, float, float, float, float, float]:
    """Return (cx, cy, L_long, W_short, ux_long, uy_long, yaw_rad) from minimum rotated rectangle."""
    mrr = poly.minimum_rotated_rectangle
    rc = list(mrr.exterior.coords)
    e1 = math.hypot(rc[1][0] - rc[0][0], rc[1][1] - rc[0][1])
    e2 = math.hypot(rc[2][0] - rc[1][0], rc[2][1] - rc[1][1])
    c = mrr.centroid
    if e1 >= e2:
        ang = math.atan2(rc[1][1] - rc[0][1], rc[1][0] - rc[0][0])
        return c.x, c.y, e1, e2, math.cos(ang), math.sin(ang), ang
    ang = math.atan2(rc[2][1] - rc[1][1], rc[2][0] - rc[1][0])
    return c.x, c.y, e2, e1, math.cos(ang), math.sin(ang), ang


def _line_quad(p0: tuple[float, float], p1: tuple[float, float], half_w: float) -> tuple[tuple[float, float], ...] | None:
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    if L < 0.25:
        return None
    nx, ny = -dy / L * half_w, dx / L * half_w
    return (
        (p0[0] - nx, p0[1] - ny),
        (p1[0] - nx, p1[1] - ny),
        (p1[0] + nx, p1[1] + ny),
        (p0[0] + nx, p0[1] + ny),
    )


def _rect_poly_local(cx: float, cy: float, ux: float, uy: float, s0: float, s1: float, t0: float, t1: float) -> Polygon:
    vx, vy = -uy, ux
    pts = [
        (cx + ux * s0 + vx * t0, cy + uy * s0 + vy * t0),
        (cx + ux * s1 + vx * t0, cy + uy * s1 + vy * t0),
        (cx + ux * s1 + vx * t1, cy + uy * s1 + vy * t1),
        (cx + ux * s0 + vx * t1, cy + uy * s0 + vy * t1),
    ]
    return Polygon(pts)


def _generate_basketball_court_details(poly: Polygon) -> tuple[list[Polygon], list[tuple[tuple[float, float], ...]]]:
    """Generate authentic NYC Parks basketball blue painted keys + crisp white lines (bounds, center circle, keys, 3-pt arcs!)."""
    cx, cy, L, W, ux, uy, _ = _mrr_axes(poly)
    vx, vy = -uy, ux
    blue_polys: list[Polygon] = []
    white_quads: list[tuple[tuple[float, float], ...]] = []
    if L < 10.0 or W < 7.0:
        return blue_polys, white_quads

    # Handle multi-court rectangular pads (e.g. two courts side-by-side in one polygon)
    n_sub = 1
    if W >= 25.0 and L >= 24.0:
        n_sub = max(1, min(3, int(round(W / 16.5))))
    sub_w = W / n_sub
    lw = 0.09  # Crisp 18cm painted court line width (readable at gameplay camera height!)

    for si in range(n_sub):
        t_center = -0.5 * W + (si + 0.5) * sub_w
        ccx = cx + vx * t_center
        ccy = cy + vy * t_center
        hl = min(13.8, max(5.5, L * 0.44))
        hw = min(7.4, max(3.6, sub_w * 0.43))

        def _pt(s: float, t: float) -> tuple[float, float]:
            return (ccx + ux * s + vx * t, ccy + uy * s + vy * t)

        # Outer court boundary lines
        corners = [_pt(-hl, -hw), _pt(hl, -hw), _pt(hl, hw), _pt(-hl, hw)]
        for k in range(4):
            q = _line_quad(corners[k], corners[(k + 1) % 4], lw)
            if q:
                white_quads.append(q)

        # Half-court division line + center jump circle (if full court L >= 19m)
        if L >= 19.0:
            q = _line_quad(_pt(0.0, -hw), _pt(0.0, hw), lw)
            if q:
                white_quads.append(q)
            n_seg = 16
            r_c = min(1.85, hw * 0.30)
            for k in range(n_seg):
                a0 = 2.0 * math.pi * k / n_seg
                a1 = 2.0 * math.pi * (k + 1) / n_seg
                q = _line_quad(_pt(r_c * math.cos(a0), r_c * math.sin(a0)), _pt(r_c * math.cos(a1), r_c * math.sin(a1)), lw * 0.85)
                if q:
                    white_quads.append(q)

        # Both painted blue free-throw keys + key outlines + free-throw circles + 3-point arcs!
        key_l = min(5.4, hl * 0.42)
        key_hw = min(1.95, hw * 0.30)
        sides = (-1.0, 1.0) if L >= 18.0 else (-1.0,)
        for sgn in sides:
            s_base = sgn * hl
            s_ft = sgn * (hl - key_l)
            s0, s1 = (s_base, s_ft) if s_base < s_ft else (s_ft, s_base)
            # Painted blue NYC Parks key!
            blue_polys.append(_rect_poly_local(ccx, ccy, ux, uy, s0, s1, -key_hw, key_hw))
            # White key border
            kc = [_pt(s_base, -key_hw), _pt(s_ft, -key_hw), _pt(s_ft, key_hw), _pt(s_base, key_hw)]
            for k in range(3):
                q = _line_quad(kc[k], kc[k + 1], lw * 0.85)
                if q:
                    white_quads.append(q)
            # Free-throw top semi-circle
            for k in range(10):
                a0 = -0.5 * math.pi + math.pi * k / 10
                a1 = -0.5 * math.pi + math.pi * (k + 1) / 10
                q = _line_quad(
                    _pt(s_ft - sgn * key_hw * math.cos(a0), key_hw * math.sin(a0)),
                    _pt(s_ft - sgn * key_hw * math.cos(a1), key_hw * math.sin(a1)),
                    lw * 0.80,
                )
                if q:
                    white_quads.append(q)
            # 3-Point Arc!
            r3 = min(6.2, hw * 0.86, hl * 0.72)
            hoop_s = sgn * (hl - 1.35)
            for k in range(14):
                a0 = -0.44 * math.pi + 0.88 * math.pi * k / 14
                a1 = -0.44 * math.pi + 0.88 * math.pi * (k + 1) / 14
                p0 = _pt(hoop_s - sgn * r3 * math.cos(a0), r3 * math.sin(a0))
                p1 = _pt(hoop_s - sgn * r3 * math.cos(a1), r3 * math.sin(a1))
                q = _line_quad(p0, p1, lw * 0.85)
                if q:
                    white_quads.append(q)

    return blue_polys, white_quads


def _generate_tennis_court_details(poly: Polygon) -> tuple[list[Polygon], list[tuple[tuple[float, float], ...]]]:
    """Generate green inner court + crisp white tennis doubles/singles/service box lines."""
    cx, cy, L, W, ux, uy, _ = _mrr_axes(poly)
    vx, vy = -uy, ux
    green_polys: list[Polygon] = []
    white_quads: list[tuple[tuple[float, float], ...]] = []
    if L < 16.0 or W < 9.0:
        return green_polys, white_quads

    hl = min(11.88, L * 0.40)
    hw_d = min(5.48, W * 0.40)
    hw_s = hw_d * 0.75
    s_srv = hl * 0.54
    lw = 0.08

    green_polys.append(_rect_poly_local(cx, cy, ux, uy, -hl, hl, -hw_d, hw_d))

    def _pt(s: float, t: float) -> tuple[float, float]:
        return (cx + ux * s + vx * t, cy + uy * s + vy * t)

    segs = [
        (_pt(-hl, -hw_d), _pt(hl, -hw_d)),
        (_pt(-hl, hw_d), _pt(hl, hw_d)),
        (_pt(-hl, -hw_d), _pt(-hl, hw_d)),
        (_pt(hl, -hw_d), _pt(hl, hw_d)),
        (_pt(-hl, -hw_s), _pt(hl, -hw_s)),
        (_pt(-hl, hw_s), _pt(hl, hw_s)),
        (_pt(-s_srv, -hw_s), _pt(-s_srv, hw_s)),
        (_pt(s_srv, -hw_s), _pt(s_srv, hw_s)),
        (_pt(-s_srv, 0.0), _pt(s_srv, 0.0)),
        (_pt(0.0, -hw_d), _pt(0.0, hw_d)),
    ]
    for p0, p1 in segs:
        q = _line_quad(p0, p1, lw)
        if q:
            white_quads.append(q)
    return green_polys, white_quads


def _generate_parking_stall_lines(poly: Polygon) -> list[tuple[tuple[float, float], ...]]:
    """Generate crisp painted white NYC parking lot stall dividers along the lot's long sides."""
    if poly.area < 240.0:
        return []
    cx, cy, L, W, ux, uy, _ = _mrr_axes(poly)
    if L < 16.0 or W < 11.0:
        return []
    vx, vy = -uy, ux
    inset_poly = poly.buffer(-1.1)
    if inset_poly.is_empty:
        return []
    ip = prep(inset_poly)
    quads: list[tuple[tuple[float, float], ...]] = []
    stall_w = 2.75
    stall_d = 5.0
    lw = 0.075
    n_stalls = min(48, int((L - 4.0) // stall_w))
    if n_stalls < 3:
        return []

    def _pt(s: float, t: float) -> tuple[float, float]:
        return (cx + ux * s + vx * t, cy + uy * s + vy * t)

    # Emit outer perimeter rows along -W/2 and +W/2 (and middle double-row if lot is wide >= 26m!)
    rows: list[tuple[float, float]] = [(-0.5 * W + 1.2, -0.5 * W + 1.2 + stall_d)]
    if W >= 17.0:
        rows.append((0.5 * W - 1.2 - stall_d, 0.5 * W - 1.2))
    if W >= 30.0:
        rows.append((-stall_d, stall_d))

    s_start = -0.5 * (n_stalls * stall_w)
    for t0, t1 in rows:
        for i in range(n_stalls + 1):
            s = s_start + i * stall_w
            p0 = _pt(s, t0)
            p1 = _pt(s, t1)
            pm = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))
            if ip.contains(Point(p0)) and ip.contains(Point(p1)) and ip.contains(Point(pm)):
                q = _line_quad(p0, p1, lw)
                if q:
                    quads.append(q)
    return quads


class GroundSurfacesIndex:
    """Loaded once per build: spatial-indexed NYC Planimetric + OSM ground surface layers across all of Staten Island."""

    def __init__(self) -> None:
        self.layers: dict[str, list[Polygon]] = defaultdict(list)
        self.white_lines: list[tuple[tuple[float, float], ...]] = []
        self.woodlands: list[Polygon] = []
        self.golf_fairways: list[Polygon] = []
        self.grid_polys: dict[tuple[str, int, int], list[int]] = defaultdict(list)
        self.grid_wlines: dict[tuple[int, int], list[int]] = defaultdict(list)
        self.grid_wood: dict[tuple[int, int], list[int]] = defaultdict(list)
        self.grid_fairway: dict[tuple[int, int], list[int]] = defaultdict(list)
        self._load_all()

    def _add_poly(self, layer: str, poly: Polygon) -> None:
        if poly.is_empty or poly.area < 8.0:
            return
        idx = len(self.layers[layer])
        self.layers[layer].append(poly)
        x0, y0, x1, y1 = poly.bounds
        for gx in range(int(math.floor(x0 / 250.0)), int(math.floor(x1 / 250.0)) + 1):
            for gy in range(int(math.floor(y0 / 250.0)), int(math.floor(y1 / 250.0)) + 1):
                self.grid_polys[(layer, gx, gy)].append(idx)

    def _add_wline(self, quad: tuple[tuple[float, float], ...]) -> None:
        idx = len(self.white_lines)
        self.white_lines.append(quad)
        xs = [p[0] for p in quad]
        ys = [p[1] for p in quad]
        for gx in range(int(math.floor(min(xs) / 250.0)), int(math.floor(max(xs) / 250.0)) + 1):
            for gy in range(int(math.floor(min(ys) / 250.0)), int(math.floor(max(ys) / 250.0)) + 1):
                self.grid_wlines[(gx, gy)].append(idx)

    def _load_all(self) -> None:
        # 1. Official NYC Parks boundaries (to gate park walking trails so we don't pave residential driveways!)
        park_polys: list[Polygon] = []
        if NYC_PARKS_GEOJSON.is_file():
            gj = json.loads(NYC_PARKS_GEOJSON.read_text(encoding="utf-8"))
            for feat in gj.get("features", []):
                park_polys.extend(_geojson_geom_to_fm_polys(feat["geometry"]))
        park_union = prep(unary_union(park_polys)) if park_polys else None

        # 2. Official NYC Planimetric Parking Lots (3,060 paved commercial/condo/park parking lots!)
        if PARKING_GEOJSON.is_file():
            gj = json.loads(PARKING_GEOJSON.read_text(encoding="utf-8"))
            for feat in gj.get("features", []):
                for poly in _geojson_geom_to_fm_polys(feat["geometry"]):
                    self._add_poly("asphalt_worn", poly)
                    for q in _generate_parking_stall_lines(poly):
                        self._add_wline(q)

        # 3. Official NYC Parks Sub-Foot Sports Courts, Playgrounds, Baseball Infields, Tracks
        bball_seen: list[Polygon] = []
        tennis_seen: list[Polygon] = []
        pg_seen: list[Polygon] = []
        baseball_seen: list[Polygon] = []
        if PARKS_OPEN_GEOJSON.is_file():
            gj = json.loads(PARKS_OPEN_GEOJSON.read_text(encoding="utf-8"))
            for feat in gj.get("features", []):
                sc = str(feat.get("properties", {}).get("sub_code") or "")
                if sc in ("498000", "498500", "494000", "497000", "492000", "491070", "491000"):
                    continue
                for poly in _geojson_geom_to_fm_polys(feat["geometry"]):
                    if sc == "491010":  # Basketball court!
                        bball_seen.append(poly)
                        self._add_poly("court_green", poly)
                        blues, wqs = _generate_basketball_court_details(poly)
                        for bp in blues:
                            self._add_poly("court_blue", bp)
                        for wq in wqs:
                            self._add_wline(wq)
                    elif sc == "491060":  # Tennis court!
                        tennis_seen.append(poly)
                        self._add_poly("track_red", poly)
                        greens, wqs = _generate_tennis_court_details(poly)
                        for gp in greens:
                            self._add_poly("court_green", gp)
                        for wq in wqs:
                            self._add_wline(wq)
                    elif sc == "491030":  # Handball court!
                        self._add_poly("asphalt_worn", poly)
                        cx, cy, L, W, ux, uy, _ = _mrr_axes(poly)
                        vx, vy = -uy, ux
                        hl, hw = L * 0.44, W * 0.44
                        cs = [
                            (cx - ux * hl - vx * hw, cy - uy * hl - vy * hw),
                            (cx + ux * hl - vx * hw, cy + uy * hl - vy * hw),
                            (cx + ux * hl + vx * hw, cy + uy * hl + vy * hw),
                            (cx - ux * hl + vx * hw, cy - uy * hl + vy * hw),
                        ]
                        for k in range(4):
                            q = _line_quad(cs[k], cs[(k + 1) % 4], 0.08)
                            if q:
                                self._add_wline(q)
                    elif sc in ("491020", "491050", "495000"):  # Playground rubber pad!
                        pg_seen.append(poly)
                        self._add_poly("rubber_blue", poly)
                        inner = poly.buffer(-2.2)
                        if not inner.is_empty:
                            for ip in (list(inner.geoms) if isinstance(inner, MultiPolygon) else [inner]):
                                if isinstance(ip, Polygon) and ip.area >= 16.0:
                                    self._add_poly("playground_orange", ip)
                    elif sc in ("490000", "490020"):  # Baseball / Softball infield clay!
                        baseball_seen.append(poly)
                        self._add_poly("dirt_clay", poly)
                    elif sc == "493000":  # Running track!
                        self._add_poly("track_red", poly)
                    elif sc == "491040":  # Hockey rink!
                        self._add_poly("court_blue", poly)

        # 4. Supplement with OSM basketball/tennis/playgrounds/baseball (catching schoolyards & private courts!)
        if OSM_MICRO_JSON.is_file():
            osm = json.loads(OSM_MICRO_JSON.read_text(encoding="utf-8"))
            els = osm.get("elements", [])
            nodes = {e["id"]: (e["lat"], e["lon"]) for e in els if e.get("type") == "node"}
            bball_u = prep(unary_union(bball_seen)) if bball_seen else None
            tennis_u = prep(unary_union(tennis_seen)) if tennis_seen else None
            pg_u = prep(unary_union(pg_seen)) if pg_seen else None
            base_u = prep(unary_union(baseball_seen)) if baseball_seen else None
            for e in els:
                if e.get("type") != "way":
                    continue
                t = e.get("tags", {})
                sp = t.get("sport")
                lei = t.get("leisure")
                if sp not in ("basketball", "tennis", "baseball") and lei not in ("playground", "track"):
                    continue
                pts = [_ll_to_fm(*nodes[n]) for n in e.get("nodes", []) if n in nodes]
                if len(pts) < 4:
                    continue
                poly = Polygon(pts)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if not isinstance(poly, Polygon) or poly.area < 25.0:
                    continue
                c = poly.centroid
                if sp == "basketball":
                    if bball_u and bball_u.contains(c):
                        continue
                    self._add_poly("court_green", poly)
                    blues, wqs = _generate_basketball_court_details(poly)
                    for bp in blues:
                        self._add_poly("court_blue", bp)
                    for wq in wqs:
                        self._add_wline(wq)
                elif sp == "tennis":
                    if tennis_u and tennis_u.contains(c):
                        continue
                    self._add_poly("track_red", poly)
                    greens, wqs = _generate_tennis_court_details(poly)
                    for gp in greens:
                        self._add_poly("court_green", gp)
                    for wq in wqs:
                        self._add_wline(wq)
                elif lei == "playground":
                    if pg_u and pg_u.contains(c):
                        continue
                    self._add_poly("rubber_blue", poly)
                    inner = poly.buffer(-1.8)
                    if isinstance(inner, Polygon) and inner.area >= 12.0:
                        self._add_poly("playground_orange", inner)
                elif sp == "baseball" and poly.area <= 4200.0:
                    if base_u and base_u.contains(c):
                        continue
                    # Paint compact diamond infield (~24m diameter) instead of whole outfield grass!
                    c_diam = poly.centroid.buffer(13.5, resolution=4)
                    self._add_poly("dirt_clay", c_diam)
                elif lei == "track":
                    self._add_poly("track_red", poly)

        # 5. Real Golf Courses (Fairways, Putting Greens, Tees, 171 White Sand Bunkers, Cart Paths),
        #    Park Walking Trails, and Woodland Forest Floors (`osm_si_parks_golf_bridges_woods.json`)!
        if OSM_PARKS_GOLF_JSON.is_file():
            osm2 = json.loads(OSM_PARKS_GOLF_JSON.read_text(encoding="utf-8"))
            els2 = osm2.get("elements", [])
            nodes2 = {e["id"]: (e["lat"], e["lon"]) for e in els2 if e.get("type") == "node"}
            for e in els2:
                if e.get("type") != "way":
                    continue
                t = e.get("tags", {})
                golf = t.get("golf")
                nat = t.get("natural")
                hw = t.get("highway")
                nds = e.get("nodes", [])
                pts = [_ll_to_fm(*nodes2[n]) for n in nds if n in nodes2]
                if len(pts) < 2:
                    continue

                if golf in ("green", "tee") and len(pts) >= 4:
                    p = Polygon(pts)
                    if not p.is_valid:
                        p = p.buffer(0)
                    if isinstance(p, Polygon) and p.area >= 12.0:
                        self._add_poly("court_green", p)
                elif golf == "bunker" and len(pts) >= 4:
                    p = Polygon(pts)
                    if not p.is_valid:
                        p = p.buffer(0)
                    if isinstance(p, Polygon) and p.area >= 10.0:
                        self._add_poly("golf_bunker", p)
                elif golf == "fairway" and len(pts) >= 4:
                    p = Polygon(pts)
                    if not p.is_valid:
                        p = p.buffer(0)
                    if isinstance(p, Polygon) and p.area >= 60.0:
                        idx = len(self.golf_fairways)
                        self.golf_fairways.append(p)
                        x0, y0, x1, y1 = p.bounds
                        for gx in range(int(math.floor(x0 / 250.0)), int(math.floor(x1 / 250.0)) + 1):
                            for gy in range(int(math.floor(y0 / 250.0)), int(math.floor(y1 / 250.0)) + 1):
                                self.grid_fairway[(gx, gy)].append(idx)
                elif golf == "hole" and len(pts) >= 2:
                    ln = LineString(pts)
                    if ln.length >= 40.0:
                        p = ln.buffer(11.5, cap_style=1, resolution=4)
                        if isinstance(p, Polygon) and p.area >= 120.0:
                            idx = len(self.golf_fairways)
                            self.golf_fairways.append(p)
                            x0, y0, x1, y1 = p.bounds
                            for gx in range(int(math.floor(x0 / 250.0)), int(math.floor(x1 / 250.0)) + 1):
                                for gy in range(int(math.floor(y0 / 250.0)), int(math.floor(y1 / 250.0)) + 1):
                                    self.grid_fairway[(gx, gy)].append(idx)
                elif golf in ("cartpath", "path") and len(pts) >= 2:
                    ln = LineString(pts)
                    if ln.length >= 6.0:
                        p = ln.buffer(1.25, cap_style=2, resolution=2)
                        if isinstance(p, Polygon):
                            self._add_poly("asphalt_worn", p)
                elif nat == "wood" and len(pts) >= 4:
                    p = Polygon(pts)
                    if not p.is_valid:
                        p = p.buffer(0)
                    if isinstance(p, Polygon) and p.area >= 120.0:
                        idx = len(self.woodlands)
                        self.woodlands.append(p)
                        x0, y0, x1, y1 = p.bounds
                        for gx in range(int(math.floor(x0 / 250.0)), int(math.floor(x1 / 250.0)) + 1):
                            for gy in range(int(math.floor(y0 / 250.0)), int(math.floor(y1 / 250.0)) + 1):
                                self.grid_wood[(gx, gy)].append(idx)
                elif hw in ("footway", "path", "cycleway") and len(pts) >= 2 and park_union is not None:
                    # Pave real walking trails INSIDE NYC Parks (e.g. Clove Lakes lakeside loop & Silver Lake paths!)
                    mid = pts[len(pts) // 2]
                    if park_union.contains(Point(mid)):
                        ln = LineString(pts)
                        if ln.length >= 8.0:
                            p = ln.buffer(1.30, cap_style=2, resolution=2)
                            if isinstance(p, Polygon):
                                self._add_poly("asphalt_worn", p)

        counts = {k: len(v) for k, v in self.layers.items()}
        print(
            f"[9-SurfaceGround] Loaded layers={counts}, white_court_and_stall_lines={len(self.white_lines)}, "
            f"woodlands={len(self.woodlands)}, golf_fairways={len(self.golf_fairways)}",
            flush=True,
        )


def _triangulate_poly_hillside(
    poly: Polygon,
    clip_box: Polygon,
    terr_tree: cKDTree,
    terr_z: np.ndarray,
    asp_tree: cKDTree | None,
    z_lift: float,
    ex: float,
    ey: float,
    ez: float,
    skip_near_asphalt: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Triangulate any arbitrary concave/convex polygon with hillside-hugging Steiner grid draped cleanly onto terrain."""
    try:
        sub = poly.intersection(clip_box)
    except Exception:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    if sub.is_empty:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    parts = list(sub.geoms) if isinstance(sub, MultiPolygon) else ([sub] if isinstance(sub, Polygon) else [])

    all_v: list[np.ndarray] = []
    all_f: list[np.ndarray] = []
    v_off = 0

    for p in parts:
        if p.area < 2.5:
            continue
        # Densify exterior & interior boundaries every ~4.5m so sloped ground hugs terrain smoothly!
        seg_p = p.segmentize(4.5)
        pts_list: list[tuple[float, float]] = list(seg_p.exterior.coords)[:-1]
        for ring in seg_p.interiors:
            pts_list.extend(list(ring.coords)[:-1])

        # Add clean ~5.5m interior Steiner grid points for large parking lots / fields / courts!
        x0, y0, x1, y1 = p.bounds
        pp = prep(p)
        if (x1 - x0) > 6.5 and (y1 - y0) > 6.5:
            step = 5.5 if p.area < 1800.0 else 8.0
            xs = np.arange(x0 + step * 0.5, x1, step)
            ys = np.arange(y0 + step * 0.5, y1, step)
            for gx in xs:
                for gy in ys:
                    if pp.contains(Point(float(gx), float(gy))):
                        pts_list.append((float(gx), float(gy)))

        if len(pts_list) < 3:
            continue
        pts_xy = np.unique(np.round(np.asarray(pts_list, dtype=np.float64), 3), axis=0)
        if len(pts_xy) < 3:
            continue
        try:
            tri = Delaunay(pts_xy)
        except Exception:
            continue
        simps = tri.simplices
        if len(simps) == 0:
            continue
        # Keep strictly interior triangles (centroid inside polygon!)
        cents = pts_xy[simps].mean(axis=1)
        keep = [pp.contains(Point(float(c[0]), float(c[1]))) for c in cents]
        simps = simps[keep]
        if len(simps) == 0:
            continue

        # Never bleed parking/court/trail surfaces on top of existing paved road asphalt!
        if skip_near_asphalt and asp_tree is not None:
            cents_k = pts_xy[simps].mean(axis=1)
            da, _ = asp_tree.query(cents_k)
            simps = simps[da > 0.65]
            if len(simps) == 0:
                continue

        # Compact vertices & drape Z strictly onto terrain_g (3-NN IDW) + z_lift!
        uniq_v, inv = np.unique(simps.reshape(-1), return_inverse=True)
        v_xy = pts_xy[uniq_v]
        k = min(3, len(terr_z))
        dt, it = terr_tree.query(v_xy, k=k)
        if k == 1:
            dt, it = dt[:, None], it[:, None]
        wt = 1.0 / np.maximum(dt, 0.08)
        vz = (wt * terr_z[it]).sum(axis=1) / wt.sum(axis=1) + z_lift

        # Local coordinates relative to quadrant entity origin (ex, ey, ez)
        v_loc = np.column_stack([v_xy[:, 0] - ex, v_xy[:, 1] - ey, vz - ez]).astype(np.float32)
        f_loc = inv.reshape(-1, 3).astype(np.int32)
        # Ensure +Z upward CCW winding!
        e1 = v_loc[f_loc[:, 1]] - v_loc[f_loc[:, 0]]
        e2 = v_loc[f_loc[:, 2]] - v_loc[f_loc[:, 0]]
        cz = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        flip = cz < 0
        if np.any(flip):
            f_loc[flip, 1], f_loc[flip, 2] = f_loc[flip, 2].copy(), f_loc[flip, 1].copy()

        all_v.append(v_loc)
        all_f.append(f_loc + v_off)
        v_off += len(v_loc)

    if not all_v:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    return np.concatenate(all_v, axis=0), np.concatenate(all_f, axis=0)


def _append_surface_geometry(
    dr: Any,
    model: Any,
    base_shader: Any,
    base_geom: Any,
    tex_map: dict[str, str],
    verts_loc: np.ndarray,
    faces: np.ndarray,
    uv_scale: float = 0.16,
    diffuse_rgba: tuple[int, int, int, int] = DAYLIGHT_DIFFUSE,
) -> Any | None:
    """Clone an existing validated shader (`default.sps` or `normal_spec.sps`) with textures from `si_v3_gnd_*.ytd`
    and append a clean triangle geometry to the quadrant ground drawable."""
    if len(verts_loc) < 3 or len(faces) == 0:
        return None
    # Guard uint16 index buffer limit safely (< 60,000 verts)
    if len(verts_loc) > 60000:
        return None

    sh = gta.Shader()
    sh.basis_shader = base_shader.basis_shader
    sh.basis_material = base_shader.basis_material
    sh.draw_bucket = base_shader.draw_bucket
    sh.draw_bucket_mask = base_shader.draw_bucket_mask
    for p in base_shader.parameters:
        np_p = gta.ShaderParameter()
        np_p.name = p.name
        if isinstance(p.data, gta.TextureReference):
            old_nm = str(p.data.name)
            tr = gta.TextureReference()
            tr.name = tex_map.get(old_nm, old_nm)
            np_p.data = tr
        else:
            np_p.data = p.data
        sh.parameters.append(np_p)
    dr.shader_group.shaders.append(sh)

    g = gta.Geometry()
    g.shader = sh
    g.primitive_type = base_geom.primitive_type
    vb = gta.VertexBuffer()
    vb.fvf = base_geom.vb.fvf
    vb.resize(len(verts_loc))
    buf = np.zeros(len(verts_loc), dtype=vb.buffer.dtype)
    buf["POSITION"] = verts_loc
    buf["NORMAL"] = (0.0, 0.0, 1.0)
    if "DIFFUSE" in buf.dtype.names:
        buf["DIFFUSE"] = diffuse_rgba
    if "TEXTURE0" in buf.dtype.names:
        buf["TEXTURE0"] = np.column_stack([verts_loc[:, 0] * uv_scale, verts_loc[:, 1] * uv_scale]).astype(np.float32)
    if "TANGENT0" in buf.dtype.names:
        buf["TANGENT0"] = (1.0, 0.0, 0.0, 1.0)
    vb.buffer[:] = buf
    g.vb = vb

    ib = gta.IndexBuffer()
    ib.indices = faces.reshape(-1).astype(np.uint16)
    g.ib = ib
    model.geometries.append(g)
    return g


def apply_9_surfaces_to_quadrant(
    surf_idx: GroundSurfacesIndex,
    dr: Any,
    model: Any,
    terrain_g: Any,
    asphalt_g: Any | None,
    white_g: Any | None,
    ex: float,
    ey: float,
    ez: float,
) -> tuple[list[tuple[Any, int]], list[tuple[tuple[float, float], ...]], dict[str, int]]:
    """Bake all 9 photogrammetric NYC ground surfaces onto one quadrant drawable + paint woodland forest floor splats!

    Returns:
      - extra_col_geoms: list of `(Geometry, ph_material_id)` to bake into `clean_ground_ybn_meshes/*.npz`
      - extra_white_quads: court lines & parking stall stripes to merge into the quadrant's white markings!
      - stats: triangle counts per layer
    """
    stats: dict[str, int] = defaultdict(int)
    extra_col_geoms: list[tuple[Any, int]] = []
    extra_white_quads: list[tuple[tuple[float, float], ...]] = []

    if terrain_g is None or len(terrain_g.vb.buffer) < 3:
        return extra_col_geoms, extra_white_quads, dict(stats)

    t_buf = terrain_g.vb.buffer
    tpos = t_buf["POSITION"].astype(np.float64)
    twx = tpos[:, 0] + ex
    twy = tpos[:, 1] + ey
    twz = tpos[:, 2] + ez
    qb = (float(twx.min()) - 2.0, float(twy.min()) - 2.0, float(twx.max()) + 2.0, float(twy.max()) + 2.0)
    clip_box = box(*qb)
    terr_tree = cKDTree(np.column_stack([twx, twy]))

    asp_tree: cKDTree | None = None
    if asphalt_g is not None and len(asphalt_g.vb.buffer) >= 3:
        apos = asphalt_g.vb.buffer["POSITION"].astype(np.float64)
        asp_tree = cKDTree(np.column_stack([apos[:, 0] + ex, apos[:, 1] + ey]))

    gx0, gx1 = int(math.floor(qb[0] / 250.0)), int(math.floor(qb[2] / 250.0))
    gy0, gy1 = int(math.floor(qb[1] / 250.0)), int(math.floor(qb[3] / 250.0))

    # 1. Paint woodland forest-floor splat (`SPECULAR` green channel -> `si_forest_diff`!) on `terrain_g`
    #    while keeping golf fairways crisp sunlit `si_grass_diff`!
    wood_ids: set[int] = set()
    fairway_ids: set[int] = set()
    for gx in range(gx0, gx1 + 1):
        for gy in range(gy0, gy1 + 1):
            wood_ids.update(surf_idx.grid_wood.get((gx, gy), ()))
            fairway_ids.update(surf_idx.grid_fairway.get((gx, gy), ()))

    if (wood_ids or fairway_ids) and "SPECULAR" in t_buf.dtype.names:
        t_copy = t_buf.copy()
        spec = t_copy["SPECULAR"]
        diff = t_copy["DIFFUSE"]
        if wood_ids:
            w_polys = [surf_idx.woodlands[i] for i in wood_ids if surf_idx.woodlands[i].intersects(clip_box)]
            if w_polys:
                wu = prep(unary_union(w_polys))
                for vi in range(len(twx)):
                    if wu.contains(Point(float(twx[vi]), float(twy[vi]))):
                        spec[vi, 1] = 215  # Rich dark woodland floor (`si_forest_diff`)!
                        stats["wood_verts"] += 1
        if fairway_ids:
            f_polys = [surf_idx.golf_fairways[i] for i in fairway_ids if surf_idx.golf_fairways[i].intersects(clip_box)]
            if f_polys:
                fu = prep(unary_union(f_polys))
                for vi in range(len(twx)):
                    if fu.contains(Point(float(twx[vi]), float(twy[vi]))):
                        spec[vi, 0] = 0
                        spec[vi, 1] = 0
                        spec[vi, 2] = 0
                        # Bright sunlit manicured golf fairway contrast!
                        diff[vi, 0] = min(255, int(diff[vi, 0]) + 18)
                        diff[vi, 2] = min(255, int(diff[vi, 2]) + 16)
                        stats["fairway_verts"] += 1

        # Depress terrain vertices cleanly -0.14m strictly inside paved parking lots & sports courts
        # so 4m terrain triangles NEVER poke green grass bumps through hillside parking lots or courts!
        dep_polys = []
        for lk_dep in ("asphalt_worn", "court_green", "rubber_blue", "track_red"):
            p_ids: set[int] = set()
            for gx in range(gx0, gx1 + 1):
                for gy in range(gy0, gy1 + 1):
                    p_ids.update(surf_idx.grid_polys.get((lk_dep, gx, gy), ()))
            for pid in p_ids:
                poly = surf_idx.layers[lk_dep][pid]
                if poly.intersects(clip_box):
                    dep_polys.append(poly)
        if dep_polys:
            dep_u = prep(unary_union(dep_polys))
            for vi in range(len(twx)):
                if dep_u.contains(Point(float(twx[vi]), float(twy[vi]))):
                    t_copy["POSITION"][vi, 2] -= np.float32(0.14)
        terrain_g.vb.buffer[:] = t_copy

    # Locate template shaders in this quadrant drawable (`normal_spec` from asphalt_g, `default` from white_g!)
    norm_geom = asphalt_g
    flat_geom = white_g
    if flat_geom is None:
        # Fallback to any default.sps geometry (yellow/white)
        for gg in model.geometries:
            if "TANGENT0" not in gg.vb.buffer.dtype.names:
                flat_geom = gg
                break

    # Surface definitions: (layer_key, use_normal_spec, tex_map, z_lift, uv_scale, diffuse, ph_mat_or_none)
    # Heights cleanly layered so zero z-fighting:
    #   +0.048m worn asphalt (parking lots, trails, cart paths, handball)
    #   +0.054m dirt clay (baseball) / rubber blue (playgrounds) / track red (tennis surround, tracks)
    #   +0.062m court green (basketball decks, inner tennis courts, golf greens/tees) / golf bunkers
    #   +0.070m court blue (basketball painted keys, hockey) / playground orange inner pad
    #   +0.082m white court lines & parking stalls (handled via white_g!)
    surface_specs = [
        (
            "asphalt_worn",
            True,
            {"si_asphalt_diff": "si_asphalt_worn_diff", "si_asphalt_nrm": "si_asphalt_worn_nrm", "si_asphalt_spec": "si_asphalt_worn_spec"},
            0.095,
            0.14,
            DAYLIGHT_DIFFUSE,
            4,  # PH_TARMAC
        ),
        (
            "dirt_clay",
            True,
            {"si_asphalt_diff": "si_dirt_diff", "si_asphalt_nrm": "si_dirt_nrm", "si_asphalt_spec": "si_dirt_spec"},
            0.098,
            0.14,
            DAYLIGHT_DIFFUSE,
            None,
        ),
        (
            "golf_bunker",
            True,
            {"si_asphalt_diff": "si_dirt_diff", "si_asphalt_nrm": "si_dirt_nrm", "si_asphalt_spec": "si_dirt_spec"},
            0.102,
            0.22,
            SAND_DIFFUSE,
            None,
        ),
        ("rubber_blue", False, {"si_col_marking_white": "si_col_rubber_blue", "si_col_marking_yellow": "si_col_rubber_blue"}, 0.100, 0.25, DAYLIGHT_DIFFUSE, 174),
        ("track_red", False, {"si_col_marking_white": "si_col_track_red", "si_col_marking_yellow": "si_col_track_red"}, 0.104, 0.25, DAYLIGHT_DIFFUSE, 174),
        ("court_green", False, {"si_col_marking_white": "si_col_court_green", "si_col_marking_yellow": "si_col_court_green"}, 0.112, 0.25, DAYLIGHT_DIFFUSE, 174),
        ("court_blue", False, {"si_col_marking_white": "si_col_court_blue", "si_col_marking_yellow": "si_col_court_blue"}, 0.120, 0.25, DAYLIGHT_DIFFUSE, None),
        ("playground_orange", False, {"si_col_marking_white": "si_col_playground_orange", "si_col_marking_yellow": "si_col_playground_orange"}, 0.118, 0.25, DAYLIGHT_DIFFUSE, None),
    ]

    for lkey, use_nrm, tmap, z_lift, uvs, rgba, ph_mid in surface_specs:
        cand_ids: set[int] = set()
        for gx in range(gx0, gx1 + 1):
            for gy in range(gy0, gy1 + 1):
                cand_ids.update(surf_idx.grid_polys.get((lkey, gx, gy), ()))
        if not cand_ids:
            continue

        base_g = norm_geom if (use_nrm and norm_geom is not None) else flat_geom
        if base_g is None:
            continue
        # If falling back to flat_geom for asphalt_worn/dirt_clay, make sure flat diffuse texture maps cleanly!
        if base_g is flat_geom and use_nrm:
            target_d = tmap.get("si_asphalt_diff", "si_asphalt_worn_diff")
            tmap = {"si_col_marking_white": target_d, "si_col_marking_yellow": target_d}

        vs_l: list[np.ndarray] = []
        fs_l: list[np.ndarray] = []
        v_off = 0
        for pid in sorted(cand_ids):
            poly = surf_idx.layers[lkey][pid]
            if not poly.intersects(clip_box):
                continue
            vv, ff = _triangulate_poly_hillside(
                poly,
                clip_box,
                terr_tree,
                twz,
                asp_tree,
                z_lift,
                ex,
                ey,
                ez,
                skip_near_asphalt=True,
            )
            if len(ff) == 0:
                continue
            vs_l.append(vv)
            fs_l.append(ff + v_off)
            v_off += len(vv)

        if not vs_l:
            continue
        all_v = np.concatenate(vs_l, axis=0)
        all_f = np.concatenate(fs_l, axis=0)
        new_g = _append_surface_geometry(dr, model, base_g.shader, base_g, tmap, all_v, all_f, uv_scale=uvs, diffuse_rgba=rgba)
        if new_g is not None:
            stats[f"tris_{lkey}"] += len(all_f)
            if ph_mid is not None:
                extra_col_geoms.append((new_g, ph_mid))

    # 2. Gather painted white court lines & parking stall dividers inside this quadrant!
    wl_ids: set[int] = set()
    for gx in range(gx0, gx1 + 1):
        for gy in range(gy0, gy1 + 1):
            wl_ids.update(surf_idx.grid_wlines.get((gx, gy), ()))
    for wid in sorted(wl_ids):
        q = surf_idx.white_lines[wid]
        cx_q = 0.25 * (q[0][0] + q[1][0] + q[2][0] + q[3][0])
        cy_q = 0.25 * (q[0][1] + q[1][1] + q[2][1] + q[3][1])
        if qb[0] <= cx_q <= qb[2] and qb[1] <= cy_q <= qb[3]:
            extra_white_quads.append(q)
    stats["extra_white_quads"] = len(extra_white_quads)

    return extra_col_geoms, extra_white_quads, dict(stats)
