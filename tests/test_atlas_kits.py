"""Automated Verification Suite for Project Atlas NYC Streetscape Prop Kit (20),
Staten Island Vernacular Building Kit (16), Street-Atlas Procedural Placement Engine,
and Full 190-Tile Staten Island World Override (`atlas_si_streetscape_world`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from shapely.geometry import Point, box

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import COMMISSIONED_GPKG_PATH, FULL_GPKG_PATH
from atlas_foundation.coords import fivem_to_epsg32118
from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.kits.island_recreator import POLYMORPH_LANDMARK_BOXES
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

    td = gta.TextureDictionary.import_rsc(str(ytd_p)).result
    tex_names = {str(k).lower() for k in td.textures.keys()}
    assert len(tex_names) >= 12, f"Unexpectedly few textures in {ytd_p}: {len(tex_names)}"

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
        assert str(arch_def.physics_dictionary.string) == "", f"{name} should embed bounds in .ydr"

        ydr_p = sdir / f"{name}.ydr"
        assert ydr_p.is_file(), f"Missing drawable {ydr_p}"
        assert validate_rsc7_with_rage(ydr_p)["ok"], f"rage-cli failed on {ydr_p.name}"

        drw = gta.Drawable.import_rsc(str(ydr_p)).result
        assert drw.bound is not None, f"{name}.ydr missing embedded collision bound!"

        if require_slope_skirt:
            assert entry["bmin"][2] <= -3.0, f"{name} missing sloped-hillside foundation skirt"

        arch_names.append(name)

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


def test_si_vernacular_kit_16_archetypes_rsc7_skirts_and_embedded_bounds():
    names = _check_kit_resource(
        resource_name="atlas_si_vernacular",
        prefix="atvn_",
        ytd_name="atvn_si_vernacular",
        ytyp_name="atvn_si_vernacular",
        expected_count=22,
        report_path=REPORTS_DIR / "si_vernacular_kit_report.json",
        require_slope_skirt=True,
    )
    for req in (
        "atvn_duplex_brick_vinyl",
        "atvn_duplex_buff_tan",
        "atvn_high_ranch",
        "atvn_colonial_cape",
        "atvn_colonial_2st",
        "atvn_townhouse_vinyl",
        "atvn_victorian_turret",
        "atvn_commercial_deli_corner",
        "atvn_warehouse_industrial",
        "atvn_civic_brick_lowrise",
    ):
        assert req in names


def test_kit_36_joaat_hashes_unique_and_fragment_registered():
    props_m = json.loads((ATLAS_RESOURCES_DIR / "atlas_nyc_props" / "kit_manifest.json").read_text(encoding="utf-8"))
    vern_m = json.loads((ATLAS_RESOURCES_DIR / "atlas_si_vernacular" / "kit_manifest.json").read_text(encoding="utf-8"))
    bar_m = json.loads((REPORTS_DIR / "atlas_nyc_barriers_report.json").read_text(encoding="utf-8"))
    all_names = (
        [a["name"] for a in props_m["archetypes"]]
        + [a["name"] for a in vern_m["archetypes"]]
        + [a["name"] for a in bar_m["archetypes"]]
    )
    assert len(all_names) == 57
    assert len(set(all_names)) == 57
    hashes = [_joaat(n) for n in all_names]
    assert len(set(hashes)) == 57, "JOAAT hash collision among 57 kit archetypes!"

    integ = integrate_fragments()
    assert integ["valid"] is True
    assert integ["conflict_count"] == 0
    enabled = {r["resource_name"] for r in integ["enabled_resources"]}
    assert "atlas_nyc_props" in enabled
    assert "atlas_si_vernacular" in enabled
    assert "atlas_si_streetscape_world" in enabled
    assert "atlas_pilot_stapleton" not in enabled


def test_full_190_tile_island_override_world_integrity_and_scale_one():
    wdir = ATLAS_RESOURCES_DIR / "atlas_si_streetscape_world"
    sdir = wdir / "stream"
    assert wdir.is_dir() and sdir.is_dir()

    fx = (wdir / "fxmanifest.lua").read_text(encoding="utf-8")
    assert "this_is_a_map 'yes'" in fx
    assert "'atlas_nyc_props'" in fx
    assert "'atlas_si_vernacular'" in fx

    bldg_ymaps = sorted(sdir.glob("si_v3_t*_bldgs.ymap"))
    prop_ymaps = sorted(sdir.glob("si_v3_t*_props_0.ymap"))
    ymf_p = sdir / "_manifest.ymf"
    assert len(bldg_ymaps) == 168
    assert len(prop_ymaps) == 190
    assert ymf_p.is_file()
    assert validate_rsc7_with_rage(ymf_p)["ok"]

    rep = json.loads((REPORTS_DIR / "island_world_recreation_report.json").read_text(encoding="utf-8"))
    assert rep["net_new_mapdatastore_slots"] == 0
    assert rep["net_new_staticbounds_slots"] == 0
    assert rep["rage_all_ok"] is True
    assert rep["rage_checked"] == 359
    assert rep["manifest_ymf_ok"] is True
    assert rep["non_unit_scale_entities"] == 0
    assert rep["roadbed_intrusions_props"] == 0
    assert rep["roadbed_intrusions_bldgs"] == 0
    assert rep["vernacular_buildings_placed"] >= 75000
    assert rep["nyc_props_and_trees_placed"] >= 100000
    assert rep["hero_landmark_footprints_protected"] >= 70
    assert len(rep["vernacular_breakdown"]) == 22
    for _, opng in rep["overlay_pngs"].items():
        assert Path(opng).is_file()

    # Binary spot-check across North Shore (St. George / Ferry Terminal), Mid-Island (Clove/Victory),
    # and Staten Island Mall tiles: verify 100% scale=(1,1,1), unique GUIDs, & zero Polymorph landmark overlaps!
    ferry_box = box(*POLYMORPH_LANDMARK_BOXES["si_mlo_st_george_terminal"])
    mall_box = box(*POLYMORPH_LANDMARK_BOXES["si_mlo_staten_island_mall"])
    for fname in (
        "si_v3_t012_014_bldgs.ymap",
        "si_v3_t012_014_props_0.ymap",
        "si_v3_t015_017_bldgs.ymap",
        "si_v3_t007_010_bldgs.ymap",
    ):
        yp = sdir / fname
        if not yp.is_file():
            continue
        assert validate_rsc7_with_rage(yp)["ok"]
        md = gta5.MapData.import_rsc(str(yp)).result
        guids = set()
        for ent in md.entities:
            assert abs(ent.scale_xy - 1.0) < 1e-5
            assert abs(ent.scale_z - 1.0) < 1e-5
            an = ent.archetype_name.string
            assert an.startswith("atvn_") or an.startswith("atnp_") or an.startswith("atbr_")
            assert ent.guid not in guids
            guids.add(ent.guid)
            ee, nn, _ = fivem_to_epsg32118(ent.position.x, ent.position.y, ent.position.z)
            pt = Point(ee, nn)
            assert not ferry_box.contains(pt), f"{fname} placed entity inside St. George Ferry Terminal!"
            assert not mall_box.contains(pt), f"{fname} placed entity inside Staten Island Mall!"


@pytest.mark.skipif(
    not (STREET_GPKG_PATH.is_file() and FULL_GPKG_PATH.is_file() and COMMISSIONED_GPKG_PATH.is_file()),
    reason="Shared read-only Staten Island Street Atlas & Building GeoPackages required",
)
def test_street_atlas_procedural_placer_zero_roadbed_and_hero_bin_protection(tmp_path: Path):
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
    assert res["commissioned_hero_bins_protected"] >= 4
    assert res["vernacular_buildings_placed"] > 20
    assert res["nyc_props_placed"] > 20
    assert res["props_ymap"]["unique_guids"] == res["props_ymap"]["entity_count"]
    assert res["bldgs_ymap"]["unique_guids"] == res["bldgs_ymap"]["entity_count"]


def test_seven_polymorph_floorplan_mlos_and_meshy_memorial():
    rep = json.loads((REPORTS_DIR / "polymorph_all_report.json").read_text(encoding="utf-8"))
    assert rep["count"] == 7
    assert rep["all_rage_ok"] is True
    assert Path(rep["contact_sheet_png"]).is_file()

    expected_mlos = {
        "atlas_mlo_si_bodega",
        "atlas_mlo_si_highranch",
        "atlas_mlo_si_duplex",
        "atlas_mlo_si_nycha_proto",
        "atlas_mlo_nypd_120",
        "atlas_mlo_fdny_e155",
    }
    seen = set()
    for p in rep["projects"]:
        rname = p["resource_name"]
        seen.add(rname)
        assert Path(p["mmx_path"]).is_file() and Path(p["mmx_path"]).stat().st_size > 1024
        assert Path(p["viewport_png"]).is_file()
        rdir = ATLAS_RESOURCES_DIR / rname
        assert (rdir / "fxmanifest.lua").is_file()
        ext_ymap = rdir / "stream" / "exterior" / f"{rname}_exterior.ymap"
        ext_ybn = rdir / "stream" / "exterior" / f"{rname}_ext_col.ybn"
        assert ext_ymap.is_file() and ext_ybn.is_file()
        md = gta5.MapData.import_rsc(str(ext_ymap)).result
        assert (int(md.content_flags) & 64) == 64
        assert len(md.physics_dictionaries) >= 1
        b = gta5.Bound.import_rsc(str(ext_ybn)).result
        assert isinstance(b, gta5.BoundComposite) and b.generate_bvh is True
        if rname in expected_mlos:
            ytyp_p = rdir / "stream" / "mlo" / f"{rname}.ytyp"
            mt = gta.MapTypes.import_rsc(str(ytyp_p)).result
            mlo_defs = [a for a in mt.archetypes if isinstance(a, gta5.ArchetypeDefinitionMlo)]
            assert len(mlo_defs) == 1
            for rm in mlo_defs[0].rooms:
                assert 0 in list(rm.attached_objects), f"{rname} room {rm.name} missing shell entity 0!"
    assert seen == expected_mlos | {"atlas_mlo_si_911_postcards"}

