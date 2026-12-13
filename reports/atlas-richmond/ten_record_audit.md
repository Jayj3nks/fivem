# Project Atlas `atlas-richmond` — Ten-Record Measurement & Reconciliation Audit

**Generated UTC:** `2026-12-13T18:31:47Z` | **Foundation Snapshot:** `ATLAS-SNAPSHOT-2026-12-13-V1`
**Total CSV Records Reconciled:** **`10 / 10`** (`6` Richmond Terrace Houses + `4` Cassidy-Lafayette Houses across **`9`** physical building footprints + **`2`** ancillary parcel structures)

## 1. Ten-Record Master Table (`verified_measured` + `inferred` + `fictionalized_playable`)

| # | Development | Bldg | BIN | Address | Floors | Roof Z (m) | Floor Datum Z (m) | Corner Z Range (m) | Slope | Found. Bottom Z (m) | MLO Type | Status |
|---:|---|---:|---|---|---:|---:|---:|---|---:|---:|---|---|
| 9 | Cassidy Lafayette Houses | 1 | `5001763` | 145 CASSIDY PLACE | 6 | 35.89 | 18.00 | `17.06..18.41` | 1.83% | 15.81 | `cl_slab` | `OFFLINE_CHECKED` |
| 2 | Cassidy Lafayette Houses | 2 | `5001762` | 135 CASSIDY PLACE | 6 | 35.80 | 18.15 | `17.79..18.46` | 1.06% | 16.54 | `cl_h_complex` | `OFFLINE_CHECKED` |
| 3 | Cassidy Lafayette Houses | 3 | `5001762` | 115 CASSIDY PLACE | 6 | 35.80 | 18.15 | `17.79..18.46` | 1.06% | 16.54 | `cl_h_complex` | `OFFLINE_CHECKED` |
| 12 | Cassidy Lafayette Houses | 4 | `5001761` | 105 CASSIDY PLACE | 6 | 35.70 | 18.00 | `17.18..18.46` | 1.69% | 15.93 | `cl_slab` | `OFFLINE_CHECKED` |
| 36 | Richmond Terrace Houses | 1 | `5113004` | 456 RICHMOND TERRACE | 8 | 33.43 | 9.40 | `8.63..11.25` | 3.90% | 7.38 | `rt_standard` | `OFFLINE_CHECKED` |
| 37 | Richmond Terrace Houses | 2 | `5108497` | 476 RICHMOND TERRACE | 8 | 30.87 | 7.55 | `6.45..8.68` | 3.46% | 5.20 | `rt_standard` | `OFFLINE_CHECKED` |
| 38 | Richmond Terrace Houses | 3 | `5108498` | 61 JERSEY STREET | 8 | 31.80 | 9.15 | `7.35..10.71` | 5.22% | 6.10 | `rt_standard` | `OFFLINE_CHECKED` |
| 39 | Richmond Terrace Houses | 4 | `5108499` | 81 JERSEY STREET | 8 | 34.76 | 10.85 | `10.17..14.82` | 6.19% | 8.92 | `rt_community` | `OFFLINE_CHECKED` |
| 40 | Richmond Terrace Houses | 5 | `5113003` | 131 JERSEY STREET | 8 | 43.33 | 20.30 | `16.36..21.96` | 8.28% | 15.11 | `rt_terrace_office` | `OFFLINE_CHECKED` |
| 41 | Richmond Terrace Houses | 6 | `5108496` | 151 JERSEY STREET | 8 | 47.87 | 23.60 | `18.83..24.06` | 7.77% | 17.58 | `rt_standard` | `OFFLINE_CHECKED` |

## 2. Multi-Record & Multi-Wing Reconciliations
- **Cassidy-Lafayette `BIN 5001762` (CSV Rows 2 & 3):** Both `135 CASSIDY PLACE` (Bldg 2, west wing) and `115 CASSIDY PLACE` (Bldg 3, east wing) share `BIN 5001762` on `BBL 5000710011` and are physically bridged by the 1-story Senior Center (`125 CASSIDY PLACE`, NYCHA Bldg 5, LoD2 `roof_z = 22.24 m`). Built as **one unified H-shaped drawable & 3-entrance MLO** (`atrm_cl_b02_b03_bin5001762`), eliminating duplicate overlap.
- **Cassidy-Lafayette Ancillary Courtyard Pavilion (`BIN 5166134`):** 1-story octagonal pavilion (`140.48 m²`, `roof_z = 22.57 m`) in the H-courtyard on `BBL 5000710011` — included in the Cassidy-Lafayette placement layer.
- **Richmond Terrace Bldg 4 (`BIN 5108499`, `81 / 71 JERSEY STREET`):** LoD2 confirms 8-story tower (`roof_z = 34.76 m`) + attached 1-story Community Center wing (`71 Jersey St`, `roof_z = 15.15 m / 13.95 m`). Both wings are extruded to their true heights.
- **Richmond Terrace Bldg 5 (`BIN 5113003`, `131 / 121 / 111 JERSEY STREET`):** `8.28%` slope (`5.59 m` corner delta) drops from Jersey St (`~21.2 m`) down to the NE courtyard (`~16.4 m`). Upper residential lobby (`131`) sits at `Z = 20.30 m` and connects via stairwell to a walkout lower-terrace Management/Maintenance level (`121/111`) at `Z = 16.40 m`.
- **Richmond Terrace Ancillary Garage (`BIN 5146062`, `131GAR JERSEY STREET`):** 1-story garage (`127.16 m²`, `roof_z = 22.46 m`) behind Bldg 5 — included in the Richmond Terrace site layer.
