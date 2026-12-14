"""Regression tests for Wave 4: Zero-Duplicate Staging Dedup, 1:1 Staten Island Minimap,
8 Zone 1 Meshy+Polymorph Real-Floorplan MLOs, 36-Archetype Meshy Landmarks Kit, and
Zone 1 + Full-Island Meshy Landmarks, Enclosures, Parks & Cemeteries World."""

from __future__ import annotations

import collections
import json
from pathlib import Path

from PIL import Image
import pymateria.gta5 as gta5

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.mlo_hardener import audit_mlo_resource

STAGING_DIR = REPO_ROOT / "build" / "atlas-foundation" / "staging_world_30132"
STAGING_RES = STAGING_DIR / "resources"

ZONE1_MLOS = [
    "atlas_mlo_clove_condo_1000",
    "atlas_mlo_clove_condo_1100",
    "atlas_mlo_clove_medical_1050",
    "atlas_mlo_si_zoo_main",
    "atlas_mlo_mcdonalds_forest",
    "atlas_mlo_carwash_forest",
    "atlas_mlo_is27_school",
    "atlas_mlo_ps45_school",
]


def test_zero_duplicate_stream_filenames_in_staging() -> None:
    """CRITICAL: Guarantees V3.2 never silently shadows atlas_si_streetscape_world,
    atlas_si_road_markings, or minimap YTDs inside staging_world_30132!"""
    seen: dict[str, list[str]] = collections.defaultdict(list)
    for rdir in STAGING_RES.rglob("stream"):
        if not rdir.is_dir():
            continue
        res_name = rdir.parent.name
        for fp in rdir.rglob("*"):
            if not fp.is_file():
                continue
            fname = fp.name.lower()
            if fname == "_manifest.ymf":
                continue
            seen[fname].append(res_name)
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    assert len(dups) == 0, f"Found {len(dups)} colliding stream filenames in staging: {list(dups.items())[:10]}"


def test_1_to_1_staten_island_minimap_resource() -> None:
    res = ATLAS_RESOURCES_DIR / "atlas_si_minimap"
    assert (res / "fxmanifest.lua").is_file()
    assert (res / "client.lua").is_file()
    assert (res / "html" / "index.html").is_file()
    lua = (res / "client.lua").read_text(encoding="utf-8")
    assert "DisplayRadar(false)" in lua
    for img_name in ("si_street_map.png", "si_ortho_map.png"):
        p = res / "html" / img_name
        assert p.is_file(), f"Missing {img_name}"
        with Image.open(p) as im:
            assert im.size == (2560, 2052), f"Expected isotropic 2560x2052, got {im.size}"
    cfg = (STAGING_DIR / "staging_world_30132.cfg").read_text(encoding="utf-8")
    assert "ensure atlas_si_minimap" in cfg


def test_all_8_zone1_polymorph_mlos_audit_and_rage_pass() -> None:
    rep = json.loads((REPORTS_DIR / "polymorph_zone1_report.json").read_text(encoding="utf-8"))
    assert rep["all_rage_ok"] is True
    assert rep["all_audit_ok"] is True
    for name in ZONE1_MLOS:
        res_dir = ATLAS_RESOURCES_DIR / name
        assert (res_dir / "fxmanifest.lua").is_file(), f"Missing {name}"
        audit = audit_mlo_resource(res_dir)
        assert audit["ok"] is True, f"MLO audit failed for {name}: {audit['issues']}"


def test_36_archetype_meshy_landmarks_kit_vram_safe_and_rage_pass() -> None:
    rep = json.loads((REPORTS_DIR / "atlas_si_landmarks_kit_report.json").read_text(encoding="utf-8"))
    assert rep["archetype_count"] == 36
    assert rep["rage_all_ok"] is True
    assert rep["rage_checked"] >= 40
    for ytd_name, mb in rep["ytd_sizes_mb"].items():
        assert mb < 12.0, f"YTD {ytd_name} too large ({mb} MB >= 12 MB VRAM cap)"


def test_island_landmarks_world_unit_scale_and_rage_pass() -> None:
    rep = json.loads((REPORTS_DIR / "atlas_si_landmarks_world_report.json").read_text(encoding="utf-8"))
    assert rep["rage_all_ok"] is True
    assert rep["ymap_slots"] == 4
    assert rep["zone1_entities"] >= 500
    assert rep["replaced_hero_bins_count"] >= 700
    stream_dir = ATLAS_RESOURCES_DIR / "atlas_si_landmarks_world" / "stream"
    assert (stream_dir / "_manifest.ymf").is_file()
    for ym in sorted(stream_dir.glob("*.ymap")):
        md = gta5.MapData.import_rsc(str(ym)).result
        assert len(md.entities) > 0
        for e in md.entities:
            assert abs(e.scale_xy - 1.0) < 1e-4 and abs(e.scale_z - 1.0) < 1e-4, f"Non-unit scale in {ym.name}!"


def test_total_mapdatastore_slots_safely_below_12000_cap() -> None:
    ymaps = list(STAGING_RES.rglob("*.ymap"))
    # Total MapDataStore slots (including si_world_clear's vanilla overrides + all Staten Island tiles & MLOs)
    # must stay strictly below FiveM's 12,000 hard pool cap with >= 100 slots headroom!
    assert len(ymaps) <= 11900, f"Too many total YMAPs ({len(ymaps)}) risking 12,000 MapDataStore cap!"
