"""Project Atlas — Polymorph v2.2.2 Real-Floorplan MLO & Meshy Hero Monument Compiler.

Drives live Polymorph v2.2.2 (`127.0.0.1:7820`) via its official Python SDK to build,
save editable `.mmx` projects (`projects/polymorph/`), capture viewport screenshots,
export native FiveM MLO resources (`resources/[atlas]/atlas_mlo_*`), apply post-export
RAGE hardening (`harden_mlo_ytyp_and_milo` + `patch_exterior_collision_ymap`), and
validate 100% of binaries via Rust `rage-cli`.

Builds 7 real-floorplan / Meshy Staten Island landmarks:
  1. `atlas_mlo_si_bodega`       — 2-Story NYC Corner Bodega + Upstairs 1BR Apt (BIN 5016999, Victory Blvd)
  2. `atlas_mlo_si_highranch`    — 1960s Staten Island Split-Level High-Ranch w/ Garage (BIN 5017010)
  3. `atlas_mlo_si_duplex`       — Semi-Attached 2-Family Brick/Vinyl Duplex (BIN 5016881)
  4. `atlas_mlo_si_nycha_proto`  — Standardized NYCHA Staten Island Brick Slab Prototype (BIN 5017005)
  5. `atlas_mlo_nypd_120`        — NYPD 120th Precinct Stationhouse (BIN 5106476, 78 Richmond Terr, 1922)
  6. `atlas_mlo_fdny_e155`       — FDNY Engine 155 / Ladder 78 Firehouse (BIN 5002472, 14 Brighton Ave, 1930)
  7. `atlas_mlo_si_911_postcards`— Staten Island 9/11 Postcards Memorial (Meshy 2K PBR + Polymorph Plaza)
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
import pymateria
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
import trimesh

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import RAGE_EXE, validate_rsc7_with_rage
from atlas_foundation.kits.mesh_kit_core import make_contact_sheet

# Official Polymorph v2.2.2 SDK + read-only verified utilities/assets in staten-island-fivem
POLYMORPH_SDK_DIR = Path(r"C:\Users\Shadow\AppData\Local\Programs\Polymorph\python")
SI_FIVEM_ROOT = Path(r"C:\Users\Shadow\staten-island-fivem")
CC0_PNG_DIR = SI_FIVEM_ROOT / "build" / "shared_textures" / "png"
PROP_CATALOG_PATH = SI_FIVEM_ROOT / "reports" / "landmarks" / "verified_gta_props_catalog.json"
MESHY_POSTCARDS_GLB = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_landmarks\si_911_postcards\si_911_postcards.glb")

PROJ_DIR = REPO_ROOT / "atlas_foundation" / "kits" / "polymorph_projects"
SHOT_DIR = REPORTS_DIR / "renders" / "polymorph_mlos"
WORK_DIR = REPO_ROOT / "build" / "atlas-foundation" / "polymorph_work"

for _d in (PROJ_DIR, SHOT_DIR, WORK_DIR):
    _d.mkdir(parents=True, exist_ok=True)

if str(POLYMORPH_SDK_DIR) not in sys.path:
    sys.path.insert(0, str(POLYMORPH_SDK_DIR))
if str(SI_FIVEM_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(SI_FIVEM_ROOT / "scripts"))


def _ensure_polymorph_client():
    import polymorph as pm

    try:
        c = pm.connect()
        c.run("import poly; _ = len(poly.objects())")
        return c
    except Exception:
        subprocess.Popen(
            [r"C:\Users\Shadow\AppData\Local\Programs\Polymorph\Polymorph.exe"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(25):
            time.sleep(1.5)
            try:
                c = pm.connect()
                c.run("import poly; _ = len(poly.objects())")
                return c
            except Exception:
                pass
    raise RuntimeError("Could not connect to Polymorph v2.2.2 JSON-RPC on 127.0.0.1:7820")


def _load_prop_catalog() -> dict[str, dict[str, Any]]:
    raw = json.loads(PROP_CATALOG_PATH.read_text(encoding="utf-8"))
    by_name: dict[str, dict[str, Any]] = {}
    for items in raw.get("categories", {}).values():
        for it in items:
            by_name[it["name"]] = it
    return by_name


def _p(cat: dict[str, dict[str, Any]], arch: str, x: float, y: float, fz: float, yaw: float = 0.0, dz: float = 0.0) -> dict[str, Any]:
    if arch not in cat:
        raise KeyError(f"Prop '{arch}' not in verified GTA V catalog!")
    meta = cat[arch]
    return {
        "arch": arch,
        "x": round(float(x), 3),
        "y": round(float(y), 3),
        "z": round(float(fz) + float(meta["z_floor_offset"]) + float(dz), 3),
        "yaw": round(float(yaw), 2),
        "size": [round(float(v), 3) for v in meta["size"]],
    }


def _common_poly_helpers_code() -> str:
    """Shared IronPython helper functions injected into each Polymorph build script."""
    return f"""
import poly, clr, json, math, System
clr.AddReference("MoloMax.Core")
from MoloMax.Core.Tools import PlanRoom, PlanOpening
from MoloMax.Core.Scenes import GtaObjectType, GtaRole
from System.Numerics import Vector3, Quaternion

CC0 = r"{CC0_PNG_DIR}"

def make_mat(name, diff_file, nrm_file=None):
    m = poly.new_material(name, CC0 + "\\\\" + diff_file, "normal_spec")
    if nrm_file:
        m.BumpTexture = CC0 + "\\\\" + nrm_file
    return m

def add_room(plan, name, x0, y0, x1, y1, h, fz=0.0):
    r = PlanRoom()
    r.Name = name; r.X0 = float(x0); r.Y0 = float(y0); r.X1 = float(x1); r.Y1 = float(y1)
    r.Height = float(h); r.FloorZ = float(fz)
    plan.Rooms.Add(r)

def add_open(plan, x, y, w, h, sill=0.0, fz=0.0):
    op = PlanOpening()
    op.X = float(x); op.Y = float(y); op.Width = float(w); op.Height = float(h)
    op.Sill = float(sill); op.FloorZ = float(fz)
    plan.Openings.Add(op)

def add_box_obj(name, w, l, h, pos, mat, role=GtaRole.Exterior, no_col=False):
    o = poly.add(name, poly.Primitives.Box(float(w), float(l), float(h)), pos)
    o.Gta.Role = role
    o.Gta.NoAutoCollision = bool(no_col)
    if mat is not None:
        poly.set_material(o, mat)
    return o

def add_win_col(name, w, l, h, pos):
    c = poly.add(name, poly.Primitives.Box(float(w), float(l), float(h)), pos)
    c.GtaType = GtaObjectType.Collision
    c.Gta.Role = GtaRole.Exterior
    return c

def build_wedge_ramp(x0, y0, z0, x1, y1, z1, width):
    dx, dy = x1 - x0, y1 - y0
    L = max(0.01, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    hw = width * 0.5
    rx, ry = uy * hw, -ux * hw
    m = poly.PolyMesh()
    pts = [
        (x0 - rx, y0 - ry, z0), (x0 + rx, y0 + ry, z0),
        (x1 + rx, y1 + ry, z0), (x1 - rx, y1 - ry, z0),
        (x1 + rx, y1 + ry, z1), (x1 - rx, y1 - ry, z1),
    ]
    for px, py, pz in pts:
        m.AddVertex(Vector3(float(px), float(py), float(pz)))
    for tri in ([0,1,4],[0,4,5],[2,3,5],[2,5,4],[0,3,2],[0,2,1],[1,2,4],[0,5,3]):
        m.AddFace(System.Array[System.Int32](tri), 0, 0)
    return m

def add_smooth_stair(prefix, x0, y0, z0, x1, y1, z1, width, mat_step, mat_rail, role=GtaRole.Shell, n_steps=16):
    rm = build_wedge_ramp(x0, y0, z0, x1, y1, z1, width)
    ro = poly.add(prefix + "_ramp", rm, (0.0, 0.0, 0.0))
    ro.Gta.Role = role
    ro.Gta.NoAutoCollision = False
    poly.set_material(ro, mat_step)
    dx, dy = x1 - x0, y1 - y0
    L = max(0.01, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    dz = z1 - z0
    for k in range(n_steps):
        f0 = (k + 0.5) / float(n_steps)
        sh = max(0.08, (k + 0.90) * (dz / float(n_steps)))
        sx = x0 + dx * f0
        sy = y0 + dy * f0
        step_len = (L / float(n_steps)) + 0.02
        bw = width - 0.06 if abs(uy) >= abs(ux) else step_len
        bl = step_len if abs(uy) >= abs(ux) else width - 0.06
        add_box_obj(f"{{prefix}}_vis{{k+1:02d}}", bw, bl, sh, (sx, sy, z0), mat_rail, role=role, no_col=True)

def add_perforated_wall_y(prefix, y_pos, x0, x1, z0, z1, thick, holes, mat_wall, mat_trim=None):
    hs = sorted(holes, key=lambda h: h[0])
    cur_x = float(x0)
    idx = 0
    for hxc, hw, hzb, hzt in hs:
        hl = max(cur_x, float(hxc) - float(hw) * 0.5)
        hr = min(float(x1), float(hxc) + float(hw) * 0.5)
        if hl > cur_x + 0.05:
            add_box_obj(f"{{prefix}}_p{{idx}}", hl - cur_x, thick, z1 - z0, (0.5 * (cur_x + hl), y_pos, z0), mat_wall, GtaRole.Exterior)
            idx += 1
        if hzb > z0 + 0.05:
            add_box_obj(f"{{prefix}}_b{{idx}}", hr - hl, thick, hzb - z0, (0.5 * (hl + hr), y_pos, z0), mat_wall, GtaRole.Exterior)
        if z1 > hzt + 0.05:
            add_box_obj(f"{{prefix}}_t{{idx}}", hr - hl, thick, z1 - hzt, (0.5 * (hl + hr), y_pos, hzt), mat_wall, GtaRole.Exterior)
        if mat_trim is not None:
            add_box_obj(f"{{prefix}}_lh{{idx}}", (hr - hl) + 0.24, thick + 0.14, 0.16, (0.5 * (hl + hr), y_pos, hzt), mat_trim, GtaRole.Exterior)
            if hzb > z0 + 0.15:
                add_box_obj(f"{{prefix}}_ls{{idx}}", (hr - hl) + 0.24, thick + 0.16, 0.12, (0.5 * (hl + hr), y_pos, hzb - 0.12), mat_trim, GtaRole.Exterior)
        idx += 1
        cur_x = max(cur_x, hr)
    if float(x1) > cur_x + 0.05:
        add_box_obj(f"{{prefix}}_p{{idx}}", float(x1) - cur_x, thick, z1 - z0, (0.5 * (cur_x + float(x1)), y_pos, z0), mat_wall, GtaRole.Exterior)

def add_gable_prism(name, x0, x1, y0, y1, z_eave, ridge_h, mat_roof, ridge_along_y=True):
    m = poly.PolyMesh()
    zr = float(z_eave) + float(ridge_h)
    ze = float(z_eave)
    if ridge_along_y:
        xm = 0.5 * (float(x0) + float(x1))
        pts = [(x0,y0,ze),(x1,y0,ze),(xm,y0,zr),(x0,y1,ze),(x1,y1,ze),(xm,y1,zr)]
    else:
        ym = 0.5 * (float(y0) + float(y1))
        pts = [(x0,y0,ze),(x0,y1,ze),(x0,ym,zr),(x1,y0,ze),(x1,y1,ze),(x1,ym,zr)]
    for px, py, pz in pts:
        m.AddVertex(Vector3(float(px), float(py), float(pz)))
    for tri in ([0,1,2],[4,3,5],[1,4,5],[1,5,2],[3,0,2],[3,2,5],[0,3,4],[0,4,1]):
        m.AddFace(System.Array[System.Int32](tri), 0, 0)
    o = poly.add(name, m, (0.0, 0.0, 0.0))
    o.Gta.Role = GtaRole.Exterior
    poly.set_material(o, mat_roof)
    return o

def add_facade_windows_y(prefix, y_pos, xs, z0, w, h, mat_glass, mat_trim):
    for i, cx in enumerate(xs):
        add_box_obj(f"{{prefix}}_g{{i}}", w, 0.14, h, (cx, y_pos, z0), mat_glass, GtaRole.Exterior, no_col=True)
        add_box_obj(f"{{prefix}}_s{{i}}", w + 0.24, 0.26, 0.12, (cx, y_pos, z0 - 0.12), mat_trim, GtaRole.Exterior, no_col=True)
        add_box_obj(f"{{prefix}}_h{{i}}", w + 0.24, 0.24, 0.16, (cx, y_pos, z0 + h), mat_trim, GtaRole.Exterior, no_col=True)

def add_int_light(name, pos, intensity=2.1, rng=16.0, col=(1.0, 0.95, 0.86)):
    lt = poly.add_light("point", pos)
    lt.Name = name
    lt.Gta.Light.Intensity = float(intensity)
    lt.Gta.Light.Range = float(rng)
    lt.Gta.Light.Colour = Vector3(float(col[0]), float(col[1]), float(col[2]))
    lt.Gta.Light.InteriorOnly = True

def place_props(prop_specs):
    for idx, ps in enumerate(prop_specs):
        sx, sy, sz = ps["size"]
        o = poly.add(f"prop_{{idx:03d}}_{{ps['arch']}}", poly.Primitives.Box(max(0.2, sx), max(0.2, sy), max(0.2, sz)), (ps["x"], ps["y"], ps["z"]))
        o.Gta.Role = GtaRole.Prop
        o.Gta.GameArchetype = ps["arch"]
        rad = math.radians(float(ps["yaw"]))
        o.Rotation = Quaternion.CreateFromAxisAngle(Vector3.UnitZ, float(rad))
"""


def _export_and_harden_polymorph_mlo(
    client,
    res_name: str,
    title: str,
    nyc_bin: str,
    origin_fivem: tuple[float, float, float],
    heading_deg: float,
    footprint_wh: tuple[float, float],
    build_code: str,
    is_mlo: bool = True,
) -> dict[str, Any]:
    from landmark_mesh_utils import (
        capture_polymorph_screenshot,
        harden_mlo_ytyp_and_milo,
        patch_exterior_collision_ymap,
    )

    t0 = time.time()
    print(f"\n[Polymorph] Building {res_name} ({title})...", flush=True)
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

    chk = client.check()
    client.fix_all()

    res_dir = ATLAS_RESOURCES_DIR / res_name
    if res_dir.exists():
        shutil.rmtree(res_dir)
    exp = client.export(str(ATLAS_RESOURCES_DIR))
    if exp.get("errors"):
        raise RuntimeError(f"Polymorph export errors for {res_name}: {exp['errors']}")

    # Clean up optional *_xml debug folder if Polymorph created one
    xml_dbg = ATLAS_RESOURCES_DIR / f"{res_name}_xml"
    if xml_dbg.exists():
        shutil.rmtree(xml_dbg)

    col_patch = patch_exterior_collision_ymap(res_dir, res_name, RAGE_EXE)
    mlo_patch = harden_mlo_ytyp_and_milo(res_dir, res_name, RAGE_EXE) if is_mlo else {"ytyp_hardened": False, "milo_hardened": False}

    # Validate EVERY exported binary with Rust rage-cli!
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
        "is_mlo": is_mlo,
        "mmx_path": str(mmx_path),
        "viewport_png": str(shot_path) if shot_ok else "",
        "stream_total_kb": total_kb,
        "ymap_count": ymap_count,
        "rage_checked": rage_checked,
        "rage_all_ok": len(rage_failures) == 0,
        "rage_failures": rage_failures,
        "col_patch": col_patch,
        "mlo_patch": mlo_patch,
        "check_warnings": len(chk.get("warnings", [])) if isinstance(chk, dict) else 0,
        "elapsed_s": round(time.time() - t0, 1),
    }
    print(f"  DONE {res_name}: {total_kb} KB | {rage_checked} binaries rage_ok={info['rage_all_ok']} | ymaps={ymap_count} | {info['elapsed_s']}s", flush=True)
    return info


# =============================================================================
# 1. REAL-FLOORPLAN NYC 2-STORY CORNER BODEGA + UPSTAIRS 1BR APARTMENT
# =============================================================================
def build_si_bodega_mlo(client, cat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ox, oy, oz = 3636.55, 4481.18, 63.95  # BIN 5016999 (Victory Blvd)
    hdg = -166.58
    props = [
        # Ground-floor Bodega / Deli (X=-4.2..+4.2, Y=-7.0..+2.5)
        _p(cat, "prop_ff_counter_01", -3.0, -2.5, 0.0, 90.0),
        _p(cat, "prop_ff_counter_02", -3.0,  0.0, 0.0, 90.0),
        _p(cat, "prop_bar_fridge_01", -3.6,  1.6, 0.0, 90.0),
        _p(cat, "prop_vend_soda_01",   3.6, -5.0, 0.0, 270.0),
        _p(cat, "prop_atm_01",         3.6, -6.1, 0.0, 270.0),
        _p(cat, "v_ret_247shelves01",  0.8, -4.0, 0.0, 0.0),
        _p(cat, "v_ret_247shelves02",  0.8, -1.5, 0.0, 0.0),
        _p(cat, "v_ret_247shelves03",  3.5, -2.0, 0.0, 270.0),
        _p(cat, "v_ret_247shelves04",  3.5,  0.8, 0.0, 270.0),
        _p(cat, "prop_tv_flat_01",    -3.8, -1.2, 2.3, 90.0),
        # Back stockroom & restroom
        _p(cat, "v_ret_fh_kitchtable",-2.2,  5.0, 0.0, 0.0),
        _p(cat, "v_ret_ml_shelfrk",   -3.5,  5.2, 0.0, 90.0),
        _p(cat, "prop_toilet_01",     -3.5,  3.4, 0.0, 90.0),
        _p(cat, "prop_sink_04",       -1.2,  3.4, 0.0, 180.0),
        # 2nd-floor 1BR Apartment (FloorZ=3.5m)
        _p(cat, "apa_mp_h_str_avunitl_01_b", -3.4, -3.5, 3.5, 90.0),
        _p(cat, "prop_tv_flat_02",    -3.5, -3.5, 4.3, 90.0),
        _p(cat, "prop_table_03",       0.2, -3.5, 3.5, 0.0),
        _p(cat, "v_res_m_dinechair",  -0.6, -3.5, 3.5, 90.0),
        _p(cat, "v_res_m_dinechair",   1.0, -3.5, 3.5, 270.0),
        _p(cat, "prop_plant_int_01a",  3.4, -6.2, 3.5, 0.0),
        _p(cat, "prop_office_desk_01",-2.6,  4.2, 3.5, 90.0),
        _p(cat, "v_corp_bk_chair3",   -1.8,  4.2, 3.5, 270.0),
        _p(cat, "v_res_mbath",         0.2,  5.5, 3.5, 0.0),
        _p(cat, "prop_sink_02",       -0.8,  3.4, 3.5, 0.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz})
sc.Gta.ResourceName = "atlas_mlo_si_bodega"
sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False

plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear()
plan.Gap = 0.25

# Ground Floor (FloorZ=0.0, H=3.5) + Full 2-Story East Stairwell Hall (H=6.6)
add_room(plan, "bd_deli_shop",   -4.2, -7.0,  1.8,  2.5, 3.5, 0.0)
add_room(plan, "bd_stockroom",   -4.2,  2.75, 1.8,  7.0, 3.5, 0.0)
add_room(plan, "bd_stairhall",    2.05,-7.0,  4.2,  7.0, 6.6, 0.0)   # Full 2-story stairwell atrium!
# Upper 2nd Floor Apartment (FloorZ=3.5, H=3.1)
add_room(plan, "bd_apt_living",  -4.2, -7.0,  1.8,  0.5, 3.1, 3.5)
add_room(plan, "bd_apt_bedroom", -4.2,  0.75, 1.8,  7.0, 3.1, 3.5)

# Exterior Street Doorways (South -Y facing Victory Blvd + Rear Alley Door)
add_open(plan, -1.2, -7.0,  2.2, 2.5, sill=0.0, fz=0.0)   # Main Deli Double Door
add_open(plan,  3.1, -7.0,  1.3, 2.4, sill=0.0, fz=0.0)   # Upstairs Apartment Street Entry
add_open(plan, -1.2,  7.0,  1.4, 2.4, sill=0.0, fz=0.0)   # Rear Delivery Exit
# Storefront Glazing & Upper Apartment Windows (glazed w/ glass collision below!)
add_open(plan, -3.2, -7.0,  1.4, 2.0, sill=0.6, fz=0.0)
add_open(plan, -1.2, -7.0,  3.2, 1.6, sill=0.9, fz=3.5)

# Interior Room-to-Room Portals (horizontally offset L1 vs L2 so BuildPlan cuts cleanly!)
add_open(plan, -1.2,  2.625, 1.8, 2.4, sill=0.0, fz=0.0)   # Deli -> Stockroom
add_open(plan,  1.925,-3.5,  1.8, 2.4, sill=0.0, fz=0.0)   # Deli <-> Stairhall L1
add_open(plan,  1.925, 4.8,  1.6, 2.4, sill=0.0, fz=3.5)   # Stairhall L2 Top Landing -> Apt Bedroom/Hall
add_open(plan, -1.2,  0.625, 1.8, 2.4, sill=0.0, fz=3.5)   # Apt Bedroom <-> Apt Living

poly.invoke("BuildPlan")

m_brick = make_mat("bd_brick", "si_brick_diff.png", "si_brick_nrm.png")
m_wall  = make_mat("bd_wall",  "si_stucco_diff.png", "si_stucco_nrm.png")
m_floor = make_mat("bd_floor", "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_awn   = make_mat("bd_awn",   "si_col_awning_red.png")
m_trim  = make_mat("bd_trim",  "si_curb_diff.png", "si_curb_nrm.png")
m_roof  = make_mat("bd_roof",  "si_asphalt_diff.png", "si_asphalt_nrm.png")

for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom:
        poly.set_material(o, m_wall)

# Smooth 21-deg staircase inside bd_stairhall (Y=-4.0 Z=0.0 -> Y=+3.6 Z=3.5m) + flush upper landing!
add_smooth_stair("bd_stair", 3.12, -4.0, 0.0, 3.12, 3.6, 3.5, 1.85, m_floor, m_trim, GtaRole.Shell, 16)
add_box_obj("bd_stair_land", 2.05, 3.3, 0.25, (3.12, 5.25, 3.25), m_floor, GtaRole.Shell, False)

# Exterior 2-Story Red-Brick Bodega Architecture (ALL 4 walls cleanly enclosed w/ exact door & window cutouts!)
m_glass = make_mat("bd_glass", "si_col_window_glass.png")
add_box_obj("bd_skirt",    8.8, 14.4, 3.55, (0.0, 0.0, -3.55), m_trim, GtaRole.Exterior)
add_box_obj("bd_ext_w",    0.35, 14.4, 7.6, (-4.38, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_box_obj("bd_ext_e",    0.35, 14.4, 7.6, ( 4.38, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_perforated_wall_y("bd_ext_s_l1", -7.18, -4.4, 4.4, 0.0, 3.5, 0.35, [(-3.2, 1.4, 0.6, 2.6), (-1.2, 2.2, 0.0, 2.5), (3.1, 1.3, 0.0, 2.4)], m_brick, m_trim)
add_perforated_wall_y("bd_ext_s_l2", -7.18, -4.4, 4.4, 3.5, 7.6, 0.35, [(-1.2, 3.2, 4.4, 6.0)], m_brick, m_trim)
add_perforated_wall_y("bd_ext_n",     7.18, -4.4, 4.4, 0.0, 7.6, 0.35, [(-1.2, 1.4, 0.0, 2.4)], m_brick, m_trim)
add_box_obj("bd_cornice",  9.1, 14.7, 0.45, (0.0, 0.0, 7.45), m_trim, GtaRole.Exterior)
add_box_obj("bd_roof_slab",8.7, 14.3, 0.30, (0.0, 0.0, 6.95), m_roof, GtaRole.Exterior)
add_box_obj("bd_awning",   6.6, 1.45, 0.38, (-0.8, -7.85, 3.05), m_awn, GtaRole.Exterior)
add_facade_windows_y("bd_fw_s2", -7.32, [2.8], 4.4, 1.15, 1.6, m_glass, m_trim)

# Glass window barriers so camera never pops out
add_win_col("bd_win_c1", 1.6, 0.2, 2.2, (-3.2, -7.0, 0.6))
add_win_col("bd_win_c2", 3.4, 0.2, 1.8, (-1.2, -7.0, 4.4))

place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("bd_lt_shop1", (-1.2, -3.5, 3.1), 2.4, 14.0)
add_int_light("bd_lt_shop2", (-1.2,  0.5, 3.1), 2.2, 14.0)
add_int_light("bd_lt_stock", (-1.2,  5.0, 3.1), 1.8, 12.0)
add_int_light("bd_lt_stair", ( 3.1,  0.5, 5.8), 2.0, 14.0)
add_int_light("bd_lt_apt1",  (-1.2, -3.2, 6.2), 2.2, 14.0)
add_int_light("bd_lt_apt2",  (-1.2,  4.0, 6.2), 2.0, 14.0)
print("Built Bodega MLO objects:", len(poly.objects()))
"""
    return _export_and_harden_polymorph_mlo(client, "atlas_mlo_si_bodega", "2-Story NYC Corner Bodega + Upstairs 1BR Apt", "5016999", (ox, oy, oz), hdg, (8.8, 14.5), code)


# =============================================================================
# 2. REAL-FLOORPLAN STATEN ISLAND SPLIT-LEVEL HIGH-RANCH HOUSE W/ GARAGE
# =============================================================================
def build_si_highranch_mlo(client, cat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ox, oy, oz = 3810.15, 4456.22, 58.25  # BIN 5017010 (Castleton Corners)
    hdg = 114.66
    props = [
        # Lower Level: Garage + Family Den + Half Bath
        _p(cat, "v_ret_ml_shelfrk",  -4.4,  0.2, 0.0, 90.0),
        _p(cat, "prop_bar_fridge_01",-4.3,  4.2, 0.0, 90.0),
        _p(cat, "prop_tv_flat_02",   -2.5,  5.1, 1.3, 180.0),
        _p(cat, "prop_table_02",     -2.2,  3.2, 0.0, 0.0),
        _p(cat, "v_res_m_dinechair", -3.0,  3.2, 0.0, 90.0),
        _p(cat, "v_res_m_dinechair", -1.4,  3.2, 0.0, 270.0),
        _p(cat, "prop_toilet_02",     4.3,  4.5, 0.0, 270.0),
        _p(cat, "prop_sink_02",       2.6,  4.8, 0.0, 180.0),
        # Upper Level (FloorZ=2.9m): L-Shaped Living/Dining + Kitchen + Master Bed/Bath
        _p(cat, "apa_mp_h_str_avunitl_01_b", -4.3, -2.5, 2.9, 90.0),
        _p(cat, "prop_tv_flat_01",   -4.4, -2.5, 3.7, 90.0),
        _p(cat, "prop_chateau_table_01", 0.2, -3.0, 2.9, 0.0),
        _p(cat, "v_res_m_dinechair", -0.8, -3.0, 2.9, 90.0),
        _p(cat, "v_res_m_dinechair",  1.2, -3.0, 2.9, 270.0),
        _p(cat, "prop_plant_int_02a",-4.3, -4.8, 2.9, 0.0),
        _p(cat, "prop_ff_counter_01",-3.5,  4.5, 2.9, 180.0),
        _p(cat, "prop_ff_sink_02",   -1.5,  4.6, 2.9, 180.0),
        _p(cat, "v_ret_fh_kitchtable",-2.5, 2.6, 2.9, 0.0),
        _p(cat, "prop_office_desk_01", 3.2, 4.2, 2.9, 180.0),
        _p(cat, "v_corp_bk_chair3",    3.2, 3.3, 2.9, 0.0),
        _p(cat, "v_res_mbath",         4.2, 1.5, 2.9, 270.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz})
sc.Gta.ResourceName = "atlas_mlo_si_highranch"
sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False

plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear()
plan.Gap = 0.25

# Ground Level (FloorZ=0.0, H=2.9) + Full 2-Story Entry Split-Level Foyer/Stairwell (H=5.9)
add_room(plan, "hr_garage",        -5.0, -5.5, -0.4,  1.2, 2.9, 0.0)
add_room(plan, "hr_den",           -5.0,  1.45, 1.8,  5.5, 2.9, 0.0)
add_room(plan, "hr_halfbath",       2.05, 1.45, 5.0,  5.5, 2.9, 0.0)
add_room(plan, "hr_foyer_stair",   -0.15,-5.5,  5.0,  1.2, 5.9, 0.0)   # 2-story split foyer!
# Upper Level (FloorZ=2.9, H=3.0)
add_room(plan, "hr_living_dining", -5.0, -5.5, -0.4,  0.4, 3.0, 2.9)
add_room(plan, "hr_kitchen",       -5.0,  0.65, 0.0,  5.5, 3.0, 2.9)
add_room(plan, "hr_master_bed",     0.25, 1.45, 5.0,  5.5, 3.0, 2.9)

# Exterior Portals (Drive-in 1-car Garage + Front Entry Door + Backyard Den Patio Door)
add_open(plan, -2.7, -5.5, 3.4, 2.4, sill=0.0, fz=0.0)  # Open 1-car Garage Bay!
add_open(plan,  1.4, -5.5, 1.5, 2.4, sill=0.0, fz=0.0)  # Front Entry Door
add_open(plan, -2.0,  5.5, 2.2, 2.3, sill=0.0, fz=0.0)  # Backyard Patio Slider
# Upper Picture Window (with glass col)
add_open(plan, -2.7, -5.5, 3.0, 1.5, sill=0.8, fz=2.9)

# Interior Room-to-Room Portals
add_open(plan, -0.275,-2.5, 1.4, 2.3, sill=0.0, fz=0.0)  # Garage -> Foyer
add_open(plan,  0.8,   1.325, 1.8, 2.3, sill=0.0, fz=0.0)# Foyer -> Lower Den
add_open(plan,  1.925, 3.5, 1.3, 2.3, sill=0.0, fz=0.0)  # Den -> Half Bath
add_open(plan, -0.275,-1.5, 2.2, 2.4, sill=0.0, fz=2.9)  # Foyer Upper Landing -> Upper Living/Dining
add_open(plan, -2.7,   0.525, 2.4, 2.4, sill=0.0, fz=2.9)# Living/Dining -> Kitchen
add_open(plan,  2.6,   1.325, 1.8, 2.4, sill=0.0, fz=2.9)# Foyer Upper Landing -> Master Bed

poly.invoke("BuildPlan")

m_brick  = make_mat("hr_brick",  "si_brick_diff.png", "si_brick_nrm.png")
m_siding = make_mat("hr_siding", "si_siding_diff.png", "si_siding_nrm.png")
m_wall   = make_mat("hr_wall",   "si_stucco_diff.png", "si_stucco_nrm.png")
m_floor  = make_mat("hr_floor",  "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_roof   = make_mat("hr_roof",   "si_roof_diff.png", "si_roof_nrm.png")
m_trim   = make_mat("hr_trim",   "si_col_trim_white.png")

for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom:
        poly.set_material(o, m_wall)

# Smooth split-level stair inside hr_foyer_stair (X=3.5, Y=-4.2 Z=0.0 -> Y=+0.5 Z=2.9m) + upper landing across X=0.0..4.8!
add_smooth_stair("hr_stair", 3.6, -4.4, 0.0, 3.6, 0.6, 2.9, 1.65, m_floor, m_trim, GtaRole.Shell, 14)
add_box_obj("hr_upper_land", 4.9, 2.1, 0.25, (2.4, -0.1, 2.65), m_floor, GtaRole.Shell, False)

# Exterior Staten Island High-Ranch Shell (ALL 4 walls enclosed w/ garage/door/window cutouts + true pitched gable roof!)
m_glass = make_mat("hr_glass", "si_col_window_glass.png")
add_box_obj("hr_skirt",   10.4, 11.4, 3.55, (0.0, 0.0, -3.55), m_floor, GtaRole.Exterior)
add_box_obj("hr_ext_w1",  0.35, 11.4, 3.0, (-5.18, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_box_obj("hr_ext_w2",  0.35, 11.4, 3.2, (-5.18, 0.0, 3.0), m_siding, GtaRole.Exterior)
add_box_obj("hr_ext_e1",  0.35, 11.4, 3.0, ( 5.18, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_box_obj("hr_ext_e2",  0.35, 11.4, 3.2, ( 5.18, 0.0, 3.0), m_siding, GtaRole.Exterior)
add_perforated_wall_y("hr_ext_s1", -5.68, -5.2, 5.2, 0.0, 3.0, 0.35, [(-2.7, 3.4, 0.0, 2.4), (1.4, 1.5, 0.0, 2.4)], m_brick, m_trim)
add_perforated_wall_y("hr_ext_s2", -5.68, -5.2, 5.2, 3.0, 6.2, 0.35, [(-2.7, 3.0, 3.7, 5.2)], m_siding, m_trim)
add_perforated_wall_y("hr_ext_n1",  5.68, -5.2, 5.2, 0.0, 3.0, 0.35, [(-2.0, 2.2, 0.0, 2.3)], m_brick, m_trim)
add_box_obj("hr_ext_n2",  10.4,  0.35, 3.2, (0.0,  5.68, 3.0), m_siding, GtaRole.Exterior)
add_facade_windows_y("hr_fw_s2", -5.82, [1.4, 3.4], 3.75, 1.2, 1.45, m_glass, m_trim)
add_box_obj("hr_fascia",  10.9, 11.9,  0.28, (0.0, 0.0, 6.08), m_trim, GtaRole.Exterior)
add_gable_prism("hr_roof_gable", -5.55, 5.55, -6.05, 6.05, 6.32, 2.25, m_roof, ridge_along_y=False)
add_win_col("hr_win_c1",  3.2,  0.2,  1.7, (-2.7, -5.5, 3.7))

place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("hr_lt_gar",   (-2.7, -2.2, 2.6), 2.0, 12.0)
add_int_light("hr_lt_foy",   ( 2.4, -2.2, 5.2), 2.2, 14.0)
add_int_light("hr_lt_den",   (-1.5,  3.5, 2.6), 2.0, 12.0)
add_int_light("hr_lt_liv",   (-2.7, -2.5, 5.4), 2.3, 14.0)
add_int_light("hr_lt_kit",   (-2.5,  3.2, 5.4), 2.2, 12.0)
add_int_light("hr_lt_bed",   ( 2.6,  3.5, 5.4), 2.0, 12.0)
print("Built High-Ranch MLO objects:", len(poly.objects()))
"""
    return _export_and_harden_polymorph_mlo(client, "atlas_mlo_si_highranch", "Staten Island Split-Level High-Ranch w/ Garage", "5017010", (ox, oy, oz), hdg, (10.2, 11.4), code)


# =============================================================================
# 3. REAL-FLOORPLAN SEMI-ATTACHED NYC 2-FAMILY BRICK/VINYL DUPLEX
# =============================================================================
def build_si_duplex_mlo(client, cat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ox, oy, oz = 3814.53, 4537.12, 54.60  # BIN 5016881 (Castleton Corners)
    hdg = -114.22
    props = [
        _p(cat, "apa_mp_h_str_avunitl_01_b", -3.4, -3.5, 0.0, 90.0),
        _p(cat, "prop_tv_flat_01",    -3.5, -3.5, 0.8, 90.0),
        _p(cat, "prop_plant_int_01a", -3.3, -6.0, 0.0, 0.0),
        _p(cat, "prop_table_01",      -1.2,  1.8, 0.0, 0.0),
        _p(cat, "v_res_m_dinechair",  -2.0,  1.8, 0.0, 90.0),
        _p(cat, "v_res_m_dinechair",  -0.4,  1.8, 0.0, 270.0),
        _p(cat, "prop_ff_counter_01", -2.5,  5.8, 0.0, 180.0),
        _p(cat, "prop_ff_sink_02",    -0.5,  5.9, 0.0, 180.0),
        _p(cat, "v_ret_fh_kitchtable",-2.2,  4.0, 0.0, 0.0),
        # Upper Level (FloorZ=3.1m)
        _p(cat, "prop_office_desk_01",-2.8, -3.8, 3.1, 90.0),
        _p(cat, "v_corp_bk_chair3",   -1.9, -3.8, 3.1, 270.0),
        _p(cat, "prop_tv_flat_02",    -3.5,  4.2, 4.3, 90.0),
        _p(cat, "prop_table_04",      -1.8,  4.2, 3.1, 0.0),
        _p(cat, "v_res_mbath",         0.4,  5.4, 3.1, 0.0),
        _p(cat, "prop_toilet_01",     -0.6,  3.2, 3.1, 0.0),
        _p(cat, "prop_sink_04",        0.8,  3.2, 3.1, 0.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz})
sc.Gta.ResourceName = "atlas_mlo_si_duplex"
sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False

plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear()
plan.Gap = 0.25

add_room(plan, "dx_parlor",       -4.0, -6.8,  1.6, -0.5, 3.1, 0.0)
add_room(plan, "dx_dining_kit",   -4.0, -0.25, 1.6,  6.8, 3.1, 0.0)
add_room(plan, "dx_stairhall",     1.85,-6.8,  4.0,  6.8, 6.2, 0.0)   # 2-story side stairhall!
add_room(plan, "dx_front_bed",    -4.0, -6.8,  1.6,  0.5, 3.1, 3.1)
add_room(plan, "dx_rear_bed_bath",-4.0,  0.75, 1.6,  6.8, 3.1, 3.1)

# Exterior Street Door + Rear Yard Door + Bay Windows
add_open(plan,  2.9, -6.8, 1.5, 2.4, sill=0.0, fz=0.0)   # Front Stoop Door
add_open(plan, -1.2,  6.8, 1.5, 2.4, sill=0.0, fz=0.0)   # Rear Yard Kitchen Door
add_open(plan, -1.2, -6.8, 2.2, 1.5, sill=0.8, fz=0.0)
add_open(plan, -1.2, -6.8, 2.2, 1.5, sill=0.8, fz=3.1)

# Interior Portals
add_open(plan,  1.725,-4.0, 2.0, 2.4, sill=0.0, fz=0.0)  # Stairhall L1 -> Parlor
add_open(plan, -1.2,  -0.375,2.4,2.4, sill=0.0, fz=0.0)  # Parlor -> Dining/Kitchen
add_open(plan,  1.725, 4.5, 1.6, 2.4, sill=0.0, fz=3.1)  # Stairhall L2 Landing -> Rear Bed
add_open(plan, -1.2,   0.625,1.8,2.4, sill=0.0, fz=3.1)  # Rear Bed -> Front Bed

poly.invoke("BuildPlan")

m_brick  = make_mat("dx_brick",  "si_brick_diff.png", "si_brick_nrm.png")
m_siding = make_mat("dx_siding", "si_siding_diff.png", "si_siding_nrm.png")
m_wall   = make_mat("dx_wall",   "si_stucco_diff.png", "si_stucco_nrm.png")
m_floor  = make_mat("dx_floor",  "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_roof   = make_mat("dx_roof",   "si_roof_diff.png", "si_roof_nrm.png")
m_trim   = make_mat("dx_trim",   "si_col_trim_white.png")

for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom:
        poly.set_material(o, m_wall)

add_smooth_stair("dx_stair", 2.92, -3.5, 0.0, 2.92, 3.2, 3.1, 1.85, m_floor, m_trim, GtaRole.Shell, 15)
add_box_obj("dx_stair_land", 2.05, 3.5, 0.25, (2.92, 4.95, 2.85), m_floor, GtaRole.Shell, False)

# Exterior Shell (ALL 4 walls cleanly enclosed w/ door & window cutouts + true pitched gable roof!)
m_glass = make_mat("dx_glass", "si_col_window_glass.png")
add_box_obj("dx_skirt",  8.4, 14.0, 3.55, (0.0, 0.0, -3.55), m_floor, GtaRole.Exterior)
add_box_obj("dx_ext_w1", 0.35, 14.0, 3.2, (-4.18, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_box_obj("dx_ext_w2", 0.35, 14.0, 3.3, (-4.18, 0.0, 3.2), m_siding, GtaRole.Exterior)
add_box_obj("dx_ext_e1", 0.35, 14.0, 3.2, ( 4.18, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_box_obj("dx_ext_e2", 0.35, 14.0, 3.3, ( 4.18, 0.0, 3.2), m_siding, GtaRole.Exterior)
add_perforated_wall_y("dx_ext_s1", -6.98, -4.2, 4.2, 0.0, 3.2, 0.35, [(-1.2, 2.2, 0.8, 2.3), (2.9, 1.5, 0.0, 2.4)], m_brick, m_trim)
add_perforated_wall_y("dx_ext_s2", -6.98, -4.2, 4.2, 3.2, 6.5, 0.35, [(-1.2, 2.2, 3.9, 5.4)], m_siding, m_trim)
add_perforated_wall_y("dx_ext_n1",  6.98, -4.2, 4.2, 0.0, 3.2, 0.35, [(-1.2, 1.5, 0.0, 2.4)], m_brick, m_trim)
add_box_obj("dx_ext_n2",  8.4, 0.35, 3.3, (0.0, 6.98, 3.2), m_siding, GtaRole.Exterior)
add_facade_windows_y("dx_fw_s2", -7.12, [2.7], 3.9, 1.15, 1.5, m_glass, m_trim)
add_gable_prism("dx_roof_gable", -4.55, 4.55, -7.35, 7.35, 6.45, 2.35, m_roof, ridge_along_y=True)
add_win_col("dx_win_c1", 2.4, 0.2, 1.7, (-1.2, -6.8, 0.8))
add_win_col("dx_win_c2", 2.4, 0.2, 1.7, (-1.2, -6.8, 3.9))

place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("dx_lt_par",  (-1.2, -3.6, 2.8), 2.1, 13.0)
add_int_light("dx_lt_din",  (-1.2,  3.2, 2.8), 2.1, 13.0)
add_int_light("dx_lt_str",  ( 2.9,  0.0, 5.6), 2.0, 14.0)
add_int_light("dx_lt_fb",   (-1.2, -3.2, 5.8), 2.0, 13.0)
add_int_light("dx_lt_rb",   (-1.2,  3.8, 5.8), 2.0, 13.0)
print("Built Duplex MLO objects:", len(poly.objects()))
"""
    return _export_and_harden_polymorph_mlo(client, "atlas_mlo_si_duplex", "Semi-Attached NYC 2-Family Brick/Vinyl Duplex", "5016881", (ox, oy, oz), hdg, (8.4, 14.0), code)


# =============================================================================
# 4. REAL-FLOORPLAN STANDARDIZED NYCHA STATEN ISLAND BRICK SLAB PROTOTYPE
# =============================================================================
def build_si_nycha_proto_mlo(client, cat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ox, oy, oz = 3722.10, 4507.60, 58.75  # BIN 5017005 (Victory Blvd showcase lot, outside Wave 1/2!)
    hdg = -81.60
    props = [
        # Central Lobby
        _p(cat, "prop_bench_01a",     -2.5, -1.0, 0.0, 90.0),
        _p(cat, "prop_bin_01a",        2.8, -4.5, 0.0, 0.0),
        _p(cat, "prop_plant_int_01a",  3.2,  0.5, 0.0, 0.0),
        _p(cat, "prop_news_disp_02a", -2.2, -5.2, 0.0, 0.0),
        # West 2BR Showcase Apartment
        _p(cat, "apa_mp_h_str_avunitl_01_b", -8.2, -3.2, 0.0, 90.0),
        _p(cat, "prop_tv_flat_01",    -8.3, -3.2, 0.8, 90.0),
        _p(cat, "prop_table_03",      -6.5, -0.5, 0.0, 0.0),
        _p(cat, "v_res_m_dinechair",  -7.3, -0.5, 0.0, 90.0),
        _p(cat, "prop_ff_counter_01", -7.5,  3.5, 0.0, 90.0),
        _p(cat, "prop_ff_sink_02",    -7.6,  5.2, 0.0, 90.0),
        _p(cat, "v_res_mbath",        -5.6,  5.5, 0.0, 0.0),
        # East 1BR Showcase Apartment
        _p(cat, "apa_mp_h_str_avunitl_01_b",  8.2, -3.2, 0.0, 270.0),
        _p(cat, "prop_tv_flat_02",     8.3, -3.2, 0.8, 270.0),
        _p(cat, "prop_office_desk_01", 6.8,  2.2, 0.0, 270.0),
        _p(cat, "v_corp_bk_chair3",    6.0,  2.2, 0.0, 90.0),
        _p(cat, "prop_ff_counter_02",  7.6,  5.0, 0.0, 270.0),
        _p(cat, "prop_toilet_01",      5.5,  5.5, 0.0, 0.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz})
sc.Gta.ResourceName = "atlas_mlo_si_nycha_proto"
sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False

plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear()
plan.Gap = 0.25

# Standardized NYCHA Double-Loaded Wing Plan (18.0m x 14.0m)
add_room(plan, "ny_vestibule",      -3.0, -6.8,  3.0, -3.5, 3.2, 0.0)
add_room(plan, "ny_elevator_lobby", -4.4, -3.25, 4.4,  2.0, 3.2, 0.0)
add_room(plan, "ny_rear_corridor",  -4.4,  2.25, 4.4,  6.8, 3.2, 0.0)
add_room(plan, "ny_apt_west_2br",   -8.8, -6.8, -4.65, 6.8, 3.2, 0.0)
add_room(plan, "ny_apt_east_1br",    4.65,-6.8,  8.8,  6.8, 3.2, 0.0)

# Exterior Portals (Main Street Entry + Rear Courtyard Entry)
add_open(plan,  0.0, -6.8, 2.4, 2.5, sill=0.0, fz=0.0)
add_open(plan,  0.0,  6.8, 2.2, 2.5, sill=0.0, fz=0.0)
# Interior Portals
add_open(plan,  0.0, -3.375, 2.4, 2.5, sill=0.0, fz=0.0)  # Vestibule -> Lobby
add_open(plan,  0.0,  2.125, 2.4, 2.5, sill=0.0, fz=0.0)  # Lobby -> Rear Hall
add_open(plan, -4.525,-0.5,  1.5, 2.4, sill=0.0, fz=0.0)  # Lobby -> Apt West 2BR
add_open(plan,  4.525,-0.5,  1.5, 2.4, sill=0.0, fz=0.0)  # Lobby -> Apt East 1BR

poly.invoke("BuildPlan")

m_brick = make_mat("ny_brick", "si_brick_diff.png", "si_brick_nrm.png")
m_wall  = make_mat("ny_wall",  "si_stucco_diff.png", "si_stucco_nrm.png")
m_floor = make_mat("ny_floor", "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_trim  = make_mat("ny_trim",  "si_curb_diff.png", "si_curb_nrm.png")
m_roof  = make_mat("ny_roof",  "si_asphalt_diff.png", "si_asphalt_nrm.png")

for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom:
        poly.set_material(o, m_wall)

# Classic 4-Story NYCHA Red-Brick Envelope (ALL 4 walls enclosed w/ exact doorway cutouts + regular window bays!)
m_glass = make_mat("ny_glass", "si_col_window_glass.png")
add_box_obj("ny_skirt",    18.0, 14.0, 3.55, (0.0, 0.0, -3.55), m_trim, GtaRole.Exterior)
add_box_obj("ny_ext_w",    0.35, 14.0, 3.5, (-8.98, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_box_obj("ny_ext_e",    0.35, 14.0, 3.5, ( 8.98, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_perforated_wall_y("ny_ext_s1", -6.98, -9.0, 9.0, 0.0, 3.5, 0.35, [(0.0, 2.4, 0.0, 2.5)], m_brick, m_trim)
add_perforated_wall_y("ny_ext_n1",  6.98, -9.0, 9.0, 0.0, 3.5, 0.35, [(0.0, 2.2, 0.0, 2.5)], m_brick, m_trim)
add_box_obj("ny_upper",    18.0, 14.0, 9.60, (0.0, 0.0, 3.40), m_brick, GtaRole.Exterior)
for fl_z in (1.0, 4.4, 7.4, 10.4):
    xs_w = [-7.2, -4.8, 4.8, 7.2] if fl_z < 2.0 else [-7.2, -4.8, -2.0, 2.0, 4.8, 7.2]
    add_facade_windows_y(f"ny_ws_{{int(fl_z)}}", -7.12, xs_w, fl_z, 1.35, 1.55, m_glass, m_trim)
    add_facade_windows_y(f"ny_wn_{{int(fl_z)}}",  7.12, xs_w, fl_z, 1.35, 1.55, m_glass, m_trim)
add_box_obj("ny_coping",   18.3, 14.3, 0.40, (0.0, 0.0, 12.90), m_trim, GtaRole.Exterior)
add_box_obj("ny_bulkhead",  5.0,  4.2, 2.80, (0.0, 0.0, 13.00), m_brick, GtaRole.Exterior)
add_box_obj("ny_canopy",    4.6,  1.8, 0.30, (0.0, -7.7, 2.85), m_trim, GtaRole.Exterior)

place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("ny_lt_vest", ( 0.0, -5.0, 2.9), 2.0, 12.0)
add_int_light("ny_lt_lob",  ( 0.0, -0.5, 2.9), 2.4, 15.0)
add_int_light("ny_lt_rear", ( 0.0,  4.5, 2.9), 2.0, 13.0)
add_int_light("ny_lt_w1",   (-6.7, -2.5, 2.9), 2.1, 13.0)
add_int_light("ny_lt_w2",   (-6.7,  3.5, 2.9), 2.0, 13.0)
add_int_light("ny_lt_e1",   ( 6.7, -2.5, 2.9), 2.1, 13.0)
add_int_light("ny_lt_e2",   ( 6.7,  3.5, 2.9), 2.0, 13.0)
print("Built NYCHA Proto MLO objects:", len(poly.objects()))
"""
    return _export_and_harden_polymorph_mlo(client, "atlas_mlo_si_nycha_proto", "NYCHA Standardized Staten Island Brick Slab Prototype", "5017005", (ox, oy, oz), hdg, (18.0, 14.0), code)


# =============================================================================
# 5. NYPD 120TH PRECINCT STATIONHOUSE (78 RICHMOND TERRACE, ST. GEORGE, 1922)
# =============================================================================
def build_nypd_120_mlo(client, cat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ox, oy, oz = 6448.53, 7880.56, 13.25  # BIN 5106476 (Exact 78 Richmond Terrace, 30.7m x 24.7m!)
    hdg = 120.26
    props = [
        # L1 Grand Muster Lobby & Elevated Desk Sergeant
        _p(cat, "v_corp_maindesk",               0.0, -5.0, 0.0, 180.0),
        _p(cat, "v_corp_bk_chair3",              0.0, -4.0, 0.0, 0.0),
        _p(cat, "ch_prop_ch_metal_detector_01a", 0.0, -9.8, 0.0, 0.0),
        _p(cat, "prop_wait_bench_01",           -6.8, -8.0, 0.0, 90.0),
        _p(cat, "prop_wait_bench_01",            6.8, -8.0, 0.0, 270.0),
        _p(cat, "prop_tv_flat_01",              -7.5, -3.5, 2.6, 90.0),
        _p(cat, "prop_tv_flat_01",               7.5, -3.5, 2.6, 270.0),
        _p(cat, "prop_plant_int_01a",           -8.5, -11.0, 0.0, 0.0),
        _p(cat, "prop_plant_int_01a",            8.5, -11.0, 0.0, 0.0),
        # L1 West Wing: Arrest Booking & Holding Intake (fictionalized RP layout)
        _p(cat, "prop_office_desk_01",         -12.2, -5.5, 0.0, 90.0),
        _p(cat, "v_corp_bk_chair3",            -11.2, -5.5, 0.0, 270.0),
        _p(cat, "prop_bench_01a",              -13.5,  2.0, 0.0, 90.0),
        _p(cat, "prop_bench_01a",              -13.5,  6.5, 0.0, 90.0),
        _p(cat, "prop_toilet_01",              -13.8,  9.2, 0.0, 90.0),
        # L1 East Wing: Roll-Call Briefing & Gear Lockers
        _p(cat, "prop_bench_01a",               11.8, -6.0, 0.0, 270.0),
        _p(cat, "prop_bench_01a",               11.8, -2.0, 0.0, 270.0),
        _p(cat, "v_ret_ml_shelfrk",             13.8,  2.5, 0.0, 270.0),
        _p(cat, "v_ret_ml_shelfrk",             13.8,  6.5, 0.0, 270.0),
        _p(cat, "prop_vend_coffe_01",           13.5, -8.5, 0.0, 270.0),
        # L2 Detective Squad Bullpen (FloorZ=4.0m)
        _p(cat, "prop_office_desk_01",          -8.5, -6.5, 4.0, 0.0),
        _p(cat, "v_corp_bk_chair3",             -8.5, -5.5, 4.0, 180.0),
        _p(cat, "prop_office_desk_01",          -4.5, -6.5, 4.0, 0.0),
        _p(cat, "v_corp_bk_chair3",             -4.5, -5.5, 4.0, 180.0),
        _p(cat, "prop_office_desk_01",          -8.5, -1.5, 4.0, 0.0),
        _p(cat, "v_corp_bk_chair3",             -8.5, -0.5, 4.0, 180.0),
        _p(cat, "prop_office_desk_01",          -4.5, -1.5, 4.0, 0.0),
        _p(cat, "v_corp_bk_chair3",             -4.5, -0.5, 4.0, 180.0),
        _p(cat, "prop_huge_display_01",         -6.5, -9.8, 5.4, 0.0),
        _p(cat, "prop_vend_soda_01",            -1.0, -9.2, 4.0, 0.0),
        # L2 Captain's Office & Conference Suite
        _p(cat, "prop_chateau_table_01",         7.5, -5.5, 4.0, 0.0),
        _p(cat, "v_res_m_dinechair",             6.3, -5.5, 4.0, 90.0),
        _p(cat, "v_res_m_dinechair",             8.7, -5.5, 4.0, 270.0),
        _p(cat, "prop_office_desk_01",           7.5,  1.5, 4.0, 180.0),
        _p(cat, "v_corp_bk_chair3",              7.5,  2.5, 4.0, 0.0),
        _p(cat, "prop_plant_int_02a",           10.8, -9.0, 4.0, 0.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz})
sc.Gta.ResourceName = "atlas_mlo_nypd_120"
sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False

plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear()
plan.Gap = 0.25

# Exact 30.7m x 24.7m 1922 Italian Renaissance Palazzo Interior (Fictionalized Playable RP Layout)
add_room(plan, "pd_muster_lobby",    -9.8, -11.8,  9.8, -2.0,  4.0, 0.0)
add_room(plan, "pd_booking_wing",   -14.8, -10.5,-10.05,10.5,  4.0, 0.0)
add_room(plan, "pd_rollcall_wing",   10.05,-10.5, 14.8, 10.5,  4.0, 0.0)
add_room(plan, "pd_grand_atrium",    -9.8,  -1.75, 9.8, 11.8,  7.8, 0.0)   # 2-story marble stair atrium!
# Level 2 (FloorZ=4.0m, H=3.8m)
add_room(plan, "pd_detective_squad",-11.8, -10.5,  3.5, -2.0,  3.8, 4.0)
add_room(plan, "pd_captain_suite",    3.75,-10.5, 11.8, -2.0,  3.8, 4.0)

# Exterior Portals (Main Richmond Terrace Front Steps + Rear Sally Port Entry)
add_open(plan,  0.0, -11.8, 3.6, 3.0, sill=0.0, fz=0.0)
add_open(plan,  0.0,  11.8, 3.4, 3.0, sill=0.0, fz=0.0)
# Interior Portals
add_open(plan,  0.0,  -1.875, 4.6, 3.2, sill=0.0, fz=0.0)   # Lobby -> Grand Atrium
add_open(plan, -9.925,-6.5,   2.4, 2.8, sill=0.0, fz=0.0)   # Lobby -> Booking Wing
add_open(plan,  9.925,-6.5,   2.4, 2.8, sill=0.0, fz=0.0)   # Lobby -> Roll-Call Wing
add_open(plan, -4.5,  -1.875, 3.0, 2.8, sill=0.0, fz=4.0)   # Grand Atrium Upper Landing -> Detective Squad
add_open(plan,  7.5,  -1.875, 2.4, 2.8, sill=0.0, fz=4.0)   # Grand Atrium Upper Landing -> Captain Suite
add_open(plan,  3.625,-6.0,   1.8, 2.6, sill=0.0, fz=4.0)   # Detective Squad <-> Captain Suite

poly.invoke("BuildPlan")

m_stone = make_mat("pd_stone", "si_curb_diff.png", "si_curb_nrm.png")
m_wall  = make_mat("pd_wall",  "si_stucco_diff.png", "si_stucco_nrm.png")
m_floor = make_mat("pd_floor", "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_roof  = make_mat("pd_roof",  "si_asphalt_diff.png", "si_asphalt_nrm.png")
m_trim  = make_mat("pd_trim",  "si_col_trim_white.png")

for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom:
        poly.set_material(o, m_wall)

# Grand Precinct Marble Staircase inside pd_grand_atrium (X=-4.5, Y=10.0 Z=0.0 -> Y=0.4 Z=4.0m) + Upper Balcony Walkway!
add_smooth_stair("pd_stair", -4.5, 9.8, 0.0, -4.5, 0.2, 4.0, 3.2, m_floor, m_stone, GtaRole.Shell, 18)
add_box_obj("pd_upper_balc", 19.2, 2.2, 0.30, (0.0, -0.65, 3.70), m_floor, GtaRole.Shell, False)

# 1922 Italian Renaissance Limestone Palazzo Exterior Shell (ALL 4 sides enclosed + classical portico + 3 tiers of palazzo windows!)
m_glass = make_mat("pd_glass", "si_col_window_glass.png")
add_box_obj("pd_skirt",    30.8, 24.8, 4.0,  (0.0, 0.0, -4.0), m_stone, GtaRole.Exterior)
add_box_obj("pd_ext_w",    0.55, 24.8, 15.8, (-15.1, 0.0, 0.0), m_stone, GtaRole.Exterior)
add_box_obj("pd_ext_e",    0.55, 24.8, 15.8, ( 15.1, 0.0, 0.0), m_stone, GtaRole.Exterior)
add_perforated_wall_y("pd_ext_s1", -12.15, -15.3, 15.3, 0.0, 8.2, 0.55, [(0.0, 3.6, 0.0, 3.0)], m_stone, m_trim)
add_perforated_wall_y("pd_ext_n1",  12.15, -15.3, 15.3, 0.0, 8.2, 0.55, [(0.0, 3.4, 0.0, 3.0)], m_stone, m_trim)
add_box_obj("pd_ext_up",   30.7, 24.7, 7.6,  ( 0.0,  0.0, 8.2), m_stone, GtaRole.Exterior)
for fl_z in (1.2, 5.2, 9.6, 12.8):
    xs_w = [-12.2, -9.2, -6.2, 6.2, 9.2, 12.2] if fl_z < 2.0 else [-12.2, -9.2, -6.2, -3.0, 0.0, 3.0, 6.2, 9.2, 12.2]
    add_facade_windows_y(f"pd_ws_{{int(fl_z)}}", -12.40, xs_w, fl_z, 1.55, 2.25, m_glass, m_trim)
    add_facade_windows_y(f"pd_wn_{{int(fl_z)}}",  12.40, xs_w, fl_z, 1.55, 2.25, m_glass, m_trim)
add_box_obj("pd_belt1",    31.2, 25.2, 0.35, ( 0.0,  0.0, 4.2), m_trim, GtaRole.Exterior)
add_box_obj("pd_belt2",    31.2, 25.2, 0.35, ( 0.0,  0.0, 8.3), m_trim, GtaRole.Exterior)
add_box_obj("pd_cornice",  31.8, 25.8, 0.85, ( 0.0,  0.0, 15.6), m_trim, GtaRole.Exterior)
add_box_obj("pd_portico",   8.4,  2.4, 0.90, ( 0.0, -13.2, 3.6), m_stone, GtaRole.Exterior)
for px in (-3.4, -1.7, 1.7, 3.4):
    add_box_obj(f"pd_col_{{px}}", 0.55, 0.55, 3.7, (px, -13.9, 0.0), m_trim, GtaRole.Exterior)

place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("pd_lt_lob1", (-4.5, -7.0, 3.6), 2.5, 18.0)
add_int_light("pd_lt_lob2", ( 4.5, -7.0, 3.6), 2.5, 18.0)
add_int_light("pd_lt_bk",  (-12.4,  0.0, 3.6), 2.2, 16.0)
add_int_light("pd_lt_rc",  ( 12.4,  0.0, 3.6), 2.2, 16.0)
add_int_light("pd_lt_atr", (  0.0,  5.0, 7.2), 2.8, 22.0)
add_int_light("pd_lt_det", ( -5.0, -6.0, 7.4), 2.5, 18.0)
add_int_light("pd_lt_cap", (  7.8, -6.0, 7.4), 2.3, 16.0)
print("Built NYPD 120th Precinct MLO objects:", len(poly.objects()))
"""
    return _export_and_harden_polymorph_mlo(client, "atlas_mlo_nypd_120", "NYPD 120th Precinct Stationhouse (78 Richmond Terr)", "5106476", (ox, oy, oz), hdg, (30.7, 24.7), code)


# =============================================================================
# 6. FDNY ENGINE 155 / LADDER 78 FIREHOUSE ("THE HOT CORNER", 14 BRIGHTON AVE)
# =============================================================================
def build_fdny_e155_mlo(client, cat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    ox, oy, oz = 5578.16, 7093.40, 36.35  # BIN 5002472 (14 Brighton Ave, 14.5m x 30.7m, built 1930!)
    hdg = -165.91
    props = [
        # L1 Twin Apparatus Floor (Housewatch Desk + Turnout Gear Racks along side walls; center 100% OPEN for Fire Engines!)
        _p(cat, "prop_office_desk_01", -5.6, -11.5, 0.0, 90.0),
        _p(cat, "v_corp_bk_chair3",    -4.8, -11.5, 0.0, 270.0),
        _p(cat, "prop_tv_flat_01",     -6.5,  -8.0, 2.8, 90.0),
        _p(cat, "v_ret_ml_shelfrk",    -6.3,  -3.0, 0.0, 90.0),
        _p(cat, "v_ret_ml_shelfrk",    -6.3,   1.5, 0.0, 90.0),
        _p(cat, "v_ret_ml_shelfrk",     6.3,  -3.0, 0.0, 270.0),
        _p(cat, "v_ret_ml_shelfrk",     6.3,   1.5, 0.0, 270.0),
        _p(cat, "prop_vend_soda_01",    6.2, -11.5, 0.0, 270.0),
        # L1 Rear Firehouse Kitchen & Mess Hall
        _p(cat, "prop_ff_counter_01",  -5.5,  13.2, 0.0, 180.0),
        _p(cat, "prop_ff_counter_02",  -2.5,  13.2, 0.0, 180.0),
        _p(cat, "prop_ff_sink_02",      0.5,  13.4, 0.0, 180.0),
        _p(cat, "prop_bar_fridge_01",   3.5,  13.2, 0.0, 180.0),
        _p(cat, "prop_table_01",       -2.5,   9.5, 0.0, 0.0),
        _p(cat, "prop_table_01",        2.2,   9.5, 0.0, 0.0),
        _p(cat, "v_res_m_dinechair",   -3.4,   9.5, 0.0, 90.0),
        _p(cat, "v_res_m_dinechair",   -1.6,   9.5, 0.0, 270.0),
        _p(cat, "v_res_m_dinechair",    1.3,   9.5, 0.0, 90.0),
        _p(cat, "v_res_m_dinechair",    3.1,   9.5, 0.0, 270.0),
        # L2 Bunkroom, Dayroom, Officer Quarters & Showers (FloorZ=4.6m)
        _p(cat, "apa_mp_h_str_avunitl_01_b", -5.8, -8.5, 4.6, 90.0),
        _p(cat, "prop_tv_flat_02",     -5.9,  -8.5, 5.4, 90.0),
        _p(cat, "prop_table_04",       -1.5,  -8.5, 4.6, 0.0),
        _p(cat, "v_res_m_dinechair",   -2.4,  -8.5, 4.6, 90.0),
        _p(cat, "v_res_m_dinechair",   -0.6,  -8.5, 4.6, 270.0),
        _p(cat, "prop_bench_01a",       4.8, -11.0, 4.6, 270.0),
        _p(cat, "prop_bench_01a",       4.8,  -6.0, 4.6, 270.0),
        _p(cat, "prop_office_desk_01", -3.8,   9.5, 4.6, 180.0),
        _p(cat, "v_corp_bk_chair3",    -3.8,  10.4, 4.6, 0.0),
        _p(cat, "prop_toilet_01",       5.6,  13.2, 4.6, 270.0),
        _p(cat, "prop_sink_04",         2.5,  13.4, 4.6, 180.0),
        _p(cat, "v_res_mbath",          5.2,   9.5, 4.6, 270.0),
    ]
    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz})
sc.Gta.ResourceName = "atlas_mlo_fdny_e155"
sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = True; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.PortalMaxGap = 0.75; sc.Gta.WriteXml = False

plan = sc.Plan; plan.Rooms.Clear(); plan.Openings.Clear(); plan.Props.Clear(); plan.Stairs.Clear()
plan.Gap = 0.25

# Exact 14.5m x 30.7m 1930 FDNY Firehouse Floorplan
add_room(plan, "fd_apparatus_bay", -6.8, -14.8,  6.8,  5.5, 4.6, 0.0)    # Massive twin engine/ladder bay!
add_room(plan, "fd_kitchen_mess",  -6.8,   5.75, 3.8, 14.8, 4.6, 0.0)
add_room(plan, "fd_stair_tower",    4.05,  5.75, 6.8, 14.8, 8.2, 0.0)    # 2-story firehouse stairwell!
# Level 2 Crew Quarters (FloorZ=4.6m, H=3.6m)
add_room(plan, "fd_bunk_dayroom",  -6.8, -14.5,  6.8,  5.5, 3.6, 4.6)
add_room(plan, "fd_officer_bath",  -6.8,   5.75, 3.8, 14.5, 3.6, 4.6)

# Wide Open Twin Drive-In Fire Apparatus Bay Portals facing Brighton Ave (-Y)!
add_open(plan, -3.2, -14.8, 4.4, 4.0, sill=0.0, fz=0.0)   # Engine 155 Bay
add_open(plan,  3.2, -14.8, 4.4, 4.0, sill=0.0, fz=0.0)   # Ladder 78 Bay
add_open(plan,  0.0,  14.8, 1.8, 2.5, sill=0.0, fz=0.0)   # Rear Courtyard Door
# Interior Portals
add_open(plan, -1.5,   5.625, 2.8, 2.8, sill=0.0, fz=0.0) # Apparatus -> Kitchen/Mess
add_open(plan,  5.4,   5.625, 2.0, 2.8, sill=0.0, fz=0.0) # Apparatus -> Stair Tower L1
add_open(plan,  5.4,   5.625, 2.0, 2.8, sill=0.0, fz=4.6) # Stair Tower L2 Landing -> Bunkroom
add_open(plan, -1.5,   5.625, 2.4, 2.6, sill=0.0, fz=4.6) # Bunkroom -> Officer Quarters/Bath

poly.invoke("BuildPlan")

m_brick = make_mat("fd_brick", "si_brick_diff.png", "si_brick_nrm.png")
m_wall  = make_mat("fd_wall",  "si_stucco_diff.png", "si_stucco_nrm.png")
m_floor = make_mat("fd_floor", "si_sidewalk_diff.png", "si_sidewalk_nrm.png")
m_trim  = make_mat("fd_trim",  "si_curb_diff.png", "si_curb_nrm.png")
m_red   = make_mat("fd_red",   "si_col_safety_red.png")
m_roof  = make_mat("fd_roof",  "si_asphalt_diff.png", "si_asphalt_nrm.png")

for o in poly.objects():
    if o.GtaType == GtaObjectType.MloRoom:
        poly.set_material(o, m_wall)

# Smooth 21-deg staircase inside fd_stair_tower (X=5.4, Y=13.5 Z=0.0 -> Y=6.8 Z=4.6m) + top landing!
add_smooth_stair("fd_stair", 5.4, 13.8, 0.0, 5.4, 6.8, 4.6, 2.3, m_floor, m_red, GtaRole.Shell, 20)
add_box_obj("fd_stair_land", 2.65, 1.4, 0.28, (5.4, 6.2, 4.32), m_floor, GtaRole.Shell, False)

# 1930 Red-Brick & Limestone FDNY Firehouse Exterior (ALL 4 walls enclosed + twin framed apparatus bay arches + L2 bunkroom windows!)
m_glass = make_mat("fd_glass", "si_col_window_glass.png")
add_box_obj("fd_skirt",    14.6, 30.8, 3.8, (0.0, 0.0, -3.8), m_trim, GtaRole.Exterior)
add_box_obj("fd_ext_w",    0.45, 30.8, 9.4, (-7.05, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_box_obj("fd_ext_e",    0.45, 30.8, 9.4, ( 7.05, 0.0, 0.0), m_brick, GtaRole.Exterior)
add_perforated_wall_y("fd_ext_s", -15.05, -7.25, 7.25, 0.0, 9.4, 0.45, [(-3.2, 4.4, 0.0, 4.0), (3.2, 4.4, 0.0, 4.0)], m_brick, m_trim)
add_perforated_wall_y("fd_ext_n",  15.05, -7.25, 7.25, 0.0, 9.4, 0.45, [(0.0, 1.8, 0.0, 2.5)], m_brick, m_trim)
add_facade_windows_y("fd_ws2", -15.22, [-4.8, -1.6, 1.6, 4.8], 5.6, 1.45, 2.1, m_glass, m_trim)
add_facade_windows_y("fd_wn2",  15.22, [-4.2, 0.0, 4.2], 5.6, 1.45, 2.1, m_glass, m_trim)
add_box_obj("fd_bay_trim", 14.8, 0.60, 0.45,( 0.0, -15.15, 4.05), m_red, GtaRole.Exterior)
add_box_obj("fd_cornice",  15.1, 31.2, 0.65,( 0.0,  0.0, 9.1), m_trim, GtaRole.Exterior)
add_box_obj("fd_roof",     14.4, 30.4, 0.30,( 0.0,  0.0, 8.6), m_roof, GtaRole.Exterior)

place_props(json.loads(r'''{json.dumps(props)}'''))
add_int_light("fd_lt_bay1", (-3.2, -9.0, 4.2), 2.8, 18.0)
add_int_light("fd_lt_bay2", ( 3.2, -9.0, 4.2), 2.8, 18.0)
add_int_light("fd_lt_bay3", ( 0.0,  0.0, 4.2), 2.6, 18.0)
add_int_light("fd_lt_kit",  (-1.5, 10.5, 4.1), 2.3, 15.0)
add_int_light("fd_lt_str",  ( 5.4, 10.0, 7.6), 2.1, 15.0)
add_int_light("fd_lt_bnk1", ( 0.0, -9.5, 7.8), 2.4, 18.0)
add_int_light("fd_lt_bnk2", ( 0.0,  0.0, 7.8), 2.3, 18.0)
add_int_light("fd_lt_off",  (-1.5, 10.5, 7.8), 2.2, 15.0)
print("Built FDNY Engine 155 / Ladder 78 MLO objects:", len(poly.objects()))
"""
    return _export_and_harden_polymorph_mlo(client, "atlas_mlo_fdny_e155", "FDNY Engine 155 / Ladder 78 Firehouse (14 Brighton Ave)", "5002472", (ox, oy, oz), hdg, (14.5, 30.7), code)


# =============================================================================
# 7. STATEN ISLAND 9/11 POSTCARDS MEMORIAL (MESHY 2K PBR + POLYMORPH WATERFRONT PLAZA)
# =============================================================================
def build_si_911_postcards_monument(client, cat: dict[str, dict[str, Any]]) -> dict[str, Any]:
    from landmark_mesh_utils import obj_gta_import_offset

    ox, oy, oz = 6592.80, 8058.30, 2.68  # Exact St. George Waterfront Esplanade facing Lower Manhattan!
    hdg = -28.0

    # Convert Meshy 8k-tri smart-topology GLB into clean Y-up OBJ scaled to real 9.5m Postcards monument height!
    obj_out = WORK_DIR / "si_911_postcards_scaled.obj"
    tex_out = WORK_DIR / "si_911_postcards_diff.png"
    tex_nrm = WORK_DIR / "si_911_postcards_nrm.png"
    sc = trimesh.load(str(MESHY_POSTCARDS_GLB), force="scene")
    geom = trimesh.util.concatenate(list(sc.geometry.values())) if len(sc.geometry) > 1 else list(sc.geometry.values())[0]
    verts = np.asarray(geom.vertices, dtype=np.float64)
    # glTF Y-up: height is Y axis
    cur_h = max(1e-4, float(verts[:, 1].max() - verts[:, 1].min()))
    scale_f = 9.50 / cur_h
    cx = 0.5 * (verts[:, 0].min() + verts[:, 0].max())
    cz = 0.5 * (verts[:, 2].min() + verts[:, 2].max())
    ymin = verts[:, 1].min()
    verts_s = np.column_stack([(verts[:, 0] - cx) * scale_f, (verts[:, 1] - ymin) * scale_f, (verts[:, 2] - cz) * scale_f])
    out_m = trimesh.Trimesh(vertices=verts_s, faces=geom.faces, visual=geom.visual, process=False)
    out_m.export(str(obj_out))

    src_tex_dir = MESHY_POSTCARDS_GLB.parent / "si_911_postcards_textures"
    from PIL import Image
    Image.open(src_tex_dir / "base_color.png").convert("RGB").resize((1024, 1024)).save(tex_out)
    if (src_tex_dir / "normal.png").is_file():
        Image.open(src_tex_dir / "normal.png").convert("RGB").resize((1024, 1024)).save(tex_nrm)
    ox_imp, oy_imp, oz_imp = obj_gta_import_offset(obj_out)

    code = f"""
sc = poly.context.scene
sc.GtaOrigin = Vector3({ox}, {oy}, {oz})
sc.Gta.ResourceName = "atlas_mlo_si_911_postcards"
sc.Gta.Heading = {hdg}
sc.Gta.AutoCollision = True; sc.Gta.ShellInLimbo = False; sc.Gta.SharedPivot = True
sc.Gta.SeparateYtd = False; sc.Gta.MaxTextureSize = 1024; sc.Gta.WriteXml = False

m_granite = make_mat("pc_granite", "si_curb_diff.png", "si_curb_nrm.png")
m_paver   = make_mat("pc_paver",   "si_sidewalk_diff.png", "si_sidewalk_nrm.png")

# Stepped Waterfront Granite Reflection Plaza (-1.8m harbor foundation + 2-tier plaza deck + low granite seating walls)
add_box_obj("pc_plaza_base",  18.0, 14.0, 2.0, (0.0, 0.0, -1.80), m_paver, GtaRole.Exterior)
add_box_obj("pc_plinth",      11.0,  7.5, 0.45,(0.0, 0.0,  0.20), m_granite, GtaRole.Exterior)
add_box_obj("pc_bench_w",      1.0,  5.0, 0.50,(-7.2, 0.0, 0.20), m_granite, GtaRole.Exterior)
add_box_obj("pc_bench_e",      1.0,  5.0, 0.50,( 7.2, 0.0, 0.20), m_granite, GtaRole.Exterior)

# Import Meshy-Sculpted 9/11 Postcards Twin Marble Wings (9.5m tall!)
imp = poly.import_file(r"{obj_out}")
m_post = poly.new_material("pc_meshy_wings", r"{tex_out}", "normal_spec")
if r"{tex_nrm}":
    m_post.BumpTexture = r"{tex_nrm}"
for o in imp:
    o.Name = "si_911_postcards_wings"
    o.Position = Vector3(0.0, 0.0, 0.65)
    o.Gta.Role = GtaRole.Exterior
    o.Gta.LodDist = 550.0
    o.Gta.AutoLod = True
    poly.set_material(o, m_post)
    print(f"Imported Meshy Postcards Monument: tris={{o.TriangleCount}}")

# Warm architectural monument uplights
for lx, ly in [(-3.0, -2.5), (3.0, -2.5), (-3.0, 2.5), (3.0, 2.5)]:
    lt = poly.add_light("point", (lx, ly, 1.4))
    lt.Gta.Light.Intensity = 2.6; lt.Gta.Light.Range = 16.0
    lt.Gta.Light.Colour = Vector3(1.0, 0.96, 0.88)
    lt.Gta.Light.InteriorOnly = False
"""
    return _export_and_harden_polymorph_mlo(client, "atlas_mlo_si_911_postcards", "Staten Island 9/11 Postcards Memorial (Meshy + Polymorph)", "MEMORIAL_911", (ox, oy, oz), hdg, (18.0, 14.0), code, is_mlo=False)


def build_all_polymorph_projects(group: str = "all") -> dict[str, Any]:
    client = _ensure_polymorph_client()
    cat = _load_prop_catalog()
    results: list[dict[str, Any]] = []

    vern_builders = [
        build_si_bodega_mlo,
        build_si_highranch_mlo,
        build_si_duplex_mlo,
        build_si_nycha_proto_mlo,
    ]
    civic_builders = [
        build_nypd_120_mlo,
        build_fdny_e155_mlo,
        build_si_911_postcards_monument,
    ]
    todo = vern_builders if group == "vernacular" else (civic_builders if group == "civic" else vern_builders + civic_builders)
    for fn in todo:
        results.append(fn(client, cat))

    # Build crisp contact sheet of all Polymorph viewport renders!
    sheet_items = [(f"{r['resource_name']} ({r['stream_total_kb']}KB)", Path(r["viewport_png"])) for r in results if r.get("viewport_png") and Path(r["viewport_png"]).is_file()]
    sheet_path = SHOT_DIR / f"polymorph_{group}_contact_sheet.png"
    if sheet_items:
        make_contact_sheet(sheet_items, sheet_path, cols=min(4, max(2, len(sheet_items))), cell_w=520, cell_h=360)

    rep_path = REPORTS_DIR / f"polymorph_{group}_report.json"
    summary = {
        "group": group,
        "count": len(results),
        "all_rage_ok": all(r["rage_all_ok"] for r in results),
        "total_ymaps": sum(r["ymap_count"] for r in results),
        "total_stream_kb": round(sum(r["stream_total_kb"] for r in results), 2),
        "contact_sheet_png": str(sheet_path) if sheet_path.is_file() else "",
        "projects": results,
    }
    rep_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", choices=["vernacular", "civic", "all"], default="all")
    args = ap.parse_args()
    res = build_all_polymorph_projects(args.group)
    print(json.dumps({k: v for k, v in res.items() if k != "projects"}, indent=2))
    return 0 if res["all_rage_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
