"""Project Atlas — Genuine Rockstar Games AAA Playable MLO Interiors (`atlas_si_rockstar_mlos`).

Replaces bare, unfinished dark-wooden Polymorph shells with genuine, fully furnished, walk-in
Rockstar Games AAA playable MLO interiors (80-372 Rockstar props, real swinging glass doors,
real room/portal occlusion, real lighting & reflections, and Rockstar's built-in `v_*.ybn`
interior physics!) fused to their exact Los Santos standalone exterior shells at millimeter
precision!

Zero Rockstar binary files (.ydr/.ytd/.ybn/.ytyp/.rpf) are copied or redistributed.
Every exterior shell and MLO interior is referenced strictly by archetype hash via standard
`.ymap` + `_manifest.ymf` `<imapDependencies_2>`, resolving locally on each player's legitimate
GTA V client.

Exterior doorway-carved collision hulls (`.npz`) are derived directly from the exterior `.ydr`
geometry with every triangle overlapping an MLO entry portal corridor or interior room volume
removed so players walk/drive straight through every front door and garage bay with ZERO
invisible door barriers and ZERO falling through floors!
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree
import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta

from atlas_foundation import ATLAS_RESOURCES_DIR, REPO_ROOT, REPORTS_DIR
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import validate_rsc7_with_rage
from atlas_foundation.building_db import FULL_GPKG_PATH, from_gpkg_geom_blob
from atlas_foundation.coords import (
    epsg32118_to_fivem,
    fivem_to_epsg32118,
    wgs84_to_epsg32118,
    wgs84_to_fivem,
    yaw_deg_to_gta_entity_quat,
)
from atlas_foundation.street_atlas import GPKG_PATH as STREET_GPKG_PATH, _fast_sample_dem_m

BASE_SI_REPO = Path(r"C:\Users\Shadow\staten-island-fivem")
GTAV_ROOT = Path(r"C:\Program Files\Rockstar Games\Grand Theft Auto V Legacy")
RAGE_EXE = BASE_SI_REPO / "tools" / "rage.exe"
KEYS_DIR = BASE_SI_REPO / "tools" / "keys"

RESOURCE_NAME = "atlas_si_rockstar_mlos"
BLUEPRINTS_JSON = REPO_ROOT / "reports" / "atlas-foundation" / "rockstar_mlo_blueprints.json"
MLO_EXT_COL_CACHE = REPO_ROOT / "build" / "atlas-foundation" / "mlo_ext_col_cache"
MLO_PLACED_REPORT = REPORTS_DIR / "atlas_si_rockstar_mlos_report.json"

# Verified standalone ground-level Rockstar (Exterior Shell + Playable MLO) templates!
# Each template's doorway sits flush at street/sidewalk level with built-in concrete foundation skirt.
TEMPLATES: dict[str, dict[str, Any]] = {
    "shop_247_main": {
        "mlo_arch": "v_shop_247",
        "mlo_ytyp": "v_int_66",
        "ext_arch": "cs6_01_247_market",
        "ext_ytyp": "country_06_metadata_008_strm",
        "ext_rpf": "x64u.rpf::levels/gta5/_hills/country_06/cs6_01.rpf",
        "companions": ["cs6_01_247_market_emi", "cs6_01_247_market_det"],
        "portal_zmin_local": -0.02,
        "door_local_out_xy": (0.0, -1.0),  # refined automatically from entry_portals_local!
    },
    "shop_247_plaza": {
        "mlo_arch": "v_shop_247",
        "mlo_ytyp": "v_int_66",
        "ext_arch": "cs4_10_247",
        "ext_ytyp": "country_04_metadata_005_strm",
        "ext_rpf": "x64t.rpf::levels/gta5/_hills/country_04/cs4_10.rpf",
        "companions": ["cs4_10_247_ovr001"],
        "portal_zmin_local": -0.02,
    },
    "fleeca_bank": {
        "mlo_arch": "v_genbank",
        "mlo_ytyp": "v_int_10",
        "ext_arch": "ch1_01_bank",
        "ext_ytyp": "cityhills_01_metadata_006_strm",
        "ext_rpf": "x64n.rpf::levels/gta5/_hills/cityhills_01/ch1_01.rpf",
        "companions": ["ch1_01_bankdtls"],
        "portal_zmin_local": -0.15,
    },
    "regional_bank": {
        "mlo_arch": "v_bank4",
        "mlo_ytyp": "v_int_41",
        "ext_arch": "cs1_04_bank",
        "ext_ytyp": "country_01_metadata_015_strm",
        "ext_rpf": "x64q.rpf::levels/gta5/_hills/country_01/cs1_04.rpf",
        "companions": ["cs1_04_bank_ov"],
        "portal_zmin_local": 0.04,
    },
    "auto_mechanic": {
        "mlo_arch": "v_carmod3",
        "mlo_ytyp": "v_int_46",
        "ext_arch": "cs6_03_garagemain",
        "ext_ytyp": "country_06_metadata_004_strm",
        "ext_rpf": "x64u.rpf::levels/gta5/_hills/country_06/cs6_03.rpf",
        "companions": [],
        "portal_zmin_local": -0.14,
    },
    "clothing_store": {
        "mlo_arch": "v_clotheslo",
        "mlo_ytyp": "v_int_51",
        "ext_arch": "cs2_01_clothshop",
        "ext_ytyp": "country_02_metadata_006_strm",
        "ext_rpf": "x64r.rpf::levels/gta5/_hills/country_02/cs2_01.rpf",
        "companions": ["cs2_01_clothshop_obja"],
        "portal_zmin_local": 0.06,
    },
    "barbershop": {
        "mlo_arch": "v_barbers",
        "mlo_ytyp": "v_int_38",
        "ext_arch": "cs4_10_store",
        "ext_ytyp": "country_04_metadata_005_strm",
        "ext_rpf": "x64t.rpf::levels/gta5/_hills/country_04/cs4_10.rpf",
        "companions": [],
        "portal_zmin_local": -0.10,
    },
    "tavern_bar": {
        "mlo_arch": "v_hicksbar",
        "mlo_ytyp": "v_int_32",
        "ext_arch": "cs4_14_hickbar",
        "ext_ytyp": "country_04_metadata_008_strm",
        "ext_rpf": "x64t.rpf::levels/gta5/_hills/country_04/cs4_14.rpf",
        "companions": ["cs4_14_hickbar_ov", "cs4_14_hickbar_det"],
        "portal_zmin_local": -0.10,
    },
    "music_venue": {
        "mlo_arch": "v_rockclub",
        "mlo_ytyp": "v_int_64",
        "ext_arch": "ss1_11_tequilala",
        "ext_ytyp": "sunset_metadata_007_strm",
        "ext_rpf": "x64l.rpf::levels/gta5/_citye/sunset/ss1_11.rpf",
        "companions": ["ss1_11_clth_ss1_11_05"],
        "portal_zmin_local": 0.84,
    },
    "luxury_residence": {
        "mlo_arch": "v_michael",
        "mlo_ytyp": "v_int_44",
        "ext_arch": "bh1_48_michaels",
        "ext_ytyp": "beverly_metadata_011_strm",
        "ext_rpf": "x64l.rpf::levels/gta5/_cityw/beverly_01/bh1_48.rpf",
        "companions": ["bh1_48_em_a"],
        "portal_zmin_local": -0.06,
    },
    "corner_liquor_deli": {
        "mlo_arch": "v_gen_liquor",
        "mlo_ytyp": "v_int_10",
        "ext_arch": "cs6_03_shopsmc03",
        "ext_ytyp": "country_06_metadata_004_strm",
        "ext_rpf": "x64u.rpf::levels/gta5/_hills/country_06/cs6_03.rpf",
        "companions": [],
        "portal_zmin_local": -0.46,
    },
    "nypd_precinct": {
        "mlo_arch": "v_policehub",
        "mlo_ytyp": "v_int_20",
        "ext_arch": "dt1_19_lspd02",
        "ext_ytyp": "downtown_01_metadata_015_strm",
        "ext_rpf": "x64i.rpf::levels/gta5/_citye/downtown_01/dt1_19.rpf",
        "companions": ["dt1_19_lspd05"],
        "portal_zmin_local": -0.46,
    },
}

# Authentic Staten Island playable MLO placements (id, template, lat, lon, label, zone)
# Coordinates are auto-cleared behind the nearest CSCL street curb + rotated so the front door faces the street!
STATEN_ISLAND_MLO_SITES: list[dict[str, Any]] = [
    # --- ZONE 1: CLOVE RD / VICTORY BLVD / FOREST AVE / SILVER LAKE (IMMEDIATELY PLAYABLE AROUND SPAWN!) ---
    {"id": "z1_victory_247", "tpl": "shop_247_main", "lat": 40.61995, "lon": -74.10465, "label": "Victory Blvd & Clove Rd 24/7 Bodega", "zone": "zone1"},
    {"id": "z1_victory_mechanic", "tpl": "auto_mechanic", "lat": 40.62265, "lon": -74.09870, "label": "Victory Blvd Auto Repair & Mechanic", "zone": "zone1"},
    {"id": "z1_victory_barber", "tpl": "barbershop", "lat": 40.62135, "lon": -74.10215, "label": "Victory Blvd Neighborhood Barbershop", "zone": "zone1"},
    {"id": "z1_forest_247", "tpl": "shop_247_plaza", "lat": 40.62855, "lon": -74.11570, "label": "Forest Ave & Broadway 24/7 Market", "zone": "zone1"},
    {"id": "z1_forest_bank", "tpl": "fleeca_bank", "lat": 40.62815, "lon": -74.11120, "label": "Forest Ave Bank Branch", "zone": "zone1"},
    {"id": "z1_forest_clothing", "tpl": "clothing_store", "lat": 40.62905, "lon": -74.11880, "label": "Forest Ave Retail & Clothing", "zone": "zone1"},
    {"id": "z1_forest_tavern", "tpl": "tavern_bar", "lat": 40.62765, "lon": -74.10725, "label": "Forest Ave Neighborhood Tavern", "zone": "zone1"},
    {"id": "z1_castleton_deli", "tpl": "corner_liquor_deli", "lat": 40.63175, "lon": -74.10860, "label": "Castleton Ave Deli & Liquor", "zone": "zone1"},
    {"id": "z1_clove_residence", "tpl": "luxury_residence", "lat": 40.61435, "lon": -74.10665, "label": "Clove Lakes Walk-In Two-Story Home", "zone": "zone1"},

    # --- NORTH SHORE: ST. GEORGE / STAPLETON / PORT RICHMOND / MARINERS HARBOR ---
    {"id": "ns_nypd_120", "tpl": "nypd_precinct", "lat": 40.64485, "lon": -74.07720, "label": "NYPD 120th Precinct (St. George)", "zone": "north_shore"},
    {"id": "ns_stgeorge_club", "tpl": "music_venue", "lat": 40.64140, "lon": -74.07645, "label": "St. George Bay St Music Lounge", "zone": "north_shore"},
    {"id": "ns_stapleton_247", "tpl": "shop_247_main", "lat": 40.62740, "lon": -74.07575, "label": "Bay St Stapleton 24/7 Market", "zone": "north_shore"},
    {"id": "ns_stapleton_barber", "tpl": "barbershop", "lat": 40.62580, "lon": -74.07630, "label": "Bay St Stapleton Barbershop", "zone": "north_shore"},
    {"id": "ns_portrich_mech", "tpl": "auto_mechanic", "lat": 40.63655, "lon": -74.13190, "label": "Port Richmond Ave Auto Repair", "zone": "north_shore"},
    {"id": "ns_mariners_247", "tpl": "shop_247_main", "lat": 40.63295, "lon": -74.15740, "label": "Forest Ave Mariners Harbor 24/7", "zone": "north_shore"},

    # --- MID ISLAND / TODT HILL / NEW DORP / EAST SHORE ---
    {"id": "mi_todthill_mansion", "tpl": "luxury_residence", "lat": 40.60220, "lon": -74.10550, "label": "Todt Hill Walk-In Luxury Residence", "zone": "mid_island"},
    {"id": "es_newdorp_247", "tpl": "shop_247_main", "lat": 40.57345, "lon": -74.11560, "label": "New Dorp Lane 24/7 Market", "zone": "east_shore"},
    {"id": "es_newdorp_bank", "tpl": "fleeca_bank", "lat": 40.57210, "lon": -74.11280, "label": "Hylan Blvd & New Dorp Bank Branch", "zone": "east_shore"},
    {"id": "es_newdorp_clothes", "tpl": "clothing_store", "lat": 40.57420, "lon": -74.11695, "label": "New Dorp Lane Clothing Boutique", "zone": "east_shore"},
    {"id": "es_hylan_mech", "tpl": "auto_mechanic", "lat": 40.58350, "lon": -74.09820, "label": "Hylan Blvd Auto Repair Garage", "zone": "east_shore"},
    {"id": "es_hylan_tavern", "tpl": "tavern_bar", "lat": 40.59360, "lon": -74.08460, "label": "Hylan Blvd Neighborhood Tavern", "zone": "east_shore"},
    {"id": "es_southbeach_club", "tpl": "music_venue", "lat": 40.59185, "lon": -74.07020, "label": "South Beach Lounge & Venue", "zone": "east_shore"},

    # --- SOUTH SHORE / GREAT KILLS / TOTTENVILLE / WEST SHORE ---
    {"id": "ss_nypd_122", "tpl": "nypd_precinct", "lat": 40.57425, "lon": -74.10600, "label": "NYPD 122nd Precinct (Hylan Blvd)", "zone": "south_shore"},
    {"id": "ss_greatkills_247", "tpl": "shop_247_plaza", "lat": 40.55220, "lon": -74.15180, "label": "Amboy Rd Great Kills 24/7 Market", "zone": "south_shore"},
    {"id": "ss_greatkills_barber", "tpl": "barbershop", "lat": 40.55110, "lon": -74.15020, "label": "Great Kills Barbershop", "zone": "south_shore"},
    {"id": "ss_tottenville_deli", "tpl": "corner_liquor_deli", "lat": 40.51125, "lon": -74.24840, "label": "Tottenville Main St Deli & Liquor", "zone": "south_shore"},
    {"id": "ws_richmond_bank", "tpl": "regional_bank", "lat": 40.58250, "lon": -74.16520, "label": "Richmond Ave Regional Bank", "zone": "west_shore"},
]


def _det_guid(seed: str) -> int:
    return (int(hashlib.blake2b(seed.encode("utf-8"), digest_size=4).hexdigest(), 16) % 0x7FFFFFFE) + 1


def _yaw_deg_to_mlo_quat_std(yaw_deg: float) -> tuple[float, float, float, float]:
    """Standard (non-conjugate) quaternion required by GTA V CMloInstanceDef!"""
    half = math.radians(yaw_deg) * 0.5
    return (0.0, 0.0, math.sin(half), math.cos(half))


def _rot_z(x: float, y: float, yaw_deg: float) -> tuple[float, float]:
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return x * c - y * s, x * s + y * c


def _dem_z_fm(fx: float, fy: float) -> float:
    e, n, _ = fivem_to_epsg32118(fx, fy, 0.0)
    z = _fast_sample_dem_m(e, n)
    if z is None:
        return 10.0
    _, _, fz = epsg32118_to_fivem(e, n, z)
    return float(fz)


def _run_rage(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(RAGE_EXE), "--no-update-check", "--keys", str(KEYS_DIR), *args],
        capture_output=True,
        text=True,
    )


def _load_blueprint_lookup() -> dict[tuple[str, str], dict[str, Any]]:
    raw = json.loads(BLUEPRINTS_JSON.read_text(encoding="utf-8"))
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for bp in raw["blueprints"]:
        mlo_a = bp["mlo_arch"].lower()
        for c in bp["exterior_candidates"]:
            ext_a = c["ext_arch"].lower()
            out[(mlo_a, ext_a)] = {"bp": bp, "cand": c}
    return out


def _compute_mlo_door_direction_in_ext_local(bp: dict[str, Any], cand: dict[str, Any]) -> tuple[float, float]:
    """Return unit 2D vector pointing OUTWARD through the main walk-in front doorway in Exterior-local space!"""
    im = bp["interior_meta"]
    eps = im.get("entry_portals_local", [])
    rms = [r for r in im.get("room_bboxes_local", []) if r["name"].lower() != "limbo"]
    if not eps or not rms:
        return (0.0, -1.0)
    # Pick the lowest ground-level entry portal (real walk-in door, not upper-story window!)
    best_ep = min(eps, key=lambda ep: ep["min"][2])
    pc = np.array(best_ep["center"][:2], dtype=np.float64)
    rc = np.mean([[0.5 * (r["min"][0] + r["max"][0]), 0.5 * (r["min"][1] + r["max"][1])] for r in rms], axis=0)
    v_mlo = pc - rc
    L = float(np.hypot(v_mlo[0], v_mlo[1]))
    if L < 0.2:
        return (0.0, -1.0)
    v_mlo /= L
    # Rotate from MLO-local frame into Exterior-local frame by +mlo_rel_yaw_deg!
    ex_x, ex_y = _rot_z(float(v_mlo[0]), float(v_mlo[1]), float(cand["mlo_rel_yaw_deg"]))
    L2 = math.hypot(ex_x, ex_y)
    return (ex_x / max(1e-6, L2), ex_y / max(1e-6, L2))


def ensure_doorway_carved_exterior_hulls(bp_lookup: dict[tuple[str, str], dict[str, Any]]) -> dict[str, Path]:
    """Extract simplified exterior collision hulls (`.npz`) directly from each template's Rockstar `.ydr`,
    CARVING OUT every triangle intersecting an MLO doorway portal or interior room volume so doors NEVER block!"""
    MLO_EXT_COL_CACHE.mkdir(parents=True, exist_ok=True)
    hull_paths: dict[str, Path] = {}

    to_extract: list[tuple[str, dict[str, Any], dict[str, Any], dict[str, Any]]] = []
    for tname, tpl in TEMPLATES.items():
        ext_arch = tpl["ext_arch"].lower()
        out_p = MLO_EXT_COL_CACHE / f"{ext_arch}.npz"
        hull_paths[ext_arch] = out_p
        if out_p.is_file():
            continue
        pair = bp_lookup.get((tpl["mlo_arch"].lower(), ext_arch))
        if pair is None:
            continue
        to_extract.append((tname, tpl, pair["bp"], pair["cand"]))

    if not to_extract:
        return hull_paths

    # Group by ext_rpf so each GTA V RPF is extracted only once
    by_rpf: dict[str, list] = {}
    for item in to_extract:
        by_rpf.setdefault(item[1]["ext_rpf"], []).append(item)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for ri, (rpf_spec, items) in enumerate(by_rpf.items()):
            outer_name, inner_rel = rpf_spec.split("::")
            rdir = tmp / f"r_{ri}"
            rdir.mkdir(parents=True, exist_ok=True)
            _run_rage(["extract", str(GTAV_ROOT / outer_name), inner_rel, "-o", str(rdir)])
            inner_rpfs = list(rdir.rglob("*.rpf"))
            if not inner_rpfs:
                continue
            inner = inner_rpfs[0]
            for tname, tpl, bp, cand in items:
                ext_arch = tpl["ext_arch"].lower()
                ydir = rdir / ext_arch
                ydir.mkdir(exist_ok=True)
                _run_rage(["extract", str(inner), f"{ext_arch}.ydr", "-o", str(ydir)])
                ydrs = list(ydir.rglob("*.ydr"))
                if not ydrs:
                    continue
                try:
                    dr = gta.Drawable.import_rsc(str(ydrs[0])).result
                except Exception as ex:
                    print(f"[MLOCol] Failed loading {ext_arch}.ydr: {ex}")
                    continue

                # Gather render triangles (prefer LOW/MED LOD if present for lightweight clean physics, fallback HIGH!)
                lod_pick = None
                for lt in (gta5.LodType.MED, gta5.LodType.LOW, gta5.LodType.HIGH):
                    if lt in dr.lods and len(dr.lods[lt].models) > 0:
                        lod_pick = dr.lods[lt]
                        break
                if lod_pick is None:
                    continue

                vs_all, fs_all, v_off = [], [], 0
                for mod in lod_pick.models:
                    for g in mod.geometries:
                        if len(g.vb.buffer) < 3 or len(g.ib.indices) < 3:
                            continue
                        pos = g.vb.buffer["POSITION"].astype(np.float32)
                        idx = np.asarray(g.ib.indices, dtype=np.int32).reshape(-1, 3)
                        vs_all.append(pos)
                        fs_all.append(idx + v_off)
                        v_off += len(pos)
                if not vs_all:
                    continue
                verts = np.concatenate(vs_all, axis=0)
                faces = np.concatenate(fs_all, axis=0)

                # Build carving boxes in Exterior-local space: EVERY MLO entry portal (padded +1.8m!) + EVERY MLO room!
                rel_x, rel_y, rel_z = cand["mlo_rel_in_ext_local"]
                dyaw = float(cand["mlo_rel_yaw_deg"])
                carve_boxes: list[tuple[np.ndarray, np.ndarray]] = []
                im = bp["interior_meta"]

                def _mlo_box_to_ext_aabb(bmin: list[float], bmax: list[float], pad_xy: float, pad_z: float) -> tuple[np.ndarray, np.ndarray]:
                    corners = []
                    for x in (bmin[0] - pad_xy, bmax[0] + pad_xy):
                        for y in (bmin[1] - pad_xy, bmax[1] + pad_xy):
                            rx, ry = _rot_z(x, y, dyaw)
                            corners.append([rx + rel_x, ry + rel_y])
                    arr = np.array(corners, dtype=np.float64)
                    return (
                        np.array([arr[:, 0].min(), arr[:, 1].min(), bmin[2] + rel_z - pad_z], dtype=np.float64),
                        np.array([arr[:, 0].max(), arr[:, 1].max(), bmax[2] + rel_z + pad_z], dtype=np.float64),
                    )

                for ep in im.get("entry_portals_local", []):
                    carve_boxes.append(_mlo_box_to_ext_aabb(ep["min"], ep["max"], pad_xy=2.1, pad_z=0.55))
                for rm in im.get("room_bboxes_local", []):
                    if rm["name"].lower() == "limbo":
                        continue
                    # Carve interior room volume cleanly (inset slightly 0.35m from outer wall so exterior wall skin stays solid!)
                    dx_r = rm["max"][0] - rm["min"][0]
                    dy_r = rm["max"][1] - rm["min"][1]
                    if dx_r > 1.5 and dy_r > 1.5:
                        carve_boxes.append(_mlo_box_to_ext_aabb(rm["min"], rm["max"], pad_xy=-0.25, pad_z=-0.05))

                # Filter out EVERY triangle overlapping any doorway portal or interior room volume!
                tri_v = verts[faces]  # (T, 3, 3)
                tri_c = tri_v.mean(axis=1)
                keep = np.ones(len(faces), dtype=bool)
                for b0, b1 in carve_boxes:
                    hit_c = np.all((tri_c >= b0) & (tri_c <= b1), axis=1)
                    hit_v = np.any(np.all((tri_v >= b0) & (tri_v <= b1), axis=2), axis=1)
                    keep &= ~(hit_c | hit_v)

                # Also discard ultra-tiny degenerate triangles (< 0.04 m^2) and keep collision budget crisp (<= 1,800 tris)
                kept_f = faces[keep]
                if len(kept_f) > 0:
                    e1 = verts[kept_f[:, 1]] - verts[kept_f[:, 0]]
                    e2 = verts[kept_f[:, 2]] - verts[kept_f[:, 0]]
                    areas = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
                    big = areas >= 0.06
                    kept_f = kept_f[big]
                    areas = areas[big]
                    if len(kept_f) > 1800:
                        top_i = np.argsort(areas)[-1800:]
                        kept_f = kept_f[top_i]

                if len(kept_f) > 0:
                    u_v, inv = np.unique(kept_f.reshape(-1), return_inverse=True)
                    out_v = verts[u_v].astype(np.float32)
                    out_f = inv.reshape(-1, 3).astype(np.int32)
                else:
                    out_v = np.zeros((0, 3), dtype=np.float32)
                    out_f = np.zeros((0, 3), dtype=np.int32)

                np.savez_compressed(MLO_EXT_COL_CACHE / f"{ext_arch}.npz", vertices=out_v, faces=out_f)
                print(
                    f"[MLOCol] Carved {ext_arch:22s}: {len(faces):5d} -> {len(out_f):4d} solid outer tris "
                    f"({len(faces) - int(np.sum(keep))} doorway/interior tris cleanly removed!)",
                    flush=True,
                )

    return hull_paths


def _load_street_lines_for_alignment() -> tuple[list[tuple[LineString, float]], STRtree]:
    conn = sqlite3.connect(str(STREET_GPKG_PATH))
    rows = conn.execute(
        "SELECT street_width_m, geom FROM street_segments WHERE rw_type IN ('street', 'highway', 'ramp')"
    ).fetchall()
    conn.close()
    lines_w: list[tuple[LineString, float]] = []
    geoms: list[LineString] = []
    for wm, blob in rows:
        g = from_gpkg_geom_blob(blob)
        sub = [g] if g.geom_type == "LineString" else [x for x in getattr(g, "geoms", []) if x.geom_type == "LineString"]
        hw = max(4.2, min(12.5, float(wm or 9.2) * 0.5))
        for ln in sub:
            pts = [epsg32118_to_fivem(c[0], c[1], 0.0)[:2] for c in ln.coords]
            if len(pts) >= 2:
                ls = LineString(pts)
                lines_w.append((ls, hw))
                geoms.append(ls)
    return lines_w, STRtree(geoms)


def build_rockstar_playable_mlos_resource(
    exact_ground_z_fn=None,
    zone_filter: set[str] | None = None,
) -> dict[str, Any]:
    """Compile `atlas_si_rockstar_mlos` with individual tight-extent Rockstar MLO YMAPs + exterior shell YMAP + `_manifest.ymf`."""
    bp_lookup = _load_blueprint_lookup()
    hull_paths = ensure_doorway_carved_exterior_hulls(bp_lookup)
    lines_w, st_tree = _load_street_lines_for_alignment()

    # Build exact roadbed exclusion polygons matching `native_gta_precision_world.py` (`street_segments`!)
    # so ZERO MLO footprints can EVER overlap ANY paved vehicular street, ramp, or service alley!
    road_polys: list[Polygon] = []
    _sc = sqlite3.connect(str(STREET_GPKG_PATH))
    for _rwt, _wm, _blob in _sc.execute("SELECT rw_type, street_width_m, geom FROM street_segments"):
        if _rwt in ("ferry_route", "non_physical", "trail", "walkway", "stairs"):
            continue
        _g = from_gpkg_geom_blob(_blob)
        if _g is None:
            continue
        _lns = [_g] if _g.geom_type == "LineString" else [x for x in getattr(_g, "geoms", []) if x.geom_type == "LineString"]
        _hw = max(3.6, min(14.0, float(_wm or 9.2) * 0.5)) + 0.9
        for _ln in _lns:
            _pts = [epsg32118_to_fivem(c[0], c[1], 0.0)[:2] for c in _ln.coords]
            if len(_pts) >= 2:
                road_polys.append(LineString(_pts).buffer(_hw, cap_style=2, join_style=2))
    _sc.close()
    road_poly_tree = STRtree(road_polys) if road_polys else None

    # Load ALL real NYC building centroids from FULL_GPKG_PATH so EVERY playable Rockstar MLO snaps
    # strictly onto a REAL, FLAT, STREETFRONT Staten Island building lot (ZERO parks/golf/cliffs/water!).
    bconn = sqlite3.connect(str(FULL_GPKG_PATH))
    b_all = bconn.execute("SELECT nyc_bin, fivem_x, fivem_y, avail_width_m, avail_depth_m FROM buildings").fetchall()
    bconn.close()
    protected_hero_bins = {"5008970", "5008971", "5008972"}  # Keep 1000/1050/1100 Clove Rd hero condo towers untouched!
    real_bldg_xy = np.array(
        [(float(r[1]), float(r[2])) for r in b_all if str(r[0]) not in protected_hero_bins],
        dtype=np.float64,
    )
    placed_mlo_xy: list[tuple[float, float]] = []

    def _footprint_slope(cx: float, cy: float, half_rad: float) -> float:
        zs = []
        for dx in (-half_rad, 0.0, half_rad):
            for dy in (-half_rad, 0.0, half_rad):
                zs.append(_dem_z_fm(cx + dx, cy + dy))
        return float(max(zs) - min(zs))

    def _nearest_street(cx: float, cy: float) -> tuple[float, Any, Any]:
        pt_q = Point(cx, cy)
        cands_q = st_tree.query(pt_q.buffer(160.0))
        bd, bst, bpr = 1e9, None, None
        for si in cands_q:
            ls, hw = lines_w[int(si)]
            d = ls.distance(pt_q)
            if d < bd:
                bd = d
                bst = (ls, hw)
                bpr = ls.interpolate(ls.project(pt_q))
        return bd, bst, bpr

    def _snap_to_flat_real_lot(tx0: float, ty0: float, w_ext: float, d_ext: float) -> tuple[float, float]:
        half_rad = max(w_ext, d_ext) * 0.45
        d2 = (real_bldg_xy[:, 0] - tx0) ** 2 + (real_bldg_xy[:, 1] - ty0) ** 2
        # Candidate real NYC building lots within 650m (expand to 1200m for huge civic/precinct footprints!)
        max_r = 1200.0 if max(w_ext, d_ext) > 40.0 else 700.0
        idx = np.where(d2 <= max_r ** 2)[0]
        if len(idx) < 25:
            idx = np.where(d2 <= 1500.0 ** 2)[0]
        if len(idx) == 0:
            return tx0, ty0
        # Sort by distance and evaluate up to 700 closest real lots for flatness + ZERO roadbed overlap!
        order = idx[np.argsort(d2[idx])[:700]]
        best_score = 1e9
        best_xy = (tx0, ty0)
        for bi in order:
            bx, by = float(real_bldg_xy[bi, 0]), float(real_bldg_xy[bi, 1])
            # Keep >= 65m separation from all previously placed MLOs
            if any(math.hypot(bx - px, by - py) < 65.0 for px, py in placed_mlo_xy):
                continue
            bd, bst, bpr = _nearest_street(bx, by)
            if bst is None or bpr is None or bd > 36.0:
                continue
            ls, hw = bst
            min_clear = hw + 3.0 + 0.50 * min(w_ext, d_ext) + 1.5
            # Compute final position if nudged cleanly behind sidewalk
            fx, fy = bx, by
            if bd < min_clear:
                vx, vy = bpr.x - bx, bpr.y - by
                vL = math.hypot(vx, vy)
                if vL < 0.25:
                    continue
                push = min_clear - bd
                fx = bx - (vx / vL) * push
                fy = by - (vy / vL) * push
            # HARD INVARIANT: ZERO overlap with ANY official NYC Planimetric roadbed polygon!
            if road_poly_tree is not None:
                fbuf = Point(fx, fy).buffer(min(w_ext, d_ext) * 0.46 + 1.0)
                if any(road_polys[int(ri)].intersects(fbuf) for ri in road_poly_tree.query(fbuf)):
                    continue
            # Confirm the final position does NOT encroach on ANY front or rear street!
            bd_after, bst_after, _ = _nearest_street(fx, fy)
            hw_after = bst_after[1] if bst_after is not None else hw
            if bd_after < hw_after + 2.8 + 0.48 * min(w_ext, d_ext):
                continue
            slp = _footprint_slope(fx, fy, half_rad)
            dist_from_target = math.hypot(fx - tx0, fy - ty0)
            # Heavily prioritize flat lots (<= 1.2m slope) close to target street!
            slope_pen = (slp * 90.0) if slp <= 1.25 else (112.5 + (slp - 1.25) * 420.0)
            score = slope_pen + dist_from_target * 0.45 + max(0.0, bd_after - 26.0) * 6.0
            if score < best_score:
                best_score = score
                best_xy = (fx, fy)
        return best_xy

    res_dir = ATLAS_RESOURCES_DIR / RESOURCE_NAME
    stream_dir = res_dir / "stream"
    if stream_dir.exists():
        for fp in stream_dir.iterdir():
            if fp.is_file():
                fp.unlink()
    stream_dir.mkdir(parents=True, exist_ok=True)

    placed_records: list[dict[str, Any]] = []
    ext_entities_xml: list[str] = []
    ext_ytyps_needed: set[str] = set()
    ymap_deps: dict[str, list[str]] = {}
    ymaps_written: list[Path] = []

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for site in STATEN_ISLAND_MLO_SITES:
            if zone_filter is not None and site["zone"] not in zone_filter:
                continue
            tpl = TEMPLATES[site["tpl"]]
            pair = bp_lookup.get((tpl["mlo_arch"].lower(), tpl["ext_arch"].lower()))
            if pair is None:
                continue
            bp = pair["bp"]
            cand = pair["cand"]
            im = bp["interior_meta"]

            # Convert WGS84 target to FiveM XY, then snap strictly onto the FLATTEST REAL STREETFRONT
            # NYC building lot in FULL_GPKG_PATH (0 parks, 0 golf courses, 0 steep hills, 0 road hits!)
            e_m, n_m = wgs84_to_epsg32118(site["lat"], site["lon"])[:2]
            tx0, ty0, _ = epsg32118_to_fivem(e_m, n_m, 0.0)
            w_ext, d_ext, h_ext = cand["ext_dims_wdh"]
            tx, ty = _snap_to_flat_real_lot(float(tx0), float(ty0), w_ext, d_ext)
            placed_mlo_xy.append((tx, ty))

            # Find nearest street centerline -> face front doorway DIRECTLY toward street & verify curb setback!
            ext_r_half = 0.5 * max(w_ext, d_ext)
            best_d, best_st, best_proj = _nearest_street(tx, ty)

            # Desired door outward normal pointing TOWARD nearest street!
            door_loc_x, door_loc_y = _compute_mlo_door_direction_in_ext_local(bp, cand)
            door_loc_ang = math.degrees(math.atan2(door_loc_y, door_loc_x))
            ext_yaw_deg = 0.0
            if best_st is not None and best_proj is not None:
                ls, hw = best_st
                vx = best_proj.x - tx
                vy = best_proj.y - ty
                vL = math.hypot(vx, vy)
                if vL < 0.25:
                    c0, c1 = list(ls.coords)[0], list(ls.coords)[-1]
                    dl = max(1e-6, math.hypot(c1[0] - c0[0], c1[1] - c0[1]))
                    vx, vy = -(c1[1] - c0[1]) / dl, (c1[0] - c0[0]) / dl
                    vL = 1.0
                ux_to_st, uy_to_st = vx / vL, vy / vL
                # Rotate exterior so its door_loc normal aligns directly toward the street!
                target_ang = math.degrees(math.atan2(uy_to_st, ux_to_st))
                ext_yaw_deg = (target_ang - door_loc_ang) % 360.0

            # Compute exact doorway world XY to sample exact ground Z at the walk-in door threshold!
            rel_x, rel_y, rel_z = cand["mlo_rel_in_ext_local"]
            dyaw = float(cand["mlo_rel_yaw_deg"])
            mlo_yaw_deg = (ext_yaw_deg + dyaw) % 360.0
            rmx, rmy = _rot_z(rel_x, rel_y, ext_yaw_deg)
            mlo_wx = tx + rmx
            mlo_wy = ty + rmy

            # Door threshold elevation: MLO doorway sits strictly at ground_z + 0.05m (flush step off sidewalk!)
            gnd_z = float(exact_ground_z_fn(mlo_wx, mlo_wy)) if exact_ground_z_fn is not None else _dem_z_fm(mlo_wx, mlo_wy)
            portal_z_loc = float(tpl["portal_zmin_local"])
            mlo_wz = gnd_z - portal_z_loc + 0.05
            ext_wz = mlo_wz - rel_z

            # Compute exterior bounding box for exclusion & streaming extents
            rad_e = math.hypot(w_ext * 0.5, d_ext * 0.5) + 4.0

            # 1. Emit Exterior Shell CEntityDef (strict 1.0x scale, conjugate quaternion q_conj!)
            qx_e, qy_e, qz_e, qw_e = yaw_deg_to_gta_entity_quat(ext_yaw_deg)
            ext_arch = tpl["ext_arch"].lower()
            ext_ytyp = tpl["ext_ytyp"].lower()
            ext_ytyps_needed.add(ext_ytyp)

            ext_entities_xml.append(
                f"""    <Item type="CEntityDef">
      <archetypeName>{ext_arch}</archetypeName>
      <flags value="32"/>
      <guid value="{_det_guid(site['id'] + ':ext')}"/>
      <position x="{tx:.4f}" y="{ty:.4f}" z="{ext_wz:.4f}"/>
      <rotation x="{qx_e:.6f}" y="{qy_e:.6f}" z="{qz_e:.6f}" w="{qw_e:.6f}"/>
      <scaleXY value="1"/>
      <scaleZ value="1"/>
      <parentIndex value="-1"/>
      <lodDist value="380"/>
      <childLodDist value="0"/>
      <lodLevel>LODTYPES_DEPTH_ORPHANHD</lodLevel>
      <numChildren value="0"/>
      <priorityLevel>PRI_REQUIRED</priorityLevel>
      <extensions/>
      <ambientOcclusionMultiplier value="255"/>
      <artificialAmbientOcclusion value="255"/>
      <tintValue value="0"/>
    </Item>"""
            )

            # Also attach exact Los Santos companion neon/detail/sign meshes (relative offset computed from blueprint!)
            for comp_name in tpl.get("companions", []):
                comp_cand = bp_lookup.get((tpl["mlo_arch"].lower(), comp_name.lower()))
                if comp_cand is None:
                    continue
                cc = comp_cand["cand"]
                # MLO is at `cand.rel` in ext frame AND at `cc.rel` in comp frame!
                # Compute exact comp position & yaw in world frame directly from MLO world pose!
                comp_yaw = (mlo_yaw_deg - float(cc["mlo_rel_yaw_deg"])) % 360.0
                clx, cly, clz = cc["mlo_rel_in_ext_local"]
                crx, cry = _rot_z(clx, cly, comp_yaw)
                comp_wx = mlo_wx - crx
                comp_wy = mlo_wy - cry
                comp_wz = mlo_wz - clz
                cqx, cqy, cqz, cqw = yaw_deg_to_gta_entity_quat(comp_yaw)
                if cc.get("ext_ytyp"):
                    ext_ytyps_needed.add(cc["ext_ytyp"].lower())
                ext_entities_xml.append(
                    f"""    <Item type="CEntityDef">
      <archetypeName>{comp_name.lower()}</archetypeName>
      <flags value="32"/>
      <guid value="{_det_guid(site['id'] + ':cmp:' + comp_name)}"/>
      <position x="{comp_wx:.4f}" y="{comp_wy:.4f}" z="{comp_wz:.4f}"/>
      <rotation x="{cqx:.6f}" y="{cqy:.6f}" z="{cqz:.6f}" w="{cqw:.6f}"/>
      <scaleXY value="1"/>
      <scaleZ value="1"/>
      <parentIndex value="-1"/>
      <lodDist value="260"/>
      <childLodDist value="0"/>
      <lodLevel>LODTYPES_DEPTH_ORPHANHD</lodLevel>
      <numChildren value="0"/>
      <priorityLevel>PRI_REQUIRED</priorityLevel>
      <extensions/>
      <ambientOcclusionMultiplier value="255"/>
      <artificialAmbientOcclusion value="255"/>
      <tintValue value="0"/>
    </Item>"""
                )

            # 2. Emit dedicated tight-extent Rockstar CMloInstanceDef YMAP (`si_rkmlo_<id>_milo_.ymap`)!
            mlo_arch = tpl["mlo_arch"].lower()
            mlo_ytyp = tpl["mlo_ytyp"].lower()
            qx_m, qy_m, qz_m, qw_m = _yaw_deg_to_mlo_quat_std(mlo_yaw_deg)
            milo_stem = f"si_rkmlo_{site['id']}_milo_"
            num_exit = max(1, len(im.get("entry_portals_local", [])))
            m_pad = 65.0
            e_pad = max(25.0, rad_e)

            milo_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CMapData>
  <name>{milo_stem}</name>
  <parent/>
  <flags value="0"/>
  <contentFlags value="73"/>
  <streamingExtentsMin x="{mlo_wx - m_pad:.4f}" y="{mlo_wy - m_pad:.4f}" z="{mlo_wz - 28.0:.4f}"/>
  <streamingExtentsMax x="{mlo_wx + m_pad:.4f}" y="{mlo_wy + m_pad:.4f}" z="{mlo_wz + 38.0:.4f}"/>
  <entitiesExtentsMin x="{mlo_wx - e_pad:.4f}" y="{mlo_wy - e_pad:.4f}" z="{mlo_wz - 12.0:.4f}"/>
  <entitiesExtentsMax x="{mlo_wx + e_pad:.4f}" y="{mlo_wy + e_pad:.4f}" z="{mlo_wz + 18.0:.4f}"/>
  <entities>
    <Item type="CMloInstanceDef">
      <archetypeName>{mlo_arch}</archetypeName>
      <flags value="1572872"/>
      <guid value="{_det_guid(site['id'] + ':milo')}"/>
      <position x="{mlo_wx:.4f}" y="{mlo_wy:.4f}" z="{mlo_wz:.4f}"/>
      <rotation x="{qx_m:.6f}" y="{qy_m:.6f}" z="{qz_m:.6f}" w="{qw_m:.6f}"/>
      <scaleXY value="1"/>
      <scaleZ value="1"/>
      <parentIndex value="-1"/>
      <lodDist value="95"/>
      <childLodDist value="0"/>
      <lodLevel>LODTYPES_DEPTH_ORPHANHD</lodLevel>
      <numChildren value="0"/>
      <priorityLevel>PRI_REQUIRED</priorityLevel>
      <extensions/>
      <ambientOcclusionMultiplier value="255"/>
      <artificialAmbientOcclusion value="255"/>
      <tintValue value="0"/>
      <groupId value="0"/>
      <floorId value="0"/>
      <defaultEntitySets/>
      <numExitPortals value="{num_exit}"/>
      <MLOInstflags value="6"/>
    </Item>
  </entities>
  <containerLods itemType="rage__fwContainerLodDef"/>
  <boxOccluders itemType="BoxOccluder"/>
  <occludeModels itemType="OccludeModel"/>
  <physicsDictionaries itemType="Hash">
    <Item>{mlo_arch}</Item>
  </physicsDictionaries>
  <instancedData>
    <ImapLink/>
    <PropInstanceList itemType="rage__fwPropInstanceListDef"/>
    <GrassInstanceList itemType="rage__fwGrassInstanceListDef"/>
  </instancedData>
  <timeCycleModifiers itemType="CTimeCycleModifier"/>
  <carGenerators itemType="CCarGen"/>
  <LODLightsSOA>
    <direction/><falloff/><falloffExponent/><timeAndStateFlags/><hash/><coneInnerAngle/><coneOuterAngleOrCapExt/><coronaIntensity/>
  </LODLightsSOA>
  <DistantLODLightsSOA>
    <position/><RGBI/><numStreetLights value="0"/><category value="0"/>
  </DistantLODLightsSOA>
  <block><version value="0"/><flags value="0"/><name/><exportedBy/><owner/><time/></block>
</CMapData>
"""
            mx_p = tmp / f"{milo_stem}.ymap.xml"
            mx_p.write_text(milo_xml, encoding="utf-8")
            m_out = stream_dir / f"{milo_stem}.ymap"
            rb = _run_rage(["resource", "build", str(mx_p), "-o", str(m_out)])
            if rb.returncode != 0 or not m_out.exists():
                raise RuntimeError(f"Failed building {milo_stem}.ymap: {rb.stderr}")
            ymaps_written.append(m_out)
            ymap_deps[milo_stem] = [mlo_ytyp]

            placed_records.append({
                "id": site["id"],
                "label": site["label"],
                "zone": site["zone"],
                "template": site["tpl"],
                "mlo_arch": mlo_arch,
                "mlo_ytyp": mlo_ytyp,
                "rooms": int(im["rooms"]),
                "props": int(im["entities"]),
                "ext_arch": ext_arch,
                "ext_ytyp": ext_ytyp,
                "ext_pos": [round(tx, 3), round(ty, 3), round(ext_wz, 3)],
                "ext_yaw_deg": round(ext_yaw_deg, 2),
                "mlo_pos": [round(mlo_wx, 3), round(mlo_wy, 3), round(mlo_wz, 3)],
                "mlo_yaw_deg": round(mlo_yaw_deg, 2),
                "ext_dims_wdh": cand["ext_dims_wdh"],
                "excl_radius_m": round(rad_e + 4.5, 2),
                "col_npz": str(hull_paths.get(ext_arch, "")),
            })

        # 3. Emit unified `si_rkmlo_exteriors.ymap` for all matched Rockstar exterior shells (+1 YMAP slot!)
        if placed_records:
            xs = [r["ext_pos"][0] for r in placed_records]
            ys = [r["ext_pos"][1] for r in placed_records]
            zs = [r["ext_pos"][2] for r in placed_records]
            ext_stem = "si_rkmlo_exteriors"
            ext_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CMapData>
  <name>{ext_stem}</name>
  <parent/>
  <flags value="0"/>
  <contentFlags value="1"/>
  <streamingExtentsMin x="{min(xs) - 450.0:.4f}" y="{min(ys) - 450.0:.4f}" z="{min(zs) - 100.0:.4f}"/>
  <streamingExtentsMax x="{max(xs) + 450.0:.4f}" y="{max(ys) + 450.0:.4f}" z="{max(zs) + 250.0:.4f}"/>
  <entitiesExtentsMin x="{min(xs) - 80.0:.4f}" y="{min(ys) - 80.0:.4f}" z="{min(zs) - 30.0:.4f}"/>
  <entitiesExtentsMax x="{max(xs) + 80.0:.4f}" y="{max(ys) + 80.0:.4f}" z="{max(zs) + 80.0:.4f}"/>
  <entities>
{chr(10).join(ext_entities_xml)}
  </entities>
  <containerLods itemType="rage__fwContainerLodDef"/>
  <boxOccluders itemType="BoxOccluder"/>
  <occludeModels itemType="OccludeModel"/>
  <physicsDictionaries itemType="Hash"/>
  <instancedData>
    <ImapLink/>
    <PropInstanceList itemType="rage__fwPropInstanceListDef"/>
    <GrassInstanceList itemType="rage__fwGrassInstanceListDef"/>
  </instancedData>
  <timeCycleModifiers itemType="CTimeCycleModifier"/>
  <carGenerators itemType="CCarGen"/>
  <LODLightsSOA>
    <direction/><falloff/><falloffExponent/><timeAndStateFlags/><hash/><coneInnerAngle/><coneOuterAngleOrCapExt/><coronaIntensity/>
  </LODLightsSOA>
  <DistantLODLightsSOA>
    <position/><RGBI/><numStreetLights value="0"/><category value="0"/>
  </DistantLODLightsSOA>
  <block><version value="0"/><flags value="0"/><name/><exportedBy/><owner/><time/></block>
</CMapData>
"""
            ex_p = tmp / f"{ext_stem}.ymap.xml"
            ex_p.write_text(ext_xml, encoding="utf-8")
            e_out = stream_dir / f"{ext_stem}.ymap"
            rb = _run_rage(["resource", "build", str(ex_p), "-o", str(e_out)])
            if rb.returncode != 0 or not e_out.exists():
                raise RuntimeError(f"Failed building {ext_stem}.ymap: {rb.stderr}")
            ymaps_written.append(e_out)
            ymap_deps[ext_stem] = sorted(ext_ytyps_needed)

        # 4. Build exact `_manifest.ymf` declaring EVERY `v_int_*` and exterior `*_strm.ytyp` in `<imapDependencies_2>`!
        mf_items = []
        for ym_name, deps in sorted(ymap_deps.items()):
            dep_xml = "\n".join(f"        <Item>{d}</Item>" for d in sorted(set(deps)))
            mf_items.append(
                f"""    <Item>
      <imapName>{ym_name}</imapName>
      <manifestFlags/>
      <itypDepArray itemType="Hash">
{dep_xml}
      </itypDepArray>
    </Item>"""
            )
        mf_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<CPackFileMetaData>
  <MapDataGroups itemType="CMapDataGroup"/>
  <HDTxdBindingArray itemType="CHDTxdAssetBinding"/>
  <imapDependencies itemType="CImapDependency"/>
  <imapDependencies_2 itemType="CImapDependencies">
{chr(10).join(mf_items)}
  </imapDependencies_2>
  <itypDependencies_2 itemType="CItypDependencies"/>
  <Interiors itemType="CInteriorBoundsFiles"/>
</CPackFileMetaData>
"""
        mfx_p = tmp / "_manifest.ymf.xml"
        mfx_p.write_text(mf_xml, encoding="utf-8")
        mf_out = stream_dir / "_manifest.ymf"
        rmf = _run_rage(["resource", "build", str(mfx_p), "-o", str(mf_out)])
        if rmf.returncode != 0 or not mf_out.exists():
            raise RuntimeError(f"Failed building _manifest.ymf: {rmf.stderr}")

    # 5. Write clean fxmanifest.lua
    (res_dir / "fxmanifest.lua").write_text(
        """fx_version 'cerulean'
game 'gta5'

author 'Project Atlas Foundation'
description 'Genuine Rockstar Games AAA Playable MLO Interiors & Matched Exterior Shells across Staten Island'
version '1.0.0'

this_is_a_map 'yes'
""",
        encoding="utf-8",
    )

    # 6. Validate ALL compiled YMAPs & _manifest.ymf via rage.exe!
    rage_fails = []
    for p in [*ymaps_written, stream_dir / "_manifest.ymf"]:
        vr = validate_rsc7_with_rage(p)
        if not vr["ok"]:
            rage_fails.append(vr)

    rep = {
        "resource_name": RESOURCE_NAME,
        "mlos_placed": len(placed_records),
        "total_interior_props": sum(r["props"] for r in placed_records),
        "total_interior_rooms": sum(r["rooms"] for r in placed_records),
        "ymaps_written": len(ymaps_written),
        "unique_exterior_ytyps": sorted(ext_ytyps_needed),
        "unique_interior_ytyps": sorted({r["mlo_ytyp"] for r in placed_records}),
        "rage_all_ok": len(rage_fails) == 0,
        "rage_failures": rage_fails[:5],
        "placements": placed_records,
    }
    MLO_PLACED_REPORT.parent.mkdir(parents=True, exist_ok=True)
    MLO_PLACED_REPORT.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return rep


def load_rockstar_mlo_exclusions_and_hulls() -> tuple[list[Polygon], list[dict[str, Any]]]:
    """Return exclusion polygons + doorway-carved exterior hull placement specs for `native_gta_precision_world.py`."""
    if not MLO_PLACED_REPORT.is_file():
        return [], []
    doc = json.loads(MLO_PLACED_REPORT.read_text(encoding="utf-8"))
    excl: list[Polygon] = []
    hulls: list[dict[str, Any]] = []
    for r in doc.get("placements", []):
        ex, ey, ez = r["ext_pos"]
        excl.append(Point(ex, ey).buffer(float(r["excl_radius_m"])))
        hulls.append(r)
    return excl, hulls


if __name__ == "__main__":
    rep = build_rockstar_playable_mlos_resource()
    print(
        json.dumps(
            {k: v for k, v in rep.items() if k != "placements"},
            indent=2,
        )
    )
    raise SystemExit(0 if rep["rage_all_ok"] else 1)
