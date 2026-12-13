"""Automated test suite for Project Atlas Worktree 05: Mariners Harbor Houses (`atlas-mariners`)."""

from __future__ import annotations

import json
import math

import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta

from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.mlo_framework import MAX_STAIR_SLOPE_DEG
from atlas_foundation.validator import _chs_str
from atlas_mariners import ASSET_PREFIX, FRAGMENTS_DIR, REPORTS_DIR, RESOURCE_DIR
from atlas_mariners.build_mariners import (
    FOUND_DROP_M,
    _get_canonical_local_poly,
    _load_mariners_data,
)
from atlas_mariners.mlo import build_mariners_mlo_plan
from atlas_mariners.reconcile_and_cluster import (
    BUILDING_ROLE_SPECS,
    CLUSTER_CATALOG,
)
from atlas_mariners.validator_mariners import validate_mariners_batch

EXPECTED_V32_REPLACED_BINS = ["5109129", "5109130", "5109131", "5109132"]


def test_reconciliation_and_cluster_catalog() -> None:
    """Verify all 22 NYCHA records reconcile to 6 rigid clusters with 0 negative scales and 32 stairhalls."""
    recon_path = REPORTS_DIR / "reconciliation_22_records.json"
    cat_path = REPORTS_DIR / "type_catalog.json"
    v32_path = REPORTS_DIR / "v32_placeholder_replacement_manifest.json"
    assert recon_path.exists() and cat_path.exists() and v32_path.exists()

    recon = json.loads(recon_path.read_text(encoding="utf-8"))
    assert recon["total_csv_records"] == 22
    assert recon["unique_bins"] == 22
    assert recon["total_residential_stairhalls"] == 32
    assert sorted(recon["v32_placeholder_replaced_bins"]) == EXPECTED_V32_REPLACED_BINS
    assert recon["excluded_non_nycha_park_record"]["gpkg_matched_bin"] == "5154091"

    records = recon["records"]
    assert len(records) == 22
    assert sum(1 for r in records if r["verified_stories"] == 3) == 10
    assert sum(1 for r in records if r["verified_stories"] == 6) == 12

    v32 = json.loads(v32_path.read_text(encoding="utf-8"))
    assert sorted(v32["replaced_bins"]) == EXPECTED_V32_REPLACED_BINS

    cat = json.loads(cat_path.read_text(encoding="utf-8"))
    assert cat["exterior_cluster_count"] == 6
    assert cat["mlo_archetype_count"] == 8
    assert cat["negative_scale_transforms_used"] == 0
    for c in cat["clusters"]:
        for inst in c["instances"]:
            assert inst["requires_mirror"] is False
            assert inst["scale_xy"] == 1.0
            assert inst["scale_z"] == 1.0
            assert inst["pure_rotation_iou"] >= 0.968


def test_staged_batches_and_gate_reports() -> None:
    """Verify prototype -> 2-instance gate -> 5 batches (<=5 buildings/batch) and task ledger."""
    ledger = json.loads((REPORTS_DIR / "task_ledger.json").read_text(encoding="utf-8"))
    units = ledger["units"]
    assert any("Prototype B01" in row["unit"] and row["status"] == "OFFLINE_CHECKED" for row in units)
    assert any("Two-Instance MH-3A" in row["unit"] and row["status"] == "OFFLINE_CHECKED" for row in units)

    proto_renders = sorted((REPORTS_DIR / "renders" / "proto_b01").glob("*_3d.png"))
    assert len(proto_renders) >= 2

    batches = json.loads((REPORTS_DIR / "batch_logs_summary.json").read_text(encoding="utf-8"))
    assert len(batches) == 5
    prev_cum = 0
    for b in batches:
        added = len(b["added_buildings"])
        assert 1 <= added <= 5
        assert b["cumulative_count"] == prev_cum + added
        prev_cum = b["cumulative_count"]
        assert b["validation_17_checks_passed"] == "17/17"
        assert b["rage_all_passed"] is True
        assert all(c["passed"] for c in b["checks"].values())
    assert prev_cum == 22


def test_mlo_floor_clearance_and_ramp_slopes() -> None:
    """Every MLO archetype maintains ADA/game-safe stair slopes (<=32 deg) and tracked floor statuses."""
    by_bnum, _ = _load_mariners_data()
    seen_mlos: set[str] = set()
    for cid, cspec in CLUSTER_CATALOG.items():
        for bnum in cspec["members"]:
            mtype = BUILDING_ROLE_SPECS[bnum]["mlo_type"]
            if mtype in seen_mlos:
                continue
            seen_mlos.add(mtype)
            local_poly = _get_canonical_local_poly(by_bnum[bnum], cspec["canonical_yaws_deg"][bnum])
            plan = build_mariners_mlo_plan(mtype, local_poly, cspec["exterior_height_m"], cspec["stories"])
            assert len(plan["floor_tracking"]) == cspec["stories"]
            assert plan["floor_tracking"][0]["status"] == "playable"
            for sr in plan["stair_ramps"]:
                run_m = abs(sr["y_end"] - sr["y_start"])
                rise_m = abs(sr["z_end"] - sr["z_start"])
                slope_deg = math.degrees(math.atan2(rise_m, max(0.01, run_m)))
                assert sr["slope_deg"] <= MAX_STAIR_SLOPE_DEG
                assert slope_deg <= MAX_STAIR_SLOPE_DEG + 0.01, f"{mtype} stair slope {slope_deg:.2f} > {MAX_STAIR_SLOPE_DEG}"
    assert len(seen_mlos) == 8


def test_production_stream_17_checks_and_rage_cli() -> None:
    """Execute live 17-check validation + rage-cli RSC7 validation on consolidated production stream."""
    assert RESOURCE_DIR.exists()
    meta = json.loads((RESOURCE_DIR / "build_metadata.json").read_text(encoding="utf-8"))
    assert meta["buildings_count"] == 22
    assert meta["stream_footprint"]["file_count"] == 42
    assert meta["stream_footprint"]["max_single_file_kb"] <= 16 * 1024

    by_bnum, _ = _load_mariners_data()
    proto_polys = {}
    for cid, cspec in CLUSTER_CATALOG.items():
        rep_b = cspec["representative_bldg"]
        proto_polys[cid] = _get_canonical_local_poly(by_bnum[rep_b], cspec["canonical_yaws_deg"][rep_b])

    mlo_plans = {}
    for cid, cspec in CLUSTER_CATALOG.items():
        for bnum in cspec["members"]:
            mtype = BUILDING_ROLE_SPECS[bnum]["mlo_type"]
            if mtype not in mlo_plans:
                mlo_plans[mtype] = build_mariners_mlo_plan(
                    mtype,
                    proto_polys[cid],
                    cspec["exterior_height_m"],
                    cspec["stories"],
                )

    val = validate_mariners_batch(RESOURCE_DIR, meta["placements"], mlo_plans, proto_polys, FOUND_DROP_M)
    assert val["all_17_passed"], f"Failed checks: {[k for k, v in val['checks'].items() if not v['passed']]}"
    assert val["passed_checks"] == 17 and val["total_checks"] == 17
    assert val["checks"]["07_misaligned_entrances"]["metrics"]["doorways_tested"] == 44

    # Check every compiled RSC7 stream binary with rage-cli
    stream_files = sorted((RESOURCE_DIR / "stream").iterdir())
    assert len(stream_files) == 42
    for sf in stream_files:
        res = validate_rsc7_with_rage(sf)
        assert res["ok"], f"rage-cli failed for {sf.name}: {res}"


def test_fragment_integration_and_perf_budget() -> None:
    """Verify worktree fragment integrates with 0 conflicts and meets asset reuse + courtyard budgets."""
    frag_path = FRAGMENTS_DIR / "fragment.json"
    assert frag_path.exists()
    assert (FRAGMENTS_DIR / "resources.cfg").exists()
    frag = json.loads(frag_path.read_text(encoding="utf-8"))
    assert sorted(frag["replaced_bins"]) == EXPECTED_V32_REPLACED_BINS

    integ = integrate_fragments()
    assert integ["valid"] is True
    assert integ["conflict_count"] == 0
    assert integ["active_bin_count"] == 22
    assert "atlas-mariners" in integ["fragments_loaded"]

    perf = json.loads((REPORTS_DIR / "worst_case_courtyard_performance.json").read_text(encoding="utf-8"))
    reuse = perf["asset_reuse_metrics"]
    assert reuse["unique_exterior_prototype_sets"] == 6
    assert reuse["unique_mlo_archetypes"] == 8
    assert reuse["ymaps_consolidated_count"] <= 20
    assert reuse["under_16mb_limit"] is True

    # Verify MLO YTYP limbo room shell hardening in compiled YTYP binary
    mt = gta.MapTypes.import_rsc(str(RESOURCE_DIR / "stream" / f"{ASSET_PREFIX}mariners.ytyp")).result
    mlo_defs = [a for a in mt.archetypes if isinstance(a, gta5.ArchetypeDefinitionMlo)]
    assert len(mlo_defs) == 8
    for mdef in mlo_defs:
        assert _chs_str(mdef.rooms[0].name).lower() == "limbo"
        for rm in mdef.rooms:
            assert 0 in list(rm.attached_objects)
        for p in mdef.portals:
            assert p.room_from != p.room_to


def test_visual_renders_and_site_overlay_exist() -> None:
    """Confirm 22-building site overlay + 20 3D prototype & MLO shell renders are non-empty PNGs."""
    overlay = REPORTS_DIR / "mariners_22_site_overlay.png"
    assert overlay.exists() and overlay.stat().st_size > 10_000
    render_dir = REPORTS_DIR / "renders" / "all_prototypes"
    pngs = sorted(render_dir.glob("*_3d.png"))
    assert len(pngs) == 20
    for p in pngs:
        assert p.stat().st_size > 10_000, f"Empty render {p}"
