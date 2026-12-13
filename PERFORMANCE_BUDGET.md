# Project Atlas — Performance & Optimization Standards (`PERFORMANCE_BUDGET.md`)

**Hardware Reference:** Shadow PC Pro — AMD EPYC 7543P (`8` logical CPUs), `28 GB` RAM, NVIDIA RTX A4500 (`19.2 GB` VRAM), NVMe `C:` (`>= 8.0 GB` free disk guardrail), Windows 11  
**Target Live Client Build:** FiveM / GTA V `b3258` (`+set sv_enforceGameBuild 3258`, OneSync Infinity)

---

## 1. Empirical Pre-Phase-0 Baseline Telemetry (Measured — Zero Fabrication)

| Metric | Measured V3.1 Full 190-Tile Playtest #4 (28 min) | Measured V3.2 Full 190-Tile Offline Build | Phase 0 Pilot (`BIN 5108861`) Measured |
|---|---:|---:|---:|
| **Live Client FPS** | **`120 – 261 FPS`** (`0` crashes, `0` freezes) | *Pending owner live V3.2 drive* | *Pending isolated port `30132` walkthrough* |
| **Live 1%-Low FPS / Frame Time** | *Not logged in Playtest #4; capture via `cl_drawPerf 1` + `profiler`* | *Pending* | *Pending* |
| **Active VRAM / RAM (Playtest #1 snapshot)** | `1.6 / 19.2 GB` VRAM; `15.2 GB` RAM free | — | — |
| **Total 190-Tile Stream Payload** | `3,833.67 MB` | **`2,499.1 MB`** (`-1.34 GB` via 4 m adaptive terrain) | **`0.830 MB`** (`830.04 KB` incl. shared `.ytd`) |
| **Max Single Streamed File** | `10.842 MB` | **`9.421 MB`** (`< 16.0 MB` RAGE ceiling) | **`0.779 MB`** (`779.27 KB`) |
| **`MapDataStore` Pool Usage** | `11,637 / 12,000` (`97.0%`) | **`11,639 / 12,000`** (`361` free slots!) | `+2` YMAPs (`_ext` + `_milo_`, disabled in base!) |
| **`pgRawStreamer` Non-YTD Pool** | `29,058 / 65,535` (`44.3%`) | `~29,100 / 65,535` (`36,400+` free) | `+10` files |
| **Ground Render / Collision Tris** | `~105M` / `~74M` | **`37.67M`** (`-64%`) / **`74.28M`** | Pilot: `2,465` HD / `139` LOD1 / `89` SLOD1 / `65` ext col / `118` int col |

---

## 2. Hard & Target Budgets for Phase 1–2 Worktrees (Provisional Until Live Multi-District Profiling)

> [!IMPORTANT]
> Polygon counts alone do NOT guarantee frame-rate stability in RAGE DX11 — **draw calls, shader switches, un-mipmapped texture VRAM pressure, `MapDataStore` YMAP counts, and active BVH collision triangles** dominate real client frame times. All budgets below are provisional targets anchored to measured V3.1/V3.2 telemetry and MUST be validated via live `resmon 1`, `cl_drawPerf 1`, `strlist`, and `profiler record 500` in `atlas-integration`!

| Subsystem / Resource Metric | Hard Engine / Safety Ceiling | Phase 1–2 Target Budget | Enforcement Mechanism |
|---|---:|---:|---|
| **Client Frame Rate (Avg / 1% Low)** | `>= 60 FPS` / `>= 45 FPS` (1080p/1440p) | `>= 90 FPS` avg, `<= 16.6 ms` p99 | Live `cl_drawPerf 1` + benchmark route (`atlas-integration`) |
| **Client Idle Script CPU (`resmon 1`)** | `<= 0.05 ms` custom map scripts | **`0.00 ms`** idle | Zero `Wait(0)` Lua loops; spatial target zones only |
| **`MapDataStore` Total Active YMAPs** | `12,000` (hard crash ceiling) | **`<= 11,850`** (`<= 20` YMAPs per district worktree!) | Consolidate buildings into **1–2 YMAPs per development**, NOT 1 per building! |
| **Single Streamed File Size (RSC7)** | `16.0 MB` (hard paging stall) | **`<= 8.0 MB`** (target `<= 2.0 MB` per hero building) | Checked by `asset_pipeline.py` (`under_16mb_limit`) |
| **Vertices per Drawable Geometry** | `65,535` (16-bit index buffer) | **`<= 55,000`** | Automatic vertex budget cap |
| **Texture Resolution & Compression** | Mipmaps MANDATORY (`texconv -m 0`) | **`512px–1024px`** `BC1_UNORM` / `BC3_UNORM` shared `.ytd`; **`2K`** hero trim; **`4K` strictly rare hero justification only** | Shared `<prefix>shared_arch.ytd` per worktree; **zero unique high-res textures per apartment!** |
| **Per-Development Texture Memory** | `<= 64 MB` VRAM spike | **`<= 16 MB`** shared `.ytd` per district | Verified via `rage resource info` & `strlist` |
| **Draw Calls / Material Buckets** | `<= 16` shaders per building `.ydr` | **`4–8`** shared materials per building | Merge geometry by material bucket (`ArchMeshBucket`) |
| **Instanced Repeated Archetypes** | Required on clustered NYCHA blocks | Reuse identical NYCHA footprint/floor variants across Mariners Harbor (`22` bldgs), South Beach (`8`), Berry (`8`), Stapleton (`6`) | Prototype-to-instance clustering table required per worktree |
| **Distance-Based LOD Transitions** | Mandatory 3-tier LODs | `HD`: `0–240 m` → `LOD1`: `240–650 m` → `SLOD1`: `650–1,800 m` (civic landmarks up to `2,400 m`) | Verified automatically by Validator Check 13 |
| **Simplified Collision Meshes (`.ybn`)** | Zero raw high-poly render meshes as collision | Exterior box/extruded walls (`<= 5%` of HD visual tris); smooth inclined stair wedges (`<= 32°`) | Verified via `rage-cli` + raycast tests |
| **MLO Room & Portal Culling** | Active portal occlusion required | Every room bounded tightly; zero cross-building light/room overlap | Verified via Validator Check 15 |
| **Client Download Delta (All 68 Commissioned)** | `<= 400 MB` added over V3.2 | Target **`<= 180 MB`** total across all 7 district packs | Measured per batch in `atlas-integration` |

---

## 3. Profiling Protocol (Zero Guesswork)

Every integration candidate batch MUST be profiled on the identical locked route (`FOUNDATION_AUDIT.md §4`) capturing:
1. Cold load time + warm drive avg FPS, 1%-low FPS, p95/p99 frame ms (`cl_drawPerf 1` + `[StatenIsland][PERF]`).
2. `resmon 1` + `profiler record 500` flamegraph for script/main-thread spikes.
3. `strlist` / `strmem` for physical/virtual VRAM & streaming pool pressure.
4. Regression isolation: disable the newest worktree fragment via `atlas_foundation.integrate` and re-run the same route to attribute any delta cleanly.
