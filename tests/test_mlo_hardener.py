"""Regression tests for `atlas_foundation.mlo_hardener` & hardened `mlo_framework.py` invariants.

Ensures the exact root causes of crash `GTA5_b3889.exe+942E83` (`low-lion-princess`,
NULL dereference in `CInteriorInst::CalcDistanceToNearestExitPortal` at `[CInteriorInst+0xD8]`):
  1. Never packing >1 `ArchetypeEntityMloInstance` in a single `*_milo_.ymap`.
  2. Always matching `mlo.name == mlo.physics_dictionary == <mlo_name>.ybn == _manifest.ymf <Interiors>`.
  3. Always bit-packing room IDs (`1..N`) into MLO `.ybn` collision primitives.
  4. Clearing dangling or world-space `physics_dictionary` references on non-MLO archetypes.
  5. Enforcing Polymorph/vanilla `ArchetypeEntityMloInstance` flags (`1572865`) and `lod_level = HD`.
"""

from __future__ import annotations

from pathlib import Path

import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta8
from shapely.geometry import Polygon

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT
from atlas_foundation.mlo_framework import build_modular_apartment_mlo_plan, write_native_mlo_ytyp_and_ymap
from atlas_foundation.mlo_hardener import audit_mlo_resource, harden_mlo_resource


def _make_simple_ybn(path: Path, box_min: tuple[float, float, float], box_max: tuple[float, float, float]) -> None:
    """Create a minimal valid RSC7 BoundComposite with a single BoundGeometry quad."""
    x0, y0, z0 = box_min
    x1, y1, z1 = box_max
    bg = gta5.BoundGeometry()
    bg.generate_bvh = True
    verts = []
    for vx, vy, vz in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)):
        bv = gta5.BoundVertex()
        bv.position = pymateria.Vector3f(vx, vy, vz)
        verts.append(bv)
    bg.vertices = verts
    def _vidx(i: int) -> gta5.BoundPrimitivePolygonVertexIndex:
        vi = gta5.BoundPrimitivePolygonVertexIndex()
        vi.index = i
        return vi
    p1 = gta5.BoundPrimitivePolygon()
    p1.indices = [_vidx(0), _vidx(1), _vidx(2)]
    p1.material_id = 1  # room_id = 0 initially!
    p2 = gta5.BoundPrimitivePolygon()
    p2.indices = [_vidx(0), _vidx(2), _vidx(3)]
    p2.material_id = 1
    bg.primitives.append(p1)
    bg.primitives.append(p2)

    el = gta5.BoundCompositeElement()
    el.bound = bg
    bc = gta5.BoundComposite()
    bc.generate_bvh = True
    bc.bounds.append(el)
    gta5.Bound.export_rsc(bc, str(path))


def test_mlo_framework_emits_zero_issue_mlo(tmp_path: Path) -> None:
    """Newly generated MLOs from `write_native_mlo_ytyp_and_ymap` must match all RAGE invariants."""
    res_dir = tmp_path / "test_mlo_res"
    stream_dir = res_dir / "stream"
    stream_dir.mkdir(parents=True)

    poly = Polygon([(-12.0, -7.0), (12.0, -7.0), (12.0, 7.0), (-12.0, 7.0)])
    plan = build_modular_apartment_mlo_plan(poly, 24.0, 14.0, 12.0, 4)

    # Create matching local MLO .ybn named `<stem>_mlo.ybn` & world-space `<stem>_ext_col.ybn`
    _make_simple_ybn(stream_dir / "test_b01_mlo.ybn", (-10.0, -5.0, 0.0), (10.0, 5.0, 3.0))
    _make_simple_ybn(stream_dir / "test_b01_ext_col.ybn", (5680.0, 7810.0, 20.0), (5710.0, 7835.0, 35.0))

    write_native_mlo_ytyp_and_ymap(
        out_stream_dir=stream_dir,
        mlo_name="test_b01",
        shell_drawable_name="test_b01_int_shell",
        ext_drawable_name="test_b01_ext_hd",
        ext_lod1_name="test_b01_ext_lod1",
        ext_lod2_name="test_b01_ext_lod2",
        ytd_name="test_shared",
        ext_col_name="test_b01_ext_col",
        world_pos=(5696.85, 7822.32, 23.60),
        heading_deg_ccw=48.0,
        ext_bbox_min=(-12.0, -7.0, 0.0),
        ext_bbox_max=(12.0, 7.0, 12.0),
        mlo_plan=plan,
        interior_props=[],
    )

    # Verify MLO archetype physics_dictionary == mlo.name and shell physics_dictionary is cleared
    mt = gta8.MapTypes.import_rsc(str(stream_dir / "test_b01.ytyp")).result
    mlo = next(a for a in mt.archetypes if isinstance(a, gta5.ArchetypeDefinitionMlo))
    shell = next(a for a in mt.archetypes if "int_shell" in str(a.name))
    assert str(mlo.physics_dictionary) == str(mlo.name)
    assert int(mlo.flags) == 0
    assert int(shell.physics_dictionary.hash) == 0

    md = gta5.MapData.import_rsc(str(stream_dir / "test_b01_milo_.ymap")).result
    assert len(md.entities) == 1
    assert md.entities[0].lod_level == gta5.ArchetypeLodType.HD
    assert int(md.entities[0].flags) == 1572865


def test_hardener_splits_multi_mlo_ymap_and_fixes_bounds(tmp_path: Path) -> None:
    """Hardener must split a 2-MLO `_milo_.ymap`, rename `*_mlo_col.ybn` -> `*_mlo.ybn`,
    tag room_ids, clear dangling shell phys_dict, rebuild `_manifest.ymf`, and pass audit with 0 issues.
    """
    src_res = tmp_path / "broken_multi_mlo"
    dst_res = tmp_path / "fixed_multi_mlo"
    stream_dir = src_res / "stream"
    stream_dir.mkdir(parents=True)

    poly = Polygon([(-12.0, -7.0), (12.0, -7.0), (12.0, 7.0), (-12.0, 7.0)])
    plan = build_modular_apartment_mlo_plan(poly, 24.0, 14.0, 12.0, 4)

    # Build 2 broken MLO archetypes into one YTYP with old `_mlo_col` & dangling shell phys_dict
    mt = gta8.MapTypes()
    mt.name = gta5.CombinedHashString("broken_pack")
    archs = []
    insts = []
    for idx, (stem, pos) in enumerate([("bk_b01", (5600.0, 7800.0, 20.0)), ("bk_b02", (5700.0, 8100.0, 24.0))]):
        _make_simple_ybn(stream_dir / f"{stem}_mlo_col.ybn", (-10.0, -5.0, 0.0), (10.0, 5.0, 3.0))

        sh = gta5.ArchetypeDefinition()
        sh.name = gta5.CombinedHashString(f"{stem}_int_shell")
        sh.asset_name = gta5.CombinedHashString(f"{stem}_int_shell")
        sh.physics_dictionary = gta5.CombinedHashString(f"{stem}_int_shell")  # dangling!
        sh.asset_type = gta5.ArchetypeAssetType.DRAWABLE
        sh.lod_distance = 450.0
        sh.bounding_box = pymateria.AABB3f(pymateria.Vector3f(-10, -5, 0), pymateria.Vector3f(10, 5, 3))
        sh.bounding_sphere = pymateria.Sphere(pymateria.Vector3f(0, 0, 1.5), 12.0)

        mlo = gta5.ArchetypeDefinitionMlo()
        mlo.name = gta5.CombinedHashString(f"{stem}_mlo")
        mlo.asset_name = gta5.CombinedHashString(f"{stem}_mlo")
        mlo.physics_dictionary = gta5.CombinedHashString(f"{stem}_mlo_col")  # mismatched!
        mlo.asset_type = gta5.ArchetypeAssetType.ASSETLESS
        mlo.flags = 32
        mlo.lod_distance = 450.0
        mlo.bounding_box = pymateria.AABB3f(pymateria.Vector3f(-10, -5, 0), pymateria.Vector3f(10, 5, 3))
        mlo.bounding_sphere = pymateria.Sphere(pymateria.Vector3f(0, 0, 1.5), 12.0)

        e0 = gta5.ArchetypeEntity()
        e0.archetype_name = gta5.CombinedHashString(f"{stem}_int_shell")
        e0.flags = 1572864
        e0.guid = 0
        e0.lod_distance = 450.0
        e0.lod_level = gta5.ArchetypeLodType.ORPHANHD
        mlo.entities = [e0]

        rm0 = gta5.MloRoomDefinition()
        rm0.name = "limbo"
        rm0.bounding_box = pymateria.AABB3f(pymateria.Vector3f(-10, -5, 0), pymateria.Vector3f(10, 5, 3))
        rm0.portal_count = 1
        rm0.attached_objects = [0]
        rm1 = gta5.MloRoomDefinition()
        rm1.name = "rm_lobby"
        rm1.bounding_box = pymateria.AABB3f(pymateria.Vector3f(-10, -5, 0), pymateria.Vector3f(10, 5, 3))
        rm1.portal_count = 1
        rm1.attached_objects = [0]
        mlo.rooms = [rm0, rm1]

        pt = gta5.MloPortalDefinition()
        pt.room_from, pt.room_to = 0, 1
        pt.corners = [
            pymateria.Vector3f(-1.0, -5.0, 0.0),
            pymateria.Vector3f(1.0, -5.0, 0.0),
            pymateria.Vector3f(1.0, -5.0, 2.3),
            pymateria.Vector3f(-1.0, -5.0, 2.3),
        ]
        mlo.portals = [pt]

        archs.extend([sh, mlo])

        inst = gta5.ArchetypeEntityMloInstance()
        inst.archetype_name = gta5.CombinedHashString(f"{stem}_mlo")
        inst.position = pymateria.Vector3f(*pos)
        inst.rotation = pymateria.Quaternion(0.0, 0.0, 0.0, 1.0)
        inst.flags = 1572864
        inst.lod_level = gta5.ArchetypeLodType.ORPHANHD
        inst.lod_distance = 450.0
        inst.num_exit_portals = 1
        insts.append(inst)

    mt.archetypes = archs
    gta8.MapTypes.export_rsc(mt, str(stream_dir / "broken_pack.ytyp"))

    # Deliberately pack BOTH MLOs into ONE multi-MLO ymap!
    md = gta5.MapData()
    md.name = gta5.CombinedHashString("broken_pack_milo_")
    md.content_flags = 9
    md.entities = insts
    md.entities_extents_min = pymateria.Vector3f(5580, 7780, 15)
    md.entities_extents_max = pymateria.Vector3f(5720, 8120, 35)
    md.streaming_extents_min = pymateria.Vector3f(5300, 7500, -80)
    md.streaming_extents_max = pymateria.Vector3f(6000, 8400, 180)
    gta5.MapData.export_rsc(md, str(stream_dir / "broken_pack_milo_.ymap"))

    # Pre-audit MUST detect the broken defects
    pre = audit_mlo_resource(src_res)
    assert not pre["ok"]
    assert any("MUST be exactly 1" in x for x in pre["issues"])

    # Harden into dst_res
    rep = harden_mlo_resource(src_res, dst_res, gta5_exe=None, validate_all_binaries=True)
    assert rep["milo_ymaps_before"] == 1
    assert rep["milo_ymaps_after"] == 2
    assert rep["mlo_ybns_renamed"] == 2
    assert rep["mlo_prims_room_tagged"] == 4
    assert rep["dangling_phys_cleared"] == 2
    assert rep["manifest_ok"] is True
    assert rep["rage_failures"] == []

    # Post-audit MUST pass with 0 issues
    post = audit_mlo_resource(dst_res)
    assert post["ok"], f"Unexpected post-hardening audit issues: {post['issues']}"
    assert (dst_res / "stream" / "bk_b01_mlo.ybn").exists()
    assert not (dst_res / "stream" / "bk_b01_mlo_col.ybn").exists()
    assert not (dst_res / "stream" / "broken_pack_milo_.ymap").exists()
    assert (dst_res / "stream" / "bk_b01_milo_.ymap").exists()
    assert (dst_res / "stream" / "bk_b02_milo_.ymap").exists()


def test_all_polymorph_foundation_mlos_pass_audit() -> None:
    """Every Polymorph MLO in `resources/[atlas]/atlas_mlo_*` must pass the RAGE MLO audit."""
    mlo_dirs = sorted(p for p in ATLAS_RESOURCES_DIR.glob("atlas_mlo_*") if p.is_dir())
    assert len(mlo_dirs) >= 6
    for d in mlo_dirs:
        aud = audit_mlo_resource(d)
        assert aud["ok"], f"{d.name} failed MLO audit: {aud['issues']}"
