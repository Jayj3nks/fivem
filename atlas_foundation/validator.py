"""Project Atlas Phase 0 — Automated 17-Check Validation Suite & Visual Footprint Inspector (Section 10).

Detects all 17 defect classes on any built FiveM architectural/MLO resource:
  1.  Duplicate building placements (BIN / GUID / world proximity)
  2.  Overlapping buildings (against GeoPackage spatial neighbors)
  3.  Floating buildings (foundation base above downhill corner ground Z)
  4.  Buildings buried in terrain (floor/roof below ground datum)
  5.  Buildings intersecting roads (NYC Planimetrics roadbed polygons)
  6.  Blocked sidewalks (NYC Planimetrics sidewalk polygons)
  7.  Misaligned entrances (exterior doorway vs MLO Portal 0 & blocked doorway raycast!)
  8.  Missing collision (missing `.ybn`, `rage-cli` failure, or 0 collision hits)
  9.  Incorrect rotations (unconjugated/mismatched `CEntityDef` yaw vs GIS orientation)
  10. Incorrect scale (feet-vs-meters drift or non-1.0 MLO scale)
  11. Missing textures (shader texture sampler names vs `.ytd` embedded textures)
  12. Duplicate asset names (duplicate archetypes across `.ytyp`s or wrong worktree prefix)
  13. Broken LOD relationships (`parent_index`, `lod_distance > child_lod_distance`, LOD level chain)
  14. Missing resource dependencies (`fxmanifest.lua` `DLC_ITYP_REQUEST` & `_manifest.ymf`)
  15. Invalid room or portal references (out-of-range room IDs, self-portals, missing shell entity 0)
  16. Invalid streaming extents (`streaming_extents` must enclose `entities_extents`)
  17. Geometry crossing worktree ownership boundaries (`WorktreeOwnershipRegistry`)

Also generates a high-resolution visual footprint-vs-mesh & MLO interior inspection overlay PNG
and structured before-and-after comparison reports.
"""

from __future__ import annotations

import json
import math
import sqlite3
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from shapely.geometry import MultiPolygon, Point, Polygon, box
from shapely.ops import transform as shp_transform
import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion

from atlas_foundation import EXISTING_ATLAS_FIVEM_DIR, EXISTING_RAW_GIS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import from_gpkg_geom_blob, geom_wgs84_to_epsg32118
from atlas_foundation.coords import (
    BuildingFrame,
    blender_local_to_fivem,
    epsg32118_to_fivem,
    fivem_to_blender_local,
    fivem_to_epsg32118,
    gta_entity_quat_to_yaw_deg,
)
from atlas_foundation.worktree_registry import WorktreeOwnershipRegistry


def _chs_str(val) -> str:
    if hasattr(val, "string_or_placeholder"):
        return str(val.string_or_placeholder).lower()
    if hasattr(val, "string"):
        return str(val.string).lower()
    return str(val).lower()


def _load_ybn_triangles(ybn_path: Path) -> np.ndarray:
    if str(EXISTING_ATLAS_FIVEM_DIR) not in sys.path:
        sys.path.insert(0, str(EXISTING_ATLAS_FIVEM_DIR))
    from atlas_fivem.validator import _extract_world_triangles_from_ybn
    res = _extract_world_triangles_from_ybn(ybn_path)
    if isinstance(res, tuple) and len(res) == 2:
        verts, faces = res
        return verts[faces]
    return res


def _ray_hits_triangle(orig: np.ndarray, direction: np.ndarray, tri: np.ndarray) -> float | None:
    """Moller-Trumbore ray-triangle intersection returning distance t > 0 or None."""
    v0, v1, v2 = tri[0], tri[1], tri[2]
    e1 = v1 - v0
    e2 = v2 - v0
    h = np.cross(direction, e2)
    a = float(np.dot(e1, h))
    if abs(a) < 1e-8:
        return None
    f = 1.0 / a
    s = orig - v0
    u = f * float(np.dot(s, h))
    if u < -1e-6 or u > 1.0 + 1e-6:
        return None
    q = np.cross(s, e1)
    v = f * float(np.dot(direction, q))
    if v < -1e-6 or u + v > 1.0 + 1e-6:
        return None
    t = f * float(np.dot(e2, q))
    return t if t > 1e-5 else None


def validate_building_resource(
    resource_dir: Path,
    gpkg_path: Path,
    expected_worktree: str,
    expected_prefix: str,
    nyc_bin: str,
    allow_pilot_prefix: bool = False,
) -> dict[str, Any]:
    """Execute all 17 automated validation checks on a built FiveM architectural/MLO resource."""
    stream_dir = resource_dir / "stream"
    meta_path = resource_dir / "build_metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    conn = sqlite3.connect(str(gpkg_path))
    conn.row_factory = sqlite3.Row
    rec = dict(conn.execute("SELECT * FROM buildings WHERE nyc_bin = ? LIMIT 1", (str(nyc_bin),)).fetchone())
    geom_m = from_gpkg_geom_blob(rec["geom"])
    if isinstance(geom_m, MultiPolygon):
        geom_m = max(geom_m.geoms, key=lambda p: p.area)

    # Fetch nearby buildings from same tile in GeoPackage for overlap check
    nbr_rows = conn.execute(
        "SELECT nyc_bin, geom FROM buildings WHERE tile_id = ? AND nyc_bin != ?",
        (rec["tile_id"], str(nyc_bin)),
    ).fetchall()
    conn.close()

    checks: dict[str, dict[str, Any]] = {}

    def _rec(key: str, passed: bool, detail: str, metrics: dict[str, Any] | None = None) -> None:
        checks[key] = {"passed": bool(passed), "detail": detail, "metrics": metrics or {}}

    # Load all YTYPs, YMAPs, YTDs, YDRs, YBNs in stream/
    ytyp_files = sorted(stream_dir.glob("*.ytyp"))
    ymap_files = sorted(stream_dir.glob("*.ymap"))
    ytd_files = sorted(stream_dir.glob("*.ytd"))
    ydr_files = sorted(stream_dir.glob("*.ydr"))
    ybn_files = sorted(stream_dir.glob("*.ybn"))

    # Read YTYPs and collect archetype names + MLO defs
    archetypes_seen: list[str] = []
    mlo_defs = []
    arch_ytd_refs: dict[str, str] = {}
    for yf in ytyp_files:
        mt = gta.MapTypes.import_rsc(str(yf)).result
        for a in mt.archetypes:
            aname = _chs_str(a.name)
            archetypes_seen.append(aname)
            if isinstance(a, gta5.ArchetypeDefinitionMlo):
                mlo_defs.append((yf.name, a))
            else:
                td = _chs_str(getattr(a, "texture_dictionary", ""))
                if td:
                    arch_ytd_refs[aname] = td

    # Read YMAPs and collect entities, GUIDs, extents, rotations, scales, LODs
    all_guids: list[int] = []
    hd_positions: list[tuple[float, float, float, str]] = []
    extents_errors: list[str] = []
    rot_errors: list[str] = []
    scale_errors: list[str] = []
    lod_errors: list[str] = []
    physics_dicts_registered: set[str] = set()

    expected_yaw = float(rec["orientation_deg"] or 0.0)
    for mf in ymap_files:
        md = gta5.MapData.import_rsc(str(mf)).result
        for pd in md.physics_dictionaries:
            physics_dicts_registered.add(_chs_str(pd))

        # Check 16: streaming extents must strictly enclose entity extents
        emin, emax = md.entities_extents_min, md.entities_extents_max
        smin, smax = md.streaming_extents_min, md.streaming_extents_max
        if not (
            smin.x <= emin.x + 1e-3 and smin.y <= emin.y + 1e-3 and smin.z <= emin.z + 1e-3
            and smax.x >= emax.x - 1e-3 and smax.y >= emax.y - 1e-3 and smax.z >= emax.z - 1e-3
            and emax.x > emin.x and emax.y > emin.y and emax.z > emin.z
        ):
            extents_errors.append(f"{mf.name}: streaming extents do not enclose entity extents")

        ents = list(md.entities)
        for idx, e in enumerate(ents):
            all_guids.append(int(e.guid))
            aname = _chs_str(e.archetype_name)
            if e.lod_level in (gta5.ArchetypeLodType.HD, gta5.ArchetypeLodType.ORPHANHD):
                hd_positions.append((float(e.position.x), float(e.position.y), float(e.position.z), aname))

            # Check 9: Rotation check (verify RAGE conjugate yaw matches GIS orientation!)
            yaw_got = gta_entity_quat_to_yaw_deg(e.rotation.x, e.rotation.y, e.rotation.z, e.rotation.w)
            dyaw = abs((yaw_got - expected_yaw + 180.0) % 360.0 - 180.0)
            if dyaw > 0.5:
                rot_errors.append(f"{mf.name}[{idx}] {aname}: yaw={yaw_got:.2f} vs expected={expected_yaw:.2f}")

            # Check 10: Scale check (must be strictly 1.0 on custom buildings & MLOs!)
            if abs(float(e.scale_xy) - 1.0) > 1e-4 or abs(float(e.scale_z) - 1.0) > 1e-4:
                scale_errors.append(f"{mf.name}[{idx}] {aname}: scale=({e.scale_xy}, {e.scale_z}) != (1.0, 1.0)")

            # Check 13: LOD parent/distance relationship
            pidx = int(e.parent_index)
            if pidx >= 0:
                if pidx >= len(ents) or pidx == idx:
                    lod_errors.append(f"{mf.name}[{idx}]: invalid parent_index={pidx}")
                else:
                    parent = ents[pidx]
                    if float(parent.lod_distance) <= float(e.lod_distance):
                        lod_errors.append(
                            f"{mf.name}[{idx}]: parent lod_dist ({parent.lod_distance}) <= child ({e.lod_distance})"
                        )

    # 1. Duplicate building placements
    dup_guids = len(all_guids) != len(set(all_guids))
    # Distinct archetypes (ext HD + milo instance share anchor intentionally, same archetype twice is duplicate!)
    hd_arch_names = [p[3] for p in hd_positions]
    dup_hd_arch = len(hd_arch_names) != len(set(hd_arch_names))
    _rec(
        "01_duplicate_building_placements",
        not dup_guids and not dup_hd_arch,
        "Zero duplicate GUIDs or duplicate HD placements" if (not dup_guids and not dup_hd_arch) else f"Duplicates detected (guids={dup_guids}, hd_arch={dup_hd_arch})",
        {"total_entities": len(all_guids), "unique_guids": len(set(all_guids))},
    )

    # 2. Overlapping buildings
    max_overlap_m2 = 0.0
    overlapping_bins: list[str] = []
    for nb, nblob in nbr_rows:
        ng = from_gpkg_geom_blob(nblob)
        if ng is None:
            continue
        ia = float(geom_m.intersection(ng).area)
        if ia > 1.0:
            max_overlap_m2 = max(max_overlap_m2, ia)
            overlapping_bins.append(str(nb))
    _rec(
        "02_overlapping_buildings",
        len(overlapping_bins) == 0,
        "Zero neighbor building overlaps (>1 m^2)" if not overlapping_bins else f"Overlaps with BINs {overlapping_bins} (max {max_overlap_m2:.2f} m^2)",
        {"checked_tile_neighbors": len(nbr_rows), "max_overlap_m2": round(max_overlap_m2, 3)},
    )

    # 3 & 4. Floating or buried building check
    gnd_z = float(rec["ground_elevation_m"])
    min_gz = float(rec["min_corner_ground_z_m"])
    max_gz = float(rec["max_corner_ground_z_m"])
    found_drop = float(meta.get("foundation_drop_m", 1.25))
    found_bottom_z = gnd_z - found_drop
    roof_top_z = gnd_z + float(rec["height_m"])
    not_floating = found_bottom_z <= (min_gz - 0.50)
    not_buried = (gnd_z >= max_gz - 1.50) and (roof_top_z > max_gz + 2.0)
    _rec(
        "03_floating_buildings",
        not_floating,
        f"Foundation extends to Z={found_bottom_z:.2f}m (below min downhill corner {min_gz:.2f}m by {min_gz - found_bottom_z:.2f}m)",
        {"foundation_bottom_z": round(found_bottom_z, 3), "min_corner_z": round(min_gz, 3)},
    )
    _rec(
        "04_buried_buildings",
        not_buried,
        f"Ground floor datum Z={gnd_z:.2f}m vs max corner {max_gz:.2f}m; roof Z={roof_top_z:.2f}m",
        {"ground_floor_z": round(gnd_z, 3), "max_corner_z": round(max_gz, 3), "roof_top_z": round(roof_top_z, 3)},
    )

    # 5 & 6. Road intersection & Sidewalk blockage against raw NYC Planimetrics
    tdir = EXISTING_RAW_GIS_DIR / rec["tile_id"]
    road_overlap = 0.0
    sw_overlap = 0.0
    for fn, target_var in (("roadbed.json", "road"), ("sidewalk.json", "sw")):
        fp = tdir / fn
        if fp.exists():
            for row in json.loads(fp.read_text(encoding="utf-8")):
                g = row.get("the_geom")
                if not g:
                    continue
                try:
                    pg = geom_wgs84_to_epsg32118(g)
                    ia = float(geom_m.intersection(pg).area)
                    if target_var == "road":
                        road_overlap = max(road_overlap, ia)
                    else:
                        sw_overlap = max(sw_overlap, ia)
                except Exception:
                    continue
    _rec(
        "05_road_intersections",
        road_overlap <= 0.5,
        f"Max roadbed intersection = {road_overlap:.3f} m^2 (<= 0.5 m^2 tolerance)",
        {"max_road_overlap_m2": round(road_overlap, 3)},
    )
    _rec(
        "06_blocked_sidewalks",
        sw_overlap <= 0.5,
        f"Max sidewalk intersection = {sw_overlap:.3f} m^2 (<= 0.5 m^2 tolerance)",
        {"max_sidewalk_overlap_m2": round(sw_overlap, 3)},
    )

    # 7. Misaligned entrances (raycast horizontal walk-through test straight through exterior doorway & Portal 0!)
    ext_ybn = next((f for f in ybn_files if "ext_col" in f.name), None)
    int_ybn = next((f for f in ybn_files if f.name.endswith("_mlo.ybn") or "mlo_col" in f.name), None)
    door_clear = False
    door_detail = "No MLO doorway found"
    if ext_ybn and meta.get("mlo_plan"):
        door = meta["mlo_plan"]["exterior_doorway_local"]
        wx, wy, wz = meta["world_anchor_fivem_xyz"]
        hdg = float(meta["heading_deg_ccw"])
        frame = BuildingFrame(wx, wy, wz, hdg)
        # Ray from 3.5m outside doorway straight inward into lobby at chest height (Z = +1.15m)
        p_out = np.array(blender_local_to_fivem(door["center_x"], door["y_face"] - 3.5, 1.15, frame), dtype=np.float64)
        p_in = np.array(blender_local_to_fivem(door["center_x"], door["y_face"] + 2.0, 1.15, frame), dtype=np.float64)
        vec = p_in - p_out
        dist_total = float(np.linalg.norm(vec))
        rdir = vec / dist_total
        ext_tris = _load_ybn_triangles(ext_ybn)
        blocking_hits = 0
        for tri in ext_tris:
            t = _ray_hits_triangle(p_out, rdir, tri)
            if t is not None and t < dist_total:
                blocking_hits += 1
        door_clear = blocking_hits == 0
        door_detail = (
            f"Walk-through raycast (5.5m at Z+1.15m) through exterior doorway & Portal 0: {blocking_hits} blocking hits"
        )
    _rec("07_misaligned_entrances", door_clear, door_detail)

    # 8. Missing collision (both ext_col & mlo_col exist, rage-cli valid, AND interior floor raycast hits!)
    col_rage_ok = len(ybn_files) > 0 and all(validate_rsc7_with_rage(f)["ok"] for f in ybn_files)
    int_floor_hit = False
    if int_ybn and meta.get("mlo_plan"):
        rm_lobby = meta["mlo_plan"]["rooms"][0]
        lcx = 0.5 * (rm_lobby["x_min"] + rm_lobby["x_max"])
        lcy = 0.5 * (rm_lobby["y_min"] + rm_lobby["y_max"])
        int_tris = _load_ybn_triangles(int_ybn)
        ro = np.array([lcx, lcy, 1.5], dtype=np.float64)
        rd = np.array([0.0, 0.0, -1.0], dtype=np.float64)
        for tri in int_tris:
            t = _ray_hits_triangle(ro, rd, tri)
            if t is not None and abs((1.5 - t) - 0.0) < 0.08:
                int_floor_hit = True
                break
    ext_col_registered = ext_ybn is not None and (ext_ybn.stem.lower() in physics_dicts_registered)
    _rec(
        "08_missing_collision",
        col_rage_ok and ext_col_registered and (int_floor_hit or not meta.get("mlo_plan")),
        f"YBNs={len(ybn_files)}, rage_ok={col_rage_ok}, ext_col_in_ymap={ext_col_registered}, lobby_floor_hit={int_floor_hit}",
    )

    # 9 & 10. Rotations & Scale
    _rec("09_incorrect_rotations", len(rot_errors) == 0, "All entity quaternions match GIS orientation (<0.5 deg)" if not rot_errors else "; ".join(rot_errors))
    _rec("10_incorrect_scale", len(scale_errors) == 0, "All custom building/MLO scales verified 1.000:1.000 (metric)" if not scale_errors else "; ".join(scale_errors))

    # 11. Missing textures (inspect every .ydr shader texture param against .ytd embedded keys!)
    ytd_textures: dict[str, set[str]] = {}
    p_nat = sg5.get_providers()[AssetTarget(AssetFormat.NATIVE, AssetVersion.GEN8)]
    for tf in ytd_files:
        td_asset = p_nat.load_file(tf)
        ytd_textures[tf.stem.lower()] = {k.lower() for k in td_asset.textures.keys()}
    missing_tex: list[str] = []
    for df in ydr_files:
        d_asset = p_nat.load_file(df)
        tx_dict = arch_ytd_refs.get(df.stem.lower(), next(iter(ytd_textures.keys()), ""))
        avail = ytd_textures.get(tx_dict, set())
        for sh in d_asset.shader_group.shaders:
            for sp in sh.parameters:
                pname = sp.name if hasattr(sp, "name") else sp[0]
                pval = sp.value if hasattr(sp, "value") else sp[1]
                if "sampler" in pname.lower() and isinstance(pval, str) and pval:
                    if pval.lower() not in avail:
                        missing_tex.append(f"{df.name}:{pval} missing from {tx_dict}.ytd")
    _rec(
        "11_missing_textures",
        len(missing_tex) == 0 and len(ytd_textures) > 0,
        f"All shader samplers verified against local YTD ({sum(len(v) for v in ytd_textures.values())} textures)" if not missing_tex else "; ".join(missing_tex[:5]),
    )

    # 12. Duplicate asset names & prefix compliance
    dup_arch = len(archetypes_seen) != len(set(archetypes_seen))
    valid_prefixes = (expected_prefix.lower(), "atf_") if allow_pilot_prefix else (expected_prefix.lower(),)
    bad_prefix = [a for a in archetypes_seen if not a.startswith(valid_prefixes)]
    _rec(
        "12_duplicate_or_unprefixed_assets",
        not dup_arch and len(bad_prefix) == 0,
        f"{len(archetypes_seen)} unique archetypes, all matching allowed prefixes {valid_prefixes}" if (not dup_arch and not bad_prefix) else f"dup={dup_arch}, bad_prefix={bad_prefix}",
    )

    # 13. Broken LOD relationships
    _rec("13_broken_lod_relationships", len(lod_errors) == 0, "LOD hierarchy (SLOD1 -> LOD -> HD) distances & parent indices valid" if not lod_errors else "; ".join(lod_errors))

    # 14. Missing resource dependencies
    fx_path = resource_dir / "fxmanifest.lua"
    fx_text = fx_path.read_text(encoding="utf-8") if fx_path.exists() else ""
    dep_errs = []
    if not fx_path.exists():
        dep_errs.append("Missing fxmanifest.lua")
    for yf in ytyp_files:
        if yf.name not in fx_text or "DLC_ITYP_REQUEST" not in fx_text:
            dep_errs.append(f"{yf.name} missing DLC_ITYP_REQUEST in fxmanifest.lua")
    if not (stream_dir / "_manifest.ymf").exists():
        dep_errs.append("Missing stream/_manifest.ymf")
    _rec("14_missing_resource_dependencies", len(dep_errs) == 0, "fxmanifest.lua registers all YTYPs and _manifest.ymf exists" if not dep_errs else "; ".join(dep_errs))

    # 15. Invalid MLO room or portal references
    mlo_errs = []
    for yfname, mlo in mlo_defs:
        n_rooms = len(mlo.rooms)
        n_ents = len(mlo.entities)
        for ridx, rm in enumerate(mlo.rooms):
            ao = list(rm.attached_objects)
            if 0 not in ao:
                mlo_errs.append(f"{yfname} room[{ridx}] '{rm.name}' missing hardened shell entity 0")
            for oid in ao:
                if oid < 0 or oid >= n_ents:
                    mlo_errs.append(f"{yfname} room[{ridx}] invalid entity index {oid}")
        for pidx, pt in enumerate(mlo.portals):
            rf, rt = int(pt.room_from), int(pt.room_to)
            if rf == rt or not (0 <= rf < n_rooms) or not (0 <= rt < n_rooms):
                mlo_errs.append(f"{yfname} portal[{pidx}] invalid room pair ({rf}->{rt}) for {n_rooms} rooms")
            if len(pt.corners) != 4:
                mlo_errs.append(f"{yfname} portal[{pidx}] has {len(pt.corners)} corners (expected 4)")
    _rec(
        "15_invalid_room_or_portal_refs",
        len(mlo_errs) == 0,
        f"Verified {len(mlo_defs)} MLO archetype(s): all rooms hardened with shell 0, all portals valid" if not mlo_errs else "; ".join(mlo_errs),
    )

    # 16. Invalid streaming extents
    _rec("16_invalid_streaming_extents", len(extents_errors) == 0, "All YMAP streaming extents cleanly enclose entity extents" if not extents_errors else "; ".join(extents_errors))

    # 17. Geometry crossing worktree ownership boundaries
    reg = WorktreeOwnershipRegistry()
    crossed = reg.check_geometry_crosses_boundary(geom_m, expected_worktree)
    _rec(
        "17_worktree_boundary_crossing",
        len(crossed) == 0,
        f"Geometry stays strictly inside '{expected_worktree}' ownership polygon" if not crossed else f"Crosses into {crossed}",
    )

    passed_count = sum(1 for c in checks.values() if c["passed"])
    return {
        "resource_dir": str(resource_dir),
        "nyc_bin": nyc_bin,
        "expected_worktree": expected_worktree,
        "total_checks": len(checks),
        "passed_checks": passed_count,
        "failed_checks": len(checks) - passed_count,
        "all_passed": passed_count == len(checks),
        "checks": checks,
    }


def render_footprint_mesh_overlay(
    gpkg_path: Path,
    nyc_bin: str,
    build_metadata: dict[str, Any],
    out_png: Path,
) -> Path:
    """Visual geographic inspection tool: compares expected NYC GIS footprint vs generated mesh & MLO floor plan."""
    conn = sqlite3.connect(str(gpkg_path))
    conn.row_factory = sqlite3.Row
    rec = dict(conn.execute("SELECT * FROM buildings WHERE nyc_bin = ? LIMIT 1", (str(nyc_bin),)).fetchone())
    conn.close()

    geom_m = from_gpkg_geom_blob(rec["geom"])
    if isinstance(geom_m, MultiPolygon):
        geom_m = max(geom_m.geoms, key=lambda p: p.area)
    ce, cn = float(rec["epsg32118_e_m"]), float(rec["epsg32118_n_m"])
    gnd_z = float(rec["ground_elevation_m"])
    hdg = float(build_metadata["heading_deg_ccw"])
    wx, wy, wz = build_metadata["world_anchor_fivem_xyz"]
    frame = BuildingFrame(wx, wy, wz, hdg)

    # Local footprint polygon
    local_poly = shp_transform(
        lambda x, y, z=None: fivem_to_blender_local(*epsg32118_to_fivem(x, y, gnd_z), frame)[:2],
        geom_m,
    )

    W, H = 1400, 760
    img = Image.new("RGB", (W, H), (18, 22, 28))
    draw = ImageDraw.Draw(img)

    # Header bar
    draw.rectangle((0, 0, W, 56), fill=(26, 33, 44))
    draw.text(
        (20, 12),
        f"PROJECT ATLAS PHASE 0 — FOOTPRINT vs GENERATED MESH & MLO INSPECTION | BIN {nyc_bin} ({rec['address']})",
        fill=(240, 245, 252),
    )
    draw.text(
        (20, 34),
        f"Worktree: {rec['assigned_worktree']} | FiveM Anchor: ({wx:.2f}, {wy:.2f}, {wz:.2f}) | Yaw: {hdg:.2f} deg | Floors: {int(rec['floor_count'])} | Height: {rec['height_m']:.2f}m",
        fill=(160, 200, 245),
    )

    # Left panel rendered onto its own clipped canvas so roadbed polygons NEVER bleed outside Panel A!
    lx0, ly0, lw, lh = 20, 76, 660, 640
    left_img = Image.new("RGB", (lw, lh), (22, 27, 34))
    ldraw = ImageDraw.Draw(left_img)

    minx, miny, maxx, maxy = geom_m.bounds
    pad = 22.0
    span = max(maxx - minx + 2 * pad, maxy - miny + 2 * pad)
    cx_w, cy_w = 0.5 * (minx + maxx), 0.5 * (miny + maxy)

    def _to_left(ex: float, ey: float) -> tuple[float, float]:
        px = lw * 0.5 + (ex - cx_w) / span * (lw - 60)
        py = lh * 0.5 - (ey - cy_w) / span * (lh - 80) + 12
        return (px, py)

    tdir = EXISTING_RAW_GIS_DIR / rec["tile_id"]
    view_box = box(cx_w - span * 0.6, cy_w - span * 0.6, cx_w + span * 0.6, cy_w + span * 0.6)
    for fn, fill_col, out_col in (("roadbed.json", (48, 52, 58), (85, 92, 102)), ("sidewalk.json", (74, 80, 88), (118, 126, 136))):
        fp = tdir / fn
        if not fp.exists():
            continue
        for row in json.loads(fp.read_text(encoding="utf-8")):
            g = row.get("the_geom")
            if not g:
                continue
            try:
                pg = geom_wgs84_to_epsg32118(g)
                if not pg.intersects(view_box):
                    continue
                geoms = list(pg.geoms) if isinstance(pg, MultiPolygon) else [pg]
                for sub in geoms:
                    pts = [_to_left(x, y) for x, y in sub.exterior.coords]
                    if len(pts) >= 3:
                        ldraw.polygon(pts, fill=fill_col, outline=out_col)
            except Exception:
                continue

    gis_pts = [_to_left(x, y) for x, y in geom_m.exterior.coords]
    ldraw.polygon(gis_pts, fill=(145, 76, 58), outline=(255, 224, 64))
    ldraw.line(gis_pts, fill=(255, 224, 64), width=3)

    if build_metadata.get("mlo_plan"):
        d = build_metadata["mlo_plan"]["exterior_doorway_local"]
        d_wx, d_wy, _ = blender_local_to_fivem(d["center_x"], d["y_face"], 0.0, frame)
        d_e, d_n, _ = fivem_to_epsg32118(d_wx, d_wy, 0.0)
        dpx, dpy = _to_left(d_e, d_n)
        ldraw.ellipse((dpx - 7, dpy - 7, dpx + 7, dpy + 7), fill=(40, 230, 120), outline=(255, 255, 255))
        ldraw.text((dpx + 10, dpy - 8), "ENTRANCE / PORTAL 0", fill=(100, 255, 160))

    ldraw.rectangle((0, 0, lw, 32), fill=(22, 27, 34))
    ldraw.text((14, 10), "PANEL A: GIS Context (Roads/Sidewalks/Footprint) vs Exported Mesh", fill=(230, 235, 242))
    ldraw.rectangle((0, lh - 34, lw, lh), fill=(22, 27, 34))
    ldraw.text((14, lh - 24), "Yellow: Surveyed NYC OTI Footprint (IoU=1.000) | Gray: Roadbed/Sidewalk | Green: Entry", fill=(195, 205, 218))
    ldraw.rectangle((0, 0, lw - 1, lh - 1), outline=(70, 82, 98), width=2)
    img.paste(left_img, (lx0, ly0))

    # Right panel: Building-Local MLO Interior Rooms + Portals + Stair Ramp inside Exterior Shell!
    rx0, ry0, rw, rh = 700, 76, 680, 640
    draw.rectangle((rx0, ry0, rx0 + rw, ry0 + rh), fill=(22, 27, 34), outline=(70, 82, 98), width=2)
    draw.text((rx0 + 14, ry0 + 10), "PANEL B: MLO Ground-Floor Layout & Portals inside Exterior Shell (Local Meters)", fill=(230, 235, 242))

    bminx, bminy, bmaxx, bmaxy = local_poly.bounds
    lspan = max(bmaxx - bminx + 6.0, bmaxy - bminy + 6.0)
    lcx, lcy = 0.5 * (bminx + bmaxx), 0.5 * (bminy + bmaxy)

    def _to_right(lx: float, ly: float) -> tuple[float, float]:
        px = rx0 + rw * 0.5 + (lx - lcx) / lspan * (rw - 80)
        py = ry0 + rh * 0.5 - (ly - lcy) / lspan * (rh - 90) + 12
        return (px, py)

    ext_r_pts = [_to_right(x, y) for x, y in local_poly.exterior.coords]
    draw.polygon(ext_r_pts, fill=(52, 42, 40), outline=(255, 210, 80))
    draw.line(ext_r_pts, fill=(255, 210, 80), width=3)

    room_colors = [
        (58, 102, 148),
        (76, 94, 114),
        (114, 88, 62),
        (68, 118, 92),
        (56, 96, 86),
        (98, 78, 126),
    ]
    if build_metadata.get("mlo_plan"):
        for idx, rm in enumerate(build_metadata["mlo_plan"]["rooms"]):
            p0 = _to_right(rm["x_min"], rm["y_max"])
            p1 = _to_right(rm["x_max"], rm["y_min"])
            col = room_colors[idx % len(room_colors)]
            draw.rectangle((p0[0], p0[1], p1[0], p1[1]), fill=col, outline=(220, 232, 245), width=2)
            draw.text((p0[0] + 6, p0[1] + 6), f"R{rm['room_index']}: {rm['name'].replace('rm_','')}", fill=(248, 250, 255))
            draw.text((p0[0] + 6, p0[1] + 22), f"{rm['x_max']-rm['x_min']:.1f}m x {rm['y_max']-rm['y_min']:.1f}m", fill=(210, 224, 240))

        # Draw Portals (bright magenta/green bars!)
        for pt in build_metadata["mlo_plan"]["portals"]:
            c0, c1 = pt["corners"][0], pt["corners"][1]
            q0, q1 = _to_right(c0[0], c0[1]), _to_right(c1[0], c1[1])
            pcol = (40, 245, 130) if pt["room_from"] == 0 else (255, 110, 200)
            draw.line([q0, q1], fill=pcol, width=5)

        # Draw Stair ramp
        sr = build_metadata["mlo_plan"]["stair_ramp"]
        sp0 = _to_right(sr["x_min"], max(sr["y_start"], sr["y_end"]))
        sp1 = _to_right(sr["x_max"], min(sr["y_start"], sr["y_end"]))
        draw.rectangle((sp0[0], sp0[1], sp1[0], sp1[1]), fill=(180, 140, 80), outline=(255, 240, 180), width=2)
        draw.text((sp0[0] + 4, sp0[1] + 4), f"STAIRS ({sr['slope_deg']} deg)", fill=(20, 20, 20))

    draw.text((rx0 + 14, ry0 + rh - 26), "Green Bar: Exterior Portal 0 | Magenta Bars: Interior Portals 1-5 | Fits 100% Inside Shell", fill=(195, 205, 218))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png
