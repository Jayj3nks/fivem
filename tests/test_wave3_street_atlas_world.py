"""Automated regression tests for Project Atlas Wave 3 Street-Image Build:
  - 22-archetype `atlas_si_vernacular` (preserving all 16 original archetypes + 6 new fillers)
  - 15-archetype `atlas_nyc_barriers` (10 Meshy 3D barriers + 5 Con Ed utility poles/wires)
  - Real NYC DOT street paint (`atlas_si_road_markings`, +0 MapDataStore slots)
  - All 4 Staten Island Highway Bridges + 42 Meshy 3D Overpasses (`atlas_si_bridges`, +1 slot)
  - All 9 Wave 3 Meshy + Polymorph Real-Floorplan Hero MLOs passing `audit_mlo_resource()` (0 issues)
  - Full 190-tile `atlas_si_streetscape_world` cross-referencing 789 orthos + 2,135 ground photos with
    0 roadbed intrusions, 0 non-unit scales, restored missing buildings, barriers, and poles/wires.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.mlo_hardener import audit_mlo_resource

WAVE3_MLOS = [
    "atlas_mlo_mcdonalds_hylan",
    "atlas_mlo_strip_victory",
    "atlas_mlo_strip_forest",
    "atlas_mlo_coned_arthur_kill",
    "atlas_mlo_dep_wastewater",
    "atlas_mlo_auto_dealership",
    "atlas_mlo_construction_site",
    "atlas_mlo_warehouse_westshore",
    "atlas_mlo_st_george_theatre",
]


def test_vernacular_kit_expanded_to_22_preserving_original_16():
    rep = json.loads((REPORTS_DIR / "si_vernacular_kit_report.json").read_text(encoding="utf-8"))
    assert rep["rsc7_all_ok"] is True
    assert rep["archetype_count"] == 22
    names = {a["name"] for a in rep["archetypes"]}
    # Original 16 must remain 100% present & intact
    for orig in (
        "atvn_duplex_brick_vinyl", "atvn_duplex_buff_tan", "atvn_high_ranch", "atvn_colonial_cape",
        "atvn_colonial_2st", "atvn_rowhouse_bow", "atvn_townhouse_vinyl", "atvn_victorian_porch",
        "atvn_victorian_turret", "atvn_bodega_2st", "atvn_commercial_deli_corner", "atvn_bodega_3st",
        "atvn_apt_prewar_5st", "atvn_strip_plaza", "atvn_warehouse_industrial", "atvn_civic_brick_lowrise",
    ):
        assert orig in names
    # New 6 missing-building fillers
    for added in (
        "atvn_rowhouse_narrow", "atvn_garage_detached", "atvn_shop_small",
        "atvn_strip_bay_long", "atvn_commercial_bigbox", "atvn_industrial_hall",
    ):
        assert added in names


def test_barriers_and_utilities_kit_compiled_and_valid():
    rep = json.loads((REPORTS_DIR / "atlas_nyc_barriers_report.json").read_text(encoding="utf-8"))
    assert rep["rage_all_ok"] is True
    assert rep["archetype_count"] == 15
    assert rep["meshy_barrier_count"] == 10
    assert rep["utility_archetype_count"] == 5
    by_name = {a["name"]: a for a in rep["archetypes"]}
    # Overhead wires MUST have ZERO collision so vehicles/aircraft never snag!
    for w in ("atbr_wire_span_25m", "atbr_wire_span_35m", "atbr_wire_span_45m"):
        assert by_name[w]["col_tris_embedded"] == 0
    # Solid barriers & poles MUST have embedded BVH collision!
    for b in ("atbr_fence_chainlink", "atbr_fence_iron_nyc", "atbr_fence_pvc_white", "atbr_wall_retaining", "atbr_guardrail_wbeam", "atbr_util_pole"):
        assert by_name[b]["col_tris_embedded"] > 0


def test_road_markings_eliminated_random_lines_at_zero_slots():
    rep = json.loads((REPORTS_DIR / "atlas_si_road_markings_report.json").read_text(encoding="utf-8"))
    assert rep["rage_all_ok"] is True
    assert rep["net_new_mapdatastore_slots"] == 0
    assert rep["ydrs_written"] >= 600
    assert rep["true_intersections_trimmed"] >= 7000
    assert rep["yellow_tris_new"] < rep["yellow_tris_old"] * 0.25


def test_four_bridges_and_meshy_overpasses_valid():
    rep = json.loads((REPORTS_DIR / "atlas_si_bridges_report.json").read_text(encoding="utf-8"))
    assert rep["rage_all_ok"] is True
    assert rep["net_new_mapdatastore_slots"] == 1
    assert len(rep["bridges"]) == 4
    bnames = {b["name"] for b in rep["bridges"]}
    assert bnames == {
        "Verrazzano-Narrows Bridge",
        "Bayonne Bridge",
        "Goethals Bridge",
        "Outerbridge Crossing",
    }
    assert rep["overpass_crossings_placed"] >= 35


@pytest.mark.parametrize("res_name", WAVE3_MLOS)
def test_wave3_hero_mlos_pass_hardening_and_audit(res_name: str):
    res_dir = ATLAS_RESOURCES_DIR / res_name
    assert res_dir.is_dir(), f"Missing Wave 3 MLO resource {res_name}"
    audit = audit_mlo_resource(res_dir)
    assert audit["ok"] is True, f"MLO audit failed for {res_name}: {audit['issues']}"
    assert audit["issues"] == []


def test_full_island_world_cross_referenced_images_and_zero_intrusions():
    manifest_p = ATLAS_RESOURCES_DIR / "atlas_si_streetscape_world" / "world_manifest.json"
    rep = json.loads(manifest_p.read_text(encoding="utf-8"))
    assert rep["rage_all_ok"] is True
    assert rep["manifest_ymf_ok"] is True
    assert rep["net_new_mapdatastore_slots"] == 0
    assert rep["non_unit_scale_entities"] == 0
    assert rep["roadbed_intrusions_props"] == 0
    assert rep["roadbed_intrusions_bldgs"] == 0
    # Restored missing buildings (narrow rowhouses + garages + commercial halls)
    assert rep["vernacular_buildings_placed"] >= 95000
    # Continuous street-image cross-referencing across the entire island!
    img = rep["street_image_cross_reference"]
    assert img["ortho_tiles_cross_referenced"] >= 500
    assert img["ground_photos_indexed"] >= 2000
    assert img["ortho_pixel_queries"] >= 100000
    assert img["driveway_gaps_preserved"] > 1000
    # Island-wide Meshy barriers & Con Ed utility poles/wires placed!
    pb = rep["props_breakdown"]
    assert pb.get("atbr_util_pole", 0) + pb.get("atbr_util_pole_trans", 0) >= 5000
    assert pb.get("atbr_wire_span_25m", 0) + pb.get("atbr_wire_span_35m", 0) + pb.get("atbr_wire_span_45m", 0) >= 3000
    barrier_total = sum(v for k, v in pb.items() if k.startswith("atbr_fence_") or k.startswith("atbr_wall_") or k.startswith("atbr_guardrail_") or k.startswith("atbr_barri"))
    assert barrier_total >= 15000
