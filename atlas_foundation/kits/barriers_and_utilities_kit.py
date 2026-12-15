"""Project Atlas — Visually Isolated Meshy 3D NYC Barriers + Procedural Con Ed Utility Poles & Wires (`atlas_nyc_barriers`).

Compiles 15 native GTA V / FiveM archetypes (prefix `atbr_`) into ONE shared compressed `.ytd`
(`atbr_nyc_barriers.ytd`) + `.ytyp` (`atbr_nyc_barriers.ytyp`), adding +0 net new MapDataStore slots
when placed inside the existing 190-tile `atlas_si_streetscape_world` YMAPs:

  10 Visually Isolated Meshy 3D Barriers (2K PBR -> 512px BC1 w/ mipmaps + tight embedded BVH + LOD1):
    1.  atbr_fence_chainlink   — 4.0m NYC galvanized chain-link security fence (2.05m H)
    2.  atbr_gate_chainlink    — 4.0m double-swing chain-link industrial vehicle gate (2.15m H)
    3.  atbr_fence_iron_nyc    — 4.0m NYC Parks / NYCHA / DEP black spear-top wrought-iron fence (1.85m H)
    4.  atbr_gate_iron_nyc     — 3.5m black wrought-iron double entrance gate (2.10m H)
    5.  atbr_fence_pvc_white   — 4.0m Staten Island white PVC vinyl privacy fence (1.85m H)
    6.  atbr_fence_wood_cedar  — 4.0m weathered cedar board-on-board residential privacy fence (1.85m H)
    7.  atbr_barricade_nypd    — 2.5m NYPD / NYC DOT interlocking steel crowd barricade (1.10m H)
    8.  atbr_barrier_jersey    — 3.0m NYC DOT concrete Jersey road barrier w/ reflective chevron (0.86m H)
    9.  atbr_wall_retaining    — 4.0m Staten Island fieldstone/granite hillside retaining wall (1.65m H + footing)
    10. atbr_guardrail_wbeam   — 4.0m galvanized steel W-beam highway/expressway guardrail (0.85m H)

  5 Procedural Con Ed Utility Pole & Sagged Catenary Wire Archetypes:
    11. atbr_util_pole         — 10.4m creosote timber utility pole + double crossarms + ceramic insulators
    12. atbr_util_pole_trans   — 10.4m timber pole + Con Ed cylindrical pole-mounted distribution transformer
    13. atbr_wire_span_25m     — 25.0m 5-line catenary overhead wire bundle (+X from 0..25m, ZERO collision)
    14. atbr_wire_span_35m     — 35.0m 5-line catenary overhead wire bundle (+X from 0..35m, ZERO collision)
    15. atbr_wire_span_45m     — 45.0m 5-line catenary overhead wire bundle (+X from 0..45m, ZERO collision)
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
import trimesh

from atlas_foundation import ATLAS_RESOURCES_DIR, REPORTS_DIR
from atlas_foundation.asset_pipeline import PH_CONCRETE, PH_METAL, PH_WOOD
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    generate_manifest_ymf,
    render_3d_preview_with_rage,
    validate_rsc7_with_rage,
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

RESOURCE_NAME = "atlas_nyc_barriers"
YTD_NAME = "atbr_nyc_barriers"
YTYP_NAME = "atbr_nyc_barriers"
MESHY_BARRIERS_DIR = Path(r"C:\Users\Shadow\atlas-gis-cache\meshy_barriers")

# Exact insulator attachment heights shared by poles and wire spans!
PRIMARY_Z = 9.96
PRIMARY_YS = (-1.10, 0.0, 1.10)
SECONDARY_Z = 8.58
SECONDARY_YS = (-0.70, 0.70)


@dataclass(frozen=True)
class BarrierSpec:
    name: str
    length_m: float
    height_m: float
    max_thick_m: float
    ph: int
    lod_dist: float
    z_sink: float = 0.05
    footing_depth: float = 0.0
    col_thick: float = 0.22
    fallback_rgb: tuple[int, int, int] = (145, 148, 152)


MESHY_BARRIER_SPECS: list[BarrierSpec] = [
    BarrierSpec("atbr_fence_chainlink",  4.00, 2.05, 0.22, PH_METAL,    145.0, z_sink=0.06, col_thick=0.18, fallback_rgb=(156, 162, 168)),
    BarrierSpec("atbr_gate_chainlink",   4.00, 2.15, 0.26, PH_METAL,    150.0, z_sink=0.06, col_thick=0.22, fallback_rgb=(152, 158, 164)),
    BarrierSpec("atbr_fence_iron_nyc",   4.00, 1.85, 0.22, PH_METAL,    150.0, z_sink=0.06, col_thick=0.18, fallback_rgb=(42, 46, 52)),
    BarrierSpec("atbr_gate_iron_nyc",    3.50, 2.10, 0.28, PH_METAL,    155.0, z_sink=0.06, col_thick=0.24, fallback_rgb=(40, 44, 50)),
    BarrierSpec("atbr_fence_pvc_white",  4.00, 1.85, 0.20, PH_WOOD,     145.0, z_sink=0.06, col_thick=0.18, fallback_rgb=(234, 236, 238)),
    BarrierSpec("atbr_fence_wood_cedar", 4.00, 1.85, 0.22, PH_WOOD,     145.0, z_sink=0.06, col_thick=0.18, fallback_rgb=(146, 112, 82)),
    BarrierSpec("atbr_barricade_nypd",   2.50, 1.10, 0.54, PH_METAL,    130.0, z_sink=0.02, col_thick=0.42, fallback_rgb=(168, 174, 180)),
    BarrierSpec("atbr_barrier_jersey",   3.00, 0.86, 0.64, PH_CONCRETE, 155.0, z_sink=0.04, col_thick=0.58, fallback_rgb=(186, 182, 174)),
    BarrierSpec("atbr_wall_retaining",   4.00, 1.65, 0.62, PH_CONCRETE, 175.0, z_sink=0.05, footing_depth=0.65, col_thick=0.62, fallback_rgb=(132, 126, 118)),
    BarrierSpec("atbr_guardrail_wbeam",  4.00, 0.85, 0.40, PH_METAL,    175.0, z_sink=0.08, col_thick=0.34, fallback_rgb=(172, 176, 182)),
]


def _build_materials() -> dict[str, MaterialSpec]:
    mats: dict[str, MaterialSpec] = {
        "util_creosote": MaterialSpec("util_creosote", "atbr_creosote_d", "atbr_creosote_n", "atbr_wood_s", PH_WOOD, 0.85, 0.14, 14.0, (92, 74, 58, 255)),
        "util_crossarm": MaterialSpec("util_crossarm", "atbr_crossarm_d", "atbr_flat_n", "atbr_wood_s", PH_WOOD, 0.60, 0.16, 16.0, (118, 96, 74, 255)),
        "util_galv":     MaterialSpec("util_galv",     "atbr_galv_d",     "atbr_flat_n", "atbr_metal_s", PH_METAL, 0.45, 0.52, 38.0, (176, 180, 186, 255)),
        "util_trans":    MaterialSpec("util_trans",    "atbr_trans_d",    "atbr_flat_n", "atbr_metal_s", PH_METAL, 0.35, 0.42, 32.0, (132, 138, 144, 255)),
        "util_insul":    MaterialSpec("util_insul",    "atbr_insul_d",    "atbr_flat_n", "atbr_glass_s", PH_METAL, 0.20, 0.72, 54.0, (118, 72, 56, 255)),
        "util_wire":     MaterialSpec("util_wire",     "atbr_wire_d",     "atbr_flat_n", "atbr_metal_s", PH_METAL, 0.25, 0.36, 26.0, (32, 34, 38, 255)),
        "util_tag":      MaterialSpec("util_tag",      "atbr_tag_d",      "atbr_flat_n", "atbr_metal_s", PH_METAL, 0.20, 0.45, 32.0, (226, 184, 34, 255)),
        "wall_footing":  MaterialSpec("wall_footing",  "atbr_footing_d",  "atbr_footing_n", "atbr_wood_s", PH_CONCRETE, 0.80, 0.16, 16.0, (116, 112, 106, 255)),
    }
    for sp in MESHY_BARRIER_SPECS:
        short = sp.name.replace("atbr_", "")
        mats[sp.name] = MaterialSpec(
            name=sp.name,
            diff=f"atbr_{short}_d",
            nrm=f"atbr_{short}_n",
            spec=f"atbr_{short}_s",
            ph=sp.ph,
            bumpiness=0.72,
            spec_intensity=0.45 if sp.ph == PH_METAL else 0.24,
            spec_falloff=36.0 if sp.ph == PH_METAL else 20.0,
            color_rgba=(sp.fallback_rgb[0], sp.fallback_rgb[1], sp.fallback_rgb[2], 255),
        )
    return mats


def _pack_rage_spec(tex_dir: Path, size: int = 512) -> Image.Image:
    """Convert Meshy metallic.png + roughness.png into GTA V RAGE specular map (R=intensity, G=gloss, B=fresnel)."""
    met_p = tex_dir / "metallic.png"
    rgh_p = tex_dir / "roughness.png"
    if met_p.is_file():
        met = np.asarray(Image.open(met_p).convert("L").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    else:
        met = np.full((size, size), 0.15, dtype=np.float32)
    if rgh_p.is_file():
        rgh = np.asarray(Image.open(rgh_p).convert("L").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    else:
        rgh = np.full((size, size), 0.55, dtype=np.float32)

    gloss = np.clip((1.0 - rgh) * 235.0 + 10.0, 8.0, 245.0)
    spec_i = np.clip(32.0 + 165.0 * met + 75.0 * (1.0 - rgh), 18.0, 245.0)
    fres = np.full((size, size), 148.0, dtype=np.float32)
    rgb = np.stack([spec_i, gloss, fres], axis=-1).astype(np.uint8)
    return Image.fromarray(rgb, "RGB")


def _convert_opengl_normal_to_dx(nrm_path: Path, size: int = 512) -> Image.Image:
    """Convert Meshy glTF OpenGL normal map (+Y) to GTA V DirectX normal map (-Y)."""
    if not nrm_path.is_file():
        return Image.new("RGB", (size, size), (128, 128, 255))
    arr = np.asarray(Image.open(nrm_path).convert("RGB").resize((size, size), Image.Resampling.LANCZOS), dtype=np.uint8).copy()
    arr[:, :, 1] = 255 - arr[:, :, 1]
    return Image.fromarray(arr, "RGB")


def _generate_textures() -> dict[str, tuple[Image.Image, str]]:
    tex: dict[str, tuple[Image.Image, str]] = {}

    def _solid(rgb: tuple[int, int, int], sz: int = 64, noise: int = 6) -> Image.Image:
        rng = np.random.default_rng(sum(rgb) + sz)
        arr = np.zeros((sz, sz, 3), dtype=np.int16)
        arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = rgb
        if noise > 0:
            arr += rng.integers(-noise, noise + 1, size=(sz, sz, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    # Shared flat maps & procedural utility textures
    tex["atbr_flat_n"] = (Image.new("RGB", (32, 32), (128, 128, 255)), "BC1_UNORM")
    tex["atbr_wood_s"] = (Image.new("RGB", (32, 32), (38, 62, 52)), "BC1_UNORM")
    tex["atbr_metal_s"] = (Image.new("RGB", (32, 32), (148, 174, 132)), "BC1_UNORM")
    tex["atbr_glass_s"] = (Image.new("RGB", (32, 32), (215, 228, 172)), "BC1_UNORM")

    # Creosote timber utility pole bark (darkened weathered CC0 wood bark)
    bark_im = load_cc0_texture("wood_bark", "diffuse", 256, (94, 76, 58))
    bark_arr = np.asarray(bark_im, dtype=np.float32)
    bark_arr[:, :, 0] *= 0.80
    bark_arr[:, :, 1] *= 0.74
    bark_arr[:, :, 2] *= 0.68
    tex["atbr_creosote_d"] = (Image.fromarray(np.clip(bark_arr, 0, 255).astype(np.uint8), "RGB"), "BC1_UNORM")
    tex["atbr_creosote_n"] = (load_cc0_texture("wood_bark", "normal", 256, (128, 128, 255)), "BC1_UNORM")

    tex["atbr_crossarm_d"] = (_solid((118, 96, 74), 128, 10), "BC1_UNORM")
    tex["atbr_galv_d"] = (_solid((176, 182, 188), 128, 8), "BC1_UNORM")
    tex["atbr_trans_d"] = (_solid((132, 138, 146), 128, 7), "BC1_UNORM")
    tex["atbr_insul_d"] = (_solid((124, 72, 54), 64, 5), "BC1_UNORM")
    tex["atbr_wire_d"] = (_solid((28, 30, 34), 64, 3), "BC1_UNORM")

    # Con Ed yellow/black utility pole asset tag
    tag_im = Image.new("RGB", (128, 128), (228, 184, 32))
    td = ImageDraw.Draw(tag_im)
    td.rectangle((6, 6, 121, 121), outline=(22, 24, 28), width=6)
    for y in (36, 64, 92):
        td.rectangle((18, y - 6, 110, y + 6), fill=(26, 28, 32))
    tex["atbr_tag_d"] = (tag_im, "BC1_UNORM")

    # Retaining wall footing stone/concrete
    foot_im = load_cc0_texture("sidewalk_concrete", "diffuse", 256, (118, 114, 108))
    foot_arr = np.asarray(foot_im, dtype=np.float32) * 0.68
    tex["atbr_footing_d"] = (Image.fromarray(np.clip(foot_arr, 0, 255).astype(np.uint8), "RGB"), "BC1_UNORM")
    tex["atbr_footing_n"] = (load_cc0_texture("sidewalk_concrete", "normal", 256, (128, 128, 255)), "BC1_UNORM")

    # All 10 Meshy 2K PBR Barrier Texture Sets -> crisp 512px BC1_UNORM w/ mipmaps!
    for sp in MESHY_BARRIER_SPECS:
        short = sp.name.replace("atbr_", "")
        tdir = MESHY_BARRIERS_DIR / sp.name / f"{sp.name}_textures"
        diff_p = tdir / "base_color.png"
        nrm_p = tdir / "normal.png"
        if not diff_p.is_file():
            raise FileNotFoundError(f"Missing Meshy texture for {sp.name}: {diff_p}")
        diff_im = Image.open(diff_p).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        nrm_im = _convert_opengl_normal_to_dx(nrm_p, 512)
        spec_im = _pack_rage_spec(tdir, 512)
        tex[f"atbr_{short}_d"] = (diff_im, "BC1_UNORM")
        tex[f"atbr_{short}_n"] = (nrm_im, "BC1_UNORM")
        tex[f"atbr_{short}_s"] = (spec_im, "BC1_UNORM")

    return tex


def _build_meshy_barrier_kit(sp: BarrierSpec, mats: dict[str, MaterialSpec]) -> KitMeshSet:
    """Import a downloaded Meshy GLB, orient longest axis strictly along +X, normalize to exact
    real-world NYC metric dimensions, fix DirectX V-UV orientation, embed tight BVH collision, and add LOD1."""
    glb_path = MESHY_BARRIERS_DIR / sp.name / f"{sp.name}.glb"
    if not glb_path.is_file():
        raise FileNotFoundError(f"Missing Meshy barrier GLB: {glb_path}")

    scene = trimesh.load(str(glb_path), force="scene")
    geoms = list(scene.geometry.values())
    mesh = trimesh.util.concatenate(geoms) if len(geoms) > 1 else geoms[0]

    v_gltf = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int32)
    uv_trimesh = np.asarray(mesh.visual.uv, dtype=np.float64)

    # Convert glTF Y-up (X right, Y up, Z forward) -> GTA V Z-up (X right, Y=-Z, Z=Y)
    v = np.column_stack([v_gltf[:, 0], -v_gltf[:, 2], v_gltf[:, 1]])

    # Guarantee longest horizontal dimension is strictly along +X
    ext = v.max(axis=0) - v.min(axis=0)
    if ext[1] > ext[0]:
        # Rotate 90 deg around Z: (x, y) -> (-y, x)
        v = np.column_stack([-v[:, 1], v[:, 0], v[:, 2]])
        ext = v.max(axis=0) - v.min(axis=0)

    # Center X/Y at 0, place Z_min at 0 before scaling
    cx = 0.5 * (v[:, 0].min() + v[:, 0].max())
    cy = 0.5 * (v[:, 1].min() + v[:, 1].max())
    zmin = v[:, 2].min()
    v[:, 0] -= cx
    v[:, 1] -= cy
    v[:, 2] -= zmin

    # Scale X to exact length_m, Z to exact height_m, and clamp Y thickness cleanly
    sx = sp.length_m / max(1e-4, ext[0])
    sz = sp.height_m / max(1e-4, ext[2])
    # Preserve natural thickness proportion while clamping within real-world envelope
    sy_nat = 0.5 * (sx + sz)
    thick_nat = ext[1] * sy_nat
    if thick_nat > sp.max_thick_m:
        sy = sp.max_thick_m / max(1e-4, ext[1])
    elif thick_nat < 0.06:
        sy = 0.08 / max(1e-4, ext[1])
    else:
        sy = sy_nat

    v[:, 0] *= sx
    v[:, 1] *= sy
    v[:, 2] = v[:, 2] * sz - sp.z_sink

    # Flip trimesh OpenGL bottom-left V back to DirectX/GTA top-left V (empirically verified!)
    uv_dx = np.column_stack([uv_trimesh[:, 0], 1.0 - uv_trimesh[:, 1]])

    kit = KitMeshSet(mats)
    b0 = kit.bucket(sp.name, lod=0)
    b0.verts = [(float(p[0]), float(p[1]), float(p[2])) for p in v]
    b0.uvs = [(float(u[0]), float(u[1])) for u in uv_dx]
    b0.faces = [(int(f[0]), int(f[1]), int(f[2])) for f in faces]

    # Optional subterranean stone footing skirt for hillside retaining walls (zero floating gaps!)
    if sp.footing_depth > 0.0:
        hl = sp.length_m * 0.5
        ht = sp.col_thick * 0.48
        kit.bucket("wall_footing", lod=0).add_box(-hl, hl, -ht, ht, -sp.footing_depth, 0.04, uv_scale=0.5)

    # LOD1 simplified 12-tri distant silhouette box (fast 120+ FPS streaming beyond 70m!)
    hl = sp.length_m * 0.5
    ht_vis = max(0.06, min(sp.col_thick * 0.45, float(0.5 * (v[:, 1].max() - v[:, 1].min()))))
    z_bot_lod = -sp.footing_depth if sp.footing_depth > 0.0 else -sp.z_sink
    kit.bucket(sp.name, lod=1).add_box(-hl, hl, -ht_vis, ht_vis, z_bot_lod, sp.height_m - sp.z_sink, uv_scale=0.35, uv_fit_faces={"south", "north"})

    # Tight embedded BVH collision matching visual bounds 1:1 (zero invisible walls!)
    ht_col = sp.col_thick * 0.5
    z_bot_col = -sp.footing_depth if sp.footing_depth > 0.0 else 0.0
    if "gate_" in sp.name:
        # Open drivable/walkable driveway & park gates: collide ONLY the left & right gate posts (ZERO invisible wall!)
        pw = 0.28
        kit.col_bucket(sp.name).add_box(-hl, -hl + pw, -ht_col, ht_col, z_bot_col, sp.height_m - sp.z_sink)
        kit.col_bucket(sp.name).add_box(hl - pw, hl, -ht_col, ht_col, z_bot_col, sp.height_m - sp.z_sink)
    else:
        kit.col_bucket(sp.name).add_box(-hl, hl, -ht_col, ht_col, z_bot_col, sp.height_m - sp.z_sink)
    return kit


def _build_utility_pole(mats: dict[str, MaterialSpec], with_transformer: bool = False) -> KitMeshSet:
    """Authentic NYC Con Ed 10.4m timber distribution pole + double wood crossarms + insulators (+ optional transformer)."""
    kit = KitMeshSet(mats)
    # Main tapered creosote timber trunk (-0.65m subterranean skirt so slopes never show floating pole bases!)
    kit.bucket("util_creosote", 0).add_cylinder(0.0, 0.0, -0.65, 10.40, 0.17, 0.11, sides=10, uv_scale=0.6)
    # Galvanized steel kick plate & Con Ed asset tag at eye height
    kit.bucket("util_galv", 0).add_cylinder(0.0, 0.0, 0.0, 0.35, 0.18, 0.175, sides=10)
    kit.bucket("util_tag", 0).add_box(-0.175, -0.155, -0.07, 0.07, 1.95, 2.18, uv_fit_faces={"west"})
    kit.bucket("util_tag", 0).add_box(0.155, 0.175, -0.07, 0.07, 1.95, 2.18, uv_fit_faces={"east"})

    # Upper primary crossarm at Z=9.80m (perpendicular to wire span +X -> spans along Y = -1.28..+1.28m!)
    kit.bucket("util_crossarm", 0).add_box(-0.16, 0.02, -1.28, 1.28, 9.72, 9.86)
    # Diagonal steel V-braces under upper crossarm
    kit.bucket("util_galv", 0).add_pipe((0.0, 0.0, 9.10), (-0.07, -0.65, 9.74), 0.018, sides=6)
    kit.bucket("util_galv", 0).add_pipe((0.0, 0.0, 9.10), (-0.07, 0.65, 9.74), 0.018, sides=6)
    # 3 ceramic primary insulators matching PRIMARY_YS & PRIMARY_Z (9.96m)
    for iy in PRIMARY_YS:
        kit.bucket("util_galv", 0).add_cylinder(-0.07, iy, 9.85, 9.91, 0.016, 0.016, sides=6)
        kit.bucket("util_insul", 0).add_cylinder(-0.07, iy, 9.90, 10.01, 0.055, 0.042, sides=8)

    # Lower secondary/telecom crossarm at Z=8.45m (spans Y = -0.88..+0.88m)
    kit.bucket("util_crossarm", 0).add_box(-0.15, 0.02, -0.88, 0.88, 8.38, 8.50)
    kit.bucket("util_galv", 0).add_pipe((0.0, 0.0, 7.90), (-0.07, -0.48, 8.40), 0.015, sides=6)
    kit.bucket("util_galv", 0).add_pipe((0.0, 0.0, 7.90), (-0.07, 0.48, 8.40), 0.015, sides=6)
    # 2 ceramic secondary insulators matching SECONDARY_YS & SECONDARY_Z (8.58m)
    for iy in SECONDARY_YS:
        kit.bucket("util_galv", 0).add_cylinder(-0.07, iy, 8.49, 8.54, 0.014, 0.014, sides=6)
        kit.bucket("util_insul", 0).add_cylinder(-0.07, iy, 8.53, 8.63, 0.045, 0.036, sides=8)

    # Optional Con Ed pole-mounted cylindrical distribution transformer canister
    if with_transformer:
        kit.bucket("util_trans", 0).add_cylinder(0.42, 0.0, 7.15, 8.22, 0.27, 0.27, sides=12)
        kit.bucket("util_galv", 0).add_box(0.06, 0.24, -0.10, 0.10, 7.35, 7.46)
        kit.bucket("util_galv", 0).add_box(0.06, 0.24, -0.10, 0.10, 8.00, 8.11)
        # Dual porcelain HV bushings on top of canister + vertical service riser conduit
        kit.bucket("util_insul", 0).add_cylinder(0.42, -0.11, 8.22, 8.56, 0.045, 0.032, sides=8)
        kit.bucket("util_insul", 0).add_cylinder(0.42, 0.11, 8.22, 8.56, 0.045, 0.032, sides=8)
        kit.bucket("util_galv", 0).add_cylinder(0.19, 0.08, 0.0, 7.60, 0.032, 0.032, sides=6)

    # LOD1 lightweight pole + crossarm silhouette
    kit.bucket("util_creosote", 1).add_box(-0.15, 0.15, -0.15, 0.15, -0.60, 10.40)
    kit.bucket("util_crossarm", 1).add_box(-0.14, 0.04, -1.25, 1.25, 9.72, 9.88)
    if with_transformer:
        kit.bucket("util_trans", 1).add_box(0.16, 0.68, -0.26, 0.26, 7.15, 8.22)

    # Tight trunk-only BVH collision (ZERO crossarm/overhead collision!)
    kit.col_bucket("util_creosote").add_box(-0.17, 0.17, -0.17, 0.17, 0.0, 10.40)
    return kit


def _build_wire_span(mats: dict[str, MaterialSpec], span_len: float) -> KitMeshSet:
    """5-conductor sagged catenary overhead utility wire span extending along +X from x=0 to x=span_len.
    Intentionally carries ZERO collision (`kit.col` empty) so aircraft, trucks, and players never snag."""
    kit = KitMeshSet(mats)
    b0 = kit.bucket("util_wire", 0)
    b1 = kit.bucket("util_wire", 1)

    n_segs = 8
    primary_sag = 0.022 * span_len
    secondary_sag = 0.028 * span_len

    lines: list[tuple[float, float, float, float]] = [
        (y, PRIMARY_Z, primary_sag, 0.028) for y in PRIMARY_YS
    ] + [
        (y, SECONDARY_Z, secondary_sag, 0.024) for y in SECONDARY_YS
    ]

    for y_off, z_anchor, sag, rad in lines:
        pts: list[tuple[float, float, float]] = []
        for i in range(n_segs + 1):
            t = i / float(n_segs)
            x = span_len * t
            z = z_anchor - sag * 4.0 * t * (1.0 - t)
            pts.append((x, y_off, z))
        for i in range(n_segs):
            b0.add_pipe(pts[i], pts[i + 1], radius=rad, sides=4, cap_ends=False)
        # LOD1 2-segment sagged wire
        mid = (span_len * 0.5, y_off, z_anchor - sag)
        b1.add_pipe((0.0, y_off, z_anchor), mid, radius=rad * 1.15, sides=4, cap_ends=False)
        b1.add_pipe(mid, (span_len, y_off, z_anchor), radius=rad * 1.15, sides=4, cap_ends=False)

    return kit


def build_barriers_and_utilities_kit(render_previews: bool = True) -> dict[str, Any]:
    res_dir = ATLAS_RESOURCES_DIR / RESOURCE_NAME
    stream_dir = res_dir / "stream"
    cwxml_dir = res_dir / "cwxml"
    glb_dir = res_dir / "glb"
    render_dir = REPORTS_DIR / "renders" / RESOURCE_NAME
    stream_dir.mkdir(parents=True, exist_ok=True)
    render_dir.mkdir(parents=True, exist_ok=True)

    mats = _build_materials()
    textures = _generate_textures()
    ytd_path = compile_kit_ytd(textures, stream_dir, cwxml_dir, YTD_NAME)

    archetypes_meta: list[dict[str, Any]] = []
    preview_items: list[tuple[str, Path]] = []

    # 1. Compile all 10 visually isolated Meshy 3D barriers
    for sp in MESHY_BARRIER_SPECS:
        kit = _build_meshy_barrier_kit(sp, mats)
        meta = export_kit_drawable(
            sp.name,
            kit,
            stream_dir,
            cwxml_dir=cwxml_dir,
            glb_dir=glb_dir,
            lod_thresholds=(70.0, sp.lod_dist, sp.lod_dist + 40.0, 9998.0),
        )
        meta["lod_dist"] = sp.lod_dist
        meta["hd_texture_dist"] = 45.0
        meta["source"] = "meshy_3d"
        archetypes_meta.append(meta)

    # 2. Compile 5 procedural Con Ed utility pole & wire span archetypes
    proc_specs: list[tuple[str, KitMeshSet, float, int]] = [
        ("atbr_util_pole",       _build_utility_pole(mats, with_transformer=False), 185.0, 32),
        ("atbr_util_pole_trans", _build_utility_pole(mats, with_transformer=True),  185.0, 32),
        ("atbr_wire_span_25m",   _build_wire_span(mats, 25.0),                      155.0, 32),
        ("atbr_wire_span_35m",   _build_wire_span(mats, 35.0),                      165.0, 32),
        ("atbr_wire_span_45m",   _build_wire_span(mats, 45.0),                      175.0, 32),
    ]
    for name, kit, lod_d, flags in proc_specs:
        meta = export_kit_drawable(
            name,
            kit,
            stream_dir,
            cwxml_dir=cwxml_dir,
            glb_dir=glb_dir,
            lod_thresholds=(85.0, lod_d, lod_d + 40.0, 9998.0),
        )
        meta["lod_dist"] = lod_d
        meta["hd_texture_dist"] = 50.0
        meta["flags"] = flags
        meta["source"] = "procedural_nyc"
        archetypes_meta.append(meta)

    ytyp_path = write_kit_ytyp(archetypes_meta, YTD_NAME, YTYP_NAME, stream_dir, cwxml_dir)
    ymf_res = generate_manifest_ymf(stream_dir)
    write_kit_fxmanifest(
        res_dir,
        YTYP_NAME,
        "Project Atlas — Meshy 3D NYC Barriers, Fences, Gates, Retaining Walls & Con Ed Utility Poles/Wires",
    )

    # Validate 100% of compiled RSC7 binaries via rage-cli!
    rage_results: list[dict[str, Any]] = []
    for f in sorted(stream_dir.glob("*")):
        if f.suffix.lower() in (".ydr", ".ytd", ".ytyp", ".ymf"):
            rage_results.append(validate_rsc7_with_rage(f))
    all_ok = all(r["ok"] for r in rage_results)

    if render_previews:
        for meta in archetypes_meta:
            out_png = render_dir / f"{meta['name']}_3d.png"
            rr = render_3d_preview_with_rage(Path(meta["ydr_path"]), out_png, ytd_path=ytd_path, width=640, height=480)
            meta["preview_png"] = str(out_png) if rr["ok"] else ""
            if rr["ok"]:
                preview_items.append((f"{meta['name']} ({meta['tris_lod0']}t)", out_png))
        sheet_p = render_dir / "atlas_nyc_barriers_contact_sheet.png"
        make_contact_sheet(preview_items, sheet_p, cols=5, cell_w=420, cell_h=315)
    else:
        sheet_p = render_dir / "atlas_nyc_barriers_contact_sheet.png"

    total_bytes = sum(f.stat().st_size for f in stream_dir.glob("*") if f.is_file())
    report = {
        "resource_name": RESOURCE_NAME,
        "ytd_name": YTD_NAME,
        "ytyp_name": YTYP_NAME,
        "archetype_count": len(archetypes_meta),
        "meshy_barrier_count": len(MESHY_BARRIER_SPECS),
        "utility_archetype_count": len(proc_specs),
        "stream_total_mb": round(total_bytes / (1024 * 1024), 2),
        "rage_checked": len(rage_results),
        "rage_all_ok": all_ok,
        "rage_failures": [r for r in rage_results if not r["ok"]],
        "contact_sheet_png": str(sheet_p) if sheet_p.is_file() else "",
        "archetypes": archetypes_meta,
    }
    rep_path = REPORTS_DIR / f"{RESOURCE_NAME}_report.json"
    rep_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = build_barriers_and_utilities_kit(render_previews=True)
    print(json.dumps({k: v for k, v in rep.items() if k != "archetypes"}, indent=2))
    raise SystemExit(0 if rep["rage_all_ok"] else 1)
