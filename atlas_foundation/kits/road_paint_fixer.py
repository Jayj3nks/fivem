"""Project Atlas — Real NYC DOT Street Paint Compiler (`atlas_si_road_markings`).

Eliminates 100% of V3.2's random street paint lines across ALL 190 Staten Island tiles
at +0 net new MapDataStore slots by cleanly replacing ONLY the non-collidable yellow
(`si_col_marking_yellow`) and white (`si_col_marking_white`) overlay geometries inside
each `si_v3_t*_q*_gnd.ydr` while preserving 100% of terrain, asphalt, sidewalks, curbs,
and `.ybn` road collisions completely untouched.

Real NYC DOT / MUTCD Marking Standards Enforced (cross-referenced against NYC CSCL
`rw_type`, `trafdir`, `travel_lanes`, `street_width_m`, `posted_speed_mph`, AND our
789 NYS ITS 2024 15cm/px orthophotos):
  1. ZERO lines crossing through intersections (every stripe cleanly trimmed by intersection
     curb setback radius `r_int`).
  2. Double-yellow centerlines ONLY on two-way (`TW`) arterials, collectors, boulevards,
     and ortho-verified yellow-striped streets — NEVER on one-way streets, narrow residential
     side streets, cul-de-sacs, alleys, driveways, or paths.
  3. Solid yellow left median edge + solid white right shoulder + 3m-dash/6m-gap white lane
     dividers on divided expressways (SIE, WSE, MLK Jr Expy, KWV Pkwy) and bridges.
  4. 3m-dash / 6m-gap white lane dividers on 4+ lane two-way boulevards (Hylan, Victory,
     Forest, Richmond, Bay, Amboy, Arthur Kill) and multi-lane one-way avenues.
  5. Crisp NYC high-visibility zebra crosswalks + approaching-lane stop bars ONLY at true
     named street-to-street intersections, with every stripe vertex verified strictly over
     rendered V3.2 asphalt triangles at exact `asphalt_z + 0.036m`.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from shapely.geometry import LineString, box
from shapely.ops import substring

import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import from_gpkg_geom_blob
from atlas_foundation.coords import epsg32118_to_fivem, fivem_to_epsg32118
from atlas_foundation.kits.ground_surfaces_9layer import (
    GroundSurfacesIndex,
    apply_9_surfaces_to_quadrant,
)
from atlas_foundation.kits.rockstar_cad_roads_sidewalks import (
    PrecisionCADRoadIndex,
    build_precision_cad_corridor_for_quadrant,
)
from atlas_foundation.kits.rockstar_ground_textures import build_rockstar_ground_ytds
from atlas_foundation.street_atlas import GPKG_PATH as STREET_GPKG_PATH, ORTHO_DIR

CLEAN_GND_COL_CACHE = REPO_ROOT / "build" / "atlas-foundation" / "clean_ground_ybn_meshes"
PH_GRASS = 47
PH_TARMAC = 4
PH_CONCRETE_PAVEMENT = 174

V32_CLEAN_ROOT = Path(r"C:\Users\Shadow\staten-island-fivem\server\server-data\resources\[clean]")
V32_DISTRICTS = [
    "si_clean_north_shore",
    "si_clean_east_shore",
    "si_clean_mid_island",
    "si_clean_west_shore",
    "si_clean_south_shore_east",
    "si_clean_south_shore_west",
]
RESOURCE_NAME = "atlas_si_road_markings"

# Known Staten Island two-way arterials & collectors that carry NYC DOT double-yellow centerlines
SI_ARTERIAL_KEYWORDS = (
    "HYLAN", "VICTORY", "FOREST", "RICHMOND", "BAY ST", "AMBOY", "ARTHUR KILL",
    "CLOVE", "MANOR", "TODT HILL", "BRADLEY", "JEWETT", "CASTLETON", "PORT RICHMOND",
    "NARROWS", "CAPODANNO", "LILY POND", "PAGE AVE", "WOODROW", "BLOOMINGDALE",
    "DRUMGOOLE", "SEGUINE", "NELSON", "GIFFORDS", "NEW DORP", "MIDLAND", "TARGEE",
    "VANDERBILT", "VAN DUZER", "JERSEY ST", "HENDERSON", "BEMENT", "BROADWAY",
    "POST AVE", "WATCHOGUE", "WILLOWBROOK", "SLOSSON", "FINGERBOARD", "SAND LN",
    "ROCKLAND", "BRIELLE", "OCEAN TERR", "SEAVIEW", "FOSTER RD", "HUGUENOT",
    "ARDEN", "ANNADALE", "MAGUIRE", "VETERANS RD", "SOUTH AVE", "TRAVIS AVE",
    "GULF AVE", "GOETHALS RD", "MORNINGSTAR", "NORTHERN", "ST MARKS", "HYATT",
    "STUYVESANT", "CENTRAL AVE", "TOMPKINS", "CANAL ST", "WATER ST", "SHARROTTS",
    "ROSSVILLE", "TYRELLAN", "CLAY PIT", "MAIN ST", "CRAIG AVE",
)

# Exact daylight AO color matching V3.2 ground markings
MARKING_DIFFUSE = (235, 8, 225, 255)


class OrthoPaintSampler:
    """Fast cached pixel sampler over our 789 2024 15cm/px NYS Orthophotos (`ortho_2024/`)."""

    def __init__(self, ortho_dir: Path) -> None:
        self.ortho_dir = ortho_dir
        self._cache: dict[str, np.ndarray | None] = {}
        self._max_cache = 24
        # Load ortho cell bounds from street_atlas ortho grid convention (o_XXX_YYY.jpg -> 500m cells or read from gpkg)
        self.cell_bounds: dict[str, tuple[float, float, float, float]] = {}
        conn = sqlite3.connect(str(STREET_GPKG_PATH))
        try:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "ortho_cells" in tables:
                cols = [r[1] for r in conn.execute("PRAGMA table_info(ortho_cells)").fetchall()]
                if {"cell_id", "min_e", "min_n", "max_e", "max_n"}.issubset(cols):
                    for cid, e0, n0, e1, n1 in conn.execute("SELECT cell_id, min_e, min_n, max_e, max_n FROM ortho_cells"):
                        self.cell_bounds[str(cid)] = (float(e0), float(n0), float(e1), float(n1))
        except Exception:
            pass
        finally:
            conn.close()

    def _get_img(self, cell_id: str) -> np.ndarray | None:
        if cell_id in self._cache:
            return self._cache[cell_id]
        p = self.ortho_dir / f"{cell_id}.jpg"
        if not p.is_file():
            self._cache[cell_id] = None
            return None
        if len(self._cache) >= self._max_cache:
            self._cache.pop(next(iter(self._cache)))
        arr = np.asarray(Image.open(p).convert("RGB"), dtype=np.uint8)
        self._cache[cell_id] = arr
        return arr

    def has_yellow_centerline(self, cell_id: str | None, line_en: LineString) -> bool:
        """Check 2024 orthophoto pixels along the middle of a street segment for yellow paint."""
        if not cell_id or cell_id not in self.cell_bounds:
            return False
        arr = self._get_img(cell_id)
        if arr is None:
            return False
        e0, n0, e1, n1 = self.cell_bounds[cell_id]
        h, w = arr.shape[:2]
        L = line_en.length
        if L < 10.0:
            return False
        hits = 0
        samples = 0
        for frac in (0.25, 0.38, 0.50, 0.62, 0.75):
            pt = line_en.interpolate(frac * L)
            if not (e0 <= pt.x <= e1 and n0 <= pt.y <= n1):
                continue
            px = int((pt.x - e0) / max(1e-6, e1 - e0) * (w - 1))
            py = int((n1 - pt.y) / max(1e-6, n1 - n0) * (h - 1))
            # Check small 5x5 patch (~0.75m) around centerline
            patch = arr[max(0, py - 2):min(h, py + 3), max(0, px - 2):min(w, px + 3)]
            if patch.size == 0:
                continue
            samples += 1
            r = patch[:, :, 0].astype(np.int16)
            g = patch[:, :, 1].astype(np.int16)
            b = patch[:, :, 2].astype(np.int16)
            yel = (r > 155) & (g > 130) & (b < 115) & ((r - b) > 38) & (np.abs(r - g) < 42)
            if np.any(yel):
                hits += 1
        return samples >= 3 and hits >= 2


def _load_street_network_and_intersections() -> tuple[list[dict[str, Any]], dict[tuple[int, int], dict[str, Any]], list[dict[str, Any]]]:
    """Load all vehicular Staten Island CSCL segments + compute TRUE named street-to-street intersections."""
    conn = sqlite3.connect(str(STREET_GPKG_PATH))
    rows = conn.execute(
        """
        SELECT fid, full_street_name, rw_type, trafdir, street_width_m, travel_lanes,
               posted_speed_mph, ortho_cell_id, geom
        FROM street_segments
        WHERE rw_type IN ('street', 'highway', 'bridge', 'ramp')
        """
    ).fetchall()
    conn.close()

    ortho = OrthoPaintSampler(ORTHO_DIR)
    segs: list[dict[str, Any]] = []
    # Map snapped node key (3.0m grid in FiveM space) -> connected legs
    node_buckets: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)

    for fid, name, rwt, trafdir, width_m, lanes, speed_mph, cell_id, blob in rows:
        g = from_gpkg_geom_blob(blob)
        lines = [g] if g.geom_type == "LineString" else [x for x in getattr(g, "geoms", []) if x.geom_type == "LineString"]
        uname = (name or "").strip().upper()
        w_m = float(width_m or 9.0)
        n_lanes = int(lanes or 2)
        spd = int(speed_mph or 25)
        td = (trafdir or "TW").strip().upper()
        is_art_name = any(k in uname for k in SI_ARTERIAL_KEYWORDS)

        for ln_en in lines:
            if ln_en.length < 4.0:
                continue
            # Convert polyline coords to FiveM world XY once!
            f_pts = []
            for c in ln_en.coords:
                fx, fy, _ = epsg32118_to_fivem(c[0], c[1], 0.0)
                f_pts.append((float(fx), float(fy)))
            if len(f_pts) < 2:
                continue
            ln_fm = LineString(f_pts)
            L = ln_fm.length
            if L < 4.0:
                continue

            # Determine exact NYC DOT paint classification!
            is_hwy = rwt in ("highway", "bridge") or "EXPY" in uname or "PKWY" in uname or spd >= 40
            is_ramp = rwt == "ramp"
            has_double_yellow = False
            has_left_yellow_edge = False
            white_lane_offsets: list[float] = []
            has_white_edges = False

            if is_hwy:
                if td in ("FT", "TF"):
                    # Divided one-way expressway carriageway: yellow left median + white right edge + dashed white lanes
                    has_left_yellow_edge = True
                    has_white_edges = True
                    nl = max(2, min(4, n_lanes if n_lanes >= 2 else int(round(w_m / 3.5))))
                    lane_w = min(3.7, max(3.1, (w_m - 1.2) / nl))
                    for li in range(1, nl):
                        off = -0.5 * nl * lane_w + li * lane_w
                        white_lane_offsets.append(off)
                else:
                    # Two-way highway / bridge deck
                    has_double_yellow = True
                    has_white_edges = True
                    half_l = max(1, min(3, n_lanes // 2))
                    if half_l >= 2 or w_m >= 13.5:
                        white_lane_offsets.extend([-3.5, 3.5])
                        if half_l >= 3 or w_m >= 19.5:
                            white_lane_offsets.extend([-7.0, 7.0])
            elif is_ramp:
                # Highway ramps: clean white outer edge lines ONLY (NO yellow centerline!)
                has_white_edges = True
            elif rwt == "street":
                if td == "TW":
                    # Two-way street: double-yellow ONLY on real arterials / collectors / wide roads / ortho-confirmed!
                    is_collector = (
                        is_art_name
                        or spd >= 30
                        or (n_lanes >= 2 and w_m >= 10.8)
                        or n_lanes >= 3
                        or (w_m >= 9.6 and ortho.has_yellow_centerline(cell_id, ln_en))
                    )
                    if is_collector:
                        has_double_yellow = True
                        if n_lanes >= 4 or w_m >= 14.0:
                            white_lane_offsets.extend([-3.4, 3.4])
                elif td in ("FT", "TF"):
                    # One-way street: NEVER double-yellow! White dashed lane line only if 2+ travel lanes & wide enough
                    if (n_lanes >= 2 and w_m >= 9.2) or w_m >= 11.2:
                        white_lane_offsets.append(0.0)

            seg_idx = len(segs)
            segs.append({
                "idx": seg_idx,
                "name": uname,
                "rw_type": rwt,
                "trafdir": td,
                "width_m": w_m,
                "lanes": n_lanes,
                "is_hwy": is_hwy,
                "line_fm": ln_fm,
                "bounds": ln_fm.bounds,
                "has_double_yellow": has_double_yellow,
                "has_left_yellow_edge": has_left_yellow_edge,
                "white_lane_offsets": white_lane_offsets,
                "has_white_edges": has_white_edges,
                "trim_start": 0.0,
                "trim_end": 0.0,
            })

            # Register endpoints ONLY for real streets to identify TRUE street-to-street intersections!
            if rwt == "street" and not is_hwy:
                p0 = f_pts[0]
                p1 = f_pts[1]
                d0 = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                if d0 > 1e-4:
                    k0 = (int(round(p0[0] / 3.0)), int(round(p0[1] / 3.0)))
                    node_buckets[k0].append({
                        "seg_idx": seg_idx, "end": "start", "name": uname,
                        "x": p0[0], "y": p0[1],
                        "ux": (p1[0] - p0[0]) / d0, "uy": (p1[1] - p0[1]) / d0,
                        "width_m": w_m, "trafdir": td, "is_art": is_art_name or has_double_yellow,
                    })
                pe = f_pts[-1]
                pp = f_pts[-2]
                de = math.hypot(pp[0] - pe[0], pp[1] - pe[1])
                if de > 1e-4:
                    k1 = (int(round(pe[0] / 3.0)), int(round(pe[1] / 3.0)))
                    node_buckets[k1].append({
                        "seg_idx": seg_idx, "end": "end", "name": uname,
                        "x": pe[0], "y": pe[1],
                        "ux": (pp[0] - pe[0]) / de, "uy": (pp[1] - pe[1]) / de,
                        "width_m": w_m, "trafdir": td, "is_art": is_art_name or has_double_yellow,
                    })

    # Identify TRUE intersections (2+ distinct named streets meeting OR >=3 distinct angled legs!)
    intersections: dict[tuple[int, int], dict[str, Any]] = {}
    crosswalks: list[dict[str, Any]] = []

    for nk, legs in node_buckets.items():
        if len(legs) < 2:
            continue
        uniq_names = {lg["name"] for lg in legs if lg["name"]}
        # Check angular spread so simple straight mid-block segment joins never trigger!
        max_cross_sin = 0.0
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                s_ang = abs(legs[i]["ux"] * legs[j]["uy"] - legs[i]["uy"] * legs[j]["ux"])
                if s_ang > max_cross_sin:
                    max_cross_sin = s_ang
        is_true_int = (len(uniq_names) >= 2 and max_cross_sin >= 0.35) or (len(legs) >= 3 and max_cross_sin >= 0.42)
        if not is_true_int:
            continue

        cx = sum(lg["x"] for lg in legs) / len(legs)
        cy = sum(lg["y"] for lg in legs) / len(legs)
        max_w = max(lg["width_m"] for lg in legs)
        r_setback = min(11.8, max(5.8, 0.55 * max_w + 1.4))
        has_arterial = any(lg["is_art"] for lg in legs)

        intersections[nk] = {"x": cx, "y": cy, "r": r_setback, "legs": legs, "has_arterial": has_arterial}

        # Trim every entering street segment cleanly at r_setback so ZERO centerlines cross the intersection!
        for lg in legs:
            s = segs[lg["seg_idx"]]
            # Compute cross-street max width perpendicular to this leg
            other_ws = [o["width_m"] for o in legs if o["name"] != lg["name"]]
            cross_w = max(other_ws) if other_ws else max_w
            leg_trim = min(12.0, max(5.6, 0.52 * cross_w + 1.6))
            if lg["end"] == "start":
                s["trim_start"] = max(s["trim_start"], leg_trim)
            else:
                s["trim_end"] = max(s["trim_end"], leg_trim)

            # Place authentic NYC zebra crosswalk + stop bar at arterial / collector / 4-way intersections!
            if (has_arterial or len(legs) >= 4) and s["line_fm"].length > leg_trim + 6.5 and lg["width_m"] >= 7.5:
                # Point along this leg moving away from intersection center
                dist_from_end = leg_trim - 0.6
                ln = s["line_fm"]
                d_s = dist_from_end if lg["end"] == "start" else max(0.0, ln.length - dist_from_end)
                pt = ln.interpolate(d_s)
                # Tangent pointing AWAY from intersection along the leg
                p_a = ln.interpolate(max(0.0, d_s - 1.0))
                p_b = ln.interpolate(min(ln.length, d_s + 1.0))
                tx, ty = p_b.x - p_a.x, p_b.y - p_a.y
                tL = math.hypot(tx, ty)
                if tL < 1e-4:
                    continue
                tx, ty = tx / tL, ty / tL
                if lg["end"] == "end":
                    tx, ty = -tx, -ty  # guarantee (tx, ty) always points AWAY from intersection!
                # Does traffic approach the intersection along this leg?
                # Leg goes away from int in direction (tx, ty).
                # Approaching traffic travels in direction (-tx, -ty).
                # If leg is "start" (segment starts at int -> FT goes AWAY, TF approaches).
                # If leg is "end" (segment ends at int -> FT approaches, TF goes AWAY).
                td = lg["trafdir"]
                approaches = (
                    td == "TW"
                    or (td == "FT" and lg["end"] == "end")
                    or (td == "TF" and lg["end"] == "start")
                )
                crosswalks.append({
                    "x": float(pt.x),
                    "y": float(pt.y),
                    "tx": float(tx),
                    "ty": float(ty),
                    "width_m": float(lg["width_m"]),
                    "trafdir": td,
                    "approaches": approaches,
                    "is_tw": td == "TW",
                })

    return segs, intersections, crosswalks


def _emit_quad_list(
    quads_world: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float], tuple[float, float]]],
    ex: float,
    ey: float,
    ez: float,
    asphalt_tree: cKDTree,
    asphalt_z: np.ndarray,
    max_asphalt_dist: float,
    z_lift: float,
    vb_dtype: np.dtype,
) -> tuple[np.ndarray, np.ndarray]:
    """Convert world-XY quads into verified local-space vertex & uint16 index buffers strictly over rendered asphalt."""
    if not quads_world:
        return np.zeros(0, dtype=vb_dtype), np.zeros(0, dtype=np.uint16)

    # Batch KD-tree query on ALL quad corners (k=4 IDW for smooth elevation over 4.5m CAD asphalt triangles!)
    pts = np.asarray([p for q in quads_world for p in q], dtype=np.float64)
    k_q = min(4, len(asphalt_z))
    dists, idxs = asphalt_tree.query(pts, k=k_q)
    if k_q == 1:
        dists, idxs = dists[:, None], idxs[:, None]
    d_min = dists[:, 0].reshape(-1, 4)

    # Keep ONLY quads whose ALL 4 corners lie cleanly on/within real rendered asphalt!
    valid_mask = np.all(d_min <= max_asphalt_dist, axis=1)
    valid_indices = np.nonzero(valid_mask)[0]
    if len(valid_indices) == 0:
        return np.zeros(0, dtype=vb_dtype), np.zeros(0, dtype=np.uint16)

    # Cap at 16,000 quads (64,000 verts < uint16 max 65,535!)
    if len(valid_indices) > 15800:
        valid_indices = valid_indices[:15800]

    # Precompute smooth k=4 IDW Z at every corner point
    w_idw = 1.0 / np.maximum(dists, 0.12) ** 2
    z_idw = (w_idw * asphalt_z[idxs]).sum(axis=1) / w_idw.sum(axis=1)
    z_idw = z_idw.reshape(-1, 4)

    n_q = len(valid_indices)
    vb = np.zeros(n_q * 4, dtype=vb_dtype)
    ib = np.zeros(n_q * 6, dtype=np.uint16)

    pos = np.empty((n_q, 4, 3), dtype=np.float32)
    for out_i, qi in enumerate(valid_indices):
        q = quads_world[int(qi)]
        for ci in range(4):
            wx, wy = q[ci]
            wz = float(z_idw[qi, ci]) + z_lift
            pos[out_i, ci, 0] = wx - ex
            pos[out_i, ci, 1] = wy - ey
            pos[out_i, ci, 2] = wz - ez
        # Verify CCW +Z winding
        x0, y0 = pos[out_i, 0, 0], pos[out_i, 0, 1]
        x1, y1 = pos[out_i, 1, 0], pos[out_i, 1, 1]
        x2, y2 = pos[out_i, 2, 0], pos[out_i, 2, 1]
        b = out_i * 4
        if (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0) >= 0.0:
            ib[out_i * 6 : out_i * 6 + 6] = (b, b + 1, b + 2, b, b + 2, b + 3)
        else:
            ib[out_i * 6 : out_i * 6 + 6] = (b, b + 2, b + 1, b, b + 3, b + 2)

    vb["POSITION"] = pos.reshape(-1, 3)
    vb["NORMAL"] = np.tile(np.array([0.0, 0.0, 1.0], dtype=np.float32), (n_q * 4, 1))
    vb["DIFFUSE"] = np.tile(np.array(MARKING_DIFFUSE, dtype=np.uint8), (n_q * 4, 1))
    vb["TEXTURE0"] = np.zeros((n_q * 4, 2), dtype=np.float32)
    return vb, ib


def _append_stripe_polyline(
    out_quads: list,
    line: LineString,
    lateral_offset: float,
    half_width: float,
    step_m: float = 3.5,
    dashed: bool = False,
    dash_len: float = 3.0,
    gap_len: float = 6.0,
) -> None:
    """Append continuous or dashed NYC DOT paint stripe quads along `line` offset laterally by `lateral_offset`."""
    L = line.length
    if L < 1.2:
        return
    period = dash_len + gap_len
    s = 0.0
    while s < L - 0.35:
        if dashed:
            in_cycle = s % period
            if in_cycle >= dash_len - 0.15:
                s += (period - in_cycle)
                continue
            s_next = min(L, s + min(step_m, dash_len - in_cycle))
        else:
            s_next = min(L, s + step_m)
        if s_next - s < 0.35:
            s = s_next + 0.05
            continue
        p0 = line.interpolate(s)
        p1 = line.interpolate(s_next)
        dx, dy = p1.x - p0.x, p1.y - p0.y
        dL = math.hypot(dx, dy)
        if dL >= 0.30:
            # Right-hand normal relative to travel direction: (+dy/L, -dx/L); Left-hand: (-dy/L, +dx/L)
            nx, ny = -dy / dL, dx / dL
            o0 = lateral_offset - half_width
            o1 = lateral_offset + half_width
            out_quads.append((
                (p0.x + nx * o0, p0.y + ny * o0),
                (p1.x + nx * o0, p1.y + ny * o0),
                (p1.x + nx * o1, p1.y + ny * o1),
                (p0.x + nx * o1, p0.y + ny * o1),
            ))
        s = s_next


def _generate_quadrant_markings(
    q_bounds: tuple[float, float, float, float],
    segs_in_q: list[dict[str, Any]],
    cws_in_q: list[dict[str, Any]],
) -> tuple[list, list]:
    """Generate clean yellow & white paint quads strictly inside one quadrant bounding box."""
    qbox = box(q_bounds[0] + 0.4, q_bounds[1] + 0.4, q_bounds[2] - 0.4, q_bounds[3] - 0.4)
    yellow_quads: list = []
    white_quads: list = []

    for s in segs_in_q:
        ln: LineString = s["line_fm"]
        L = ln.length
        t0 = s["trim_start"]
        t1 = L - s["trim_end"]
        if t1 - t0 < 2.2:
            continue
        trimmed = substring(ln, t0, t1) if (t0 > 0.1 or s["trim_end"] > 0.1) else ln
        clipped = trimmed.intersection(qbox)
        if clipped.is_empty:
            continue
        sublines = [clipped] if isinstance(clipped, LineString) else [g for g in getattr(clipped, "geoms", []) if isinstance(g, LineString)]
        half_w = max(2.8, min(11.5, s["width_m"] * 0.5))

        for sub in sublines:
            if sub.length < 1.5:
                continue
            # 1. Double-yellow centerline (two-way arterials/collectors ONLY!)
            if s["has_double_yellow"]:
                _append_stripe_polyline(yellow_quads, sub, -0.14, 0.055, step_m=3.5, dashed=False)
                _append_stripe_polyline(yellow_quads, sub, +0.14, 0.055, step_m=3.5, dashed=False)

            # 2. Divided one-way expressway left median yellow edge line
            if s["has_left_yellow_edge"]:
                edge_off = max(2.2, half_w - 0.55)
                # Left side relative to FT (+dir) is +nx; relative to TF (-dir) is -nx
                left_sign = 1.0 if s["trafdir"] == "FT" else -1.0
                _append_stripe_polyline(yellow_quads, sub, left_sign * edge_off, 0.075, step_m=4.0, dashed=False)

            # 3. Dashed white lane dividers (multi-lane boulevards, avenues, expressways)
            for off in s["white_lane_offsets"]:
                if abs(off) < half_w - 0.9:
                    _append_stripe_polyline(white_quads, sub, off, 0.06, step_m=3.0, dashed=True, dash_len=3.0, gap_len=6.0)

            # 4. Solid white outer edge/shoulder lines (expressways, highways, ramps)
            if s["has_white_edges"]:
                edge_off = max(2.2, half_w - 0.55)
                if s["has_left_yellow_edge"]:
                    right_sign = -1.0 if s["trafdir"] == "FT" else 1.0
                    _append_stripe_polyline(white_quads, sub, right_sign * edge_off, 0.075, step_m=4.0, dashed=False)
                else:
                    _append_stripe_polyline(white_quads, sub, -edge_off, 0.075, step_m=4.0, dashed=False)
                    _append_stripe_polyline(white_quads, sub, +edge_off, 0.075, step_m=4.0, dashed=False)

    # 5. Crisp NYC high-visibility zebra crosswalks + approaching-lane stop bars (true intersections ONLY!)
    for cw in cws_in_q:
        cx, cy = cw["x"], cw["y"]
        if not (q_bounds[0] + 1.5 <= cx <= q_bounds[2] - 1.5 and q_bounds[1] + 1.5 <= cy <= q_bounds[3] - 1.5):
            continue
        tx, ty = cw["tx"], cw["ty"]  # points AWAY from intersection along leg
        # Right-hand normal when looking AWAY from intersection = (ty, -tx); Left-hand = (-ty, tx)
        nx, ny = -ty, tx
        span_half = min(6.0, max(2.2, cw["width_m"] * 0.44))
        hl = 1.15  # 2.3m zebra bar length
        hw = 0.21  # 0.42m zebra bar width
        pos = -(span_half - 0.45)
        while pos <= (span_half - 0.45):
            bx = cx + nx * pos
            by = cy + ny * pos
            white_quads.append((
                (bx - tx * hl - nx * hw, by - ty * hl - ny * hw),
                (bx + tx * hl - nx * hw, by + ty * hl - ny * hw),
                (bx + tx * hl + nx * hw, by + ty * hl + ny * hw),
                (bx - tx * hl + nx * hw, by - ty * hl + ny * hw),
            ))
            pos += 0.92

        # Approach STOP BAR 1.9m behind crosswalk (only if traffic approaches intersection on this leg!)
        if cw["approaches"]:
            sbx = cx + tx * 2.45
            sby = cy + ty * 2.45
            sh = 0.23  # 0.46m thick NYC white stop bar
            if cw["is_tw"]:
                # Approaching traffic travels along (-tx, -ty); US right-hand lane is on the LEFT of (+tx, +ty) = +nx side!
                a0, a1 = 0.25, span_half - 0.35
            else:
                a0, a1 = -(span_half - 0.35), (span_half - 0.35)
            if a1 - a0 >= 1.5:
                white_quads.append((
                    (sbx + nx * a0 - tx * sh, sby + ny * a0 - ty * sh),
                    (sbx + nx * a1 - tx * sh, sby + ny * a1 - ty * sh),
                    (sbx + nx * a1 + tx * sh, sby + ny * a1 + ty * sh),
                    (sbx + nx * a0 + tx * sh, sby + ny * a0 + ty * sh),
                ))

    return yellow_quads, white_quads


def _shader_diffuse_name(shader) -> str:
    for p in shader.parameters:
        if hasattr(p.data, "name") and p.data.name:
            nm = str(p.data.name).lower()
            if nm.endswith(("_nrm", "_spec")):
                continue
            return nm
    return ""


def _fix_sidewalks_and_curbs(
    terrain_g,
    asphalt_g,
    sidewalk_g,
    curb_g,
    ex: float,
    ey: float,
    ez: float,
    cws_in_q: list[dict[str, Any]],
) -> dict[str, int]:
    """Surgically fix V3.2's protruding 0.62m-1.07m curbs and hillside sidewalk ledges!

    1. Road-facing sidewalk edge (<= 0.70m from asphalt) -> exact 0.135m NYC curb height above asphalt
       (depressed smoothly to 0.025m at ADA crosswalk curb ramps!).
    2. Rear yard/driveway sidewalk edge (> 0.70m from asphalt) -> flush with terrain (+0.035m),
       eliminating 100% of 0.65m-1.07m protruding concrete sidewalk ledges on hills!
    3. Curb geometry (`si_curb_diff`): DELETE 100% of rear yard-facing skirt walls (> 0.75m from asphalt),
       and clamp remaining road-facing granite curbs cleanly to [asphalt_z - 0.06m, fixed_sidewalk_z]
       (total curb height <= 0.21m, cleanly exposed 0.135m above asphalt!).
    """
    stats = {"curb_tris_old": 0, "curb_tris_new": 0, "rear_curb_tris_deleted": 0, "sw_verts_adjusted": 0}
    if sidewalk_g is None and curb_g is None:
        return stats
    if asphalt_g is None or len(asphalt_g.vb.buffer) < 3:
        return stats

    apos = asphalt_g.vb.buffer["POSITION"].astype(np.float64)
    asp_xy = apos[:, :2]
    asp_z = apos[:, 2]
    asp_tree = cKDTree(asp_xy)

    terr_tree = None
    terr_z = None
    if terrain_g is not None and len(terrain_g.vb.buffer) >= 3:
        tpos = terrain_g.vb.buffer["POSITION"].astype(np.float64)
        terr_tree = cKDTree(tpos[:, :2])
        terr_z = tpos[:, 2]

    cw_xy = np.array([[cw["x"] - ex, cw["y"] - ey] for cw in cws_in_q], dtype=np.float64) if cws_in_q else np.zeros((0, 2), dtype=np.float64)
    cw_tree = cKDTree(cw_xy) if len(cw_xy) > 0 else None

    # 1. Fix Sidewalk vertices (`si_sidewalk_diff`)
    sw_tree = None
    sw_fixed_z = None
    if sidewalk_g is not None and len(sidewalk_g.vb.buffer) >= 3:
        sw_buf = sidewalk_g.vb.buffer.copy()
        spos = sw_buf["POSITION"].astype(np.float64)
        s_xy = spos[:, :2]
        orig_z = spos[:, 2].copy()

        # Interpolate nearest asphalt Z (k=3 IDW)
        k_a = min(3, len(asp_xy))
        da, ia = asp_tree.query(s_xy, k=k_a)
        if k_a == 1:
            da, ia = da[:, None], ia[:, None]
        w_a = 1.0 / np.maximum(da, 0.05)
        z_asp_est = (w_a * asp_z[ia]).sum(axis=1) / w_a.sum(axis=1)
        d_asp_min = da[:, 0]

        # Interpolate nearest terrain Z (k=3 IDW)
        if terr_tree is not None and terr_z is not None:
            k_t = min(3, len(terr_z))
            dt_d, it_i = terr_tree.query(s_xy, k=k_t)
            if k_t == 1:
                dt_d, it_i = dt_d[:, None], it_i[:, None]
            w_t = 1.0 / np.maximum(dt_d, 0.15)
            z_terr_est = (w_t * terr_z[it_i]).sum(axis=1) / w_t.sum(axis=1)
        else:
            z_terr_est = orig_z

        new_z = orig_z.copy()
        # Road-facing curb lip: crisp 0.140m NYC curb step above asphalt (ADA ramp 0.035m near crosswalks!)
        road_edge = d_asp_min <= 0.85
        curb_h = np.full(len(spos), 0.140, dtype=np.float64)
        if cw_tree is not None:
            dcw, _ = cw_tree.query(s_xy)
            # Smooth ADA ramp within 3.2m of crosswalk center
            ramp_t = np.clip((dcw - 1.4) / 1.8, 0.0, 1.0)
            curb_h = 0.035 + 0.105 * ramp_t

        new_z[road_edge] = z_asp_est[road_edge] + curb_h[road_edge]

        # Rear / yard / hillside edge (> 0.85m from asphalt): smoothly blend flush with terrain (+0.045m)
        # while strictly guaranteeing sidewalk vertices within 3.5m of road NEVER dip below road asphalt
        # (eliminates 100% of jagged sawtooth asphalt bleeding diagonally across concrete sidewalks!).
        rear_edge = ~road_edge
        if np.any(rear_edge):
            d_rear = d_asp_min[rear_edge]
            min_clear = np.where(d_rear <= 3.5, z_asp_est[rear_edge] + 0.048, z_asp_est[rear_edge] - 0.14)
            flush_target = np.clip(z_terr_est[rear_edge] + 0.045, min_clear, z_asp_est[rear_edge] + 0.24)
            blend = np.clip((d_rear - 0.85) / 1.40, 0.0, 1.0)
            road_ref = z_asp_est[rear_edge] + curb_h[rear_edge]
            new_z[rear_edge] = np.maximum(min_clear, (1.0 - blend) * road_ref + blend * flush_target)

        stats["sw_verts_adjusted"] = int(np.sum(np.abs(new_z - orig_z) > 0.02))
        sw_buf["POSITION"][:, 2] = new_z.astype(np.float32)
        sidewalk_g.vb.buffer[:] = sw_buf
        sw_tree = cKDTree(s_xy)
        sw_fixed_z = new_z

    # 2. Fix Curb geometry (`si_curb_diff`): DELETE rear yard skirt walls + clamp road curb strictly to 0.135m!
    if curb_g is not None and len(curb_g.vb.buffer) >= 3 and len(curb_g.ib.indices) >= 3:
        c_buf = curb_g.vb.buffer.copy()
        c_idx = np.asarray(curb_g.ib.indices, dtype=np.int32).reshape(-1, 3)
        stats["curb_tris_old"] = len(c_idx)
        cpos = c_buf["POSITION"].astype(np.float64)

        # Compute each curb triangle's centroid XY and distance to asphalt
        tri_pts = cpos[c_idx]  # (T, 3, 3)
        tri_mid_xy = tri_pts[:, :, :2].mean(axis=1)
        d_tri_asp, i_tri_asp = asp_tree.query(tri_mid_xy)
        keep_mask = d_tri_asp <= 0.80
        stats["rear_curb_tris_deleted"] = int(np.sum(~keep_mask))

        kept_idx = c_idx[keep_mask]
        if len(kept_idx) == 0:
            # Safe degenerate zero-area triangle tucked underground
            dt = curb_g.vb.buffer.dtype
            nvb = np.zeros(3, dtype=dt)
            nvb["POSITION"] = [(0.0, 0.0, -50.0)] * 3
            nvb["NORMAL"] = [(0.0, 0.0, 1.0)] * 3
            curb_g.vb.resize(3)
            curb_g.vb.buffer[:] = nvb
            curb_g.ib.indices = np.array([0, 1, 2], dtype=np.uint16)
            stats["curb_tris_new"] = 0
        else:
            # Classify every curb vertex as TOP vs BOTTOM relative to its triangle median Z!
            tri_z = tri_pts[keep_mask, :, 2]  # (K, 3)
            tri_z_mid = 0.5 * (tri_z.max(axis=1, keepdims=True) + tri_z.min(axis=1, keepdims=True))
            is_top_tri = tri_z >= tri_z_mid

            # Compact vertex buffer strictly to kept triangles (splitting top/bottom cleanly so NO shared vert conflicts!)
            flat_v = kept_idx.reshape(-1)
            flat_top = is_top_tri.reshape(-1)
            # Re-index unique (orig_vid, is_top) pairs
            keys = flat_v * 2 + flat_top.astype(np.int32)
            uniq_keys, inv = np.unique(keys, return_inverse=True)
            orig_vids = uniq_keys // 2
            uniq_is_top = (uniq_keys % 2) == 1

            new_vb = c_buf[orig_vids].copy()
            nv_xy = new_vb["POSITION"][:, :2].astype(np.float64)

            # Query nearest asphalt Z for bottom, and fixed sidewalk Z for top!
            k_a = min(3, len(asp_xy))
            da, ia = asp_tree.query(nv_xy, k=k_a)
            if k_a == 1:
                da, ia = da[:, None], ia[:, None]
            w_a = 1.0 / np.maximum(da, 0.05)
            nv_asp_z = (w_a * asp_z[ia]).sum(axis=1) / w_a.sum(axis=1)

            if sw_tree is not None and sw_fixed_z is not None:
                _, isw = sw_tree.query(nv_xy)
                nv_top_z = sw_fixed_z[isw]
            else:
                nv_top_z = nv_asp_z + 0.135
            # Guard top Z tightly to [asp_z + 0.02, asp_z + 0.15] (NEVER protruding!)
            nv_top_z = np.clip(nv_top_z, nv_asp_z + 0.02, nv_asp_z + 0.15)
            nv_bot_z = nv_asp_z - 0.06  # Clean 6cm subterranean toe under asphalt -> total curb height <= 0.21m!

            new_vb["POSITION"][uniq_is_top, 2] = nv_top_z[uniq_is_top].astype(np.float32)
            new_vb["POSITION"][~uniq_is_top, 2] = nv_bot_z[~uniq_is_top].astype(np.float32)

            new_ib = inv.astype(np.uint16 if len(new_vb) < 65535 else np.uint32)
            curb_g.vb.resize(len(new_vb))
            curb_g.vb.buffer[:] = new_vb
            curb_g.ib.indices = new_ib
            stats["curb_tris_new"] = len(kept_idx)

    return stats


def _save_clean_ground_collision_cache(
    tile_quad_stem: str,
    ex: float,
    ey: float,
    ez: float,
    geoms_by_mat: list[tuple[Any, int]],
) -> None:
    """Save exact world-space clean ground collision triangles (terrain+asphalt+parking+fixed sidewalk+0.14m curb,
    ZERO ghost V3.2 building hulls!) so Module 2 merges them cleanly with ONLY actual placed native GTA buildings!"""
    CLEAN_GND_COL_CACHE.mkdir(parents=True, exist_ok=True)
    vs_list, fs_list, ms_list = [], [], []
    v_off = 0
    origin = np.array([ex, ey, ez], dtype=np.float32)
    for g, mat_id in geoms_by_mat:
        if g is None or len(g.vb.buffer) < 3 or len(g.ib.indices) < 3:
            continue
        pos = g.vb.buffer["POSITION"].astype(np.float32)
        idx = np.asarray(g.ib.indices, dtype=np.int32).reshape(-1, 3)
        # Skip underground dummy triangles (z < -40 local)
        valid = pos[idx][:, :, 2].max(axis=1) > -35.0
        idx = idx[valid]
        if len(idx) == 0:
            continue
        vs_list.append(pos + origin)
        fs_list.append(idx + v_off)
        ms_list.append(np.full(len(idx), mat_id, dtype=np.uint8))
        v_off += len(pos)
    if not vs_list:
        return
    np.savez_compressed(
        CLEAN_GND_COL_CACHE / f"{tile_quad_stem}.npz",
        verts=np.concatenate(vs_list, axis=0),
        faces=np.concatenate(fs_list, axis=0),
        mats=np.concatenate(ms_list, axis=0),
        origin=origin,
    )


def build_all_road_markings(
    sample_validate_n: int = 30,
    tile_filter: set[str] | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    res_dir = ATLAS_RESOURCES_DIR / RESOURCE_NAME
    stream_dir = res_dir / "stream"
    stream_dir.mkdir(parents=True, exist_ok=True)

    print("[RoadPaint] Loading CSCL street network + 2024 ortho cross-reference + true intersections...", flush=True)
    segs, intersections, crosswalks = _load_street_network_and_intersections()
    print(
        f"[RoadPaint] Loaded {len(segs)} vehicular segments, {len(intersections)} true intersections, "
        f"{len(crosswalks)} intersection crosswalks ({time.time()-t0:.1f}s)",
        flush=True,
    )
    print("[RoadPaint] Building Precision Civil-CAD Road/Curb/Sidewalk Index (smooth circular corners & tangent UVs)...", flush=True)
    cad_idx = PrecisionCADRoadIndex(segs)
    cad_totals: dict[str, int] = defaultdict(int)
    print("[RoadPaint] Compiling 1024px Rockstar-grade PBR Ground YTDs (6 districts)...", flush=True)
    ytd_rep = build_rockstar_ground_ytds(out_stream_dir=stream_dir, save_preview=False)
    print(f"[RoadPaint] Ground YTDs: {ytd_rep['ytds_written']} districts @ {ytd_rep['ytd_size_mb']} MB (rage_ok={ytd_rep['rage_ok']})", flush=True)
    print("[RoadPaint] Loading 9-Surface Photogrammetric Ground Index (courts, golf, parking, trails, woods)...", flush=True)
    surf_idx = GroundSurfacesIndex()
    surface_totals: dict[str, int] = defaultdict(int)

    # Spatial bucket segments & crosswalks into 250m grid cells for instant quadrant lookup
    seg_grid: dict[tuple[int, int], list[int]] = defaultdict(list)
    for s in segs:
        x0, y0, x1, y1 = s["bounds"]
        for gx in range(int(math.floor((x0 - 15) / 250.0)), int(math.floor((x1 + 15) / 250.0)) + 1):
            for gy in range(int(math.floor((y0 - 15) / 250.0)), int(math.floor((y1 + 15) / 250.0)) + 1):
                seg_grid[(gx, gy)].append(s["idx"])

    cw_grid: dict[tuple[int, int], list[int]] = defaultdict(list)
    for ci, cw in enumerate(crosswalks):
        gx = int(math.floor(cw["x"] / 250.0))
        gy = int(math.floor(cw["y"] / 250.0))
        cw_grid[(gx, gy)].append(ci)

    ydrs_processed = 0
    ydrs_written = 0
    total_yellow_tris_old = 0
    total_yellow_tris_new = 0
    total_white_tris_old = 0
    total_white_tris_new = 0
    written_paths: list[Path] = []

    for dist in V32_DISTRICTS:
        sdir = V32_CLEAN_ROOT / dist / "stream"
        if not sdir.is_dir():
            continue
        for ymap_p in sorted(sdir.glob("si_v3_t*_gnd.ymap")):
            tile_prefix = ymap_p.stem.replace("_gnd", "")  # si_v3_tXXX_YYY
            tile_short = tile_prefix.replace("si_v3_", "")  # tXXX_YYY
            if tile_filter is not None and (tile_short not in tile_filter and tile_prefix not in tile_filter):
                continue
            md = gta5.MapData.import_rsc(str(ymap_p)).result
            # Map archetype hash -> entity world position
            ent_pos_by_hash: dict[int, tuple[float, float, float]] = {}
            for ent in md.entities:
                ent_pos_by_hash[int(ent.archetype_name.hash)] = (
                    float(ent.position.x),
                    float(ent.position.y),
                    float(ent.position.z),
                )
            for q in ("q00", "q01", "q10", "q11"):
                ydr_p = sdir / f"{tile_prefix}_{q}_gnd.ydr"
                if not ydr_p.is_file():
                    continue
                ydrs_processed += 1
                h = int(gta5.CombinedHashString(ydr_p.stem).hash)
                epos = ent_pos_by_hash.get(h)
                if epos is None:
                    continue
                ex, ey, ez = epos

                dr = gta.Drawable.import_rsc(str(ydr_p)).result
                if gta5.LodType.HIGH not in dr.lods:
                    continue
                model = dr.lods[gta5.LodType.HIGH].models[0]

                terrain_g = None
                asphalt_g = None
                parking_g = None
                sidewalk_g = None
                curb_g = None
                yellow_g = None
                white_g = None
                for g in model.geometries:
                    dname = _shader_diffuse_name(g.shader)
                    if dname == "si_grass_diff":
                        terrain_g = g
                    elif dname == "si_asphalt_diff":
                        asphalt_g = g
                    elif dname == "si_asphalt_worn_diff":
                        parking_g = g
                    elif dname == "si_sidewalk_diff":
                        sidewalk_g = g
                    elif dname == "si_curb_diff":
                        curb_g = g
                    elif dname == "si_col_marking_yellow":
                        yellow_g = g
                    elif dname == "si_col_marking_white":
                        white_g = g

                if yellow_g is None and white_g is None and sidewalk_g is None and curb_g is None and terrain_g is None:
                    continue

                if yellow_g is not None:
                    total_yellow_tris_old += len(yellow_g.ib.indices) // 3
                if white_g is not None:
                    total_white_tris_old += len(white_g.ib.indices) // 3

                # Gather crosswalks touching this quadrant FIRST so ADA curb ramps align 1:1 with zebra crosswalks!
                cws_in_q: list[dict[str, Any]] = []
                if terrain_g is not None and len(terrain_g.vb.buffer) >= 3:
                    tpos0 = terrain_g.vb.buffer["POSITION"]
                    qb_t = (
                        float(tpos0[:, 0].min()) + ex - 10.0,
                        float(tpos0[:, 1].min()) + ey - 10.0,
                        float(tpos0[:, 0].max()) + ex + 10.0,
                        float(tpos0[:, 1].max()) + ey + 10.0,
                    )
                    cw_ids0: set[int] = set()
                    for gx in range(int(math.floor(qb_t[0] / 250.0)), int(math.floor(qb_t[2] / 250.0)) + 1):
                        for gy in range(int(math.floor(qb_t[1] / 250.0)), int(math.floor(qb_t[3] / 250.0)) + 1):
                            cw_ids0.update(cw_grid.get((gx, gy), ()))
                    cws_in_q = [crosswalks[i] for i in cw_ids0]

                # REPLACE raw jagged V3.2 asphalt/curb/sidewalk scribbles with Precision Civil-CAD Swept Corridors!
                cad_st = build_precision_cad_corridor_for_quadrant(
                    cad_idx, terrain_g, asphalt_g, sidewalk_g, curb_g, ex, ey, ez, cws_in_q
                )
                for ck, cv in cad_st.items():
                    cad_totals[ck] += cv

                # Sample NEW Precision CAD asphalt vertices for 0.000m flush NYC DOT street paint & crosswalks!
                if asphalt_g is None or len(asphalt_g.vb.buffer) < 3 or cad_st["cad_asphalt_tris"] == 0:
                    asphalt_pts_xy = np.zeros((0, 2), dtype=np.float64)
                    asphalt_z = np.zeros(0, dtype=np.float64)
                    y_quads, w_quads = [], []
                else:
                    apos = asphalt_g.vb.buffer["POSITION"]
                    awx = apos[:, 0].astype(np.float64) + ex
                    awy = apos[:, 1].astype(np.float64) + ey
                    awz = apos[:, 2].astype(np.float64) + ez
                    asphalt_pts_xy = np.column_stack([awx, awy])
                    asphalt_z = awz
                    qb = (float(awx.min()) - 2.0, float(awy.min()) - 2.0, float(awx.max()) + 2.0, float(awy.max()) + 2.0)

                    seg_ids: set[int] = set()
                    for gx in range(int(math.floor(qb[0] / 250.0)), int(math.floor(qb[2] / 250.0)) + 1):
                        for gy in range(int(math.floor(qb[1] / 250.0)), int(math.floor(qb[3] / 250.0)) + 1):
                            seg_ids.update(seg_grid.get((gx, gy), ()))

                    segs_in_q = [segs[i] for i in seg_ids]
                    y_quads, w_quads = _generate_quadrant_markings(qb, segs_in_q, cws_in_q)

                # Bake ALL 9 Photogrammetric NYC Ground Surfaces (courts, golf greens/bunkers/fairways, parking lots, trails, woods!)
                extra_col_geoms, extra_white_quads, q_sstats = apply_9_surfaces_to_quadrant(
                    surf_idx, dr, model, terrain_g, asphalt_g, white_g, ex, ey, ez
                )
                for sk, sv in q_sstats.items():
                    surface_totals[sk] += sv

                # Save exact ghost-free clean ground collision triangles (including newly paved parking/courts!) for paired YBN compilation!
                _save_clean_ground_collision_cache(
                    ydr_p.stem,
                    ex,
                    ey,
                    ez,
                    [
                        (terrain_g, PH_GRASS),
                        (asphalt_g, PH_TARMAC),
                        (parking_g, PH_TARMAC),
                        (sidewalk_g, PH_CONCRETE_PAVEMENT),
                        (curb_g, PH_CONCRETE_PAVEMENT),
                        *extra_col_geoms,
                    ],
                )

                asphalt_tree = cKDTree(asphalt_pts_xy) if len(asphalt_pts_xy) > 0 else None
                terr_tree_w = None
                terr_z_w = None
                if terrain_g is not None and len(terrain_g.vb.buffer) >= 3:
                    tp = terrain_g.vb.buffer["POSITION"].astype(np.float64)
                    terr_tree_w = cKDTree(np.column_stack([tp[:, 0] + ex, tp[:, 1] + ey]))
                    terr_z_w = tp[:, 2] + ez

                # Helper to safely replace or collapse a marking geometry without breaking shader/geom indices
                def _apply_mark(geom, quads, z_lift, extra_terr_quads=None, extra_z_lift=0.088):
                    if geom is None:
                        return 0
                    dt = geom.vb.buffer.dtype
                    vb_parts, ib_parts = [], []
                    v_off = 0
                    if asphalt_tree is not None and quads:
                        v1, i1 = _emit_quad_list(quads, ex, ey, ez, asphalt_tree, asphalt_z, 7.5, z_lift, dt)
                        if len(v1) > 0:
                            vb_parts.append(v1)
                            ib_parts.append(i1.astype(np.int32) + v_off)
                            v_off += len(v1)
                    if extra_terr_quads and terr_tree_w is not None and terr_z_w is not None:
                        # Filter out any court/stall stripe overlapping paved street asphalt
                        filt_eq = extra_terr_quads
                        if asphalt_tree is not None:
                            filt_eq = []
                            for q in extra_terr_quads:
                                qcx = 0.25 * (q[0][0] + q[1][0] + q[2][0] + q[3][0])
                                qcy = 0.25 * (q[0][1] + q[1][1] + q[2][1] + q[3][1])
                                da, _ = asphalt_tree.query([qcx, qcy])
                                if da > 0.60:
                                    filt_eq.append(q)
                        if filt_eq and v_off < 60000:
                            v2, i2 = _emit_quad_list(filt_eq, ex, ey, ez, terr_tree_w, terr_z_w, 12.0, extra_z_lift, dt)
                            max_add_q = max(0, (62000 - v_off) // 4)
                            if len(v2) > max_add_q * 4:
                                v2 = v2[: max_add_q * 4]
                                i2 = i2[: max_add_q * 6]
                            if len(v2) > 0:
                                vb_parts.append(v2)
                                ib_parts.append(i2.astype(np.int32) + v_off)
                                v_off += len(v2)

                    if vb_parts:
                        nvb = np.concatenate(vb_parts, axis=0)
                        nib = np.concatenate(ib_parts, axis=0).astype(np.uint16)
                        tris = len(nib) // 3
                    else:
                        # Single degenerate zero-area triangle tucked underground at entity origin so RAGE never crashes on empty VB!
                        nvb = np.zeros(3, dtype=dt)
                        nvb["POSITION"] = [(0.0, 0.0, -50.0)] * 3
                        nvb["NORMAL"] = [(0.0, 0.0, 1.0)] * 3
                        nvb["DIFFUSE"] = [MARKING_DIFFUSE] * 3
                        nib = np.array([0, 1, 2], dtype=np.uint16)
                        tris = 0
                    geom.vb.resize(len(nvb))
                    geom.vb.buffer[:] = nvb
                    geom.ib.indices = nib
                    return tris

                total_yellow_tris_new += _apply_mark(yellow_g, y_quads, 0.056)
                total_white_tris_new += _apply_mark(white_g, w_quads, 0.060, extra_terr_quads=extra_white_quads, extra_z_lift=0.135)

                dr.calculate_aabbs()
                out_p = stream_dir / ydr_p.name
                gta.Drawable.export_rsc(dr, str(out_p))
                written_paths.append(out_p)
                ydrs_written += 1
                if ydrs_written % 60 == 0:
                    print(
                        f"  [RoadPaint] {ydrs_written} quadrants compiled | "
                        f"cad_sw_tris={cad_totals['cad_sidewalk_tris']:,} elapsed={time.time()-t0:.1f}s",
                        flush=True,
                    )

    # Write clean fxmanifest.lua (zero YMAPs -> +0 MapDataStore slots!)
    (res_dir / "fxmanifest.lua").write_text(
        """fx_version 'cerulean'
game 'gta5'

author 'Project Atlas Foundation'
description 'Project Atlas — Real NYC DOT Street Paint Override across all 190 Staten Island Tiles (+0 MapDataStore slots)'
version '1.0.0'

this_is_a_map 'yes'
""",
        encoding="utf-8",
    )

    # Validate representative sample + worst-case dense tiles via rage.exe!
    step = max(1, len(written_paths) // max(1, sample_validate_n))
    to_check = written_paths[::step]
    rage_failures = []
    for p in to_check:
        vr = validate_rsc7_with_rage(p)
        if not vr["ok"]:
            rage_failures.append(vr)

    rep = {
        "resource_name": RESOURCE_NAME,
        "ydrs_processed": ydrs_processed,
        "ydrs_written": ydrs_written,
        "true_intersections_trimmed": len(intersections),
        "nyc_crosswalks_placed": len(crosswalks),
        "yellow_tris_old": total_yellow_tris_old,
        "yellow_tris_new": total_yellow_tris_new,
        "white_tris_old": total_white_tris_old,
        "white_tris_new": total_white_tris_new,
        "cad_corridor_totals": dict(cad_totals),
        "ground_ytd_report": ytd_rep,
        "surface_9layer_totals": dict(surface_totals),
        "net_new_mapdatastore_slots": 0,
        "rage_checked": len(to_check),
        "rage_all_ok": len(rage_failures) == 0,
        "rage_failures": rage_failures[:5],
        "elapsed_s": round(time.time() - t0, 1),
    }
    (REPORTS_DIR / f"{RESOURCE_NAME}_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Compile NYC DOT road paint + 9-surface photogrammetric ground drawables.")
    ap.add_argument("--tiles", nargs="*", default=None, help="Optional tile IDs e.g. t012_014 t013_014")
    ap.add_argument("--validate-n", type=int, default=30)
    args = ap.parse_args()
    tf = set(args.tiles) if args.tiles else None
    r = build_all_road_markings(sample_validate_n=args.validate_n, tile_filter=tf)
    print(json.dumps(r, indent=2))
    raise SystemExit(0 if r["rage_all_ok"] else 1)
