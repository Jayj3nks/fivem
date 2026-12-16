"""Project Atlas — Zero-Duplicate Staging Server Stream Deduplicator.

Eliminates 100% of FiveM duplicate stream filename collisions inside our isolated
`build/atlas-foundation/staging_world_30132/resources/[v32]/` folder (NEVER modifying
`C:\\Users\\Shadow\\staten-island-fivem`!).

In FiveM, when two resources both stream the same filename (e.g. `si_v3_t012_014_bldgs.ymap`
or `si_v3_t012_014_q00_gnd.ydr`), the earlier-started resource (`si_clean_*`) wins and silently
blocks the override resource! Replacing raw `[v32]/si_clean_*` junctions with clean NTFS-hardlinked
ground-only wrappers (excluding every file owned by `atlas_si_streetscape_world`,
`atlas_si_road_markings`, and `atlas_si_minimap`) guarantees 0 duplicate stream files across
the entire server and 100% live rendering of every Project Atlas update.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
from collections import Counter
from pathlib import Path
from typing import Any

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import generate_manifest_ymf

STAGING_ROOT = REPO_ROOT / "build" / "atlas-foundation" / "staging_world_30132"
STAGING_RES = STAGING_ROOT / "resources"
V32_STAGING_DIR = STAGING_RES / "[v]"

SI_FIVEM_RES = Path(r"C:\Users\Shadow\staten-island-fivem\server\server-data\resources")
V32_DISTRICTS = [
    "si_clean_north_shore",
    "si_clean_east_shore",
    "si_clean_mid_island",
    "si_clean_west_shore",
    "si_clean_south_shore_east",
    "si_clean_south_shore_west",
]


def _is_reparse_point(p: Path) -> bool:
    try:
        st = os.lstat(str(p))
        return bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return False


def _safe_remove_dir_or_junction(p: Path) -> None:
    if not p.exists() and not _is_reparse_point(p):
        return
    if _is_reparse_point(p):
        os.rmdir(str(p))
    else:
        shutil.rmtree(p)


def _link_or_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(str(src), str(dst))
    except OSError:
        shutil.copy2(src, dst)


def rebuild_deduplicated_v32_staging() -> dict[str, Any]:
    # 0. Sync `[af]` staging junctions: ensure `atlas_si_rockstar_mlos` is linked AND retire unused bare Polymorph shells & `atlas_si_vernacular`!
    af_dir = STAGING_RES / "[af]"
    af_dir.mkdir(parents=True, exist_ok=True)
    RETIRED_AF = {
        "atlas_si_vernacular",
        "atlas_mlo_si_bodega", "atlas_mlo_si_highranch", "atlas_mlo_si_duplex", "atlas_mlo_si_nycha_proto",
        "atlas_mlo_nypd_120", "atlas_mlo_fdny_e155", "atlas_mlo_mcdonalds_hylan", "atlas_mlo_strip_victory",
        "atlas_mlo_strip_forest", "atlas_mlo_coned_arthur_kill", "atlas_mlo_dep_wastewater",
        "atlas_mlo_auto_dealership", "atlas_mlo_construction_site", "atlas_mlo_warehouse_westshore",
        "atlas_mlo_st_george_theatre", "atlas_mlo_clove_condo_1000", "atlas_mlo_clove_condo_1100",
        "atlas_mlo_clove_medical_1050", "atlas_mlo_si_zoo_main", "atlas_mlo_mcdonalds_forest",
        "atlas_mlo_carwash_forest", "atlas_mlo_is27_school", "atlas_mlo_ps45_school",
    }
    for rnm in RETIRED_AF:
        _safe_remove_dir_or_junction(af_dir / rnm)
    _safe_remove_dir_or_junction(V32_STAGING_DIR / "si_clean_vanilla_refs")

    # Link `atlas_si_rockstar_mlos` into `[af]` cleanly (copy/hardlink so FiveM streams it cleanly with short path!)
    rk_src = ATLAS_RESOURCES_DIR / "atlas_si_rockstar_mlos"
    rk_dst = af_dir / "atlas_si_rockstar_mlos"
    if rk_src.is_dir():
        _safe_remove_dir_or_junction(rk_dst)
        rk_dst.mkdir(parents=True, exist_ok=True)
        for fp in rk_src.rglob("*"):
            if fp.is_file():
                _link_or_copy(fp, rk_dst / fp.relative_to(rk_src))

    # 1. Collect EVERY stream filename owned by our higher-priority Atlas override resources!
    override_owners: dict[str, str] = {}
    for res_name in ("atlas_si_streetscape_world", "atlas_si_road_markings", "atlas_si_minimap"):
        sdir = ATLAS_RESOURCES_DIR / res_name / "stream"
        if not sdir.is_dir():
            continue
        for fp in sdir.rglob("*"):
            if fp.is_file() and fp.name.lower() != "_manifest.ymf":
                override_owners[fp.name.lower()] = res_name

    # Also treat si_clean_minimap (or atlas_si_minimap) as sole owner of minimap_*.ytd so si_navigation never collides!
    minimap_src = ATLAS_RESOURCES_DIR / "atlas_si_minimap" / "stream"
    if not minimap_src.is_dir():
        minimap_src = SI_FIVEM_RES / "[clean]" / "si_clean_minimap" / "stream"
    minimap_files = {fp.name.lower() for fp in minimap_src.glob("minimap*")} if minimap_src.is_dir() else set()

    stats: dict[str, Any] = {"districts": {}, "si_navigation_excluded": 0}

    # 2. Build clean ground-only staging wrappers for all 6 V3.2 districts!
    for dist in V32_DISTRICTS:
        src_dir = SI_FIVEM_RES / "[clean]" / dist
        dst_dir = V32_STAGING_DIR / dist
        _safe_remove_dir_or_junction(dst_dir)
        dst_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_dir / "fxmanifest.lua", dst_dir / "fxmanifest.lua")

        dst_stream = dst_dir / "stream"
        dst_stream.mkdir(parents=True, exist_ok=True)
        kept = 0
        excluded = 0
        for fp in sorted((src_dir / "stream").iterdir()):
            if not fp.is_file():
                continue
            low = fp.name.lower()
            if low == "_manifest.ymf":
                continue
            if low in override_owners:
                excluded += 1
                continue
            # Also exclude any residual *_bldgs.ymap or *_props_0.ymap so V3.2 old buildings/props NEVER spawn!
            if low.endswith("_bldgs.ymap") or low.endswith("_props_0.ymap"):
                excluded += 1
                continue
            _link_or_copy(fp, dst_stream / fp.name)
            kept += 1

        # Compile clean ground-only _manifest.ymf referencing ONLY kept ground YMAPs & YTYPs!
        ymf_res = generate_manifest_ymf(dst_stream)
        stats["districts"][dist] = {
            "kept_files": kept,
            "excluded_overridden_files": excluded,
            "manifest_ymf_ok": bool(ymf_res.get("ok")),
        }

    # 3. Build clean wrapper for si_navigation excluding conflicting minimap_*.ytd!
    nav_src = SI_FIVEM_RES / "[world]" / "si_navigation"
    nav_dst = V32_STAGING_DIR / "si_navigation"
    if nav_src.is_dir():
        _safe_remove_dir_or_junction(nav_dst)
        nav_dst.mkdir(parents=True, exist_ok=True)
        for item in nav_src.iterdir():
            if item.name == "stream":
                ns_dst = nav_dst / "stream"
                ns_dst.mkdir(parents=True, exist_ok=True)
                for fp in item.iterdir():
                    if not fp.is_file():
                        continue
                    if fp.name.lower() in minimap_files or fp.name.lower().startswith("minimap"):
                        stats["si_navigation_excluded"] += 1
                        continue
                    _link_or_copy(fp, ns_dst / fp.name)
            elif item.is_file():
                _link_or_copy(item, nav_dst / item.name)
            elif item.is_dir():
                shutil.copytree(item, nav_dst / item.name)

    # 4. Audit EVERY resource in staging_world_30132/resources for duplicate stream filenames!
    by_file: dict[str, list[str]] = {}
    for fp in STAGING_RES.rglob("*"):
        if not fp.is_file():
            continue
        rel = fp.relative_to(STAGING_RES).parts
        if "stream" not in [p.lower() for p in rel]:
            continue
        if fp.name.lower() == "_manifest.ymf":
            continue  # Every resource legally has its own _manifest.ymf
        rname = rel[1] if rel[0].startswith("[") else rel[0]
        by_file.setdefault(fp.name.lower(), []).append(rname)

    dups = {k: sorted(set(v)) for k, v in by_file.items() if len(set(v)) > 1}
    pair_cnt = Counter(tuple(v) for v in dups.values())

    report = {
        "override_files_protected": len(override_owners),
        "districts": stats["districts"],
        "si_navigation_minimap_dups_removed": stats["si_navigation_excluded"],
        "remaining_duplicate_stream_files": len(dups),
        "duplicate_pairs": {str(k): v for k, v in pair_cnt.most_common(10)},
        "zero_duplicates_ok": len(dups) == 0,
    }
    (REPORTS_DIR / "staging_dedup_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = rebuild_deduplicated_v32_staging()
    print(json.dumps(rep, indent=2))
    raise SystemExit(0 if rep["zero_duplicates_ok"] else 1)
