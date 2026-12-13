"""Procedural texture dictionary, multi-LOD RSC7 drawables, collisions, and wire/seam geometry."""

from __future__ import annotations

import math
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import szio.gta5 as sg5
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point
from szio.gta5.drawables import AssetDrawable, RenderMask
from szio.gta5.textures import AssetTextureDictionary, EmbeddedTexture
from szio.types import DataSource, Vector

from atlas_environment.config import (
    BUILD_DIR,
    CC0_TEXTURES_DIR,
    SID_TILES_DIR,
    TEXCONV_EXE,
    epsg32118_to_fivem,
    sample_dem_elevation_m,
    tile_bounds_epsg32118,
)
from atlas_foundation.asset_pipeline import (
    STANDARD_VERTEX_ATTR_DTYPES,
    ArchMeshBucket,
    Geometry,
    LodLevel,
    Model,
    RenderBucket,
    ShaderGroup,
    ShaderInst,
    ShaderParameter,
    VertexDataType,
    _compute_normals_and_tangents,
    build_ybn_from_buckets,
    export_asset_dual,
)

# Self-contained `atenv_` materials mapped to `atenv_shared_env.ytd` & GTA collision material IDs
ATENV_MATERIALS: dict[str, dict[str, Any]] = {
    "atenv_sidewalk": {
        "diff": "atenv_sidewalk_diff",
        "nrm": "atenv_sidewalk_nrm",
        "spec": "atenv_sidewalk_spec",
        "ph": 1,
    },
    "atenv_curb": {
        "diff": "atenv_curb_diff",
        "nrm": "atenv_curb_nrm",
        "spec": "atenv_flat_spec",
        "ph": 1,
    },
    "atenv_tactile": {
        "diff": "atenv_tactile_yellow_diff",
        "nrm": "atenv_tactile_yellow_nrm",
        "spec": "atenv_flat_spec",
        "ph": 1,
    },
    "atenv_asphalt": {
        "diff": "atenv_asphalt_diff",
        "nrm": "atenv_asphalt_nrm",
        "spec": "atenv_flat_spec",
        "ph": 4,
    },
    "atenv_wood_pole": {
        "diff": "atenv_wood_pole_diff",
        "nrm": "atenv_wood_pole_nrm",
        "spec": "atenv_flat_spec",
        "ph": 53,
    },
    "atenv_metal_galv": {
        "diff": "atenv_metal_galv_diff",
        "nrm": "atenv_flat_nrm",
        "spec": "atenv_metal_spec",
        "ph": 64,
    },
    "atenv_wire_dark": {
        "diff": "atenv_wire_dark_diff",
        "nrm": "atenv_flat_nrm",
        "spec": "atenv_flat_spec",
        "ph": 64,
    },
    "atenv_sign_stop": {
        "diff": "atenv_sign_stop_diff",
        "nrm": "atenv_flat_nrm",
        "spec": "atenv_metal_spec",
        "ph": 64,
    },
    "atenv_sign_speed25": {
        "diff": "atenv_sign_speed25_diff",
        "nrm": "atenv_flat_nrm",
        "spec": "atenv_metal_spec",
        "ph": 64,
    },
    "atenv_sign_street": {
        "diff": "atenv_sign_street_diff",
        "nrm": "atenv_flat_nrm",
        "spec": "atenv_metal_spec",
        "ph": 64,
    },
    "atenv_concrete_pier": {
        "diff": "atenv_concrete_pier_diff",
        "nrm": "atenv_sidewalk_nrm",
        "spec": "atenv_sidewalk_spec",
        "ph": 1,
    },
}


def _register_ph_materials_for_ybn() -> None:
    """Register `atenv_*` keys into `SHARED_MATERIALS` runtime lookup so `build_ybn_from_buckets` resolves PH IDs."""
    from atlas_foundation import asset_pipeline as ap

    for k, v in ATENV_MATERIALS.items():
        if k not in ap.SHARED_MATERIALS:
            ap.SHARED_MATERIALS[k] = {
                "diff": v["diff"],
                "nrm": v["nrm"],
                "spec": v["spec"],
                "ph": v["ph"],
                "color": (160, 160, 160, 255),
            }


def _make_atenv_shader(mat_name: str) -> ShaderInst:
    spec = ATENV_MATERIALS[mat_name]
    params = [
        ShaderParameter("DiffuseSampler", spec["diff"]),
        ShaderParameter("BumpSampler", spec["nrm"]),
        ShaderParameter("SpecSampler", spec["spec"]),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((0.70, 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((0.25, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((24.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec",
        preset_filename="normal_spec.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=params,
    )


def _encode_dds(png_path: Path, out_dir: Path, fmt: str = "BC1_UNORM") -> Path:
    res = subprocess.run(
        [str(TEXCONV_EXE), "-f", fmt, "-m", "0", "-y", "-o", str(out_dir), str(png_path)],
        capture_output=True,
        text=True,
    )
    dds = out_dir / f"{png_path.stem}.dds"
    if res.returncode != 0 or not dds.exists():
        raise RuntimeError(f"texconv failed for {png_path}: {res.stderr[:300]}")
    return dds


def build_atenv_shared_ytd(out_stream_dir: Path, cwxml_dir: Path | None = None) -> Path:
    """Build compact mipmapped BC1 `.ytd` (`atenv_shared_env.ytd`) for all environment drawables."""
    out_stream_dir.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    embedded: dict[str, EmbeddedTexture] = {}

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        png_dir = tmp / "png"
        dds_dir = tmp / "dds"
        png_dir.mkdir()
        dds_dir.mkdir()

        def _pack(name: str, img: Image.Image, fmt: str = "BC1_UNORM") -> None:
            p = png_dir / f"{name}.png"
            img.save(p)
            dds = _encode_dds(p, dds_dir, fmt=fmt)
            embedded[name] = EmbeddedTexture(
                name=name,
                width=img.width,
                height=img.height,
                data=DataSource.create(dds.read_bytes(), name=f"{name}.dds"),
            )

        # 1. Sidewalk & Concrete Pier (reuse CC0 sidewalk_concrete if present, scored 256x256/512x512)
        cc0_sw = CC0_TEXTURES_DIR / "sidewalk_concrete" / "sidewalk_concrete_diffuse.jpg"
        cc0_sw_n = CC0_TEXTURES_DIR / "sidewalk_concrete" / "sidewalk_concrete_normal_dx.jpg"
        if cc0_sw.exists():
            sw_img = Image.open(cc0_sw).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
        else:
            sw_img = Image.new("RGB", (256, 256), (178, 175, 168))
        sw_d = ImageDraw.Draw(sw_img)
        for i in range(0, sw_img.width, sw_img.width // 4):
            sw_d.line([(i, 0), (i, sw_img.height - 1)], fill=(138, 136, 130), width=2)
            sw_d.line([(0, i), (sw_img.width - 1, i)], fill=(138, 136, 130), width=2)
        _pack("atenv_sidewalk_diff", sw_img)
        sw_n = (
            Image.open(cc0_sw_n).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS)
            if cc0_sw_n.exists()
            else Image.new("RGB", (128, 128), (128, 128, 255))
        )
        _pack("atenv_sidewalk_nrm", sw_n)
        _pack("atenv_sidewalk_spec", Image.new("RGB", (64, 64), (48, 72, 56)))

        # Granite/concrete NYC curb stone
        curb = Image.new("RGB", (256, 256), (146, 145, 142))
        cd = ImageDraw.Draw(curb)
        for y in range(0, 256, 64):
            cd.line([(0, y), (255, y)], fill=(112, 112, 110), width=3)
        _pack("atenv_curb_diff", curb)
        _pack("atenv_curb_nrm", sw_n.resize((128, 128)))

        # Concrete marine pier / apron (slightly warmer weathered marine grey)
        pier = Image.new("RGB", (256, 256), (148, 144, 136))
        pd = ImageDraw.Draw(pier)
        for y in range(0, 256, 32):
            pd.line([(0, y), (255, y)], fill=(120, 116, 110), width=1)
        _pack("atenv_concrete_pier_diff", pier)

        # ADA Tactile Warning Yellow truncated domes
        tac = Image.new("RGB", (128, 128), (222, 182, 24))
        tdr = ImageDraw.Draw(tac)
        tac_n = Image.new("RGB", (128, 128), (128, 128, 255))
        tn_d = ImageDraw.Draw(tac_n)
        for gx in range(8, 128, 16):
            for gy in range(8, 128, 16):
                tdr.ellipse([gx - 4, gy - 4, gx + 4, gy + 4], fill=(246, 208, 42), outline=(170, 138, 14))
                tn_d.ellipse([gx - 4, gy - 4, gx + 4, gy + 4], fill=(155, 155, 255))
        _pack("atenv_tactile_yellow_diff", tac)
        _pack("atenv_tactile_yellow_nrm", tac_n)

        # Asphalt road seam filler (deterministic subtle mineral speckle)
        rng = np.random.default_rng(808)
        noise = rng.integers(36, 64, size=(256, 256), dtype=np.uint8)
        asp_arr = np.stack([noise, noise, noise + 2], axis=-1)
        _pack("atenv_asphalt_diff", Image.fromarray(asp_arr, mode="RGB"))
        _pack("atenv_asphalt_nrm", Image.new("RGB", (128, 128), (128, 128, 255)))

        # Creosote utility pole timber grain
        wood = Image.new("RGB", (256, 256), (92, 68, 46))
        wd = ImageDraw.Draw(wood)
        for x in range(0, 256, 6):
            shade = 74 + ((x * 7) % 34)
            wd.line([(x, 0), (x, 255)], fill=(shade, int(shade * 0.72), int(shade * 0.48)), width=2)
        _pack("atenv_wood_pole_diff", wood)
        _pack("atenv_wood_pole_nrm", Image.new("RGB", (128, 128), (128, 128, 255)))

        # Galvanized steel + insulated dark overhead cable
        _pack("atenv_metal_galv_diff", Image.new("RGB", (128, 128), (168, 174, 180)))
        _pack("atenv_wire_dark_diff", Image.new("RGB", (64, 64), (26, 28, 32)))
        _pack("atenv_flat_nrm", Image.new("RGB", (32, 32), (128, 128, 255)))
        _pack("atenv_flat_spec", Image.new("RGB", (32, 32), (42, 64, 52)))
        _pack("atenv_metal_spec", Image.new("RGB", (64, 64), (175, 195, 145)))

        # STOP sign texture (256x256 bold octagonal border + STOP lettering blocks)
        s_stop = Image.new("RGB", (256, 256), (188, 26, 28))
        sd = ImageDraw.Draw(s_stop)
        sd.polygon([(74, 10), (182, 10), (246, 74), (246, 182), (182, 246), (74, 246), (10, 182), (10, 74)], outline=(245, 245, 245), width=8)
        sd.text((88, 118), "STOP", fill=(250, 250, 250))
        _pack("atenv_sign_stop_diff", s_stop)

        # SPEED LIMIT 25 NYC plate
        s_spd = Image.new("RGB", (256, 256), (242, 244, 246))
        spd_d = ImageDraw.Draw(s_spd)
        spd_d.rectangle([12, 12, 244, 244], outline=(24, 26, 30), width=6)
        spd_d.text((64, 38), "NYC SPEED LIMIT", fill=(20, 22, 24))
        spd_d.text((104, 125), "25 MPH", fill=(20, 22, 24))
        _pack("atenv_sign_speed25_diff", s_spd)

        # NYC DOT green street blade plate
        s_str = Image.new("RGB", (256, 128), (18, 98, 56))
        str_d = ImageDraw.Draw(s_str)
        str_d.rectangle([6, 6, 250, 122], outline=(240, 244, 240), width=4)
        str_d.text((34, 54), "RICHMOND TER  SI", fill=(246, 248, 246))
        _pack("atenv_sign_street_diff", s_str)

    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, "atenv_shared_env")
    return out_stream_dir / "atenv_shared_env.ytd"


def _buckets_to_geoms_and_shaders(buckets: dict[str, ArchMeshBucket]) -> tuple[list[Geometry], list[ShaderInst], np.ndarray, int]:
    shaders: list[ShaderInst] = []
    geoms: list[Geometry] = []
    all_pts = []
    total_tris = 0
    for mat_name, b in buckets.items():
        if not b.faces:
            continue
        verts = np.asarray(b.verts, dtype=np.float32)
        faces = np.asarray(b.faces, dtype=np.int32)
        uvs = np.asarray(b.uvs, dtype=np.float32)
        normals, tangents = _compute_normals_and_tangents(verts, faces, uvs)
        n_v = len(verts)
        vb = np.zeros(
            n_v,
            dtype=[
                STANDARD_VERTEX_ATTR_DTYPES["Position"],
                STANDARD_VERTEX_ATTR_DTYPES["Normal"],
                STANDARD_VERTEX_ATTR_DTYPES["Colour0"],
                STANDARD_VERTEX_ATTR_DTYPES["Colour1"],
                STANDARD_VERTEX_ATTR_DTYPES["TexCoord0"],
                STANDARD_VERTEX_ATTR_DTYPES["Tangent"],
            ],
        )
        vb["Position"] = verts
        vb["Normal"] = normals
        vb["Colour0"] = np.tile(np.array((235, 235, 235, 255), dtype=np.uint8), (n_v, 1))
        vb["Colour1"] = np.zeros((n_v, 4), dtype=np.uint8)
        vb["TexCoord0"] = uvs
        vb["Tangent"] = tangents

        sidx = len(shaders)
        shaders.append(_make_atenv_shader(mat_name))
        geoms.append(
            Geometry(
                vertex_data_type=VertexDataType.DEFAULT,
                vertex_buffer=vb,
                index_buffer=faces.ravel().astype(np.uint32),
                bone_ids=np.array([], dtype=np.uint16),
                shader_index=sidx,
            )
        )
        all_pts.append(verts)
        total_tris += len(faces)
    if not all_pts:
        raise RuntimeError("Empty bucket dictionary passed to drawable compiler!")
    return geoms, shaders, np.vstack(all_pts), total_tris


def compile_atenv_drawable(
    name: str,
    buckets_hi: dict[str, ArchMeshBucket],
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    buckets_med: dict[str, ArchMeshBucket] | None = None,
    buckets_low: dict[str, ArchMeshBucket] | None = None,
    with_collision: bool = True,
) -> dict[str, Any]:
    """Compile a multi-LOD RSC7 `.ydr` + optional `.ybn` + CWXML into `out_stream_dir`."""
    _register_ph_materials_for_ybn()
    geoms_hi, shaders, stacked_hi, tris_hi = _buckets_to_geoms_and_shaders(buckets_hi)
    bmin = tuple(float(x) for x in stacked_hi.min(axis=0))
    bmax = tuple(float(x) for x in stacked_hi.max(axis=0))

    models_map: dict[LodLevel, list[Model]] = {
        LodLevel.HIGH: [Model(bone_index=0, geometries=geoms_hi, mask=RenderMask(0xFF), has_skin=False, matrix_count=0, flags=0)]
    }
    med_src = buckets_med if buckets_med else buckets_hi
    low_src = buckets_low if buckets_low else med_src
    geoms_m, shaders_m, _, tris_med = _buckets_to_geoms_and_shaders(med_src)
    if len(shaders_m) == len(shaders):
        models_map[LodLevel.MEDIUM] = [
            Model(bone_index=0, geometries=geoms_m, mask=RenderMask(0xFF), has_skin=False, matrix_count=0, flags=0)
        ]
    geoms_l, shaders_l, _, tris_low = _buckets_to_geoms_and_shaders(low_src)
    if len(shaders_l) == len(shaders):
        models_map[LodLevel.LOW] = [
            Model(bone_index=0, geometries=geoms_l, mask=RenderMask(0xFF), has_skin=False, matrix_count=0, flags=0)
        ]

    drawable = AssetDrawable(
        name=name,
        bounds=None,
        skeleton=None,
        shader_group=ShaderGroup(shaders=shaders, embedded_textures={}),
        models=models_map,
        lod_thresholds={LodLevel.HIGH: 85.0, LodLevel.MEDIUM: 170.0, LodLevel.LOW: 350.0},
        lights=[],
    )
    export_asset_dual(drawable, out_stream_dir, cwxml_dir, name)
    ybn_path = None
    col_tris = 0
    if with_collision and any(b.collidable and b.faces for b in buckets_hi.values()):
        col_src = buckets_med if (buckets_med and any(b.collidable and b.faces for b in buckets_med.values())) else buckets_hi
        ybn_path, col_tris = build_ybn_from_buckets(name, col_src, out_stream_dir, cwxml_dir)

    return {
        "name": name,
        "ydr_path": str(out_stream_dir / f"{name}.ydr"),
        "ybn_path": str(ybn_path) if ybn_path else None,
        "bb_min": bmin,
        "bb_max": bmax,
        "tris_hi": tris_hi,
        "tris_med": tris_med,
        "tris_low": tris_low,
        "col_tris": col_tris,
    }


def _add_prism_tube(
    bucket: ArchMeshBucket,
    pts: list[tuple[float, float, float]],
    radius: float,
    sides: int = 4,
    uv_scale: float = 0.25,
) -> None:
    """Extrude an n-sided tube along `pts` without end caps (fast wire/pole geometry)."""
    rings: list[list[tuple[float, float, float]]] = []
    for i, p in enumerate(pts):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(len(pts) - 1, i + 1)]
        t = np.array([p_next[0] - p_prev[0], p_next[1] - p_prev[1], p_next[2] - p_prev[2]], dtype=float)
        norm = np.linalg.norm(t)
        t = t / norm if norm > 1e-6 else np.array([1.0, 0.0, 0.0])
        up = np.array([0.0, 0.0, 1.0]) if abs(t[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = np.cross(t, up)
        u /= np.linalg.norm(u)
        v = np.cross(t, u)
        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            off = (math.cos(ang) * u + math.sin(ang) * v) * radius
            ring.append((p[0] + float(off[0]), p[1] + float(off[1]), p[2] + float(off[2])))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(sides):
            sn = (s + 1) % sides
            bucket.add_quad(r0[s], r0[sn], r1[sn], r1[s], uv_scale=uv_scale)


def build_utility_pole_asset(out_stream_dir: Path, cwxml_dir: Path | None) -> dict[str, Any]:
    """Build standard wooden utility pole with footing `-0.25..+9.2 m` & crossarm at `+8.10..8.25 m`."""
    def _make_buckets(sides: int) -> dict[str, ArchMeshBucket]:
        b_wood = ArchMeshBucket("atenv_wood_pole", [], [], [])
        b_metal = ArchMeshBucket("atenv_metal_galv", [], [], [])
        # Vertical tapered shaft from -0.25m buried footing to +9.20m top
        rings = []
        for z, rad in ((-0.25, 0.18), (0.0, 0.18), (4.5, 0.15), (9.2, 0.12)):
            ring = [
                (rad * math.cos(2 * math.pi * s / sides), rad * math.sin(2 * math.pi * s / sides), z)
                for s in range(sides)
            ]
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(sides):
                sn = (s + 1) % sides
                b_wood.add_quad(r0[s], r0[sn], r1[sn], r1[s], uv_scale=0.5)
        # Galvanized double crossarm at Z = 8.10 m (insulators at X = -0.95, 0.0, +0.95, Z = 8.25 m)
        b_metal.add_box(-1.10, 1.10, -0.07, 0.07, 8.04, 8.18, uv_scale=1.0)
        for ix in (-0.95, 0.0, 0.95):
            b_metal.add_box(ix - 0.04, ix + 0.04, -0.04, 0.04, 8.18, 8.29, uv_scale=1.0)
        return {"atenv_wood_pole": b_wood, "atenv_metal_galv": b_metal}

    return compile_atenv_drawable(
        "atenv_upole_std",
        buckets_hi=_make_buckets(8),
        buckets_med=_make_buckets(6),
        buckets_low=_make_buckets(4),
        out_stream_dir=out_stream_dir,
        cwxml_dir=cwxml_dir,
        with_collision=True,
    )


def build_sign_asset(
    name: str,
    face_mat: str,
    plate_w: float,
    plate_h: float,
    post_h: float,
    out_stream_dir: Path,
    cwxml_dir: Path | None,
    double_blade: bool = False,
) -> dict[str, Any]:
    """Build NYC street / traffic sign centered at post ground base (0,0,0), front face pointing -Y."""
    def _make(detail: bool) -> dict[str, ArchMeshBucket]:
        b_post = ArchMeshBucket("atenv_metal_galv", [], [], [])
        b_face = ArchMeshBucket(face_mat, [], [], [])
        b_post.add_box(-0.03, 0.03, -0.03, 0.03, -0.22, post_h, uv_scale=1.0)
        z0, z1 = post_h - plate_h, post_h
        hw = plate_w * 0.5
        if double_blade:
            b_face.add_box(-hw, hw, -0.015, 0.015, z0, z1, uv_scale=1.0)
            if detail:
                b_face.add_box(-0.015, 0.015, -hw, hw, z0 + 0.24, z1 + 0.24, uv_scale=1.0)
        else:
            # Front & back UV-mapped [0..1] faces cleanly framing the whole sign texture in front of post (-0.03..+0.03)
            base = len(b_face.verts)
            b_face.verts.extend([(-hw, -0.048, z0), (hw, -0.048, z0), (hw, -0.048, z1), (-hw, -0.048, z1)])
            b_face.uvs.extend([(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
            b_face.faces.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
            if detail:
                b_post.add_box(-hw, hw, -0.045, -0.008, z0, z1, omit_faces={"south"}, uv_scale=1.0)
        return {"atenv_metal_galv": b_post, face_mat: b_face}

    return compile_atenv_drawable(
        name,
        buckets_hi=_make(True),
        buckets_med=_make(True),
        buckets_low=_make(False),
        out_stream_dir=out_stream_dir,
        cwxml_dir=cwxml_dir,
        with_collision=True,
    )


def build_sg_shore_apron_asset(out_stream_dir: Path, cwxml_dir: Path | None) -> dict[str, Any]:
    """Build strictly shore-side St. George Slip 3 abutment apron, pile bents under gangway & fender dolphins.

    Anchor placed at `(6914.5, 7829.6, 2.30)`, heading `+37.0 deg`. Geometry stays `X <= 6921.5`,
    leaving `>= 1.75 m` separation from `si_ollis_ferry` (`X >= 6923.25`) and stopping `3 cm` below
    gangway collision bottom (`world Z = 5.22 m` vs `5.25 m`).
    """
    def _make(include_bollards: bool) -> dict[str, ArchMeshBucket]:
        b_conc = ArchMeshBucket("atenv_concrete_pier", [], [], [])
        b_wood = ArchMeshBucket("atenv_wood_pole", [], [], [])
        b_mtl = ArchMeshBucket("atenv_metal_galv", [], [], [])

        # Bulkhead cap & walkway apron from local x=-9.0..+2.0 (world X <= ~6916.1), Z=-3.5..0.0 (world -1.2..2.3m)
        b_conc.add_box(-9.0, 2.0, -7.5, 7.5, -3.5, 0.0, uv_scale=0.18)
        # Reinforced concrete pile bents supporting gangway shore end (world Z=-1.5..+5.22m => local Z=-3.8..+2.92m)
        for bx in (0.5, 5.2):
            for by in (-2.05, +2.05):
                b_conc.add_box(bx - 0.35, bx + 0.35, by - 0.35, by + 0.35, -3.8, 2.80, uv_scale=0.35)
            # Transverse concrete bent cap beam at local Z=2.60..2.92 (world Z=4.90..5.22m, 3cm clear under col bottom 5.25!)
            b_conc.add_box(bx - 0.42, bx + 0.42, -2.55, 2.55, 2.58, 2.92, uv_scale=0.35)

        # Timber harbor fender dolphin clusters flanking Slip 3 shoreline (safe clear of Ollis Ferry)
        for dy in (-4.4, +4.4):
            b_wood.add_box(4.5, 5.5, dy - 0.45, dy + 0.45, -3.8, 1.8, uv_scale=0.35)

        if include_bollards:
            for ix in (-7.0, -4.5, -2.0):
                for iy in (-6.0, +6.0):
                    b_mtl.add_box(ix - 0.14, ix + 0.14, iy - 0.14, iy + 0.14, -0.05, 0.98, uv_scale=1.0)
        return {"atenv_concrete_pier": b_conc, "atenv_wood_pole": b_wood, "atenv_metal_galv": b_mtl}

    return compile_atenv_drawable(
        "atenv_sg_shore_apron",
        buckets_hi=_make(True),
        buckets_med=_make(True),
        buckets_low=_make(False),
        out_stream_dir=out_stream_dir,
        cwxml_dir=cwxml_dir,
        with_collision=True,
    )


def build_tile_seam_bridge_asset(
    tile_id: str,
    ctx: Any,
    out_stream_dir: Path,
    cwxml_dir: Path | None,
    owned_edges: tuple[str, ...] = ("W", "S", "E", "N"),
) -> dict[str, Any]:
    """Build tile-border continuous sidewalk/road seam bridges & ADA tactile curb ramps centered on tile center."""
    tshort = tile_id.replace("tile_", "t")
    asset_name = f"atenv_seams_{tshort}"
    min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tile_id)
    ce, cn = 0.5 * (min_e + max_e), 0.5 * (min_n + max_n)
    origin_fx, origin_fy, origin_fz = epsg32118_to_fivem(
        ce, cn, sample_dem_elevation_m(ce, cn, SID_TILES_DIR) or 10.0
    )

    b_sw = ArchMeshBucket("atenv_sidewalk", [], [], [])
    b_curb = ArchMeshBucket("atenv_curb", [], [], [])
    b_tac = ArchMeshBucket("atenv_tactile", [], [], [])
    b_asp = ArchMeshBucket("atenv_asphalt", [], [], [])

    def _to_loc(em: float, nm: float, zm: float) -> tuple[float, float, float]:
        fx, fy, fz = epsg32118_to_fivem(em, nm, zm)
        return (fx - origin_fx, fy - origin_fy, fz - origin_fz)

    # 1. Sample South & West tile borders on every tile (and East/North on coastal boundaries),
    # eliminating 0.200m sidewalk troughs & facing boundary curb walls across neighbor tile interfaces.
    step_m = 2.0
    # West edge: em == min_e, sample nm
    # South edge: nm == min_n, sample em
    # East edge: em == max_e, sample nm
    # North edge: nm == max_n, sample em
    def _emit_border_bridges(axis: str, coord: float, s0: float, s1: float) -> None:
        s_vals = np.arange(s0 + step_m * 0.5, s1, step_m)
        for sv in s_vals:
            em, nm = (coord, float(sv)) if axis == "x" else (float(sv), coord)
            pt = Point(em, nm).buffer(0.8)
            in_sw = bool(ctx.sidewalk_union and ctx.sidewalk_union.intersects(pt))
            in_rb = bool(ctx.roadbed_union and ctx.roadbed_union.intersects(pt))
            in_wat = bool(ctx.water_union and ctx.water_union.contains(Point(em, nm)))
            if in_wat or (not in_sw and not in_rb):
                continue

            if axis == "x":
                za = sample_dem_elevation_m(coord - 0.65, float(sv), SID_TILES_DIR)
                zb = sample_dem_elevation_m(coord + 0.65, float(sv), SID_TILES_DIR)
            else:
                za = sample_dem_elevation_m(float(sv), coord - 0.65, SID_TILES_DIR)
                zb = sample_dem_elevation_m(float(sv), coord + 0.65, SID_TILES_DIR)
            if za is None or zb is None:
                continue
            z_mid = 0.5 * (za + zb)

            hw_len = step_m * 0.52
            if in_sw:
                # 0.90m bridge covering +/-0.45m across boundary at +0.168m covering V3 curb walls & 0.20m gap
                half_w = 0.45
                z_top = z_mid + 0.168
                z_bot = z_mid - 0.35
                p00 = _to_loc(em - (half_w if axis == "x" else hw_len), nm - (hw_len if axis == "x" else half_w), z_top)
                p10 = _to_loc(em + (half_w if axis == "x" else hw_len), nm - (hw_len if axis == "x" else half_w), z_top)
                p11 = _to_loc(em + (half_w if axis == "x" else hw_len), nm + (hw_len if axis == "x" else half_w), z_top)
                p01 = _to_loc(em - (half_w if axis == "x" else hw_len), nm + (hw_len if axis == "x" else half_w), z_top)
                b_sw.add_quad(p00, p10, p11, p01, uv_scale=0.3)
                # Subtle skirt on outside edges only if bordering roadbed
                b00 = (p00[0], p00[1], z_bot - origin_fz)
                b10 = (p10[0], p10[1], z_bot - origin_fz)
                b_curb.add_quad(b00, b10, p10, p00, uv_scale=0.3)
            elif in_rb:
                # Continuous asphalt ramp bridging border step across +/-1.1m
                half_w = 1.15
                z_l = (za if axis == "x" else za) + 0.008
                z_r = (zb if axis == "x" else zb) + 0.008
                if axis == "x":
                    p00 = _to_loc(coord - half_w, nm - hw_len, z_l)
                    p10 = _to_loc(coord + half_w, nm - hw_len, z_r)
                    p11 = _to_loc(coord + half_w, nm + hw_len, z_r)
                    p01 = _to_loc(coord - half_w, nm + hw_len, z_l)
                else:
                    p00 = _to_loc(em - hw_len, coord - half_w, z_l)
                    p10 = _to_loc(em + hw_len, coord - half_w, z_l)
                    p11 = _to_loc(em + hw_len, coord + half_w, z_r)
                    p01 = _to_loc(em - hw_len, coord + half_w, z_r)
                b_asp.add_quad(p00, p10, p11, p01, uv_scale=0.2)

    if "W" in owned_edges:
        _emit_border_bridges("x", min_e, min_n, max_n)
    if "S" in owned_edges:
        _emit_border_bridges("y", min_n, min_e, max_e)
    if "E" in owned_edges:
        _emit_border_bridges("x", max_e, min_n, max_n)
    if "N" in owned_edges:
        _emit_border_bridges("y", max_n, min_e, max_e)

    # 2. ADA Tactile Curb Ramps along interior corners where sidewalk meets roadbed near intersections
    ramp_count = 0
    if ctx.sidewalk_union and ctx.roadbed_union and ctx.centerline_items:
        # Find CSCL node intersections using segment endpoint clustering
        endpts: list[tuple[float, float]] = []
        for g, _ in ctx.centerline_items:
            sub = min(g.geoms, key=lambda l: l.length) if g.geom_type == "MultiLineString" else g
            if len(sub.coords) >= 2:
                endpts.append((float(sub.coords[0][0]), float(sub.coords[0][1])))
                endpts.append((float(sub.coords[-1][0]), float(sub.coords[-1][1])))
        seen_ramps: list[tuple[float, float]] = []
        for ex, ey in endpts:
            if not (min_e + 6.0 <= ex <= max_e - 6.0 and min_n + 6.0 <= ey <= max_n - 6.0):
                continue
            if any(math.hypot(ex - rx, ey - ry) < 22.0 for rx, ry in seen_ramps):
                continue
            pt = Point(ex, ey)
            # Find nearest sidewalk edge within 16m
            if ctx.sidewalk_union.distance(pt) < 16.0:
                nearest_sw_pt = ctx.sidewalk_union.boundary.interpolate(ctx.sidewalk_union.boundary.project(pt))
                dx, dy = ex - nearest_sw_pt.x, ey - nearest_sw_pt.y
                dist = math.hypot(dx, dy)
                if dist < 1e-3:
                    continue
                ux, uy = dx / dist, dy / dist
                tx, ty = -uy, ux
                rx, ry = nearest_sw_pt.x, nearest_sw_pt.y
                # Verify ramp is well away from water/buildings
                if ctx.building_union and ctx.building_union.distance(Point(rx, ry)) < 1.5:
                    continue
                z0 = sample_dem_elevation_m(rx, ry, SID_TILES_DIR)
                if z0 is None:
                    continue
                # Tactile dome yellow strip at top of ramp + flush sloped ramp toward street
                rw = 0.70
                p_back_l = _to_loc(rx - ux * 0.9 - tx * rw, ry - uy * 0.9 - ty * rw, z0 + 0.165)
                p_back_r = _to_loc(rx - ux * 0.9 + tx * rw, ry - uy * 0.9 + ty * rw, z0 + 0.165)
                p_mid_r = _to_loc(rx - ux * 0.25 + tx * rw, ry - uy * 0.25 + ty * rw, z0 + 0.165)
                p_mid_l = _to_loc(rx - ux * 0.25 - tx * rw, ry - uy * 0.25 - ty * rw, z0 + 0.165)
                p_lip_l = _to_loc(rx + ux * 0.55 - tx * rw, ry + uy * 0.55 - ty * rw, z0 + 0.015)
                p_lip_r = _to_loc(rx + ux * 0.55 + tx * rw, ry + uy * 0.55 + ty * rw, z0 + 0.015)
                b_tac.add_quad(p_back_l, p_back_r, p_mid_r, p_mid_l, uv_scale=1.2)
                b_curb.add_quad(p_mid_l, p_mid_r, p_lip_r, p_lip_l, uv_scale=0.5)
                seen_ramps.append((ex, ey))
                ramp_count += 1
                if ramp_count >= 55:
                    break

    # Ensure at least one tiny non-empty quad even if coastal edge sparse
    if not (b_sw.faces or b_asp.faces or b_tac.faces):
        b_sw.add_quad((-0.2, -0.2, 0.0), (0.2, -0.2, 0.0), (0.2, 0.2, 0.0), (-0.2, 0.2, 0.0))

    buckets_hi = {k: v for k, v in (("atenv_sidewalk", b_sw), ("atenv_curb", b_curb), ("atenv_tactile", b_tac), ("atenv_asphalt", b_asp)) if v.faces}
    res = compile_atenv_drawable(
        asset_name,
        buckets_hi=buckets_hi,
        out_stream_dir=out_stream_dir,
        cwxml_dir=cwxml_dir,
        with_collision=True,
    )
    res["origin_fivem"] = (origin_fx, origin_fy, origin_fz)
    res["ramp_count"] = ramp_count
    return res


def build_tile_wire_network_asset(
    tile_id: str,
    poles: list[dict[str, Any]],
    wire_edges: list[tuple[int, int]],
    out_stream_dir: Path,
    cwxml_dir: Path | None,
) -> dict[str, Any] | None:
    """Build connected 3-phase catenary wire spans anchored directly to pole insulator coordinates."""
    if not poles or not wire_edges:
        return None
    tshort = tile_id.replace("tile_", "t")
    asset_name = f"atenv_wires_{tshort}"
    min_e, min_n, max_e, max_n = tile_bounds_epsg32118(tile_id)
    ce, cn = 0.5 * (min_e + max_e), 0.5 * (min_n + max_n)
    origin_fx, origin_fy, origin_fz = epsg32118_to_fivem(
        ce, cn, sample_dem_elevation_m(ce, cn, SID_TILES_DIR) or 10.0
    )

    def _insulators_local(pole: dict[str, Any]) -> list[tuple[float, float, float]]:
        fx, fy, fz = pole["fivem_xyz"]
        # Pole insulator height matches atenv_upole_std local (+0.95/0/-0.95, 0, +8.25)
        yaw = math.radians(pole["yaw_deg"])
        cx, sx = math.cos(yaw), math.sin(yaw)
        pts = []
        for ix in (-0.95, 0.0, 0.95):
            wx = fx + ix * cx
            wy = fy + ix * sx
            wz = fz + 8.25
            pts.append((wx - origin_fx, wy - origin_fy, wz - origin_fz))
        return pts

    def _build_catenary(segs: int, sides: int) -> dict[str, ArchMeshBucket]:
        b_wire = ArchMeshBucket("atenv_wire_dark", [], [], [], collidable=False)
        for idx_a, idx_b in wire_edges:
            pa_ins = _insulators_local(poles[idx_a])
            pb_ins = _insulators_local(poles[idx_b])
            span_dist = math.dist(pa_ins[1][:2], pb_ins[1][:2])
            sag = max(0.18, min(0.68, span_dist * 0.014))
            for phase in range(3):
                p0 = pa_ins[phase]
                p1 = pb_ins[phase]
                curve = []
                for s in range(segs + 1):
                    t = s / segs
                    z_sag = sag * 4.0 * t * (1.0 - t)
                    curve.append(
                        (
                            p0[0] + (p1[0] - p0[0]) * t,
                            p0[1] + (p1[1] - p0[1]) * t,
                            p0[2] + (p1[2] - p0[2]) * t - z_sag,
                        )
                    )
                _add_prism_tube(b_wire, curve, radius=0.032, sides=sides, uv_scale=0.5)
        return {"atenv_wire_dark": b_wire}

    res = compile_atenv_drawable(
        asset_name,
        buckets_hi=_build_catenary(6, 3),
        buckets_med=_build_catenary(4, 3),
        buckets_low=_build_catenary(2, 3),
        out_stream_dir=out_stream_dir,
        cwxml_dir=cwxml_dir,
        with_collision=False,
    )
    res["origin_fivem"] = (origin_fx, origin_fy, origin_fz)
    res["span_count"] = len(wire_edges)
    res["conductor_count"] = len(wire_edges) * 3
    return res
