"""Verification tests for the three consolidated atlas-southbeach MLO & architectural resources."""

from __future__ import annotations

import json

from atlas_foundation import REPO_ROOT
from atlas_foundation.integrate import integrate_fragments


def test_all_three_sites_built_and_offline_checked() -> None:
    expected = {
        "atlas_southbeach_houses": ("atsb_sb_", 8),
        "atlas_berry_houses": ("atsb_br_", 8),
        "atlas_new_lane": ("atsb_nl_", 1),
    }
    total_ymaps = 0
    all_bins: set[str] = set()
    for res_name, (prefix, count) in expected.items():
        rdir = REPO_ROOT / f"resources/[atlas]/{res_name}"
        assert (rdir / "fxmanifest.lua").exists(), f"Missing fxmanifest in {res_name}"
        meta = json.loads((rdir / "build_metadata.json").read_text(encoding="utf-8"))
        assert meta["runtime_status"] == "OFFLINE_CHECKED", f"{res_name} not OFFLINE_CHECKED"
        assert len(meta["buildings"]) == count
        assert meta["validation"]["checks_passed"] == 17
        assert meta["validation"]["all_passed"] is True
        assert meta["connectivity_and_reload"]["walk_continuity_passed"] is True
        assert meta["connectivity_and_reload"]["streaming_reload_deterministic"] is True
        assert meta["connectivity_and_reload"]["ox_doorlock_synced"] is True

        stream_dir = rdir / "stream"
        ymaps = list(stream_dir.glob("*.ymap"))
        ytyps = list(stream_dir.glob("*.ytyp"))
        ytds = list(stream_dir.glob("*.ytd"))
        assert len(ymaps) == 2
        assert len(ytyps) == 1
        assert len(ytds) == 1
        total_ymaps += len(ymaps)
        for p in stream_dir.iterdir():
            if p.name != "_manifest.ymf":
                assert p.name.startswith(prefix), f"Bad prefix: {p.name}"
        for b in meta["buildings"]:
            all_bins.add(str(b["nyc_bin"]))
            assert all(f["status"] in ("playable", "shell") for f in b["mlo_plan"]["floor_tracking"])

    assert total_ymaps == 6 <= 20
    assert len(all_bins) == 17


def test_worktree_fragment_integration_all_17_bins() -> None:
    integ = integrate_fragments()
    assert integ["valid"] is True
    assert integ["conflict_count"] == 0
    assert "atlas-southbeach" in integ["fragments_loaded"]
    frag = json.loads((REPO_ROOT / "fragments/atlas-southbeach/fragment.json").read_text(encoding="utf-8"))
    assert len(frag["replaced_bins"]) == 17
    assert len(frag["resources"]) == 3
