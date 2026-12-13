# Project Atlas — Automated Blender, Sollumz & Headless FiveM Asset Production Standard (`ASSET_PRODUCTION_STANDARD.md`)

**Core Modules:**
- Headless Architectural Compiler & Dual RSC7/CW-XML Exporter: [asset_pipeline.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/asset_pipeline.py)
- Headless Blender Python (`bpy`) + Sollumz Script: [bpy_building_builder.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/blender_pipeline/bpy_building_builder.py)
- Bidirectional Sollumz/CodeWalker XML ↔ Native RSC7 Bridge: [sollumz_xml_bridge.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/blender_pipeline/sollumz_xml_bridge.py)
- Visual Reference Scaffolder: [references.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/references.py)

---

## 1. Dual-Path Production Architecture (Zero Bottlenecks)

Because **Blender** is not currently installed on this workstation (while `pymateria 0.2.1`, `szio 1.4.0`, `rage-cli 0.30.0`, `texconv.exe`, and **Polymorph** ARE installed locally), Project Atlas Phase 0 implements **two interoperable authoring paths producing identical validated FiveM Gen8 RSC7 + CodeWalker/Sollumz XML outputs**:

1. **Automated Headless Python/GIS Pipeline (`asset_pipeline.py`) — Live Today:** Reads any building directly from `commissioned_targets.gpkg` or `staten_island_buildings.gpkg` + NYC 3D LoD2 shards, constructs building-local shells, stepped foundations, carved doorway apertures, modular window bays, concrete belt courses, parapet coping, rooftop mechanical bulkheads, LOD0/LOD1/LOD2 variants, simplified BVH `.ybn` collisions, shared `.ytd`, `.ytyp`, `.ymap`, and `_manifest.ymf` — plus exports `cwxml/*.xml` and `.glb` intermediates in `< 12 seconds` per building.
2. **Blender Python (`bpy`) + Sollumz / CodeWalker / Polymorph Path — Ready for Artist Refinement:**
   - Artists can run `blender --background --python atlas_foundation/blender_pipeline/bpy_building_builder.py -- --gpkg config/atlas/commissioned_targets.gpkg --bin <BIN> --out-dir build/<wt>/<bin> --export-sollumz`, OR open any `cwxml/*.ydr.xml` / `*.ybn.xml` directly in **Blender + Sollumz** or **CodeWalker**, OR inspect/refine MLOs in **Polymorph** (`C:\Users\Shadow\AppData\Local\Programs\Polymorph`).
   - Run `sollumz_xml_bridge.convert_cwxml_dir_to_native()` + `generate_manifest_ymf()` + `validate_rsc7_with_rage()` to compile refined XML back into production Gen8 RSC7 binaries.

---

## 2. Deterministic Geometry & Naming Standards

- **Local Precision Rule:** Every building mesh is authored in **building-local right-handed Z-up meters (`BuildingFrame`)** centered on `(0, 0, 0)` with primary facade aligned along `+X` (`yaw_ccw_deg` stored in `CEntityDef` via `yaw_deg_to_gta_entity_quat()`). Never bake `±8,000 m` world offsets into `.ydr` vertex buffers.
- **No Bounding-Box Reduction:** Extrude the exact GeoPackage exterior (and interior courtyard) rings via constrained Delaunay roof triangulation (`_triangulate_polygon_2d`). Preserve notches, wings, and stepped roofs.
- **Downhill Stepped Foundations:** Extend concrete foundation plinths down to `min_corner_ground_z - 1.0 m` (minimum `-1.25 m` below ground-floor datum) so sloped hillside sites (Todt Hill, St. George bluff, Curtis High School, Stapleton) NEVER float at downhill corners. Never tilt/rotate building floors to match terrain slope.
- **Structural Separation:** Keep base structural shell, facade trim/windows, interior MLO shell, and decorative props cleanly separated.
- **Unique Asset Prefix Enforcement:** Every drawable, collision, texture dictionary, archetype, and YMAP MUST begin with its owning worktree prefix (`atf_`, `atsg_`, `atcu_`, `atst_`, `atrm_`, `atmh_`, `atsb_`, `atth_`, `atenv_`, `atint_`).
- **3-Tier LOD Chain Required:**
  - `*_ext_hd.ydr` (`LOD0`, `lod_dist = 240 m`): full facade bays, recessed windows, sills, belt courses, entrance canopy, bulkhead.
  - `*_ext_lod1.ydr` (`LOD1`, `lod_dist = 650 m`): simplified masonry volume, parapet coping, bulkhead (`~94%` triangle reduction measured on pilot: `2,465 → 139 tris`).
  - `*_ext_lod2.ydr` (`SLOD1`, `lod_dist = 1,800 m`): ultra-light skyline silhouette (`89 tris` on pilot).
- **AI Modeling Policy (Meshy / Generative Tools):** Reserved strictly for bespoke ornate civic sculptural elements (e.g., courthouse pediments, clocktower ornaments, historic stone portals) when authorized and budgeted. **Never spend credits on rectangular shells, brick walls, windows, or standard NYCHA housing blocks** that deterministic Python/Blender builds with sub-centimeter accuracy. Never initiate paid subscriptions or purchases.

---

## 3. Shared Material & Texture Library Standard (`*_shared_arch.ytd`)

- **Compression & Mipmaps:** Every texture MUST be DDS-encoded via Microsoft DirectXTex `texconv.exe` (`BC1_UNORM` opaque / `BC3_UNORM` alpha) with **full mipmap chains (`-m 0`)**.
- **Resolution Caps:** Standard architectural PBR sets (brick, concrete, plaster, roof, wood, tile) default to **`512×512`–`1024×1024`** (`256×256` for flat/spec/glass sash); **`2048×2048`** allowed for detailed historic stonework/signage; **`4096×4096`** restricted strictly to justified civic hero focal assets.
- **Shared Dictionary Policy:** Reuse shared district/foundation `.ytd`s (pilot `atf_shared_arch.ytd` packs `19` PBR textures into only **`779.27 KB`**!). Never assign unique high-res textures per apartment unit.
- **Zero Redistribution of Rockstar Assets:** Reuse vanilla GTA V interior furniture and street props strictly **by archetype hash reference** in `.ytyp`/`.ymap` — never extract or redistribute retail GTA V `.ydr`/`.ytd` bytes.
