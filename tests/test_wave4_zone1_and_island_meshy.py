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
            assert im.size == (2560, 2246), f"Expected isotropic 2560x2246, got {im.size}"
            # Verify ZERO jagged tile blocks or fake harbor-glare water blobs in open ocean patches!
            import numpy as np
            arr = np.asarray(im.convert("RGB"), dtype=np.float32)
            # Sample open-ocean patches: NW corner, NE harbor, far SE ocean (off South Beach beyond Hoffman/Swinburne)
            for (y0, y1, x0, x1) in ((60, 220, 60, 300), (60, 220, 2220, 2480), (1500, 1850, 2150, 2480)):
                patch = arr[y0:y1, x0:x1]
                ch_std = float(patch.std(axis=(0, 1)).max())
                assert ch_std < 2.0, f"{img_name} has stray water artifact in patch ({x0},{y0}): max_ch_std={ch_std:.2f}"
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
    assert rep["archetype_count"] >= 45
    assert rep["rage_all_ok"] is True
    assert rep["rage_checked"] >= 51
    # Must split into 4 smaller YTDs (<5.5 MB disk / <12 MiB physical) so FXServer emits ZERO memory warnings!
    ytd_files = sorted((ATLAS_RESOURCES_DIR / "atlas_si_landmarks_kit" / "stream").glob("*.ytd"))
    assert len(ytd_files) == 4, f"Expected 4 split YTDs, found {[p.name for p in ytd_files]}"
    assert all(p.name != "atlk_civic_comm.ytd" for p in ytd_files), "Legacy oversized atlk_civic_comm.ytd must not exist!"
    for p in ytd_files:
        mb = p.stat().st_size / (1024 * 1024)
        assert mb < 5.5, f"YTD {p.name} too large ({mb:.2f} MB >= 5.5 MB -> risks >16 MiB FXServer warning)"


def test_island_landmarks_world_unit_scale_and_rage_pass() -> None:
    rep = json.loads((REPORTS_DIR / "atlas_si_landmarks_world_report.json").read_text(encoding="utf-8"))
    assert rep["rage_all_ok"] is True
    assert rep["ymap_slots"] == 4
    assert rep["zone1_entities"] >= 500
    assert rep["replaced_hero_bins_count"] >= 450
    stream_dir = ATLAS_RESOURCES_DIR / "atlas_si_landmarks_world" / "stream"
    assert (stream_dir / "_manifest.ymf").is_file()
    for ym in sorted(stream_dir.glob("*.ymap")):
        md = gta5.MapData.import_rsc(str(ym)).result
        assert len(md.entities) > 0
        for e in md.entities:
            assert abs(e.scale_xy - 1.0) < 1e-4 and abs(e.scale_z - 1.0) < 1e-4, f"Non-unit scale in {ym.name}!"


def test_all_358_streetscape_ymaps_readable_zero_invalid_pointer() -> None:
    """CRITICAL REGRESSION: Guarantees MAX_PROPS_PER_YMAP<=3400 prevents pymateria RSC7 multi-page null pointers!"""
    ss_dir = ATLAS_RESOURCES_DIR / "atlas_si_streetscape_world" / "stream"
    ymaps = sorted(ss_dir.glob("*.ymap"))
    assert len(ymaps) == 358, f"Expected 358 streetscape YMAPs, found {len(ymaps)}"
    for yp in ymaps:
        md = gta5.MapData.import_rsc(str(yp)).result
        assert len(md.entities) <= 3400, f"{yp.name} exceeds single-page cap ({len(md.entities)} > 3400)"


def test_driveway_gates_have_open_bvh_walkthrough_corridor() -> None:
    """CRITICAL REGRESSION: Guarantees all 919 industrial & civic driveway gates have open center BVH walkthroughs!"""
    import numpy as np
    import pymateria.gta5.gen8 as gta5_gen8

    def _center_hits(ydr_path: Path, x_half: float) -> int:
        dr = gta5_gen8.Drawable.import_rsc(str(ydr_path)).result
        bounds = [ch.bound for ch in dr.bound.bounds] if hasattr(dr.bound, "bounds") else [dr.bound]
        hits = 0
        for b in bounds:
            if not (hasattr(b, "primitives") and hasattr(b, "vertices")):
                continue
            verts = [np.array([v.position.x, v.position.y, v.position.z], dtype=np.float64) for v in b.vertices]
            for pr in b.primitives:
                idxs = [int(i.index) for i in pr.indices]
                pts = np.array([verts[i] for i in idxs])
                if pts[:, 0].max() >= -x_half and pts[:, 0].min() <= x_half and pts[:, 2].max() >= 0.3 and pts[:, 2].min() <= 2.0:
                    hits += 1
        return hits

    bdir = ATLAS_RESOURCES_DIR / "atlas_nyc_barriers" / "stream"
    assert _center_hits(bdir / "atbr_util_pole.ydr", 0.5) > 0, "Positive BVH sanity check failed on pole!"
    assert _center_hits(bdir / "atbr_gate_chainlink.ydr", 1.2) == 0, "Chainlink gate center is blocked!"
    assert _center_hits(bdir / "atbr_gate_iron_nyc.ydr", 1.0) == 0, "Iron NYC gate center is blocked!"


def test_staging_zero_windows_max_path_violations_and_forensic_zero_defects() -> None:
    """CRITICAL REGRESSION: Ensures NO staging file path hits Windows MAX_PATH (260 chars) & forensic audit is 0-defect!"""
    for cat in STAGING_RES.iterdir():
        if not cat.is_dir():
            continue
        for rdir in cat.iterdir():
            if not rdir.is_dir():
                continue
            for p in rdir.rglob("*"):
                assert len(str(p)) < 260, f"Windows MAX_PATH violation ({len(str(p))} >= 260): {p}"

    rep_p = REPORTS_DIR / "final_forensic_audit_report.json"
    assert rep_p.is_file(), "Missing final_forensic_audit_report.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8"))
    assert rep["audit_1_staging_ymaps"]["unreadable_ymaps_count"] == 0
    assert rep["audit_1_staging_ymaps"]["non_unit_scale_entities"] == 0
    assert rep["audit_1_staging_ymaps"]["duplicate_stream_filenames"] == 0
    assert rep["audit_1_staging_ymaps"]["files_over_max_path_260"] == 0
    assert rep["audit_2_bvh_and_ytds"]["corridor_failures"] == []
    assert rep["audit_2_bvh_and_ytds"]["invisible_overhangs"] == []
    assert rep["audit_2_bvh_and_ytds"]["landmarks_ytds_ok"] is True
    assert rep["audit_3_spatial_and_parking"]["road_hits_count"] == 0
    assert rep["audit_3_spatial_and_parking"]["intersection_hits_count"] == 0
    assert rep["audit_3_spatial_and_parking"]["neighbor_bldg_overlaps_count"] == 0
    assert rep["audit_3_spatial_and_parking"]["dem_z_drifts_count"] == 0
    assert rep["audit_3_spatial_and_parking"]["island_park_paved_hits_count"] == 0


def test_total_mapdatastore_slots_safely_below_12000_cap() -> None:
    ymaps = list(STAGING_RES.rglob("*.ymap"))
    # Total MapDataStore slots (including si_world_clear's vanilla overrides + all Staten Island tiles & MLOs)
    # must stay strictly below FiveM's 12,000 hard pool cap with >= 100 slots headroom!
    assert len(ymaps) <= 11900, f"Too many total YMAPs ({len(ymaps)}) risking 12,000 MapDataStore cap!"


def test_native_gta_world_flush_curbs_ghost_free_ybns_zero_cemetery_spill_and_8_sectors() -> None:
    """Locks in our 100% Native GTA V non-MLO world, 760 flush curbs + ghost-free YBNs, 0 cemetery spill & 8 sectors."""
    rep_p = REPORTS_DIR / "native_world_forensic_audit_report.json"
    assert rep_p.is_file(), "Missing native_world_forensic_audit_report.json"
    rep = json.loads(rep_p.read_text(encoding="utf-8"))
    assert rep["unreadable_ymaps"] == 0
    assert rep["over_3400_ymaps"] == 0
    assert rep["custom_non_mlo_bldg_boxes"] == 0
    assert rep["perm_non_unit_scale_entities"] == 0
    assert rep["total_native_gta_buildings"] >= 95000
    assert rep["total_surveyed_and_1to1_props"] >= 130000
    assert rep["official_osm_cemeteries"] >= 40
    assert rep["total_native_graves"] >= 8500
    assert rep["graves_outside_official_cemetery"] == 0
    assert rep["flush_curb_ground_ydrs"] == 760
    assert rep["ghost_free_paired_ybns"] == 760
    assert rep["staging_duplicate_stream_files"] == 0
    assert rep["staging_files_over_max_path_260"] == 0
    assert rep["landmarks_ytds_over_5_5mb"] == []
    assert rep["gantry_drive_under_center_bvh_hits"] == 0
    assert rep["moravian_gate_drive_through_center_bvh_hits"] == 0
    assert rep["eltingville_arch_walk_under_center_bvh_hits"] == 0

    sector_jsons = sorted((REPO_ROOT / "config" / "atlas-foundation" / "sectors").rglob("pinned_1to1.json"))
    assert len(sector_jsons) == 8, f"Expected all 8 sector pinned_1to1.json files, found {len(sector_jsons)}"
    for sj in sector_jsons:
        d = json.loads(sj.read_text(encoding="utf-8"))
        assert len(d.get("fences", [])) + len(d.get("props", [])) >= 100, f"Sparse sector tracing in {sj}"

    # CRITICAL VISIBILITY REGRESSION: _manifest.ymf MUST NEVER list GTA V permanent ITYPs
    # (building_xrefs=hash_BEEBC74E, v_trees, v_fences, v_utility, etc.) or retired aliases/boxes,
    # while ALLOWING our custom streamed ITYPs + verified genuine Rockstar streamed `*_strm` ITYPs!
    import subprocess
    import xml.etree.ElementTree as ET
    from atlas_foundation import RAGE_EXE

    def _joaat_hex(s: str) -> str:
        h = 0
        for ch in s.lower().encode("ascii"):
            h = (h + ch) & 0xFFFFFFFF
            h = (h + (h << 10)) & 0xFFFFFFFF
            h ^= h >> 6
        h = (h + (h << 3)) & 0xFFFFFFFF
        h ^= h >> 11
        h = (h + (h << 15)) & 0xFFFFFFFF
        return f"hash_{h:08X}"

    allowed_streamed = {
        "atlk_si_landmarks", _joaat_hex("atlk_si_landmarks"),
        "atbr_nyc_barriers", _joaat_hex("atbr_nyc_barriers"),
    }
    tile_deps_p = REPORTS_DIR / "rockstar_tile_strm_ytyps.json"
    assert tile_deps_p.is_file(), "Missing rockstar_tile_strm_ytyps.json"
    for yt_list in json.loads(tile_deps_p.read_text(encoding="utf-8")).values():
        for yt in yt_list:
            assert yt.endswith("_strm"), f"Non-streamed ITYP in rockstar_tile_strm_ytyps.json: {yt}"
            allowed_streamed.add(yt)
            allowed_streamed.add(_joaat_hex(yt))

    forbidden_permanent = {
        "building_xrefs", _joaat_hex("building_xrefs"),
        "v_trees", _joaat_hex("v_trees"),
        "v_fences", _joaat_hex("v_fences"),
        "v_utility", _joaat_hex("v_utility"),
        "v_bush", _joaat_hex("v_bush"),
        "v_rooftop", _joaat_hex("v_rooftop"),
        "v_construction", _joaat_hex("v_construction"),
        "v_rubbish", _joaat_hex("v_rubbish"),
        "v_traffic_lights", _joaat_hex("v_traffic_lights"),
        "si_v3_vanilla_refs", _joaat_hex("si_v3_vanilla_refs"),
        "atvn_si_vernacular", _joaat_hex("atvn_si_vernacular"),
    }
    for res_nm in ("atlas_si_streetscape_world", "atlas_si_landmarks_world"):
        ymf_p = ATLAS_RESOURCES_DIR / res_nm / "stream" / "_manifest.ymf"
        r = subprocess.run([str(RAGE_EXE), "--no-update-check", "resource", "dump", str(ymf_p)], capture_output=True, text=True)
        assert r.returncode == 0, f"rage dump failed on {ymf_p}: {r.stderr}"
        root = ET.fromstring(r.stdout)
        deps = {it.text for it in root.findall(".//imapDependencies_2/Item/itypDepArray/Item") if it.text}
        bad_deps = sorted(d for d in deps if (d in forbidden_permanent) or (d not in allowed_streamed))
        assert not bad_deps, f"Poisoned permanent/unknown ITYP deps in {res_nm}/_manifest.ymf: {bad_deps}"


def test_a_plus_zero_invisible_si_v3_ref_zero_atvn_boxes_and_rockstar_landmarks() -> None:
    """GTA V EXPANSION REGRESSION: Locks in 0 broken `si_v3_ref_*` aliases, 0 retired `atvn_*` boxes,
    0 lollipop bushes, authentic Rockstar `cs6_10_gas_station`s, twin `dt1_16_build005` Clove towers,
    and all Zone 1 hero landmarks + 36ft golf safety nets present!"""
    ss_dir = ATLAS_RESOURCES_DIR / "atlas_si_streetscape_world" / "stream"
    lw_dir = ATLAS_RESOURCES_DIR / "atlas_si_landmarks_world" / "stream"
    counts: collections.Counter[str] = collections.Counter()
    for ym in list(ss_dir.glob("*.ymap")) + list(lw_dir.glob("*.ymap")):
        md = gta5.MapData.import_rsc(str(ym)).result
        for e in md.entities:
            nm = str(e.archetype_name.string or "").lower()
            if nm.startswith("si_v3_ref_"):
                counts["si_v3_ref"] += 1
            elif nm.startswith("atvn_"):
                counts["atvn_box"] += 1
            elif nm in ("prop_bush_neat_02", "cs6_10_gas_station", "dt1_16_build005", "atlk_golf_high_net",
                        "atlk_nyc_privet_hedge", "atlk_clove_stone_house",
                        "atlk_clove_stone_bridge", "atlk_golf_clubhouse"):
                counts[nm] += 1
    assert counts["si_v3_ref"] == 0, f"Found {counts['si_v3_ref']} invisible si_v3_ref_* entities!"
    assert counts["atvn_box"] == 0, f"Found {counts['atvn_box']} retired procedural atvn_* box entities!"
    assert counts["prop_bush_neat_02"] == 0, f"Found {counts['prop_bush_neat_02']} legacy lollipop bushes!"
    assert counts["cs6_10_gas_station"] >= 40, f"Expected >=40 real Rockstar gas stations, got {counts['cs6_10_gas_station']}"
    assert counts["dt1_16_build005"] >= 2, f"Expected twin 10-story Clove Rd condo towers (dt1_16_build005), got {counts['dt1_16_build005']}"
    assert counts["atlk_golf_high_net"] >= 200, f"Expected >=200 36ft golf safety net segments, got {counts['atlk_golf_high_net']}"
    assert counts["atlk_clove_stone_house"] >= 1
    assert counts["atlk_clove_stone_bridge"] >= 3
    assert counts["atlk_golf_clubhouse"] >= 1


def test_27_genuine_rockstar_playable_mlos_and_precision_cad_ground() -> None:
    """Locks in our 27 walk-in Rockstar AAA MLOs (139 rooms, 5,000 props), Precision Civil-CAD roads/curbs/sidewalks,
    1024px ground PBR YTDs (<5.5 MB), and clean staging server config retiring all bare dark-wooden Polymorph shells!"""
    rk_dir = ATLAS_RESOURCES_DIR / "atlas_si_rockstar_mlos" / "stream"
    rk_rep = json.loads((REPORTS_DIR / "atlas_si_rockstar_mlos_report.json").read_text(encoding="utf-8"))
    assert rk_rep["mlos_placed"] == 27
    assert rk_rep["total_interior_rooms"] >= 130
    assert rk_rep["total_interior_props"] >= 4800
    assert rk_rep["rage_all_ok"] is True
    assert (rk_dir / "_manifest.ymf").is_file()
    mlo_ymaps = sorted(p for p in rk_dir.glob("si_rkmlo_*.ymap") if p.stem != "si_rkmlo_exteriors")
    assert len(mlo_ymaps) == 27
    for ym in mlo_ymaps:
        md = gta5.MapData.import_rsc(str(ym)).result
        assert int(md.content_flags) == 73, f"{ym.name} has wrong contentFlags {md.content_flags} (expected 73)"
        assert len(md.entities) == 1
        assert abs(md.entities[0].scale_xy - 1.0) < 1e-4 and abs(md.entities[0].scale_z - 1.0) < 1e-4

    # Precision CAD ground + 1024px PBR YTDs (<5.5 MB)
    rm_rep = json.loads((REPORTS_DIR / "atlas_si_road_markings_report.json").read_text(encoding="utf-8"))
    assert rm_rep["ydrs_written"] == 760
    assert rm_rep["rage_all_ok"] is True
    assert rm_rep["cad_corridor_totals"]["cad_sidewalk_tris"] > 5_000_000
    assert rm_rep["cad_corridor_totals"]["cad_curb_tris"] > 8_000_000
    assert rm_rep["ground_ytd_report"]["ytds_written"] == 6
    assert rm_rep["ground_ytd_report"]["ytd_size_mb"] < 5.5
    assert rm_rep["ground_ytd_report"]["rage_ok"] is True

    # Staging cfg must load atlas_si_rockstar_mlos and NEVER load retired bare shells or si_clean_vanilla_refs!
    cfg = (STAGING_DIR / "staging_world_30132.cfg").read_text(encoding="utf-8")
    assert "ensure atlas_si_rockstar_mlos" in cfg
    for retired in ("ensure si_clean_vanilla_refs", "ensure atlas_si_vernacular", "ensure atlas_mlo_clove_condo_1000", "ensure atlas_mlo_mcdonalds_forest"):
        assert retired not in cfg, f"Retired resource still enabled in staging_world_30132.cfg: {retired}"
