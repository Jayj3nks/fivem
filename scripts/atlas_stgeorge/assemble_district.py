"""Unified assembly of `resources/[atlas]/atlas_stgeorge`, V3.2 placeholder exclusion, and fragment registration."""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALIDATED_SNAPSHOT_ID = "ATLAS-SNAPSHOT-2026-12-13-V1"
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import generate_manifest_ymf, validate_rsc7_with_rage
from atlas_foundation.building_db import FULL_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.integrate import integrate_fragments, write_worktree_fragment
from scripts.atlas_stgeorge import (
    BUILD_DIR,
    FRAGMENT_DIR,
    REPORTS_DIR,
    RESOURCE_DIR,
    RESOURCE_PREFIX,
    SHARED_YTD_NAME,
)
from scripts.atlas_stgeorge.registry import STGEORGE_TARGETS
from scripts.atlas_stgeorge.arch_helpers import update_task_ledger


def check_ferry_terminal_boundary() -> dict[str, Any]:
    """Measure clearance between ALL St. George civic parcels and untouched Ferry Terminal BIN 5141706."""
    con = sqlite3.connect(str(FULL_GPKG_PATH))
    con.row_factory = sqlite3.Row
    ferry_row = con.execute("SELECT nyc_bin, height_m, ground_elevation_m, geom FROM buildings WHERE nyc_bin = '5141706'").fetchone()
    if ferry_row is None:
        con.close()
        return {"ferry_found": False}
    fg = from_gpkg_geom_blob(ferry_row["geom"])
    min_dist = 1e9
    per_bin = {}
    for tgt in STGEORGE_TARGETS:
        r = con.execute("SELECT geom FROM buildings WHERE nyc_bin = ?", (tgt["nyc_bin"],)).fetchone()
        bg = from_gpkg_geom_blob(r["geom"])
        d = float(bg.distance(fg))
        per_bin[tgt["nyc_bin"]] = round(d, 2)
        min_dist = min(min_dist, d)
    con.close()
    return {
        "ferry_found": True,
        "ferry_bin": "5141706",
        "min_distance_m": round(min_dist, 2),
        "per_bin_distance_m": per_bin,
        "ferry_untouched": min_dist > 100.0,
    }


def assemble_unified_resource() -> dict[str, Any]:
    """Assemble all 6 validated staged BINs into `resources/[atlas]/atlas_stgeorge/`."""
    stream_dir = RESOURCE_DIR / "stream"
    if RESOURCE_DIR.exists():
        shutil.rmtree(RESOURCE_DIR)
    stream_dir.mkdir(parents=True, exist_ok=True)

    ytyp_files: list[str] = []
    archetypes: list[str] = []
    bins_list: list[str] = []
    v32_exclusions: list[dict[str, Any]] = []
    stage_summaries: dict[str, Any] = {}

    for tgt in STGEORGE_TARGETS:
        bbin = tgt["nyc_bin"]
        stem = tgt["stem"]
        bins_list.append(bbin)
        st_dir = BUILD_DIR / f"stage_bin_{bbin}"
        st_stream = st_dir / "stream"
        if not st_stream.exists():
            raise FileNotFoundError(f"Missing staged build for BIN {bbin}: {st_stream}")

        # Copy YTD once cleanly (all 6 BINs share identical texture keys!)
        ytd_src = st_stream / f"{SHARED_YTD_NAME}.ytd"
        ytd_dst = stream_dir / f"{SHARED_YTD_NAME}.ytd"
        if not ytd_dst.exists() and ytd_src.exists():
            shutil.copy2(ytd_src, ytd_dst)

        for ext in (".ydr", ".ybn", ".ytyp", ".ymap"):
            for f in sorted(st_stream.glob(f"*{ext}")):
                shutil.copy2(f, stream_dir / f.name)

        ytyp_files.append(f"stream/{stem}.ytyp")
        archetypes.extend([
            f"{stem}_ext_hd",
            f"{stem}_ext_lod1",
            f"{stem}_ext_lod2",
            f"{stem}_int_shell",
            f"{stem}_mlo",
        ])

        meta = json.loads((st_dir / "build_metadata.json").read_text(encoding="utf-8"))
        stage_summaries[bbin] = {
            "address": tgt["address"],
            "stats": meta["stats"],
            "grade_walk_tests": meta.get("grade_walk_tests", []),
        }
        v32_exclusions.append({
            "nyc_bin": bbin,
            "target_id": tgt["target_id"],
            "address": tgt["address"],
            "v32_source_ymap": tgt["v32_ymap"],
            "v32_entity_index": tgt["v32_idx"],
            "v32_archetype": tgt["v32_archetype"],
            "v32_guid": tgt["v32_guid"],
            "replacement_archetype_hd": f"{stem}_ext_hd",
            "replacement_mlo": f"{stem}_mlo",
            "exclusion_mode": "reversible_ymap_mask",
            "active_after_stage_pass": True,
        })

    # Unified _manifest.ymf + fxmanifest.lua
    ymf_res = generate_manifest_ymf(stream_dir)
    fx_lines = [
        "fx_version 'cerulean'",
        "game 'gta5'",
        "",
        "name 'atlas_stgeorge'",
        "description 'Project Atlas - St. George Civic District (18, 100, 26/54 Central, 130 Stuyvesant, 10 Borough Hall)'",
        "version '1.0.0'",
        "",
        "this_is_a_map 'yes'",
        "",
        "files {",
    ]
    for yf in ytyp_files:
        fx_lines.append(f"    '{yf}',")
    fx_lines.extend([
        "    'stream/*.ydr',",
        "    'stream/*.ytd',",
        "    'stream/*.ybn',",
        "    'stream/*.ymap',",
        "    'stream/_manifest.ymf',",
        "}",
        "",
    ])
    for yf in ytyp_files:
        fx_lines.append(f"data_file 'DLC_ITYP_REQUEST' '{yf}'")
    (RESOURCE_DIR / "fxmanifest.lua").write_text("\n".join(fx_lines) + "\n", encoding="utf-8")

    # Verify every RSC7 stream asset via rage-cli
    rsc_checks = []
    for ext in (".ydr", ".ybn", ".ytyp", ".ymap", ".ytd"):
        for f in sorted(stream_dir.glob(f"*{ext}")):
            r = validate_rsc7_with_rage(f)
            rsc_checks.append({"file": f.name, "ok": r["ok"], "stderr": r["stderr"]})
    failed_rsc = [c for c in rsc_checks if not c["ok"]]
    if failed_rsc:
        raise RuntimeError(f"rage-cli validation failed for unified stream files: {failed_rsc}")

    # Write Reversible V3.2 Placeholder Replacement Manifest & Fictionalized Door Lock Export (for optional server integration)
    FRAGMENT_DIR.mkdir(parents=True, exist_ok=True)
    v32_manifest = {
        "schema_version": "1.0.0",
        "worktree_id": "atlas-stgeorge",
        "snapshot": VALIDATED_SNAPSHOT_ID,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ferry_terminal_boundary": check_ferry_terminal_boundary(),
        "replaced_v32_entities": v32_exclusions,
        "rollback_instructions": "To revert any building to its V3.2 placeholder, stop ensure atlas_stgeorge or re-enable its matching v32_guid entry in integration config.",
    }
    (FRAGMENT_DIR / "replaced_v32_placeholders.json").write_text(json.dumps(v32_manifest, indent=2), encoding="utf-8")

    ox_doors = {
        "note": "Reference doorlock metadata for restricted civic rooms; zero gameplay scripts added by atlas-stgeorge.",
        "doors": [
            {"id": "atsg_18_judges_chambers", "bin": "5000064", "label": "18 Richmond Terr - Judges Chambers (Shell Access)", "room_from": "rm_courtroom", "access": "judicial"},
            {"id": "atsg_100_probation_restricted", "bin": "5000090", "label": "100 Richmond Terr - Restricted Chambers Stair", "room_from": "rm_stair_annex", "access": "court_staff"},
            {"id": "atsg_26_judicial_elevator_bank", "bin": "5151735", "label": "26 Central Ave - Judicial Chambers Elevator Core", "room_from": "rm_supreme_courtroom", "access": "judicial"},
            {"id": "atsg_130_agency_sec", "bin": "5000085", "label": "130 Stuyvesant Pl - Upper Floor Restricted Core", "room_from": "rm_records_hearing", "access": "city_staff"},
            {"id": "atsg_10_borough_president_suite", "bin": "5000063", "label": "10 Richmond Terr - Borough President Mezzanine", "room_from": "rm_vaulted_stair_gallery", "access": "civic_staff"},
        ],
    }
    (FRAGMENT_DIR / "ox_doorlock_doors.json").write_text(json.dumps(ox_doors, indent=2), encoding="utf-8")

    # Register fragment.json + run integration merge gate
    write_worktree_fragment(
        worktree_id="atlas-stgeorge",
        branch="atlas-stgeorge",
        asset_prefix=RESOURCE_PREFIX,
        replaced_bins=bins_list,
        foundation_snapshot_id=VALIDATED_SNAPSHOT_ID,
        resources=[
            {
                "resource_name": "atlas_stgeorge",
                "resource_path": "resources/[atlas]/atlas_stgeorge",
                "enabled": True,
                "bins": bins_list,
                "archetypes": sorted(archetypes),
                "replaces_v32_guids": [e["v32_guid"] for e in v32_exclusions],
            }
        ],
    )
    integ = integrate_fragments()

    # Check total stream disk footprint
    stream_bytes = sum(f.stat().st_size for f in stream_dir.iterdir() if f.is_file())
    summary = {
        "resource_dir": str(RESOURCE_DIR),
        "stream_files_count": len(list(stream_dir.iterdir())),
        "stream_total_mb": round(stream_bytes / (1024 * 1024), 3),
        "rage_rsc7_checked": len(rsc_checks),
        "rage_rsc7_all_ok": len(failed_rsc) == 0,
        "ymf_ok": ymf_res["ok"],
        "ferry_boundary": v32_manifest["ferry_terminal_boundary"],
        "integration_gate": {
            "conflict_count": integ["conflict_count"],
            "valid": integ["valid"],
            "fragments_loaded": integ["fragments_loaded"],
            "active_bin_count": integ["active_bin_count"],
        },
        "stage_summaries": stage_summaries,
    }
    (REPORTS_DIR / "unified_resource_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Unified atlas_stgeorge assembled: {summary['stream_files_count']} files ({summary['stream_total_mb']} MB), rage_rsc7={len(rsc_checks)} OK, integration valid={integ['valid']} (conflicts={integ['conflict_count']}), ferry_min_dist={v32_manifest['ferry_terminal_boundary']['min_distance_m']}m")
    return summary


if __name__ == "__main__":
    assemble_unified_resource()
