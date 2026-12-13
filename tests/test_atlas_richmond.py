"""Regression & Acceptance Test Suite for Project Atlas Worktree 04 (`atlas-richmond`)."""

from __future__ import annotations

import json
from pathlib import Path

from atlas_foundation.integrate import integrate_fragments
from atlas_richmond import BUILDING_SPECS, FRAGMENTS_DIR, REPORTS_DIR, RESOURCE_DIR, STREAM_DIR
from atlas_richmond.mlo_layouts import MIN_CEILING_HEIGHT_M, build_richmond_mlo_plan
from atlas_richmond.packaging import load_commissioned_record


def test_ten_record_audit_reconciles_all_records() -> None:
    adata = json.loads((REPORTS_DIR / "ten_record_audit.json").read_text(encoding="utf-8"))
    assert adata["csv_records_total"] == 10
    assert adata["richmond_terrace_records"] == 6
    assert adata["cassidy_lafayette_records"] == 4
    assert adata["unique_physical_commissioned_bins"] == 9
    assert adata["shared_bin_reconciliation"]["bin"] == "5001762"
    assert all(r["workflow_status"] == "OFFLINE_CHECKED" for r in adata["records"])


def test_two_independent_placement_layers_and_budget() -> None:
    # Single consolidated shared texture dictionary
    ytds = list(STREAM_DIR.glob("*.ytd"))
    assert len(ytds) == 1 and ytds[0].name == "atrm_shared_arch.ytd"

    # Two independent placement layers (Richmond Terrace & Cassidy-Lafayette)
    for layer in ("atrm_richmond_terrace", "atrm_cassidy_lafayette"):
        assert (STREAM_DIR / f"{layer}.ytyp").exists()
        assert (STREAM_DIR / f"{layer}_ext.ymap").exists()
        assert (STREAM_DIR / f"{layer}_milo_.ymap").exists()

    ymaps = list(STREAM_DIR.glob("*.ymap"))
    assert len(ymaps) == 4 <= 20
    assert (STREAM_DIR / "_manifest.ymf").exists()

    fx = (RESOURCE_DIR / "fxmanifest.lua").read_text(encoding="utf-8")
    assert "this_is_a_map 'yes'" in fx
    assert "atrm_richmond_terrace.ytyp" in fx
    assert "atrm_cassidy_lafayette.ytyp" in fx


def test_validation_17_checks_all_passed() -> None:
    vdata = json.loads((REPORTS_DIR / "validation_report.json").read_text(encoding="utf-8"))
    assert vdata["total_checks"] == 17
    assert vdata["passed_checks"] == 17
    assert vdata["all_17_passed"] is True
    assert vdata["budget"]["under_16mb_ceiling"] is True
    assert len(vdata["per_building_qa"]) == 9
    for qa in vdata["per_building_qa"]:
        assert qa["overall_pass"] is True
        assert qa["all_doors_walkable"] is True
        assert qa["all_room_floors_solid"] is True
        assert qa["missing_textures"] == []


def test_mlo_clearances_all_nine_buildings() -> None:
    for nyc_bin, spec in BUILDING_SPECS.items():
        rec = load_commissioned_record(nyc_bin)
        h = float(spec["roof_z_m"]) - float(spec["floor_datum_z_m"])
        plan = build_richmond_mlo_plan(nyc_bin, spec, rec["local_poly"], h)
        cr = plan["clearance_report"]
        assert cr["valid"] is True
        assert cr["ceiling_height_m"] >= MIN_CEILING_HEIGHT_M
        assert cr["fits_inside_exterior_shell"] is True
        assert cr["all_rooms_reachable"] is True
        assert cr["violations"] == []
        assert "provenance_breakdown" in plan


def test_fragment_integration_zero_conflicts() -> None:
    fpath = FRAGMENTS_DIR / "fragment.json"
    assert fpath.exists()
    frag = json.loads(fpath.read_text(encoding="utf-8"))
    assert frag["worktree_id"] == "atlas-richmond"
    assert frag["asset_prefix"] == "atrm_"
    bins = frag["resources"][0]["bins"]
    assert len(bins) == len(set(bins))  # BIN 5001762 deduplicated
    integ = integrate_fragments()
    assert integ["conflict_count"] == 0
    assert integ["valid"] is True


def test_environment_seam_isolation() -> None:
    sdata = json.loads((REPORTS_DIR / "environment_seam_report.json").read_text(encoding="utf-8"))
    iso = sdata["stgeorge_district_isolation"]
    assert iso["distinct_from_stgeorge"] is True
    assert iso["min_distance_to_stgeorge_courthouses_m"] > 500.0
    assert sdata["v32_placeholder_building_overlaps"] == []
    assert len(sdata["v32_environment_prop_conflicts_within_6m"]) == 22
    excl = json.loads((FRAGMENTS_DIR / "exclusions.json").read_text(encoding="utf-8"))
    assert excl["v32_building_placeholders_replaced"] == []
    assert len(excl["v32_environment_props_to_mask"]) == 18
    assert all(e["distance_m"] < 3.5 for e in excl["v32_environment_props_to_mask"])
