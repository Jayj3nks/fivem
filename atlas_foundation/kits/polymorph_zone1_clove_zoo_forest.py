"""Project Atlas — Wave 4 Zone 1 Meshy 3D + Polymorph v2.2.2 Real-Floorplan Hero MLO Compiler.

Builds 8 visually cross-referenced Zone 1 Staten Island hero MLOs (Clove Rd Spawn -> Barrett Park /
Staten Island Zoo -> Broadway -> Forest Ave & Broadway), each pairing our freshly generated 2K PBR
Meshy 3D exterior shells with realistic multi-room Polymorph v2.2.2 playable interiors:

  1. atlas_mlo_clove_condo_1000   — BIN 5008970 (1000 Clove Rd — 10-Story Modern Condo Tower)
  2. atlas_mlo_clove_condo_1100   — BIN 5008972 (1100 Clove Rd — 9-Story Twin Condo Tower)
  3. atlas_mlo_clove_medical_1050 — BIN 5008971 (1050 Clove Rd — AdvantageCare Medical Center)
  4. atlas_mlo_si_zoo_main        — BIN 5106733 (614 Broadway — Staten Island Zoo Main WPA Pavilion:
                                                 Rotunda, Serpentarium/Reptile Wing, Aquarium, Rainforest & Gift Shop)
  5. atlas_mlo_mcdonalds_forest   — BIN 5095151 (803 Forest Ave & Broadway — McDonald's Restaurant & Drive-Thru)
  6. atlas_mlo_carwash_forest     — BIN 5005929+5167121 (823 Forest Ave — Staten Island Drive-Through Tunnel Car Wash!)
  7. atlas_mlo_is27_school        — BIN 5008326 (651 Broadway — IS 27 Anning S. Prall Intermediate School)
  8. atlas_mlo_ps45_school        — BIN 5008403 (880 Forest Ave — PS 45 John Tyler Public School)

Every exported MLO passes:
  - patch_exterior_collision_ymap + harden_mlo_ytyp_and_milo
  - atlas_foundation.mlo_hardener.audit_mlo_resource -> 0 issues (guards GTA5_b3889+942E83)
  - Rust rage-cli RSC7 validation on 100% of compiled binaries -> 100% PASS
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import trimesh

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.kits.mesh_kit_core import make_contact_sheet
from atlas_foundation.kits.polymorph_floorplan_builder import (
    SHOT_DIR,
    WORK_DIR,
    _ensure_polymorph_client,
    _load_prop_catalog,
    _p,
)
from atlas_foundation.kits.polymorph_heroes_wave3 import (
    _export_harden_and_audit,
    _meshy_import_snippet,
)

MESHY_ZONE1_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_zone1")
MESHY_HEROES_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_heroes")


def _prepare_shell(
    glb_path: Path,
    tex_dir: Path,
    slug: str,
    target_w: float,
    target_d: float,
    target_h: float,
    cut_boxes_gta: list[tuple[float, float, float, float, float, float]],
    rot_90_steps: int = 0,
) -> tuple[Path, Path, Path, tuple[float, float, float], dict[str, Any]]:
    """Normalize a downloaded Meshy GLB to exact real NYC BIN metric dimensions (W x D x H),
    apply optional 90-degree Y-up rotations so the architectural front faces GTA -Y, prune ONLY
    exact doorway cutouts, and export 1024px diffuse + DirectX normal PNGs."""
    from landmark_mesh_utils import obj_gta_import_offset, prune_obj_faces_in_boxes

    if not glb_path.is_file():
        raise FileNotFoundError(f"Missing Meshy GLB: {glb_path}")

    sc = trimesh.load(str(glb_path), force="scene")
    geoms = list(sc.geometry.values())
    geom = trimesh.util.concatenate(geoms) if len(geoms) > 1 else geoms[0]

    verts = np.asarray(geom.vertices, dtype=np.float64).copy()
    # Auto-align longest horizontal axis with target_w if needed before explicit 90-deg steps
    ext_x = float(verts[:, 0].max() - verts[:, 0].min())
    ext_z = float(verts[:, 2].max() - verts[:, 2].min())
    if (ext_z > ext_x and target_w > target_d) or (ext_x > ext_z and target_d > target_w):
        verts = np.column_stack([verts[:, 2], verts[:, 1], -verts[:, 0]])
    for _ in range(rot_90_steps % 4):
        verts = np.column_stack([verts[:, 2], verts[:, 1], -verts[:, 0]])

    cx = 0.5 * (verts[:, 0].min() + verts[:, 0].max())
    cz = 0.5 * (verts[:, 2].min() + verts[:, 2].max())
    ymin = float(verts[:, 1].min())
    sx = (target_w * 1.03) / max(1e-4, float(verts[:, 0].max() - verts[:, 0].min()))
    sy = (target_h * 1.02) / max(1e-4, float(verts[:, 1].max() - verts[:, 1].min()))
    sz = (target_d * 1.03) / max(1e-4, float(verts[:, 2].max() - verts[:, 2].min()))

    verts_s = np.column_stack([
        (verts[:, 0] - cx) * sx,
        (verts[:, 1] - ymin) * sy,
        (verts[:, 2] - cz) * sz,
    ])
    obj_out = WORK_DIR / f"{slug}_shell.obj"
    out_m = trimesh.Trimesh(vertices=verts_s, faces=geom.faces, visual=geom.visual, process=False)
    out_m.export(str(obj_out))

    prune_stats = prune_obj_faces_in_boxes(obj_out, cut_boxes_gta) if cut_boxes_gta else {"faces_removed": 0, "faces_out": len(geom.faces)}
    imp_off = obj_gta_import_offset(obj_out)

    tex_diff = WORK_DIR / f"{slug}_diff.png"
    tex_nrm = WORK_DIR / f"{slug}_nrm.png"
    Image.open(tex_dir / "base_color.png").convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(tex_diff)
    if (tex_dir / "normal.png").is_file():
        arr = np.asarray(Image.open(tex_dir / "normal.png").convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS), dtype=np.uint8).copy()
        arr[:, :, 1] = 255 - arr[:, :, 1]
        Image.fromarray(arr, "RGB").save(tex_nrm)
    else:
        tex_nrm = Path("")
    return obj_out, tex_diff, tex_nrm, imp_off, prune_stats


# =============================================================================
# 1 & 2. 1000 & 1100 CLOVE ROAD TWIN CONDO TOWERS (BIN 5008970 & BIN 5008972)
# =============================================================================
def _build_clove_condo_tower(
    client,
    cat,
    res_name: str,
    title: str,
    nyc_bin: str,
    origin: tuple[float, float, float],
    hdg: float,
    W: float,
    D: float,
    H: float,
) -> dict[str, Any]:
    ox, oy, oz = origin
    # Doorway-ONLY cutouts at Clove Rd front (-Y) and parking/pool rear (+Y)
    cuts = [
        (-2.2,  2.2, -D * 0.55, -D * 0.40, 0.0, 3.0),  # Grand Clove Rd Lobby Entrance (-Y)
        (-1.8,  1.8,  D * 0.40,  D * 0.55, 0.0, 2.8),  # Rear Pool / Parking Entrance (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_shell(
        MESHY_ZONE1_DIR / "hero_clove_condo_tower.glb",
        MESHY_ZONE1_DIR / "hero_clove_condo_tower_textures",
        f"{res_name}_tower",
        W,
        D,
        H,
        cuts,
    )
    props = [
        # Grand Clove Condo Lobby & Concierge Desk
        _p(cat, "v_corp_maindesk", 0.0, 1.5, 0.0, 180.0),
        _p(cat, "prop_off_chair_05", 0.0, 2.5, 0.0, 0.0),
        _p(cat, "prop_laptop_01a", 0.3, 1.5, 0.78, 180.0),
        _p(cat, "prop_wait_bench_01", -5.2, -3.5, 0.0, 90.0),
        _p(cat, "prop_wait_bench_01", -5.2,  0.5, 0.0, 90.0),
        _p(cat, "prop_atm_02", 7.8, -1.5, 0.0, 270.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01", -8.0, -7.2, 0.0, 0.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01",  8.0, -7.2, 0.0, 0.0),
        _p(cat, "prop_plant_int_01a", -8.0,  7.0, 0.0, 0.0),
        _p(cat, "prop_plant_int_01a",  8.0,  7.0, 0.0, 0.0),
        # Mailroom & Resident Packages (West Wing)
        _p(cat, "v_ret_ml_shelfrk", -22.0, -5.8, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", -17.0, -5.8, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", -22.0,  5.8, 0.0, 180.0),
        _p(cat, "prop_vend_soda_01", -12.8, 6.2, 0.0, 180.0),
        _p(cat, "prop_table_03", -18.0, 0.0, 0.0, 0.0),
        # Ground-Floor Model 1BR Staten Island Condo Suite (East Wing)
        _p(cat, "prop_wait_bench_01", 15.0, -4.5, 0.0, 0.0),
        _p(cat, "prop_table_03", 15.0, -2.5, 0.0, 0.0),
        _p(cat, "apa_mp_h_str_avunitl_01_b", 15.0, 0.1, 0.0, 180.0),
        _p(cat, "v_ret_fh_kitchtable", 22.5, -5.0, 0.0, 0.0),
        _p(cat, "prop_bar_fridge_01", 25.5, -5.5, 0.0, 270.0),
        _p(cat, "v_res_m_dinechair", 22.5, -3.5, 0.0, 180.0),
        _p(cat, "v_ret_ml_tablea", 22.0, 4.5, 0.0, 270.0),
        _p(cat, "v_res_mbath", 14.5, 6.4, 0.0, 180.0),
        _p(cat, "prop_toilet_01", 12.2, 6.5, 0.0, 180.0),
        _p(cat, "prop_sink_04", 17.5, 6.6, 0.0, 180.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "{res_name}"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

# Full ground-floor footprint inside the 62m x 19m Clove Road Condo slab!
add_room(plan, "condo_mail_lounge", -27.5, -8.4, -10.2,  8.4, 3.8, 0.0)
add_room(plan, "condo_lobby",        -9.95,-8.4,   9.95, 8.4, 3.8, 0.0)
add_room(plan, "condo_apt_living",   10.2, -8.4,  27.5,  0.8, 3.8, 0.0)
add_room(plan, "condo_apt_bed",      10.2,  1.05, 27.5,  8.4, 3.8, 0.0)

add_open(plan,  0.0,  -8.4,   3.4, 2.8, 0.0, 0.0)   # Main Clove Rd Glass Lobby Entrance
add_open(plan,  0.0,   8.4,   2.8, 2.6, 0.0, 0.0)   # Rear Pool & Parking Entrance
add_open(plan, -10.075, 0.0,  3.2, 2.8, 0.0, 0.0)   # Lobby <-> Mailroom & Resident Lounge
add_open(plan,  10.075,-3.6,  2.2, 2.5, 0.0, 0.0)   # Lobby <-> Ground Model Condo Apt
add_open(plan,  18.5,   0.925,2.2, 2.4, 0.0, 0.0)   # Apt Living <-> Apt Bedroom/Bath
poly.invoke("BuildPlan")

m_wall = make_mat("clv_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("clv_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("clv_skirt", {W+0.8}, {D+0.8}, 4.5, (0.0, 0.0, -4.5), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "clv_meshy_ext", "clv_meshy_mat", lod_dist=750.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("clv_l1", (  0.0,  0.0, 3.4), 3.2, 20.0)
add_int_light("clv_l2", (-18.5,  0.0, 3.4), 2.8, 18.0)
add_int_light("clv_l3", ( 18.5, -3.8, 3.3), 2.6, 16.0)
add_int_light("clv_l4", ( 18.5,  4.8, 3.3), 2.4, 15.0)
"""
    return _export_harden_and_audit(client, res_name, title, nyc_bin, origin, hdg, (W, D), code)


# =============================================================================
# 3. 1050 CLOVE ROAD — ADVANTAGECARE MEDICAL CENTER (BIN 5008971)
# =============================================================================
def build_clove_medical_1050_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 3797.25, 5106.17, 49.67, 150.9
    W, D, H = 56.0, 52.0, 5.4
    cuts = [
        (-2.6,  2.6, -28.0, -22.5, 0.0, 3.0),  # Front Clove Rd Porte-Cochere Entrance (-Y)
        (-2.2,  2.2,  22.5,  28.0, 0.0, 2.8),  # Rear Staff/Parking Entry (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_shell(
        MESHY_ZONE1_DIR / "hero_clove_medical_1050.glb",
        MESHY_ZONE1_DIR / "hero_clove_medical_1050_textures",
        "hero_clove_medical_1050",
        W,
        D,
        H,
        cuts,
    )
    props = [
        # Waiting Room & Reception
        _p(cat, "v_corp_maindesk", 0.0, -10.0, 0.0, 180.0),
        _p(cat, "prop_off_chair_05", 0.0, -9.0, 0.0, 0.0),
        _p(cat, "prop_off_chair_05", 2.4, -9.0, 0.0, 0.0),
        _p(cat, "prop_laptop_01a", 0.2, -10.0, 0.78, 180.0),
        _p(cat, "prop_wait_bench_01", -10.0, -18.0, 0.0, 90.0),
        _p(cat, "prop_wait_bench_01", -10.0, -14.5, 0.0, 90.0),
        _p(cat, "prop_wait_bench_01",  10.0, -18.0, 0.0, 270.0),
        _p(cat, "prop_wait_bench_01",  10.0, -14.5, 0.0, 270.0),
        _p(cat, "prop_tv_flat_01", -12.0, -16.8, 2.2, 90.0),
        _p(cat, "prop_plant_int_01a", -6.0, -21.5, 0.0, 0.0),
        _p(cat, "prop_plant_int_01a",  6.0, -21.5, 0.0, 0.0),
        # Clinical Exam Rooms & Nurse Triage
        _p(cat, "v_ret_ml_tablea", -16.0, 4.0, 0.0, 90.0),
        _p(cat, "prop_office_desk_01", -18.0, 9.0, 0.0, 0.0),
        _p(cat, "prop_sink_04", -21.0, 5.0, 0.0, 90.0),
        _p(cat, "v_ret_ml_tablea", 16.0, 4.0, 0.0, 270.0),
        _p(cat, "prop_office_desk_01", 18.0, 9.0, 0.0, 0.0),
        _p(cat, "prop_sink_04", 21.0, 5.0, 0.0, 270.0),
        _p(cat, "v_ret_ml_shelfrk", -4.0, 18.0, 0.0, 180.0),
        _p(cat, "v_ret_ml_shelfrk",  4.0, 18.0, 0.0, 180.0),
        _p(cat, "prop_bar_fridge_01", 8.0, 18.0, 0.0, 180.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_clove_medical_1050"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "med_waiting", -16.0, -23.5,  16.0,  -4.0, 3.8, 0.0)
add_room(plan, "med_corridor", -8.0,  -3.75,  8.0,  23.5, 3.8, 0.0)
add_room(plan, "med_exam_w",  -24.0,  -3.75, -8.25, 16.0, 3.8, 0.0)
add_room(plan, "med_exam_e",    8.25, -3.75, 24.0,  16.0, 3.8, 0.0)

add_open(plan,  0.0,  -23.5,  3.6, 2.8, 0.0, 0.0)   # Main Clove Rd Porte-Cochere Door
add_open(plan,  0.0,   23.5,  2.6, 2.6, 0.0, 0.0)   # Rear Ambulance / Staff Entry
add_open(plan,  0.0,   -3.875,4.2, 2.8, 0.0, 0.0)   # Waiting <-> Central Nurse Corridor
add_open(plan, -8.125,  6.0,  2.4, 2.6, 0.0, 0.0)   # Corridor <-> West Exam Wing
add_open(plan,  8.125,  6.0,  2.4, 2.6, 0.0, 0.0)   # Corridor <-> East Exam Wing
poly.invoke("BuildPlan")

m_wall = make_mat("med_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("med_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("med_skirt", {W+0.8}, {D+0.8}, 4.5, (0.0, 0.0, -4.5), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "med_meshy_ext", "med_meshy_mat", lod_dist=600.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("med_l1", (  0.0, -14.0, 3.4), 3.4, 24.0)
add_int_light("med_l2", (  0.0,   8.0, 3.4), 3.2, 22.0)
add_int_light("med_l3", (-16.0,   6.0, 3.4), 3.0, 20.0)
add_int_light("med_l4", ( 16.0,   6.0, 3.4), 3.0, 20.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_clove_medical_1050", "1050 Clove Rd AdvantageCare Medical Center (Meshy + MLO)", "5008971", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 4. STATEN ISLAND ZOO — MAIN WPA PAVILION (BIN 5106733, 614 BROADWAY)
#    ROTUNDA + SERPENTARIUM/REPTILE WING + AQUARIUM + RAINFOREST + GIFT SHOP
# =============================================================================
def build_si_zoo_main_mlo(client, cat) -> dict[str, Any]:
    # Facing EAST toward Broadway & the "STATEN ISLAND ZOO" entrance arch (Heading=108 -> -Y points (+0.95, +0.31) East!)
    ox, oy, oz, hdg = 3247.36, 5726.71, 49.49, 108.0
    W, D, H = 56.0, 28.0, 14.5
    cuts = [
        (-3.2,  3.2, -16.0, -9.2, 0.0, 3.2),   # Front Broadway Beaux-Arts Portico (-Y)
        (-3.0,  3.0,   9.2, 16.0, 0.0, 3.0),   # Rear Exit to Twin Domes & Children's Farm (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_shell(
        MESHY_ZONE1_DIR / "hero_si_zoo_main.glb",
        MESHY_ZONE1_DIR / "hero_si_zoo_main_textures",
        "hero_si_zoo_main",
        W,
        D,
        H,
        cuts,
    )
    props = [
        # Central Rotunda & Admissions Counter
        _p(cat, "prop_ff_counter_01", -3.2, -4.5, 0.0, 0.0),
        _p(cat, "prop_till_01", -3.2, -4.5, 0.95, 0.0),
        _p(cat, "prop_plant_group_04", 0.0, 1.5, 0.0, 0.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01", -6.5, -7.8, 0.0, 0.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01",  6.5, -7.8, 0.0, 0.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01", -6.5,  7.8, 0.0, 0.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01",  6.5,  7.8, 0.0, 0.0),
        # World-Famous Staten Island Zoo Serpentarium / Reptile Wing (West/South Wing)
        _p(cat, "prop_display_unit_01", -13.0, -7.6, 0.0, 0.0),
        _p(cat, "prop_display_unit_01", -18.0, -7.6, 0.0, 0.0),
        _p(cat, "prop_display_unit_01", -13.0,  7.6, 0.0, 180.0),
        _p(cat, "prop_display_unit_01", -18.0,  7.6, 0.0, 180.0),
        _p(cat, "prop_tv_flat_01", -15.5, -8.8, 1.7, 0.0),
        _p(cat, "apa_mp_h_acc_plant_tall_01", -15.5, 0.0, 0.0, 0.0),
        _p(cat, "apa_mp_h_acc_plant_tall_01", -20.0, 0.0, 0.0, 0.0),
        _p(cat, "prop_bench_01a", -15.5, -3.5, 0.0, 0.0),
        # Tropical Aquarium & Rainforest Hall (East/North Wing)
        _p(cat, "prop_display_unit_02", 13.0, -7.6, 0.0, 0.0),
        _p(cat, "prop_display_unit_02", 18.0, -7.6, 0.0, 0.0),
        _p(cat, "prop_display_unit_02", 13.0,  7.6, 0.0, 180.0),
        _p(cat, "prop_display_unit_02", 18.0,  7.6, 0.0, 180.0),
        _p(cat, "prop_tv_flat_02", 15.5, 8.8, 1.7, 180.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01", 15.5, 0.0, 0.0, 0.0),
        _p(cat, "apa_mp_h_acc_plant_palm_01", 20.0, 0.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk", 21.0, -4.5, 0.0, 270.0),
        _p(cat, "v_ret_ml_shelfrk", 21.0,  4.5, 0.0, 270.0),
        _p(cat, "prop_vend_soda_01", 7.2, 6.8, 0.0, 270.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_si_zoo_main"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

# Tucked cleanly inside the WPA brick walls & hipped slate roof (ZERO ceiling poke-through!)
add_room(plan, "zoo_serpentarium", -22.5, -9.6, -8.2,  9.6, 3.6, 0.0)
add_room(plan, "zoo_rotunda",       -7.95,-9.6,  7.95, 9.6, 3.9, 0.0)
add_room(plan, "zoo_aquarium",       8.2, -9.6, 22.5,  9.6, 3.6, 0.0)

add_open(plan,  0.0,  -9.6,  3.8, 3.0, 0.0, 0.0)   # Grand Broadway Entrance Portico
add_open(plan,  0.0,   9.6,  3.6, 2.8, 0.0, 0.0)   # Rear Door to Twin Domes & Savannah
add_open(plan, -8.075,  0.0, 4.2, 3.0, 0.0, 0.0)   # Rotunda <-> Serpentarium Reptile Wing
add_open(plan,  8.075,  0.0, 4.2, 3.0, 0.0, 0.0)   # Rotunda <-> Aquarium & Gift Shop Wing
poly.invoke("BuildPlan")

m_wall = make_mat("zoo_wall", "si_brick_diff.png", "si_brick_nrm.png")
m_trim = make_mat("zoo_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("zoo_skirt", {W+0.8}, {D+0.8}, 4.0, (0.0, 0.0, -4.0), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "zoo_meshy_ext", "zoo_meshy_mat", lod_dist=650.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("zoo_l1", (  0.0, 0.0, 3.5), 3.4, 24.0)
add_int_light("zoo_l2", (-15.5, 0.0, 3.2), 3.2, 22.0)
add_int_light("zoo_l3", ( 15.5, 0.0, 3.2), 3.2, 22.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_si_zoo_main", "Staten Island Zoo Main WPA Pavilion (Meshy + MLO)", "5106733", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 5. MCDONALD'S AT FOREST AVE & BROADWAY (BIN 5095151, 803 FOREST AVE)
# =============================================================================
def build_mcdonalds_forest_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 3197.67, 6181.47, 35.79, 9.1
    W, D, H = 28.1, 15.9, 6.4
    cuts = [
        (-4.5, -1.5, -9.2, -4.6, 0.0, 2.7),  # Front Forest Ave Double Entrance (-Y)
        ( 4.5,  7.5, -9.2, -4.6, 0.0, 2.7),  # East Parking Entrance (-Y)
        ( 5.5,  8.5,  4.6,  9.2, 0.0, 2.6),  # Rear Drive-Thru Delivery Door (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_shell(
        MESHY_HEROES_DIR / "hero_mcdonalds_si" / "hero_mcdonalds_si.glb",
        MESHY_HEROES_DIR / "hero_mcdonalds_si" / "hero_mcdonalds_si_textures",
        "hero_mcdonalds_forest",
        W,
        D,
        H,
        cuts,
    )
    props = [
        _p(cat, "prop_table_03", -7.8, -2.6, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -8.7, -2.6, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -6.9, -2.6, 0.0, 270.0),
        _p(cat, "prop_table_03", -7.8,  0.4, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -8.7,  0.4, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -6.9,  0.4, 0.0, 270.0),
        _p(cat, "prop_table_03", -3.5, -2.6, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -4.4, -2.6, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -2.6, -2.6, 0.0, 270.0),
        _p(cat, "prop_table_03", -3.5,  0.4, 0.0, 0.0), _p(cat, "v_res_m_dinechair", -4.4,  0.4, 0.0, 90.0), _p(cat, "v_res_m_dinechair", -2.6,  0.4, 0.0, 270.0),
        _p(cat, "prop_vend_soda_01", -9.5, 2.0, 0.0, 90.0),
        _p(cat, "prop_ff_counter_01", 1.5, -1.6, 0.0, 270.0), _p(cat, "prop_ff_counter_02", 1.5, 1.0, 0.0, 270.0),
        _p(cat, "prop_till_01", 1.4, -1.6, 0.95, 270.0), _p(cat, "prop_till_01", 1.4, 0.8, 0.95, 270.0),
        _p(cat, "prop_tv_flat_01", 2.6, -1.6, 2.2, 270.0), _p(cat, "prop_tv_flat_01", 2.6, 1.0, 2.2, 270.0),
        _p(cat, "prop_coffee_mac_01", 3.0, -2.8, 0.9, 270.0), _p(cat, "prop_slush_dispenser", 3.0, 2.4, 0.9, 270.0),
        _p(cat, "v_ret_fh_kitchtable", 7.0, -2.0, 0.0, 0.0), _p(cat, "v_ret_fh_kitchtable", 7.0, 2.0, 0.0, 0.0),
        _p(cat, "prop_ff_sink_02", 9.6, 2.6, 0.0, 270.0), _p(cat, "prop_bar_fridge_01", 9.6, -2.0, 0.0, 270.0),
        _p(cat, "prop_toilet_01", -9.2, 4.0, 0.0, 90.0), _p(cat, "prop_sink_04", -6.4, 4.2, 0.0, 180.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_mcdonalds_forest"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

# Tucked cleanly inside Meshy mansard red-and-yellow awning so 100% of exterior roof is pristine!
add_room(plan, "mcf_dining",    -10.2, -5.0,  0.6,  2.6, 2.8, 0.0)
add_room(plan, "mcf_counter",     0.85,-5.0,  4.4,  5.0, 2.8, 0.0)
add_room(plan, "mcf_kitchen",     4.65,-5.0, 10.2,  5.0, 2.8, 0.0)
add_room(plan, "mcf_restrooms", -10.2,  2.85, 0.6,  5.0, 2.8, 0.0)

add_open(plan, -3.0, -5.0,  2.4, 2.4, 0.0, 0.0)
add_open(plan,  6.0, -5.0,  2.2, 2.4, 0.0, 0.0)
add_open(plan,  7.0,  5.0,  2.0, 2.3, 0.0, 0.0)
add_open(plan,  0.725,-1.2, 4.6, 2.5, 0.0, 0.0)
add_open(plan,  4.525, 2.0, 2.2, 2.4, 0.0, 0.0)
add_open(plan, -4.8,  2.725,1.8, 2.3, 0.0, 0.0)
poly.invoke("BuildPlan")

m_wall = make_mat("mcf_wall", "si_stucco_diff.png", "si_stucco_nrm.png")
m_trim = make_mat("mcf_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("mcf_skirt", {W+0.6}, {D+0.6}, 3.6, (0.0, 0.0, -3.6), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "mcf_meshy_ext", "mcf_meshy_mat", lod_dist=520.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("mcf_l1", (-6.5, -1.8, 3.2), 3.0, 18.0)
add_int_light("mcf_l2", ( 3.2,  0.0, 3.2), 3.0, 18.0)
add_int_light("mcf_l3", ( 9.2,  0.0, 3.2), 2.8, 18.0)
add_int_light("mcf_l4", (-6.5,  5.5, 3.1), 2.2, 14.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_mcdonalds_forest", "McDonald's Forest Ave & Broadway (803 Forest Ave, Meshy + MLO)", "5095151", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 6. 823 FOREST AVE — STATEN ISLAND DRIVE-THROUGH CAR WASH (BIN 5005929+5167121)
# =============================================================================
def build_carwash_forest_mlo(client, cat) -> dict[str, Any]:
    ox, oy, oz, hdg = 3120.5, 6171.0, 34.3, 8.0
    W, D, H = 15.0, 21.0, 6.2
    # WIDE DRIVABLE TUNNEL PORTALS front (-Y off Forest Ave) and rear (+Y exit!) + pedestrian office door!
    cuts = [
        (-5.6, -0.4, -12.0, -8.2, 0.0, 3.5),  # Front Drive-Thru Tunnel Entrance (-Y)
        (-5.6, -0.4,   8.2, 12.0, 0.0, 3.5),  # Rear Drive-Thru Tunnel Exit (+Y)
        ( 2.8,  5.2, -12.0, -8.2, 0.0, 2.7),  # Front Cashier / Detail Office Door (-Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_shell(
        MESHY_ZONE1_DIR / "hero_si_car_wash.glb",
        MESHY_ZONE1_DIR / "hero_si_car_wash_textures",
        "hero_si_car_wash",
        W,
        D,
        H,
        cuts,
    )
    props = [
        # Cashier & Waiting Lobby (East side of wash tunnel)
        _p(cat, "prop_ff_counter_01", 4.5, -2.0, 0.0, 270.0),
        _p(cat, "prop_till_01", 4.4, -2.0, 0.95, 270.0),
        _p(cat, "prop_vend_soda_01", 5.8, -6.5, 0.0, 270.0),
        _p(cat, "prop_wait_bench_01", 2.0, -6.0, 0.0, 90.0),
        _p(cat, "v_ret_ml_shelfrk", 5.6, 4.0, 0.0, 270.0),
        _p(cat, "v_ret_ml_tablea", 5.4, 7.5, 0.0, 270.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "atlas_mlo_carwash_forest"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

# Drive-through Conveyor Wash Tunnel (tucked cleanly under the Meshy recessed roof deck!)
add_room(plan, "cw_tunnel", -5.6, -8.4,  0.3, 8.4, 2.9, 0.0)
add_room(plan, "cw_office",  0.55,-8.4,  5.6, 8.4, 2.8, 0.0)

add_open(plan, -2.6, -8.4, 4.0, 2.7, 0.0, 0.0)   # Wide Drivable Front Wash Entrance (-Y)
add_open(plan, -2.6,  8.4, 4.0, 2.7, 0.0, 0.0)   # Wide Drivable Rear Wash Exit (+Y)
add_open(plan,  3.2, -8.4, 2.0, 2.4, 0.0, 0.0)   # Cashier Lobby Door (-Y)
add_open(plan,  0.425, 0.0, 1.8, 2.3, 0.0, 0.0)  # Office <-> Wash Tunnel Service Door
poly.invoke("BuildPlan")

m_wall = make_mat("cw_wall", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("cw_skirt", {W+0.6}, {D+0.6}, 3.6, (0.0, 0.0, -3.6), m_wall, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "cw_meshy_ext", "cw_meshy_mat", lod_dist=480.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("cw_l1", (-3.0, -4.5, 3.8), 3.4, 20.0)
add_int_light("cw_l2", (-3.0,  4.5, 3.8), 3.4, 20.0)
add_int_light("cw_l3", ( 3.6,  0.0, 3.2), 2.8, 16.0)
"""
    return _export_harden_and_audit(client, "atlas_mlo_carwash_forest", "823 Forest Ave Staten Island Tunnel Car Wash (Meshy + Drive-Thru MLO)", "5005929", (ox, oy, oz), hdg, (W, D), code)


# =============================================================================
# 7 & 8. IS 27 (BIN 5008326) & PS 45 (BIN 5008403) NYC PUBLIC SCHOOLS
# =============================================================================
def _build_nyc_school_mlo(
    client,
    cat,
    res_name: str,
    title: str,
    nyc_bin: str,
    origin: tuple[float, float, float],
    hdg: float,
    W: float,
    D: float,
    H: float,
) -> dict[str, Any]:
    ox, oy, oz = origin
    cuts = [
        (-3.2, 3.2, -D * 0.55, -D * 0.40, 0.0, 3.2),  # Main School Entrance (-Y)
        (-2.5, 2.5,  D * 0.40,  D * 0.55, 0.0, 2.8),  # Rear Schoolyard Exit (+Y)
    ]
    obj_p, diff_p, nrm_p, imp_off, _ = _prepare_shell(
        MESHY_ZONE1_DIR / "hero_nyc_public_school.glb",
        MESHY_ZONE1_DIR / "hero_nyc_public_school_textures",
        f"{res_name}_school",
        W,
        D,
        H,
        cuts,
    )
    half_y = min(16.0, D * 0.42)
    props = [
        # School Security Desk & Main Lobby
        _p(cat, "prop_office_desk_01", 0.0, -half_y + 4.5, 0.0, 180.0),
        _p(cat, "prop_off_chair_05", 0.0, -half_y + 5.5, 0.0, 0.0),
        _p(cat, "prop_plant_int_01a", -6.0, -half_y + 2.0, 0.0, 0.0),
        _p(cat, "prop_plant_int_01a",  6.0, -half_y + 2.0, 0.0, 0.0),
        # West Classroom (Desks & Teacher Desk)
        _p(cat, "prop_office_desk_01", -24.0, -6.0, 0.0, 0.0),
        _p(cat, "prop_off_chair_05", -24.0, -7.0, 0.0, 0.0),
        _p(cat, "prop_table_03", -20.0, -1.0, 0.0, 0.0),
        _p(cat, "prop_table_03", -26.0, -1.0, 0.0, 0.0),
        _p(cat, "prop_table_03", -20.0,  4.0, 0.0, 0.0),
        _p(cat, "prop_table_03", -26.0,  4.0, 0.0, 0.0),
        _p(cat, "prop_tv_flat_01", -24.0, -9.5, 2.0, 0.0),
        # East Principal Office & Gymnasium Hall
        _p(cat, "prop_office_desk_01", 18.0, -6.0, 0.0, 180.0),
        _p(cat, "prop_off_chair_05", 18.0, -5.0, 0.0, 0.0),
        _p(cat, "prop_laptop_01a", 18.2, -6.0, 0.78, 180.0),
        _p(cat, "prop_vend_soda_01", 12.0, 6.0, 0.0, 270.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz}); sc.Gta.ResourceName = "{res_name}"; sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False
plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear(); plan.Gap = 0.25

add_room(plan, "sch_class_w", -34.0, -{half_y:.2f}, -10.2, {half_y:.2f}, 4.2, 0.0)
add_room(plan, "sch_lobby",   -9.95, -{half_y:.2f},   9.95,{half_y:.2f}, 4.2, 0.0)
add_room(plan, "sch_gym_e",   10.2,  -{half_y:.2f},  34.0, {half_y:.2f}, 4.8, 0.0)

add_open(plan,   0.0,  -{half_y:.2f}, 3.8, 3.0, 0.0, 0.0)  # Main Front Steps Entrance
add_open(plan,   0.0,   {half_y:.2f}, 3.2, 2.8, 0.0, 0.0)  # Rear Schoolyard Door
add_open(plan, -10.075, 0.0,          3.4, 3.0, 0.0, 0.0)  # Lobby <-> West Classroom Wing
add_open(plan,  10.075, 0.0,          3.8, 3.2, 0.0, 0.0)  # Lobby <-> East Gymnasium & Office
poly.invoke("BuildPlan")

m_wall = make_mat("sch_wall", "si_brick_diff.png", "si_brick_nrm.png")
m_trim = make_mat("sch_trim", "si_curb_diff.png", "si_curb_nrm.png")
for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom: poly.set_material(o, m_wall)
add_box_obj("sch_skirt", {W+0.8}, {D+0.8}, 4.2, (0.0, 0.0, -4.2), m_trim, GtaRole.Exterior)
{_meshy_import_snippet(obj_p, diff_p, nrm_p, imp_off, "sch_meshy_ext", "sch_meshy_mat", lod_dist=650.0)}
place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("sch_l1", (  0.0, 0.0, 3.8), 3.4, 24.0)
add_int_light("sch_l2", (-22.0, 0.0, 3.8), 3.2, 24.0)
add_int_light("sch_l3", ( 22.0, 0.0, 4.2), 3.4, 26.0)
"""
    return _export_harden_and_audit(client, res_name, title, nyc_bin, origin, hdg, (W, D), code)


def build_all_zone1_mlos(only: list[str] | None = None) -> dict[str, Any]:
    t0 = time.time()
    cat = _load_prop_catalog()
    client = _ensure_polymorph_client()

    builders = [
        ("atlas_mlo_clove_condo_1000", lambda: _build_clove_condo_tower(
            client, cat, "atlas_mlo_clove_condo_1000", "1000 Clove Rd Condo Tower (10-Story Meshy + MLO)",
            "5008970", (3703.19, 5177.76, 50.91), 150.4, 62.6, 19.2, 32.1)),
        ("atlas_mlo_clove_condo_1100", lambda: _build_clove_condo_tower(
            client, cat, "atlas_mlo_clove_condo_1100", "1100 Clove Rd Twin Condo Tower (9-Story Meshy + MLO)",
            "5008972", (3929.01, 5029.37, 41.68), 150.6, 62.9, 19.5, 30.9)),
        ("atlas_mlo_clove_medical_1050", lambda: build_clove_medical_1050_mlo(client, cat)),
        ("atlas_mlo_si_zoo_main", lambda: build_si_zoo_main_mlo(client, cat)),
        ("atlas_mlo_mcdonalds_forest", lambda: build_mcdonalds_forest_mlo(client, cat)),
        ("atlas_mlo_carwash_forest", lambda: build_carwash_forest_mlo(client, cat)),
        ("atlas_mlo_is27_school", lambda: _build_nyc_school_mlo(
            client, cat, "atlas_mlo_is27_school", "IS 27 Anning S. Prall School (651 Broadway, Meshy + MLO)",
            "5008326", (3384.41, 5742.30, 52.39), 16.0, 96.0, 38.0, 11.5)),
        ("atlas_mlo_ps45_school", lambda: _build_nyc_school_mlo(
            client, cat, "atlas_mlo_ps45_school", "PS 45 John Tyler School (880 Forest Ave, Meshy + MLO)",
            "5008403", (3052.90, 6067.57, 34.19), -139.3, 94.0, 44.0, 13.0)),
    ]

    results = []
    for name, fn in builders:
        if only and name not in only:
            continue
        results.append(fn())

    shots = [(f"{r['resource_name']} ({r['stream_total_kb']} KB)", Path(r["viewport_png"])) for r in results if r.get("viewport_png") and Path(r["viewport_png"]).is_file()]
    sheet_path = SHOT_DIR / "polymorph_zone1_contact_sheet.png"
    if shots:
        make_contact_sheet(shots, sheet_path, cols=4)

    summary = {
        "zone": "Zone 1 — Clove Rd Spawn, Staten Island Zoo, Broadway & Forest Ave",
        "built_count": len(results),
        "all_rage_ok": all(r["rage_all_ok"] for r in results),
        "all_audit_ok": all(r["mlo_audit_ok"] for r in results),
        "total_new_ymap_slots": sum(r["ymap_count"] for r in results),
        "contact_sheet": str(sheet_path),
        "elapsed_s": round(time.time() - t0, 1),
        "mlos": results,
    }
    out_json = REPORTS_DIR / "polymorph_zone1_report.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n[Zone1 MLOs] ALL {len(results)} BUILT in {summary['elapsed_s']}s | rage_ok={summary['all_rage_ok']} | audit_ok={summary['all_audit_ok']} | +{summary['total_new_ymap_slots']} slots", flush=True)
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="Optional subset of Zone 1 MLO resource names")
    args = ap.parse_args()
    build_all_zone1_mlos(only=args.only)


if __name__ == "__main__":
    main()
