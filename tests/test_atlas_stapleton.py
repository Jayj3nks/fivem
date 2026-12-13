"""End-to-end validation suite for Project Atlas Worktree 03 (`atlas-stapleton`)."""

from __future__ import annotations

import json
from pathlib import Path

from atlas_foundation import FRAGMENTS_DIR
from atlas_foundation.integrate import integrate_fragments
from atlas_stapleton import REPORTS_DIR, RESOURCE_DIR, WORKTREE_ID


def test_six_row_reconciliation_and_prototype_classification() -> None:
    rec_path = REPORTS_DIR / "reconciliation_and_prototypes.json"
    assert rec_path.exists(), f"Missing reconciliation report at {rec_path}"
    rec = json.loads(rec_path.read_text(encoding="utf-8"))

    rows = rec["six_row_reconciliation"]
    assert len(rows) == 6
    bins = [r["nyc_bin"] for r in rows]
    assert bins == ["5157567", "5108859", "5108861", "5108862", "5108863", "5113114"]

    protos = [p["prototype_id"] for p in rec["prototype_to_instance_table"]]
    assert protos == ["atst_var_wing108", "atst_var_slab108", "atst_var_slab107", "atst_var_slab107w"]

    iou = rec["pairwise_local_iou_matrix"]
    assert iou["5108859"]["5108861"] >= 0.99
    assert iou["5108862"]["5108863"] >= 0.99

    anc = {a["nyc_bin"]: a for a in rec["ancillary_parcel_buildings"]}
    assert abs(anc["5108860"]["reconciled_height_m"] - 3.68) < 0.05
    assert rec["pilot_exclusion"]["excluded_resource"] == "atlas_pilot_stapleton"
    assert len(rec["v32_reversible_exclusion_records"]) >= 6


def test_consolidated_resource_rsc7_budget_and_manifest() -> None:
    summary_path = REPORTS_DIR / "stapleton_build_summary.json"
    assert summary_path.exists(), f"Missing build summary at {summary_path}"
    s = json.loads(summary_path.read_text(encoding="utf-8"))

    stream_dir = RESOURCE_DIR / "stream"
    assert (RESOURCE_DIR / "fxmanifest.lua").exists()
    assert (RESOURCE_DIR / "data" / "atst_doorlocks.lua").exists()
    assert s["ymap_count"] == 3
    for ymap_name in ("atst_stapleton_ext.ymap", "atst_stapleton_milo_.ymap", "atst_stapleton_grounds.ymap"):
        assert (stream_dir / ymap_name).exists()
    assert (stream_dir / "atst_stapleton.ytyp").exists()
    assert (stream_dir / "atst_shared_arch.ytd").exists()
    assert s["ytd_size_bytes"] < 2 * 1024 * 1024
    assert s["max_single_file_bytes"] < 16 * 1024 * 1024
    assert s["rage_errors"] == []
    assert s["qc_grids_all_ok"] is True
    assert s["manifest_ymf"]["ok"] is True
    assert s["manifest_ymf"]["has_cutsobjects"] is False
    assert s["manifest_ymf"]["has_ityp_dependencies"] is True


def test_all_six_buildings_pass_17_checks_and_continuous_walkability() -> None:
    s = json.loads((REPORTS_DIR / "stapleton_build_summary.json").read_text(encoding="utf-8"))
    pbs = s["per_building_validation"]
    assert len(pbs) == 6
    for pb in pbs:
        v17 = pb["validator_17"]
        assert v17["all_passed"] is True, f"BIN {pb['nyc_bin']} failed 17-check gate: {v17}"
        assert v17["passed_checks"] == 17
        w = pb["walkability"]
        assert w["valid"] is True, f"BIN {pb['nyc_bin']} walkability failed: {w['failures']}"
        assert w["gallery_guardrail_verified"] is True
        assert Path(pb["overlay_png"]).exists()


def test_paired_b02_b03_entry_and_cross_instance_isolation() -> None:
    s = json.loads((REPORTS_DIR / "stapleton_build_summary.json").read_text(encoding="utf-8"))
    iso = s["cross_instance_isolation"]
    assert iso["valid"] is True, f"Isolation errors: {iso['errors']}"
    assert iso["unique_mlo_archetypes"] == 6
    assert iso["unique_milo_instances"] == 6
    assert iso["unique_door_locks"] == 42

    p = s["paired_b02_b03_test"]
    assert p["building_a_b02"]["walkability_ok"] is True
    assert p["building_a_b02"]["validator_17_ok"] is True
    assert p["building_b_b03"]["walkability_ok"] is True
    assert p["building_b_b03"]["validator_17_ok"] is True
    assert p["distinct_f1_programs"] is True
    assert "rm_mgmt_office_f1" in p["building_a_b02"]["f1_rooms"]
    assert "rm_apt_1a_living" in p["building_b_b03"]["f1_rooms"]
    assert p["zero_shared_doors"] is True
    assert p["zero_shared_archetypes"] is True


def test_site_grounds_parcel_compliance() -> None:
    s = json.loads((REPORTS_DIR / "stapleton_build_summary.json").read_text(encoding="utf-8"))
    gm = s["grounds_metrics"]
    assert gm["courts_and_pads"] == 5
    assert gm["picket_fence_segments"] >= 20
    assert gm["road_encroachment_m2"] == 0.0
    assert gm["sidewalk_encroachment_m2"] == 0.0
    assert gm["parcel_outside_m2"] == 0.0
    assert Path(s["site_overlay_png"]).exists()


def test_fragment_export_and_integration_zero_conflicts() -> None:
    fdir = FRAGMENTS_DIR / WORKTREE_ID
    assert (fdir / "fragment.json").exists()
    assert (fdir / "resources.cfg").exists()
    assert (fdir / "v32_exclusion_layer.json").exists()

    frag = json.loads((fdir / "fragment.json").read_text(encoding="utf-8"))
    assert frag["asset_prefix"] == "atst_"
    assert frag["resources"][0]["resource_name"] == "atlas_stapleton"
    assert frag["resources"][0]["enabled"] is True

    rep = integrate_fragments()
    assert rep["conflict_count"] == 0
    enabled_names = {r["resource_name"] for r in rep["enabled_resources"]}
    assert "atlas_stapleton" in enabled_names
    assert "atlas_pilot_stapleton" not in enabled_names
