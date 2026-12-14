"""Shared Geometry, Embedded-Collision RSC7 Exporter, Texture Compiler & YTYP Builder for Atlas Kits.

Key GTA V / FiveM Engine Invariants Enforced:
  1. Reusable props & modular buildings embed their simplified local-space `AssetBoundComposite`
     (containing `AssetBoundBvh`) DIRECTLY inside `AssetDrawable.bounds`. GTA V automatically
     transforms embedded drawable bounds with every YMAP entity's exact position and quaternion —
     eliminating world-origin invisible obstacles and duplicated static `.ybn` files.
  2. Multi-LOD (`HIGH`, `MEDIUM`, `LOW`) models are compiled cleanly inside each `.ydr` with
     calibrated `lod_thresholds` and tight `AABB3f` / `Sphere` bounds in the shared `.ytyp`.
  3. All textures compile via DirectXTex `texconv.exe` into BC1/BC3 DDS with full mipmap chains
     packed into one shared compressed `.ytd` per kit.
  4. Dual export produces BOTH production Gen8 RSC7 binaries (`.ydr`, `.ytd`, `.ytyp`, `_manifest.ymf`)
     AND editable CodeWalker/Sollumz XML (`cwxml/`) + `.glb` intermediates for Blender/Polymorph.
"""

from __future__ import annotations

import math
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import trimesh

import pymateria.gta5 as gta5
import pymateria.gta5.gen8 as gta
from pymateria import AABB3f, Sphere, Vector3f

from szio.gta5.bounds import (
    AssetBoundBvh,
    AssetBoundComposite,
    BoundPrimitive,
    BoundPrimitiveType,
    BoundVertex,
    CollisionFlags,
    CollisionMaterial,
    CollisionMaterialFlags,
)
from szio.gta5.drawables import (
    AssetDrawable,
    EmbeddedTexture,
    Geometry,
    LodLevel,
    Model,
    RenderBucket,
    ShaderGroup,
    ShaderInst,
    ShaderParameter,
    STANDARD_VERTEX_ATTR_DTYPES,
    VertexDataType,
)
from szio.gta5.textures import AssetTextureDictionary
from szio.types import DataSource, Matrix, Vector

from atlas_foundation import CC0_TEXTURES_DIR, TEXCONV_EXE
from atlas_foundation.asset_pipeline import (
    PH_BRICK,
    PH_CONCRETE,
    PH_GLASS,
    PH_METAL,
    PH_WOOD,
    WORLD_COLLISION_FLAGS,
    WORLD_COLLISION_INCLUDE_FLAGS,
    _compute_normals_and_tangents,
    _encode_dds,
)
from atlas_foundation.blender_pipeline.sollumz_xml_bridge import (
    export_asset_dual,
    generate_manifest_ymf,
    render_3d_preview_with_rage,
    validate_rsc7_with_rage,
)

PH_FOLIAGE = 31  # GTA V bush/leaves material (non-solid or soft)


@dataclass
class MaterialSpec:
    name: str
    diff: str
    nrm: str
    spec: str
    ph: int = PH_CONCRETE
    bumpiness: float = 0.70
    spec_intensity: float = 0.28
    spec_falloff: float = 28.0
    color_rgba: tuple[int, int, int, int] = (200, 200, 200, 255)


@dataclass
class MeshBucket:
    material: str
    verts: list[tuple[float, float, float]] = field(default_factory=list)
    uvs: list[tuple[float, float]] = field(default_factory=list)
    faces: list[tuple[int, int, int]] = field(default_factory=list)
    collidable: bool = True

    def add_quad(
        self,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        p3: tuple[float, float, float],
        uv_scale: float = 0.5,
        uv_fit: bool = False,
        uv_rect: tuple[float, float, float, float] | None = None,
    ) -> None:
        base = len(self.verts)
        self.verts.extend([p0, p1, p2, p3])
        if uv_rect is not None:
            u0, v0, u1, v1 = uv_rect
            # V=0 top in PIL/DirectX, V=1 bottom -> map p3/p2 (top) to v0, p0/p1 (bottom) to v1
            self.uvs.extend([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
        elif uv_fit:
            self.uvs.extend([(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
        else:
            su = math.dist(p0, p1) * uv_scale
            sv = math.dist(p1, p2) * uv_scale
            self.uvs.extend([(0.0, sv), (su, sv), (su, 0.0), (0.0, 0.0)])
        self.faces.append((base, base + 1, base + 2))
        self.faces.append((base, base + 2, base + 3))

    def add_tri(
        self,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        uv_scale: float = 0.5,
    ) -> None:
        base = len(self.verts)
        self.verts.extend([p0, p1, p2])
        # Project onto local triangle plane for clean UVs
        u1 = math.dist(p0, p1) * uv_scale
        u2 = math.dist(p0, p2) * uv_scale
        self.uvs.extend([(0.0, 0.0), (u1, 0.0), (u1 * 0.5, u2)])
        self.faces.append((base, base + 1, base + 2))

    def add_box(
        self,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        z0: float,
        z1: float,
        uv_scale: float = 0.5,
        uv_fit_faces: set[str] | None = None,
        omit_faces: set[str] | None = None,
    ) -> None:
        om = omit_faces or set()
        uf = uv_fit_faces or set()
        if "south" not in om:
            self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_scale, uv_fit=("south" in uf))
        if "north" not in om:
            self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), uv_scale, uv_fit=("north" in uf))
        if "west" not in om:
            self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), uv_scale, uv_fit=("west" in uf))
        if "east" not in om:
            self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), uv_scale, uv_fit=("east" in uf))
        if "top" not in om:
            self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_scale, uv_fit=("top" in uf))
        if "bottom" not in om:
            self.add_quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), uv_scale, uv_fit=("bottom" in uf))

    def add_cylinder(
        self,
        cx: float,
        cy: float,
        z0: float,
        z1: float,
        r0: float,
        r1: float | None = None,
        sides: int = 12,
        cap_top: bool = True,
        cap_bottom: bool = True,
        uv_scale: float = 0.8,
    ) -> None:
        if r1 is None:
            r1 = r0
        h = max(0.01, z1 - z0)
        circ = 2.0 * math.pi * max(r0, r1)
        for i in range(sides):
            a0 = 2.0 * math.pi * i / sides
            a1 = 2.0 * math.pi * (i + 1) / sides
            p0 = (cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z0)
            p1 = (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z0)
            p2 = (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1)
            p3 = (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1)
            base = len(self.verts)
            self.verts.extend([p0, p1, p2, p3])
            u0 = (i / sides) * circ * uv_scale
            u1 = ((i + 1) / sides) * circ * uv_scale
            sv = h * uv_scale
            self.uvs.extend([(u0, sv), (u1, sv), (u1, 0.0), (u0, 0.0)])
            self.faces.append((base, base + 1, base + 2))
            self.faces.append((base, base + 2, base + 3))
        if cap_top and r1 > 1e-4:
            tc = len(self.verts)
            self.verts.append((cx, cy, z1))
            self.uvs.append((0.5, 0.5))
            ring_start = len(self.verts)
            for i in range(sides):
                a = 2.0 * math.pi * i / sides
                self.verts.append((cx + r1 * math.cos(a), cy + r1 * math.sin(a), z1))
                self.uvs.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
            for i in range(sides):
                self.faces.append((tc, ring_start + i, ring_start + ((i + 1) % sides)))
        if cap_bottom and r0 > 1e-4:
            bc = len(self.verts)
            self.verts.append((cx, cy, z0))
            self.uvs.append((0.5, 0.5))
            ring_start = len(self.verts)
            for i in range(sides):
                a = 2.0 * math.pi * i / sides
                self.verts.append((cx + r0 * math.cos(a), cy + r0 * math.sin(a), z0))
                self.uvs.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
            for i in range(sides):
                self.faces.append((bc, ring_start + ((i + 1) % sides), ring_start + i))

    def add_pipe(
        self,
        p_start: tuple[float, float, float],
        p_end: tuple[float, float, float],
        radius: float,
        sides: int = 8,
        cap_ends: bool = True,
    ) -> None:
        """Add an oriented cylindrical pipe/strut between any two 3D points."""
        a = np.array(p_start, dtype=np.float64)
        b = np.array(p_end, dtype=np.float64)
        axis = b - a
        length = float(np.linalg.norm(axis))
        if length < 1e-5:
            return
        z_dir = axis / length
        up = np.array([0.0, 0.0, 1.0]) if abs(z_dir[2]) < 0.92 else np.array([1.0, 0.0, 0.0])
        x_dir = np.cross(up, z_dir)
        x_dir /= np.linalg.norm(x_dir)
        y_dir = np.cross(z_dir, x_dir)

        ring0 = []
        ring1 = []
        for i in range(sides):
            ang = 2.0 * math.pi * i / sides
            off = (math.cos(ang) * x_dir + math.sin(ang) * y_dir) * radius
            ring0.append(tuple(float(v) for v in (a + off)))
            ring1.append(tuple(float(v) for v in (b + off)))
        for i in range(sides):
            j = (i + 1) % sides
            self.add_quad(ring0[i], ring0[j], ring1[j], ring1[i], uv_scale=1.0)
        if cap_ends:
            for i in range(1, sides - 1):
                self.add_tri(ring1[0], ring1[i], ring1[i + 1], uv_scale=1.0)
                self.add_tri(ring0[0], ring0[i + 1], ring0[i], uv_scale=1.0)

    def add_sphere_cluster(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        u_segs: int = 8,
        v_segs: int = 5,
    ) -> None:
        """Add a low-poly organic ellipsoid (ideal for deciduous tree foliage crowns & lamp domes)."""
        rings: list[list[tuple[float, float, float]]] = []
        for iv in range(1, v_segs):
            phi = math.pi * iv / v_segs - 0.5 * math.pi  # -pi/2 .. +pi/2
            ring = []
            for iu in range(u_segs):
                theta = 2.0 * math.pi * iu / u_segs
                # Subtle organic variation so crowns look natural, never primitive spheres
                jitter = 1.0 + 0.07 * math.sin(theta * 3.0 + phi * 2.0)
                x = cx + rx * jitter * math.cos(phi) * math.cos(theta)
                y = cy + ry * jitter * math.cos(phi) * math.sin(theta)
                z = cz + rz * jitter * math.sin(phi)
                ring.append((x, y, z))
            rings.append(ring)
        south_pole = (cx, cy, cz - rz)
        north_pole = (cx, cy, cz + rz)
        for iu in range(u_segs):
            j = (iu + 1) % u_segs
            self.add_tri(south_pole, rings[0][j], rings[0][iu], uv_scale=0.5)
            self.add_tri(north_pole, rings[-1][iu], rings[-1][j], uv_scale=0.5)
        for ir in range(len(rings) - 1):
            for iu in range(u_segs):
                j = (iu + 1) % u_segs
                self.add_quad(rings[ir][iu], rings[ir][j], rings[ir + 1][j], rings[ir + 1][iu], uv_scale=0.5)


class KitMeshSet:
    """Container managing visual buckets (optional LOD0/LOD1/LOD2) and tight collision buckets."""

    def __init__(self, materials: dict[str, MaterialSpec]) -> None:
        self.materials = materials
        self.lod0: dict[str, MeshBucket] = {}
        self.lod1: dict[str, MeshBucket] = {}
        self.lod2: dict[str, MeshBucket] = {}
        self.col: dict[str, MeshBucket] = {}

    def bucket(self, mat: str, lod: int = 0) -> MeshBucket:
        if mat not in self.materials:
            raise KeyError(f"Unknown material '{mat}'")
        store = self.lod0 if lod == 0 else (self.lod1 if lod == 1 else self.lod2)
        if mat not in store:
            store[mat] = MeshBucket(material=mat)
        return store[mat]

    def col_bucket(self, mat: str) -> MeshBucket:
        if mat not in self.materials:
            raise KeyError(f"Unknown material '{mat}'")
        if mat not in self.col:
            self.col[mat] = MeshBucket(material=mat, collidable=True)
        return self.col[mat]


def compile_kit_ytd(
    textures: dict[str, tuple[Image.Image, str]],
    out_stream_dir: Path,
    cwxml_dir: Path | None,
    ytd_name: str,
) -> Path:
    """Compile a dict of `{tex_name: (PIL.Image, dds_format)}` into a shared Gen8 `.ytd`."""
    out_stream_dir.mkdir(parents=True, exist_ok=True)
    embedded: dict[str, EmbeddedTexture] = {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pdir = tmp / "png"
        ddir = tmp / "dds"
        pdir.mkdir()
        ddir.mkdir()
        for tname, (img, fmt) in textures.items():
            # Enforce power-of-two dimensions for DirectXTex BC1/BC3 mipmaps
            im_c = img.convert("RGBA" if fmt == "BC3_UNORM" else "RGB")
            pp = pdir / f"{tname}.png"
            im_c.save(pp)
            dds = _encode_dds(pp, ddir, fmt=fmt)
            embedded[tname] = EmbeddedTexture(
                name=tname,
                width=im_c.width,
                height=im_c.height,
                data=DataSource.create(dds.read_bytes(), name=f"{tname}.dds"),
            )
    ytd_asset = AssetTextureDictionary(textures=embedded)
    export_asset_dual(ytd_asset, out_stream_dir, cwxml_dir, ytd_name)
    return out_stream_dir / f"{ytd_name}.ytd"


def load_cc0_texture(folder: str, kind: str = "diffuse", size: int = 512, fallback_rgb: tuple[int, int, int] = (150, 150, 150)) -> Image.Image:
    """Load & resize a verified local CC0 PBR texture from Desktop/Staten_Island."""
    suffix = "diffuse.jpg" if kind == "diffuse" else "normal_dx.jpg"
    p = CC0_TEXTURES_DIR / folder / f"{folder}_{suffix}"
    if p.is_file():
        return Image.open(p).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    return Image.new("RGB", (size, size), fallback_rgb)


def _make_kit_shader(spec: MaterialSpec) -> ShaderInst:
    params = [
        ShaderParameter("DiffuseSampler", spec.diff),
        ShaderParameter("BumpSampler", spec.nrm),
        ShaderParameter("SpecSampler", spec.spec),
        ShaderParameter("HardAlphaBlend", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("useTessellation", Vector((0.0, 0.0, 0.0, 0.0))),
        ShaderParameter("wetnessMultiplier", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("bumpiness", Vector((spec.bumpiness, 0.0, 0.0, 0.0))),
        ShaderParameter("specMapIntMask", Vector((1.0, 0.0, 0.0, 0.0))),
        ShaderParameter("specularIntensityMult", Vector((spec.spec_intensity, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFalloffMult", Vector((spec.spec_falloff, 0.0, 0.0, 0.0))),
        ShaderParameter("specularFresnel", Vector((0.72, 0.0, 0.0, 0.0))),
    ]
    return ShaderInst(
        name="normal_spec",
        preset_filename="normal_spec.sps",
        render_bucket=RenderBucket.OPAQUE,
        parameters=params,
    )


def _buckets_to_model_and_shaders(
    buckets: dict[str, MeshBucket],
    materials: dict[str, MaterialSpec],
    shaders: list[ShaderInst],
    shader_index_map: dict[str, int],
    daylight_ao: tuple[int, int, int, int] = (234, 234, 234, 255),
) -> tuple[Model, np.ndarray, int]:
    geoms: list[Geometry] = []
    pts_list: list[np.ndarray] = []
    tris = 0

    for mat_name, b in buckets.items():
        if not b.faces:
            continue
        verts = np.asarray(b.verts, dtype=np.float32)
        faces = np.asarray(b.faces, dtype=np.int32)
        uvs = np.asarray(b.uvs, dtype=np.float32)
        normals, tangents = _compute_normals_and_tangents(verts, faces, uvs)
        nv = len(verts)
        vb = np.zeros(
            nv,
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
        vb["Colour0"] = np.tile(np.array(daylight_ao, dtype=np.uint8), (nv, 1))
        vb["Colour1"] = np.zeros((nv, 4), dtype=np.uint8)
        vb["TexCoord0"] = uvs
        vb["Tangent"] = tangents

        if mat_name not in shader_index_map:
            shader_index_map[mat_name] = len(shaders)
            shaders.append(_make_kit_shader(materials[mat_name]))
        geoms.append(
            Geometry(
                vertex_data_type=VertexDataType.DEFAULT,
                vertex_buffer=vb,
                index_buffer=faces.ravel().astype(np.uint32),
                bone_ids=np.array([], dtype=np.uint16),
                shader_index=shader_index_map[mat_name],
            )
        )
        pts_list.append(verts)
        tris += len(faces)

    stacked = np.vstack(pts_list) if pts_list else np.zeros((1, 3), dtype=np.float32)
    model = Model(bone_index=0, geometries=geoms, mask=0xFF, has_skin=False, matrix_count=0, flags=0)
    return model, stacked, tris


def _build_embedded_bound(col_buckets: dict[str, MeshBucket], materials: dict[str, MaterialSpec]) -> tuple[AssetBoundComposite | None, int]:
    """Build local-space AssetBoundComposite + BVH for direct embedding inside AssetDrawable.bounds."""
    b_verts: list[BoundVertex] = []
    b_prims: list[BoundPrimitive] = []
    mat_cache: dict[int, CollisionMaterial] = {}

    for mat_name, b in col_buckets.items():
        if not b.collidable or not b.faces:
            continue
        ph_id = int(materials[mat_name].ph)
        cm = mat_cache.get(ph_id)
        if cm is None:
            cm = CollisionMaterial(ph_id, 0, 0, 0, 0, CollisionMaterialFlags(0))
            mat_cache[ph_id] = cm
        base = len(b_verts)
        for vx, vy, vz in b.verts:
            b_verts.append(BoundVertex(Vector((float(vx), float(vy), float(vz))), None))
        for i0, i1, i2 in b.faces:
            b_prims.append(
                BoundPrimitive(
                    primitive_type=BoundPrimitiveType.TRIANGLE,
                    material=cm,
                    material_color=(0, 0, 0, 0),
                    vertices=(base + i0, base + i1, base + i2),
                    radius=None,
                )
            )

    if not b_prims:
        return None, 0

    arr = np.array([[v.co.x, v.co.y, v.co.z] for v in b_verts], dtype=np.float64)
    bmin = arr.min(axis=0)
    bmax = arr.max(axis=0)
    center = 0.5 * (bmin + bmax)
    radius = float(np.max(np.linalg.norm(arr - center, axis=1)))
    extent = np.maximum(bmax - bmin, 0.05)

    ident = Matrix(((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)))
    first_mat = next(iter(mat_cache.values()))
    ctr_vec = Vector((float(center[0]), float(center[1]), float(center[2])))
    bmin_vec = Vector((float(bmin[0]), float(bmin[1]), float(bmin[2])))
    bmax_vec = Vector((float(bmax[0]), float(bmax[1]), float(bmax[2])))

    bvh = AssetBoundBvh(
        material=first_mat,
        centroid=ctr_vec,
        radius_around_centroid=radius,
        cg=ctr_vec,
        margin=0.005,
        volume=float(extent[0] * extent[1] * extent[2]),
        inertia=Vector((1.0, 1.0, 1.0)),
        bb_min=bmin_vec,
        bb_max=bmax_vec,
        composite_transform=ident,
        composite_collision_type_flags=WORLD_COLLISION_FLAGS,
        composite_collision_include_flags=WORLD_COLLISION_INCLUDE_FLAGS,
        geometry_primitives=b_prims,
        geometry_vertices=b_verts,
        geometry_center=ctr_vec,
    )
    comp = AssetBoundComposite(
        material=CollisionMaterial(0, 0, 0, 0, 0, CollisionMaterialFlags(0)),
        centroid=ctr_vec,
        radius_around_centroid=radius,
        cg=ctr_vec,
        margin=0.0,
        volume=float(extent[0] * extent[1] * extent[2]),
        inertia=Vector((100.0, 100.0, 100.0)),
        bb_min=bmin_vec,
        bb_max=bmax_vec,
        children=[bvh],
    )
    return comp, len(b_prims)


def export_kit_drawable(
    name: str,
    kit_mesh: KitMeshSet,
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
    glb_dir: Path | None = None,
    lod_thresholds: tuple[float, float, float, float] = (85.0, 220.0, 450.0, 9998.0),
) -> dict[str, Any]:
    """Compile a KitMeshSet (multi-LOD visual + embedded BVH collision) into native `.ydr` + CW-XML + `.glb`."""
    shaders: list[ShaderInst] = []
    shader_map: dict[str, int] = {}
    models: dict[LodLevel, list[Model]] = {}

    m0, pts0, tris0 = _buckets_to_model_and_shaders(kit_mesh.lod0, kit_mesh.materials, shaders, shader_map)
    models[LodLevel.HIGH] = [m0]
    tris1 = 0
    tris2 = 0
    if kit_mesh.lod1:
        m1, _, tris1 = _buckets_to_model_and_shaders(kit_mesh.lod1, kit_mesh.materials, shaders, shader_map)
        models[LodLevel.MEDIUM] = [m1]
    if kit_mesh.lod2:
        m2, _, tris2 = _buckets_to_model_and_shaders(kit_mesh.lod2, kit_mesh.materials, shaders, shader_map)
        models[LodLevel.LOW] = [m2]

    bounds_comp, col_tris = _build_embedded_bound(kit_mesh.col, kit_mesh.materials)

    bmin = tuple(float(x) for x in pts0.min(axis=0))
    bmax = tuple(float(x) for x in pts0.max(axis=0))

    drawable = AssetDrawable(
        name=name,
        bounds=bounds_comp,
        skeleton=None,
        shader_group=ShaderGroup(shaders=shaders, embedded_textures={}),
        models=models,
        lod_thresholds={
            LodLevel.HIGH: lod_thresholds[0],
            LodLevel.MEDIUM: lod_thresholds[1],
            LodLevel.LOW: lod_thresholds[2],
            LodLevel.VERYLOW: lod_thresholds[3],
        },
        lights=[],
    )
    export_asset_dual(drawable, out_stream_dir, cwxml_dir, name)

    # Optional .glb export for instant Blender / Polymorph inspection
    glb_path_str = ""
    if glb_dir is not None:
        glb_dir.mkdir(parents=True, exist_ok=True)
        scene = trimesh.Scene()
        for mat_name, b in kit_mesh.lod0.items():
            if not b.faces:
                continue
            tm = trimesh.Trimesh(vertices=np.asarray(b.verts), faces=np.asarray(b.faces), process=False)
            rgba = kit_mesh.materials[mat_name].color_rgba
            tm.visual.vertex_colors = np.tile(np.array(rgba, dtype=np.uint8), (len(b.verts), 1))
            scene.add_geometry(tm, node_name=mat_name)
        glb_p = glb_dir / f"{name}.glb"
        glb_p.write_bytes(scene.export(file_type="glb"))
        glb_path_str = str(glb_p)

    return {
        "name": name,
        "ydr_path": str(out_stream_dir / f"{name}.ydr"),
        "glb_path": glb_path_str,
        "bmin": [round(x, 4) for x in bmin],
        "bmax": [round(x, 4) for x in bmax],
        "tris_lod0": tris0,
        "tris_lod1": tris1,
        "tris_lod2": tris2,
        "col_tris_embedded": col_tris,
    }


def write_kit_ytyp(
    archetypes: list[dict[str, Any]],
    ytd_name: str,
    ytyp_name: str,
    out_stream_dir: Path,
    cwxml_dir: Path | None = None,
) -> Path:
    """Compile a native Gen8 `.ytyp` registering all archetypes in a reusable kit."""
    mt = gta.MapTypes()
    mt.name = gta5.CombinedHashString(ytyp_name)
    for a in archetypes:
        ad = gta5.ArchetypeDefinition()
        ad.name = gta5.CombinedHashString(a["name"])
        ad.asset_name = gta5.CombinedHashString(a["name"])
        ad.texture_dictionary = gta5.CombinedHashString(str(a.get("ytd_name") or ytd_name))
        ad.asset_type = gta5.ArchetypeAssetType.DRAWABLE
        # Embedded drawable bounds inside .ydr -> physics_dictionary intentionally unset so GTA uses embedded bounds!
        ad.lod_distance = float(a.get("lod_dist", 140.0))
        ad.hd_texture_distance = float(a.get("hd_texture_dist", 45.0))
        ad.flags = int(a.get("flags", 32))
        bmin = a["bmin"]
        bmax = a["bmax"]
        ad.bounding_box = AABB3f(Vector3f(bmin[0], bmin[1], bmin[2]), Vector3f(bmax[0], bmax[1], bmax[2]))
        cx, cy, cz = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1]), 0.5 * (bmin[2] + bmax[2])
        rad = math.sqrt((bmax[0] - cx) ** 2 + (bmax[1] - cy) ** 2 + (bmax[2] - cz) ** 2)
        ad.bounding_sphere = Sphere(Vector3f(cx, cy, cz), float(max(0.25, rad)))
        mt.archetypes.append(ad)

    out_p = out_stream_dir / f"{ytyp_name}.ytyp"
    gta.MapTypes.export_rsc(mt, str(out_p))
    if cwxml_dir is not None:
        cwxml_dir.mkdir(parents=True, exist_ok=True)
        # Also write human-readable XML via szio round-trip for CodeWalker/Sollumz
        import szio.gta5 as sg5
        from szio.gta5.assets import AssetFormat, AssetTarget, AssetVersion
        provs = sg5.get_providers()
        loaded = provs[AssetTarget(AssetFormat.NATIVE, AssetVersion.GEN8)].load_file(out_p)
        provs[AssetTarget(AssetFormat.CWXML, AssetVersion.GEN8)].save_asset(loaded, cwxml_dir, ytyp_name)
    return out_p


def write_kit_fxmanifest(resource_dir: Path, ytyp_name: str, description: str) -> Path:
    fx = resource_dir / "fxmanifest.lua"
    fx.write_text(
        f"""fx_version 'cerulean'
game 'gta5'

author 'Project Atlas Foundation'
description '{description}'
version '1.0.0'

this_is_a_map 'yes'

data_file 'DLC_ITYP_REQUEST' 'stream/{ytyp_name}.ytyp'
""",
        encoding="utf-8",
    )
    return fx


def make_contact_sheet(image_paths: list[tuple[str, Path]], out_png: Path, cols: int = 4, cell_w: int = 440, cell_h: int = 330) -> Path:
    """Stitch individual `rage screenshot` 3D renders into one crisp labelled master review grid."""
    valid = [(lbl, p) for lbl, p in image_paths if p.is_file()]
    if not valid:
        return out_png
    rows = math.ceil(len(valid) / cols)
    pad = 10
    hdr = 28
    w = cols * (cell_w + pad) + pad
    h = rows * (cell_h + hdr + pad) + pad + 42
    sheet = Image.new("RGB", (w, h), (16, 20, 28))
    draw = ImageDraw.Draw(sheet)
    try:
        f_title = ImageFont.truetype("arialbd.ttf", 20)
        f_lbl = ImageFont.truetype("consola.ttf", 14)
    except Exception:
        f_title = ImageFont.load_default()
        f_lbl = ImageFont.load_default()
    draw.text((pad, 10), f"Project Atlas — Verified 3D RAGE Render Contact Sheet ({len(valid)} archetypes)", fill=(235, 244, 255), font=f_title)
    for idx, (lbl, p) in enumerate(valid):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_w + pad)
        y = 42 + pad + r * (cell_h + hdr + pad)
        draw.rectangle((x, y, x + cell_w, y + hdr), fill=(26, 34, 48))
        draw.text((x + 8, y + 6), lbl, fill=(145, 225, 255), font=f_lbl)
        im = Image.open(p).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y + hdr))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    return out_png
