# St. George Civic District (`atlas-stgeorge`) — Reference Verification & Measurement Audit

Generated UTC: `2026-12-13T17:35:28Z`
Baseline Worktree Branch: `atlas-stgeorge` (Foundation Base `d8a28250f5b88a40953dd2c7f7f1841cee819b65`)

## 1. Identity Disambiguation & Archival Dating
- **Historic vs. Contemporary Courthouse Check (VERIFIED CLEAR)**:
  - **BIN `5000064` — `18 RICHMOND TERRACE` (`SG-01`)** is the **1913–1919 Carrère & Hastings** Neoclassical limestone courthouse (`Richmond County Courthouse` / historic Supreme & Surrogate's Court) featuring a **hexastyle Corinthian pedimented portico facing ENE onto Richmond Terrace** and a standing-seam patina-green copper hipped roof with central ridge skylight monitor. Photos in `10 Supreme courthouse 18 Richmond Terrace/` and NYC DCAS `2023-07-19` unambiguously depict `18 Richmond Terrace`, NOT `26 Central Avenue`.
  - **BIN `5151735` — `26 CENTRAL AVENUE` / PLUTO `22 CENTRAL AVE` (`SG-03A`)** is the **2015 Ennead Architects** contemporary `Richmond County Supreme Courthouse` (bronze/copper-clad curved mezzanine podium, glazed East atrium, four stepped copper-clad courtroom lantern towers, Memorial Green plaza). Paired on the same tax lot (`BBL 5000060021`) is **BIN `5151736` (`SG-03B`)**, the **54 Central Avenue 6-level precast Municipal Parking Garage** separated by `9.44 m`.
  - Cross-verification against `commissioned_targets.gpkg`, NYC 3D LoD2 tiles (`tile_015_017.json`, `tile_015_016.json`), and NYS ITS 2024 6-inch orthoimagery confirms zero cross-confusion between historic `18 Richmond Terrace` and contemporary `26 Central Avenue`.
- **Family Court (`100 Richmond Terrace`, `BIN 5000090`, `SG-02`) Archival Dating & Alterations**:
  - Reference photos `01.jpg`–`03.jpg` derive from **NYC Landmarks Preservation Commission Designation Report `LP-2057`** (`100 Richmond Terrace` — originally Magistrates' & Children's Court, built **1931–1932** by **Sibley & Fetherston**), **designated January 30, 2001** (photos by Carl Forster prior to `2001`).
  - Documented physical alterations in `LP-2057` and post-2001 imagery:
    - **1981**: Replacement of original wooden multi-pane sashes with dark anodized aluminum window sash assemblies (retaining exterior cast stone/terra-cotta surrounds).
    - **1996**: Reconstruction of front granite stairs with center pipe handrail, NW/rear ADA ramp entry construction, exterior `FAMILY COURT` / handicap signage, and south covered metal entry walkway.
    - **2014 LoD2 / 2024 NYS ITS Ortho & Wikimedia `2024-03-31`**: Presence of a **1-story flat-roofed annex/entrance bar** (`LoD2 roof[1] z=17.069 m`) spanning the Richmond Terrace frontage (`+X = +5.8..+13.6 m`), while the `2024-03-31` photo also captures a temporary pipe sidewalk shed over the front terrace (excluded from permanent 3D architecture).
- **Ferry Terminal Preservation Boundary**:
  - **BIN `5141706` (`St. George Ferry Terminal`, `si_mlo_st_george_terminal`)** lies outside our civic cluster (`nearest edge > 125 m ENE` across Richmond Terrace). Left **100% untouched**.

## 2. Site Measurements & Terrain / V3.2 YBN Audit (`verified_measured` vs `inferred` vs `fictionalized_playable`)

| Target | BIN | Anchor FiveM `(X, Y, Z)` | Yaw | DEM Range `(m)` | Slope | V3.2 YBN Centroid `(m)` | LoD2 Max Roof `(m)` | Provenance & Grade Notes |
|---|---|---|---:|---|---:|---:|---:|---|
| SG-01 | `5000064` | `(6522.65, 7698.95, 16.34)` | `-59.86°` | `[13.40, 20.43]` | `11.43%` | `35.15` (Matches DEM) | `37.96` | GPKG+DEM+LoD2 measured |
| SG-02 | `5000090` | `(6419.01, 7925.33, 14.16)` | `30.04°` | `[12.24, 14.46]` | `7.96%` | `25.07` (ANOMALY (rooftop in gnd.ybn)) | `26.47` | GPKG+DEM+LoD2 measured |
| SG-03A | `5151735` | `(6463.73, 7450.39, 28.12)` | `-79.84°` | `[25.63, 32.15]` | `7.63%` | `28.12` (Matches DEM) | `64.54` | GPKG+DEM+LoD2 measured |
| SG-03B | `5151736` | `(6485.14, 7364.18, 23.29)` | `-80.12°` | `[20.24, 25.80]` | `7.13%` | `40.37` (ANOMALY (rooftop in gnd.ybn)) | `43.37` | GPKG+DEM+LoD2 measured |
| SG-04 | `5000085` | `(6474.17, 7684.55, 24.57)` | `-59.59°` | `[19.85, 28.31]` | `11.27%` | `24.57` (Matches DEM) | `64.71` | GPKG+DEM+LoD2 measured |
| SG-05 | `5000063` | `(6567.33, 7632.65, 19.03)` | `-59.08°` | `[16.25, 20.91]` | `7.79%` | `31.78` (ANOMALY (rooftop in gnd.ybn)) | `54.16` | GPKG+DEM+LoD2 measured |

## 3. Additional Licensed Views Acquired (Single-Photo & Context Supplement)

| BIN | Target | Source Title | Author | License | Date | Angle / Scope | Confidence |
|---|---|---|---|---|---|---|---|
| `5000064` | SG-01 | [File:Richmond County Court St George jeh.jpg](https://commons.wikimedia.org/wiki/File:Richmond_County_Court_St_George_jeh.jpg) | Jim.henderson | CC0 1.0 Public Domain | 2010-06-27 | Richmond Terrace NE oblique portico & copper hip roof | HIGH |
| `5000064` | SG-01 | [File:Staten Island Courthouse (9739257980).jpg](https://commons.wikimedia.org/wiki/File:Staten_Island_Courthouse_(9739257980).jpg) | Shannon (Flickr) | CC BY-SA 2.0 | 2013-09-11 | Richmond Terrace east portico oblique showing monumental steps & balustrade | HIGH |
| `5000064` | SG-01 | [File:Staten Island Borough Hall and Richmond County Courthouse at Night.jpg](https://commons.wikimedia.org/wiki/File:Staten_Island_Borough_Hall_and_Richmond_County_Courthouse_at_Night.jpg) | Upstateherd | CC BY-SA 4.0 | 2017-06-14 | Night illumination view with Borough Hall clock tower in background | HIGH |
| `5000064` | SG-01 | [NYC DCAS Staten Island Supreme Courthouse Official View](https://www.nyc.gov/assets/dcas/images/press-releases/staten-island-supreme-court-pressrelease-20230719.jpg) | NYC DCAS | NYC.gov Public Information / Official Municipal Press Photo | 2023-07-19 | Direct Richmond Terrace portico elevation | HIGH |
| `5000090` | SG-02 | [NYC LPC Designation Report LP-2057 (Magistrates' Court / Family Court)](https://s-media.nyc.gov/agencies/lpc/lp/2057.pdf) | NYC Landmarks Preservation Commission / Photos: Carl Forster | NYC.gov Municipal Designation Report | 2001-01-30 | Archival front portico, ionic columns, approach stairs, entrance details (post-1996 ADA alteration) | HIGH |
| `5000090` | SG-02 | [File:Staten Island Family Court House 2024.jpg](https://commons.wikimedia.org/wiki/File:Staten_Island_Family_Court_House_2024.jpg) | Tdorante10 | CC BY-SA 4.0 | 2024-03-31 | Current Richmond Terrace oblique showing 1-story side/annex wing, flagstaff, stairs & temporary sidewalk shed | HIGH |
| `5151735` | SG-03A | [File:Staten Island Courthouse glass wing 2023.jpg (Richmond County Supreme Courthouse)](https://commons.wikimedia.org/wiki/Category:Richmond_County_Courthouse_(26_Central_Avenue)) | Wikimedia Commons Contributor (2023) | CC BY-SA 4.0 | 2023 | Contemporary bronze/glass podium & upper curtain wall facade | HIGH |
| `5151735` | SG-03A | [Ennead Architects New Staten Island Courthouse Project Photograph](https://www.ennead.com/work/new-staten-island-courthouse) | Ennead Architects / NYC DDC Portfolio | Architectural documentation lead (visual reference only; geometry built from LoD2 + ortho) | 2015 | NE corner from Memorial Green / Stuyvesant Pl showing curved copper podium, canopy, 4 courtroom towers & flagpole | HIGH |
| `5151736` | SG-03B | [NYS ITS 2024 6-inch Aerial Orthoimagery (54 Central Ave Garage)](https://orthos.its.ny.gov/arcgis/rest/services/wms/2024/MapServer/export) | New York State ITS Geospatial Services | Public Domain (CC0 / NYS Public Open Data) | 2024 | Top-down roof deck showing parking stall striping, perimeter precast parapet & stair towers | HIGH |
| `5000085` | SG-04 | [NYC DDC Costantino Judicial Center Exterior & Mechanical Upgrade Photo](https://www.nyc.gov/assets/ddc/images/content/projects/Completed/Staten%20Island%20Costantino%20Judicial%20Center%20Exterior.png) | NYC Department of Design and Construction (DDC) | NYC.gov Official Public Project Image | 2025 | South/West oblique showing buff brick walls, 8-story ribbon windows, north glass curtain wall, bulkhead & stainless flue | HIGH |
| `5000085` | SG-04 | [NYC DCAS 130 Stuyvesant Place Entrance View](https://home4.nyc.gov/assets/dcas/images/business/staten-island-buildings/130_Stuyvesant_Place.jpg) | NYC DCAS | NYC.gov Official Facility Image | undated_post2010 | Stuyvesant Place NE glazed curtain wall & 4-door recessed entry steps | HIGH |
| `5000063` | SG-05 | [File:Staten Island Boro Hall Hyatt Street jeh.jpg](https://commons.wikimedia.org/wiki/File:Staten_Island_Boro_Hall_Hyatt_Street_jeh.jpg) | Jim.henderson | Public Domain | 2008-09-01 | Hyatt St / Stuyvesant Pl rear & clock tower brick shaft + limestone clock drum | HIGH |
| `5000063` | SG-05 | [File:SI Boro Hall winter morn jeh.jpg](https://commons.wikimedia.org/wiki/File:SI_Boro_Hall_winter_morn_jeh.jpg) | Jim.henderson | CC BY 4.0 | 2021-01-02 | East Richmond Terrace frontage, steps, colonnade & mansard dormers | HIGH |
| `5000063` | SG-05 | [File:St. George from Staten Island Ferry (7231533884).jpg](https://commons.wikimedia.org/wiki/File:St._George_from_Staten_Island_Ferry_(7231533884).jpg) | InSapphoWeTrust (Flickr) | CC BY-SA 2.0 | 2012-05-07 | Ferry approach skyline showing Borough Hall + 18 Richmond Terr rising behind ferry terminal | HIGH |
| `5000063` | SG-05 | [File:Cornelis Melyn trades with the Indians (detail).jpg](https://commons.wikimedia.org/wiki/File:Cornelis_Melyn_trades_with_the_Indians_(detail).jpg) | Panicale / WPA Mural Series | CC BY-SA 4.0 | 2008-03-05 | Interior vaulted main hall WPA historic Staten Island mural character | HIGH |

## 4. Provenance Separation Standard
Every generated building record separates geometry and interior spaces into:
- `verified_measured`: EPSG:32118 footprint rings (`commissioned_targets.gpkg`), NYS 1m DEM corner grades, V3.2 ground `.ybn` samples (`t015_017_gnd.ybn`, `t015_016_gnd.ybn`), NYC 3D LoD2 roof shard heights/extents, column counts (`6` Corinthian at `18 Richmond Terr`, `4` Ionic at `100 Richmond Terr`, `5`-bay limestone arcade/colonnade at `10 Richmond Terr`), step flights, and Borough Hall clock tower (`54.155 m` NAVD88).
- `inferred`: Window transom mullion cadence, stair riser/tread counts (`~0.165 m` rise), interior structural wall thicknesses (`0.45 m`–`0.65 m`), copper standing-seam pitch angles (`~20°` at `18`, mansard `~65°` slope + deck at `10`), and ADA ramp slope geometry (`<= 1:12`).
- `fictionalized_playable`: Ground-level public interior civic rotunda/lobbies, citizen service counters, hearing/courtroom benches, public gallery corridors, stair ramps (`<= 28°` smooth collision wedges), and restricted `ox_doorlock` employee/judicial doors.

### Actionable Handoff Note for Terrain Team (`atlas-environment` / `atlas-integration`)
- V3.2 `gnd.ybn` tiles bake old footprint roof heights inside the footprints of `BIN 5000090` (`25.07 m`), `BIN 5151736` (`40.37 m`), and `BIN 5000063` (`31.78 m`), though perimeter street entrances match the 1m DEM (`12.71 m`, `23.85 m`, `18.17 m`). Our building ground/MLO entrances are anchored strictly to street-side DEM/YBN perimeter grades and our own `_mlo_col.ybn` (`Check 08`) + `_ext_col.ybn` (`Check 07`) collision hulls so MLO interior floors remain clean (`Z = 0.000 m`), while flagging those baked terrain peaks for terrain cleanup during District Integration.
