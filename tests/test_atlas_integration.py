"""Automated offline test suite for Project Atlas Worktree 09 (atlas-integration)."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

import pymateria.gta5 as gta5
import pytest

from atlas_foundation import ATLAS_RESOURCES_DIR, FRAGMENTS_DIR, REPO_ROOT
from atlas_foundation.benchmark_reports import (
    generate_performance_comparison,
    generate_task_ledger_and_handoff,
)
from atlas_foundation.reconciliation import (
    build_aggregate_reconciliation,
    capture_baseline_inventory,
)
from atlas_foundation.staging_integrator import (
    FOUNDATION_BASE_SHA,
    _allowed_paths_for_worktree,
    _check_fxmanifest,
    _emit_owner_issue,
    _unwrap_chs,
    audit_aggregate_staging,
    build_staging_server_profile,
    generate_non_destructive_v32_mask,
    inspect_candidate_commit,
    joaat_hash,
)


def test_unwrap_chs_handles_named_hash_and_null() -> None:
    assert _unwrap_chs(gta5.CombinedHashString("atenv_upole_std")) == "atenv_upole_std"
    assert _unwrap_chs(gta5.CombinedHashString(0)) == ""
    assert _unwrap_chs(gta5.CombinedHashString(0x8A75A441)) == "hash_8A75A441"
    assert _unwrap_chs('CombinedHashString("atsg_shared_arch")') == "atsg_shared_arch"
    assert _unwrap_chs(None) == ""


def test_joaat_hash_deterministic_and_case_insensitive() -> None:
    h1 = joaat_hash("atf_pilot_bin5108861_ext")
    h2 = joaat_hash("ATF_PILOT_BIN5108861_EXT")
    assert h1 == h2
    assert 0 <= h1 <= 0xFFFFFFFF
    assert h1 != joaat_hash("atf_pilot_bin5108861_int_shell")


def test_baseline_inventory_counts(tmp_path: Path) -> None:
    inv = capture_baseline_inventory(out_dir=tmp_path)
    totals = inv["v32_map_baseline_profile_25"]["totals"]
    assert totals["resource_count"] == 13
    assert totals["ymap_files_on_disk"] == 11634
    assert totals["ymap_files_on_disk"] <= 11850
    assert (12000 - totals["ymap_files_on_disk"]) == 366
    assert totals["max_single_file_mb"] <= 16.0
    assert inv["phase0_pilot_baseline"]["enabled_in_production"] is False
    assert (tmp_path / "baseline_inventory.json").is_file()
    assert (tmp_path / "BASELINE_REPORT.md").is_file()


def test_reconciliation_68_targets_70_bins_71_rows(tmp_path: Path) -> None:
    rec = build_aggregate_reconciliation(out_dir=tmp_path)
    cs = rec["counts_summary"]
    assert cs["residential_csv_records"] == 62
    assert cs["civic_and_school_unique_sites"] == 6
    assert cs["commissioned_target_records_total"] == 68
    assert cs["total_unique_physical_bins"] == 70
    assert cs["total_gpkg_footprint_rows"] == 71
    assert cs["mlo_instances_enabled_in_staging"] == 68
    assert cs["mlo_instances_disabled_pilot"] == 1
    assert cs["status_breakdown_by_footprint"] == {"ACCEPTED_ENABLED": 71}
    assert sum(1 for r in rec["footprint_records_71"] if r["v32_proxy"]["has_proxy"]) == 41

    # Verify all 22/22 atlas-mariners BINs are covered via fragment resources[*].bins + replaced_bins
    mariners_rows = [r for r in rec["footprint_records_71"] if r["assigned_worktree"] == "atlas-mariners"]
    assert len(mariners_rows) == 22
    assert all(r["integration_status"] == "ACCEPTED_ENABLED" for r in mariners_rows)

    # Verify Cassidy-Lafayette BIN 5001762 sharing & ancillary BIN 5166134 flags
    cassidy_5001762 = [r for r in rec["footprint_records_71"] if r["nyc_bin"] == "5001762"]
    assert len(cassidy_5001762) == 2
    assert any("SHARED_BIN_DUPLICATED_IN_GPKG" in f for f in cassidy_5001762[0]["reconciliation_flags"])
    assert any("5166134" in f for f in cassidy_5001762[0]["reconciliation_flags"])


def test_fxmanifest_check_allows_script_harness_and_enforces_map_rules() -> None:
    assert _check_fxmanifest(ATLAS_RESOURCES_DIR / "atlas_integration") == []
    assert _check_fxmanifest(ATLAS_RESOURCES_DIR / "atlas_pilot_stapleton") == []


def test_audit_aggregate_clean_and_synthetic_defect_detection(tmp_path: Path) -> None:
    # 1. Clean current combined Wave 1 + Wave 2 integration (10 enabled resources) must pass with 0 errors
    clean_rep = audit_aggregate_staging(
        fragments_root=FRAGMENTS_DIR,
        resources_root=ATLAS_RESOURCES_DIR,
        write_report=False,
    )
    assert clean_rep["audited_resources_count"] == 10
    assert clean_rep["valid"] is True
    assert clean_rep["total_errors"] == 0
    assert any("atenv_streetlights_lod.ymap" in w for w in clean_rep["warnings"])

    # 2. Pilot copied twice across two synthetic fragments triggers exact duplicate/orphan/overlap/pool checks
    frags_root = tmp_path / "fragments"
    res_root = tmp_path / "resources"
    for suffix, wid, b_id in [("a", "atlas-stgeorge", "5000063"), ("b", "atlas-stapleton", "5108861")]:
        rname = f"synth_res_{suffix}"
        shutil.copytree(ATLAS_RESOURCES_DIR / "atlas_pilot_stapleton", res_root / rname)
        fdir = frags_root / wid
        fdir.mkdir(parents=True, exist_ok=True)
        (fdir / "fragment.json").write_text(
            json.dumps({
                "worktree_id": wid,
                "asset_prefix": "atsg_" if suffix == "a" else "atst_",
                "foundation_snapshot_id": "ATLAS-SNAPSHOT-2026-12-13-V1",
                "replaced_bins": ["5000063"],
                "resources": [
                    {
                        "resource_name": rname,
                        "resource_path": f"resources/[atlas]/{rname}",
                        "enabled": True,
                        "bins": ["5108861", b_id],
                    }
                ],
            }),
            encoding="utf-8",
        )

    # Add an orphaned .ybn unreferenced by any YMAP/YTYP
    shutil.copy2(
        res_root / "synth_res_a" / "stream" / "atf_pilot_bin5108861_ext_col.ybn",
        res_root / "synth_res_a" / "stream" / "orphan_unreferenced.ybn",
    )

    bad_rep = audit_aggregate_staging(
        fragments_root=frags_root,
        resources_root=res_root,
        v32_baseline_ymap_count=11999,
    )
    assert bad_rep["valid"] is False
    assert len(bad_rep["checks"]["duplicate_archetypes"]) >= 1
    assert len(bad_rep["checks"]["duplicate_guids"]) >= 1
    assert any("orphan_unreferenced.ybn" in msg for msg in bad_rep["checks"]["orphaned_collisions"])
    assert len(bad_rep["checks"]["overlapping_replacements"]) >= 2  # shared BIN 5108861 & replaced_bin 5000063
    assert any("MapDataStore exceeded hard cap" in msg for msg in bad_rep["checks"]["oversized_bounds_or_files"])


def test_candidate_inspection_anchor_and_ownership_rejection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A worktree branch sitting at foundation base SHA cleanly reports PENDING_CANDIDATE_COMMIT
    pending = inspect_candidate_commit("atlas-stgeorge", candidate_ref=FOUNDATION_BASE_SHA, emit_issue_on_fail=False)
    assert pending["status"] == "PENDING_CANDIDATE_COMMIT"
    assert pending["accepted"] is False

    # Ownership scope enforcement (allows own resource/package/scripts/tests, blocks shared/other worktrees)
    allowed = _allowed_paths_for_worktree("atlas-stgeorge", "resources/[atlas]/atlas_stgeorge")
    assert "server.cfg".startswith(allowed) is False
    assert "config/atlas/coordinate_system.json".startswith(allowed) is False
    assert "resources/[atlas]/atlas_curtis/stream/x.ydr".startswith(allowed) is False
    assert "scripts/atlas_curtis/foo.py".startswith(allowed) is False
    assert "resources/[atlas]/atlas_stgeorge/fxmanifest.lua".startswith(allowed) is True
    assert "scripts/atlas_stgeorge/bldg_18_richmond.py".startswith(allowed) is True
    assert "tests/test_atlas_environment.py".startswith(_allowed_paths_for_worktree("atlas-environment", "resources/[atlas]/atlas_environment")) is True

    # Multi-resource & worktree-specific allowances (southbeach 3 sites, stapleton HANDOFF_ATST.md, todthill scripts/todthill/)
    sb_allowed = _allowed_paths_for_worktree("atlas-southbeach", "resources/[atlas]/atlas_southbeach")
    assert "resources/[atlas]/atlas_southbeach_houses/fxmanifest.lua".startswith(sb_allowed) is True
    assert "resources/[atlas]/atlas_berry_houses/fxmanifest.lua".startswith(sb_allowed) is True
    assert "resources/[atlas]/atlas_new_lane/fxmanifest.lua".startswith(sb_allowed) is True
    assert "HANDOFF_ATST.md".startswith(_allowed_paths_for_worktree("atlas-stapleton", "resources/[atlas]/atlas_stapleton")) is True
    assert "scripts/todthill/compiler.py".startswith(_allowed_paths_for_worktree("atlas-todthill", "resources/[atlas]/atlas_todthill")) is True

    # Simulate an unanchored atlas-environment candidate with an out-of-scope file edit
    cand_sha = "deadbeef1234567890abcdef1234567890abcdef"
    frag_payload = json.dumps({
        "worktree_id": "atlas-environment",
        "asset_prefix": "atenv_",
        "foundation_snapshot_id": "ATLAS-SNAPSHOT-2026-12-13-V1",
        "required_anchor_revisions": ["stgeorge@sha123"],
        "resources": [],
    }).encode("utf-8")

    from atlas_foundation import staging_integrator as si

    monkeypatch.setattr(si, "INTEGRATION_BUILD_DIR", tmp_path)
    monkeypatch.setattr(si, "ISSUES_DIR", tmp_path / "issues")

    def fake_git(args: list[str], cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
        if args[:2] == ["rev-parse", "--verify"]:
            return subprocess.CompletedProcess(args, 0, stdout=cand_sha + "\n", stderr="")
        if args[0] == "rev-parse":
            return subprocess.CompletedProcess(args, 0, stdout=FOUNDATION_BASE_SHA + "\n", stderr="")
        if args[0] == "merge-base":
            return subprocess.CompletedProcess(args, 0, stdout=FOUNDATION_BASE_SHA + "\n", stderr="")
        if args[0] == "diff":
            return subprocess.CompletedProcess(args, 0, stdout="config/coordinate_system.json\n", stderr="")
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    orig_run = subprocess.run

    def fake_subproc_run(cmd: list[str], *a: object, **kw: object) -> subprocess.CompletedProcess[str]:
        if len(cmd) >= 7 and cmd[0] == "git" and cmd[3] == "archive":
            out_idx = cmd.index("-o") + 1
            tar_p = Path(cmd[out_idx])
            with tarfile.open(tar_p, "w") as tf:
                ti = tarfile.TarInfo("fragments/atlas-environment/fragment.json")
                ti.size = len(frag_payload)
                tf.addfile(ti, io.BytesIO(frag_payload))
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        return orig_run(cmd, *a, **kw)

    monkeypatch.setattr(si, "_run_git", fake_git)
    monkeypatch.setattr(si.subprocess, "run", fake_subproc_run)
    res = inspect_candidate_commit("atlas-environment", candidate_ref="atlas-environment", accepted_anchors=set())
    assert res["accepted"] is False
    cats = {f["category"] for f in res["findings"]}
    assert "PATH_OWNERSHIP_VIOLATION" in cats
    assert "UNMET_ENVIRONMENT_ANCHORS" in cats
    assert set(res["issue_files"].keys()) == {"json", "markdown"}
    assert Path(res["issue_files"]["json"]).is_file()
    assert Path(res["issue_files"]["markdown"]).is_file()

    # Verify standalone issue emitter formatting
    jp, mp = _emit_owner_issue("atlas-curtis", "abc1234567890", [{"category": "TEST", "detail": "demo"}], out_dir=tmp_path)
    assert jp.is_file() and mp.is_file()


def test_non_destructive_v32_mask_and_rollback(tmp_path: Path) -> None:
    mask_dir = tmp_path / "atlas_v32_mask"
    # Mask Borough Hall (BIN 5000063), known to have a V3.2 proxy in tile_015_017
    masked = generate_non_destructive_v32_mask(["5000063"], mask_dir)
    assert masked["enabled"] is True
    assert len(masked["masked_ymaps"]) >= 1
    assert len(masked["masked_ybns"]) >= 1

    ymap_out = mask_dir / "stream" / masked["masked_ymaps"][0]["file"]
    ybn_out = mask_dir / "stream" / masked["masked_ybns"][0]["file"]
    md = gta5.MapData.import_rsc(str(ymap_out)).result
    assert len(md.entities) == masked["masked_ymaps"][0]["remaining"]
    bnd = gta5.Bound.import_rsc(str(ybn_out)).result
    assert isinstance(bnd, gta5.BoundComposite)

    # Disabling batch -> empty replaced_bins -> mask cleanly removed (restoring V3.2 proxies)
    unmasked = generate_non_destructive_v32_mask([], mask_dir)
    assert unmasked["enabled"] is False
    assert unmasked["masked_ymaps"] == 0
    assert not mask_dir.exists()


def test_reversible_staging_profiles_and_honest_perf_reports(tmp_path: Path) -> None:
    stg_dir = tmp_path / "staging"
    state = build_staging_server_profile(disabled_worktrees=["atlas-stapleton"], port=30133, out_dir=stg_dir)
    assert state["port"] == 30133
    assert "atlas-stapleton" in state["disabled_worktrees"]

    comb_txt = Path(state["profiles"]["combined"]).read_text(encoding="utf-8")
    pilot_txt = Path(state["profiles"]["pilot_isolated"]).read_text(encoding="utf-8")
    assert 'set atlas_staging_enabled "true"' in comb_txt
    assert "ensure atlas_integration" in comb_txt
    assert "127.0.0.1:30133" in comb_txt
    assert "ensure atlas_pilot_stapleton" in pilot_txt

    # When production atlas_stapleton is enabled, disposable pilot MUST remain blocked
    stg_prod_dir = tmp_path / "staging_prod"
    prod_state = build_staging_server_profile(disabled_worktrees=[], port=30134, out_dir=stg_prod_dir)
    prod_pilot_txt = Path(prod_state["profiles"]["pilot_isolated"]).read_text(encoding="utf-8")
    assert "BLOCKED: atlas_pilot_stapleton" in prod_pilot_txt
    assert "\nensure atlas_pilot_stapleton" not in prod_pilot_txt

    perf = generate_performance_comparison(out_dir=tmp_path / "rep")
    assert perf["client_benchmark_ingestion"]["client_session_status"] == "PENDING_CLIENT_SESSION"
    handoff = generate_task_ledger_and_handoff(out_dir=tmp_path / "rep")
    assert (tmp_path / "rep" / "PERFORMANCE_COMPARISON.md").is_file()
    assert (tmp_path / "rep" / "TASK_LEDGER.md").is_file()
    assert (tmp_path / "rep" / "KNOWN_LIMITATIONS_AND_HANDOFF.md").is_file()
    assert handoff["client_session_status"] == "PENDING_CLIENT_SESSION"
