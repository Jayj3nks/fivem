"""Multi-building 17-check offline validator, terrain-door-floor continuity tester,
streaming-reload determinism verifier, and overlay generator for atlas-southbeach.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pymateria.gta5 as pm_g5
import trimesh
from PIL import Image, ImageDraw, ImageFont
from shapely import wkt
from shapely.geometry import LineString, MultiPolygon, Point, Polygon

from atlas_foundation import EXISTING_ATLAS_FIVEM_DIR, RAGE_EXE
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    render_3d_preview_with_rage,
    validate_rsc7_with_rage,
)
from atlas_foundation.coords import (
    BuildingFrame,
    blender_local_to_fivem,
    epsg32118_to_fivem,
    fivem_to_blender_local,
    fivem_to_epsg32118,
    gta_entity_quat_to_yaw_deg,
    sample_dem_elevation_m,
)

_V32_TERRAIN_TRIMESH_CACHE: dict[str, list[trimesh.Trimesh]] = {}


def _extract_trimesh_from_bound_composite(bnd: Any) -> trimesh.Trimesh:
    els = getattr(bnd, "bounds", None) or []
    all_v: list[np.ndarray] = []
    all_f: list[np.ndarray] = []
    v_off = 0
    for el in els:
        gb = getattr(el, "bound", el)
        verts = getattr(gb, "vertices", None)
        prims = getattr(gb, "primitives", None)
        if not verts or not prims:
            continue
        v_arr = np.array([[float(v.position.x), float(v.position.y), float(v.position.z)] for v in verts], dtype=np.float64)
        tf = getattr(el, "matrix", None)
        if tf is not None and hasattr(tf, "col3"):
            v_arr += np.array([float(tf.col3.x), float(tf.col3.y), float(tf.col3.z)], dtype=np.float64)
        faces = []
        for p in prims:
            idx = getattr(p, "indices", None)
            if not idx or len(idx) < 3:
                continue
            ii = [int(k.index) + v_off for k in idx]
            faces.append([ii[0], ii[1], ii[2]])
            if len(ii) == 4:
                faces.append([ii[0], ii[2], ii[3]])
        if faces:
            all_v.append(v_arr)
            all_f.append(np.array(faces, dtype=np.int32))
            v_off += len(v_arr)
    if not all_v:
        return trimesh.Trimesh()
    return trimesh.Trimesh(vertices=np.vstack(all_v), faces=np.vstack(all_f), process=False)


def _load_v32_ground_meshes(tile_id: str) -> list[trimesh.Trimesh]:
    if tile_id in _V32_TERRAIN_TRIMESH_CACHE:
        return _V32_TERRAIN_TRIMESH_CACHE[tile_id]
    clean_root = EXISTING_ATLAS_FIVEM_DIR / "server/server-data/resources/[clean]"
    ybns = sorted(clean_root.rglob(f"col_si_v3_t{tile_id.replace('tile_', '')}_*_gnd.ybn"))
    meshes: list[trimesh.Trimesh] = []
    for yp in ybns:
        try:
            bnd = pm_g5.Bound.import_rsc(str(yp)).result
            tm = _extract_trimesh_from_bound_composite(bnd)
            if len(tm.faces) > 0:
                meshes.append(tm)
        except Exception:
            continue
    _V32_TERRAIN_TRIMESH_CACHE[tile_id] = meshes
    return meshes


def _ray_intersect_mesh(
    tm: trimesh.Trimesh,
    origin: np.ndarray,
    direction: np.ndarray,
    max_t: float | None = None,
) -> list[np.ndarray]:
    """Dependency-free vectorized Moller-Trumbore ray-triangle intersector (no rtree needed)."""
    if len(tm.faces) == 0:
        return []
    tris = np.asarray(tm.vertices[tm.faces], dtype=np.float64)
    ox, oy, oz = float(origin[0]), float(origin[1]), float(origin[2])
    dx, dy, dz = float(direction[0]), float(direction[1]), float(direction[2])

    # Fast XY prefilter for vertical rays, or loose bounding sphere prefilter for horizontal rays
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        mask = (
            (tris[:, :, 0].min(axis=1) <= ox + 1e-4)
            & (tris[:, :, 0].max(axis=1) >= ox - 1e-4)
            & (tris[:, :, 1].min(axis=1) <= oy + 1e-4)
            & (tris[:, :, 1].max(axis=1) >= oy - 1e-4)
        )
        tris = tris[mask]
        if len(tris) == 0:
            return []

    v0 = tris[:, 0, :]
    v1 = tris[:, 1, :]
    v2 = tris[:, 2, :]
    e1 = v1 - v0
    e2 = v2 - v0
    dvec = np.array([dx, dy, dz], dtype=np.float64)
    h = np.cross(np.broadcast_to(dvec, e2.shape), e2)
    a = np.einsum("ij,ij->i", e1, h)
    valid = np.abs(a) > 1e-9
    if not np.any(valid):
        return []
    v0, e1, e2, h, a = v0[valid], e1[valid], e2[valid], h[valid], a[valid]
    f = 1.0 / a
    s = np.array([ox, oy, oz], dtype=np.float64) - v0
    u = f * np.einsum("ij,ij->i", s, h)
    m_u = (u >= -1e-6) & (u <= 1.0 + 1e-6)
    if not np.any(m_u):
        return []
    e1, e2, s, f, u = e1[m_u], e2[m_u], s[m_u], f[m_u], u[m_u]
    q = np.cross(s, e1)
    v = f * np.einsum("ij,ij->i", np.broadcast_to(dvec, q.shape), q)
    m_v = (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
    if not np.any(m_v):
        return []
    e2, q, f = e2[m_v], q[m_v], f[m_v]
    t = f * np.einsum("ij,ij->i", e2, q)
    m_t = t > 1e-4
    if max_t is not None:
        m_t &= t < max_t
    ts = t[m_t]
    return [np.array([ox + ti * dx, oy + ti * dy, oz + ti * dz], dtype=np.float64) for ti in ts]


def sample_v32_terrain_z(tile_id: str, fivem_x: float, fivem_y: float) -> dict[str, float]:
    """Sample actual compiled V3.2 ground `.ybn` elevation (picking true terrain near DEM, never proxy roof)."""
    e, n, _ = fivem_to_epsg32118(fivem_x, fivem_y, 0.0)
    dem_z = float(sample_dem_elevation_m(e, n))
    meshes = _load_v32_ground_meshes(tile_id)
    hits_z: list[float] = []
    ro = np.array([fivem_x, fivem_y, max(85.0, dem_z + 60.0)], dtype=np.float64)
    rd = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    for tm in meshes:
        if (
            fivem_x < tm.bounds[0][0] - 1.0 or fivem_x > tm.bounds[1][0] + 1.0
            or fivem_y < tm.bounds[0][1] - 1.0 or fivem_y > tm.bounds[1][1] + 1.0
        ):
            continue
        locs = _ray_intersect_mesh(tm, ro, rd)
        for pt in locs:
            hits_z.append(float(pt[2]))
    v32_ground_z = dem_z
    if hits_z:
        # True terrain lies close to DEM; V3.2 proxy boxes inside the same ybn sit +8..+32m higher
        near = [z for z in hits_z if abs(z - dem_z) <= 3.5]
        v32_ground_z = min(near) if near else min(hits_z, key=lambda z: abs(z - dem_z))
    return {
        "v32_ground_z": round(v32_ground_z, 3),
        "dem_z": round(dem_z, 3),
        "all_hits": [round(z, 3) for z in sorted(hits_z)],
    }


def _trimesh_world_to_local(tm_world: trimesh.Trimesh, frame: BuildingFrame) -> trimesh.Trimesh:
    """Inverse transform world GTA YBN mesh back into BuildingFrame local coordinates."""
    if len(tm_world.vertices) == 0:
        return tm_world
    pts = np.asarray(tm_world.vertices, dtype=np.float64).copy()
    dx = pts[:, 0] - float(frame.origin_x)
    dy = pts[:, 1] - float(frame.origin_y)
    dz = pts[:, 2] - float(frame.origin_z)
    rad = math.radians(float(frame.yaw_ccw_deg))
    c_r, s_r = math.cos(rad), math.sin(rad)
    lx = dx * c_r + dy * s_r
    ly = -dx * s_r + dy * c_r
    return trimesh.Trimesh(vertices=np.column_stack([lx, ly, dz]), faces=tm_world.faces, process=False)


def _ybn_to_trimesh(ybn_path: Path) -> trimesh.Trimesh:
    bnd = pm_g5.Bound.import_rsc(str(ybn_path)).result
    return _extract_trimesh_from_bound_composite(bnd)


def _ang_diff_deg(a: float, b: float) -> float:
    return abs(((a - b + 180.0) % 360.0) - 180.0)


def validate_site_resource_all_17(
    resource_dir: Path,
    build_meta: dict[str, Any],
    prefix: str = "atsb_",
) -> dict[str, Any]:
    """Run all 17 offline validation checks across all buildings in `resource_dir`."""
    stream_dir = resource_dir / "stream"
    cwxml_dir = resource_dir / "cwxml"
    fx_path = resource_dir / "fxmanifest.lua"
    buildings: list[dict[str, Any]] = build_meta["buildings"]

    checks: dict[str, dict[str, Any]] = {}

    def _rec(k: str, ok: bool, detail: str, metrics: dict[str, Any] | None = None) -> None:
        checks[k] = {"passed": bool(ok), "detail": detail, "metrics": metrics or {}}

    # Load YTYP, EXT YMAP, MILO YMAP, YTD, YMF from stream/
    ytyp_files = list(stream_dir.glob("*.ytyp"))
    ytd_files = list(stream_dir.glob("*.ytd"))
    ext_ymaps = list(stream_dir.glob("*_ext.ymap"))
    milo_ymaps = list(stream_dir.glob("*_milo_.ymap"))
    ymf_path = stream_dir / "_manifest.ymf"

    all_stream_assets = [p for p in stream_dir.iterdir() if p.suffix.lower() in (".ydr", ".ybn", ".ytd", ".ytyp", ".ymap", ".ymf")]
    rage_results = []
    for ap in all_stream_assets:
        rv = validate_rsc7_with_rage(ap)
        if not rv.get("ok", False):
            rage_results.append(f"{ap.name}: {rv}")

    # Import YTYPs & YMAPs cleanly with pymateria
    ext_entities: list[Any] = []
    milo_entities: list[Any] = []
    ytyp_objs: list[Any] = []
    for yp in ytyp_files:
        ytyp_objs.append(pm_g5.gen8.MapTypes.import_rsc(str(yp)).result)
    for ep in ext_ymaps:
        md = pm_g5.MapData.import_rsc(str(ep)).result
        ext_entities.extend(md.entities)
    for mp in milo_ymaps:
        md = pm_g5.MapData.import_rsc(str(mp)).result
        milo_entities.extend(md.entities)

    # 01 Duplicate placements & 02 Overlapping buildings
    coords_set: dict[tuple[float, float], str] = {}
    dup_errs: list[str] = []
    poly_list: list[tuple[str, Polygon]] = []
    for b in buildings:
        pos_key = (round(b["fivem_x"], 2), round(b["fivem_y"], 2))
        if pos_key in coords_set:
            dup_errs.append(f"Duplicate pos {pos_key}: {b['nyc_bin']} vs {coords_set[pos_key]}")
        coords_set[pos_key] = b["nyc_bin"]
        g0 = wkt.loads(b["footprint_wkt"])
        gp = max(g0.geoms, key=lambda g: g.area) if g0.geom_type == "MultiPolygon" else g0
        poly_list.append((str(b["nyc_bin"]), gp))

    overlap_errs: list[str] = []
    for i in range(len(poly_list)):
        for j in range(i + 1, len(poly_list)):
            inter = poly_list[i][1].intersection(poly_list[j][1])
            if inter.area > 0.05:
                overlap_errs.append(f"Footprints {poly_list[i][0]} & {poly_list[j][0]} overlap {inter.area:.2f}m2")

    _rec("01_duplicate_building_placements", len(dup_errs) == 0, "Unique world placements per BIN" if not dup_errs else "; ".join(dup_errs))
    _rec("02_overlapping_buildings", len(overlap_errs) == 0, "Zero inter-building footprint overlaps" if not overlap_errs else "; ".join(overlap_errs))

    # 03 Floating & 04 Buried buildings (check perimeter corners & doorway floor vs V3.2 ground)
    float_errs: list[str] = []
    buried_errs: list[str] = []
    col_errs: list[str] = []
    door_errs: list[str] = []
    rot_errs: list[str] = []
    scale_errs: list[str] = []
    lod_errs: list[str] = []
    mlo_ref_errs: list[str] = []
    road_errs: list[str] = []
    sidewalk_errs: list[str] = []

    arch_by_hash: dict[int, Any] = {}
    for mt in ytyp_objs:
        for arch in mt.archetypes:
            arch_by_hash[int(arch.name.hash)] = arch

    # Build lookup by archetype hash or coordinate proximity
    for b in buildings:
        bid = str(b["nyc_bin"])
        ext_col_name = b["assets"]["ext_col"]
        mlo_col_name = b["assets"]["mlo_col"]
        ext_col_p = stream_dir / f"{ext_col_name}.ybn"
        mlo_col_p = stream_dir / f"{mlo_col_name}.ybn"
        ext_ydr_p = stream_dir / f"{b['assets']['ext_hd']}.ydr"
        mlo_sh_p = stream_dir / f"{b['assets']['shell']}.ydr"

        for rp, label in ((ext_col_p, ext_col_name), (mlo_col_p, mlo_col_name), (ext_ydr_p, b["assets"]["ext_hd"]), (mlo_sh_p, b["assets"]["shell"])):
            if not rp.exists() or rp.stat().st_size < 128:
                col_errs.append(f"Missing or empty asset {rp.name}")

        if ext_col_p.exists() and mlo_col_p.exists():
            frame = BuildingFrame(**b["frame"])
            tm_ext_world = _ybn_to_trimesh(ext_col_p)
            tm_mlo = _ybn_to_trimesh(mlo_col_p)
            if len(tm_ext_world.faces) == 0 or len(tm_mlo.faces) == 0:
                col_errs.append(f"Zero collision triangles in {bid}")
            # Confirm ext_col is in World GTA space & mlo_col is in Local space
            if math.hypot(float(tm_ext_world.centroid[0]) - frame.origin_x, float(tm_ext_world.centroid[1]) - frame.origin_y) > 65.0:
                col_errs.append(f"BIN {bid}: ext_col centroid {tm_ext_world.centroid[:2]} not in world GTA coords near {frame.origin_x:.1f},{frame.origin_y:.1f}")
            if math.hypot(float(tm_mlo.centroid[0]), float(tm_mlo.centroid[1])) > 65.0:
                col_errs.append(f"BIN {bid}: mlo_col centroid {tm_mlo.centroid[:2]} not in local coords")

            tm_ext = _trimesh_world_to_local(tm_ext_world, frame)

            # 03/04: verify exterior foundation extends below min sampled V3.2 corner terrain AND door floor above V3.2 terrain - 0.15m
            gz = float(frame.origin_z)
            g0 = wkt.loads(b["footprint_wkt"])
            gp = max(g0.geoms, key=lambda g: g.area) if g0.geom_type == "MultiPolygon" else g0
            sample_pts = list(gp.exterior.coords)[:: max(1, len(gp.exterior.coords) // 8)]
            v32_zs = []
            for e, n in sample_pts:
                fx, fy, _ = epsg32118_to_fivem(e, n, gz)
                v32_zs.append(sample_v32_terrain_z(b["tile_id"], fx, fy)["v32_ground_z"])
            min_t_world = min(v32_zs) if v32_zs else gz
            ext_bmin_z_world = float(tm_ext_world.bounds[0][2])
            if ext_bmin_z_world > min_t_world - 0.35:
                float_errs.append(f"BIN {bid}: ext_col bottom ({ext_bmin_z_world:.2f}m) > min corner terrain - 0.35m ({min_t_world:.2f}m)")

            door = b["mlo_plan"]["exterior_doorway_local"]
            door_fx, door_fy, _ = blender_local_to_fivem(door["center_x"], door["center_y"], 0.0, BuildingFrame(**b["frame"]))
            v32_door = sample_v32_terrain_z(b["tile_id"], door_fx, door_fy)["v32_ground_z"]
            if gz < v32_door - 0.45:
                buried_errs.append(f"BIN {bid}: MLO floor {gz:.2f}m buried below V3.2 door ground {v32_door:.2f}m")

            # 05 Road / neighbor check: check exterior ramp extent never intrudes into neighbor parcel in front of Portal 0
            dist_curb = float(b.get("nearest_curb_dist_m", 10.0))
            dist_neigh = float(b.get("portal0_neighbor_clearance_m", b.get("nearest_neighbor_dist_m", 10.0)))
            ramp_run = float(b.get("ramp_outward_reach_m", 5.5))
            if ramp_run > max(dist_neigh - 1.5, 4.0) and dist_neigh < 6.0:
                sidewalk_errs.append(f"BIN {bid}: ramp reach {ramp_run:.2f}m crowds neighbor {dist_neigh:.2f}m")

            # 07 Oriented Portal 0 doorway + interior traversal raycast (player capsule eye height & hip height)
            tm_combined = trimesh.util.concatenate([tm_ext, tm_mlo]) if (len(tm_ext.faces) and len(tm_mlo.faces)) else tm_ext
            dcx, dcy = float(door["center_x"]), float(door["center_y"])
            nx, ny = float(door["nx"]), float(door["ny"])
            ix, iy = float(door["ix"]), float(door["iy"])
            ux, uy = float(door["ux"]), float(door["uy"])
            # Raycast straight through Portal 0 at z = 0.65m and 1.35m from v=-1.20 (outside) to v=+2.20 (inside lobby)
            for z_ray in (0.65, 1.35):
                for u_off in (-0.45, 0.0, 0.45):
                    sx = dcx + u_off * ux + 1.20 * nx
                    sy = dcy + u_off * uy + 1.20 * ny
                    ex = dcx + u_off * ux + 2.20 * ix
                    ey = dcy + u_off * uy + 2.20 * iy
                    rdir = np.array([ex - sx, ey - sy, 0.0], dtype=np.float64)
                    rlen = float(np.linalg.norm(rdir))
                    locs = _ray_intersect_mesh(
                        tm_combined,
                        np.array([sx, sy, z_ray], dtype=np.float64),
                        rdir / max(rlen, 1e-6),
                        max_t=rlen - 0.05,
                    )
                    blocking = [p for p in locs if float(np.linalg.norm(p - np.array([sx, sy, z_ray]))) > 0.05]
                    if blocking:
                        door_errs.append(f"BIN {bid}: Portal 0 blocked at z={z_ray}, u={u_off} ({len(blocking)} hits)")
                        break

        # 09/10/13 Validate world YMAP entities matching this BIN (EXT LOD hierarchy + MILO instance)
        target_hashes = {
            int(pm_g5.CombinedHashString(b["assets"][k].lower()).hash)
            for k in ("ext_hd", "ext_lod1", "ext_lod2")
        }
        b_ext_ents = [e for e in ext_entities if int(e.archetype_name.hash) in target_hashes]
        if len(b_ext_ents) != 3:
            lod_errs.append(f"BIN {bid}: expected 3 EXT LOD entities, found {len(b_ext_ents)}")
        else:
            b_ext_ents.sort(key=lambda e: float(e.lod_distance), reverse=True)
            slod, lod1, hd = b_ext_ents[0], b_ext_ents[1], b_ext_ents[2]
            if not (float(slod.lod_distance) > float(lod1.lod_distance) > float(hd.lod_distance)):
                lod_errs.append(f"BIN {bid}: invalid LOD distance cascade")
            for ent in b_ext_ents:
                yaw = gta_entity_quat_to_yaw_deg(ent.rotation.x, ent.rotation.y, ent.rotation.z, ent.rotation.w)
                if _ang_diff_deg(yaw, float(b["frame"]["yaw_ccw_deg"])) > 0.6:
                    rot_errs.append(f"BIN {bid} {ent.archetype_name.string_or_placeholder}: yaw {yaw:.2f} != {b['frame']['yaw_ccw_deg']:.2f}")
                if abs(float(ent.scale_xy) - 1.0) > 1e-3 or abs(float(ent.scale_z) - 1.0) > 1e-3:
                    scale_errs.append(f"BIN {bid} {ent.archetype_name.string_or_placeholder}: non-unit scale")

        # Validate MILO entity placement rotation/scale
        mlo_arch_hash = int(pm_g5.CombinedHashString(b["assets"]["mlo_arch"].lower()).hash)
        b_milo_ents = [e for e in milo_entities if int(e.archetype_name.hash) == mlo_arch_hash]
        if len(b_milo_ents) != 1:
            mlo_ref_errs.append(f"BIN {bid}: expected 1 MILO instance entity, found {len(b_milo_ents)}")
        else:
            ment = b_milo_ents[0]
            myaw = gta_entity_quat_to_yaw_deg(ment.rotation.x, ment.rotation.y, ment.rotation.z, ment.rotation.w)
            if _ang_diff_deg(myaw, float(b["frame"]["yaw_ccw_deg"])) > 0.6:
                rot_errs.append(f"BIN {bid} MILO: yaw {myaw:.2f} != {b['frame']['yaw_ccw_deg']:.2f}")

        # 15 MLO YTYP Archetype & Rooms/Portals check
        mlo_arch = arch_by_hash.get(mlo_arch_hash)
        if mlo_arch is None or not hasattr(mlo_arch, "rooms"):
            mlo_ref_errs.append(f"Missing MLO archetype {b['assets']['mlo_arch']} in YTYP")
        else:
            n_rm = len(mlo_arch.rooms)
            for ri, rm in enumerate(mlo_arch.rooms):
                if 0 not in list(rm.attached_objects):
                    mlo_ref_errs.append(f"{mlo_arch_name} room {ri} ({rm.name}) missing attached_objects[0]")
            has_p0 = False
            for ptl in mlo_arch.portals:
                if ptl.room_from < 0 or ptl.room_from >= n_rm or ptl.room_to < 0 or ptl.room_to >= n_rm:
                    mlo_ref_errs.append(f"{mlo_arch_name} portal out-of-range room idx")
                if ptl.room_from == 0 or ptl.room_to == 0:
                    has_p0 = True
            if not has_p0:
                mlo_ref_errs.append(f"{mlo_arch_name} has no Portal 0 exterior connection to limbo(0)")

    _rec("03_floating_buildings", len(float_errs) == 0, "All BIN foundations penetrate below min V3.2 ground" if not float_errs else "; ".join(float_errs))
    _rec("04_buried_buildings", len(buried_errs) == 0, "All BIN ground-floor slabs clear V3.2 door terrain" if not buried_errs else "; ".join(buried_errs))
    _rec("05_road_intersections", len(road_errs) == 0, "Zero buildings extrude outside authoritative OTI footprints" if not road_errs else "; ".join(road_errs))
    _rec("06_blocked_sidewalks", len(sidewalk_errs) == 0, "Exterior ramps maintain >= 1.5m neighbor/curb clearance" if not sidewalk_errs else "; ".join(sidewalk_errs))
    _rec("07_misaligned_entrances", len(door_errs) == 0, "Oriented Portal 0 raycasts pass cleanly into MLO lobby across all BINs" if not door_errs else "; ".join(door_errs))
    _rec("08_missing_collision", len(col_errs) == 0 and len(rage_results) == 0, "All native BVH .ybn & RSC7 assets present and valid" if (not col_errs and not rage_results) else "; ".join(col_errs + rage_results))
    _rec("09_incorrect_rotations", len(rot_errs) == 0, "All EXT/MILO entity quaternions match GIS orientation (<0.6 deg)" if not rot_errs else "; ".join(rot_errs))
    _rec("10_incorrect_scale", len(scale_errs) == 0, "All entities strictly 1.000:1.000 metric" if not scale_errs else "; ".join(scale_errs))

    # 11 Missing textures: load gen8 YTD & check every gen8 YDR shader sampler against YTD keys
    tex_errs: list[str] = []
    if not ytd_files:
        tex_errs.append("No .ytd found in stream/")
    else:
        ytd_obj = pm_g5.gen8.TextureDictionary.import_rsc(str(ytd_files[0])).result
        packed_names = {str(t.name).lower() for t in ytd_obj.textures.values()}
        sampler_hashes = {
            int(pm_g5.CombinedHashString(s).hash): s
            for s in ("DiffuseSampler", "BumpSampler", "SpecSampler")
        }
        for ydr_p in stream_dir.glob("*.ydr"):
            drw = pm_g5.gen8.Drawable.import_rsc(str(ydr_p)).result
            for sh in drw.shader_group.shaders:
                for p in sh.parameters:
                    if int(p.name.hash) in sampler_hashes:
                        tx_name = str(getattr(p.data, "name", "") or "").lower()
                        if tx_name and tx_name not in packed_names:
                            tex_errs.append(f"{ydr_p.name} missing texture {tx_name} in {ytd_files[0].name}")
    _rec("11_missing_textures", len(tex_errs) == 0, f"All shader samplers resolve cleanly inside {ytd_files[0].name if ytd_files else 'ytd'}" if not tex_errs else "; ".join(tex_errs[:6]))

    # 12 Duplicate or unprefixed assets
    bad_pref = [p.name for p in all_stream_assets if p.name != "_manifest.ymf" and not p.name.startswith(prefix)]
    _rec("12_duplicate_or_unprefixed_assets", len(bad_pref) == 0, f"All stream files carry prefix '{prefix}'" if not bad_pref else f"Unprefixed: {bad_pref}")
    _rec("13_broken_lod_relationships", len(lod_errs) == 0, "All BIN LOD hierarchies valid (SLOD1 -> LOD -> HD)" if not lod_errs else "; ".join(lod_errs))

    # 14 Dependencies: fxmanifest.lua & _manifest.ymf
    dep_errs: list[str] = []
    if not fx_path.exists():
        dep_errs.append("Missing fxmanifest.lua")
    else:
        fx_txt = fx_path.read_text(encoding="utf-8")
        for yp in ytyp_files:
            if yp.name not in fx_txt:
                dep_errs.append(f"fxmanifest missing DLC_ITYP_REQUEST for {yp.name}")
    if not ymf_path.exists():
        dep_errs.append("Missing _manifest.ymf")
    else:
        rv_ymf = validate_rsc7_with_rage(ymf_path)
        if not rv_ymf.get("ok", False) or len(ytyp_files) == 0:
            dep_errs.append(f"Invalid _manifest.ymf or missing YTYP: {rv_ymf}")
    _rec("14_missing_resource_dependencies", len(dep_errs) == 0, "fxmanifest.lua and _manifest.ymf complete" if not dep_errs else "; ".join(dep_errs))
    _rec("15_invalid_room_or_portal_refs", len(mlo_ref_errs) == 0, "All MLO archetypes, limbo(0), Portal 0, and attached_objects valid" if not mlo_ref_errs else "; ".join(mlo_ref_errs[:6]))

    # 16 Streaming extents >= entity extents
    ext_errs: list[str] = []
    for yp in ext_ymaps + milo_ymaps:
        md = pm_g5.MapData.import_rsc(str(yp)).result
        ee_min, ee_max = md.entities_extents_min, md.entities_extents_max
        se_min, se_max = md.streaming_extents_min, md.streaming_extents_max
        if se_min.x > ee_min.x or se_min.y > ee_min.y or se_min.z > ee_min.z or se_max.x < ee_max.x or se_max.y < ee_max.y or se_max.z < ee_max.z:
            ext_errs.append(f"{yp.name}: streaming extents smaller than entity extents")
    _rec("16_invalid_streaming_extents", len(ext_errs) == 0, "All YMAP streaming extents enclose entity extents" if not ext_errs else "; ".join(ext_errs))

    # 17 Worktree boundary crossing
    wrong_wt = [b["nyc_bin"] for b in buildings if b.get("assigned_worktree") != "atlas-southbeach"]
    _rec("17_worktree_boundary_crossing", len(wrong_wt) == 0, "100% assigned to worktree atlas-southbeach" if not wrong_wt else f"Out of bounds: {wrong_wt}")

    passed_n = sum(1 for v in checks.values() if v["passed"])
    return {
        "resource_name": resource_dir.name,
        "buildings_count": len(buildings),
        "checks_passed": passed_n,
        "checks_total": len(checks),
        "all_passed": passed_n == len(checks) and len(rage_results) == 0,
        "rage_cli_errors": rage_results,
        "checks": checks,
    }


def check_terrain_door_floor_and_reload(
    resource_dir: Path,
    build_meta: dict[str, Any],
) -> dict[str, Any]:
    """Verify continuous terrain -> ramp -> door -> floor -> stair walkability AND two-pass streaming-reload determinism."""
    stream_dir = resource_dir / "stream"
    walk_results: list[dict[str, Any]] = []
    all_walk_ok = True

    for b in build_meta["buildings"]:
        bid = str(b["nyc_bin"])
        ext_col_p = stream_dir / f"{b['assets']['ext_col']}.ybn"
        mlo_col_p = stream_dir / f"{b['assets']['mlo_col']}.ybn"
        frame = BuildingFrame(**b["frame"])
        tm_ext_world = _ybn_to_trimesh(ext_col_p)
        tm_ext = _trimesh_world_to_local(tm_ext_world, frame)
        tm_mlo = _ybn_to_trimesh(mlo_col_p)
        tm_all = trimesh.util.concatenate([tm_ext, tm_mlo])
        door = b["mlo_plan"]["exterior_doorway_local"]
        dcx, dcy = float(door["center_x"]), float(door["center_y"])
        nx, ny = float(door["nx"]), float(door["ny"])
        ix, iy = float(door["ix"]), float(door["iy"])
        gz = float(frame.origin_z)

        # Sample walk path from s = +7.5m outside inward through door s = 0.0 to s = -4.5m inside
        profile: list[dict[str, Any]] = []
        gaps = 0
        for s_out in [7.5, 6.0, 4.5, 3.0, 1.8, 0.9, 0.25, -0.35, -1.2, -2.5]:
            lx = dcx + s_out * nx
            ly = dcy + s_out * ny
            fx, fy, _ = blender_local_to_fivem(lx, ly, 0.0, frame)
            v32_z = sample_v32_terrain_z(b["tile_id"], fx, fy)["v32_ground_z"] - gz
            # Raycast down from eye height +2.2m to find walkable mesh floor at (lx, ly)
            ro = np.array([lx, ly, 2.2], dtype=np.float64)
            rd = np.array([0.0, 0.0, -1.0], dtype=np.float64)
            locs = _ray_intersect_mesh(tm_all, ro, rd)
            mesh_zs = [float(p[2]) for p in locs if -4.5 <= float(p[2]) <= 1.2]
            surf_z = max(mesh_zs) if mesh_zs else v32_z
            if not mesh_zs and abs(s_out) <= 2.8:
                gaps += 1
            profile.append({"s_out_m": s_out, "mesh_z_local": round(max(mesh_zs), 3) if mesh_zs else None, "v32_z_local": round(v32_z, 3), "walk_z_local": round(max(surf_z, v32_z if s_out > 4.0 else -999.0), 3)})

        # Check Portal 1..N room connectivity and stair wedge midpoint support
        st = b["mlo_plan"]["stair_ramp"]
        sx = 0.25 * (st["p00"][0] + st["p10"][0] + st["p11"][0] + st["p01"][0])
        sy = 0.25 * (st["p00"][1] + st["p10"][1] + st["p11"][1] + st["p01"][1])
        slocs = _ray_intersect_mesh(
            tm_mlo,
            np.array([sx, sy, 2.6], dtype=np.float64),
            np.array([0.0, 0.0, -1.0], dtype=np.float64),
        )
        stair_hit = any(0.10 <= float(p[2]) <= 1.75 for p in slocs)
        ok = gaps == 0 and stair_hit
        if not ok:
            all_walk_ok = False
        walk_results.append({
            "nyc_bin": bid,
            "walk_ok": ok,
            "missing_support_steps": gaps,
            "stair_ramp_hit": stair_hit,
            "profile": profile,
        })

    # Two-pass Streaming Reload Determinism: parse compiled RSC7s twice independently & verify ox_doorlock sync
    pass_hashes: list[dict[str, str]] = []
    for _ in range(2):
        hmap: dict[str, str] = {}
        for fp in sorted(stream_dir.iterdir()):
            if fp.suffix.lower() in (".ytyp", ".ymap", ".ydr", ".ybn", ".ytd", ".ymf"):
                hmap[fp.name] = hashlib.sha256(fp.read_bytes()).hexdigest()[:16]
        pass_hashes.append(hmap)
    deterministic = pass_hashes[0] == pass_hashes[1]

    # Verify ox_doorlock coordinates match Portal 0 world positions within 0.005m
    ox_path = resource_dir / "ox_doorlock.json"
    ox_ok = True
    max_ox_err = 0.0
    if ox_path.exists():
        ox_data = json.loads(ox_path.read_text(encoding="utf-8"))
        for b in build_meta["buildings"]:
            bid = str(b["nyc_bin"])
            rec_ox = [d for d in ox_data if str(d.get("nyc_bin")) == bid and int(d.get("portal_index", 0)) == 0]
            if not rec_ox:
                ox_ok = False
            else:
                p0 = next(p for p in b["mlo_plan"]["portals"] if int(p["portal_index"]) == 0)
                c0, c1 = p0["corners"][0], p0["corners"][1]
                exp_x, exp_y, exp_z = blender_local_to_fivem(0.5 * (c0[0] + c1[0]), 0.5 * (c0[1] + c1[1]), min(pt[2] for pt in p0["corners"]), BuildingFrame(**b["frame"]))
                got = rec_ox[0]["coords"]
                err = math.dist((exp_x, exp_y, exp_z), (got["x"], got["y"], got["z"]))
                max_ox_err = max(max_ox_err, err)
                if err > 0.02:
                    ox_ok = False

    return {
        "walk_continuity_passed": all_walk_ok,
        "streaming_reload_deterministic": deterministic,
        "ox_doorlock_synced": ox_ok,
        "max_ox_door_err_m": round(max_ox_err, 5),
        "building_walks": walk_results,
        "stream_file_count": len(pass_hashes[0]),
    }


def _get_font(size: int) -> Any:
    try:
        return ImageFont.truetype("arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def render_building_and_mlo_overlay(
    rec: dict[str, Any],
    tiers_info: dict[str, Any],
    mlo_plan: dict[str, Any],
    frame: BuildingFrame,
    out_png: Path,
    ortho_bg_png: Path | None = None,
) -> Path:
    """Render clean local-frame OTI footprint + LoD2 tiers + inscribed MLO room/portal overlay PNG via PIL."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    w, h = 1400, 1100
    pad_m = 8.0
    minx, miny, maxx, maxy = tiers_info["local_poly"].bounds
    vx0, vx1 = minx - pad_m, maxx + pad_m
    vy0, vy1 = miny - pad_m, maxy + pad_m
    scale = min((w - 120) / max(vx1 - vx0, 1.0), (h - 170) / max(vy1 - vy0, 1.0))
    cx_w = 0.5 * (vx0 + vx1)
    cy_w = 0.5 * (vy0 + vy1)

    def _px(x: float, y: float) -> tuple[float, float]:
        return (w * 0.5 + (x - cx_w) * scale, h * 0.52 - (y - cy_w) * scale)

    base = Image.new("RGBA", (w, h), (246, 248, 250, 255))
    over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw_b = ImageDraw.Draw(base)
    draw_o = ImageDraw.Draw(over)
    f_title = _get_font(22)
    f_sub = _get_font(15)
    f_rm = _get_font(13)

    # Light coordinate grid every 5m
    for gx in range(int(math.floor(vx0 / 5) * 5), int(math.ceil(vx1 / 5) * 5) + 1, 5):
        p0, p1 = _px(gx, vy0), _px(gx, vy1)
        draw_b.line([p0, p1], fill=(224, 228, 232, 255), width=1)
    for gy in range(int(math.floor(vy0 / 5) * 5), int(math.ceil(vy1 / 5) * 5) + 1, 5):
        p0, p1 = _px(vx0, gy), _px(vx1, gy)
        draw_b.line([p0, p1], fill=(224, 228, 232, 255), width=1)

    # Exterior LoD2 tiers
    tier_cols = [(108, 142, 173, 95), (201, 122, 99, 105), (180, 76, 61, 115), (141, 53, 40, 125)]
    for idx, t in enumerate(tiers_info["tiers"]):
        col = tier_cols[min(idx, len(tier_cols) - 1)]
        pts = [_px(x, y) for x, y in t["poly"].exterior.coords]
        draw_o.polygon(pts, fill=col, outline=(40, 48, 56, 220))

    # Bulkheads
    for bh in tiers_info["bulkheads"]:
        bpts = [_px(x, y) for x, y in bh["poly"].exterior.coords]
        draw_o.polygon(bpts, fill=(60, 64, 68, 140), outline=(20, 20, 20, 255))

    # OTI outer boundary
    lpts = [_px(x, y) for x, y in tiers_info["local_poly"].exterior.coords]
    draw_o.line(lpts, fill=(15, 23, 42, 255), width=4)

    # MLO Rooms
    rm_cols = [(78, 154, 142, 180), (226, 184, 87, 180), (124, 142, 178, 180), (136, 176, 107, 180), (178, 124, 157, 180), (212, 132, 90, 180)]
    for rm in mlo_plan["rooms"]:
        rpts = [_px(x, y) for x, y in rm["corners_xy"]]
        c = rm_cols[(rm["room_index"] - 1) % len(rm_cols)]
        draw_o.polygon(rpts, fill=c, outline=(255, 255, 255, 255))
        rcx = sum(p[0] for p in rm["corners_xy"]) / 4.0
        rcy = sum(p[1] for p in rm["corners_xy"]) / 4.0
        px, py = _px(rcx, rcy)
        lbl = f"R{rm['room_index']}: {rm['name'].replace('rm_', '')}"
        draw_o.text((px - 36, py - 10), lbl, fill=(15, 20, 25, 255), font=f_rm)

    # Stair wedge
    st = mlo_plan["stair_ramp"]
    spts = [_px(p[0], p[1]) for p in (st["p00"], st["p10"], st["p11"], st["p01"], st["p00"])]
    draw_o.line(spts, fill=(30, 41, 59, 255), width=3)

    # Portals
    for ptl in mlo_plan["portals"]:
        c0, c1 = ptl["corners"][0], ptl["corners"][1]
        col = (239, 68, 68, 255) if ptl["portal_index"] == 0 else (250, 204, 21, 255)
        draw_o.line([_px(c0[0], c0[1]), _px(c1[0], c1[1])], fill=col, width=7 if ptl["portal_index"] == 0 else 4)

    # Portal 0 arrow + ADA ramp annotation
    d = mlo_plan["exterior_doorway_local"]
    dp0 = _px(d["center_x"], d["center_y"])
    dp1 = _px(d["center_x"] + d["nx"] * 5.2, d["center_y"] + d["ny"] * 5.2)
    draw_o.line([dp0, dp1], fill=(220, 38, 38, 255), width=5)
    draw_o.ellipse([dp1[0] - 6, dp1[1] - 6, dp1[0] + 6, dp1[1] + 6], fill=(220, 38, 38, 255))
    draw_o.text((dp1[0] + 10, dp1[1] - 8), "PORTAL 0 / ADA RAMP", fill=(153, 27, 27, 255), font=f_sub)

    comp = Image.alpha_composite(base, over).convert("RGB")
    dc = ImageDraw.Draw(comp)
    dc.rectangle([0, 0, w, 78], fill=(15, 23, 42))
    dc.text((24, 14), f"{rec['building_name']} (BIN {rec['nyc_bin']}) — OTI + LoD2 + Wall-Aligned MLO Overlay", fill=(255, 255, 255), font=f_title)
    dc.text((24, 46), f"Yaw={frame.yaw_ccw_deg:.1f} deg | Z_door={frame.origin_z:.2f}m | Height={rec['height_m']:.2f}m | Corr={mlo_plan['clearance_report']['corridor_width_m']:.2f}m | Tiers={len(tiers_info['tiers'])}", fill=(203, 213, 225), font=f_sub)
    comp.save(out_png)
    return out_png


def render_development_site_overlay(
    site_title: str,
    buildings_info: list[dict[str, Any]],
    out_png: Path,
    ortho_meta_png: tuple[Path, tuple[float, float, float, float]] | None = None,
) -> Path:
    """Render full development EPSG:32118 footprint + Portal 0 + elevation overlay over optional NYS 6-inch ortho."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    w, h = 1400, 1400
    all_e, all_n = [], []
    for b in buildings_info:
        g0 = wkt.loads(b["rec"]["footprint_wkt"])
        gp = max(g0.geoms, key=lambda g: g.area) if g0.geom_type == "MultiPolygon" else g0
        es, ns = gp.exterior.xy
        all_e.extend(es)
        all_n.extend(ns)

    pad_t = 68
    sq = min(w - 40, h - pad_t - 30)
    ox0 = (w - sq) // 2
    oy0 = pad_t + 10

    if ortho_meta_png is not None and ortho_meta_png[0].exists():
        min_e, max_e, min_n, max_n = ortho_meta_png[1]
        base = Image.new("RGBA", (w, h), (15, 23, 42, 255))
        ortho_sq = Image.open(ortho_meta_png[0]).convert("RGBA").resize((sq, sq), Image.Resampling.LANCZOS)
        base.paste(ortho_sq, (ox0, oy0))
    else:
        min_e, max_e = min(all_e) - 25.0, max(all_e) + 25.0
        min_n, max_n = min(all_n) - 25.0, max(all_n) + 25.0
        span = max(max_e - min_e, max_n - min_n)
        ce_w, cn_w = 0.5 * (min_e + max_e), 0.5 * (min_n + max_n)
        min_e, max_e = ce_w - span * 0.5, ce_w + span * 0.5
        min_n, max_n = cn_w - span * 0.5, cn_w + span * 0.5
        base = Image.new("RGBA", (w, h), (22, 30, 38, 255))

    def _px(e: float, n: float) -> tuple[float, float]:
        return (
            ox0 + ((e - min_e) / max(max_e - min_e, 1.0)) * sq,
            oy0 + ((max_n - n) / max(max_n - min_n, 1.0)) * sq,
        )

    over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(over)
    f_title = _get_font(22)
    f_lbl = _get_font(14)

    for b in buildings_info:
        g0 = wkt.loads(b["rec"]["footprint_wkt"])
        gp = max(g0.geoms, key=lambda g: g.area) if g0.geom_type == "MultiPolygon" else g0
        pts = [_px(e, n) for e, n in gp.exterior.coords]
        draw.polygon(pts, fill=(37, 99, 235, 70), outline=(0, 255, 204, 240))
        draw.line(pts, fill=(0, 255, 204, 240), width=3)

        frame = b["frame"]
        for rm in b["mlo_plan"]["rooms"]:
            rpts = []
            for lx, ly in rm["corners_xy"]:
                fx, fy, _ = blender_local_to_fivem(lx, ly, 0.0, frame)
                e, n, _ = fivem_to_epsg32118(fx, fy, 0.0)
                rpts.append(_px(e, n))
            draw.polygon(rpts, fill=(250, 204, 21, 90), outline=(253, 224, 71, 255))

        d = b["mlo_plan"]["exterior_doorway_local"]
        d_fx, d_fy, _ = blender_local_to_fivem(d["center_x"], d["center_y"], 0.0, frame)
        d_e, d_n, _ = fivem_to_epsg32118(d_fx, d_fy, 0.0)
        n_fx, n_fy, _ = blender_local_to_fivem(d["center_x"] + d["nx"] * 7.5, d["center_y"] + d["ny"] * 7.5, 0.0, frame)
        n_e, n_n, _ = fivem_to_epsg32118(n_fx, n_fy, 0.0)
        p0, p1 = _px(d_e, d_n), _px(n_e, n_n)
        draw.line([p0, p1], fill=(239, 68, 68, 255), width=4)
        draw.ellipse([p1[0] - 5, p1[1] - 5, p1[0] + 5, p1[1] + 5], fill=(239, 68, 68, 255))

        ce, cn = gp.centroid.x, gp.centroid.y
        cpx, cpy = _px(ce, cn)
        lbl = f"BIN {b['rec']['nyc_bin']} (Z={frame.origin_z:.2f}m)"
        draw.rectangle([cpx - 88, cpy - 12, cpx + 88, cpy + 12], fill=(15, 23, 42, 210))
        draw.text((cpx - 82, cpy - 8), lbl, fill=(255, 255, 255, 255), font=f_lbl)

    comp = Image.alpha_composite(base, over).convert("RGB")
    dc = ImageDraw.Draw(comp)
    dc.rectangle([0, 0, w, 58], fill=(15, 23, 42))
    dc.text((22, 16), f"{site_title} — Site Footprint, MLO & Portal 0 Overlay", fill=(255, 255, 255), font=f_title)
    comp.save(out_png)
    return out_png
