# Project Atlas (`atlas-integration`) — Aggregate Acceptance Matrix & 68-Target Reconciliation

- **Generated UTC:** `2026-12-13T17:48:29Z`
- **Commissioned Records:** **`68`** (`62` residential CSV rows + `6` civic/school sites)
- **Unique Physical BINs vs Wing Footprints:** **`70`** unique physical BINs (`61` residential + `9` civic/school wings) across **`71`** GeoPackage rows (Cassidy-Lafayette `BIN 5001762` shared by 135 & 115 Cassidy Pl)
- **MLO Instances (Separate Count):** **`0`** active in staging | **`1`** disabled pilot (`atf_pilot_bin5108861_mlo`)
- **Status Breakdown (71 footprints):** `{'PENDING_WORKTREE_DELIVERY': 70, 'PILOT_DISABLED': 1}`

## 1. NYCHA Development Reconciliation vs Official Data Book
| Development | CSV Rows | Unique BINs | NYCHA Stairhalls | NYCHA Units | Stories |
|---|---:|---:|---:|---:|---|
| Berry Houses | 8 | 8 | 16 | 506 | 6 |
| Cassidy Lafayette Houses | 4 | 3 | 4 | 380 | 6 |
| Mariners Harbor Houses | 22 | 22 | 32 | 607 | 3–6 |
| New Lane Area | 1 | 1 | 2 | 277 | 10 |
| Richmond Terrace Houses | 6 | 6 | 6 | 489 | 8 |
| South Beach Houses | 8 | 8 | 15 | 422 | 6 |
| Stapleton Houses | 6 | 6 | 12 | 693 | 1—8 |
| Todt Hill Houses | 7 | 7 | 14 | 502 | 6 |

## 2. Full Acceptance Matrix (71 Commissioned Footprints Across 68 Targets)
| Worktree | BIN | Building / Wing | Tile | Area (m²) | Slope | V3.2 Proxy | Integration Status | Runtime Status | Flags |
|---|---|---|---|---:|---:|---|---|---|---|
| `atlas-curtis` | `5166146` | Curtis High School Campus (105 Hamilton Avenue / | `tile_014_017` | 76.3 | 10.38% | `si_v3_ref_hw1_07_wtrbuild01` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | MULTI_WING_SITE (3 footprints on target 'school_curtis_high_school'); STEEP_SLOPE_10.4PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-curtis` | `5106483` | Curtis High School Campus (105 Hamilton Avenue / | `tile_014_017` | 7278.5 | 6.99% | `si_v3_ref_bh1_35_campusbuild_01a` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | MULTI_WING_SITE (3 footprints on target 'school_curtis_high_school'); STEEP_SLOPE_7.0PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-curtis` | `5165063` | Curtis High School Campus (105 Hamilton Avenue / | `tile_014_017` | 180.2 | 20.84% | `si_v3_ref_hw1_07_wtrbuild01` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | MULTI_WING_SITE (3 footprints on target 'school_curtis_high_school'); STEEP_SLOPE_20.8PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-mariners` | `5110007` | Mariners Harbor Houses — Building 1 | `tile_007_016` | 535.7 | 3.10% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5110016` | Mariners Harbor Houses — Building 2 | `tile_008_016` | 533.7 | 2.85% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5110014` | Mariners Harbor Houses — Building 3 | `tile_008_016` | 532.2 | 2.89% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5110012` | Mariners Harbor Houses — Building 4 | `tile_008_016` | 537.9 | 2.84% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109114` | Mariners Harbor Houses — Building 5 | `tile_008_016` | 425.0 | 1.41% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5110121` | Mariners Harbor Houses — Building 6 | `tile_008_016` | 786.1 | 0.88% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109118` | Mariners Harbor Houses — Building 7 | `tile_008_016` | 422.3 | 1.47% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109119` | Mariners Harbor Houses — Building 8 | `tile_008_015` | 424.6 | 1.49% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109120` | Mariners Harbor Houses — Building 9 | `tile_008_015` | 648.5 | 1.89% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109121` | Mariners Harbor Houses — Building 10 | `tile_008_016` | 423.4 | 2.03% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109122` | Mariners Harbor Houses — Building 11 | `tile_008_016` | 422.0 | 1.80% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109123` | Mariners Harbor Houses — Building 12 | `tile_008_016` | 537.0 | 3.19% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109989` | Mariners Harbor Houses — Building 13 | `tile_007_015` | 426.1 | 4.79% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109128` | Mariners Harbor Houses — Building 14 | `tile_008_015` | 425.6 | 4.71% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109127` | Mariners Harbor Houses — Building 15 | `tile_008_015` | 423.9 | 4.25% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109126` | Mariners Harbor Houses — Building 16 | `tile_008_015` | 424.0 | 4.81% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109125` | Mariners Harbor Houses — Building 17 | `tile_008_015` | 424.4 | 4.48% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109124` | Mariners Harbor Houses — Building 18 | `tile_008_015` | 531.2 | 3.30% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109129` | Mariners Harbor Houses — Building 19 | `tile_008_015` | 536.0 | 3.06% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109130` | Mariners Harbor Houses — Building 20 | `tile_008_015` | 535.6 | 3.25% | `si_v3_ref_dt1_23_build2` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109131` | Mariners Harbor Houses — Building 21 | `tile_008_015` | 567.9 | 3.05% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-mariners` | `5109132` | Mariners Harbor Houses — Building 22 | `tile_008_015` | 562.2 | 2.80% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-richmond` | `5001763` | Cassidy Lafayette Houses — Building 1 | `tile_013_017` | 1105.8 | 1.83% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-richmond` | `5001762` | Cassidy Lafayette Houses — Building 2 | `tile_013_017` | 2489.1 | 1.06% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | SHARED_BIN_DUPLICATED_IN_GPKG (BIN 5001762 appears 2x; deduplicate placement mesh); LOT_5000710011_HAS_ANCILLARY_BIN_5166134_CHECK_REQUIRED |
| `atlas-richmond` | `5001762` | Cassidy Lafayette Houses — Building 3 | `tile_013_017` | 2489.1 | 1.06% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | SHARED_BIN_DUPLICATED_IN_GPKG (BIN 5001762 appears 2x; deduplicate placement mesh); LOT_5000710011_HAS_ANCILLARY_BIN_5166134_CHECK_REQUIRED |
| `atlas-richmond` | `5001761` | Cassidy Lafayette Houses — Building 4 | `tile_013_017` | 1207.9 | 1.69% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-richmond` | `5113004` | Richmond Terrace Houses — Building 1 | `tile_014_017` | 839.4 | 3.90% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-richmond` | `5108497` | Richmond Terrace Houses — Building 2 | `tile_014_017` | 822.6 | 3.46% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-richmond` | `5108498` | Richmond Terrace Houses — Building 3 | `tile_014_017` | 839.2 | 5.22% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_5.2PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-richmond` | `5108499` | Richmond Terrace Houses — Building 4 | `tile_014_017` | 1329.8 | 6.19% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_6.2PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-richmond` | `5113003` | Richmond Terrace Houses — Building 5 | `tile_014_017` | 861.2 | 8.28% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_8.3PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-richmond` | `5108496` | Richmond Terrace Houses — Building 6 | `tile_014_017` | 864.0 | 7.77% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_7.8PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-southbeach` | `5116737` | Berry Houses — Building 1 | `tile_013_011` | 1118.0 | 7.70% | `si_v3_ref_ss1_13_build01` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_7.7PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-southbeach` | `5109572` | Berry Houses — Building 2 | `tile_013_011` | 756.5 | 6.88% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_6.9PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-southbeach` | `5109567` | Berry Houses — Building 3 | `tile_013_011` | 767.8 | 5.00% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_5.0PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-southbeach` | `5109568` | Berry Houses — Building 4 | `tile_013_011` | 1009.9 | 1.94% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109569` | Berry Houses — Building 5 | `tile_013_010` | 822.2 | 3.78% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109570` | Berry Houses — Building 6 | `tile_013_010` | 830.2 | 1.05% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109574` | Berry Houses — Building 7 | `tile_013_010` | 824.1 | 2.30% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109573` | Berry Houses — Building 8 | `tile_013_010` | 819.4 | 5.49% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_5.5PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-southbeach` | `5042254` | New Lane Area — Building 1 | `tile_016_013` | 2663.0 | 3.31% | `si_v3_ref_kt1_11_apt_02` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5116731` | South Beach Houses — Building 1 | `tile_015_011` | 859.4 | 3.91% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109511` | South Beach Houses — Building 2 | `tile_015_011` | 1099.1 | 3.15% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109510` | South Beach Houses — Building 3 | `tile_015_011` | 783.8 | 3.71% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109508` | South Beach Houses — Building 4 | `tile_015_012` | 769.6 | 4.13% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109509` | South Beach Houses — Building 5 | `tile_015_011` | 778.2 | 3.46% | `si_v3_ref_ss1_13_build01` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109513` | South Beach Houses — Building 6 | `tile_015_011` | 776.4 | 3.71% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109514` | South Beach Houses — Building 7 | `tile_015_011` | 988.2 | 4.04% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-southbeach` | `5109512` | South Beach Houses — Building 8 | `tile_015_011` | 348.8 | 8.24% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_8.2PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-stapleton` | `5157567` | Stapleton Houses — Building 1 | `tile_014_014` | 1559.3 | 0.69% | `si_v3_ref_kt1_11_apt_02` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-stapleton` | `5108859` | Stapleton Houses — Building 2 | `tile_015_015` | 1283.1 | 1.26% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-stapleton` | `5108861` | Stapleton Houses — Building 3 | `tile_014_014` | 1284.1 | 1.45% | none_in_v32 | `PILOT_DISABLED` | `PENDING_CLIENT_SESSION` | — |
| `atlas-stapleton` | `5108862` | Stapleton Houses — Building 4 | `tile_014_014` | 1272.9 | 2.47% | `si_v3_ref_ss1_13_build01` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-stapleton` | `5108863` | Stapleton Houses — Building 5 | `tile_015_014` | 1270.8 | 0.91% | none_in_v32 | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-stapleton` | `5113114` | Stapleton Houses — Building 6 | `tile_015_014` | 1321.2 | 1.10% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-stgeorge` | `5000063` | Staten Island Borough Hall (10 Richmond Terrace) | `tile_015_017` | 1511.8 | 7.79% | `si_v3_ref_bh1_35_library_main` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_7.8PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-stgeorge` | `5000085` | Mark A. Costantino Judicial Center (130 Stuyvesa | `tile_015_017` | 1673.8 | 11.27% | `si_v3_ref_bh1_07_bank` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_11.3PCT_REQUIRES_STEPPED_PLINTH; LOW_PHOTO_COVERAGE_NEED_EXTERIOR_VIEWS |
| `atlas-stgeorge` | `5151736` | Richmond County Courthouse (Contemporary, 26 Cen | `tile_015_016` | 4359.3 | 7.13% | `si_v3_ref_kt1_11_apt_02` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | MULTI_WING_SITE (2 footprints on target 'civic_stgeorge_courthouse_26_central'); STEEP_SLOPE_7.1PCT_REQUIRES_STEPPED_PLINTH; LOW_PHOTO_COVERAGE_NEED_EXTERIOR_VIEWS |
| `atlas-stgeorge` | `5151735` | Richmond County Courthouse (Contemporary, 26 Cen | `tile_015_016` | 4411.5 | 7.63% | `si_v3_ref_bh1_07_bank` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | MULTI_WING_SITE (2 footprints on target 'civic_stgeorge_courthouse_26_central'); STEEP_SLOPE_7.6PCT_REQUIRES_STEPPED_PLINTH; LOW_PHOTO_COVERAGE_NEED_EXTERIOR_VIEWS |
| `atlas-stgeorge` | `5000090` | Staten Island Family Court (100 Richmond Terrace | `tile_015_017` | 554.2 | 7.96% | `si_v3_ref_ch1_02_house_001` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_8.0PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-stgeorge` | `5000064` | Richmond County Supreme Courthouse (Historic, 18 | `tile_015_017` | 1908.9 | 11.43% | `si_v3_ref_hw1_07_wtrbuild01` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | STEEP_SLOPE_11.4PCT_REQUIRES_STEPPED_PLINTH |
| `atlas-todthill` | `5110030` | Todt Hill Houses — Building 1 | `tile_011_013` | 940.4 | 2.71% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-todthill` | `5108963` | Todt Hill Houses — Building 2 | `tile_011_013` | 951.1 | 3.47% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-todthill` | `5108964` | Todt Hill Houses — Building 3 | `tile_011_013` | 944.4 | 3.53% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-todthill` | `5108965` | Todt Hill Houses — Building 4 | `tile_011_013` | 929.6 | 2.81% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-todthill` | `5108962` | Todt Hill Houses — Building 5 | `tile_011_013` | 928.4 | 2.62% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-todthill` | `5108961` | Todt Hill Houses — Building 6 | `tile_011_013` | 951.2 | 3.82% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
| `atlas-todthill` | `5108960` | Todt Hill Houses — Building 7 | `tile_011_013` | 1104.9 | 3.34% | `si_v3_ref_hw1_06_build04cm` | `PENDING_WORKTREE_DELIVERY` | `PENDING_CLIENT_SESSION` | — |
