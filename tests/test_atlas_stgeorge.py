"""Offline verification tests for Project Atlas St. George Civic District (`atlas-stgeorge`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import szio.gta5 as sg5
from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion
import pymateria.gta5 as gta5

from atlas_foundation.integrate import integrate_fragments
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage

ROOT = Path(__file__).resolve().parents[1]
RESOURCE_DIR = ROOT / "resources" / "[atlas]" / "atlas_stgeorge"
STREAM_DIR = RESOURCE_DIR / "stream"
FRAGMENT_DIR = ROOT / "fragments" / "atlas-stgeorge"
REPORTS_DIR = ROOT / "reports" / "atlas-stgeorge"

EXPECTED_STEMS = [
    "atsg_18_richmond",
    "atsg_100_richmond",
    "atsg_26_central",
    "atsg_54_central_garage",
    "atsg_130_stuyvesant",
    "atsg_10_borough_hall",
]


def test_unified_resource_files_and_fxmanifest() -> None:
    assert (RESOURCE_DIR / "fxmanifest.lua").exists()
    fx = (RESOURCE_DIR / "fxmanifest.lua").read_text(encoding="utf-8")
    assert (STREAM_DIR / "_manifest.ymf").exists()
    assert (STREAM_DIR / "atsg_shared_arch.ytd").exists()
    for stem in EXPECTED_STEMS:
        assert (STREAM_DIR / f"{stem}.ytyp").exists()
        assert f"stream/{stem}.ytyp" in fx
        assert (STREAM_DIR / f"{stem}_ext.ymap").exists()
        assert (STREAM_DIR / f"{stem}_milo_.ymap").exists()
        for suffix in ("_ext_hd.ydr", "_ext_lod1.ydr", "_ext_lod2.ydr", "_int_shell.ydr", "_ext_col.ybn", "_mlo_col.ybn"):
            assert (STREAM_DIR / f"{stem}{suffix}").exists()


def test_unified_textures_and_rage_rsc7_valid() -> None:
    p_nat = sg5.get_providers()[AssetTarget(AssetFormat.NATIVE, AssetVersion.GEN8)]
    ytd = p_nat.load_file(STREAM_DIR / "atsg_shared_arch.ytd")
    tex_keys = {k.lower() for k in ytd.textures.keys()}
    assert len(tex_keys) >= 30

    ydrs = sorted(STREAM_DIR.glob("*.ydr"))
    assert len(ydrs) == 24
    for yf in ydrs:
        d = p_nat.load_file(yf)
        for sh in d.shader_group.shaders:
            for sp in sh.parameters:
                pname = sp.name if hasattr(sp, "name") else sp[0]
                pval = sp.value if hasattr(sp, "value") else sp[1]
                if "sampler" in pname.lower() and isinstance(pval, str) and pval:
                    assert pval.lower() in tex_keys, f"{yf.name}: missing sampler {pval}"
        assert validate_rsc7_with_rage(yf)["ok"]


def test_mlo_hardening_and_ybn_integrity() -> None:
    import pymateria.gta5 as _pm
    import pymateria.gta5.gen8 as gta

    for stem in EXPECTED_STEMS:
        mt = gta.MapTypes.import_rsc(str(STREAM_DIR / f"{stem}.ytyp")).result
        mlos = [a for a in mt.archetypes if isinstance(a, gta5.ArchetypeDefinitionMlo)]
        assert len(mlos) == 1
        mlo = mlos[0]
        assert str(mlo.physics_dictionary.string_or_placeholder).lower() == f"{stem}_mlo_col"
        for rm in mlo.rooms:
            assert 0 in list(rm.attached_objects), f"{stem} room {rm.name} missing hardened entity 0"

        for bsuffix in ("_ext_col.ybn", "_mlo_col.ybn"):
            bnd = _pm.Bound.import_rsc(str(STREAM_DIR / f"{stem}{bsuffix}")).result
            assert bnd.generate_bvh


def test_fragment_integration_and_ferry_boundary() -> None:
    frag = json.loads((FRAGMENT_DIR / "fragment.json").read_text(encoding="utf-8"))
    assert frag["worktree_id"] == "atlas-stgeorge"
    assert frag["asset_prefix"] == "atsg_"
    assert len(frag["replaced_bins"]) == 6

    v32 = json.loads((FRAGMENT_DIR / "replaced_v32_placeholders.json").read_text(encoding="utf-8"))
    assert len(v32["replaced_v32_entities"]) == 6
    assert v32["ferry_terminal_boundary"]["ferry_untouched"] is True
    assert v32["ferry_terminal_boundary"]["min_distance_m"] > 100.0

    integ = integrate_fragments()
    assert integ["conflict_count"] == 0
    assert integ["valid"] is True


def test_reports_deliverables_present() -> None:
    assert (REPORTS_DIR / "TASK_LEDGER.md").exists()
    assert (REPORTS_DIR / "REFERENCE_AND_MEASUREMENT_AUDIT.md").exists()
    assert (REPORTS_DIR / "ferry_approach_day_night_comparison.png").exists()
    for stem_suffix, bbin in (
        ("18_richmond_courthouse", "5000064"),
        ("100_richmond_family_court", "5000090"),
        ("26_central_courthouse", "5151735"),
        ("54_central_municipal_garage", "5151736"),
        ("130_stuyvesant_judicial", "5000085"),
        ("10_richmond_borough_hall", "5000063"),
    ):
        assert (REPORTS_DIR / f"asset_record_{bbin}_{stem_suffix}.md").exists()
        assert (REPORTS_DIR / f"facade_comp_{bbin}_{stem_suffix}.png").exists()
