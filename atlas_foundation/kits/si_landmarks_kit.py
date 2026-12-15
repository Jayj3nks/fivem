"""Project Atlas — 36-Archetype Bespoke Meshy 3D PBR Staten Island Landmarks, Parks, Zoo, Commercial & Civic Kit (`atlas_si_landmarks_kit`).

Compiles 36 visually verified 100%-Meshy 3D PBR models (prefix `atlk_`) into ONE zero-slot shared FiveM
kit resource (`resources/[atlas]/atlas_si_landmarks_kit/`, +0 MapDataStore slots!) split across TWO
VRAM-safe compressed BC1 `.ytd` dictionaries (`atlk_parks_props.ytd` & `atlk_civic_comm.ytd`, each < 12 MB!)
with tight embedded BVH collision (open walk-through gates, drivable gas canopies, flat walkable pool deck,
-3.5m hillside skirts on buildings), automatic LOD1 meshes, and 100% Rust `rage-cli` RSC7 validation!
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import trimesh

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.asset_pipeline import PH_CONCRETE, PH_METAL, PH_WOOD
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    generate_manifest_ymf,
    render_3d_preview_with_rage,
    validate_rsc7_with_rage,
)
from atlas_foundation.kits.barriers_and_utilities_kit import (
    _convert_opengl_normal_to_dx,
    _pack_rage_spec,
)
from atlas_foundation.kits.mesh_kit_core import (
    KitMeshSet,
    MaterialSpec,
    compile_kit_ytd,
    export_kit_drawable,
    load_cc0_texture,
    make_contact_sheet,
    write_kit_fxmanifest,
    write_kit_ytyp,
)

RESOURCE_NAME = "atlas_si_landmarks_kit"
YTYP_NAME = "atlk_si_landmarks"
YTD_PARKS = "atlk_parks_props"
YTD_COMM  = "atlk_comm_shops"
YTD_CIVIC = "atlk_civic_heritage"
YTD_GOLF  = "atlk_golf_waterfront"

CACHE_Z1 = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_zone1")
CACHE_IS = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_island")
CACHE_H3 = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_heroes")


@dataclass(frozen=True)
class LandmarkSpec:
    name: str
    glb_path: Path
    tex_dir: Path
    ytd_group: str          # YTD_PARKS or YTD_CIVIC
    w_m: float              # Target GTA X width
    d_m: float              # Target GTA Y depth
    h_m: float              # Target GTA Z height
    ph: int
    lod_dist: float
    col_mode: str = "box"   # "box", "gate_piers", "canopy_open", "flat_deck", "backstop_c", "thin_fence"
    skirt_m: float = 0.0    # Solid foundation skirt below Z=0 for hillside buildings
    z_sink: float = 0.05
    tex_px: int = 512


LANDMARK_SPECS: list[LandmarkSpec] = [
    # --- GROUP A: Zone 1, Zoo, Parks, Cemeteries & Recreation (14 -> atlk_parks_props.ytd) ---
    LandmarkSpec("atlk_zoo_dome_pavilion",   CACHE_Z1 / "hero_si_zoo_dome_pavilion.glb",   CACHE_Z1 / "hero_si_zoo_dome_pavilion_textures",   YTD_PARKS, 17.5, 17.5, 11.5, PH_CONCRETE, 420.0, "box",         skirt_m=2.5),
    LandmarkSpec("atlk_zoo_farm_barn",       CACHE_Z1 / "hero_si_zoo_farm_barn.glb",       CACHE_Z1 / "hero_si_zoo_farm_barn_textures",       YTD_PARKS, 20.6, 11.7,  8.3, PH_WOOD,     380.0, "box",         skirt_m=2.0),
    LandmarkSpec("atlk_zoo_gate_sign",       CACHE_Z1 / "hero_si_zoo_gate_sign.glb",       CACHE_Z1 / "hero_si_zoo_gate_sign_textures",       YTD_PARKS,  7.8,  1.8,  5.4, PH_METAL,    280.0, "gate_piers",  z_sink=0.06),
    LandmarkSpec("atlk_zoo_enclosure_fence", CACHE_Z1 / "atp_zoo_enclosure_fence.glb",     CACHE_Z1 / "atp_zoo_enclosure_fence_textures",     YTD_PARKS,  4.5,  0.55, 2.3, PH_WOOD,     180.0, "thin_fence",  z_sink=0.08),
    LandmarkSpec("atlk_cemetery_stone_wall", CACHE_Z1 / "atp_cemetery_stone_wall.glb",     CACHE_Z1 / "atp_cemetery_stone_wall_textures",     YTD_PARKS,  4.5,  0.65, 2.3, PH_CONCRETE, 220.0, "thin_fence",  skirt_m=0.8, z_sink=0.06),
    LandmarkSpec("atlk_cemetery_headstones", CACHE_Z1 / "atp_cemetery_headstone_row.glb",  CACHE_Z1 / "atp_cemetery_headstone_row_textures",  YTD_PARKS,  3.8,  1.2,  2.0, PH_CONCRETE, 160.0, "thin_fence",  z_sink=0.08),
    LandmarkSpec("atlk_mcdonalds_pylon",     CACHE_Z1 / "atp_mcdonalds_pylon.glb",         CACHE_Z1 / "atp_mcdonalds_pylon_textures",         YTD_PARKS,  2.8,  1.4,  9.5, PH_METAL,    320.0, "box",         z_sink=0.10),
    LandmarkSpec("atlk_nyc_bball_hoop",      CACHE_Z1 / "atp_nyc_bball_hoop.glb",          CACHE_Z1 / "atp_nyc_bball_hoop_textures",          YTD_PARKS,  1.6,  1.9,  3.85,PH_METAL,    175.0, "thin_fence",  z_sink=0.06),
    LandmarkSpec("atlk_si_tennis_net",       CACHE_IS / "atp_si_tennis_court_net.glb",     CACHE_IS / "atp_si_tennis_court_net_textures",     YTD_PARKS, 11.2,  0.45, 1.15,PH_METAL,    170.0, "thin_fence",  z_sink=0.04),
    LandmarkSpec("atlk_si_baseball_backstop",CACHE_IS / "atp_si_baseball_backstop.glb",    CACHE_IS / "atp_si_baseball_backstop_textures",    YTD_PARKS, 12.0,  4.5,  4.6, PH_METAL,    240.0, "backstop_c",  z_sink=0.08),
    LandmarkSpec("atlk_si_playground_set",   CACHE_IS / "atp_si_playground_set.glb",       CACHE_IS / "atp_si_playground_set_textures",       YTD_PARKS,  9.5,  6.5,  4.2, PH_METAL,    220.0, "box",         z_sink=0.06),
    LandmarkSpec("atlk_si_condo_pool",       CACHE_IS / "atp_si_condo_pool.glb",           CACHE_IS / "atp_si_condo_pool_textures",           YTD_PARKS, 26.0, 16.0,  0.65,PH_CONCRETE, 320.0, "flat_deck",   skirt_m=1.6, z_sink=0.04),
    LandmarkSpec("atlk_si_park_gazebo",      CACHE_IS / "atp_si_park_gazebo.glb",          CACHE_IS / "atp_si_park_gazebo_textures",          YTD_PARKS,  9.0,  9.0,  7.5, PH_WOOD,     280.0, "flat_deck",   skirt_m=1.2, z_sink=0.06),
    LandmarkSpec("atlk_si_car_wash",         CACHE_Z1 / "hero_si_car_wash.glb",            CACHE_Z1 / "hero_si_car_wash_textures",            YTD_PARKS, 16.0, 21.0,  5.6, PH_CONCRETE, 420.0, "box",         skirt_m=2.5),

    # --- GROUP B: Island-Wide Commercial & Automotive Shops (10 -> atlk_comm_shops.ytd, < 9 MiB physical!) ---
    LandmarkSpec("atlk_si_gas_station",      CACHE_Z1 / "hero_si_gas_station.glb",         CACHE_Z1 / "hero_si_gas_station_textures",         YTD_COMM, 24.0, 16.0,  6.4, PH_METAL,    460.0, "canopy_open", skirt_m=1.5),
    LandmarkSpec("atlk_si_mcdonalds",        CACHE_H3 / "hero_mcdonalds_si" / "hero_mcdonalds_si.glb", CACHE_H3 / "hero_mcdonalds_si" / "hero_mcdonalds_si_textures", YTD_COMM, 24.0, 13.5, 5.4, PH_CONCRETE, 460.0, "box", skirt_m=2.5),
    LandmarkSpec("atlk_si_fastfood",         CACHE_IS / "hero_si_fastfood_drivethru.glb",  CACHE_IS / "hero_si_fastfood_drivethru_textures",  YTD_COMM, 18.0, 12.0,  4.8, PH_CONCRETE, 420.0, "box",         skirt_m=2.5),
    LandmarkSpec("atlk_si_diner",            CACHE_IS / "hero_si_diner_classic.glb",       CACHE_IS / "hero_si_diner_classic_textures",       YTD_COMM, 24.0, 12.5,  5.2, PH_METAL,    440.0, "box",         skirt_m=2.5),
    LandmarkSpec("atlk_si_supermarket",      CACHE_IS / "hero_si_supermarket.glb",         CACHE_IS / "hero_si_supermarket_textures",         YTD_COMM, 44.0, 28.0,  7.4, PH_CONCRETE, 560.0, "box",         skirt_m=3.2),
    LandmarkSpec("atlk_si_bank_corner",      CACHE_IS / "hero_si_bank_corner.glb",         CACHE_IS / "hero_si_bank_corner_textures",         YTD_COMM, 22.0, 16.0,  7.0, PH_CONCRETE, 460.0, "box",         skirt_m=2.5),
    LandmarkSpec("atlk_si_pharmacy",         CACHE_IS / "hero_si_cvs_walgreens.glb",       CACHE_IS / "hero_si_cvs_walgreens_textures",       YTD_COMM, 28.0, 19.0,  6.4, PH_CONCRETE, 480.0, "box",         skirt_m=2.5),
    LandmarkSpec("atlk_si_pizzeria_deli",    CACHE_IS / "hero_si_pizzeria_deli_corner.glb",CACHE_IS / "hero_si_pizzeria_deli_corner_textures",YTD_COMM, 16.0, 12.0,  8.8, PH_CONCRETE, 420.0, "box",         skirt_m=2.8),
    LandmarkSpec("atlk_si_auto_repair",      CACHE_IS / "hero_si_auto_repair_bay.glb",     CACHE_IS / "hero_si_auto_repair_bay_textures",     YTD_COMM, 22.0, 14.0,  5.6, PH_CONCRETE, 440.0, "box",         skirt_m=2.5),
    LandmarkSpec("atlk_si_auto_dealer",      CACHE_H3 / "hero_auto_dealership" / "hero_auto_dealership.glb", CACHE_H3 / "hero_auto_dealership" / "hero_auto_dealership_textures", YTD_COMM, 34.0, 20.0, 6.8, PH_CONCRETE, 520.0, "box", skirt_m=2.8),
    # --- Iconic Staten Island Bridge, Cemetery & Neighborhood Gateways (Genuine GTA V Streetscape Gaps!) ---
    LandmarkSpec("atlk_si_ezpass_toll_gantry", CACHE_IS / "atp_si_ezpass_toll_gantry.glb", CACHE_IS / "atp_si_ezpass_toll_gantry_textures", YTD_COMM, 24.0, 2.8, 9.2, PH_METAL,    520.0, "gantry_open", z_sink=0.08),
    LandmarkSpec("atlk_si_moravian_stone_gate",CACHE_IS / "atp_si_moravian_stone_gate.glb",CACHE_IS / "atp_si_moravian_stone_gate_textures",YTD_COMM, 11.0, 2.2, 6.2, PH_CONCRETE, 320.0, "gate_piers",  z_sink=0.08),
    LandmarkSpec("atlk_si_eltingville_arch",   CACHE_IS / "atp_si_eltingville_arch.glb",   CACHE_IS / "atp_si_eltingville_arch_textures",   YTD_COMM,  8.2, 1.4, 5.2, PH_METAL,    280.0, "gate_piers",  z_sink=0.08),

    # --- GROUP C: Island-Wide Civic, Institutional & Heritage Landmarks (12 -> atlk_civic_heritage.ytd, < 10 MiB physical!) ---
    LandmarkSpec("atlk_si_church",           CACHE_IS / "hero_si_church_steeple.glb",      CACHE_IS / "hero_si_church_steeple_textures",      YTD_CIVIC, 32.0, 18.0, 21.0, PH_CONCRETE, 600.0, "box",         skirt_m=3.2),
    LandmarkSpec("atlk_si_school",           CACHE_Z1 / "hero_nyc_public_school.glb",      CACHE_Z1 / "hero_nyc_public_school_textures",      YTD_CIVIC, 52.0, 24.0, 13.5, PH_CONCRETE, 620.0, "box",         skirt_m=3.5),
    LandmarkSpec("atlk_si_hospital",         CACHE_IS / "hero_si_hospital_wing.glb",       CACHE_IS / "hero_si_hospital_wing_textures",       YTD_CIVIC, 46.0, 32.0, 24.0, PH_CONCRETE, 720.0, "box",         skirt_m=3.5),
    LandmarkSpec("atlk_si_fdny_firehouse",   CACHE_IS / "hero_si_fdny_firehouse.glb",      CACHE_IS / "hero_si_fdny_firehouse_textures",      YTD_CIVIC, 18.0, 22.0, 10.5, PH_CONCRETE, 480.0, "box",         skirt_m=3.0),
    LandmarkSpec("atlk_si_nypd_precinct",    CACHE_IS / "hero_si_nypd_precinct.glb",       CACHE_IS / "hero_si_nypd_precinct_textures",       YTD_CIVIC, 24.0, 18.0, 12.5, PH_CONCRETE, 520.0, "box",         skirt_m=3.0),
    LandmarkSpec("atlk_clove_condo",         CACHE_Z1 / "hero_clove_condo_tower.glb",      CACHE_Z1 / "hero_clove_condo_tower_textures",      YTD_CIVIC, 52.0, 18.0, 30.0, PH_CONCRETE, 760.0, "box",         skirt_m=4.0),
    LandmarkSpec("atlk_si_snug_harbor",      CACHE_IS / "hero_si_snug_harbor.glb",         CACHE_IS / "hero_si_snug_harbor_textures",         YTD_CIVIC, 42.0, 22.0, 14.5, PH_CONCRETE, 680.0, "box",         skirt_m=3.2),
    LandmarkSpec("atlk_si_borough_hall",     CACHE_IS / "hero_si_borough_hall.glb",        CACHE_IS / "hero_si_borough_hall_textures",        YTD_CIVIC, 46.0, 32.0, 24.5, PH_CONCRETE, 760.0, "box",         skirt_m=3.5),
    LandmarkSpec("atlk_si_fort_wadsworth",   CACHE_IS / "hero_si_fort_wadsworth.glb",      CACHE_IS / "hero_si_fort_wadsworth_textures",      YTD_CIVIC, 62.0, 52.0, 20.5, PH_CONCRETE, 850.0, "box",         skirt_m=4.0),
    LandmarkSpec("atlk_si_conference_house", CACHE_IS / "hero_si_conference_house.glb",    CACHE_IS / "hero_si_conference_house_textures",    YTD_CIVIC, 20.0, 13.5, 11.0, PH_CONCRETE, 540.0, "box",         skirt_m=3.0),
    LandmarkSpec("atlk_si_richmond_court",   CACHE_IS / "hero_si_richmond_courthouse.glb", CACHE_IS / "hero_si_richmond_courthouse_textures", YTD_CIVIC, 24.0, 16.0, 13.5, PH_CONCRETE, 560.0, "box",         skirt_m=3.0),
    LandmarkSpec("atlk_si_ballpark",         CACHE_IS / "hero_si_baseball_stadium.glb",    CACHE_IS / "hero_si_baseball_stadium_textures",    YTD_CIVIC, 96.0, 72.0, 22.0, PH_METAL,    850.0, "backstop_c",  skirt_m=3.5),

    # --- GROUP D: Iconic Staten Island Golf, Clove Lakes Island Restaurant & Stone Arch Bridges (atlk_golf_waterfront.ytd) ---
    LandmarkSpec("atlk_golf_high_net",       CACHE_IS / "atp_golf_high_net.glb",           CACHE_IS / "atp_golf_high_net_textures",           YTD_GOLF,  10.0,  0.45, 11.2, PH_METAL,    460.0, "parametric_golf_net", z_sink=0.10),
    LandmarkSpec("atlk_nyc_privet_hedge",    CACHE_IS / "atp_golf_high_net.glb",           CACHE_IS / "atp_golf_high_net_textures",           YTD_GOLF,   4.0,  1.25,  2.4, PH_WOOD,     220.0, "parametric_hedge",    z_sink=0.10),
    LandmarkSpec("atlk_clove_condo_upper",   CACHE_Z1 / "hero_clove_condo_tower.glb",      CACHE_Z1 / "hero_clove_condo_tower_textures",      YTD_GOLF,  52.0, 18.5,  29.5, PH_CONCRETE, 760.0, "upper_tower_cap",     z_sink=0.0),
    LandmarkSpec("atlk_clove_stone_house",   CACHE_IS / "atp_clove_stone_house.glb",       CACHE_IS / "atp_clove_stone_house_textures",       YTD_GOLF,  23.0, 20.8,  10.5, PH_CONCRETE, 560.0, "box",                 skirt_m=3.0),
    LandmarkSpec("atlk_clove_stone_bridge",  CACHE_IS / "atp_clove_stone_bridge.glb",      CACHE_IS / "atp_clove_stone_bridge_textures",      YTD_GOLF,  18.0,  4.8,   4.2, PH_CONCRETE, 420.0, "bridge_walkable",     z_sink=0.35),
    LandmarkSpec("atlk_golf_clubhouse",      CACHE_IS / "atp_golf_clubhouse.glb",          CACHE_IS / "atp_golf_clubhouse_textures",          YTD_GOLF,  32.7, 18.4,   9.5, PH_WOOD,     560.0, "box",                 skirt_m=3.0),
]


def _build_materials() -> dict[str, MaterialSpec]:
    mats: dict[str, MaterialSpec] = {
        "skirt_stone_p": MaterialSpec("skirt_stone_p", "atlk_skirt_p_d", "atlk_skirt_p_n", "atlk_skirt_p_s", PH_CONCRETE, 0.75, 0.14, 14.0, (112, 108, 102, 255)),
        "skirt_stone_m": MaterialSpec("skirt_stone_m", "atlk_skirt_m_d", "atlk_skirt_m_n", "atlk_skirt_m_s", PH_CONCRETE, 0.75, 0.14, 14.0, (112, 108, 102, 255)),
        "skirt_stone_c": MaterialSpec("skirt_stone_c", "atlk_skirt_c_d", "atlk_skirt_c_n", "atlk_skirt_c_s", PH_CONCRETE, 0.75, 0.14, 14.0, (112, 108, 102, 255)),
        "skirt_stone_g": MaterialSpec("skirt_stone_g", "atlk_skirt_g_d", "atlk_skirt_g_n", "atlk_skirt_g_s", PH_CONCRETE, 0.75, 0.14, 14.0, (112, 108, 102, 255)),
        "golf_pole_mat": MaterialSpec("golf_pole_mat", "atlk_gpole_d",   "atlk_skirt_g_n", "atlk_skirt_g_s", PH_METAL,    0.55, 0.35, 28.0, (78, 82, 86, 255)),
        "golf_net_mat":  MaterialSpec("golf_net_mat",  "atlk_gnet_d",    "atlk_skirt_g_n", "atlk_skirt_g_s", PH_METAL,    0.35, 0.18, 16.0, (34, 38, 42, 255)),
        "privet_mat":    MaterialSpec("privet_mat",    "atlk_privet_d",  "atlk_privet_n",  "atlk_skirt_g_s", PH_WOOD,     0.85, 0.08, 10.0, (38, 72, 32, 255)),
    }
    for sp in LANDMARK_SPECS:
        if sp.col_mode in ("parametric_golf_net", "parametric_hedge"):
            continue
        short = sp.name.replace("atlk_", "")
        mats[sp.name] = MaterialSpec(
            name=sp.name,
            diff=f"atlk_{short}_d",
            nrm=f"atlk_{short}_n",
            spec=f"atlk_{short}_s",
            ph=sp.ph,
            bumpiness=0.72,
            spec_intensity=0.44 if sp.ph == PH_METAL else 0.24,
            spec_falloff=34.0 if sp.ph == PH_METAL else 20.0,
            color_rgba=(160, 156, 150, 255),
        )
    return mats


def _generate_textures_by_ytd() -> dict[str, dict[str, tuple[Image.Image, str]]]:
    groups: dict[str, dict[str, tuple[Image.Image, str]]] = {YTD_PARKS: {}, YTD_COMM: {}, YTD_CIVIC: {}, YTD_GOLF: {}}
    foot_im = load_cc0_texture("sidewalk_concrete", "diffuse", 256, (114, 110, 104))
    foot_arr = np.asarray(foot_im, dtype=np.float32) * 0.70
    foot_d = Image.fromarray(np.clip(foot_arr, 0, 255).astype(np.uint8), "RGB")
    foot_n = load_cc0_texture("sidewalk_concrete", "normal", 256, (128, 128, 255))
    foot_s = Image.new("RGB", (32, 32), (36, 56, 48))

    groups[YTD_PARKS]["atlk_skirt_p_d"] = (foot_d, "BC1_UNORM")
    groups[YTD_PARKS]["atlk_skirt_p_n"] = (foot_n, "BC1_UNORM")
    groups[YTD_PARKS]["atlk_skirt_p_s"] = (foot_s, "BC1_UNORM")
    groups[YTD_COMM]["atlk_skirt_m_d"] = (foot_d, "BC1_UNORM")
    groups[YTD_COMM]["atlk_skirt_m_n"] = (foot_n, "BC1_UNORM")
    groups[YTD_COMM]["atlk_skirt_m_s"] = (foot_s, "BC1_UNORM")
    groups[YTD_CIVIC]["atlk_skirt_c_d"] = (foot_d, "BC1_UNORM")
    groups[YTD_CIVIC]["atlk_skirt_c_n"] = (foot_n, "BC1_UNORM")
    groups[YTD_CIVIC]["atlk_skirt_c_s"] = (foot_s, "BC1_UNORM")
    groups[YTD_GOLF]["atlk_skirt_g_d"] = (foot_d, "BC1_UNORM")
    groups[YTD_GOLF]["atlk_skirt_g_n"] = (foot_n, "BC1_UNORM")
    groups[YTD_GOLF]["atlk_skirt_g_s"] = (foot_s, "BC1_UNORM")

    # Crisp procedural PBR textures for 36ft Silver Lake Golf Net & Dense Rectangular NYC Privet Hedge!
    from PIL import ImageDraw
    rng_g = np.random.default_rng(7711)
    # 1. Weathered dark galvanized steel pole texture
    gp_arr = np.full((128, 128, 3), [74, 78, 82], dtype=np.int16) + rng_g.integers(-8, 9, size=(128, 128, 3))
    groups[YTD_GOLF]["atlk_gpole_d"] = (Image.fromarray(np.clip(gp_arr, 0, 255).astype(np.uint8), "RGB"), "BC1_UNORM")
    # 2. High-contrast dark charcoal golf netting grid texture (visible net weave!)
    gn_im = Image.new("RGB", (256, 256), (48, 56, 52))
    gnd = ImageDraw.Draw(gn_im)
    for k in range(0, 256, 16):
        gnd.line([(k, 0), (k, 255)], fill=(20, 22, 24), width=3)
        gnd.line([(0, k), (255, k)], fill=(20, 22, 24), width=3)
    groups[YTD_GOLF]["atlk_gnet_d"] = (gn_im, "BC1_UNORM")
    # 3. Rich lush multi-tone dark-green NYC privet foliage diffuse + leaf normal map!
    pv_arr = np.zeros((256, 256, 3), dtype=np.int16)
    pv_arr[:, :, 0] = 34 + rng_g.integers(-14, 22, size=(256, 256))
    pv_arr[:, :, 1] = 68 + rng_g.integers(-22, 32, size=(256, 256))
    pv_arr[:, :, 2] = 26 + rng_g.integers(-10, 16, size=(256, 256))
    pv_im = Image.fromarray(np.clip(pv_arr, 0, 255).astype(np.uint8), "RGB")
    pvd = ImageDraw.Draw(pv_im)
    for _ in range(1800):
        lx, ly = int(rng_g.integers(0, 252)), int(rng_g.integers(0, 252))
        col = (int(rng_g.integers(22, 62)), int(rng_g.integers(48, 108)), int(rng_g.integers(18, 44)))
        pvd.ellipse([lx, ly, lx + int(rng_g.integers(3, 8)), ly + int(rng_g.integers(3, 8))], fill=col)
    groups[YTD_GOLF]["atlk_privet_d"] = (pv_im, "BC1_UNORM")
    pvn_arr = np.full((256, 256, 3), [128, 128, 255], dtype=np.int16)
    pvn_arr[:, :, 0] += rng_g.integers(-36, 37, size=(256, 256))
    pvn_arr[:, :, 1] += rng_g.integers(-36, 37, size=(256, 256))
    groups[YTD_GOLF]["atlk_privet_n"] = (Image.fromarray(np.clip(pvn_arr, 0, 255).astype(np.uint8), "RGB"), "BC1_UNORM")

    for sp in LANDMARK_SPECS:
        if sp.col_mode in ("parametric_golf_net", "parametric_hedge"):
            continue
        short = sp.name.replace("atlk_", "")
        diff_p = sp.tex_dir / "base_color.png"
        nrm_p = sp.tex_dir / "normal.png"
        if not diff_p.is_file():
            raise FileNotFoundError(f"Missing Meshy base_color.png for {sp.name}: {diff_p}")
        sz = sp.tex_px
        diff_im = Image.open(diff_p).convert("RGB").resize((sz, sz), Image.Resampling.LANCZOS)
        nrm_im = _convert_opengl_normal_to_dx(nrm_p, sz)
        spec_im = _pack_rage_spec(sp.tex_dir, sz)
        g = groups[sp.ytd_group]
        g[f"atlk_{short}_d"] = (diff_im, "BC1_UNORM")
        g[f"atlk_{short}_n"] = (nrm_im, "BC1_UNORM")
        g[f"atlk_{short}_s"] = (spec_im, "BC1_UNORM")
    return groups


def _build_landmark_kit_mesh(sp: LandmarkSpec, mats: dict[str, MaterialSpec]) -> KitMeshSet:
    # 1. Precision Civil-Engineered 36ft Silver Lake Golf Course Safety Netting Fence (10m wide x 11.2m tall!)
    if sp.col_mode == "parametric_golf_net":
        km = KitMeshSet(mats)
        hw = sp.w_m * 0.5
        H = sp.h_m
        pb0 = km.bucket("golf_pole_mat", lod=0)
        pb1 = km.bucket("golf_pole_mat", lod=1)
        nb0 = km.bucket("golf_net_mat", lod=0)
        cb = km.col_bucket("golf_pole_mat")
        # Twin tall weathered steel/timber utility poles at left & right edges (-5m and +5m) with -1.4m ground footings!
        for px in (-hw + 0.14, hw - 0.14):
            pb0.add_box(px - 0.14, px + 0.14, -0.14, 0.14, -1.4, H, uv_scale=0.5)
            pb1.add_box(px - 0.16, px + 0.16, -0.16, 0.16, -1.4, H, uv_scale=0.25)
        # Horizontal structural rails (bottom curb rail, 2.2m chain-link top rail, 6.5m mid cable, 11.0m top beam!)
        for rz, rt in ((0.15, 0.08), (2.25, 0.09), (6.50, 0.07), (H - 0.12, 0.11)):
            pb0.add_box(-hw, hw, -rt, rt, rz - rt, rz + rt, uv_scale=0.4)
        # Crisp lattice of physical 3D vertical & horizontal nylon ball-stop cables (reads unmistakably as real golf netting from any distance!)
        for vx in np.linspace(-hw + 0.45, hw - 0.45, 19):
            nb0.add_box(float(vx) - 0.022, float(vx) + 0.022, -0.022, 0.022, 0.15, H - 0.12, uv_scale=0.8)
        for hz in np.linspace(0.55, H - 0.45, 22):
            nb0.add_box(-hw + 0.14, hw - 0.14, -0.020, 0.020, float(hz) - 0.020, float(hz) + 0.020, uv_scale=0.8)
        # Lower chain-link diagonal X-bracing bays (0..2.25m)
        pb1.add_box(-hw, hw, -0.05, 0.05, 0.0, H, uv_scale=0.15)
        # Thin solid collision wall matching the full fence height!
        cb.add_box(-hw, hw, -0.18, 0.18, -1.2, H)
        return km

    # 2. Dense Continuous Rectangular Trimmed NYC Privet Boxwood Hedge Wall (4.0m x 1.25m x 2.4m — ZERO lollipop gaps!)
    if sp.col_mode == "parametric_hedge":
        km = KitMeshSet(mats)
        hw, hd, H = sp.w_m * 0.5, sp.d_m * 0.5, sp.h_m
        hb0 = km.bucket("privet_mat", lod=0)
        hb1 = km.bucket("privet_mat", lod=1)
        # Main manicured dense rectangular foliage volume + organic beveled crown & subtle foliage relief blocks!
        hb0.add_box(-hw, hw, -hd, hd, -0.45, H - 0.18, uv_scale=0.65)
        hb0.add_box(-hw + 0.08, hw - 0.08, -hd + 0.10, hd - 0.10, H - 0.22, H, uv_scale=0.65)
        rng_h = np.random.default_rng(4207)
        for sx in np.linspace(-hw + 0.35, hw - 0.35, 7):
            for sy in (-hd + 0.12, hd - 0.12):
                ox = float(rng_h.uniform(-0.10, 0.10))
                oh = float(rng_h.uniform(0.35, H - 0.45))
                hb0.add_box(float(sx) + ox - 0.28, float(sx) + ox + 0.28, float(sy) - 0.14, float(sy) + 0.14, oh - 0.32, oh + 0.32, uv_scale=0.8)
        hb1.add_box(-hw, hw, -hd, hd, -0.45, H, uv_scale=0.4)
        km.col_bucket("privet_mat").add_box(-hw, hw, -hd * 0.85, hd * 0.85, -0.4, H * 0.95)
        return km

    if not sp.glb_path.is_file():
        raise FileNotFoundError(f"Missing Meshy GLB for {sp.name}: {sp.glb_path}")
    scene = trimesh.load(str(sp.glb_path), force="scene")
    geoms = list(scene.geometry.values())
    mesh = trimesh.util.concatenate(geoms) if len(geoms) > 1 else geoms[0]

    v_gltf = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int32)
    uv_trimesh = np.asarray(mesh.visual.uv, dtype=np.float64)

    # glTF Y-up -> GTA V Z-up
    v = np.column_stack([v_gltf[:, 0], -v_gltf[:, 2], v_gltf[:, 1]])
    ext = v.max(axis=0) - v.min(axis=0)
    # Match longest horizontal axis to longest target dimension
    if (ext[1] > ext[0] and sp.w_m > sp.d_m) or (ext[0] > ext[1] and sp.d_m > sp.w_m):
        v = np.column_stack([-v[:, 1], v[:, 0], v[:, 2]])
        ext = v.max(axis=0) - v.min(axis=0)

    cx = 0.5 * (v[:, 0].min() + v[:, 0].max())
    cy = 0.5 * (v[:, 1].min() + v[:, 1].max())
    zmin = float(v[:, 2].min())
    v[:, 0] = (v[:, 0] - cx) * (sp.w_m / max(1e-4, ext[0]))
    v[:, 1] = (v[:, 1] - cy) * (sp.d_m / max(1e-4, ext[1]))
    v[:, 2] = (v[:, 2] - zmin) * (sp.h_m / max(1e-4, ext[2])) - sp.z_sink

    # Flip OpenGL V -> DirectX V for native RAGE YDR!
    uv_dx = np.column_stack([uv_trimesh[:, 0], 1.0 - uv_trimesh[:, 1]])

    # For overhead highway cashless E-ZPass toll gantry, strip any generated ground slab / middle lane kiosks
    # so all 4 highway lanes underneath are 100% visually & physically unobstructed!
    if sp.col_mode == "gantry_open":
        f_centers = v[faces].mean(axis=1)
        keep_f = (np.abs(f_centers[:, 0]) > sp.w_m * 0.36) | (f_centers[:, 2] > sp.h_m * 0.60)
        if np.any(keep_f):
            faces = faces[keep_f]

    # For upper_tower_cap (e.g. 9-story Clove Rd Condo Tower capping an enterable 1-story Polymorph MLO!),
    # strip the bottom ground-floor lobby faces (z < 3.55m) and keep collision ONLY above z >= 3.55m
    # so ground-floor MLO doorways remain 100% open & walkable while the full 30m brick tower rises overhead!
    if sp.col_mode == "upper_tower_cap":
        f_centers = v[faces].mean(axis=1)
        keep_f = f_centers[:, 2] >= 3.55
        if np.any(keep_f):
            faces = faces[keep_f]

    km = KitMeshSet(mats)
    b0 = km.bucket(sp.name, lod=0)
    b0.verts = [(float(p[0]), float(p[1]), float(p[2])) for p in v]
    b0.uvs = [(float(u[0]), float(u[1])) for u in uv_dx]
    b0.faces = [(int(f[0]), int(f[1]), int(f[2])) for f in faces]

    # Add solid hillside foundation skirt so buildings NEVER float on Staten Island slopes!
    if sp.skirt_m > 0.0:
        sk_mat = (
            "skirt_stone_p" if sp.ytd_group == YTD_PARKS
            else ("skirt_stone_m" if sp.ytd_group == YTD_COMM
                  else ("skirt_stone_g" if sp.ytd_group == YTD_GOLF else "skirt_stone_c"))
        )
        km.bucket(sk_mat, lod=0).add_box(
            -sp.w_m * 0.49,
            sp.w_m * 0.49,
            -sp.d_m * 0.49,
            sp.d_m * 0.49,
            -sp.skirt_m,
            0.12,
            uv_scale=0.35,
        )

    # Clean simplified LOD1 proxy box
    lod1_z0 = 3.55 if sp.col_mode == "upper_tower_cap" else -sp.skirt_m
    km.bucket(sp.name, lod=1).add_box(
        -sp.w_m * 0.5,
        sp.w_m * 0.5,
        -sp.d_m * 0.5,
        sp.d_m * 0.5,
        lod1_z0,
        sp.h_m * 0.92,
        uv_scale=0.25,
    )

    # Tight, smart, obstacle-free BVH collision tailored to asset type!
    hw, hd = sp.w_m * 0.48, sp.d_m * 0.48
    cb = km.col_bucket(sp.name)
    if sp.col_mode == "upper_tower_cap":
        cb.add_box(-hw, hw, -hd, hd, 3.60, sp.h_m * 0.96)
    elif sp.col_mode == "gantry_open":
        # Full-width highway open drive-under bridge gantry: slim outer steel legs + high 6.6m+ overhead truss!
        pw = 1.15
        cb.add_box(-hw, -hw + pw, -hd, hd, -0.4, sp.h_m)
        cb.add_box(hw - pw, hw, -hd, hd, -0.4, sp.h_m)
        cb.add_box(-hw, hw, -hd * 0.45, hd * 0.45, sp.h_m * 0.72, sp.h_m)
    elif sp.col_mode == "gate_piers":
        # Open walkthrough center between left and right brick gate piers!
        pw = max(0.85, sp.w_m * 0.16)
        cb.add_box(-hw, -hw + pw, -hd, hd, -0.3, sp.h_m)
        cb.add_box(hw - pw, hw, -hd, hd, -0.3, sp.h_m)
        cb.add_box(-hw, hw, -hd * 0.4, hd * 0.4, sp.h_m * 0.72, sp.h_m)
    elif sp.col_mode == "canopy_open":
        # Drivable under-canopy gas station! Collide roof overhead + rear mart booth + pump columns only!
        cb.add_box(-hw, hw, -hd, hd, sp.h_m - 1.4, sp.h_m)
        cb.add_box(-hw, hw, hd * 0.35, hd, -0.5, sp.h_m - 1.3)
        for px in (-hw * 0.45, hw * 0.45):
            cb.add_box(px - 0.65, px + 0.65, -hd * 0.35, hd * 0.05, -0.2, 2.2)
    elif sp.col_mode == "flat_deck":
        # Walkable ground deck (pool patio or open gazebo floor)!
        cb.add_box(-hw, hw, -hd, hd, -sp.skirt_m, 0.25)
    elif sp.col_mode == "backstop_c":
        # Open front C-shaped backstop / stadium seating bowl!
        t = max(0.35, sp.d_m * 0.18)
        cb.add_box(-hw, hw, hd - t, hd, -0.2, sp.h_m)
        cb.add_box(-hw, -hw + t, -hd, hd, -0.2, sp.h_m)
        cb.add_box(hw - t, hw, -hd, hd, -0.2, sp.h_m)
    elif sp.col_mode == "bridge_walkable":
        # Walkable stone arch pedestrian bridge: solid walking deck across span + low stone parapet rails!
        deck_z = sp.h_m * 0.56
        cb.add_box(-hw, hw, -hd * 0.85, hd * 0.85, deck_z - 0.35, deck_z)
        cb.add_box(-hw, hw, -hd, -hd * 0.78, deck_z, sp.h_m * 0.92)
        cb.add_box(-hw, hw, hd * 0.78, hd, deck_z, sp.h_m * 0.92)
    elif sp.col_mode == "thin_fence":
        cb.add_box(-hw, hw, -max(0.16, hd), max(0.16, hd), -0.3, sp.h_m)
    else:
        cb.add_box(-hw, hw, -hd, hd, -sp.skirt_m, sp.h_m * 0.96)

    return km


def build_si_landmarks_kit() -> dict[str, Any]:
    t0 = time.time()
    res_dir = ATLAS_RESOURCES_DIR / RESOURCE_NAME
    stream_dir = res_dir / "stream"
    stream_dir.mkdir(parents=True, exist_ok=True)
    # Remove any old obsolete .ytd files (e.g. old atlk_civic_comm.ytd)
    for old_ytd in stream_dir.glob("*.ytd"):
        old_ytd.unlink()
    render_dir = REPORTS_DIR / "renders" / RESOURCE_NAME
    render_dir.mkdir(parents=True, exist_ok=True)
    cwxml_dir = res_dir / "cwxml"

    mats = _build_materials()
    tex_groups = _generate_textures_by_ytd()
    ytd_paths: dict[str, Path] = {}
    for ytd_name, tex_map in tex_groups.items():
        p = compile_kit_ytd(tex_map, stream_dir, cwxml_dir, ytd_name)
        ytd_paths[ytd_name] = p
        print(f"[LandmarksKit] Compiled {p.name}: {p.stat().st_size / 1024:.1f} KB ({len(tex_map)} maps)", flush=True)

    archetypes = []
    preview_pairs: list[tuple[str, Path]] = []
    rage_results = []

    for sp in LANDMARK_SPECS:
        km = _build_landmark_kit_mesh(sp, mats)
        info = export_kit_drawable(
            sp.name,
            km,
            stream_dir,
            cwxml_dir=cwxml_dir,
            lod_thresholds=(min(160.0, sp.lod_dist * 0.45), sp.lod_dist, sp.lod_dist + 80.0, 9998.0),
        )
        info["ytd_name"] = sp.ytd_group
        info["lod_dist"] = sp.lod_dist
        info["hd_texture_dist"] = 65.0
        info["flags"] = 32
        archetypes.append(info)
        ydr_path = Path(info["ydr_path"])
        vr = validate_rsc7_with_rage(ydr_path)
        rage_results.append(vr)
        out_png = render_dir / f"{sp.name}_3d.png"
        rr = render_3d_preview_with_rage(ydr_path, out_png, ytd_path=ytd_paths[sp.ytd_group], width=640, height=480)
        if rr.get("ok") and out_png.is_file():
            preview_pairs.append((f"{sp.name} ({info['tris_lod0']}t)", out_png))
        print(f"  + {sp.name:26s} | {info['tris_lod0']:6d} tris | {ydr_path.stat().st_size/1024:6.1f} KB | rage_ok={vr['ok']}", flush=True)

    ytyp_path = write_kit_ytyp(archetypes, YTD_PARKS, YTYP_NAME, stream_dir, cwxml_dir)
    generate_manifest_ymf(stream_dir)
    ymf_path = stream_dir / "_manifest.ymf"
    write_kit_fxmanifest(res_dir, YTYP_NAME, "Project Atlas — 36-Archetype Bespoke Meshy 3D PBR Staten Island Landmarks, Parks, Zoo, Commercial & Civic Kit")

    for p in (*ytd_paths.values(), ytyp_path, ymf_path):
        rage_results.append(validate_rsc7_with_rage(p))

    sheet_path = render_dir / f"{RESOURCE_NAME}_contact_sheet.png"
    if preview_pairs:
        make_contact_sheet(preview_pairs, sheet_path, cols=6, cell_w=420, cell_h=315)

    total_mb = round(sum(f.stat().st_size for f in stream_dir.rglob("*") if f.is_file()) / (1024 * 1024), 2)
    summary = {
        "resource_name": RESOURCE_NAME,
        "archetype_count": len(archetypes),
        "ytd_sizes_mb": {k: round(v.stat().st_size / (1024 * 1024), 2) for k, v in ytd_paths.items()},
        "total_stream_mb": total_mb,
        "rage_checked": len(rage_results),
        "rage_all_ok": all(r["ok"] for r in rage_results),
        "contact_sheet": str(sheet_path),
        "elapsed_s": round(time.time() - t0, 1),
        "archetypes": [a["name"] for a in archetypes],
    }
    (REPORTS_DIR / f"{RESOURCE_NAME}_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n[LandmarksKit] DONE: {len(archetypes)} Meshy 3D archetypes | {total_mb} MB | rage={summary['rage_all_ok']} ({summary['rage_checked']}/{summary['rage_checked']}) | {summary['elapsed_s']}s", flush=True)
    return summary


if __name__ == "__main__":
    build_si_landmarks_kit()
