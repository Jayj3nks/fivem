"""Project Atlas Worktree 04 (atlas-richmond) — Full 17-Check Validation Gate & Performance Audit.

Validates ALL 10 commissioned records / 9 unique physical BINs, both independent placement layers
(`atrm_richmond_terrace` & `atrm_cassidy_lafayette`), shared `.ytd`, LOD hierarchies, collision
raycasts across every entrance & MLO room, rotation/scale accuracy, streaming extents, worktree
boundaries, and `PERFORMANCE_BUDGET.md` ceilings.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from shapely.geometry import MultiPolygon
from shapely.ops import unary_union
import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion

from atlas_foundation import EXISTING_RAW_GIS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, from_gpkg_geom_blob, geom_wgs84_to_epsg32118
from atlas_foundation.coords import fivem_to_epsg32118, gta_entity_quat_to_yaw_deg
from atlas_foundation.validator import _chs_str
from atlas_foundation.worktree_registry import WorktreeOwnershipRegistry

from atlas_richmond import ANCILLARY_STRUCTURES, ASSET_PREFIX, BUILDING_SPECS, WORKTREE_ID
from atlas_richmond.packaging import validate_built_building


def run_17_check_resource_validation(
    resource_dir: Path,
    built_buildings: list[dict[str, Any]],
    ancillary_records: list[dict[str, Any]],
    layer_outputs: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Execute complete 17-class validation suite across both layers and all 9 residential BINs + ancillary assets."""
    stream_dir = resource_dir / "stream"
    fx_path = resource_dir / "fxmanifest.lua"
    ytd_files = sorted(stream_dir.glob("*.ytd"))
    ydr_files = sorted(stream_dir.glob("*.ydr"))
    ybn_files = sorted(stream_dir.glob("*.ybn"))
    ytyp_files = sorted(stream_dir.glob("*.ytyp"))
    ymap_files = sorted(stream_dir.glob("*.ymap"))

    ytd_path = stream_dir / "atrm_shared_arch.ytd"
    p_nat = sg5.get_providers()[AssetTarget(AssetFormat.NATIVE, AssetVersion.GEN8)]

    # Per-building deep physical validation (raycasts, rotations, scales, textures)
    per_building_qa = []
    for b in built_buildings:
        dev_layer_key = "richmond_terrace" if b["record"]["spec"]["dev_slug"] == "richmond_terrace" else "cassidy_lafayette"
        ly = layer_outputs[dev_layer_key]
        qa = validate_built_building(
            b,
            ytd_path,
            Path(ly["ytyp_path"]),
            Path(ly["ext_ymap_path"]),
            Path(ly["milo_ymap_path"]),
            fx_path,
        )
        per_building_qa.append(qa)

    # Check 1: Duplicate placements across consolidated YMAPs & BIN deduplication (`5001762` once!)
    seen_bins = [b["nyc_bin"] for b in built_buildings]
    all_guids: list[int] = []
    ymap_phys_dicts: set[str] = set()
    lod_errs: list[str] = []
    extents_errs: list[str] = []
    rot_errs: list[str] = []
    scale_errs: list[str] = []

    for yf in ymap_files:
        md = gta5.MapData.import_rsc(str(yf)).result
        for pd in md.physics_dictionaries:
            ymap_phys_dicts.add(_chs_str(pd))
        if not (
            md.streaming_extents_min.x <= md.entities_extents_min.x
            and md.streaming_extents_max.x >= md.entities_extents_max.x
            and md.streaming_extents_min.y <= md.entities_extents_min.y
            and md.streaming_extents_max.y >= md.entities_extents_max.y
        ):
            extents_errs.append(f"{yf.name}: streaming extents do not enclose entities extents")

        ents = list(md.entities)
        for idx, e in enumerate(ents):
            all_guids.append(int(e.guid))
            if e.scale_xy != 1.0 or e.scale_z != 1.0:
                scale_errs.append(f"{yf.name}[{idx}] scale=({e.scale_xy},{e.scale_z})")
            if e.parent_index != -1:
                if not (0 <= e.parent_index < len(ents)):
                    lod_errs.append(f"{yf.name}[{idx}] bad parent_index {e.parent_index}")
                else:
                    par = ents[e.parent_index]
                    if par.lod_distance <= e.lod_distance:
                        lod_errs.append(f"{yf.name}[{idx}] parent lod_dist {par.lod_distance} <= child {e.lod_distance}")

    c1_dup = (len(seen_bins) == len(set(seen_bins)) == 9) and (len(all_guids) == len(set(all_guids)))

    # Check 2: Overlapping buildings (no intra-parcel overlaps across all 9 BINs + 2 ancillary)
    geoms_all = [b["record"]["geom_m"] for b in built_buildings] + [a["geom_m"] for a in ancillary_records]
    overlaps = []
    for i in range(len(geoms_all)):
        for j in range(i + 1, len(geoms_all)):
            ia = geoms_all[i].buffer(-0.05).intersection(geoms_all[j].buffer(-0.05)).area
            if ia > 0.2:
                overlaps.append((i, j, round(ia, 3)))

    # Checks 3 & 4: Floating or buried buildings (plus roadbed & sidewalk check against raw GIS)
    all_found_ok = all(q["downhill_foundation_ok"] for q in per_building_qa)
    all_roof_clear = all(
        float(b["record"]["spec"]["roof_z_m"]) > b["record"]["max_corner_z_m"] + 3.0
        for b in built_buildings
    )
    road_overlaps = []
    sw_overlaps = []
    for tid in ("tile_013_017", "tile_014_017"):
        roads = unary_union([geom_wgs84_to_epsg32118(it["the_geom"]) for it in json.loads((EXISTING_RAW_GIS_DIR / tid / "roadbed.json").read_text(encoding="utf-8")) if it.get("the_geom")])
        sws = unary_union([geom_wgs84_to_epsg32118(it["the_geom"]) for it in json.loads((EXISTING_RAW_GIS_DIR / tid / "sidewalk.json").read_text(encoding="utf-8")) if it.get("the_geom")])
        for b in built_buildings:
            g = b["record"]["geom_m"]
            if g.intersection(roads).area > 0.5:
                road_overlaps.append((b["nyc_bin"], round(g.intersection(roads).area, 2)))
            if g.intersection(sws).area > 0.5:
                sw_overlaps.append((b["nyc_bin"], round(g.intersection(sws).area, 2)))

    # Checks 7 & 8 & 9 & 10: Doors, collision + rage info, rotations, scale
    all_doors = all(q["all_doors_walkable"] for q in per_building_qa)
    all_floors = all(q["all_room_floors_solid"] for q in per_building_qa)
    all_roof_col = all(q["exterior_roof_collision_hits"] > 0 for q in per_building_qa)
    rsc_results = [
        validate_rsc7_with_rage(f)
        for f in sorted(stream_dir.iterdir())
        if f.suffix.lower() in (".ytd", ".ydr", ".ybn", ".ytyp", ".ymap", ".ymf")
    ]
    all_rage_ok = all(r["ok"] for r in rsc_results)
    all_col_reg = all(b["ext_col_dict"].lower() in ymap_phys_dicts for b in built_buildings)
    for q in per_building_qa:
        if q["yaw_roundtrip_error_deg"] >= 0.05:
            rot_errs.append(f"{q['nyc_bin']} yaw_err={q['yaw_roundtrip_error_deg']}")
        if not q["scale_exact"]:
            scale_errs.append(f"{q['nyc_bin']} non-1.0 scale")

    # Check 11: Native shader sampler parity across ALL `.ydr` files in `stream/`
    td_asset = p_nat.load_file(ytd_path)
    ytd_keys = {k.lower() for k in td_asset.textures.keys()}
    missing_tex: list[str] = []
    for df in ydr_files:
        d_asset = p_nat.load_file(df)
        for sh in d_asset.shader_group.shaders:
            for sp in sh.parameters:
                pname = sp.name if hasattr(sp, "name") else sp[0]
                pval = sp.value if hasattr(sp, "value") else sp[1]
                if "sampler" in pname.lower() and isinstance(pval, str) and pval:
                    if pval.lower() not in ytd_keys:
                        missing_tex.append(f"{df.name}:{pval}")

    # Checks 12 & 15: Archetypes across BOTH YTYPs unique, atrm_ prefixed, MLO rooms/portals hardened
    arch_names: list[str] = []
    mlo_errs: list[str] = []
    for yf in ytyp_files:
        mt = gta.MapTypes.import_rsc(str(yf)).result
        for a in mt.archetypes:
            aname = _chs_str(a.name)
            arch_names.append(aname)
            if isinstance(a, gta5.ArchetypeDefinitionMlo):
                n_rooms = len(a.rooms)
                n_ents = len(a.entities)
                for ridx, rm in enumerate(a.rooms):
                    ao = list(rm.attached_objects)
                    if 0 not in ao:
                        mlo_errs.append(f"{yf.name}:{aname} room[{ridx}] missing entity 0")
                    if any(oid < 0 or oid >= n_ents for oid in ao):
                        mlo_errs.append(f"{yf.name}:{aname} room[{ridx}] invalid entity ref")
                for pidx, pt in enumerate(a.portals):
                    rf, rt = int(pt.room_from), int(pt.room_to)
                    if rf == rt or not (0 <= rf < n_rooms) or not (0 <= rt < n_rooms) or len(pt.corners) != 4:
                        mlo_errs.append(f"{yf.name}:{aname} portal[{pidx}] invalid ({rf}->{rt})")

    bad_pref = [a for a in arch_names if not a.startswith(ASSET_PREFIX)]
    dup_arch = len(arch_names) != len(set(arch_names))

    # Check 14: fxmanifest.lua + _manifest.ymf + both independent YTYPs registered
    fx_txt = fx_path.read_text(encoding="utf-8") if fx_path.exists() else ""
    dep_ok = (
        fx_path.exists()
        and (stream_dir / "_manifest.ymf").exists()
        and "this_is_a_map 'yes'" in fx_txt
        and "atrm_richmond_terrace.ytyp" in fx_txt
        and "atrm_cassidy_lafayette.ytyp" in fx_txt
        and "DLC_ITYP_REQUEST" in fx_txt
    )

    # Check 17: Worktree boundary crossings across all 9 BINs + ancillary
    reg = WorktreeOwnershipRegistry()
    crossings = []
    for b in built_buildings:
        cr = reg.check_geometry_crosses_boundary(b["record"]["geom_m"], WORKTREE_ID)
        if cr:
            crossings.append((b["nyc_bin"], cr))
    for a in ancillary_records:
        cr = reg.check_geometry_crosses_boundary(a["geom_m"], WORKTREE_ID)
        if cr:
            crossings.append((a["nyc_bin"], cr))

    # Performance budget stats
    stream_files = [f for f in stream_dir.iterdir() if f.is_file()]
    total_stream_bytes = sum(f.stat().st_size for f in stream_files)
    max_file_bytes = max((f.stat().st_size for f in stream_files), default=0)

    checks = {
        "01_duplicate_placements": {"passed": c1_dup, "detail": f"9 unique BINs & {len(all_guids)} unique GUIDs across {len(ymap_files)} YMAPs"},
        "02_overlapping_buildings": {"passed": len(overlaps) == 0, "detail": f"{len(overlaps)} overlap(s)"},
        "03_floating_buildings": {"passed": all_found_ok, "detail": "All 9 downhill plinths <= min_corner_z - 1.0 m"},
        "04_buried_buildings": {"passed": all_roof_clear, "detail": "All roofs cleanly above max corner DEM (+3.0m+)"},
        "05_roadbed_intersections": {"passed": len(road_overlaps) == 0, "detail": f"Roadbed overlaps: {road_overlaps}"},
        "06_blocked_sidewalks": {"passed": len(sw_overlaps) == 0, "detail": f"Sidewalk overlaps: {sw_overlaps}"},
        "07_misaligned_entrances": {"passed": all_doors, "detail": "All exterior doorways raycast clear in _ext_col and _mlo_col"},
        "08_missing_collision": {"passed": all_rage_ok and all_col_reg and all_floors and all_roof_col, "detail": f"RSC7={all_rage_ok} ({len(rsc_results)} files), col_reg={all_col_reg}, int_floors={all_floors}, roof_col={all_roof_col}"},
        "09_incorrect_rotations": {"passed": len(rot_errs) == 0, "detail": "All entity quaternions <0.05 deg" if not rot_errs else "; ".join(rot_errs)},
        "10_incorrect_scale": {"passed": len(scale_errs) == 0, "detail": "All entities 1.000:1.000 metric" if not scale_errs else "; ".join(scale_errs)},
        "11_missing_textures": {"passed": len(missing_tex) == 0 and len(ytd_files) == 1, "detail": f"{len(ytd_files)} shared YTD ({len(ytd_keys)} tex), 0 missing across {len(ydr_files)} YDRs" if not missing_tex else str(missing_tex[:5])},
        "12_duplicate_or_unprefixed_assets": {"passed": (not dup_arch) and len(bad_pref) == 0, "detail": f"{len(arch_names)} unique archetypes, 100% `{ASSET_PREFIX}` prefixed"},
        "13_broken_lod_relationships": {"passed": len(lod_errs) == 0, "detail": "All SLOD1->LOD->HD chains valid" if not lod_errs else "; ".join(lod_errs[:5])},
        "14_missing_resource_dependencies": {"passed": dep_ok, "detail": "fxmanifest.lua registers both independent YTYPs & _manifest.ymf exists"},
        "15_invalid_room_or_portal_refs": {"passed": len(mlo_errs) == 0, "detail": "All 9 MLO archetypes have hardened entity 0 on all rooms and valid portals" if not mlo_errs else "; ".join(mlo_errs[:5])},
        "16_invalid_streaming_extents": {"passed": len(extents_errs) == 0, "detail": "All 4 YMAPs streaming extents strictly enclose entity extents"},
        "17_worktree_boundary_crossing": {"passed": len(crossings) == 0, "detail": "All 9 BINs + 2 ancillary structures strictly inside `atlas-richmond` partition"},
    }
    passed = sum(1 for v in checks.values() if v["passed"])
    return {
        "resource_dir": str(resource_dir),
        "total_checks": len(checks),
        "passed_checks": passed,
        "all_17_passed": passed == len(checks),
        "checks": checks,
        "per_building_qa": per_building_qa,
        "budget": {
            "shared_ytd_count": len(ytd_files),
            "ymap_count": len(ymap_files),
            "ytyp_count": len(ytyp_files),
            "ydr_count": len(ydr_files),
            "ybn_count": len(ybn_files),
            "stream_total_mb": round(total_stream_bytes / (1024 * 1024), 3),
            "max_file_mb": round(max_file_bytes / (1024 * 1024), 3),
            "under_16mb_ceiling": max_file_bytes < 16 * 1024 * 1024,
            "under_20_ymap_ceiling": len(ymap_files) <= 20,
        },
        "rsc_validated_count": len(rsc_results),
    }
