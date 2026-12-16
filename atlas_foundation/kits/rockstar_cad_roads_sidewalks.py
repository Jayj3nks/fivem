"""Project Atlas — Rockstar-Grade Precision Civil-CAD Road, Beveled Granite Curb & Sidewalk Compiler.

Replaces V3.2's raw jagged NYC Planimetric `sidewalk.json` & `roadbed.json` triangulations
(which produced scribble-edged sidewalks, diagonal slab UVs, and hillside trenches) with
mathematically smooth Civil-CAD swept street corridors directly from NYC CSCL centerlines:

  1. Smooth Street Network Ribbon + Circular-Arc Intersection Curb Returns (`r = 3.0 m`):
     - Chaikin-smoothed street centerlines with pinned intersection nodes.
     - Exact NYC street widths (`street_width_m`), buffered and morphologically corner-filleted
       (`buffer(+3.0).buffer(-3.0)`) so EVERY single street corner across Staten Island has a
       silky smooth circular GTA V curb return — ZERO jagged GIS scribble edges!
  2. Smooth Crowned Road Elevation Field (`z_road_smooth`):
     - 1D Gaussian-smoothed longitudinal LiDAR profiles anchored at shared intersection nodes.
     - Cross-sectionally level roadways with authentic `+3.5 cm` parabolic drainage crown
       (eliminates twisted diagonal hillside lanes!).
     - Tangent-aligned road asphalt UVs + Rockstar gutter-crease vertex AO (`Colour0`).
  3. True 3D Beveled NYC Granite Curbstone + Concrete Gutter Pan (`curb_g`):
     - 4-point swept cross-section along every clean curb ring (`-0.14 m` gutter pan -> `0.00 m`
       curb base -> `+0.055 m` chamfered granite face -> `+0.19 m` curb back lip).
     - `0.145 m` NYC granite curb height ramping smoothly down to `0.025 m` ADA curb ramps at
       every zebra crosswalk!
     - Exact cumulative arc-length UVs (`1.8 m` granite curb blocks wrapping smoothly around corners!).
  4. Precision Straight NYC 5ft x 5ft Expansion-Joint Concrete Sidewalks (`sidewalk_g`):
     - Swept `2.46 m` concrete sidewalk ribbon (`+0.19 m -> +2.65 m` outside curb) + `0.32 m`
       rear blending toe skirt tucking cleanly into terrain (`+2%` cross-slope draining to street!).
     - Exact tangent-aligned UVs (`u = s / 3.048`, `v = lateral / 3.048`) so every NYC concrete
       expansion joint runs 100% parallel & perpendicular to every curb around every corner!
     - Automatically clipped cleanly against adjacent roads, expressways/ramps, and water bodies.
  5. Seamless Terrain Blending (`terrain_g`):
     - Depresses terrain cleanly `-0.42 m` strictly beneath the new CAD road+sidewalk corridor
       (ZERO grass bleed-through!), and restores terrain outside the corridor cleanly to LiDAR DEM!
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely import constrained_delaunay_triangles, segmentize
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, shape
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

from atlas_foundation.coords import epsg32118_to_fivem, fivem_to_epsg32118, wgs84_to_epsg32118
from atlas_foundation.street_atlas import _fast_sample_dem_m

ISLAND_POIS_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\island_pois")
A_PLUS_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\a_plus_intel")
NYC_HYDRO_GEOJSON = ISLAND_POIS_DIR / "nyc_hydrography_si.geojson"
BRIDGES_GEOJSON = A_PLUS_DIR / "nyc_planimetric_bridges_overpasses_si.geojson"

DAYLIGHT_AO = (235, 8, 225, 255)


def _scale_ao(mult: float) -> tuple[int, int, int, int]:
    r = int(max(45, min(250, round(DAYLIGHT_AO[0] * mult))))
    b = int(max(42, min(245, round(DAYLIGHT_AO[2] * mult))))
    return (r, DAYLIGHT_AO[1], b, 255)


def _chaikin_smooth_pinned(coords: list[tuple[float, float]], iterations: int = 1) -> list[tuple[float, float]]:
    """Smooth interior curve vertices with Chaikin subdivision while keeping intersection endpoints pinned."""
    pts = list(coords)
    if len(pts) < 3:
        return pts
    for _ in range(iterations):
        if len(pts) < 3:
            break
        out = [pts[0]]
        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            # Keep very short segments unsplit to avoid micro-edges
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 2.0:
                if i > 0:
                    out.append(p0)
                continue
            q = (0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1])
            r = (0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1])
            if i > 0:
                out.append(q)
            if i < len(pts) - 2:
                out.append(r)
        out.append(pts[-1])
        pts = out
    return pts


def _resample_ring(coords: list[tuple[float, float]], step_straight: float = 3.0, step_curve: float = 1.45) -> list[tuple[float, float]]:
    """Resample a closed polygon ring with fine spacing on curved corners and crisp long steps on straights."""
    if len(coords) < 4:
        return coords
    pts = list(coords[:-1])  # drop duplicate closing vertex
    n = len(pts)
    out: list[tuple[float, float]] = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        p_next = pts[(i + 2) % n]
        seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if seg_len < 0.12:
            continue
        # Check turn angle at start/end to distinguish curved fillet vs straight block!
        v_prev = (p0[0] - p_prev[0], p0[1] - p_prev[1])
        v_cur = (p1[0] - p0[0], p1[1] - p0[1])
        v_next = (p_next[0] - p1[0], p_next[1] - p1[1])
        lp = math.hypot(*v_prev)
        ln = math.hypot(*v_next)
        dot1 = (v_prev[0] * v_cur[0] + v_prev[1] * v_cur[1]) / max(1e-6, lp * seg_len) if lp > 0.05 else 1.0
        dot2 = (v_cur[0] * v_next[0] + v_cur[1] * v_next[1]) / max(1e-6, seg_len * ln) if ln > 0.05 else 1.0
        is_curve = (dot1 < 0.992) or (dot2 < 0.992) or (seg_len < 4.0)
        step = step_curve if is_curve else step_straight
        n_sub = max(1, int(math.ceil(seg_len / step)))
        for k in range(n_sub):
            t = k / float(n_sub)
            out.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    if len(out) >= 3:
        out.append(out[0])
    return out


def _signed_area_2d(ring: list[tuple[float, float]]) -> float:
    a = 0.0
    for i in range(len(ring) - 1):
        a += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
    return 0.5 * a


def _dem_z_fm(fx: float, fy: float) -> float | None:
    e, n, _ = fivem_to_epsg32118(fx, fy, 0.0)
    z = _fast_sample_dem_m(e, n)
    if z is None:
        return None
    _, _, fz = epsg32118_to_fivem(e, n, z)
    return float(fz)


class PrecisionCADRoadIndex:
    """Island-wide smoothed CSCL street network + water/bridge masks for fast quadrant CAD generation."""

    def __init__(self, segs: list[dict[str, Any]]) -> None:
        self.segs_cad: list[dict[str, Any]] = []
        self.grid: dict[tuple[int, int], list[int]] = defaultdict(list)

        # 1. Load water bodies (lakes/ponds/harbor) so sidewalks NEVER spill into water!
        self.water_polys: list[Polygon] = []
        if NYC_HYDRO_GEOJSON.is_file():
            try:
                gj = json.loads(NYC_HYDRO_GEOJSON.read_text(encoding="utf-8"))
                for feat in gj.get("features", []):
                    g = shape(feat["geometry"])
                    ps = list(g.geoms) if isinstance(g, MultiPolygon) else ([g] if isinstance(g, Polygon) else [])
                    for p in ps:
                        ext = [epsg32118_to_fivem(*wgs84_to_epsg32118(pt[1], pt[0])[:2], 0.0)[:2] for pt in p.exterior.coords]
                        if len(ext) >= 4:
                            fp = Polygon(ext)
                            if not fp.is_valid:
                                fp = fp.buffer(0)
                            if not fp.is_empty and fp.area >= 40.0:
                                if isinstance(fp, Polygon):
                                    self.water_polys.append(fp)
                                elif isinstance(fp, MultiPolygon):
                                    self.water_polys.extend([sp for sp in fp.geoms if sp.area >= 40.0])
            except Exception:
                pass
        self.water_tree = STRtree(self.water_polys) if self.water_polys else None

        # 2. Compute shared intersection node average DEM Z so every intersection is 100% seamless!
        node_z_samples: dict[tuple[int, int], list[float]] = defaultdict(list)
        raw_lines: list[tuple[dict[str, Any], list[tuple[float, float]]]] = []
        for s in segs:
            rwt = str(s.get("rw_type") or "street")
            # Skip bridge spans handled by elevated atlas_si_bridges decks over water/rail/expressway
            if rwt == "bridge":
                continue
            line: LineString = s["line_fm"]
            coords = [(float(c[0]), float(c[1])) for c in line.coords]
            if len(coords) < 2 or line.length < 1.5:
                continue
            sm_coords = _chaikin_smooth_pinned(coords, iterations=1)
            raw_lines.append((s, sm_coords))
            for end_pt in (sm_coords[0], sm_coords[-1]):
                nk = (int(round(end_pt[0] / 2.5)), int(round(end_pt[1] / 2.5)))
                z = _dem_z_fm(end_pt[0], end_pt[1])
                if z is not None:
                    node_z_samples[nk].append(z)
        node_z_avg = {k: float(np.median(vs)) for k, vs in node_z_samples.items() if vs}

        # 3. Pre-sample smooth longitudinal elevation + tangent along EVERY street centerline!
        for s, sm_coords in raw_lines:
            rwt = str(s.get("rw_type") or "street")
            sm_line = LineString(sm_coords)
            L = sm_line.length
            if L < 1.5:
                continue

            w_m = float(s.get("width_m") or 9.2)
            if rwt == "highway":
                half_w = max(6.2, min(13.5, w_m * 0.5))
                has_sw = False
            elif rwt == "ramp":
                half_w = max(4.0, min(7.2, w_m * 0.5))
                has_sw = False
            else:
                half_w = max(4.1, min(11.5, w_m * 0.5))
                has_sw = True

            # Sample centerline every 3.0m
            n_pts = max(2, int(math.ceil(L / 3.0)) + 1)
            dists = np.linspace(0.0, L, n_pts)
            pts_xy = np.empty((n_pts, 2), dtype=np.float64)
            zs = np.empty(n_pts, dtype=np.float64)
            for k, d in enumerate(dists):
                pt = sm_line.interpolate(float(d))
                pts_xy[k, 0] = pt.x
                pts_xy[k, 1] = pt.y
                z = _dem_z_fm(pt.x, pt.y)
                zs[k] = z if z is not None else (zs[k - 1] if k > 0 else 10.0)

            # Anchor endpoints to shared intersection node median Z
            for idx_e, end_pt in ((0, sm_coords[0]), (-1, sm_coords[-1])):
                nk = (int(round(end_pt[0] / 2.5)), int(round(end_pt[1] / 2.5)))
                if nk in node_z_avg:
                    zs[idx_e] = node_z_avg[nk]

            # Smooth interior elevation profile with 1D Gaussian (sigma=2.0 samples = 6.0m) while pinning ends!
            if n_pts >= 5:
                z_sm = gaussian_filter1d(zs, sigma=2.0, mode="nearest")
                # Blend smoothly into pinned intersection endpoints over first/last 2 samples
                z_sm[0] = zs[0]
                z_sm[-1] = zs[-1]
                if n_pts >= 6:
                    z_sm[1] = 0.5 * zs[1] + 0.5 * z_sm[1]
                    z_sm[-2] = 0.5 * zs[-2] + 0.5 * z_sm[-2]
                zs = z_sm

            # Compute unit tangents along smoothed polyline
            tans = np.zeros((n_pts, 2), dtype=np.float64)
            if n_pts == 2:
                dv = pts_xy[1] - pts_xy[0]
                tans[:] = dv / max(1e-6, float(np.hypot(dv[0], dv[1])))
            else:
                dv = np.gradient(pts_xy, axis=0)
                lens = np.hypot(dv[:, 0], dv[:, 1])
                lens = np.maximum(lens, 1e-6)
                tans[:, 0] = dv[:, 0] / lens
                tans[:, 1] = dv[:, 1] / lens

            idx_new = len(self.segs_cad)
            b = sm_line.bounds
            rec = {
                "idx": idx_new,
                "name": s.get("name", ""),
                "rw_type": rwt,
                "half_w": half_w,
                "has_sw": has_sw,
                "line": sm_line,
                "pts_xy": pts_xy,
                "zs": zs,
                "tans": tans,
                "dists": dists,
                "bounds": b,
            }
            self.segs_cad.append(rec)
            pad = half_w + 12.0
            for gx in range(int(math.floor((b[0] - pad) / 250.0)), int(math.floor((b[2] + pad) / 250.0)) + 1):
                for gy in range(int(math.floor((b[1] - pad) / 250.0)), int(math.floor((b[3] + pad) / 250.0)) + 1):
                    self.grid[(gx, gy)].append(idx_new)

    def query_box(self, x0: float, y0: float, x1: float, y1: float) -> list[dict[str, Any]]:
        ids: set[int] = set()
        for gx in range(int(math.floor(x0 / 250.0)), int(math.floor(x1 / 250.0)) + 1):
            for gy in range(int(math.floor(y0 / 250.0)), int(math.floor(y1 / 250.0)) + 1):
                ids.update(self.grid.get((gx, gy), ()))
        return [self.segs_cad[i] for i in ids]

    def query_water_union(self, x0: float, y0: float, x1: float, y1: float):
        if self.water_tree is None:
            return None
        b = box(x0, y0, x1, y1)
        idxs = self.water_tree.query(b)
        hits = [self.water_polys[int(i)] for i in idxs if self.water_polys[int(i)].intersects(b)]
        return unary_union(hits) if hits else None


def _compute_smooth_road_field(
    segs_local: list[dict[str, Any]],
) -> tuple[cKDTree, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None:
    """Build fast KDTree of all smoothed centerline points in the quadrant halo."""
    if not segs_local:
        return None
    xy_list, z_list, t_list, s_list, hw_list = [], [], [], [], []
    for s in segs_local:
        n = len(s["zs"])
        xy_list.append(s["pts_xy"])
        z_list.append(s["zs"])
        t_list.append(s["tans"])
        s_list.append(s["dists"])
        hw_list.append(np.full(n, s["half_w"], dtype=np.float64))
    all_xy = np.concatenate(xy_list, axis=0)
    all_z = np.concatenate(z_list, axis=0)
    all_t = np.concatenate(t_list, axis=0)
    all_s = np.concatenate(s_list, axis=0)
    all_hw = np.concatenate(hw_list, axis=0)
    return cKDTree(all_xy), all_xy, all_z, all_t, all_s, all_hw


def _sample_road_z_and_uv(
    pts_xy: np.ndarray,
    tree: cKDTree,
    cl_xy: np.ndarray,
    cl_z: np.ndarray,
    cl_t: np.ndarray,
    cl_s: np.ndarray,
    cl_hw: np.ndarray,
    add_crown: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Sample smooth cross-sectionally level crowned road Z + tangent-aligned road UVs for (N, 2) world XY."""
    k = min(4, len(cl_z))
    dists, idxs = tree.query(pts_xy, k=k)
    if k == 1:
        dists, idxs = dists[:, None], idxs[:, None]

    # Smooth inverse-distance weighted Z across nearest 4 centerline points -> zero steps at intersections!
    w = 1.0 / np.maximum(dists, 0.35) ** 2
    z_base = (w * cl_z[idxs]).sum(axis=1) / w.sum(axis=1)

    i0 = idxs[:, 0]
    dx = pts_xy[:, 0] - cl_xy[i0, 0]
    dy = pts_xy[:, 1] - cl_xy[i0, 1]
    tx = cl_t[i0, 0]
    ty = cl_t[i0, 1]
    along = dx * tx + dy * ty
    lat = -dx * ty + dy * tx

    if add_crown:
        # Authentic civil engineering 3.5 cm parabolic road crown peaking at centerline, 0 at curb!
        hw = np.maximum(3.5, cl_hw[i0])
        frac = np.clip(np.abs(lat) / hw, 0.0, 1.0)
        z_out = z_base + 0.036 * (1.0 - frac * frac)
    else:
        z_out = z_base

    u = (cl_s[i0] + along) / 6.0
    v = lat / 6.0
    uvs = np.column_stack([u, v]).astype(np.float32)
    return z_out, uvs


def _make_empty_dummy_vb(dtype: np.dtype) -> tuple[np.ndarray, np.ndarray]:
    vb = np.zeros(3, dtype=dtype)
    vb["POSITION"] = [(0.0, 0.0, -50.0)] * 3
    vb["NORMAL"] = [(0.0, 0.0, 1.0)] * 3
    if "DIFFUSE" in dtype.names:
        vb["DIFFUSE"] = [DAYLIGHT_AO] * 3
    return vb, np.array([0, 1, 2], dtype=np.uint16)


def _compute_smooth_normals(verts: np.ndarray, faces: np.ndarray) -> np.ndarray:
    nrm = np.zeros_like(verts, dtype=np.float64)
    v0 = verts[faces[:, 0]].astype(np.float64)
    v1 = verts[faces[:, 1]].astype(np.float64)
    v2 = verts[faces[:, 2]].astype(np.float64)
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(nrm, faces[:, 0], fn)
    np.add.at(nrm, faces[:, 1], fn)
    np.add.at(nrm, faces[:, 2], fn)
    lens = np.linalg.norm(nrm, axis=1, keepdims=True)
    bad = lens[:, 0] < 1e-8
    nrm[~bad] /= lens[~bad]
    nrm[bad] = [0.0, 0.0, 1.0]
    return nrm.astype(np.float32)


def _fill_vb_from_arrays(
    dtype: np.dtype,
    pos_local: np.ndarray,
    normals: np.ndarray,
    uvs: np.ndarray,
    colors: np.ndarray,
    tangents: np.ndarray | None = None,
) -> np.ndarray:
    vb = np.zeros(len(pos_local), dtype=dtype)
    vb["POSITION"] = pos_local.astype(np.float32)
    vb["NORMAL"] = normals.astype(np.float32)
    if "DIFFUSE" in dtype.names:
        vb["DIFFUSE"] = colors.astype(np.uint8)
    for nm in dtype.names:
        if nm.startswith("TEXTURE") or nm.startswith("TEXCOORD"):
            vb[nm] = uvs.astype(np.float32)
        elif nm.startswith("TANGENT"):
            if tangents is not None:
                vb[nm] = tangents.astype(np.float32)
            else:
                t = np.zeros((len(pos_local), 4), dtype=np.float32)
                t[:, 0] = 1.0
                t[:, 3] = 1.0
                vb[nm] = t
    return vb


def _assign_geom_buffers(geom, vb: np.ndarray, ib: np.ndarray) -> None:
    if len(vb) == 0 or len(ib) < 3:
        vb, ib = _make_empty_dummy_vb(geom.vb.buffer.dtype)
    # RAGE Gen8 vertex buffers require uint16 indices (<= 65535 verts)
    if len(vb) > 65000:
        max_tri = int(np.searchsorted(ib.reshape(-1, 3).max(axis=1), 65000))
        ib = ib[: max_tri * 3]
        if len(ib) < 3:
            vb, ib = _make_empty_dummy_vb(geom.vb.buffer.dtype)
        else:
            vb = vb[: int(ib.max()) + 1]
    geom.vb.resize(len(vb))
    geom.vb.buffer[:] = vb
    geom.ib.indices = ib.astype(np.uint16)


def build_precision_cad_corridor_for_quadrant(
    cad_idx: PrecisionCADRoadIndex,
    terrain_g,
    asphalt_g,
    sidewalk_g,
    curb_g,
    ex: float,
    ey: float,
    ez: float,
    cws_in_q: list[dict[str, Any]],
) -> dict[str, int]:
    """Replace raw jagged V3.2 asphalt, sidewalk & curb geometries in one quadrant with precision Civil-CAD corridors!"""
    stats = {
        "cad_asphalt_tris": 0,
        "cad_curb_tris": 0,
        "cad_sidewalk_tris": 0,
        "cad_terrain_depressed": 0,
    }
    if terrain_g is None or len(terrain_g.vb.buffer) < 3:
        return stats

    t_buf = terrain_g.vb.buffer.copy()
    t_pos = t_buf["POSITION"].astype(np.float64)
    twx = t_pos[:, 0] + ex
    twy = t_pos[:, 1] + ey
    twz = t_pos[:, 2] + ez
    qx0, qy0 = float(twx.min()), float(twy.min())
    qx1, qy1 = float(twx.max()), float(twy.max())
    quad_box = box(qx0, qy0, qx1, qy1)

    # Query all streets inside quadrant + 45m halo so intersections & curbs across tile borders match 100%!
    halo = 45.0
    segs_local = cad_idx.query_box(qx0 - halo, qy0 - halo, qx1 + halo, qy1 + halo)
    if not segs_local:
        # Cleanly empty any stray asphalt/curb/sidewalk in roadless water/park quadrants
        if asphalt_g is not None:
            _assign_geom_buffers(asphalt_g, *_make_empty_dummy_vb(asphalt_g.vb.buffer.dtype))
        if curb_g is not None:
            _assign_geom_buffers(curb_g, *_make_empty_dummy_vb(curb_g.vb.buffer.dtype))
        if sidewalk_g is not None:
            _assign_geom_buffers(sidewalk_g, *_make_empty_dummy_vb(sidewalk_g.vb.buffer.dtype))
        return stats

    field = _compute_smooth_road_field(segs_local)
    if field is None:
        return stats
    cl_tree, cl_xy, cl_z, cl_t, cl_s, cl_hw = field

    # 1. Build Smooth Morphologically Filleted Road Ribbon Union (r = 3.0m circular-arc intersection corners!)
    halo_box = box(qx0 - halo, qy0 - halo, qx1 + halo, qy1 + halo)
    road_bufs = []
    hwy_bufs = []
    for s in segs_local:
        clipped_l = s["line"].intersection(halo_box)
        if clipped_l.is_empty:
            continue
        rb = clipped_l.buffer(s["half_w"], cap_style="round", join_style="round", quad_segs=10)
        road_bufs.append(rb)
        if not s["has_sw"]:
            hwy_bufs.append(clipped_l.buffer(s["half_w"] + 1.4, cap_style="round", join_style="round", quad_segs=6))

    if not road_bufs:
        return stats

    road_raw = unary_union(road_bufs)
    # Morphological closing: smooth circular 3.0m radius fillets at EVERY street intersection corner!
    road_clean = road_raw.buffer(3.0, quad_segs=10).buffer(-3.0, quad_segs=10)
    if not road_clean.is_valid:
        road_clean = road_clean.buffer(0)

    # Remove microscopic median sliver holes (< 16 m^2) that create ugly noise curbs
    raw_polys = list(road_clean.geoms) if isinstance(road_clean, MultiPolygon) else ([road_clean] if isinstance(road_clean, Polygon) else [])
    cleaned_polys = []
    for p in raw_polys:
        if p.area < 8.0:
            continue
        kept_holes = [ring.coords for ring in p.interiors if Polygon(ring).area >= 16.0]
        cp = Polygon(p.exterior.coords, kept_holes).simplify(0.14, preserve_topology=True)
        if not cp.is_valid:
            cp = cp.buffer(0)
        if not cp.is_empty:
            if isinstance(cp, Polygon):
                cleaned_polys.append(cp)
            elif isinstance(cp, MultiPolygon):
                cleaned_polys.extend([sp for sp in cp.geoms if sp.area >= 8.0])
    if not cleaned_polys:
        return stats
    road_clean = unary_union(cleaned_polys)
    road_prep = prep(road_clean)
    road_boundary = road_clean.boundary

    hwy_union = unary_union(hwy_bufs) if hwy_bufs else None
    hwy_prep = prep(hwy_union) if (hwy_union is not None and not hwy_union.is_empty) else None
    water_union = cad_idx.query_water_union(qx0 - halo, qy0 - halo, qx1 + halo, qy1 + halo)
    water_prep = prep(water_union) if (water_union is not None and not water_union.is_empty) else None

    cw_tree = cKDTree(np.array([(c["x"], c["y"]) for c in cws_in_q], dtype=np.float64)) if cws_in_q else None

    # =========================================================================
    # 2. PRECISION CROWNED ROAD ASPHALT MESH (`asphalt_g`, tangent-aligned UVs + gutter AO!)
    # =========================================================================
    if asphalt_g is not None:
        road_q = road_clean.intersection(quad_box)
        a_verts_list, a_faces_list = [], []
        v_off = 0
        if not road_q.is_empty:
            # Subdivide in 22m cells so long hills conform smoothly without long sliver triangles
            minx, miny, maxx, maxy = road_q.bounds
            step = 22.0
            gx = math.floor(minx / step) * step
            while gx < maxx:
                gy = math.floor(miny / step) * step
                while gy < maxy:
                    sub = road_q.intersection(box(gx, gy, gx + step, gy + step))
                    if not sub.is_empty:
                        spolys = list(sub.geoms) if isinstance(sub, MultiPolygon) else ([sub] if isinstance(sub, Polygon) else [])
                        for sp in spolys:
                            if sp.area < 0.15:
                                continue
                            try:
                                seg_p = segmentize(sp, 4.5)
                                tris_gc = constrained_delaunay_triangles(seg_p)
                            except Exception:
                                continue
                            tri_pts: list[tuple[float, float]] = []
                            tri_idx: list[tuple[int, int, int]] = []
                            pt_map: dict[tuple[int, int], int] = {}
                            for tri in getattr(tris_gc, "geoms", []):
                                if not isinstance(tri, Polygon):
                                    continue
                                coords = list(tri.exterior.coords)
                                if len(coords) < 4:
                                    continue
                                p0, p1, p2 = coords[0], coords[1], coords[2]
                                cross = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
                                if abs(cross) < 1e-4:
                                    continue
                                if cross < 0.0:
                                    p1, p2 = p2, p1
                                idxs = []
                                for px, py in (p0, p1, p2):
                                    key = (int(round(px * 100.0)), int(round(py * 100.0)))
                                    ii = pt_map.get(key)
                                    if ii is None:
                                        ii = len(tri_pts)
                                        pt_map[key] = ii
                                        tri_pts.append((px, py))
                                    idxs.append(ii)
                                tri_idx.append((idxs[0], idxs[1], idxs[2]))
                            if tri_idx:
                                xy = np.array(tri_pts, dtype=np.float64)
                                a_verts_list.append(xy)
                                a_faces_list.append(np.array(tri_idx, dtype=np.int32) + v_off)
                                v_off += len(xy)
                    gy += step
                gx += step

        if a_verts_list:
            a_xy = np.concatenate(a_verts_list, axis=0)
            a_faces = np.concatenate(a_faces_list, axis=0)
            a_z, a_uv = _sample_road_z_and_uv(a_xy, cl_tree, cl_xy, cl_z, cl_t, cl_s, cl_hw, add_crown=True)
            a_pos_loc = np.column_stack([a_xy[:, 0] - ex, a_xy[:, 1] - ey, a_z - ez]).astype(np.float32)
            a_nrm = _compute_smooth_normals(a_pos_loc, a_faces)
            # Bake subtle Rockstar curb-gutter AO crease near boundary!
            a_col = np.empty((len(a_xy), 4), dtype=np.uint8)
            a_col[:] = DAYLIGHT_AO
            # Fast boundary distance via road boundary vertices KDTree
            b_pts = []
            for p in cleaned_polys:
                b_pts.extend(list(p.exterior.coords))
                for ir in p.interiors:
                    b_pts.extend(list(ir.coords))
            if b_pts:
                b_tree = cKDTree(np.array(b_pts, dtype=np.float64))
                db, _ = b_tree.query(a_xy)
                near_b = db < 1.35
                if np.any(near_b):
                    t_ao = np.clip(db[near_b] / 1.35, 0.0, 1.0)
                    m_ao = 0.78 + 0.22 * (t_ao * t_ao * (3.0 - 2.0 * t_ao))
                    a_col[near_b, 0] = np.clip(np.round(DAYLIGHT_AO[0] * m_ao), 60, 245).astype(np.uint8)
                    a_col[near_b, 2] = np.clip(np.round(DAYLIGHT_AO[2] * m_ao), 55, 240).astype(np.uint8)
            a_vb = _fill_vb_from_arrays(asphalt_g.vb.buffer.dtype, a_pos_loc, a_nrm, a_uv, a_col)
            _assign_geom_buffers(asphalt_g, a_vb, a_faces.reshape(-1))
            stats["cad_asphalt_tris"] = len(a_faces)
        else:
            _assign_geom_buffers(asphalt_g, *_make_empty_dummy_vb(asphalt_g.vb.buffer.dtype))

    # =========================================================================
    # 3. TRUE 3D BEVELED NYC GRANITE CURBSTONE + STRAIGHT EXPANSION-JOINT SIDEWALK!
    # =========================================================================
    # Build terrain DEM sampler fallback for sidewalk rear toe blending
    t_tree_w = cKDTree(np.column_stack([twx, twy]))

    curb_pos_l, curb_nrm_l, curb_uv_l, curb_col_l, curb_f_l = [], [], [], [], []
    sw_pos_l, sw_nrm_l, sw_uv_l, sw_col_l, sw_f_l = [], [], [], [], []
    c_voff = 0
    s_voff = 0

    # Collect all clean rings of road_clean (exterior = CCW so right-hand normal points OUTWARD into sidewalk;
    # interior island hole = CW so right-hand normal points INWARD into the island median!)
    rings_to_sweep: list[tuple[list[tuple[float, float]], bool]] = []
    for p in cleaned_polys:
        ext_r = list(p.exterior.coords)
        if _signed_area_2d(ext_r) < 0.0:
            ext_r.reverse()
        rings_to_sweep.append((_resample_ring(ext_r, step_straight=6.0, step_curve=1.75), False))
        for ir in p.interiors:
            ir_r = list(ir.coords)
            if _signed_area_2d(ir_r) > 0.0:
                ir_r.reverse()
            rings_to_sweep.append((_resample_ring(ir_r, step_straight=5.5, step_curve=1.70), True))

    col_gutter = _scale_ao(0.75)
    col_curb_toe = _scale_ao(0.69)
    col_curb_face = _scale_ao(0.98)
    col_curb_top = _scale_ao(0.95)
    col_sw_inner = _scale_ao(0.95)
    col_sw_outer = _scale_ao(0.98)
    col_sw_skirt = _scale_ao(0.80)

    SW_WIDTH_M = 2.46  # Standard NYC 8-foot concrete sidewalk (1.524m + 0.94m verge/tree-pit margin)
    SW_UV_PERIOD = 3.048  # 2 NYC 5-foot (1.524m) concrete flags per [0..1] UV tile!
    CURB_UV_PERIOD = 3.60  # 2 NYC 1.80m dressed granite curbstone blocks per [0..1] UV tile!

    for ring, is_island in rings_to_sweep:
        if len(ring) < 4:
            continue
        pts = np.array(ring[:-1], dtype=np.float64)
        n = len(pts)

        # Compute smooth miter-clamped outward normals (right-hand of CCW ring = (dy, -dx)!)
        nxt = np.roll(pts, -1, axis=0)
        prv = np.roll(pts, 1, axis=0)
        e_fwd = nxt - pts
        e_bwd = pts - prv
        l_fwd = np.maximum(1e-6, np.hypot(e_fwd[:, 0], e_fwd[:, 1]))
        l_bwd = np.maximum(1e-6, np.hypot(e_bwd[:, 0], e_bwd[:, 1]))
        t_fwd = e_fwd / l_fwd[:, None]
        t_bwd = e_bwd / l_bwd[:, None]
        # Right-hand outward normals of each edge
        n_fwd = np.column_stack([t_fwd[:, 1], -t_fwd[:, 0]])
        n_bwd = np.column_stack([t_bwd[:, 1], -t_bwd[:, 0]])
        n_avg = n_fwd + n_bwd
        ln = np.hypot(n_avg[:, 0], n_avg[:, 1])
        bad_n = ln < 1e-4
        n_avg[bad_n] = n_fwd[bad_n]
        ln[bad_n] = 1.0
        n_unit = n_avg / ln[:, None]
        # Miter factor clamped safely to 1.30 so corners never spike!
        dot_m = np.clip((n_unit * n_fwd).sum(axis=1), 0.77, 1.0)
        miter = 1.0 / dot_m  # in [1.0, 1.30]
        n_off = n_unit * miter[:, None]

        # Cumulative arc length along the ring for seamless continuous UVs!
        seg_lens = l_fwd
        s_cum = np.concatenate([[0.0], np.cumsum(seg_lens)])

        # Sample road Z at every ring vertex (level with street edge!)
        z_edge, _ = _sample_road_z_and_uv(pts, cl_tree, cl_xy, cl_z, cl_t, cl_s, cl_hw, add_crown=False)

        # Compute exact NYC curb height: 0.145m standard, ramping smoothly to 0.025m ADA ramp at crosswalks!
        curb_h = np.full(n, 0.145, dtype=np.float64)
        if cw_tree is not None:
            dcw, _ = cw_tree.query(pts)
            ramp_t = np.clip((dcw - 1.35) / 1.90, 0.0, 1.0)
            curb_h = 0.025 + 0.120 * ramp_t

        # Determine which segments of this ring belong to this quadrant (midpoint inside quad_box, not highway, not water!)
        mids = 0.5 * (pts + nxt)
        seg_active = np.zeros(n, dtype=bool)
        for i in range(n):
            mx, my = float(mids[i, 0]), float(mids[i, 1])
            if not (qx0 <= mx < qx1 and qy0 <= my < qy1):
                continue
            mp_pt = Point(mx, my)
            if hwy_prep is not None and hwy_prep.contains(mp_pt):
                continue
            if water_prep is not None and water_prep.contains(mp_pt):
                continue
            # Also confirm slight outward probe (+0.35m) isn't inside another road or water
            ox_p = mx + float(n_fwd[i, 0]) * 0.35
            oy_p = my + float(n_fwd[i, 1]) * 0.35
            op_pt = Point(ox_p, oy_p)
            if road_prep.contains(op_pt):
                continue
            if water_prep is not None and water_prep.contains(op_pt):
                continue
            seg_active[i] = True

        if not np.any(seg_active):
            continue

        # Compute per-vertex safe sidewalk width (clamp cleanly if another street or water is closer than 2.65m!)
        sw_w = np.full(n, SW_WIDTH_M if not is_island else 1.45, dtype=np.float64)
        for i in range(n):
            if not (seg_active[i] or seg_active[(i - 1) % n]):
                continue
            # Probe at 2.65m and 1.45m outward; pull back cleanly so sidewalks NEVER cross into an adjacent road!
            for test_w in (sw_w[i], 1.65, 0.95):
                px_t = float(pts[i, 0] + n_off[i, 0] * (0.19 + test_w))
                py_t = float(pts[i, 1] + n_off[i, 1] * (0.19 + test_w))
                tp = Point(px_t, py_t)
                if not road_prep.contains(tp) and (water_prep is None or not water_prep.contains(tp)):
                    sw_w[i] = test_w
                    break
            else:
                sw_w[i] = 0.35

        # Query local terrain Z at outer sidewalk edge for clean rear blending skirt
        outer_xy = pts + n_off * (0.19 + sw_w[:, None] + 0.32)
        _, it_out = t_tree_w.query(outer_xy)
        z_terr_out = twz[it_out]

        # Extract contiguous runs of active segments so strips have clean start/end UVs and zero wrap glitches!
        i = 0
        while i < n:
            if not seg_active[i]:
                i += 1
                continue
            run_start = i
            while i < n and seg_active[i]:
                i += 1
            run_end = i  # active segments are [run_start .. run_end - 1], vertices [run_start .. run_end] (mod n)
            n_segs = run_end - run_start
            n_verts_run = n_segs + 1
            v_indices = [k % n for k in range(run_start, run_end + 1)]
            # Cumulative s along run (handle wrap smoothly)
            s_run = np.empty(n_verts_run, dtype=np.float64)
            s_run[0] = s_cum[run_start]
            for rj in range(n_segs):
                s_run[rj + 1] = s_run[rj] + seg_lens[(run_start + rj) % n]

            r_pts = pts[v_indices]
            r_noff = n_off[v_indices]
            r_nunit = n_unit[v_indices]
            r_z = z_edge[v_indices]
            r_ch = curb_h[v_indices]
            r_sw = sw_w[v_indices]
            r_zt = z_terr_out[v_indices]

            # --- Emit 3D Beveled Granite Curb + Gutter (4 profile stations -> 3 quad strips = 6 tris/seg) ---
            if curb_g is not None:
                c_p0 = np.column_stack([r_pts[:, 0] - r_noff[:, 0] * 0.14 - ex, r_pts[:, 1] - r_noff[:, 1] * 0.14 - ey, r_z - 0.015 - ez])
                c_p1 = np.column_stack([r_pts[:, 0] - ex, r_pts[:, 1] - ey, r_z - 0.004 - ez])
                c_p2 = np.column_stack([r_pts[:, 0] + r_noff[:, 0] * 0.055 - ex, r_pts[:, 1] + r_noff[:, 1] * 0.055 - ey, r_z + r_ch - ez])
                c_p3 = np.column_stack([r_pts[:, 0] + r_noff[:, 0] * 0.19 - ex, r_pts[:, 1] + r_noff[:, 1] * 0.19 - ey, r_z + r_ch - ez])

                # Analytic crisp normals: gutter up, curb bevel facing inward+up toward road, top facing straight up!
                n_up = np.tile([0.0, 0.0, 1.0], (n_verts_run, 1))
                n_face = np.column_stack([-r_nunit[:, 0] * 0.88, -r_nunit[:, 1] * 0.88, np.full(n_verts_run, 0.475)])
                n_top = np.column_stack([-r_nunit[:, 0] * 0.15, -r_nunit[:, 1] * 0.15, np.full(n_verts_run, 0.988)])

                u_c = s_run / CURB_UV_PERIOD
                uv0 = np.column_stack([u_c, np.full(n_verts_run, 0.00)])
                uv1 = np.column_stack([u_c, np.full(n_verts_run, 0.27)])
                uv2 = np.column_stack([u_c, np.full(n_verts_run, 0.72)])
                uv3 = np.column_stack([u_c, np.full(n_verts_run, 1.00)])

                c_pos_run = np.empty((n_verts_run * 4, 3), dtype=np.float32)
                c_nrm_run = np.empty((n_verts_run * 4, 3), dtype=np.float32)
                c_uv_run = np.empty((n_verts_run * 4, 2), dtype=np.float32)
                c_col_run = np.empty((n_verts_run * 4, 4), dtype=np.uint8)
                for st_i, (pp, nn, uu, cc) in enumerate([
                    (c_p0, n_up, uv0, col_gutter),
                    (c_p1, n_face, uv1, col_curb_toe),
                    (c_p2, n_face, uv2, col_curb_face),
                    (c_p3, n_top, uv3, col_curb_top),
                ]):
                    c_pos_run[st_i::4] = pp.astype(np.float32)
                    c_nrm_run[st_i::4] = nn.astype(np.float32)
                    c_uv_run[st_i::4] = uu.astype(np.float32)
                    c_col_run[st_i::4] = cc

                # Winding check: stepping along ring (+tangent) with outward normal = right-hand ->
                # (b0, b1, b0_next) has cross = (outward) x (tangent) = +Z UPWARD!
                f_run = []
                for rj in range(n_segs):
                    b_cur = c_voff + rj * 4
                    b_nxt = c_voff + (rj + 1) * 4
                    for st_i in range(3):
                        i00, i01 = b_cur + st_i, b_cur + st_i + 1
                        i10, i11 = b_nxt + st_i, b_nxt + st_i + 1
                        # Ensure CCW (+Z) upward facing: (i01 - i00) is +outward, (i10 - i00) is +tangent
                        # outward x tangent = +Z (since outward = (ty, -tx) -> outward x tangent = ty*ty - (-tx)*tx = +1!)
                        f_run.append((i00, i01, i11))
                        f_run.append((i00, i11, i10))
                curb_pos_l.append(c_pos_run)
                curb_nrm_l.append(c_nrm_run)
                curb_uv_l.append(c_uv_run)
                curb_col_l.append(c_col_run)
                curb_f_l.append(np.array(f_run, dtype=np.int32))
                c_voff += len(c_pos_run)

            # --- Emit Precision Straight NYC Concrete Sidewalk + Rear Blending Toe Skirt! ---
            if sidewalk_g is not None:
                z_sw_in = r_z + r_ch
                # Authentic NYC +2% cross-slope draining gently toward the street curb!
                z_sw_out = z_sw_in + np.clip(r_sw * 0.018, 0.015, 0.050)
                # Clean rear toe skirt tucking smoothly into adjacent yard terrain (ZERO floating edges on hills!)
                z_sw_toe = np.minimum(z_sw_out - 0.06, np.maximum(z_sw_out - 0.65, r_zt - 0.08))

                s_p0 = np.column_stack([r_pts[:, 0] + r_noff[:, 0] * 0.19 - ex, r_pts[:, 1] + r_noff[:, 1] * 0.19 - ey, z_sw_in - ez])
                s_p1 = np.column_stack([r_pts[:, 0] + r_noff[:, 0] * (0.19 + r_sw) - ex, r_pts[:, 1] + r_noff[:, 1] * (0.19 + r_sw) - ey, z_sw_out - ez])
                s_p2 = np.column_stack([r_pts[:, 0] + r_noff[:, 0] * (0.19 + r_sw + 0.34) - ex, r_pts[:, 1] + r_noff[:, 1] * (0.19 + r_sw + 0.34) - ey, z_sw_toe - ez])

                n_up = np.tile([0.0, 0.0, 1.0], (n_verts_run, 1))
                n_sk = np.column_stack([r_nunit[:, 0] * 0.70, r_nunit[:, 1] * 0.70, np.full(n_verts_run, 0.714)])

                # Exact NYC 5ft (1.524m) expansion-joint tangent-aligned UVs!
                u_s = s_run / SW_UV_PERIOD
                uv_s0 = np.column_stack([u_s, np.zeros(n_verts_run)])
                uv_s1 = np.column_stack([u_s, r_sw / SW_UV_PERIOD])
                uv_s2 = np.column_stack([u_s, (r_sw + 0.34) / SW_UV_PERIOD])

                s_pos_run = np.empty((n_verts_run * 3, 3), dtype=np.float32)
                s_nrm_run = np.empty((n_verts_run * 3, 3), dtype=np.float32)
                s_uv_run = np.empty((n_verts_run * 3, 2), dtype=np.float32)
                s_col_run = np.empty((n_verts_run * 3, 4), dtype=np.uint8)
                for st_i, (pp, nn, uu, cc) in enumerate([
                    (s_p0, n_up, uv_s0, col_sw_inner),
                    (s_p1, n_up, uv_s1, col_sw_outer),
                    (s_p2, n_sk, uv_s2, col_sw_skirt),
                ]):
                    s_pos_run[st_i::3] = pp.astype(np.float32)
                    s_nrm_run[st_i::3] = nn.astype(np.float32)
                    s_uv_run[st_i::3] = uu.astype(np.float32)
                    s_col_run[st_i::3] = cc

                sf_run = []
                for rj in range(n_segs):
                    b_cur = s_voff + rj * 3
                    b_nxt = s_voff + (rj + 1) * 3
                    for st_i in range(2):
                        i00, i01 = b_cur + st_i, b_cur + st_i + 1
                        i10, i11 = b_nxt + st_i, b_nxt + st_i + 1
                        sf_run.append((i00, i01, i11))
                        sf_run.append((i00, i11, i10))
                sw_pos_l.append(s_pos_run)
                sw_nrm_l.append(s_nrm_run)
                sw_uv_l.append(s_uv_run)
                sw_col_l.append(s_col_run)
                sw_f_l.append(np.array(sf_run, dtype=np.int32))
                s_voff += len(s_pos_run)

    if curb_g is not None:
        if curb_pos_l:
            c_pos = np.concatenate(curb_pos_l, axis=0)
            c_nrm = np.concatenate(curb_nrm_l, axis=0)
            c_uv = np.concatenate(curb_uv_l, axis=0)
            c_col = np.concatenate(curb_col_l, axis=0)
            c_f = np.concatenate(curb_f_l, axis=0)
            c_vb = _fill_vb_from_arrays(curb_g.vb.buffer.dtype, c_pos, c_nrm, c_uv, c_col)
            _assign_geom_buffers(curb_g, c_vb, c_f.reshape(-1))
            stats["cad_curb_tris"] = len(c_f)
        else:
            _assign_geom_buffers(curb_g, *_make_empty_dummy_vb(curb_g.vb.buffer.dtype))

    if sidewalk_g is not None:
        if sw_pos_l:
            s_pos = np.concatenate(sw_pos_l, axis=0)
            s_nrm = np.concatenate(sw_nrm_l, axis=0)
            s_uv = np.concatenate(sw_uv_l, axis=0)
            s_col = np.concatenate(sw_col_l, axis=0)
            s_f = np.concatenate(sw_f_l, axis=0)
            s_vb = _fill_vb_from_arrays(sidewalk_g.vb.buffer.dtype, s_pos, s_nrm, s_uv, s_col)
            _assign_geom_buffers(sidewalk_g, s_vb, s_f.reshape(-1))
            stats["cad_sidewalk_tris"] = len(s_f)
        else:
            _assign_geom_buffers(sidewalk_g, *_make_empty_dummy_vb(sidewalk_g.vb.buffer.dtype))

    # =========================================================================
    # 4. CIVIL-ENGINEERED ROADSIDE TERRAIN GRADING (ZERO HILLSIDE CLIPPING, ZERO GRASS BLEED!)
    # =========================================================================
    # Because terrain vertices sit on a 4m grid, any terrain vertex within 2.8m of road_clean MUST be
    # depressed -0.50m, AND vertices in the 2.8m..6.5m transition apron MUST grade smoothly from
    # sidewalk outer elevation (`z_road + 0.14`) into natural LiDAR DEM so uphill triangles NEVER
    # slice diagonally across concrete sidewalks!
    corridor_inner = road_clean.buffer(2.85, quad_segs=6)
    corridor_inner_prep = prep(corridor_inner)
    corridor_apron = road_clean.buffer(6.80, quad_segs=6)
    corridor_apron_prep = prep(corridor_apron)
    # Fast distance to curb boundary using dense boundary vertex sample KDTree
    rb_pts = []
    for p in cleaned_polys:
        rp = segmentize(p.exterior, 2.0)
        rb_pts.extend(list(rp.coords))
        for ir in p.interiors:
            rb_pts.extend(list(segmentize(ir, 2.0).coords))
    rb_tree = cKDTree(np.array(rb_pts, dtype=np.float64)) if rb_pts else None

    t_xy = np.column_stack([twx, twy])
    d_cl, _ = cl_tree.query(t_xy)
    near_road = d_cl < 28.0
    dep_cnt = 0
    if np.any(near_road):
        cand_idxs = np.nonzero(near_road)[0]
        in_inner = []
        in_apron = []
        out_far = []
        for vi in cand_idxs:
            pt = Point(float(twx[vi]), float(twy[vi]))
            if corridor_inner_prep.contains(pt):
                in_inner.append(vi)
            elif water_prep is None or not water_prep.contains(pt):
                if corridor_apron_prep.contains(pt):
                    in_apron.append(vi)
                else:
                    out_far.append(vi)
        if in_inner:
            in_arr = np.array(in_inner, dtype=np.int32)
            rz_under, _ = _sample_road_z_and_uv(t_xy[in_arr], cl_tree, cl_xy, cl_z, cl_t, cl_s, cl_hw, add_crown=False)
            new_tz = np.minimum(twz[in_arr], rz_under - 0.50)
            t_buf["POSITION"][in_arr, 2] = (new_tz - ez).astype(np.float32)
            dep_cnt = len(in_arr)
        if in_apron and rb_tree is not None:
            ap_arr = np.array(in_apron, dtype=np.int32)
            rz_ap, _ = _sample_road_z_and_uv(t_xy[ap_arr], cl_tree, cl_xy, cl_z, cl_t, cl_s, cl_hw, add_crown=False)
            d_curb, _ = rb_tree.query(t_xy[ap_arr])
            # Smoothstep from flush sidewalk rear edge (d=2.85 -> z=rz+0.12) to natural LiDAR DEM at d=6.80!
            t_blend = np.clip((d_curb - 2.85) / 3.95, 0.0, 1.0)
            s_blend = t_blend * t_blend * (3.0 - 2.0 * t_blend)
            z_sw_ref = rz_ap + 0.12
            for k_i, vi in enumerate(ap_arr):
                z_dem = _dem_z_fm(float(twx[vi]), float(twy[vi]))
                z_nat = z_dem if z_dem is not None else float(twz[vi])
                z_graded = (1.0 - float(s_blend[k_i])) * float(z_sw_ref[k_i]) + float(s_blend[k_i]) * z_nat
                t_buf["POSITION"][vi, 2] = np.float32(z_graded - ez)
        if out_far:
            # Restore any old V3.2 depressed trench outside the apron cleanly back up to natural LiDAR DEM!
            for vi in out_far:
                z_dem = _dem_z_fm(float(twx[vi]), float(twy[vi]))
                if z_dem is not None and twz[vi] < z_dem - 0.14:
                    t_buf["POSITION"][vi, 2] = np.float32(z_dem - ez)
        terrain_g.vb.buffer[:] = t_buf
    stats["cad_terrain_depressed"] = dep_cnt
    return stats
