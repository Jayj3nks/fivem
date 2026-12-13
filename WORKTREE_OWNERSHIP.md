# Project Atlas — 10-Worktree Geographic & Feature Ownership Registry (`WORKTREE_OWNERSHIP.md`)

**Registry Generator:** [worktree_registry.py](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/atlas_foundation/worktree_registry.py)  
**Machine-Readable Partition (EPSG:32118 + WGS84 GeoJSON):** [worktree_ownership.json](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/config/atlas/worktree_ownership.json)  
**Provisioning Script:** [atlas_provision_worktrees.ps1](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/geospatial_architectural_foundation_staten_island/scripts/atlas_provision_worktrees.ps1)  
**Mathematical Partition Integrity:** **`0.000 m²` overlap | `0.000 m²` uncovered island gap | `10/10` unique prefixes | `71/71` commissioned footprints strictly inside owning polygons**

---

## 1. Master 10-Worktree Ownership & Resource Isolation Table

Every building on Staten Island (`114,054` total in GeoPackage; `71` commissioned footprints across `62` residential + `6` civic/school targets) is owned by **EXACTLY ONE** worktree. Street corridors, public sidewalks, curbs, terrain seams, trees, and utilities are reserved exclusively for **`atlas-environment`**.

| # | Worktree & Branch | Wave | Unique Prefix | Independent Resource Dir | Fragment Dir | Build / Reports Dirs | Owned Geographic & Commissioned Scope |
|---|---|---|---|---|---|---|---|
| `00` | `atlas-foundation` | `0` | `atf_` | `resources/[atlas]/atlas_pilot_stapleton` *(disabled test)* | `fragments/atlas-foundation` | `build/atlas-foundation` / `reports/atlas-foundation` | Phase 0 shared CRS, GeoPackage DB, Blender/Sollumz/FiveM pipeline, MLO framework, validator, disposable pilot (`BIN 5108861`) |
| `01` | `atlas-stgeorge` | `1` | `atsg_` | `resources/[atlas]/atlas_stgeorge` | `fragments/atlas-stgeorge` | `build/atlas-stgeorge` / `reports/atlas-stgeorge` | `E ∈ [293250..297000], N ∈ [51500..55000]` (`859` bldgs): **5 St. George civic sites** (`18` & `100` & `10` Richmond Terr, `26 Central Ave`, `130 Stuyvesant Pl`). Ferry untouched. |
| `02` | `atlas-curtis` | `1` | `atcu_` | `resources/[atlas]/atlas_curtis` | `fragments/atlas-curtis` | `build/atlas-curtis` / `reports/atlas-curtis` | `E ∈ [292850..293250], N ∈ [51500..55000]` (`1,132` bldgs): **Curtis High School Campus** (`BBL 5000220001`: `BIN 5106483, 5165063, 5166146`) + Hamilton Ave slope |
| `03` | `atlas-stapleton` | `1` | `atst_` | `resources/[atlas]/atlas_stapleton` | `fragments/atlas-stapleton` | `build/atlas-stapleton` / `reports/atlas-stapleton` | `E ∈ [292600..297000], N ∈ [50000..51500]` (notched at Richmond) (`2,842` bldgs): **Stapleton Houses (`6` buildings)**; adopts pilot source for `BIN 5108861` |
| `04` | `atlas-richmond` | `2` | `atrm_` | `resources/[atlas]/atlas_richmond` | `fragments/atlas-richmond` | `build/atlas-richmond` / `reports/atlas-richmond` | `E ∈ [288600..292850], N ∈ [50700..55000]` (`12,217` bldgs): **Richmond Terrace Houses (`6`) + Cassidy-Lafayette Houses (`4` records; shared `BIN 5001762`)** |
| `05` | `atlas-mariners` | `2` | `atmh_` | `resources/[atlas]/atlas_mariners` | `fragments/atlas-mariners` | `build/atlas-mariners` / `reports/atlas-mariners` | `E ∈ [277000..288600], N ∈ [35000..55000]` (`58,299` bldgs): **Mariners Harbor Houses (`22` buildings)** + West Shore |
| `06` | `atlas-southbeach` | `2` | `atsb_` | `resources/[atlas]/atlas_southbeach` | `fragments/atlas-southbeach` | `build/atlas-southbeach` / `reports/atlas-southbeach` | East Shore L-zone `E ∈ [290800..297000], N ∈ [35000..50000]` (`18,476` bldgs): **South Beach (`8`) → Berry (`8`) → New Lane (`1`, `70 New Lane`)** |
| `07` | `atlas-todthill` | `2` | `atth_` | `resources/[atlas]/atlas_todthill` | `fragments/atlas-todthill` | `build/atlas-todthill` / `reports/atlas-todthill` | Mid-Island central L-zone (`20,229` bldgs): **Todt Hill Houses (`7` sloped hillside buildings)** + Clove Lakes / Greenbelt |
| `08` | `atlas-environment` | `1` | `atenv_` | `resources/[atlas]/atlas_environment` | `fragments/atlas-environment` | `build/atlas-environment` / `reports/atlas-environment` | Cross-island non-building corridors: roads, sidewalks, curbs, terrain seams, parks, trees, streetlights, utilities, shore-side ferry approaches |
| `09` | `atlas-integration` | `1` | `atint_` | `resources/[atlas]/atlas_integration` | `fragments/atlas-integration` | `build/atlas-integration` / `reports/atlas-integration` | Combined staging build, fragment merging, aggregate QA, benchmarks, rollback harness |

---

## 2. Explicit Cross-Worktree Seam Anchors

| Seam Anchor ID | Adjacent Worktrees | `EPSG:32118 (E, N)` | FiveM `(X, Y)` | Corridor Description |
|---|---|---|---|---|
| `seam_stgeorge_curtis_richmond_terr` | `stgeorge` ↔ `curtis` ↔ `environment` | `(293250, 53120)` | `(6250.0, 7920.0)` | Richmond Terrace / Hamilton Ave transition |
| `seam_curtis_richmond_jersey_st` | `curtis` ↔ `richmond` ↔ `environment` | `(292850, 53180)` | `(5850.0, 7980.0)` | Hamilton Ave / Westervelt Ave west of Curtis |
| `seam_stgeorge_stapleton_victory_blvd` | `stgeorge` ↔ `stapleton` ↔ `environment` | `(293450, 51500)` | `(6450.0, 6300.0)` | Victory Blvd / Bay St south of St. George |
| `seam_stapleton_southbeach_bay_st` | `stapleton` ↔ `southbeach` ↔ `environment` | `(294200, 50000)` | `(7200.0, 4800.0)` | Rosebank / Shore Acres north of 70 New Lane |
| `seam_todthill_southbeach_richmond_rd` | `todthill` ↔ `southbeach` ↔ `environment` | `(291400, 47400)` | `(4400.0, 2200.0)` | Richmond Rd / Dongan Hills north of Berry Houses |
| `seam_todthill_richmond_victory_blvd` | `todthill` ↔ `richmond` ↔ `environment` | `(290600, 50700)` | `(3600.0, 5500.0)` | Victory Blvd / Clove Rd north edge |
| `seam_mariners_central_forest_ave` | `mariners` ↔ `richmond` ↔ `todthill` | `(288600, 50700)` | `(1600.0, 5500.0)` | Willowbrook / Port Richmond West meridian |

---

## 3. Protected Shared Files (Zero Concurrent Edits Allowed)

Downstream worktrees (`01`–`08`) MUST NEVER edit:
- `server.cfg`, `server-data/server.cfg.sanitized`
- `config/atlas/coordinate_system.json`, `worktree_ownership.json`, `source_manifest.json`, `commissioned_targets_registry.json`, `commissioned_targets.gpkg`
- Another worktree's `resources/[atlas]/*`, `fragments/*`, `references/*`, or `reports/*`
- Shared read-only cache `C:\Users\Shadow\atlas-gis-cache`

### Existing Repository Worktrees Preserved Untouched
- `C:\Users\Shadow\Desktop\fivem` (`main`)
- `C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\fix_world_conversion_freeze`
- `C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\staten_island_world_conversion`
- `C:\Users\Shadow\staten-island-fivem` (`native-gta-v2`)
