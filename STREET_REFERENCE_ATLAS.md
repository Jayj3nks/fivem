# Project Atlas — Staten Island Street-by-Street Visual & Procedural Reference Atlas

**Shared Read-Only Cache Location (Outside Git):** `C:\Users\Shadow\atlas-gis-cache\street_reference_atlas\` (`1.87 GB` total across `6,447` files)  
**Reproducible Builder Tool:** [street_atlas.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/street_atlas.py)  
**Standout / Irreplaceable Assets Catalog:** [IRREPLACEABLE_STATEN_ISLAND_ASSETS.md](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/IRREPLACEABLE_STATEN_ISLAND_ASSETS.md)  
**Build Telemetry Manifest:** [street_reference_atlas_summary.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/reports/atlas_foundation/street_reference_atlas_summary.json)

---

## 1. What Was Built (100% Staten Island Street Coverage)

| Artifact | Path (under `C:\Users\Shadow\atlas-gis-cache\street_reference_atlas\`) | Count / Size | Purpose |
| :--- | :--- | :---: | :--- |
| **Per-Street Visual Snapshot Cards (`1280 × 720`)** | `street_cards/<street_slug>.jpg` | **`3,505`** cards (`771.9 MB`) | Every unique named street on Staten Island: 2024 6-inch aerial corridor + color-coded building footprints + yellow centerline + matched open ground-level street photo(s) (or honest `112 m` aerial closeup) + procedural HUD footer |
| **Island-Wide 2024 6-inch Aerial Orthos** | `ortho_2024/o_<gx>_<gy>.jpg` | **`789`** tiles @ `2048 × 2048` (`778.4 MB`) | `100.0%` coverage of every Staten Island street at `~24.6 cm/px` in `EPSG:32118` |
| **Open-Licensed Ground Street-Level Photos** | `photos/panoramax/` & `photos/wikimedia/` | **`2,135`** cached JPEGs (`280.7 MB`) | Deduplicated `CC-BY-SA-4.0`/`CC0`/`PD` ground photos (`1,004` Panoramax + `1,131` Wikimedia Commons; `6,767` total raw indexed across `227` named streets) with GPS + compass heading |
| **OGC GeoPackage Spatial Database** | `staten_island_street_atlas.gpkg` | **`13.98 MB`** (3 R-Tree layers) | `street_segments` (`16,717` CSCL rows), `named_streets` (`3,505` rows), `street_level_photos` (`2,173` snapped rows) in `EPSG:32118` |
| **AI / Procedural Reader Catalogs** | `streets_ai_catalog.jsonl`, `named_streets_ai_catalog.jsonl`, `procedural_street_grammar.json` | **`20.1 MB`** | One JSON object per street segment & per named street with road width, lanes, speed, LiDAR slope, OSM signals, tree species/density, left/right building heights/floors/eras/archetype mix, ortho tile path, local photo paths, FiveM `(X, Y, Z)` coords, and interactive Google Street View inspect URL |
| **Irreplaceable Assets GIS Catalog** | `irreplaceable_assets_catalog.json` | **`57.5 KB`** | All `141` NYC LPC landmarks, `4` NYPD precincts, `21` FDNY sites, and `24` hospital/medical facilities in FiveM `(X, Y)` |
| **Interactive Staten Island Map Viewer** | `webmap/index.html` + `serve_atlas.py` | **`3.5 MB`** | Searchable Leaflet map of all `3,505` streets & `2,135` ground photos with instant card preview, 2024 aerial toggle, 1-click FiveM `/tp` copy, and interactive Google Street View click-out |

---

## 2. Source Rights & Licensing Compliance

- **Zero Google Maps / Street View Scraping:** No Google Maps or Google Street View imagery was scraped, archived, or stored. Interactive outbound URLs (`https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=...`) are attached strictly for manual human visual cross-checking in a browser.
- **Permitted / Open-Licensed Sources Used:**
  - **NYC Open Data CSCL (`inkn-q76z`)** — Public Domain (`16,717` segments / `3,505` named streets)
  - **NYC Open Data Street Tree Census (`uvpi-gqnh`)** — Public Domain (`105,318` Staten Island trees)
  - **NYC LPC Landmarks (`buis-pvji`) & NYC Facilities (`ji82-xba5`)** — Public Domain (`141` landmarks + `1,859` facilities)
  - **NYS ITS 2024 6-inch Aerial Orthoimagery (`orthos.its.ny.gov`)** — Public Domain (`789` tiles)
  - **Panoramax (`api.panoramax.xyz`)** — `CC-BY-SA-4.0` / `CC0` (`5,614` indexed, `1,004` block-deduplicated cached locally)
  - **Wikimedia Commons (`commons.wikimedia.org`)** — `CC-BY-SA` / `CC0` / Public Domain (`1,153` indexed, `1,131` cached locally)
  - **Phase 0 Building GeoPackage (`staten_island_buildings.gpkg`)** — Public Domain (`114,054` NYC OTI + DCP PLUTO buildings)

---

## 3. How to Browse Visually or Feed Into an AI / Procedural Generator

### Interactive Visual Map (Browser)
```powershell
& "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe" "C:\Users\Shadow\atlas-gis-cache\street_reference_atlas\serve_atlas.py"
```
Opens `http://127.0.0.1:8765/webmap/index.html` — search any Staten Island street (`BAY ST`, `VICTORY BLVD`, `HYLAN BLVD`, `RICHMOND TER`, `CLOVE RD`, etc.), click to view its `1280 × 720` composite card, click any green/orange ground photo pin, toggle the 2024 aerial base layer, or copy its FiveM `/tp` coordinate.

### Procedural / AI Consumption Example (Python)
```python
import json
from pathlib import Path

root = Path(r"C:\Users\Shadow\atlas-gis-cache\street_reference_atlas")
with (root / "named_streets_ai_catalog.jsonl").open(encoding="utf-8") as f:
    streets = [json.loads(line) for line in f]

# Each record gives exact visual paths + GIS road/building/tree grammar:
# st["card_rel_path"], st["sample_photo_rel_paths"], st["median_width_m"],
# st["median_lanes"], st["dominant_arch_category"], st["arch_mix"],
# st["median_bldg_height_m"], st["median_year_built"], st["trees_per_100m"], st["fivem_xyz"]
```

### Rebuild / Refresh Specific Steps
```powershell
& "C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe" -m atlas_foundation.street_atlas --step all
```
*(All steps are resumable and skip already-cached tiles, ground photos, and cards unless `--force` is passed.)*
