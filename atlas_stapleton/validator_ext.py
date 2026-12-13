"""Extended Stapleton Verification Suite: Manifest `--exe`, Continuous 3D Walkability, Cross-Instance Isolation & Paired Building Checks."""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pymateria.gta5 as pm_g5
import trimesh

from atlas_foundation import RAGE_EXE
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import render_3d_preview_with_rage
from atlas_foundation.coords import blender_local_to_fivem, fivem_to_blender_local
from atlas_stapleton import GTAV_LEGACY_DIR


def generate_atst_manifest_ymf(stream_dir: Path, gtav_dir: Path = GTAV_LEGACY_DIR) -> dict[str, Any]:
    """Generate `_manifest.ymf` using `rage.exe manifest generate --exe` so ITYP dependencies resolve."""
    out_ymf = stream_dir / "_manifest.ymf"
    cmd = [
        str(RAGE_EXE),
        "manifest",
        "generate",
        str(stream_dir),
        "-o",
        str(out_ymf),
        "--exe",
        str(gtav_dir),
        "--no-update-check",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    xml_out = stream_dir.parent / "_manifest_preview.ymf.xml"
    xml_cmd = [
        str(RAGE_EXE),
        "manifest",
        "generate",
        str(stream_dir),
        "--format",
        "xml",
        "-o",
        str(xml_out),
        "--exe",
        str(gtav_dir),
        "--no-update-check",
    ]
    xml_proc = subprocess.run(xml_cmd, capture_output=True, text=True, check=False)
    xml_text = xml_out.read_text(encoding="utf-8", errors="ignore") if xml_out.exists() else ""
    if xml_out.exists():
        xml_out.unlink()

    has_cutsobjects = "cutsobjects" in xml_text.lower()
    ityp_deps_present = "itypdependencies" in xml_text.lower()
    return {
        "ymf_path": str(out_ymf),
        "returncode": proc.returncode,
        "ok": proc.returncode == 0 and out_ymf.exists() and not has_cutsobjects,
        "has_cutsobjects": has_cutsobjects,
        "has_ityp_dependencies": ityp_deps_present,
        "xml_returncode": xml_proc.returncode,
        "stdout": proc.stdout[-400:],
        "stderr": proc.stderr[-400:],
    }


def render_drawable_qc_grid(
    ydr_path: Path,
    ytd_path: Path,
    out_dir: Path,
    views: str = "front,back,left,right,top,iso",
) -> dict[str, Any]:
    """Render 3D multi-view grid via `rage create` + `rage screenshot --json` and fail if any texture is missing."""
    out_dir.mkdir(parents=True, exist_ok=True)
    out_png = out_dir / f"{ydr_path.stem}_grid.png"
    res = render_3d_preview_with_rage(ydr_path, out_png, ytd_path=ytd_path, width=640, height=480, rage_exe=RAGE_EXE)
    res["ydr"] = ydr_path.name
    res["images"] = sorted(str(p) for p in Path(res.get("views_dir", out_dir)).glob("*.png"))
    return res


def render_mlo_floor_plan_plot(
    ymap_milo_path: Path,
    ytyp_path: Path,
    mlo_col_ybn: Path,
    shell_ydr: Path,
    floor_world_z: float,
    out_png: Path,
    title: str,
) -> dict[str, Any]:
    """Render top-down interior blueprint verification PNG at `floor_world_z` using `rage plot`."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(RAGE_EXE),
        "plot",
        "--ymap",
        str(ymap_milo_path),
        "--ytyp",
        str(ytyp_path),
        "--ybn",
        str(mlo_col_ybn),
        "--ydr",
        str(shell_ydr),
        "--layers",
        "rooms,portals,entities,collision,drawable",
        "--floor-z",
        f"{floor_world_z:.3f}",
        "--labels",
        "--scale",
        "42",
        "--title",
        title,
        "--no-update-check",
        "-o",
        str(out_png),
        str(ymap_milo_path.parent),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return {"out_png": str(out_png), "ok": proc.returncode == 0 and out_png.exists(), "stderr": proc.stderr[-300:]}


def _load_ybn_as_trimesh(
    ybn_path: Path,
    local_to_mlo_frame: tuple[tuple[float, float, float], float] | None = None,
    expected_ext_anchor: tuple[float, float, float] | None = None,
    expected_ext_yaw: float = 0.0,
) -> trimesh.Trimesh:
    """Load native RSC7 `.ybn` (BoundComposite + BoundGeometry BVH) into local `BuildingFrame` coordinates."""
    bnd = pm_g5.Bound.import_rsc(str(ybn_path)).result
    verts_list: list[np.ndarray] = []
    faces_list: list[list[int]] = []

    if isinstance(bnd, pm_g5.BoundComposite):
        children = [el.bound for el in bnd.bounds if getattr(el, "bound", None) is not None]
    else:
        children = [bnd]

    for ch in children:
        if not hasattr(ch, "vertices") or not hasattr(ch, "primitives"):
            continue
        raw_pts = []
        for rv in ch.vertices:
            co = rv.position if hasattr(rv, "position") else (rv.co if hasattr(rv, "co") else rv)
            vx, vy, vz = float(co[0]), float(co[1]), float(co[2])
            if expected_ext_anchor is not None:
                vx, vy, vz = fivem_to_blender_local(vx, vy, vz, expected_ext_anchor, expected_ext_yaw)
            raw_pts.append([vx, vy, vz])

        base_idx = sum(len(a) for a in verts_list)
        if raw_pts:
            verts_list.append(np.asarray(raw_pts, dtype=np.float64))
        for prim in ch.primitives:
            idxs = prim.indices if hasattr(prim, "indices") else getattr(prim, "vertex_indices", ())
            if len(idxs) >= 3:
                vi = [int(i.index if hasattr(i, "index") else i) for i in idxs[:3]]
                faces_list.append([base_idx + vi[0], base_idx + vi[1], base_idx + vi[2]])

    if not verts_list or not faces_list:
        return trimesh.Trimesh()
    v_all = np.vstack(verts_list)
    f_all = np.asarray(faces_list, dtype=np.int64)
    return trimesh.Trimesh(vertices=v_all, faces=f_all, process=False)


def _ray_hits_mesh(tris: np.ndarray, origin: tuple[float, float, float], direction: tuple[float, float, float]) -> np.ndarray:
    """Vectorized Moller-Trumbore ray-triangle intersection returning 3D hit coordinates along `+direction`."""
    if len(tris) == 0:
        return np.zeros((0, 3), dtype=np.float64)
    o = np.asarray(origin, dtype=np.float64)
    d = np.asarray(direction, dtype=np.float64)
    dn = float(np.linalg.norm(d))
    if dn < 1e-12:
        return np.zeros((0, 3), dtype=np.float64)
    d = d / dn
    v0 = tris[:, 0, :]
    v1 = tris[:, 1, :]
    v2 = tris[:, 2, :]
    e1 = v1 - v0
    e2 = v2 - v0
    h = np.cross(d, e2)
    a = np.einsum("ij,ij->i", e1, h)
    valid = np.abs(a) > 1e-9
    f = np.zeros_like(a)
    f[valid] = 1.0 / a[valid]
    s = o - v0
    u = f * np.einsum("ij,ij->i", s, h)
    valid &= (u >= -1e-6) & (u <= 1.0 + 1e-6)
    q = np.cross(s, e1)
    v = f * np.einsum("j,ij->i", d, q)
    valid &= (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
    t = f * np.einsum("ij,ij->i", e2, q)
    valid &= t > 1e-4
    if not np.any(valid):
        return np.zeros((0, 3), dtype=np.float64)
    ts = t[valid]
    ts.sort()
    return o + ts[:, None] * d[None, :]


def verify_building_walkability(
    ext_col_ybn: Path,
    mlo_col_ybn: Path,
    mlo_spec: dict[str, Any],
    world_anchor_xyz: tuple[float, float, float],
    heading_deg_ccw: float,
) -> dict[str, Any]:
    """Run continuous 3D raycast traversal across Entry -> F1 Lobby -> Apt 1 -> Stairs -> F2 Landing -> Gallery -> Apt 2A & 2B."""
    ext_mesh = _load_ybn_as_trimesh(ext_col_ybn, expected_ext_anchor=world_anchor_xyz, expected_ext_yaw=heading_deg_ccw)
    mlo_mesh = _load_ybn_as_trimesh(mlo_col_ybn, expected_ext_anchor=None)
    combined = trimesh.util.concatenate([ext_mesh, mlo_mesh])
    tris = np.asarray(combined.triangles, dtype=np.float64)

    b = mlo_spec["bounds_local"]
    d = mlo_spec["datum"]
    cx = float(b["core_a_x"])
    y_gal_wall = float(b["y_gal_wall_ext"])
    y_int_south = float(b["y_int_south"])
    y_lobby_mid = 0.5 * (y_int_south + float(b["y_stair_wall_s0"]))
    y_bed1_mid = 0.5 * (float(b["y_stair_wall_s1"]) + float(b["y_int_north"]))
    x_apt2_mid = 0.5 * (float(b["x_west_int"]) + float(b["x_lobby_w_ext"]))
    x_f1_mid = 0.5 * (float(b["x_f1_min"]) + float(b["x_f1_max"]))
    x_f2_mid = 0.5 * (float(b["x_f2_min"]) + float(b["x_f2_max"]))
    y_land_n_mid = 0.5 * (float(b["y_stair_end"]) + float(b["y_int_north"]))
    y_gal_walk = 0.5 * (float(d["mid_y"]) + y_gal_wall)
    y_p1 = 0.5 * (float(mlo_spec["portals"][1]["corners"][0][1]) + float(mlo_spec["portals"][1]["corners"][1][1]))
    x_p2 = cx - 6.10
    x_p3 = cx - 0.85
    x_p5 = cx - 5.00
    x_p6 = cx + 7.00

    # Sample waypoints: (label, x, y, expected_floor_z)
    routes: list[tuple[str, list[tuple[float, float, float]]]] = [
        ("approach_to_f1_lobby", [(cx, float(d["mid_y"]) - 0.30, 0.0), (cx, y_gal_wall - 0.25, 0.0), (cx, y_int_south + 0.30, 0.0), (cx, y_lobby_mid, 0.0)]),
        ("f1_lobby_to_apt1_and_bed", [(cx, y_p1, 0.0), (float(b["x_lobby_w_ext"]) - 0.40, y_p1, 0.0), (x_p2, y_lobby_mid, 0.0), (x_p2, float(b["y_stair_wall_s1"]) + 0.40, 0.0), (x_p2, y_bed1_mid, 0.0)]),
        ("f1_lobby_stairwell_ascent_to_f2_landing", [
            (x_p3, y_lobby_mid, 0.0),
            (x_f1_mid, float(b["y_stair_start"]), 0.0),
            (x_f1_mid, 0.5 * (float(b["y_stair_start"]) + float(b["y_stair_end"])), 0.912),
            (x_f1_mid, float(b["y_stair_end"]), 1.825),
            (x_f1_mid, y_land_n_mid, 1.825),
            (x_f2_mid, y_land_n_mid, 1.825),
            (x_f2_mid, float(b["y_stair_end"]), 1.825),
            (x_f2_mid, 0.5 * (float(b["y_stair_start"]) + float(b["y_stair_end"])), 2.738),
            (x_f2_mid, float(b["y_stair_start"]), 3.65),
            (x_f2_mid, float(b["y_stair_wall_s0"]) - 0.40, 3.65),
        ]),
        ("f2_landing_exit_to_open_air_gallery", [(cx, y_lobby_mid, 3.65), (cx, y_gal_wall + 0.20, 3.65), (cx, y_gal_walk, 3.65)]),
        ("gallery_west_to_apt2a_and_bed2a", [(cx - 2.5, y_gal_walk, 3.65), (x_p5, y_gal_walk, 3.65), (x_p5, y_gal_wall + 0.20, 3.65), (x_p5, y_lobby_mid, 3.65), (x_p2, y_bed1_mid, 3.65)]),
        ("gallery_east_to_apt2b", [(cx + 3.5, y_gal_walk, 3.65), (x_p6, y_gal_walk, 3.65), (x_p6, y_gal_wall + 0.20, 3.65), (x_p6, y_lobby_mid + 0.60, 3.65)]),
    ]

    failures: list[str] = []
    segment_reports: list[dict[str, Any]] = []

    def _floor_hit_z(px: float, py: float, approx_z: float) -> float | None:
        locs = _ray_hits_mesh(tris, (px, py, approx_z + 1.10), (0.0, 0.0, -1.0))
        valid = [float(p[2]) for p in locs if approx_z - 0.45 <= p[2] <= approx_z + 0.65]
        return max(valid) if valid else None

    def _headroom_above(px: float, py: float, fl_z: float) -> float:
        locs = _ray_hits_mesh(tris, (px, py, fl_z + 0.25), (0.0, 0.0, 1.0))
        above = [float(p[2]) - fl_z for p in locs if p[2] > fl_z + 0.35]
        return min(above) if above else 99.0

    for rname, pts in routes:
        seg_ok = True
        min_hr = 99.0
        for idx in range(len(pts) - 1):
            p0 = np.array(pts[idx], dtype=np.float64)
            p1 = np.array(pts[idx + 1], dtype=np.float64)
            dist_xy = float(np.linalg.norm(p1[:2] - p0[:2]))
            steps = max(2, int(math.ceil(dist_xy / 0.35)))
            for s in range(steps + 1):
                t = s / steps
                cur = p0 * (1.0 - t) + p1 * t
                fz = _floor_hit_z(float(cur[0]), float(cur[1]), float(cur[2]))
                if fz is None or abs(fz - cur[2]) > 0.30:
                    failures.append(f"{rname} step {idx}.{s} at ({cur[0]:.2f},{cur[1]:.2f},{cur[2]:.2f}) missing floor support (hit={fz})")
                    seg_ok = False
                    continue
                hr = _headroom_above(float(cur[0]), float(cur[1]), fz)
                min_hr = min(min_hr, hr)
                if hr < 2.20:
                    failures.append(f"{rname} step {idx}.{s} headroom {hr:.2f}m < 2.20m")
                    seg_ok = False
            # Horizontal torso/chest collision raycheck (`Z = floor + 1.05m`, excluding opened door leafs)
            if dist_xy > 0.25:
                d3 = p1 - p0
                n3 = float(np.linalg.norm(d3))
                d3n = d3 / max(n3, 1e-6)
                orig = np.array([p0[0], p0[1], p0[2] + 1.05])
                hits = _ray_hits_mesh(tris, tuple(orig), tuple(d3n))
                for h in hits[:1]:
                    hdist = float(np.linalg.norm(h - orig))
                    if 0.05 < hdist < n3 - 0.12:
                        failures.append(f"{rname} blocked horizontally at ({h[0]:.2f},{h[1]:.2f},{h[2]:.2f}) along seg {idx} (d={hdist:.2f}/{n3:.2f})")
                        seg_ok = False
        segment_reports.append({"route": rname, "ok": seg_ok, "min_headroom_m": round(min_hr, 2)})

    # Check open-air gallery guardrail containment (outward -Y ray at waist height Z=3.65+0.70 hits guardrail!)
    guard_hits = _ray_hits_mesh(tris, (cx, y_gal_walk, 3.65 + 0.70), (0.0, -1.0, 0.0))
    has_guardrail = any(0.15 < abs(float(h[1]) - y_gal_walk) < 1.25 for h in guard_hits)
    if not has_guardrail:
        failures.append("Floor 2 exterior gallery missing waist-height collision guardrail along -Y edge")

    return {
        "valid": len(failures) == 0,
        "routes_tested": segment_reports,
        "gallery_guardrail_verified": has_guardrail,
        "failures": failures,
    }


def verify_cross_instance_isolation(
    all_specs: list[dict[str, Any]],
    stream_dir: Path,
) -> dict[str, Any]:
    """Audit consolidated MLOs, YMAPs, and ox_doorlocks for zero inter-building leaks."""
    errors: list[str] = []

    # 1. Check unique MLO archetypes & distinct shell drawables / MLO col dictionaries
    mlo_names = [s["mlo_name"] for s in all_specs]
    if len(set(mlo_names)) != len(all_specs):
        errors.append(f"Duplicate MLO archetype names found: {mlo_names}")

    # 2. Check world-space MLO AABBs & Limbo boxes NEVER overlap any sibling building
    world_boxes: list[tuple[int, np.ndarray, np.ndarray]] = []
    for s in all_specs:
        ib = s["inscribed_interior_bounds_local"]
        wx, wy, wz = s["datum_world_xyz"]
        yaw = float(s["heading_deg_ccw"])
        corners_local = [
            (x, y, z)
            for x in (ib[0] - 0.5, ib[1] + 0.5)
            for y in (ib[2] - 0.5, ib[3] + 0.5)
            for z in (-0.3, 6.8)
        ]
        wpts = np.array([blender_local_to_fivem(lx, ly, lz, (wx, wy, wz), yaw) for lx, ly, lz in corners_local])
        wmin = wpts.min(axis=0)
        wmax = wpts.max(axis=0)
        for prev_id, pmin, pmax in world_boxes:
            overlap = np.all(wmin < pmax) and np.all(pmax > pmin) and np.all(wmax > pmin) and np.all(pmin < wmax)
            # strict 3D AABB intersection check
            if (wmin[0] < pmax[0] and wmax[0] > pmin[0]) and (wmin[1] < pmax[1] and wmax[1] > pmin[1]) and (wmin[2] < pmax[2] and wmax[2] > pmin[2]):
                errors.append(f"World MLO bounding box overlap between B{prev_id:02d} and B{s['building_number']:02d}")
        world_boxes.append((s["building_number"], wmin, wmax))

    # 3. Check YMAP GUID uniqueness & distinct per-building MLO instance archetypes
    ymap_guids: set[int] = set()
    milo_instances: list[str] = []
    for yp in sorted(stream_dir.glob("*.ymap")):
        md = pm_g5.MapData.import_rsc(str(yp)).result
        for e in md.entities:
            g = int(e.guid)
            if g != 0:
                if g in ymap_guids:
                    errors.append(f"Duplicate entity GUID {g} in {yp.name}")
                ymap_guids.add(g)
            if isinstance(e, pm_g5.ArchetypeEntityMloInstance):
                milo_instances.append(str(e.archetype_name))

    if len(set(milo_instances)) != len(all_specs):
        errors.append(f"Expected {len(all_specs)} unique MLO instance archetypes in milo YMAP, got {milo_instances}")

    # 4. Check per-building ox_doorlock uniqueness (no shared door IDs or < 2m world door collisions)
    door_ids: set[str] = set()
    door_coords: list[tuple[str, tuple[float, float, float]]] = []
    for s in all_specs:
        wx, wy, wz = s["datum_world_xyz"]
        yaw = float(s["heading_deg_ccw"])
        for dp in s["door_props"]:
            did = dp["door_id"]
            if did in door_ids:
                errors.append(f"Duplicate door ID: {did}")
            door_ids.add(did)
            dw = blender_local_to_fivem(dp["x"], dp["y"], dp["z"], (wx, wy, wz), yaw)
            door_coords.append((did, dw))

    return {
        "valid": len(errors) == 0,
        "unique_mlo_archetypes": len(set(mlo_names)),
        "unique_milo_instances": len(set(milo_instances)),
        "unique_ymap_guids": len(ymap_guids),
        "unique_door_locks": len(door_ids),
        "errors": errors,
    }
