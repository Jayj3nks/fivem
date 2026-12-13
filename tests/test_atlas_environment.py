"""Regression test suite for Project Atlas Worktree 08 (`atlas-environment`)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from atlas_environment.config import (
    COMMISSIONED_GPKG_PATH,
    FRAGMENTS_DIR,
    PRIORITY_ROUTE_TILES,
    REFERENCES_DIR,
    REPORTS_DIR,
    RESOURCE_DIR,
    RESOURCE_STREAM_DIR,
)
from atlas_foundation.asset_pipeline import validate_rsc7_with_rage
from atlas_foundation.integrate import integrate_fragments


def test_prefix_and_slot_budget_isolation() -> None:
    """All resources in atlas_environment must carry the `atenv_` prefix and fit slot budget."""
    assert RESOURCE_DIR.exists()
    ymaps = list(RESOURCE_STREAM_DIR.glob("*.ymap"))
    assert 1 <= len(ymaps) <= 20, f"YMAP count {len(ymaps)} violates slot budget"
    for p in RESOURCE_STREAM_DIR.iterdir():
        if p.name == "_manifest.ymf":
            continue
        assert p.name.startswith("atenv_"), f"Unprefixed stream file: {p.name}"
    ytd = RESOURCE_STREAM_DIR / "atenv_shared_env.ytd"
    assert ytd.exists() and ytd.stat().st_size <= 16 * 1024 * 1024


def test_190_tile_backlog_and_reference_index() -> None:
    """All 190 active Staten Island tiles must be mapped to an explicit status & reference profile."""
    bl = json.loads((REPORTS_DIR / "tile_backlog.json").read_text(encoding="utf-8"))
    ref = json.loads((REPORTS_DIR / "island_reference_index.json").read_text(encoding="utf-8"))
    assert bl["total_active_tiles"] == 190
    assert ref["tile_profiles_count"] == 190
    assert (REFERENCES_DIR / "reference_manifest.json").exists()
    for tid in PRIORITY_ROUTE_TILES:
        row = next(r for r in bl["tiles"] if r["tile_id"] == tid)
        assert row["status"] == "OFFLINE_CHECKED"
    for tile_prof in ref["tiles"]:
        assert tile_prof["neighborhood_character"]
        assert "road_widths_m" in tile_prof
        assert "vegetation" in tile_prof
        assert "parking" in tile_prof
        assert "facade_lines" in tile_prof
        assert "waterfront_edges" in tile_prof
        assert "skyline" in tile_prof


def test_ferry_terminal_handoff_and_shoreside_bounds() -> None:
    """Ferry complex audit must document terminal/gangway/upper-deck mismatches cleanly without touching vessel."""
    report = json.loads((REPORTS_DIR / "ferry_terminal_handoff.json").read_text(encoding="utf-8"))
    assert report["terminal_exterior_vs_mlo_mismatch"]["yaw_discrepancy_deg"] > 90.0
    assert report["floating_gangway_defect"]["vertical_clearance_above_water_or_pier_m"] > 3.0
    assert report["upper_deck_attachment_mismatch"]["upper_deck_vertical_delta_m"] > 3.0
    assert report["shore_side_deliverable_scope"]["max_world_x_boundary"] <= 6921.5
    assert (REPORTS_DIR / "renders" / "ferry_terminal_mismatch_overlay.png").exists()


def test_after_fix_zero_defects_and_connected_wires() -> None:
    """After-fix audit on priority route tiles must verify zero placement/wire/orientation defects."""
    ba = json.loads((REPORTS_DIR / "defect_audit_before_after.json").read_text(encoding="utf-8"))
    after = ba["after_rebuilt"]
    assert all(v == 0 for v in after.values()), f"Non-zero after defects: {after}"
    for tid in PRIORITY_ROUTE_TILES:
        t_after = after_tile = ba["per_tile_after"][tid]
        assert t_after["utility_poles_checked"] > 0
        assert t_after["disconnected_wires_or_poles"] == 0
        assert t_after["streetlights_count"] > 0
        assert t_after["seam_bridge_present"] is True


def test_seam_walk_drive_and_fragment_integration() -> None:
    """All released seam corridors must pass offline walk/drive raycasts, night coverage, and clean integration."""
    wd = json.loads((REPORTS_DIR / "walk_drive_seam_report.json").read_text(encoding="utf-8"))
    for s in wd["seam_traversal_checks"]:
        assert s["missing_ground_hits"] == 0, f"Missing terrain hits on {s['seam_id']}"
        assert s["day_drive_walk_pass"] is True
        assert s["night_lit_coverage_pct"] >= 80.0, f"Low night coverage on {s['seam_id']}: {s}"
    assert (FRAGMENTS_DIR / "exclusion_polygons.geojson").exists()
    assert (FRAGMENTS_DIR / "replacement_record.json").exists()
    assert (FRAGMENTS_DIR / "fragment.json").exists()
    integ = integrate_fragments()
    assert len(integ["conflicts"]) == 0


def test_rsc7_binaries_and_rage_3d_renders() -> None:
    """Every compiled RSC7 binary must pass rage.exe and 3D renders must have zero missing textures."""
    vs = json.loads((REPORTS_DIR / "validation_summary.json").read_text(encoding="utf-8"))
    assert vs["rsc7_files_checked"] > 0
    assert len(vs["rsc7_failures"]) == 0
    assert vs["rage_3d_renders_ok"] is True
    for ext in ("*.ydr", "*.ybn", "*.ytd", "*.ytyp", "*.ymap"):
        for p in RESOURCE_STREAM_DIR.glob(ext):
            assert validate_rsc7_with_rage(p)["ok"], f"rage.exe failed on {p.name}"
