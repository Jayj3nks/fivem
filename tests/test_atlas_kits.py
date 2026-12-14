"""Automated Verification Suite for Project Atlas NYC Streetscape Prop Kit,
Staten Island Vernacular Building Kit, and Street-Atlas Procedural Placement Engine.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, FULL_GPKG_PATH
from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.kits.kit_placer import generate_corridor_placement
from atlas_foundation.street_atlas import GPKG_PATH as STREET_GPKG_PATH


def _joaat(s: str) -> int:
    h = 0
    for ch in s.lower().encode("ascii"):
        h = (h + ch) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


def _check_kit_resource(
    resource_name: str,
    prefix: str,
    ytd_name: str,
    ytyp_name: str,
    expected_count: int,
    report_path: Path,
    require_slope_skirt: bool = False,
) -> list[str]:
    rdir = ATLAS_RESOURCES_DIR / resource_name
    sdir = rdir / "stream"
    assert rdir.is_dir(), f"Missing kit resource dir {rdir}"
    assert sdir.is_dir(), f"Missing stream dir {sdir}"

    fx = (rdir / "fxmanifest.lua").read_text(encoding="utf-8")
    assert "this_is_a_map 'yes'" in fx
    assert f"stream/{ytyp_name}.ytyp" in fx
    assert "DLC_ITYP_REQUEST" in fx

    manifest = json.loads((rdir / "kit_manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["archetypes"]) == expected_count

    ytd_p = sdir / f"{ytd_name}.ytd"
    ytyp_p = sdir / f"{ytyp_name}.ytyp"
    ymf_p = sdir / "_manifest.ymf"
    for p in (ytd_p, ytyp_p, ymf_p):
        assert p.is_file(), f"Missing core binary {p}"
        assert validate_rsc7_with_rage(p)["ok"], f"rage-cli failed on {p.name}"

    # Verify texture dictionary loads cleanly via pymateria
    td_res = gta.TextureDictionary.import_rsc(str(ytd_p))
    td = td_res.result
    tex_names = {str(k).lower() for k in td.textures.keys()}
    assert len(tex_names) >= 12, f"Unexpectedly few textures in {ytd_p}: {len(tex_names)}"

    # Verify YTYP archetypes match manifest 1:1 with unique lowercase names & no external physics_dictionary
    mt = gta.MapTypes.import_rsc(str(ytyp_p)).result
    ytyp_archs = {str(a.name.string).lower(): a for a in mt.archetypes}
    assert len(ytyp_archs) == expected_count

    arch_names: list[str] = []
    for entry in manifest["archetypes"]:
        name = entry["name"]
        assert name == name.lower(), f"Non-lowercase archetype name: {name}"
        assert name.startswith(prefix), f"Archetype {name} does not start with {prefix}"
        assert re.fullmatch(r"[a-z0-9_]+", name), f"Invalid chars in {name}"
        assert name in ytyp_archs, f"{name} missing from {ytyp_p.name}"

        arch_def = ytyp_archs[name]
        assert str(arch_def.texture_dictionary.string).lower() == ytd_name
        assert str(arch_def.physics_dictionary.string) == "", f"{name} should embed bounds in .ydr, not reference external .ybn"

        ydr_p = sdir / f"{name}.ydr"
        assert ydr_p.is_file(), f"Missing drawable {ydr_p}"
        assert validate_rsc7_with_rage(ydr_p)["ok"], f"rage-cli failed on {ydr_p.name}"

        # Confirm embedded local-space BVH bounds exist directly inside the compiled Drawable!
        drw = gta.Drawable.import_rsc(str(ydr_p)).result
        assert drw.bound is not None, f"{name}.ydr missing embedded collision bound!"

        if require_slope_skirt:
            assert entry["bmin"][2] <= -3.0, f"{name} missing sloped-hillside foundation skirt (z_min={entry['bmin'][2]})"

        arch_names.append(name)

    # Confirm build report logged 0 missing textures across all 3D rage screenshot renders
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    assert rep["rsc7_all_ok"] is True
    assert rep["manifest_ymf_ok"] is True
    assert rep["renders_ok_count"] == expected_count
    assert rep["renders_missing_textures"] == []
    assert Path(rep["contact_sheet_png"]).is_file()
    return arch_names


def test_nyc_props_kit_20_archetypes_rsc7_and_embedded_bounds():
    names = _check_kit_resource(
        resource_name="atlas_nyc_props",
        prefix="atnp_",
        ytd_name="atnp_nyc_props",
        ytyp_name="atnp_nyc_props",
        expected_count=20,
        report_path=REPORTS_DIR / "nyc_props_kit_report.json",
        require_slope_skirt=False,
    )
    assert "atnp_hydrant_nyc" in names
    assert "atnp_signal_mast" in names
    assert "atnp_bus_shelter" in names
    assert "atnp_tree_plane" in names


def test_si_vernacular_kit_8_archetypes_rsc7_skirts_and_embedded_bounds():
    names = _check_kit_resource(
        resource_name="atlas_si_vernacular",
        prefix="atvn_",
        ytd_name="atvn_si_vernacular",
        ytyp_name="atvn_si_vernacular",
        expected_count=8,
        report_path=REPORTS_DIR / "si_vernacular_kit_report.json",
        require_slope_skirt=True,
    )
    assert "atvn_duplex_brick_vinyl" in names
    assert "atvn_high_ranch" in names
    assert "atvn_bodega_2st" in names
    assert "atvn_apt_prewar_5st" in names


def test_kit_joaat_hashes_unique_and_fragment_registered():
    props_m = json.loads((ATLAS_RESOURCES_DIR / "atlas_nyc_props" / "kit_manifest.json").read_text(encoding="utf-8"))
    vern_m = json.loads((ATLAS_RESOURCES_DIR / "atlas_si_vernacular" / "kit_manifest.json").read_text(encoding="utf-8"))
    all_names = [a["name"] for a in props_m["archetypes"]] + [a["name"] for a in vern_m["archetypes"]]
    assert len(all_names) == 28
    assert len(set(all_names)) == 28
    hashes = [_joaat(n) for n in all_names]
    assert len(set(hashes)) == 28, "JOAAT hash collision among kit archetypes!"

    # Verify fragment integrator enables both kits cleanly with zero conflicts and pilot still disabled
    integ = integrate_fragments()
    assert integ["valid"] is True
    assert integ["conflict_count"] == 0
    enabled = {r["resource_name"] for r in integ["enabled_resources"]}
    assert "atlas_nyc_props" in enabled
    assert "atlas_si_vernacular" in enabled
    assert "atlas_pilot_stapleton" not in enabled


@pytest.mark.skipif(
    not (STREET_GPKG_PATH.is_file() and FULL_GPKG_PATH.is_file() and COMMISSIONED_GPKG_PATH.is_file()),
    reason="Shared read-only Staten Island Street Atlas & Building GeoPackages required",
)
def test_street_atlas_procedural_placer_zero_roadbed_and_hero_bin_protection(tmp_path: Path):
    # Test on Stapleton Houses corridor (292850..293350, 50450..50850) which contains real commissioned hero BINs!
    res = generate_corridor_placement(
        corridor_name="stapleton_test",
        bbox_epsg32118=(292850.0, 50450.0, 293350.0, 50850.0),
        out_dir=tmp_path / "stapleton_test",
        render_overlay_png=None,
    )
    assert res["props_ymap"]["rage_ok"] is True
    assert res["bldgs_ymap"]["rage_ok"] is True
    assert res["roadbed_intrusions_props"] == 0
    assert res["roadbed_intrusions_bldgs"] == 0
    assert res["commissioned_hero_bins_protected"] >= 4, "Must exclude commissioned Wave 1/2 hero BINs!"
    assert res["vernacular_buildings_placed"] > 20
    assert res["nyc_props_placed"] > 20
    assert res["props_ymap"]["unique_guids"] == res["props_ymap"]["entity_count"]
    assert res["bldgs_ymap"]["unique_guids"] == res["bldgs_ymap"]["entity_count"]

    # Confirm YMAP binaries round-trip via pymateria with non-zero entities & scale (1,1,1)
    for key in ("props_ymap", "bldgs_ymap"):
        md = gta5.MapData.import_rsc(res[key]["ymap"]).result
        assert len(md.entities) == res[key]["entity_count"]
        for ent in md.entities:
            assert abs(ent.scale_xy - 1.0) < 1e-5
            assert abs(ent.scale_z - 1.0) < 1e-5
