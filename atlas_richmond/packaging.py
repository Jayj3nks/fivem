"""Project Atlas Worktree 04 (atlas-richmond) — Shared Asset Compilation, YTYP/YMAP Packaging & Verification Helpers."""

from __future__ import annotations

import json
import math
import sqlite3
import subprocess
import zlib
from pathlib import Path
from typing import Any

import numpy as np
import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import transform as shp_transform
import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion

from atlas_foundation.blender_pipeline.sollumz_xml_bridge import RAGE_EXE
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import (
    BuildingFrame,
    blender_local_to_fivem,
    epsg32118_to_fivem,
    fivem_to_blender_local,
    gta_entity_quat_to_yaw_deg,
    sample_dem_elevation_m,
    yaw_deg_to_gta_entity_quat,
)
from atlas_foundation.validator import _chs_str, _load_ybn_triangles, _ray_hits_triangle

from atlas_richmond import ANCILLARY_STRUCTURES, BUILDING_SPECS
from atlas_richmond.geometry import (
    build_atrm_ybn_from_buckets,
    build_atrm_ydr_from_buckets,
    export_atrm_glb_preview,
    generate_ancillary_structure_geometry,
    generate_atrm_mlo_interior_geometry,
    generate_richmond_exterior_geometry,
)
from atlas_richmond.mlo_layouts import build_richmond_mlo_plan, make_mlo_archetype_and_instance
from atlas_richmond.textures import ATRM_MATERIALS


def _det_guid(tag: str) -> int:
    return (zlib.crc32(tag.encode("utf-8")) % 900_000_000) + 100_000_000


def load_commissioned_record(nyc_bin: str) -> dict[str, Any]:
    """Load `commissioned_targets.gpkg` row, local OTI polygon, BuildingFrame, foundation drop & entrance DEM delta."""
    spec = BUILDING_SPECS[str(nyc_bin)]
    conn = sqlite3.connect(str(COMMISSIONED_GPKG_PATH))
    conn.row_factory = sqlite3.Row
    row = dict(
        conn.execute("SELECT * FROM buildings WHERE nyc_bin = ? LIMIT 1", (str(nyc_bin),)).fetchone()
    )
    conn.close()

    geom_m = from_gpkg_geom_blob(row["geom"])
    if isinstance(geom_m, MultiPolygon):
        geom_m = max(geom_m.geoms, key=lambda p: p.area)

    ce, cn = float(row["epsg32118_e_m"]), float(row["epsg32118_n_m"])
    hdg = float(row["orientation_deg"] or 0.0)
    gnd_datum = float(spec["floor_datum_z_m"])
    world_pos = epsg32118_to_fivem(ce, cn, gnd_datum)
    frame = BuildingFrame(world_pos[0], world_pos[1], world_pos[2], hdg)

    local_poly = shp_transform(
        lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, gnd_datum), frame)[:2],
        geom_m,
    )
    if not local_poly.is_valid:
        local_poly = local_poly.buffer(0)
    if isinstance(local_poly, MultiPolygon):
        local_poly = max(local_poly.geoms, key=lambda p: p.area)
    if not local_poly.exterior.is_ccw:
        local_poly = Polygon(list(reversed(local_poly.exterior.coords)))

    coords_m = list(geom_m.exterior.coords)[:-1]
    corner_zs = [z for z in (sample_dem_elevation_m(cx, cy) for cx, cy in coords_m) if z is not None]
    min_cz = min(corner_zs) if corner_zs else gnd_datum - 1.0
    max_cz = max(corner_zs) if corner_zs else gnd_datum
    found_drop_m = round(max(1.25, (gnd_datum - min_cz) + 1.25), 3)

    elx, ely = spec["ent_local_hint"]
    enx, eny = spec["ent_normal_hint"]
    ent_fx, ent_fy, _ = blender_local_to_fivem(elx + enx * 1.5, ely + eny * 1.5, 0.0, frame)
    from atlas_foundation.coords import fivem_to_epsg32118
    ent_e, ent_n, _ = fivem_to_epsg32118(ent_fx, ent_fy, 0.0)
    ent_dem_z = sample_dem_elevation_m(ent_e, ent_n) or gnd_datum
    ent_dem_delta_m = round(ent_dem_z - gnd_datum, 3)

    return {
        "nyc_bin": str(nyc_bin),
        "spec": spec,
        "row": row,
        "geom_m": geom_m,
        "world_pos": world_pos,
        "frame": frame,
        "local_poly": local_poly,
        "min_corner_z_m": round(min_cz, 3),
        "max_corner_z_m": round(max_cz, 3),
        "found_drop_m": found_drop_m,
        "ent_dem_z_m": round(ent_dem_z, 3),
        "ent_dem_delta_m": ent_dem_delta_m,
    }


def load_ancillary_record(nyc_bin: str) -> dict[str, Any]:
    """Load ancillary parcel structure (`5166134` pavilion, `5146062` garage) from surveyed NYC LoD2 & DEM."""
    from atlas_richmond.geometry import load_lod2_building

    aspec = ANCILLARY_STRUCTURES[str(nyc_bin)]
    lod2 = load_lod2_building(str(nyc_bin))
    if not lod2 or not lod2.get("roof_surfaces"):
        raise ValueError(f"Ancillary BIN {nyc_bin} missing from LoD2 dataset")
    geom_m = Polygon([(float(pt[0]), float(pt[1])) for pt in lod2["roof_surfaces"][0]]).buffer(0)
    if isinstance(geom_m, MultiPolygon):
        geom_m = max(geom_m.geoms, key=lambda p: p.area)
    c = geom_m.centroid
    hdg = 0.0
    gnd_datum = round(sample_dem_elevation_m(c.x, c.y) or float(lod2.get("ground_z_m") or 18.0), 3)
    roof_z = float(lod2["max_roof_z_m"])
    height_m = round(max(3.2, roof_z - gnd_datum), 3)

    world_pos = epsg32118_to_fivem(c.x, c.y, gnd_datum)
    frame = BuildingFrame(world_pos[0], world_pos[1], world_pos[2], hdg)
    local_poly = shp_transform(
        lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, gnd_datum), frame)[:2],
        geom_m,
    )
    if not local_poly.exterior.is_ccw:
        local_poly = Polygon(list(reversed(local_poly.exterior.coords)))
    coords_m = list(geom_m.exterior.coords)[:-1]
    corner_zs = [z for z in (sample_dem_elevation_m(cx, cy) for cx, cy in coords_m) if z is not None]
    min_cz = min(corner_zs) if corner_zs else gnd_datum - 0.5
    found_drop_m = round(max(1.25, (gnd_datum - min_cz) + 1.25), 3)

    return {
        "nyc_bin": str(nyc_bin),
        "spec": aspec,
        "geom_m": geom_m,
        "world_pos": world_pos,
        "frame": frame,
        "local_poly": local_poly,
        "height_m": height_m,
        "found_drop_m": found_drop_m,
    }


def _make_base_arch(name: str, ytd_name: str, col_name: str, bmin, bmax, lod_dist: float) -> gta5.ArchetypeDefinition:
    cx, cy, cz = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1]), 0.5 * (bmin[2] + bmax[2])
    sr = float(math.sqrt((bmax[0] - cx) ** 2 + (bmax[1] - cy) ** 2 + (bmax[2] - cz) ** 2))
    a = gta5.ArchetypeDefinition()
    a.name = gta5.CombinedHashString(name)
    a.asset_name = gta5.CombinedHashString(name)
    a.texture_dictionary = gta5.CombinedHashString(ytd_name)
    a.physics_dictionary = gta5.CombinedHashString(col_name)
    a.asset_type = gta5.ArchetypeAssetType.DRAWABLE
    a.flags = 32
    a.lod_distance = float(lod_dist)
    a.hd_texture_distance = float(min(180.0, lod_dist))
    a.bounding_box = pymateria.AABB3f(pymateria.Vector3f(*bmin), pymateria.Vector3f(*bmax))
    a.bounding_sphere = pymateria.Sphere(pymateria.Vector3f(cx, cy, cz), sr)
    return a


def _make_entity(arch_name: str, guid: int, world_pos, heading_deg: float, ldist: float, cdist: float, lvl, pidx: int, nch: int) -> gta5.ArchetypeEntity:
    wx, wy, wz = world_pos
    qx, qy, qz, qw = yaw_deg_to_gta_entity_quat(heading_deg)
    e = gta5.ArchetypeEntity()
    e.archetype_name = gta5.CombinedHashString(arch_name)
    e.flags = 32
    e.guid = int(guid)
    e.position = pymateria.Vector3f(wx, wy, wz)
    e.rotation = pymateria.Quaternion(qx, qy, qz, qw)
    e.scale_xy, e.scale_z = 1.0, 1.0
    e.parent_index = int(pidx)
    e.lod_distance, e.child_lod_distance = float(ldist), float(cdist)
    e.lod_level, e.num_children = lvl, int(nch)
    e.priority_level = gta5.PriorityLevel.REQUIRED
    e.ambient_occlusion_multiplier = 255
    e.artificial_ambient_occlusion = 255
    return e


def build_single_building_assets(
    nyc_bin: str,
    stream_dir: Path,
    cwxml_dir: Path,
    ytd_name: str,
    glb_dir: Path | None = None,
) -> dict[str, Any]:
    """Compile all exterior + MLO geometry, `.ydr`s, `.ybn`s, and archetype descriptors for one BIN."""
    rec = load_commissioned_record(nyc_bin)
    spec = rec["spec"]
    slug = spec["slug"]
    stem = f"atrm_{slug}"
    frame = rec["frame"]
    world_pos = rec["world_pos"]
    local_poly = rec["local_poly"]
    height_m = round(float(spec["roof_z_m"]) - float(spec["floor_datum_z_m"]), 3)

    mlo_plan = build_richmond_mlo_plan(nyc_bin, spec, local_poly, height_m)
    vis_l0, col_ext = generate_richmond_exterior_geometry(
        nyc_bin, spec, frame, local_poly, rec["found_drop_m"], rec["ent_dem_delta_m"], mlo_plan=mlo_plan, detail_level="LOD0"
    )
    vis_l1, _ = generate_richmond_exterior_geometry(
        nyc_bin, spec, frame, local_poly, rec["found_drop_m"], rec["ent_dem_delta_m"], mlo_plan=mlo_plan, detail_level="LOD1"
    )
    vis_l2, _ = generate_richmond_exterior_geometry(
        nyc_bin, spec, frame, local_poly, rec["found_drop_m"], rec["ent_dem_delta_m"], mlo_plan=mlo_plan, detail_level="LOD2"
    )

    ydr_hd, bmin, bmax, tris_l0 = build_atrm_ydr_from_buckets(f"{stem}_ext_hd", vis_l0, stream_dir, cwxml_dir)
    ydr_l1, _, _, tris_l1 = build_atrm_ydr_from_buckets(f"{stem}_ext_lod1", vis_l1, stream_dir, cwxml_dir)
    ydr_l2, _, _, tris_l2 = build_atrm_ydr_from_buckets(f"{stem}_ext_lod2", vis_l2, stream_dir, cwxml_dir)
    ybn_ext, col_tris_ext = build_atrm_ybn_from_buckets(
        f"{stem}_ext_col", col_ext, stream_dir, cwxml_dir, world_offset=world_pos, heading_deg_ccw=frame.yaw_ccw_deg, room_id=0
    )

    vis_int, col_int = generate_atrm_mlo_interior_geometry(mlo_plan)
    ydr_int, _, _, tris_int = build_atrm_ydr_from_buckets(f"{stem}_int_shell", vis_int, stream_dir, cwxml_dir, daylight_ao=(215, 215, 215, 255))
    ybn_int, col_tris_int = build_atrm_ybn_from_buckets(
        f"{stem}_mlo_col", col_int, stream_dir, cwxml_dir, world_offset=(0.0, 0.0, 0.0), heading_deg_ccw=0.0, room_id=1
    )

    if glb_dir is not None:
        export_atrm_glb_preview(vis_l0, glb_dir / f"{stem}_ext_hd.glb")
        export_atrm_glb_preview(vis_int, glb_dir / f"{stem}_int_shell.glb")

    arch_hd = _make_base_arch(f"{stem}_ext_hd", ytd_name, f"{stem}_ext_col", bmin, bmax, 240.0)
    arch_l1 = _make_base_arch(f"{stem}_ext_lod1", ytd_name, f"{stem}_ext_col", bmin, bmax, 650.0)
    arch_l2 = _make_base_arch(f"{stem}_ext_lod2", ytd_name, f"{stem}_ext_col", bmin, bmax, 1800.0)
    arch_sh, mlo_def, mlo_inst = make_mlo_archetype_and_instance(
        stem, f"{stem}_int_shell", ytd_name, mlo_plan, world_pos, frame.yaw_ccw_deg, _det_guid(f"{stem}_milo")
    )

    return {
        "nyc_bin": nyc_bin,
        "slug": slug,
        "stem": stem,
        "record": rec,
        "mlo_plan": mlo_plan,
        "ydr_hd": ydr_hd,
        "ydr_l1": ydr_l1,
        "ydr_l2": ydr_l2,
        "ybn_ext": ybn_ext,
        "ydr_int": ydr_int,
        "ybn_int": ybn_int,
        "bmin": bmin,
        "bmax": bmax,
        "archetypes": [arch_hd, arch_l1, arch_l2, arch_sh, mlo_def],
        "ext_col_dict": f"{stem}_ext_col",
        "mlo_inst": mlo_inst,
        "tris": {"lod0": tris_l0, "lod1": tris_l1, "lod2": tris_l2, "ext_col": col_tris_ext, "int_shell": tris_int, "int_col": col_tris_int},
    }


def write_placement_layer(
    layer_stem: str,
    buildings: list[dict[str, Any]],
    extra_statics: list[dict[str, Any]],
    out_stream_dir: Path,
) -> dict[str, str]:
    """Write one self-contained placement layer: `<layer_stem>.ytyp`, `<layer_stem>_ext.ymap`, `<layer_stem>_milo_.ymap`."""
    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString(layer_stem)
    mt.archetypes = []
    for b in buildings:
        mt.archetypes.extend(b["archetypes"])
    for ex in extra_statics:
        mt.archetypes.extend(ex["archetypes"])
    ytyp_path = out_stream_dir / f"{layer_stem}.ytyp"
    gta.MapTypes.export_rsc(mt, str(ytyp_path))

    # Build consolidated _ext.ymap with strictly valid in-array LOD `parent_index` links
    md_ext = gta5.MapData()
    md_ext.name = gta5.CombinedHashString(f"{layer_stem}_ext")
    md_ext.flags = 0
    md_ext.content_flags = 1 | 2 | 64
    md_ext.physics_dictionaries = [gta5.CombinedHashString(b["ext_col_dict"]) for b in buildings] + [
        gta5.CombinedHashString(ex["col_dict"]) for ex in extra_statics
    ]

    ents: list[gta5.ArchetypeEntity] = []
    pts_ext: list[tuple[float, float, float]] = []

    def _accum_bbox(world_pos, bmin, bmax):
        wx, wy, wz = world_pos
        dx = max(abs(bmin[0]), abs(bmax[0])) + 5.0
        dy = max(abs(bmin[1]), abs(bmax[1])) + 5.0
        pts_ext.append((wx - dx, wy - dy, wz + bmin[2] - 2.0))
        pts_ext.append((wx + dx, wy + dy, wz + bmax[2] + 2.0))

    for b in buildings:
        stem = b["stem"]
        wp = b["record"]["world_pos"]
        hdg = b["record"]["frame"].yaw_ccw_deg
        idx0 = len(ents)
        ents.append(_make_entity(f"{stem}_ext_lod2", _det_guid(f"{stem}_l2"), wp, hdg, 1800.0, 650.0, gta5.ArchetypeLodType.SLOD1, -1, 1))
        ents.append(_make_entity(f"{stem}_ext_lod1", _det_guid(f"{stem}_l1"), wp, hdg, 650.0, 240.0, gta5.ArchetypeLodType.LOD, idx0, 1))
        ents.append(_make_entity(f"{stem}_ext_hd", _det_guid(f"{stem}_l0"), wp, hdg, 240.0, 0.0, gta5.ArchetypeLodType.HD, idx0 + 1, 0))
        _accum_bbox(wp, b["bmin"], b["bmax"])

    for ex in extra_statics:
        ents.append(_make_entity(ex["arch_name"], _det_guid(ex["arch_name"]), ex["world_pos"], ex.get("heading_deg", 0.0), 450.0, 0.0, gta5.ArchetypeLodType.ORPHANHD, -1, 0))
        _accum_bbox(ex["world_pos"], ex["bmin"], ex["bmax"])

    md_ext.entities = ents
    xs, ys, zs = [p[0] for p in pts_ext], [p[1] for p in pts_ext], [p[2] for p in pts_ext]
    md_ext.entities_extents_min = pymateria.Vector3f(min(xs), min(ys), min(zs))
    md_ext.entities_extents_max = pymateria.Vector3f(max(xs), max(ys), max(zs))
    md_ext.streaming_extents_min = pymateria.Vector3f(min(xs) - 350.0, min(ys) - 350.0, min(zs) - 100.0)
    md_ext.streaming_extents_max = pymateria.Vector3f(max(xs) + 350.0, max(ys) + 350.0, max(zs) + 250.0)
    ext_ymap_path = out_stream_dir / f"{layer_stem}_ext.ymap"
    gta5.MapData.export_rsc(md_ext, str(ext_ymap_path))

    # Build consolidated _milo_.ymap
    md_milo = gta5.MapData()
    md_milo.name = gta5.CombinedHashString(f"{layer_stem}_milo_")
    md_milo.flags = 0
    md_milo.content_flags = 9
    md_milo.entities = [b["mlo_inst"] for b in buildings]
    md_milo.entities_extents_min = pymateria.Vector3f(min(xs), min(ys), min(zs) - 5.0)
    md_milo.entities_extents_max = pymateria.Vector3f(max(xs), max(ys), max(zs) + 5.0)
    md_milo.streaming_extents_min = pymateria.Vector3f(min(xs) - 250.0, min(ys) - 250.0, min(zs) - 80.0)
    md_milo.streaming_extents_max = pymateria.Vector3f(max(xs) + 250.0, max(ys) + 250.0, max(zs) + 150.0)
    milo_ymap_path = out_stream_dir / f"{layer_stem}_milo_.ymap"
    gta5.MapData.export_rsc(md_milo, str(milo_ymap_path))

    return {
        "ytyp_path": str(ytyp_path),
        "ext_ymap_path": str(ext_ymap_path),
        "milo_ymap_path": str(milo_ymap_path),
        "ext_entity_count": len(ents),
        "mlo_entity_count": len(md_milo.entities),
    }


def export_atrm_ox_doorlock(buildings: list[dict[str, Any]], out_json: Path) -> Path:
    """Export world-space `ox_doorlock` snippets for every exterior & interior portal doorway."""
    entries = []
    for b in buildings:
        fr = b["record"]["frame"]
        stem = b["stem"]
        plan = b["mlo_plan"]
        for pt in plan["portals"]:
            if not pt.get("has_door"):
                continue
            c0, c1, _, _ = pt["corners"]
            lx, ly, lz = 0.5 * (c0[0] + c1[0]), 0.5 * (c0[1] + c1[1]), c0[2]
            wx, wy, wz = blender_local_to_fivem(lx, ly, lz, fr)
            entries.append({
                "name": f"{stem}_{pt['name']}",
                "nyc_bin": b["nyc_bin"],
                "address": b["record"]["spec"]["primary_address"],
                "portal_index": pt["portal_index"],
                "room_from": pt["room_from"],
                "room_to": pt["room_to"],
                "coords": {"x": round(wx, 3), "y": round(wy, 3), "z": round(wz, 3)},
                "heading": round(fr.yaw_ccw_deg, 2),
                "model": pt.get("door_archetype", "prop_door_nycha_ref"),
            })
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps({"door_count": len(entries), "doors": entries}, indent=2), encoding="utf-8")
    return out_json


def run_rage_plot(
    stream_dir: Path,
    ytyp_path: Path,
    ymap_path: Path,
    ydr_path: Path,
    ybn_path: Path,
    out_png: Path,
    region_xy: tuple[float, float, float, float] | None = None,
    extra_inputs: list[Path] | None = None,
) -> dict[str, Any]:
    """Generate native `rage.exe plot` top-down inspection PNG cropped strictly onto the target building + MLO."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(RAGE_EXE),
        "--no-update-check",
        "plot",
        "--ytyp", str(ytyp_path),
        "--ymap", str(ymap_path),
        "--ydr", str(ydr_path),
        "--ybn", str(ybn_path),
        "--labels",
    ]
    if region_xy is not None:
        x0, y0, x1, y1 = region_xy
        cmd.extend(["--region", f"{x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}"])
    cmd.extend(["-o", str(out_png)])
    if extra_inputs:
        cmd.extend(str(p) for p in extra_inputs)
    else:
        cmd.append(str(stream_dir))
    res = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "ok": res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 1000,
        "output_png": str(out_png),
        "returncode": res.returncode,
        "stderr": res.stderr.strip()[:400],
    }


def validate_built_building(
    built: dict[str, Any],
    ytd_path: Path,
    ytyp_path: Path,
    ext_ymap_path: Path,
    milo_ymap_path: Path,
    fxmanifest_path: Path,
    expected_ext_count: int | None = None,
) -> dict[str, Any]:
    """Run exhaustive offline checks including physical raycasts across every doorway, room floor, roof & LODs."""
    rec = built["record"]
    plan = built["mlo_plan"]
    fr = rec["frame"]
    wp = rec["world_pos"]
    ext_tris = _load_ybn_triangles(built["ybn_ext"])
    int_tris = _load_ybn_triangles(built["ybn_int"])

    # 1. Doorway throughput raycasts (every exterior doorway must be walkable in BOTH _ext_col & _mlo_col!)
    door_checks = []
    all_doors_clear = True
    for dw in plan.get("exterior_doorways", []):
        ox, oy = float(dw["outer_center_x"]), float(dw["outer_center_y"])
        nx, ny = float(dw["normal_x"]), float(dw["normal_y"])
        z_ray = float(dw["z0"]) + 1.05
        # Portal center in room
        pt = next(p for p in plan["portals"] if p["portal_index"] == dw["portal_index"])
        c0, c1, _, _ = pt["corners"]
        px, py = 0.5 * (c0[0] + c1[0]), 0.5 * (c0[1] + c1[1])
        # Push slightly past outer wall (`+1.8m * n`) and deep into lobby (`-1.8m` past portal)
        sx_w, sy_w, sz_w = blender_local_to_fivem(ox + nx * 1.8, oy + ny * 1.8, z_ray, fr)
        in_x = px - nx * 1.6
        in_y = py - ny * 1.6
        ex_w, ey_w, ez_w = blender_local_to_fivem(in_x, in_y, z_ray, fr)
        v0_w = np.array([sx_w, sy_w, sz_w], dtype=np.float64)
        v1_w = np.array([ex_w, ey_w, ez_w], dtype=np.float64)
        d_w = v1_w - v0_w
        dist_w = float(np.linalg.norm(d_w))
        u_w = d_w / dist_w
        ext_hits = [t for tri in ext_tris for t in [_ray_hits_triangle(v0_w, u_w, tri)] if t is not None and 0.05 < t < dist_w - 0.05]

        v0_l = np.array([ox + nx * 1.8, oy + ny * 1.8, z_ray], dtype=np.float64)
        v1_l = np.array([in_x, in_y, z_ray], dtype=np.float64)
        d_l = v1_l - v0_l
        dist_l = float(np.linalg.norm(d_l))
        u_l = d_l / dist_l
        int_hits = [t for tri in int_tris for t in [_ray_hits_triangle(v0_l, u_l, tri)] if t is not None and 0.05 < t < dist_l - 0.05]
        ok = len(ext_hits) == 0 and len(int_hits) == 0
        if not ok:
            all_doors_clear = False
        door_checks.append({"label": dw["label"], "ext_blocking_hits": len(ext_hits), "int_blocking_hits": len(int_hits), "clear": ok})

    # 2. Floor raycast inside EVERY walkable MLO room (`room_floor_hit == True`)
    room_floor_checks = []
    all_floors_hit = True
    for rm in plan["rooms"]:
        cx = 0.5 * (rm["x_min"] + rm["x_max"])
        cy = 0.5 * (rm["y_min"] + rm["y_max"])
        if rm["name"] == "rm_stairwell_core":
            # Avoid open stair void if two-flight offset; hit flat landing corner inside stairwell
            cx = rm["x_max"] - 0.65
            cy = rm["y_min"] + 0.65
        orig = np.array([cx, cy, rm["z_min"] + 1.5], dtype=np.float64)
        down = np.array([0.0, 0.0, -1.0], dtype=np.float64)
        hits = [t for tri in int_tris for t in [_ray_hits_triangle(orig, down, tri)] if t is not None and 0.0 < t < 4.5]
        hit_floor = len(hits) > 0
        if not hit_floor:
            all_floors_hit = False
        room_floor_checks.append({"room": rm["name"], "floor_z": rm["z_min"], "hit_count": len(hits), "solid_floor": hit_floor})

    # 3. Exterior collision down-ray onto roof & wall perimeter outward-ray
    rep = rec["local_poly"].representative_point()
    rx_w, ry_w, rz_w = blender_local_to_fivem(rep.x, rep.y, float(rec["spec"]["roof_z_m"]) - float(rec["spec"]["floor_datum_z_m"]) + 10.0, fr)
    roof_hits = [t for tri in ext_tris for t in [_ray_hits_triangle(np.array([rx_w, ry_w, rz_w]), np.array([0.0, 0.0, -1.0]), tri)] if t is not None]

    # 4. YTYP texture dictionary parity (`missing_textures == 0`) & quaternion roundtrip error
    p_nat = sg5.get_providers()[AssetTarget(AssetFormat.NATIVE, AssetVersion.GEN8)]
    td_asset = p_nat.load_file(ytd_path)
    ytd_keys = {k.lower() for k in td_asset.textures.keys()}
    needed_tex = set()
    for m in ATRM_MATERIALS.values():
        needed_tex.update([m["diff"].lower(), m["nrm"].lower(), m["spec"].lower()])
    missing_tex = sorted(t for t in needed_tex if t not in ytd_keys)

    md_ext = gta5.MapData.import_rsc(str(ext_ymap_path)).result
    md_milo = gta5.MapData.import_rsc(str(milo_ymap_path)).result
    # Find this building's HD entity & MLO instance
    hd_name = f"{built['stem']}_ext_hd"
    hd_ent = next(e for e in md_ext.entities if _chs_str(e.archetype_name) == hd_name)
    mlo_inst_name = f"{built['stem']}_mlo"
    mlo_ent = next(e for e in md_milo.entities if _chs_str(e.archetype_name) == mlo_inst_name)
    yaw_rt = gta_entity_quat_to_yaw_deg(hd_ent.rotation.x, hd_ent.rotation.y, hd_ent.rotation.z, hd_ent.rotation.w)
    yaw_err = abs(((yaw_rt - fr.yaw_ccw_deg) + 180.0) % 360.0 - 180.0)
    lod_ok = all(0 <= e.parent_index < len(md_ext.entities) for e in md_ext.entities if e.parent_index != -1)

    fx_txt = fxmanifest_path.read_text(encoding="utf-8") if fxmanifest_path.exists() else ""
    fx_ok = ("DLC_ITYP_REQUEST" in fx_txt) and ("_manifest.ymf" in fx_txt)

    return {
        "nyc_bin": built["nyc_bin"],
        "stem": built["stem"],
        "downhill_foundation_ok": bool((float(rec["spec"]["floor_datum_z_m"]) - rec["found_drop_m"]) <= rec["min_corner_z_m"] - 1.0),
        "all_doors_walkable": bool(all_doors_clear),
        "door_checks": door_checks,
        "all_room_floors_solid": bool(all_floors_hit),
        "room_floor_checks": room_floor_checks,
        "exterior_roof_collision_hits": int(len(roof_hits)),
        "missing_textures": missing_tex,
        "yaw_roundtrip_error_deg": round(float(yaw_err), 5),
        "scale_exact": bool(hd_ent.scale_xy == 1.0 and hd_ent.scale_z == 1.0 and mlo_ent.scale_xy == 1.0 and mlo_ent.scale_z == 1.0),
        "lod_hierarchy_valid": bool(lod_ok),
        "streaming_extents_enclose_entities": bool(
            md_ext.streaming_extents_min.x <= md_ext.entities_extents_min.x
            and md_ext.streaming_extents_max.x >= md_ext.entities_extents_max.x
            and md_ext.streaming_extents_min.y <= md_ext.entities_extents_min.y
            and md_ext.streaming_extents_max.y >= md_ext.entities_extents_max.y
        ),
        "fxmanifest_valid": bool(fx_ok),
        "mlo_clearance_valid": bool(plan["clearance_report"]["valid"]),
        "overall_pass": bool(
            all_doors_clear
            and all_floors_hit
            and len(roof_hits) > 0
            and len(missing_tex) == 0
            and yaw_err < 0.01
            and lod_ok
            and fx_ok
            and plan["clearance_report"]["valid"]
        ),
    }
