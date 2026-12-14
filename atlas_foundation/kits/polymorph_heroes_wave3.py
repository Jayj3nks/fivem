"""Project Atlas — Wave 3 Meshy 3D + Polymorph v2.2.2 Real-Floorplan Hero MLO Compiler.

Builds 9 brand-new unique Staten Island commercial, utility, industrial & civic hero MLOs
combining our downloaded 2K PBR Meshy 3D exterior shells (cleanly normalized to real measured
NYC BIN footprints and doorway-punched via `prune_obj_faces_in_boxes`) with multi-room
Polymorph v2.2.2 playable real-floorplan interiors — including multi-store split strip complexes!

Every exported MLO runs BOTH:
  1. `patch_exterior_collision_ymap` + `harden_mlo_ytyp_and_milo`
  2. `atlas_foundation.mlo_hardener.audit_mlo_resource` (and `harden_mlo_resource` if needed) -> 0 issues!
  3. Rust `rage-cli` RSC7 validation on 100% of binaries -> 100% PASS!

Resources generated (9 × 2 YMAPs = +18 MapDataStore slots):
  1. atlas_mlo_mcdonalds_hylan     — BIN 5052167 (Hylan Blvd & Midland Ave)
  2. atlas_mlo_strip_victory       — BIN 5016997 (1460 Victory Blvd — 4 connected split stores!)
  3. atlas_mlo_strip_forest        — BIN 5095250 (Forest Ave — 3 connected split stores!)
  4. atlas_mlo_coned_arthur_kill   — BIN 5156898 (Con Edison Arthur Kill Power Station)
  5. atlas_mlo_dep_wastewater      — BIN 5109966 + 5156444 (NYC DEP Port Richmond WRRF + Digesters)
  6. atlas_mlo_auto_dealership     — BIN 5155776 (Hylan Blvd Auto Row Car Dealership & 4-Bay Garage)
  7. atlas_mlo_construction_site   — BIN 5106813 (Stapleton Bay St Waterfront Construction Site)
  8. atlas_mlo_warehouse_westshore — BIN 5151612 (West Shore / Gulf Ave Distribution Warehouse)
  9. atlas_mlo_st_george_theatre   — BIN 5135204 (35 Hyatt St Historic 1929 St. George Theatre + Café)
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import trimesh

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import RAGE_EXE, validate_rsc7_with_rage
from atlas_foundation.kits.mesh_kit_core import make_contact_sheet
from atlas_foundation.kits.polymorph_floorplan_builder import (
    PROJ_DIR,
    SHOT_DIR,
    WORK_DIR,
    _common_poly_helpers_code,
    _ensure_polymorph_client,
    _load_prop_catalog,
    _p,
)
from atlas_foundation.mlo_hardener import audit_mlo_resource, harden_mlo_resource

MESHY_HEROES_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_heroes")


def _prepare_meshy_shell_obj(
    hero_slug: str,
    target_w: float,
    target_d: float,
    target_h: float,
    cut_boxes_gta: list[tuple[float, float, float, float, float, float]],
    swap_xz: bool = False,
) -> tuple[Path, Path, Path, tuple[float, float, float], dict[str, Any]]:
    """Normalize a downloaded Meshy GLB to exact real NYC BIN metric dims (W x D x H),
    prune ALL exterior faces inside interior room & doorway boxes so players walk straight in
    with ZERO wall clipping or RoomID=0 intrusion, and prepare 1024px diffuse + normal PNGs."""
    from landmark_mesh_utils import obj_gta_import_offset, prune_obj_faces_in_boxes

    glb_p = MESHY_HEROES_DIR / hero_slug / f"{hero_slug}.glb"
    tdir = MESHY_HEROES_DIR / hero_slug / f"{hero_slug}_textures"
    if not glb_p.is_file():
        raise FileNotFoundError(f"Missing Meshy hero GLB: {glb_p}")

    sc = trimesh.load(str(glb_p), force="scene")
    geoms = list(sc.geometry.values())
    geom = trimesh.util.concatenate(geoms) if len(geoms) > 1 else geoms[0]

    verts = np.asarray(geom.vertices, dtype=np.float64).copy()
    # glTF Y-up: X = width, Z = depth (maps to GTA -Y), Y = height (maps to GTA +Z)
    ext_x = float(verts[:, 0].max() - verts[:, 0].min())
    ext_z = float(verts[:, 2].max() - verts[:, 2].min())
    # Automatically align longest horizontal axis of the GLB with target_w (>= target_d) unless swapped
    should_rot = (ext_z > ext_x and target_w > target_d) or swap_xz
    if should_rot:
        # 90 deg around Y-up axis: (x, y, z) -> (z, y, -x)
        verts = np.column_stack([verts[:, 2], verts[:, 1], -verts[:, 0]])

    cx = 0.5 * (verts[:, 0].min() + verts[:, 0].max())
    cz = 0.5 * (verts[:, 2].min() + verts[:, 2].max())
    ymin = verts[:, 1].min()
    sx = (target_w * 1.03) / max(1e-4, float(verts[:, 0].max() - verts[:, 0].min()))
    sy = (target_h * 1.02) / max(1e-4, float(verts[:, 1].max() - verts[:, 1].min()))
    sz = (target_d * 1.03) / max(1e-4, float(verts[:, 2].max() - verts[:, 2].min()))

    verts_s = np.column_stack([
        (verts[:, 0] - cx) * sx,
        (verts[:, 1] - ymin) * sy,
        (verts[:, 2] - cz) * sz,
    ])
    obj_out = WORK_DIR / f"{hero_slug}_shell.obj"
    out_m = trimesh.Trimesh(vertices=verts_s, faces=geom.faces, visual=geom.visual, process=False)
    out_m.export(str(obj_out))

    prune_stats = prune_obj_faces_in_boxes(obj_out, cut_boxes_gta) if cut_boxes_gta else {"faces_removed": 0, "faces_out": len(geom.faces)}
    imp_off = obj_gta_import_offset(obj_out)

    tex_diff = WORK_DIR / f"{hero_slug}_diff.png"
    tex_nrm = WORK_DIR / f"{hero_slug}_nrm.png"
    Image.open(tdir / "base_color.png").convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(tex_diff)
    if (tdir / "normal.png").is_file():
        # Convert OpenGL normal -> DirectX normal for crisp GTA V sunlight shading
        arr = np.asarray(Image.open(tdir / "normal.png").convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS), dtype=np.uint8).copy()
        arr[:, :, 1] = 255 - arr[:, :, 1]
        Image.fromarray(arr, "RGB").save(tex_nrm)
    else:
        tex_nrm = Path("")
    return obj_out, tex_diff, tex_nrm, imp_off, prune_stats


def _export_harden_and_audit(
    client,
    res_name: str,
    title: str,
    nyc_bin: str,
    origin_fivem: tuple[float, float, float],
    heading_deg: float,
    footprint_wh: tuple[float, float],
    build_code: str,
) -> dict[str, Any]:
    from landmark_mesh_utils import (
        capture_polymorph_screenshot,
        harden_mlo_ytyp_and_milo,
        patch_exterior_collision_ymap,
    )

    t0 = time.time()
    print(f"\n[Wave3 MLO] Building {res_name} ({title})...", flush=True)
    client.new()
    full_code = _common_poly_helpers_code() + "\n" + build_code
    r = client.run(full_code)
    if r.get("Output"):
        print("  " + r["Output"].strip().replace("\n", "\n  "), flush=True)
    if r.get("Error"):
        raise RuntimeError(f"Polymorph script error for {res_name}:\n{r['Error']}")

    mmx_path = PROJ_DIR / f"{res_name}.mmx"
    client.save(str(mmx_path))

    shot_path = SHOT_DIR / f"{res_name}_viewport.png"
    shot_ok = capture_polymorph_screenshot(client, shot_path, wait_sec=6.0)
    print(f"  Saved {mmx_path.name} + viewport shot={shot_ok}", flush=True)

    client.check()
    client.fix_all()

    res_dir = ATLAS_RESOURCES_DIR / res_name
    if res_dir.exists():
        shutil.rmtree(res_dir)
    exp = client.export(str(ATLAS_RESOURCES_DIR))
    if exp.get("errors"):
        raise RuntimeError(f"Polymorph export errors for {res_name}: {exp['errors']}")

    xml_dbg = ATLAS_RESOURCES_DIR / f"{res_name}_xml"
    if xml_dbg.exists():
        shutil.rmtree(xml_dbg)

    col_patch = patch_exterior_collision_ymap(res_dir, res_name, RAGE_EXE)
    mlo_patch = harden_mlo_ytyp_and_milo(res_dir, res_name, RAGE_EXE)

    # Run our crash-prevention MLO auditor (guards against GTA5_b3889+942E83!)
    audit = audit_mlo_resource(res_dir)
    if not audit["ok"]:
        print(f"  [Hardener] Auto-hardening {res_name} ({audit['issues']})...", flush=True)
        harden_mlo_resource(res_dir)
        audit = audit_mlo_resource(res_dir)
    if not audit["ok"]:
        raise RuntimeError(f"MLO audit STILL failed for {res_name}: {audit['issues']}")

    # Validate 100% of binaries via Rust rage-cli!
    rage_checked = 0
    rage_failures = []
    ymap_count = 0
    for fp in sorted(res_dir.rglob("*")):
        if fp.is_file() and fp.suffix.lower() in (".ydr", ".ytd", ".ytyp", ".ybn", ".ymap", ".ymf"):
            if fp.suffix.lower() == ".ymap":
                ymap_count += 1
            vr = validate_rsc7_with_rage(fp)
            rage_checked += 1
            if not vr["ok"]:
                rage_failures.append(vr)

    total_kb = round(sum(f.stat().st_size for f in (res_dir / "stream").rglob("*") if f.is_file()) / 1024.0, 2)
    info = {
        "resource_name": res_name,
        "title": title,
        "nyc_bin": nyc_bin,
        "origin_fivem": [round(v, 3) for v in origin_fivem],
        "heading_deg": round(heading_deg, 2),
        "footprint_wh_m": list(footprint_wh),
        "is_mlo": True,
        "mmx_path": str(mmx_path),
        "viewport_png": str(shot_path) if shot_ok else "",
        "stream_total_kb": total_kb,
        "ymap_count": ymap_count,
        "rage_checked": rage_checked,
        "rage_all_ok": len(rage_failures) == 0,
        "rage_failures": rage_failures,
        "mlo_audit_ok": audit["ok"],
        "mlo_audit_issues": audit["issues"],
        "col_patch": col_patch,
        "mlo_patch": mlo_patch,
        "elapsed_s": round(time.time() - t0, 1),
    }
    print(f"  DONE {res_name}: {total_kb} KB | {rage_checked} rage_ok={info['rage_all_ok']} | audit_ok={audit['ok']} | {info['elapsed_s']}s", flush=True)
    return info


def _meshy_import_snippet(obj_p: Path, diff_p: Path, nrm_p: Path, imp_off: tuple[float, float, float], obj_name: str, mat_name: str, lod_dist: float = 480.0, z_shift: float = 0.0) -> str:
    nrm_line = f'm_mesh.BumpTexture = r"{nrm_p}"' if str(nrm_p) else ""
    return f"""
imp_mesh = poly.import_file(r"{obj_p}")
m_mesh = poly.new_material("{mat_name}", r"{diff_p}", "normal_spec")
{nrm_line}
for i_m, mo in enumerate(imp_mesh):
    mo.Name = "{obj_name}" if i_m == 0 else f"{obj_name}_{{i_m}}"
    mo.Position = Vector3({imp_off[0]}, {imp_off[1]}, {imp_off[2] + z_shift})
    mo.Gta.Role = GtaRole.Exterior
    mo.Gta.LodDist = {lod_dist}
    mo.Gta.AutoLod = True
    poly.set_material(mo, m_mesh)
"""


# =============================================================================
# 1. MCDONALD'S HYLAN BLVD & MIDLAND AVE (BIN 5052167)
# =============================================================================
def build_mcdonalds_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 4164.39, 288.12, 3.39, -33.3
    W, D, H = 22.3, 11.8, 5.2
    # Prune ONLY exact doorway cutouts (shell sits +3% outside interior rooms so facades stay 100% intact!)
    cuts = [
        (-4.3, -1.7, -7.2, -4.6, 0.0, 2.8),         # Front customer double entrance (-Y)
        ( 4.8,  7.2, -7.2, -4.6, 0.0, 2.8),         # Front side entry (-Y)
        ( 5.8,  7.9,  4.6,  7.2, 0.0, 2.6),         # Rear delivery door (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_mcdonalds_si", W, D, H, cuts)
    props = [
        # Dining hall tables & chairs
        _p(cat, "prop_table_03", -7.5, -2.8, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -8.4, -2.8, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -6.6, -2.8, 0.0, 270.0),
        _p(cat, "prop_table_03", -7.5,  0.4, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -8.4,  0.4, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -6.6,  0.4, 0.0, 270.0),
        _p(cat, "prop_table_03", -3.2, -2.2, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -4.1, -2.2, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -2.3, -2.2, 0.0, 270.0),
        _p(cat, "prop_table_03", -3.2,  1.2, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -4.1,  1.2, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -2.3,  1.2, 0.0, 270.0),
        _p(cat, "prop_vend_soda_01", -9.6, 3.2, 0.0, 90.0), _p(cat, "prop_plant_int_01a", -9.5, -4.4, 0.0, 0.0),
        # Order counter & pickup zone
        _p(cat, "prop_ff_counter_01", 1.2, -1.5, 0.0, 270.0), _p(cat, "prop_ff_counter_02", 1.2, 1.0, 0.0, 270.0),
        _p(cat, "prop_till_01", 1.1, -1.5, 0.95, 270.0), _p(cat, "prop_till_01", 1.1, 0.8, 0.95, 270.0),
        _p(cat, "prop_tv_flat_01", 2.2, -1.5, 2.5, 270.0), _p(cat, "prop_tv_flat_01", 2.2, 1.0, 2.5, 270.0),
        _p(cat, "prop_coffee_mac_01", 2.5, -2.5, 0.9, 270.0), _p(cat, "prop_slush_dispenser", 2.5, 2.4, 0.9, 270.0),
        # Kitchen & Drive-thru station
        _p(cat, "v_ret_fh_kitchtable", 5.8, -1.8, 0.0, 0.0), _p(cat, "v_ret_fh_kitchtable", 5.8, 1.8, 0.0, 0.0),
        _p(cat, "prop_ff_sink_02", 9.2, 2.8, 0.0, 270.0), _p(cat, "prop_bar_fridge_01", 9.4, -2.0, 0.0, 270.0),
        _p(cat, "v_ret_ml_shelfrk", 8.8, 4.2, 0.0, 180.0),
        # Restrooms
        _p(cat, "prop_toilet_01", -9.2, 4.4, 0.0, 90.0), _p(cat, "prop_sink_04", -6.2, 4.5, 0.0, 180.0), _p(cat, "prop_handdry_01", -5.2, 4.6, 1.2, 180.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_mcdonalds_hylan"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "mc_dining",   -10.3, -5.2,  0.4,  2.8, 3.6, 0.0)
add_room(plan, "mc_counter",    0.65,-5.2,  4.0,  5.2, 3.6, 0.0)
add_room(plan, "mc_kitchen",    4.25,-5.2, 10.3,  5.2, 3.6, 0.0)
add_room(plan, "mc_restrooms",-10.3,  3.05, 0.4,  5.2, 3.6, 0.0)

add_open(plan, -3.0, -5.2, 2.4, 2.6, 0.0, 0.0)   # Main Front Double Door
add_open(plan,  6.0, -5.2, 2.2, 2.6, 0.0, 0.0)   # East Patio Entry
add_open(plan,  6.8,  5.2, 1.8, 2.4, 0.0, 0.0)   # Rear Service Door
add_open(plan,  0.525,-1.0, 4.8, 3.0, 0.0, 0.0)  # Wide Dining <-> Counter
add_open(plan,  4.125, 2.5, 2.2, 2.6, 0.0, 0.0)  # Counter <-> Kitchen
add_open(plan, -4.5,  2.925, 1.8, 2.4, 0.0, 0.0) # Dining <-> Restrooms
poly.invoke("BuildPlan")

m_wall = make_mat("mc_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("mc_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("mc_skirt", {W+0.6}, {D+0.6}, 3.6, (0.0, 0.0, -3.6), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "mc_meshy_ext", "mc_meshy_mat")}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("mc_l1", (-5.5, -1.2, 3.2), 2.8, 16.0)
add_int_light("mc_l2", ( 2.2,  0.0, 3.2), 2.8, 16.0)
add_int_light("mc_l3", ( 7.2,  0.0, 3.2), 2.6, 16.0)
add_int_light("mc_l4", (-5.5,  4.1, 3.1), 2.0, 12.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_mcdonalds_hylan", "McDonald's Hylan Blvd & Midland Ave (Meshy + MLO)", "5052167", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 2. 1460 VICTORY BLVD 4-STORE CONNECTING STRIP COMPLEX (BIN 5016997)
#    SPLIT INTO 4 REAL PLAYABLE CONNECTED STORES: PIZZERIA + DELI + BARBERSHOP + LAUNDROMAT!
# =============================================================================
def build_strip_victory_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 3534.65, 4454.53, 69.46, 13.0
    W, D, H = 57.8, 14.9, 5.8
    cuts = [
        (-22.3, -19.7, -8.8, -6.1, 0.0, 2.8),       # Bay 1 Pizzeria Street Door
        ( -8.3,  -5.7, -8.8, -6.1, 0.0, 2.8),       # Bay 2 Corner Deli Street Door
        (  5.7,   8.3, -8.8, -6.1, 0.0, 2.8),       # Bay 3 Barbershop Street Door
        ( 19.7,  22.3, -8.8, -6.1, 0.0, 2.8),       # Bay 4 Laundromat Street Door
        ( -1.2,   1.2,  6.1,  8.8, 0.0, 2.6),       # Rear Alley Service Door
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_strip_victory_4bay", W, D, H, cuts)
    props = [
        # BAY 1: Staten Island Pizzeria (-28.0 .. -14.2)
        _p(cat, "prop_ff_counter_01", -25.2, -1.0, 0.0, 90.0), _p(cat, "prop_ff_counter_02", -25.2, 1.8, 0.0, 90.0),
        _p(cat, "v_ret_fh_kitchtable", -26.8, 1.5, 0.0, 90.0), _p(cat, "prop_bar_fridge_01", -27.2, -3.5, 0.0, 90.0),
        _p(cat, "prop_table_03", -18.5, -3.2, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -19.4, -3.2, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -17.6, -3.2, 0.0, 270.0),
        _p(cat, "prop_table_03", -18.5,  0.5, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -19.4,  0.5, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -17.6,  0.5, 0.0, 270.0),
        _p(cat, "prop_tv_flat_01", -27.4, 0.0, 2.4, 90.0),
        # BAY 2: Corner Deli / Bodega (-13.95 .. -0.15)
        _p(cat, "prop_ff_counter_01", -11.8, 0.5, 0.0, 90.0), _p(cat, "prop_till_01", -11.7, 0.5, 0.95, 90.0),
        _p(cat, "v_ret_247shelves01", -7.2, -2.5, 0.0, 0.0), _p(cat, "v_ret_247shelves02", -7.2, 0.8, 0.0, 0.0),
        _p(cat, "v_ret_247shelves03", -2.2, -2.0, 0.0, 270.0), _p(cat, "v_ret_247shelves04", -2.2, 1.5, 0.0, 270.0),
        _p(cat, "prop_atm_01", -12.8, -5.2, 0.0, 90.0), _p(cat, "prop_vend_soda_01", -1.2, -5.0, 0.0, 270.0),
        # BAY 3: Staten Island Barbershop (+0.10 .. +13.90)
        _p(cat, "prop_off_chair_05", 2.8, -2.8, 0.0, 90.0), _p(cat, "prop_off_chair_05", 2.8, -0.4, 0.0, 90.0),
        _p(cat, "prop_off_chair_05", 2.8,  2.0, 0.0, 90.0), _p(cat, "v_ret_fh_displayc", 1.2, -1.5, 0.0, 90.0),
        _p(cat, "v_ret_fh_displayc", 1.2,  1.5, 0.0, 90.0), _p(cat, "prop_wait_bench_01", 11.8, -2.5, 0.0, 270.0),
        _p(cat, "prop_wait_bench_01", 11.8,  1.0, 0.0, 270.0), _p(cat, "prop_tv_flat_02", 1.1, 0.0, 2.4, 90.0),
        _p(cat, "prop_office_desk_01", 10.5, 3.0, 0.0, 180.0),
        # BAY 4: 24-Hr Laundromat (+14.15 .. +28.0)
        _p(cat, "prop_table_04", 21.0, -2.2, 0.0, 0.0), _p(cat, "prop_table_04", 21.0, 1.2, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", 15.2, -2.5, 0.0, 90.0), _p(cat, "v_ret_ml_shelfrk", 15.2, 1.2, 0.0, 90.0),
        _p(cat, "v_ret_ml_shelfrk", 26.8, -2.5, 0.0, 270.0), _p(cat, "v_ret_ml_shelfrk", 26.8, 1.2, 0.0, 270.0),
        _p(cat, "prop_vend_snak_01", 26.6, -5.2, 0.0, 270.0), _p(cat, "prop_bench_01a", 18.2, -5.4, 0.0, 0.0),
        # Rear Shared Service Hall (+4.25 .. +6.7)
        _p(cat, "prop_toilet_01", -18.0, 5.8, 0.0, 180.0), _p(cat, "prop_sink_04", -14.0, 5.9, 0.0, 180.0),
        _p(cat, "v_ret_ml_shelfrk", 14.0, 5.8, 0.0, 180.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_strip_victory"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

# 4 Distinct Connected Retail Stores + Rear Shared Service Corridor!
add_room(plan, "vs_pizzeria",     -28.0,  -6.7, -14.2,  4.0, 3.8, 0.0)
add_room(plan, "vs_deli",         -13.95, -6.7,  -0.15, 4.0, 3.8, 0.0)
add_room(plan, "vs_barber",         0.10, -6.7,  13.90, 4.0, 3.8, 0.0)
add_room(plan, "vs_laundromat",    14.15, -6.7,  28.0,  4.0, 3.8, 0.0)
add_room(plan, "vs_service_hall", -28.0,   4.25, 28.0,  6.7, 3.8, 0.0)

# 4 Streetfront Store Entrances + Rear Delivery Exit
add_open(plan, -21.0, -6.7, 2.4, 2.6, 0.0, 0.0)
add_open(plan,  -7.0, -6.7, 2.4, 2.6, 0.0, 0.0)
add_open(plan,   7.0, -6.7, 2.4, 2.6, 0.0, 0.0)
add_open(plan,  21.0, -6.7, 2.4, 2.6, 0.0, 0.0)
add_open(plan,   0.0,  6.7, 2.0, 2.5, 0.0, 0.0)

# Interior Rear Access Doors linking ALL 4 Connecting Stores to Rear Corridor!
add_open(plan, -21.0, 4.125, 1.8, 2.4, 0.0, 0.0)
add_open(plan,  -7.0, 4.125, 1.8, 2.4, 0.0, 0.0)
add_open(plan,   7.0, 4.125, 1.8, 2.4, 0.0, 0.0)
add_open(plan,  21.0, 4.125, 1.8, 2.4, 0.0, 0.0)
poly.invoke("BuildPlan")

m_wall = make_mat("vs_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("vs_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("vs_skirt", {W+0.8}, {D+0.8}, 4.2, (0.0, 0.0, -4.2), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "vs_meshy_ext", "vs_meshy_mat")}
place_props(json.loads(r'''{json.dumps(props)}'''))
for lx in (-21.0, -7.0, 7.0, 21.0):
    add_int_light(f"vs_ls_{{int(lx)}}", (lx, -1.2, 3.4), 2.6, 16.0)
    add_int_light(f"vs_lh_{{int(lx)}}", (lx,  5.4, 3.3), 1.9, 14.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_strip_victory", "1460 Victory Blvd 4-Store Strip (Pizzeria/Deli/Barber/Laundromat)", "5016997", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 3. FOREST AVE 3-STORE CONNECTING STRIP COMPLEX (BIN 5095250)
#    SPLIT INTO 3 REAL PLAYABLE CONNECTED STORES: BAGEL DINER + WINE/PHARMACY + HARDWARE/AUTO!
# =============================================================================
def build_strip_forest_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 1851.62, 5895.68, 10.91, -7.5
    W, D, H = 62.5, 15.5, 7.2
    cuts = [
        (-21.9, -19.1, -9.0, -6.4, 0.0, 2.8),   # Bay 1 Bagel Diner Door
        ( -1.4,   1.4, -9.0, -6.4, 0.0, 2.8),   # Bay 2 Wine & Pharmacy Door
        ( 19.1,  21.9, -9.0, -6.4, 0.0, 2.8),   # Bay 3 Hardware & Auto Parts Door
        ( -1.3,   1.3,  6.4,  9.0, 0.0, 2.6),   # Rear Service Alley Door
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_strip_forest_3bay", W, D, H, cuts)
    props = [
        # BAY 1: Forest Ave Bagel & Coffee Diner (-30.4 .. -10.3)
        _p(cat, "prop_ff_counter_01", -27.5, -1.5, 0.0, 90.0), _p(cat, "prop_ff_counter_02", -27.5, 1.5, 0.0, 90.0),
        _p(cat, "prop_coffee_mac_01", -28.2, -1.2, 0.9, 90.0), _p(cat, "prop_coffee_mac_02", -28.2, 1.2, 0.9, 90.0),
        _p(cat, "prop_table_03", -21.0, -3.5, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -21.9, -3.5, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -20.1, -3.5, 0.0, 270.0),
        _p(cat, "prop_table_03", -21.0,  0.5, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -21.9,  0.5, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -20.1,  0.5, 0.0, 270.0),
        _p(cat, "prop_table_03", -14.5, -1.5, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -15.4, -1.5, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -13.6, -1.5, 0.0, 270.0),
        # BAY 2: Wine, Spirits & Neighborhood Pharmacy (-10.05 .. +10.05)
        _p(cat, "prop_office_desk_01", -7.5, 2.2, 0.0, 0.0), _p(cat, "prop_till_01", -7.5, 2.1, 0.78, 0.0),
        _p(cat, "v_ret_247shelves01", -4.5, -2.5, 0.0, 0.0), _p(cat, "v_ret_247shelves02", -4.5, 0.8, 0.0, 0.0),
        _p(cat, "v_ret_247shelves03",  3.5, -2.5, 0.0, 0.0), _p(cat, "v_ret_247shelves04",  3.5, 0.8, 0.0, 0.0),
        _p(cat, "prop_bar_fridge_03",  8.8, -1.5, 0.0, 270.0), _p(cat, "prop_atm_02", -8.8, -5.4, 0.0, 90.0),
        # BAY 3: Hardware & Auto Parts Store (+10.3 .. +30.4)
        _p(cat, "prop_ff_counter_03", 13.5, 2.4, 0.0, 0.0), _p(cat, "prop_monitor_01a", 13.5, 2.4, 0.95, 0.0),
        _p(cat, "v_ret_ml_shelfrk", 18.0, -3.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk", 18.0, 0.2, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", 25.5, -3.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk", 25.5, 0.2, 0.0, 0.0),
        _p(cat, "v_ret_fh_kitchtable", 27.5, 2.5, 0.0, 270.0),
        # Rear corridor restrooms & stock
        _p(cat, "prop_toilet_01", -20.0, 6.0, 0.0, 180.0), _p(cat, "prop_sink_04", -16.0, 6.0, 0.0, 180.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_strip_forest"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "fs_bagel_diner",   -30.4,  -7.0, -10.3,  4.2, 4.0, 0.0)
add_room(plan, "fs_wine_pharmacy", -10.05, -7.0,  10.05, 4.2, 4.0, 0.0)
add_room(plan, "fs_hardware_auto",  10.3,  -7.0,  30.4,  4.2, 4.0, 0.0)
add_room(plan, "fs_rear_corridor", -30.4,   4.45, 30.4,  7.0, 4.0, 0.0)

add_open(plan, -20.5, -7.0, 2.6, 2.7, 0.0, 0.0)
add_open(plan,   0.0, -7.0, 2.6, 2.7, 0.0, 0.0)
add_open(plan,  20.5, -7.0, 2.6, 2.7, 0.0, 0.0)
add_open(plan,   0.0,  7.0, 2.2, 2.5, 0.0, 0.0)
add_open(plan, -20.5,  4.325, 1.8, 2.4, 0.0, 0.0)
add_open(plan,   0.0,  4.325, 1.8, 2.4, 0.0, 0.0)
add_open(plan,  20.5,  4.325, 1.8, 2.4, 0.0, 0.0)
poly.invoke("BuildPlan")

m_wall = make_mat("fs_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("fs_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("fs_skirt", {W+0.8}, {D+0.8}, 3.8, (0.0, 0.0, -3.8), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "fs_meshy_ext", "fs_meshy_mat")}
place_props(json.loads(r'''{json.dumps(props)}'''))
for lx in (-20.5, 0.0, 20.5):
    add_int_light(f"fs_l_{{int(lx)}}", (lx, -1.2, 3.6), 2.8, 18.0)
    add_int_light(f"fs_r_{{int(lx)}}", (lx,  5.6, 3.5), 2.0, 15.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_strip_forest", "Forest Ave 3-Store Strip (Bagel Diner/Wine & Pharmacy/Hardware)", "5095250", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 4. CON EDISON ARTHUR KILL POWER GENERATING STATION (BIN 5156898)
# =============================================================================
def build_coned_arthur_kill_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = -3909.63, 2042.01, 3.70, 53.1
    W, D, H = 60.6, 59.9, 52.0
    cuts = [
        (-9.8, -5.2, -32.0, -22.5, 0.0, 4.4),       # Heavy Turbine Roll-up Bay (-Y)
        ( 8.5, 11.5, -32.0, -22.5, 0.0, 3.0),       # Security Staff Entrance (-Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_coned_arthur_kill", W, D, H, cuts)
    props = [
        # Turbine Hall
        _p(cat, "prop_barrier_work05", -14.0, -10.0, 0.0, 0.0), _p(cat, "prop_barrier_work05", -14.0, 4.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", -21.0, -8.0, 0.0, 90.0), _p(cat, "v_ret_ml_shelfrk", -21.0, 2.0, 0.0, 90.0),
        _p(cat, "v_ret_ml_shelfrk", -21.0, 12.0, 0.0, 90.0), _p(cat, "v_ind_dc_desk01", -2.0, 10.0, 0.0, 180.0),
        # Central Grid Control Room
        _p(cat, "v_corp_maindesk", 12.0, 10.0, 0.0, 0.0), _p(cat, "prop_office_desk_01", 8.0, 16.0, 0.0, 180.0),
        _p(cat, "prop_office_desk_01", 16.0, 16.0, 0.0, 180.0), _p(cat, "prop_monitor_04a", 8.0, 16.0, 0.78, 180.0),
        _p(cat, "prop_monitor_04a", 16.0, 16.0, 0.78, 180.0), _p(cat, "prop_huge_display_01", 12.0, 22.8, 2.2, 180.0),
        _p(cat, "v_corp_bk_chair3", 8.0, 14.8, 0.0, 0.0), _p(cat, "v_corp_bk_chair3", 16.0, 14.8, 0.0, 0.0),
        # Switchgear Gallery & Security Lobby
        _p(cat, "prop_rail_sigbox01", 19.0, -6.0, 0.0, 270.0), _p(cat, "prop_rail_sigbox01", 19.0, -1.0, 0.0, 270.0),
        _p(cat, "prop_rail_sigbox01", 19.0,  4.0, 0.0, 270.0), _p(cat, "ch_prop_ch_metal_detector_01a", 10.0, -18.0, 0.0, 0.0),
        _p(cat, "prop_office_desk_01", 16.0, -17.0, 0.0, 270.0), _p(cat, "hei_prop_hei_securitypanel", 18.0, -17.0, 1.2, 270.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_coned_arthur_kill"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "ce_turbine_hall",   -23.5, -23.5,  3.5, 23.5, 9.0, 0.0)
add_room(plan, "ce_security_lobby",   3.75,-23.5, 23.5,-10.0, 4.5, 0.0)
add_room(plan, "ce_switchgear",       3.75, -9.75,23.5,  7.0, 4.5, 0.0)
add_room(plan, "ce_control_room",     3.75,  7.25,23.5, 23.5, 4.5, 0.0)

add_open(plan, -7.5, -23.5, 4.4, 4.2, 0.0, 0.0)  # Turbine Roll-up Bay
add_open(plan, 10.0, -23.5, 2.8, 2.8, 0.0, 0.0)  # Staff Security Entry
add_open(plan,  3.625,-16.0, 2.4, 2.8, 0.0, 0.0) # Lobby <-> Turbine Hall
add_open(plan, 13.0,  -9.875, 2.4, 2.8, 0.0, 0.0)# Lobby <-> Switchgear
add_open(plan, 13.0,   7.125, 2.4, 2.8, 0.0, 0.0)# Switchgear <-> Control Room
add_open(plan,  3.625, 15.0,  2.4, 2.8, 0.0, 0.0)# Control Room <-> Turbine Hall
poly.invoke("BuildPlan")

m_wall = make_mat("ce_wall", "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_trim = make_mat("ce_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("ce_skirt", {W+1.0}, {D+1.0}, 3.6, (0.0, 0.0, -3.6), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "ce_meshy_ext", "ce_meshy_mat", lod_dist=850.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("ce_lt1", (-10.0, -10.0, 8.2), 3.4, 28.0)
add_int_light("ce_lt2", (-10.0,  10.0, 8.2), 3.4, 28.0)
add_int_light("ce_lt3", ( 13.0, -16.5, 4.0), 2.5, 18.0)
add_int_light("ce_lt4", ( 13.0,  -1.5, 4.0), 2.5, 18.0)
add_int_light("ce_lt5", ( 13.0,  15.5, 4.0), 2.8, 18.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_coned_arthur_kill", "Con Edison Arthur Kill Generating Station (Meshy + MLO)", "5156898", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 5. NYC DEP PORT RICHMOND WASTEWATER TREATMENT PLANT + DIGESTER TANKS (BIN 5109966 + 5156444)
# =============================================================================
def build_dep_wastewater_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 2612.16, 7133.10, 6.15, -72.1
    W, D, H = 44.6, 15.4, 8.2
    cuts = [
        (-11.8, -8.2, -9.0, -6.3, 0.0, 3.5),    # Main Pump Bay Door (-Y)
        (  8.2, 10.8, -9.0, -6.3, 0.0, 2.8),    # DEP Admin/Lab Entrance (-Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_dep_port_richmond_wrrf", W, D, H, cuts)
    # Also prepare Meshy Digester/Clarifier Tank complex to place right alongside the WRRF building!
    tank_obj, tank_diff, tank_nrm, tank_off, _ = _prepare_meshy_shell_obj("hero_dep_digester_tanks", 32.0, 24.0, 12.0, [])
    props = [
        # Main Pump & Blower Hall
        _p(cat, "prop_rail_sigbox01", -19.5, -3.5, 0.0, 90.0), _p(cat, "prop_rail_sigbox01", -19.5, 1.5, 0.0, 90.0),
        _p(cat, "v_ret_ml_shelfrk", -14.0, 5.2, 0.0, 180.0), _p(cat, "prop_barrier_work05", -6.0, 0.0, 0.0, 90.0),
        _p(cat, "v_ind_dc_desk01", -2.5, 4.5, 0.0, 180.0),
        # DEP Water Quality Laboratory
        _p(cat, "v_ret_fh_kitchtable", 4.5, -2.5, 0.0, 0.0), _p(cat, "v_ret_fh_kitchtable", 4.5, 2.0, 0.0, 0.0),
        _p(cat, "prop_sink_04", 9.8, 5.8, 0.0, 180.0), _p(cat, "prop_monitor_01a", 4.5, -2.5, 0.9, 0.0),
        # SCADA Control & Dispatch Room
        _p(cat, "prop_office_desk_01", 15.0, 2.5, 0.0, 180.0), _p(cat, "prop_office_desk_01", 18.5, 2.5, 0.0, 180.0),
        _p(cat, "prop_huge_display_02", 16.8, 6.2, 2.2, 180.0), _p(cat, "v_corp_bk_chair3", 15.0, 1.2, 0.0, 0.0),
        _p(cat, "prop_toilet_01", 19.8, -5.2, 0.0, 270.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_dep_wastewater"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "dep_pump_hall", -21.4, -6.9,  0.5, 6.9, 5.4, 0.0)
add_room(plan, "dep_water_lab",   0.75,-6.9, 11.5, 6.9, 3.8, 0.0)
add_room(plan, "dep_control",    11.75,-6.9, 21.4, 6.9, 3.8, 0.0)

add_open(plan, -10.0, -6.9, 3.4, 3.4, 0.0, 0.0)  # Pump Bay Entrance
add_open(plan,   9.5, -6.9, 2.4, 2.6, 0.0, 0.0)  # DEP Staff Entrance
add_open(plan,   0.625, 0.0, 2.2, 2.6, 0.0, 0.0) # Pump Hall <-> Water Lab
add_open(plan,  11.625, 0.0, 2.2, 2.6, 0.0, 0.0) # Water Lab <-> SCADA Control
poly.invoke("BuildPlan")

m_wall = make_mat("dep_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("dep_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("dep_skirt", {W+0.8}, {D+0.8}, 3.6, (0.0, 0.0, -3.6), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "dep_wrrf_ext", "dep_wrrf_mat", lod_dist=600.0)}

# Place the Meshy 3D Digester Domes & Clarifier Tanks right behind the Port Richmond Pump Station (+Y side yard!)
imp_tk = poly.import_file(r"{tank_obj}")
m_tk = poly.new_material("dep_tanks_mat", r"{tank_diff}", "normal_spec")
if r"{tank_nrm}": m_tk.BumpTexture = r"{tank_nrm}"
for i_t, to in enumerate(imp_tk):
    to.Name = "dep_digester_tanks" if i_t == 0 else f"dep_digester_tanks_{{i_t}}"
    to.Position = Vector3({tank_off[0]}, {tank_off[1] + 24.5}, {tank_off[2] - 0.3})
    to.Gta.Role = GtaRole.Exterior; to.Gta.LodDist = 650.0; to.Gta.AutoLod = True
    poly.set_material(to, m_tk)

place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("dep_l1", (-10.5, 0.0, 4.9), 3.0, 22.0)
add_int_light("dep_l2", (  6.0, 0.0, 3.4), 2.5, 16.0)
add_int_light("dep_l3", ( 16.5, 0.0, 3.4), 2.5, 16.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_dep_wastewater", "NYC DEP Port Richmond Wastewater Plant & Digesters (Meshy + MLO)", "5109966", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 6. HYLAN BLVD AUTO ROW CAR DEALERSHIP & 4-BAY SERVICE GARAGE (BIN 5155776)
# =============================================================================
def build_auto_dealership_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 4855.26, 1131.75, 2.31, 46.0
    W, D, H = 51.9, 36.5, 6.8
    cuts = [
        ( -3.2,  3.2, -20.0, -16.6, 0.0, 3.8),  # Wide Glass Showroom Car Roll-In Double Doors (-Y)
        (-15.8,-11.2,  16.6,  20.0, 0.0, 4.0),  # Service Bay Door 1 (+Y)
        ( -2.3,  2.3,  16.6,  20.0, 0.0, 4.0),  # Service Bay Door 2 (+Y)
        ( 11.2, 15.8,  16.6,  20.0, 0.0, 4.0),  # Service Bay Door 3 (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_auto_dealership", W, D, H, cuts)
    props = [
        # Bright Open Car Showroom Floor (plenty of clear floor space to park display cars!)
        _p(cat, "v_corp_maindesk", 0.0, -4.0, 0.0, 0.0), _p(cat, "prop_plant_int_02a", -22.0, -15.5, 0.0, 0.0),
        _p(cat, "prop_plant_int_02a", 22.0, -15.5, 0.0, 0.0), _p(cat, "prop_wait_bench_01", -19.0, -6.0, 0.0, 90.0),
        _p(cat, "prop_wait_bench_01",  19.0, -6.0, 0.0, 270.0), _p(cat, "prop_coffee_mac_01", -23.0, -2.0, 0.9, 90.0),
        _p(cat, "prop_huge_display_01", 0.0, -1.5, 2.4, 0.0),
        # Sales & Finance Offices
        _p(cat, "prop_office_desk_01", -18.0, 3.5, 0.0, 0.0), _p(cat, "v_corp_bk_chair3", -18.0, 4.6, 0.0, 180.0),
        _p(cat, "prop_office_desk_01", -11.0, 3.5, 0.0, 0.0), _p(cat, "v_corp_bk_chair3", -11.0, 4.6, 0.0, 180.0),
        _p(cat, "prop_office_desk_01",  14.0, 3.5, 0.0, 0.0), _p(cat, "v_corp_bk_chair3",  14.0, 4.6, 0.0, 180.0),
        _p(cat, "prop_monitor_01a", -18.0, 3.5, 0.78, 0.0), _p(cat, "prop_monitor_01a", 14.0, 3.5, 0.78, 0.0),
        # 4-Bay Mechanic Service Garage (+7.5 .. +17.4)
        _p(cat, "v_ret_ml_shelfrk", -23.2, 12.0, 0.0, 90.0), _p(cat, "v_ret_ml_shelfrk", 23.2, 12.0, 0.0, 270.0),
        _p(cat, "v_ret_fh_kitchtable", -8.0, 8.5, 0.0, 0.0), _p(cat, "v_ret_fh_kitchtable", 8.0, 8.5, 0.0, 0.0),
        _p(cat, "prop_barrier_work06a", -18.5, 11.5, 0.0, 0.0), _p(cat, "prop_barrier_work06a", 18.5, 11.5, 0.0, 0.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_auto_dealership"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "ad_showroom",       -24.8, -17.3, 24.8, -1.2, 5.0, 0.0)
add_room(plan, "ad_sales_offices",  -24.8,  -0.95, 6.0,  7.2, 3.8, 0.0)
add_room(plan, "ad_parts_advisor",    6.25, -0.95,24.8,  7.2, 3.8, 0.0)
add_room(plan, "ad_service_garage", -24.8,   7.45,24.8, 17.3, 5.2, 0.0)

add_open(plan,   0.0, -17.3, 5.6, 3.6, 0.0, 0.0) # Showroom Grand Entrance (drive cars straight inside!)
add_open(plan, -13.5,  17.3, 4.4, 3.8, 0.0, 0.0) # Service Bay 1
add_open(plan,   0.0,  17.3, 4.4, 3.8, 0.0, 0.0) # Service Bay 2
add_open(plan,  13.5,  17.3, 4.4, 3.8, 0.0, 0.0) # Service Bay 3
add_open(plan,  -8.0,  -1.075, 3.2, 2.8, 0.0, 0.0) # Showroom <-> Sales Offices
add_open(plan,  15.0,  -1.075, 3.2, 2.8, 0.0, 0.0) # Showroom <-> Parts Advisor
add_open(plan,  15.0,   7.325, 2.8, 2.8, 0.0, 0.0) # Parts Advisor <-> Service Garage
poly.invoke("BuildPlan")

m_wall = make_mat("ad_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("ad_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("ad_skirt", {W+0.8}, {D+0.8}, 3.6, (0.0, 0.0, -3.6), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "ad_meshy_ext", "ad_meshy_mat", lod_dist=520.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("ad_l1", (-12.0, -9.5, 4.5), 3.4, 24.0)
add_int_light("ad_l2", ( 12.0, -9.5, 4.5), 3.4, 24.0)
add_int_light("ad_l3", ( -9.0,  3.2, 3.4), 2.4, 18.0)
add_int_light("ad_l4", ( 15.0,  3.2, 3.4), 2.4, 18.0)
add_int_light("ad_l5", (-10.0, 12.5, 4.7), 3.0, 22.0)
add_int_light("ad_l6", ( 10.0, 12.5, 4.7), 3.0, 22.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_auto_dealership", "Hylan Blvd Auto Row Car Dealership & 4-Bay Garage (Meshy + MLO)", "5155776", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 7. STAPLETON BAY ST WATERFRONT CONSTRUCTION SITE (BIN 5106813)
# =============================================================================
def build_construction_site_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 6699.95, 5836.15, 2.74, 7.4
    W, D, H = 55.4, 18.1, 22.0
    cuts = [
        (-13.6, -8.4, -10.2, -7.5, 0.0, 4.0),   # Wide Main Construction Gate (-Y)
        ( 12.6, 15.4, -10.2, -7.5, 0.0, 2.8),   # Foreman Site Office Door (-Y)
        ( -2.8,  2.8,   7.5, 10.2, 0.0, 4.0),   # Rear Waterfront Delivery Gate (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_construction_site", W, D, H, cuts)
    props = [
        # Active Ground Construction Deck
        _p(cat, "prop_barrier_work05", -20.0, -4.0, 0.0, 0.0), _p(cat, "prop_barrier_work06a", -18.0, 3.5, 0.0, 90.0),
        _p(cat, "v_ret_ml_shelfrk", -23.0, 4.5, 0.0, 90.0), _p(cat, "v_ret_ml_shelfrk", -23.0, -1.5, 0.0, 90.0),
        _p(cat, "v_ret_fh_kitchtable", -2.0, -3.5, 0.0, 0.0), _p(cat, "prop_barrier_work05", 4.0, 2.0, 0.0, 45.0),
        # Site Superintendent / Foreman Blueprint Office
        _p(cat, "prop_office_desk_01", 16.5, 3.5, 0.0, 180.0), _p(cat, "prop_laptop_01a", 16.5, 3.5, 0.78, 180.0),
        _p(cat, "v_corp_bk_chair3", 16.5, 2.2, 0.0, 0.0), _p(cat, "prop_table_04", 20.5, -2.5, 0.0, 0.0),
        _p(cat, "prop_coffee_mac_01", 23.5, 4.5, 0.9, 270.0), _p(cat, "prop_tv_flat_01", 24.4, 0.0, 2.2, 270.0),
        # Upper 2nd-floor concrete deck staging
        _p(cat, "prop_barrier_work06a", -16.0, -4.0, 4.2, 0.0), _p(cat, "prop_barrier_work05", -8.0, 3.5, 4.2, 90.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_construction_site"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "cs_work_deck",      -25.2, -8.1,  9.5, 8.1, 8.2, 0.0)  # Full 2-story construction bay w/ ramp!
add_room(plan, "cs_foreman_office",   9.75,-8.1, 25.2, 8.1, 3.8, 0.0)

add_open(plan, -11.0, -8.1, 4.8, 3.8, 0.0, 0.0) # Main Truck Access
add_open(plan,  14.0, -8.1, 2.4, 2.6, 0.0, 0.0) # Foreman Office Street Door
add_open(plan,   0.0,  8.1, 4.8, 3.8, 0.0, 0.0) # Rear Bay St Delivery Gate
add_open(plan,   9.625, 0.0, 2.2, 2.6, 0.0, 0.0)# Work Deck <-> Foreman Office
poly.invoke("BuildPlan")

m_conc = make_mat("cs_conc", "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_trim = make_mat("cs_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_conc)

# Walkable 2nd-floor concrete mezzanine + smooth work ramp inside cs_work_deck!
add_box_obj("cs_mezz_slab", 22.0, 15.6, 0.35, (-13.8, 0.0, 3.85), m_conc, GtaRole.Shell, False)
add_smooth_stair("cs_ramp", 4.5, -5.5, 0.0, -2.5, -5.5, 4.2, 3.2, m_conc, m_trim, GtaRole.Shell, 14)

add_box_obj("cs_skirt", {W+0.8}, {D+0.8}, 3.6, (0.0, 0.0, -3.6), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "cs_meshy_ext", "cs_meshy_mat", lod_dist=700.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("cs_l1", (-12.0, 0.0, 3.4), 2.8, 22.0)
add_int_light("cs_l2", (  2.0, 0.0, 7.2), 2.8, 24.0)
add_int_light("cs_l3", ( 17.5, 0.0, 3.4), 2.6, 18.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_construction_site", "Stapleton Waterfront Construction Site & Foreman MLO (Meshy + MLO)", "5106813", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 8. WEST SHORE / GULF AVE DISTRIBUTION WAREHOUSE (BIN 5151612)
# =============================================================================
def build_warehouse_westshore_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = -2162.76, 4048.09, 3.40, 53.6
    W, D, H = 67.0, 33.2, 12.8
    cuts = [
        (-21.8,-16.2, -18.4, -14.8, 0.0, 4.6),  # Loading Dock Bay 1 (-Y)
        ( -3.8,  1.8, -18.4, -14.8, 0.0, 4.6),  # Loading Dock Bay 2 (-Y)
        ( 12.2, 17.8, -18.4, -14.8, 0.0, 4.6),  # Loading Dock Bay 3 (-Y)
        ( 25.1, 27.9, -18.4, -14.8, 0.0, 2.9),  # Shipping Dispatch Door (-Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_warehouse_westshore", W, D, H, cuts)
    props = [
        # Long Parallel High-Bay Pallet Racking Aisles
        _p(cat, "v_ret_ml_shelfrk", -24.0, -4.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk", -18.0, -4.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", -12.0, -4.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk",  -6.0, -4.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", -24.0,  5.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk", -18.0,  5.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", -12.0,  5.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk",  -6.0,  5.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk",   4.0, -4.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk",  10.0, -4.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk",   4.0,  5.0, 0.0, 0.0), _p(cat, "v_ret_ml_shelfrk",  10.0,  5.0, 0.0, 0.0),
        _p(cat, "prop_barrier_work05", -28.0, -10.5, 0.0, 90.0), _p(cat, "prop_barrier_work05", 16.0, -10.5, 0.0, 90.0),
        # Freight Dispatch & Security Office (+20.5 .. +32.5)
        _p(cat, "prop_office_desk_01", 24.5, 4.0, 0.0, 180.0), _p(cat, "prop_office_desk_01", 28.5, 4.0, 0.0, 180.0),
        _p(cat, "prop_monitor_04a", 24.5, 4.0, 0.78, 180.0), _p(cat, "v_corp_bk_chair3", 24.5, 2.8, 0.0, 0.0),
        _p(cat, "prop_vend_soda_02", 31.2, -4.0, 0.0, 270.0), _p(cat, "prop_vend_snak_01", 31.2, -6.5, 0.0, 270.0),
        _p(cat, "prop_toilet_01", 30.8, 12.5, 0.0, 270.0), _p(cat, "prop_sink_04", 27.0, 13.8, 0.0, 180.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_warehouse_westshore"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "wh_racking_hall",    -32.4, -15.6, 20.0, 15.6, 9.2, 0.0)
add_room(plan, "wh_dispatch_office",  20.25,-15.6, 32.4, 15.6, 4.0, 0.0)

add_open(plan, -19.0, -15.6, 5.2, 4.4, 0.0, 0.0) # Loading Dock 1 (trucks drive right in!)
add_open(plan,  -1.0, -15.6, 5.2, 4.4, 0.0, 0.0) # Loading Dock 2
add_open(plan,  15.0, -15.6, 5.2, 4.4, 0.0, 0.0) # Loading Dock 3
add_open(plan,  26.5, -15.6, 2.6, 2.8, 0.0, 0.0) # Shipping Office Entry
add_open(plan,  20.125, 0.0, 2.8, 3.0, 0.0, 0.0) # Racking Hall <-> Dispatch Office
poly.invoke("BuildPlan")

m_conc = make_mat("wh_conc", "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_trim = make_mat("wh_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_conc)
add_box_obj("wh_skirt", {W+1.0}, {D+1.0}, 3.6, (0.0, 0.0, -3.6), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "wh_meshy_ext", "wh_meshy_mat", lod_dist=650.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
for lx in (-20.0, -4.0, 12.0):
    add_int_light(f"wh_la_{{int(lx)}}", (lx, -7.0, 8.4), 3.4, 28.0)
    add_int_light(f"wh_lb_{{int(lx)}}", (lx,  7.0, 8.4), 3.4, 28.0)
add_int_light("wh_lo1", (26.5, -5.0, 3.6), 2.5, 18.0)
add_int_light("wh_lo2", (26.5,  6.0, 3.6), 2.5, 18.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_warehouse_westshore", "West Shore / Gulf Ave Distribution Warehouse (Meshy + MLO)", "5151612", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 9. HISTORIC 1929 ST. GEORGE THEATRE + CONNECTED HYATT ST CAFÉ (BIN 5135204)
# =============================================================================
def build_st_george_theatre_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 6445.25, 7619.77, 30.64, 30.3
    W, D, H = 50.7, 33.4, 23.0
    cuts = [
        ( -3.9,  0.9, -18.5, -14.9, 0.0, 3.4),  # Grand Marquee Entrance (-Y)
        ( 14.1, 16.9, -18.5, -14.9, 0.0, 2.9),  # Connected Ground-Floor Theatre Café Storefront (-Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_meshy_shell_obj("hero_st_george_theatre", W, D, H, cuts)
    props = [
        # Grand Ticket Lobby & Concession Bar
        _p(cat, "v_corp_maindesk", -1.5, -12.0, 0.0, 0.0), _p(cat, "vw_prop_vw_barrier_rope_01a", -5.5, -11.5, 0.0, 0.0),
        _p(cat, "vw_prop_vw_barrier_rope_01a", 2.5, -11.5, 0.0, 0.0), _p(cat, "prop_ff_counter_01", -16.5, -10.0, 0.0, 90.0),
        _p(cat, "prop_bar_fridge_01", -20.0, -10.0, 0.0, 90.0), _p(cat, "prop_atm_01", -22.5, -14.0, 0.0, 90.0),
        _p(cat, "prop_plant_int_02a", -9.0, -14.5, 0.0, 0.0), _p(cat, "prop_plant_int_02a", 6.0, -14.5, 0.0, 0.0),
        # Connected Ground-Floor Theatre Café Storefront (+9.5 .. +24.2)
        _p(cat, "prop_ff_counter_02", 21.5, -10.5, 0.0, 270.0), _p(cat, "prop_coffee_mac_01", 22.0, -10.5, 0.9, 270.0),
        _p(cat, "prop_table_03", 14.5, -11.5, 0.0, 0.0), _p(cat, "v_res_m_dinechair", 13.6, -11.5, 0.0, 90.0), _p(cat, "v_res_m_dinechair", 15.4, -11.5, 0.0, 270.0),
        _p(cat, "prop_table_03", 14.5,  -8.2, 0.0, 0.0), _p(cat, "v_res_m_dinechair", 13.6,  -8.2, 0.0, 90.0), _p(cat, "v_res_m_dinechair", 15.4,  -8.2, 0.0, 270.0),
        # Orchestra Auditorium Seating Rows (left & right blocks w/ wide center aisle!)
        _p(cat, "prop_wait_bench_01", -12.0, -2.0, 0.0, 180.0), _p(cat, "prop_wait_bench_01", -5.5, -2.0, 0.0, 180.0),
        _p(cat, "prop_wait_bench_01",   5.5, -2.0, 0.0, 180.0), _p(cat, "prop_wait_bench_01", 12.0, -2.0, 0.0, 180.0),
        _p(cat, "prop_wait_bench_01", -12.0,  2.5, 0.0, 180.0), _p(cat, "prop_wait_bench_01", -5.5,  2.5, 0.0, 180.0),
        _p(cat, "prop_wait_bench_01",   5.5,  2.5, 0.0, 180.0), _p(cat, "prop_wait_bench_01", 12.0,  2.5, 0.0, 180.0),
        # Stage backdrop screen
        _p(cat, "prop_huge_display_02", 0.0, 14.2, 3.2, 0.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_st_george_theatre"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "sg_grand_lobby",   -24.2, -15.6,  9.2, -5.8,  5.5, 0.0)
add_room(plan, "sg_theatre_cafe",    9.45,-15.6, 24.2, -5.8,  4.2, 0.0)
add_room(plan, "sg_auditorium",    -24.2,  -5.55,24.2,  7.5, 10.5, 0.0)
add_room(plan, "sg_stage_house",   -24.2,   7.75,24.2, 15.6, 10.5, 0.0)

add_open(plan, -1.5, -15.6, 4.4, 3.2, 0.0, 0.0)  # Grand Marquee Entrance
add_open(plan, 15.5, -15.6, 2.6, 2.7, 0.0, 0.0)  # Connected Ground-Floor Café Street Entrance
add_open(plan,  9.325,-10.5, 2.2, 2.6, 0.0, 0.0) # Lobby <-> Café Connecting Door
add_open(plan, -8.0,  -5.675, 3.2, 3.0, 0.0, 0.0)# Lobby -> Auditorium West Vomitory
add_open(plan,  4.0,  -5.675, 3.2, 3.0, 0.0, 0.0)# Lobby -> Auditorium East Vomitory
add_open(plan,  0.0,   7.625, 22.0, 8.2, 0.0, 0.0)# Massive Proscenium Arch onto Stage!
poly.invoke("BuildPlan")

m_wall = make_mat("sg_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("sg_trim", "si_curb_diff.png", "si_curb_nrm.png")
m_red  = make_mat("sg_red",  "si_col_awning_red.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
# Elevated historic stage deck + smooth side access steps
add_box_obj("sg_stage_deck", 46.0, 7.2, 1.1, (0.0, 11.6, 0.0), m_red, GtaRole.Shell, False)
add_smooth_stair("sg_stage_st", -18.0, 5.5, 0.0, -18.0, 8.1, 1.1, 2.2, m_trim, m_red, GtaRole.Shell, 6)

add_box_obj("sg_skirt", {W+1.0}, {D+1.0}, 5.5, (0.0, 0.0, -5.5), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "sg_meshy_ext", "sg_meshy_mat", lod_dist=700.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("sg_l1", ( -6.0, -10.5, 4.8), 3.0, 22.0, (1.0, 0.90, 0.72))
add_int_light("sg_l2", ( 16.5, -10.5, 3.8), 2.6, 16.0, (1.0, 0.94, 0.84))
add_int_light("sg_l3", (-10.0,   1.0, 9.2), 3.2, 26.0, (1.0, 0.88, 0.68))
add_int_light("sg_l4", ( 10.0,   1.0, 9.2), 3.2, 26.0, (1.0, 0.88, 0.68))
add_int_light("sg_l5", (  0.0,  11.5, 9.2), 3.6, 28.0, (1.0, 0.95, 0.86))
"""
    return _export_harden_and_audit(client, "atlas_mlo_st_george_theatre", "Historic 1929 St. George Theatre & Connected Café (Meshy + MLO)", "5135204", (ox, oy, oz), hdg, (W, D), code)


def build_all_wave3_heroes(only: str = "all", close_after: bool = True) -> dict[str, Any]:
    client = _ensure_polymorph_client()
    cat = _load_prop_catalog()
    builders = [
        ("mcdonalds",    build_mcdonalds_mlo),
        ("strip_victory",build_strip_victory_mlo),
        ("strip_forest", build_strip_forest_mlo),
        ("coned",        build_coned_arthur_kill_mlo),
        ("wastewater",   build_dep_wastewater_mlo),
        ("dealership",   build_auto_dealership_mlo),
        ("construction", build_construction_site_mlo),
        ("warehouse",    build_warehouse_westshore_mlo),
        ("theatre",      build_st_george_theatre_mlo),
    ]
    todo = builders if only == "all" else [(k, fn) for k, fn in builders if k == only]
    results: list[dict[str, Any]] = []
    try:
        for _, fn in todo:
            results.append(fn(client, cat))
    finally:
        if close_after:
            # Close Polymorph.exe cleanly after exporting so GPU/RAM are free for FiveM!
            subprocess.run(["taskkill", "/IM", "Polymorph.exe", "/F"], capture_output=True)

    sheet_items = [
        (f"{r['resource_name']} ({r['stream_total_kb']}KB)", Path(r["viewport_png"]))
        for r in results
        if r.get("viewport_png") and Path(r["viewport_png"]).is_file()
    ]
    sheet_path = SHOT_DIR / "polymorph_wave3_contact_sheet.png"
    if sheet_items:
        make_contact_sheet(sheet_items, sheet_path, cols=3, cell_w=540, cell_h=380)

    summary = {
        "wave": "wave3_meshy_heroes",
        "count": len(results),
        "all_rage_ok": all(r["rage_all_ok"] for r in results),
        "all_mlo_audit_ok": all(r["mlo_audit_ok"] for r in results),
        "total_ymaps": sum(r["ymap_count"] for r in results),
        "total_stream_kb": round(sum(r["stream_total_kb"] for r in results), 2),
        "contact_sheet_png": str(sheet_path) if sheet_path.is_file() else "",
        "projects": results,
    }
    (REPORTS_DIR / "polymorph_wave3_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="all")
    ap.add_argument("--keep-open", action="store_true")
    args = ap.parse_args()
    res = build_all_wave3_heroes(only=args.only, close_after=not args.keep_open)
    print(json.dumps({k: v for k, v in res.items() if k != "projects"}, indent=2))
    return 0 if (res["all_rage_ok"] and res["all_mlo_audit_ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
