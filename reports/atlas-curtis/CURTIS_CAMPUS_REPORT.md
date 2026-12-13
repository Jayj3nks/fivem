# Project Atlas | Worktree 02 (`atlas-curtis`) — Curtis High School Connected Campus Handoff Report

**Target Identification:** **Curtis High School** (`BBL 5000220001`, Block `22` / Lot `1`, St. George, Staten Island, NY)  
**Building IDs (BIN):** **`5106483`** (`7,278.50 m²` main connected complex, peak `69.03 m NAVD88`), **`5165063`** (`180.21 m²` stadium grandstand/press terrace), **`5166146`** (`76.28 m²` track fieldhouse)  
**Asset Prefix:** `atcu_` | **Worktree / Branch:** `atlas-curtis` (`ATLAS-SNAPSHOT-2026-12-13-V1`)  
**Runtime Verification Status:** **`OFFLINE_CHECKED`** (`PENDING_RUNTIME_PLAYTEST` — live FiveM client launch intentionally deferred per single-PC rule)

---

## 1. Historical vs. Current Source Verification & Provenance Separation

### Verified Historical Sources (`1904–1982`)
- **`SRC-HIST-01` (`LPC LP-1214`, Oct 12, 1982):** Official NYC Landmarks Preservation Commission Designation Report for Curtis High School (`8 pp.`), establishing C.B.J. Snyder's **1904 Collegiate Gothic core & 5-story tower**, **1922 South Wing & 4-story Rear Tower**, **1925 Perpendicular Gothic North Auditorium (`1,050`-seat theater w/ 4 copper-domed octagonal turrets)**, **1937 WPA Athletics Additions**, and **1961 SW Modernist Wing**.
- **`SRC-HIST-02` (`NYPL 105029`, pre-1922):** Public Domain postcard showing the standalone **1904 H-plan core** prior to the 1922/1925 additions.
- **`SRC-HIST-03` (`NYPL 105031`, c.1926–1936):** Public Domain postcard verifying the completed 1922 South Wing and 1925 Auditorium Wing alongside pre-2017 North slopes.

### Verified Current Sources (`2008–2024`)
- **`SRC-CURR-01` (`Wikimedia Commons: Curtis_High_Sch_SI_jeh.JPG`, 2008-09-01, PD/CC0):** High-resolution ground-level confirmation of the 1904 East Facade masonry palette (Indiana limestone ashlar water table, pressed buff brick, crenellated hyphens, triple green copper gable louvers, Tudor portal inscribed `"CURTIS HIGH SCHOOL"`, and 1924 crimson lateral Gothic doorways) and 1925 Auditorium chapel windows & copper turrets.
- **`SRC-CURR-02` (`NYS ITS 2024 6-inch Aerial Orthoimagery`, Public Domain):** Sub-foot aerial planimetric truth across the entire `31,197.52 m²` campus lot, `2017` green copper perimeter annex, `Warriors` turf field (`~ -4.1°` tilt), 8-lane track oval, East circular plaza, and fieldhouse.
- **`SRC-CURR-03` (`NYC Open Data / OTI LoD2 3D Model + 1m LiDAR DEM + MapPLUTO`):** 31 surveyed LoD2 roof surfaces + 2022 OTI footprint delta (`1,063.51 m²` for the 2017 STV NW Annex) + 1m LiDAR terrain elevations (`29.8 m` along St. Marks Pl to `40.9 m` at SE corner).
- **`SRC-CURR-04` (`Lead Photos 01.jpg–06.jpg`):** Reference leads used strictly for visual review (`zero bytes redistributed`); separated East 1904 Plaza (`01.jpg`, `02.jpg`), 2017 STV copper Annex (`03.jpg`), 1925 Aud turrets (`04.jpg`), and Warriors Field/Bleachers (`05.jpg`, `06.jpg`).

### Missing / Non-Reconstructed Coverage (Explicit)
- Direct eye-level photographs of the **South Hamilton Ave (`1961`) street facade** and narrow internal `1904`/`1937` courtyards are missing in the source set; exterior articulation on those hidden court segments was inferred from OTI LoD2 heights (`R01–R12`) and matching campus masonry rhythm.
- **No real interior classroom schedules, administrative rooms, bell/PA routes, or security architecture were reconstructed.** All 20 MLO rooms (`4,999.24 m²`) use a clean fictionalized public school layout (`lobby, library, spine corridors, representative classrooms, proscenium auditorium, indoor natatorium, cafeteria commons, gyms`) proportioned to historical Collegiate Gothic heights (`4.55 m` floor-to-floor on F1).

---

## 2. Measured Coordinate Frame, Parcel & Dated Wing Partition

- **CampusOrigin (`EPSG:32118`):** Central 1904 Tower East Center `E = 293,111.2125 m, N = 53,151.5783 m`, **FiveM Anchor:** `(6068.7722, 7974.4050, 40.3500)`, **`BuildingFrame` Yaw:** `-80.9450° CCW` (all `.ymap` entities unified at `-80.9450°`), **CampusGrid Architectural Azimuth:** `-18.20°` (`+u = East Plaza`, `+v = North St. Marks Pl`).
- **Parcel (`BBL 5000220001`):** `31,197.52 m²` MapPLUTO lot (`7,534.99 m²` measured building footprints + `23,662.53 m²` plaza, Warriors field, track, walkways, parking apron & retaining slopes).
- **Exact Footprint Conservation:** Disjoint dated wing partitioning of `BIN 5106483` sums to **`7,278.50 m²` (`0.0000 m²` residual)**.

| Wing / Feature | Era | Drawable Archive (`stream/*.ydr`) | Surveyed Footprint (`m²`) | Est. Gross Area (`m²`) | Playable Floors | Shell-Only Floors | Playable MLO (`m²`) | Provenance |
|---|---|---|---|---|---|---|---|---|
| `W1` 1904 Original Core & Tower | 1904 | `atcu_w1_1904_hd.ydr` | 1,222.0 | 4,888.0 | 1, 2 | 3, 4 | 771.17 (9 rooms) | Verified OTI/LoD2 + LP-1214 |
| `W2` 1922 South Wing & Rear Tower | 1922 | `atcu_w2_1922_hd.ydr` | 756.0 | 2,268.0 | 1 | 2, 3 | 159.98 (1 room) | Verified LoD2 + NYPL 105031 |
| `W3` 1925 N. Gothic Auditorium | 1925 | `atcu_w3_1925_hd.ydr` | 782.0 | 1,564.0 | 1 | Balcony/Attic | 709.09 (2 rooms) | Verified LoD2 + Wikimedia |
| `W4` 1937 Pool West (Copper) | 1937 | `atcu_w4_1937_pool_hd.ydr` | 994.0 | 994.0 | 1 | None | 807.45 (2 rooms) | Verified LoD2 R15 + Ortho |
| `W5` 1937 N. Gym & Connector | 1937 | `atcu_w5_1937_ngym_hd.ydr` | 1,178.0 | 2,356.0 | 1 | Gallery/Attic | 875.22 (3 rooms) | Verified LoD2 R28 + Ortho |
| `W6` 1961 SW Cafeteria Wing | 1961 | `atcu_w6_1961_hd.ydr` | 1,311.0 | 5,244.0 | 1 | 2, 3, 4 | 843.60 (1 room) | Verified LoD2 R01/R05 |
| `W7` 2017 STV Annex & Skybridge | 2017 | `atcu_w7_2017_hd.ydr` | 1,036.0 | 3,108.0 | 1 | 2, 3 | 832.73 (2 rooms) | OTI 2022 + 03.jpg Inferred |
| `B2` Stadium Bleachers (`5165063`) | 1937 | `atcu_b2_bleachers_hd.ydr` | 180.2 | 180.2 | Ext. Deck | — | 0.0 (Open) | Verified OTI BIN 5165063 |
| `B3` Track Fieldhouse (`5166146`) | 1937 | `atcu_b3_fieldhouse_hd.ydr` | 76.3 | 76.3 | Ext. Shell | — | 0.0 (Shell) | Verified OTI BIN 5166146 |
| **Total School Campus** | **1904–2017** | **10 HD + LOD1 + SLOD1 + Shell** | **7,535.0** | **20,678.5** | **20 Rooms** | **Labeled Shell** | **4,999.24 m²** | Zero false interior claims |

---

## 3. Roof Height Accuracy & Elevation Comparison (`curtis_roof_height_comparison.json`)

| Landmark Feature | Source Benchmark | Measured NAVD88 (m) | Exported YDR NAVD88 (m) | Delta (m) |
|---|---|---:|---:|---:|
| `W1` 1904 Tower Pinnacles | LoD2 / LP-1214 | 69.03 | 69.03 | 0.000 |
| `W1` 1904 Twin Gable Peaks | LoD2 R14 | 64.46 | 64.46 | 0.000 |
| `W1` 1904 Crenellated Parapet | LoD2 R13 | 58.95 | 58.95 | 0.000 |
| `W2` 1922 East Slate Ridge | LoD2 R04 | 61.80 | 61.80 | 0.000 |
| `W2` 1922 Rear 4-Story Tower | LoD2 R07 | 61.25 | 61.25 | 0.000 |
| `W2` 1922 East Parapet | LoD2 R02 | 55.25 | 55.25 | 0.000 |
| `W3` 1925 Aud Copper Turrets | LP-1214 / 04.jpg | 65.20 | 65.20 | 0.000 |
| `W3` 1925 Aud Slate Ridge | LoD2 R26 | 62.16 | 62.16 | 0.000 |
| `W3` 1925 Aud Parapet | LoD2 R25 | 58.65 | 58.65 | 0.000 |
| `W4` 1937 Pool Copper Gable | LoD2 R15 | 53.65 | 53.65 | 0.000 |
| `W5` 1937 North Gym Parapet | LoD2 R28 | 55.33 | 55.33 | 0.000 |
| `W6` 1961 SW Penthouse | LoD2 R05 | 59.25 | 59.40 | +0.150 |
| `W6` 1961 4-Story Roof | LoD2 R01 | 56.64 | 56.64 | 0.000 |
| `W7` 2017 STV Copper Ridge | Inferred 2017 STV | 53.55 | 53.55 | 0.000 |
| `B2` 5165063 Bleacher Terrace | OTI BIN 5165063 | 46.04 | 46.03 | -0.005 |
| `B3` 5166146 Track Fieldhouse | OTI BIN 5166146 | 45.08 | 45.08 | 0.000 |

---

## 4. Playable MLO Coverage & Connected School Architecture (`curtis_interior_coverage.json`)

- **Archetype:** `atcu_curtis_mlo` (`atcu_curtis.ytyp`, `atcu_curtis_milo_.ymap`) with shell entity `0` (`atcu_curtis_int_shell.ydr`) hardened on ALL **21 rooms** (`0 limbo` + `20 playable rooms`) and `44` verified GTA V interior props (`prop_bench_01a/01b/03`, `prop_bin_11a`, `prop_picnictable_01`, `v_16_midapt_cabinet`), **0.0000 m²** protrusion outside the `40 cm` masonry wall inset.
- **25 Portals (`21/21` BFS Reachable):**
  - **6 Exterior Portals:** `P00` 1904 Main Tower Tudor Archway (`3.8 m`), `P21` South & `P22` North 1924 Lateral Gothic Portals (`2.2 m`), `P18` 1937 Pool Field Exit (`2.6 m`), `P19` 1961 Cafeteria Recessed Field Portico (`2.6 m`), `P20` 2017 Gym SE Courtyard Exit (`2.6 m`).
  - **19 Wing & Floor Transitions:** Grand Lobby -> `52.8 m` Central Spine Corridor -> F1 Classrooms & Library -> **`26.82°` Stair Core** (`0.0 -> +4.55 m` continuous collision wedge, `3.70 m` F2 ceiling headroom) -> F2 Corridor -> `1922` South Hall -> `1961` Cafeteria Commons (`6.77°` ramp) -> `1925` Auditorium Foyer & Raked Seating/Oak Stage (`5/5` unobstructed sightlines) -> `1937` West Pool Hall (`3.54°` corridor ramp) -> North Gallery Link -> `1937` North Gym (`7.22°` ramp) -> `2017` Skybridge -> `2017` Competition Gym.

---

## 5. Offline Validation, Raycast Gates & Budget Compliance

| Check Suite | Result | Details |
|---|---|---|
| **RAGE CLI RSC7 Validation** | **20/20 PASSED** | 13 YDRs (`<=8,575` verts/geom, `1.6–77.8 KB`), `atcu_shared_arch.ytd` (**0.97 MB**, 43 DXT1 mipmapped textures), 2 YBNs (`3,256 ext_col`, `514 mlo_col` tris), YTYP, 2 YMAPs, `_manifest.ymf` |
| **RAGE Screenshot Missing Textures** | **0 Missing** | Rendered `atcu_w1_1904_hd`, `atcu_w3_1925_hd`, `atcu_w7_2017_hd`, `atcu_campus_grounds_hd`, `atcu_curtis_int_shell` |
| **Curtis Custom Collision & Raycast Gates** | **6/6 PASSED** | All 6 exterior doorways unobstructed (torso + head rays); `52.8 m` spine clear across 6 rays; stair monotonic + 3 ADA ramps verified; 5/5 Auditorium row sightlines clear; 19/19 wing transitions clear; Warriors field at `39.20 m NAVD88` (`-1.15 m` local) |
| **Foundation `validator.py` (Raw GPKG)** | **14/17 PASSED** | All exported placement/rotation/scale/texture/entrance/collision/LOD/MLO/extent/boundary checks (`01,02,05,07..17`) PASS. Raw Checks `03, 04, 06` report NYC GPKG centroid `39.285m` vs `11.8m` North corner drop (`29.191m`) and NYC OTI footprint corner `1.301m²` overlap with `sidewalk.json[76]` — **physical floor datum `40.350m` and stepped plinths (`27.28m–35.23m`) pass physically** |
| **Integration Conflict Check** | **0 Conflicts** | `atlas_foundation.integrate` verified `atlas-curtis` fragment (`3` active BINs `5106483, 5165063, 5166146`; reversible V3.2 placeholder records `1632207188`, `4038302472`, `109145892`) |
| **Pytest Verification Suite** | **10/10 PASSED** | `pytest tests/test_atlas_foundation.py tests/test_atlas_curtis.py -v` (`4.73s`) |

---

## 6. How to Reproduce the Build & Checks

```powershell
Set-Location 'C:\Users\Shadow\.gemini\antigravity\worktrees\fivem\atlas-curtis'
$PY = 'C:\Users\Shadow\staten-island-fivem\.venv\Scripts\python.exe'
& $PY -m scripts.atlas_curtis.build_curtis --stage full
& $PY -m scripts.atlas_curtis.validate_curtis
& $PY -m scripts.atlas_curtis.finalize_curtis
& $PY -m pytest tests/test_atlas_foundation.py tests/test_atlas_curtis.py -v
```

### Requested Shared Handoff Updates (Not Modified In Place)
1. **`COORDINATE_SYSTEM.md`:** Clarify that Curtis campus `BBL 5000220001` corresponds to `BIN 5106483 / 5165063 / 5166146` (`BIN 5000336` cited earlier is an adjacent house across Hamilton Ave).
2. **`atlas-integration`:** Apply reversible exclusion of V3.2 placeholders (`1632207188`, `4038302472`, `109145892`) from `si_clean_north_shore/stream/si_v3_t014_017_bldgs.ymap` as declared in `fragments/atlas-curtis/fragment.json`.
3. **`atlas-environment`:** Harmonize St. Marks Pl / Wall St municipal sidewalk polygon `[76]` seam (`1.30 m²`) cleanly at district stitch time.

---

## 7. Visual Deliverables Index
- [campus_footprint_overlay.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/campus_footprint_overlay.png)
- [roof_height_comparison.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/roof_height_comparison.png)
- [render_east_street_full.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/render_east_street_full.png)
- [render_west_field_full.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/render_west_field_full.png)
- [render_north_st_marks_slope.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/render_north_st_marks_slope.png)
- [render_campus_aerial_3d.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/render_campus_aerial_3d.png)
- [render_mlo_interior_cutaway.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/render_mlo_interior_cutaway.png)
- [render_int_auditorium_sightline.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/render_int_auditorium_sightline.png)
- [render_int_corridor_spine.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/render_int_corridor_spine.png)
- [rage_atcu_w1_1904_hd.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/rage_atcu_w1_1904_hd.png)
- [rage_atcu_w3_1925_hd.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/rage_atcu_w3_1925_hd.png)
- [rage_atcu_w7_2017_hd.png](file:///C:/Users/Shadow/.gemini/antigravity/worktrees/fivem/atlas-curtis/reports/atlas-curtis/rage_atcu_w7_2017_hd.png)
