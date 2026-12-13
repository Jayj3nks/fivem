# Project Atlas — Geographic Data Sources & Shared Cache Manifest (`GEOGRAPHIC_DATA_SOURCES.md`)

**Shared Read-Only Cache Root (Outside Git):** `C:\Users\Shadow\atlas-gis-cache`  
**Indexed Read-Only Legacy Archive:** `C:\Users\Shadow\Desktop\Staten_Island\datasets\raw`  
**Machine-Readable Manifest (SHA-256 Verified):** [source_manifest.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/source_manifest.json)  
**Commissioned Targets Cache:** `C:\Users\Shadow\atlas-gis-cache\raw\commissioned_targets\commissioned_68_targets_resolved.json`

---

## 1. Evaluation of All Required Primary Sources

| Source URL | Evaluation & Technical Findings | CRS & Dataset Date | License & Permitted Use | Local Cache Strategy |
| :--- | :--- | :--- | :--- | :--- |
| `https://maps.nyc.gov/download/3dmodel/` | **NYC OTI 3-D Building Model (CityGML LoD2).** Delivery Areas `DA16` + `DA17` cover 100% of Staten Island (`140,380` buildings with surveyed multi-height `roof_surfaces` and `wall_surfaces`). | Native `EPSG:2263` ftUS / NAVD88 → converted to `EPSG:32118` m; **2014 NYC OTI aerial survey** | NYC Open Data / Public Domain (attribution to NYC OTI) | Already sharded into `174` per-tile JSONs (`Desktop\Staten_Island\datasets\raw\nyc_3d_surveyed\tiles\`), indexed read-only without duplication. |
| `https://data.cityofnewyork.us/d/jh45-qr5r` | **Building Footprints (Map View)** — interactive map twin of tabular Socrata API `5zhs-2jue` (authoritative NYC OTI footprint polygons, BIN, BBL, `height_roof`, `ground_elevation`, `construction_year`). | `EPSG:4326` (from `EPSG:2263`); heights in `ftUS` NAVD88; updated **2026-12-06** | NYC Open Data Public Domain (no license required; cite NYC OTI) | 190-tile archive indexed + **61/61 residential & 9 civic/school footprints fetched fresh live** into `atlas-gis-cache\raw\commissioned_targets\`. |
| `https://maps.nyc.gov/tiles/` | **CRITICAL LIVE FINDING:** Legacy `maps.nyc.gov/xyz/1.0.0/photo/` endpoints retired and return `"Map Tile Service has moved. Visit api-portal.nyc.gov/api-details#api=geoserver"`. **Verified Replacement:** **NYS ITS Geospatial Services `orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export`** (free, no API key, 6-inch 2024 NYC/Staten Island orthophotos served directly in `EPSG:32118`!). | `EPSG:32118` / `EPSG:4326` / `EPSG:3857`; **2024 6-inch orthoimagery** | **Public Domain** (NYS ITS Orthoimagery Program; NYC tiles CC BY 4.0) | Cached on demand per building in `atlas-gis-cache\imagery\nys_ortho_2024\`. Verified on Stapleton pilot `BIN 5108861`. |
| `https://www.nyc.gov/site/nycha/about/developments/staten-island.page` | **NYCHA Staten Island Developments Directory** + NYC Open Data `evjd-dqpz` (*NYCHA Development Data Book*, updated **2025-08-18**) + official NYCHA site map PDFs (`stapleton.pdf`, `berry.pdf`, `south-beach.pdf`, `todt-hill.pdf`, `mariners-harbor.pdf`, `richmond-terrace.pdf`, `cassidy-lafayette.pdf`, `new-lane-area.pdf`). | Tabular / PDF site maps + `EPSG:4326` | NYC Open Data / NYC.gov Public Access | Filtered `borough='STATEN ISLAND'` subset cached in `atlas-gis-cache\raw\nycha\` + all 8 PDFs in `atlas-gis-cache\Atlas-Worktrees\`. |
| `https://zola.planning.nyc.gov/` | **NYC DCP ZoLa (Zoning & Land Use)** — powered by **PLUTO (`64uk-42ks`, updated 2026-11-23)** and **NYC Zoning Tax Lot Database (`fdkv-4t4z`, updated 2026-11-05)** providing zoning districts, FAR, building class, floor counts, construction years, lot dimensions. | `EPSG:2263` + `EPSG:4326` (BBL join) | NYC DCP Bytes of the Big Apple / NYC Open Data (as-is, informational/modeling use permitted) | 190 tiles of PLUTO indexed + live Staten Island zoning & commissioned BBL PLUTO records cached. |
| `https://opendata.cityofnewyork.us/` | Core Socrata portal hosting CSCL Centerlines (`inkn-q76z`, 2026-12-13), Roadbeds (`i36f-5ih7`), Sidewalks (`52n9-sdep`), Curbs (`5xvt-8cbk`), Parking (`7cgt-uhhz`), Parks (`enfh-gkve`), Forestry Trees (`hn5i-inap`, 2026-12-10), Tree Census (`uvpi-gqnh`), BES Elevations (`bsin-59hv`), Hydrants, Bus Shelters, DCWP Businesses. | `EPSG:4326` (from `EPSG:2263`) | NYC Open Data Terms of Use / Public Domain | Spatially filtered by Staten Island bbox `[-74.2591, 40.4959, -74.0472, 40.6518]` across all 190 tiles. |
| `https://docs.fivem.net/` | Official FiveM resource manifest (`fxmanifest.lua`), `DLC_ITYP_REQUEST`, `this_is_a_map 'yes'`, `profiler`, `resmon`, and streaming pool architecture. | N/A | Technical documentation | Referenced in `ASSET_PRODUCTION_STANDARD.md` & `PERFORMANCE_BUDGET.md`. |
| `https://docs.sollumz.org/` & `https://github.com/Skylumz/Sollumz` | Official Blender GTA V/FiveM addon + **`szio 1.4.0` (MIT)** & **`pymateria 0.2.1`** supporting both native Gen8 RSC7 binaries and CW-XML round-tripping. | Blender Z-up meters | Open Source (GPL/MIT for `szio`) | Integrated directly in `atlas_foundation/asset_pipeline.py` & `blender_pipeline/`. |
| `https://github.com/dexyfex/CodeWalker` | Standard GTA V/FiveM RPF, YMAP, YTYP, YDR, YBN, and MLO XML inspector/compiler. | GTA V Z-up meters | Open Source | Supported via automatic dual CW-XML export (`cwxml/*.xml`) in every resource build. |

---

## 2. Additional Layer Coverage Matrix

| Required Data Domain | Authoritative Source & ID | Spatial Filtering & Cache Location |
| :--- | :--- | :--- |
| **LiDAR & Bare-Earth DEM** | NYS ITS `NYC_TopoBathymetric_2017_1_meter` ImageServer (1 m F32, NAVD88 m) | `Desktop\Staten_Island\datasets\raw\tile_*\dem_nyc2017_f32.tif` + `generated\tiles\*\terrain\elevation_m.npy` |
| **Roof & Ground Elevations** | NYC OTI `5zhs-2jue` + NYC 3D LoD2 `DA16/DA17` + NYC BES `bsin-59hv` + Spot Elevations `9uxf-ng6q` | Joined per BIN inside `staten_island_buildings.gpkg` |
| **Construction Dates & Floor Counts** | NYC DCP PLUTO `64uk-42ks` + NYC OTI `5zhs-2jue` (`construction_year`, `numfloors`) | Joined by 10-digit BBL inside `staten_island_buildings.gpkg` |
| **Property / Tax Lot Boundaries** | NYC DCP MapPLUTO / PLUTO `64uk-42ks` + Zoning `fdkv-4t4z` | `atlas-gis-cache\raw\zoning\` + 190-tile PLUTO |
| **Streets, Sidewalks, Curbs, Parking** | NYC OTI CSCL `inkn-q76z` + Planimetrics `i36f-5ih7`, `52n9-sdep`, `5xvt-8cbk`, `7cgt-uhhz` | 190-tile read-only archive |
| **Parks, Trees & Street Furniture** | NYC Parks `enfh-gkve`, Forestry `hn5i-inap`, Tree Census `uvpi-gqnh`, Bus Shelters, Hydrants, Parking Meters, OSM Overpass | 190-tile archive + `datasets\raw\living_world\` |
| **Aerial & Architectural Reference Photos** | NYS ITS 2024 6-inch Orthoimagery + `Atlas-Worktrees.zip` (`47` photos + `8` NYCHA PDFs + LPC Landmark Report PDF + `Photo sources.csv`) + Wikimedia Commons | `C:\Users\Shadow\atlas-gis-cache\Atlas-Worktrees\` (read-only) & `references/<worktree>/BIN_<bin>_<slug>/` |

---

## 3. Shared Cache Governance Rules
1. **Never commit raw GIS downloads, orthoimagery caches, or extracted `Atlas-Worktrees.zip` photos into Git.** Only compact manifests (`config/atlas/source_manifest.json`), `commissioned_targets.gpkg` (`324 KB`), and per-building `reference_manifest.json` metadata belong in Git.
2. **All 10 worktrees consume `C:\Users\Shadow\atlas-gis-cache` strictly read-only** (do not mutate cached files; append new spatially filtered fetches only via `atlas_foundation.gis.acquire_sources` or `atlas_foundation.references`).
3. **Google Maps / Google Earth Policy:** Permitted ONLY for interactive human visual inspection & review notes (URLs logged in `reference_manifest.json`). Never rip Google 3D models, scrape tiles, or feed restricted imagery into modeling tools.
