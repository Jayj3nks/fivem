# Mariners Harbor Houses — 22-Record Reconciliation (`atlas-mariners`)

**Development:** Mariners Harbor Houses (NYCHA TDS #077, AMP `NY005000770`, Blocks `1245`/`1248`, Lots `1`/`200`)  
**Records Reconciled:** `22` CSV / `commissioned_targets.gpkg` BINs vs `37` NYCHA building-stairhall rows + `1` Parks playground row (`211 Continental Pl`, Stairhall `800`, `BIN 5154091`, excluded) across all 3 pages of `mariners-harbor.pdf` (August 2021).

## Key Reconciliation Findings
1. **Shared-BIN Address Deduplication (`15` multi-address BINs):**
   - **10 Twin-Stairhall 3-Story Buildings (`B01–B04, B12, B18–B22`):** Each BIN maps to 2 residential street addresses & 2 stairhalls (`20` addresses / `10` BINs, already `/` paired in `Buildings.csv`).
   - **5 Dual-Address 6-Story Buildings (`B05, B06, B07, B08, B10`):** `Buildings.csv` lists only the residential address, while NYCHA PDF Page 2 assigns a second non-residential facility address sharing the same BIN (`22 Roxbury` Community Ops, `166 Lockman` Day Care, `186 Lockman` Maint Office, `200 Lockman` Management Office, `157 Brabant` Community Center).
2. **PLUTO Superblock Floor-Count Correction:** PLUTO assigns `numfloors = 6` to the entire superblocks (`BBL 5012450001` & `5012480200`), causing `commissioned_targets.gpkg` to list `floor_count = 6` for all 22 BINs. Independently verified via NYC 3D LoD2 (`DA16`), NYCHA Data Book (`3-6` stories), NYS Ortho shadows, and CC BY 4.0 photography: **10 buildings (`B01–B04, B12, B18–B22`) are 3-story walk-ups** (`~10.1–10.6 m` main roof) and **12 buildings are 6-story elevator blocks** (`10` pure slabs + `2` with 1-story wings).
3. **`B18 (5109124)` Height Note:** OTI `height_roof = 40.0 ft (12.19 m)` measured the rooftop stair bulkhead rather than the `10.11 m` 3-story parapet roof.
4. **V3.2 Placeholder Exclusions:** `B01–B18` have `0` existing V3.2 buildings; `B19–B22` (`BINs 5109129, 5109130, 5109131, 5109132`) overlap 4 Los Santos proxy buildings in `si_v3_t008_015_bldgs.ymap` AND baked collision boxes in `tile_008_015` ground `.ybn`s.

| Bldg | BIN | Cluster | Verified Stories | CSV Address(es) | PDF All Addresses & Stairhalls | Role / Facility Distinction | V3.2 Placeholder |
|---:|---|---|---:|---|---|---|---|
| `B01` | `5110007` | `MH-3A` | `3` | 311 GRANDVIEW AVENUE / 80 ROXBURY STREET | 311 GRANDVIEW AVENUE / 80 ROXBURY STREET (`SH 001/002`) | **apartment_block**: Pure Apartment Block | `None` |
| `B02` | `5110016` | `MH-3A` | `3` | 74 ROXBURY STREET / 62 ROXBURY STREET | 74 ROXBURY STREET / 62 ROXBURY STREET (`SH 003/004`) | **apartment_block**: Pure Apartment Block | `None` |
| `B03` | `5110014` | `MH-3A` | `3` | 56 ROXBURY STREET / 50 ROXBURY STREET | 56 ROXBURY STREET / 50 ROXBURY STREET (`SH 005/006`) | **apartment_block**: Pure Apartment Block | `None` |
| `B04` | `5110012` | `MH-3A` | `3` | 46 ROXBURY STREET / 40 ROXBURY STREET | 46 ROXBURY STREET / 40 ROXBURY STREET (`SH 007/008`) | **apartment_block**: Pure Apartment Block | `None` |
| `B05` | `5109114` | `MH-6A` | `6` | 20 ROXBURY STREET | 20 ROXBURY STREET / 22 ROXBURY STREET (`SH 009`) | **mixed_residential_community_ops**: COMMUNITY OPERATIONS SPACE | `None` |
| `B06` | `5110121` | `MH-6C-DAYCARE` | `6` | 14 ROXBURY STREET | 14 ROXBURY STREET / 166 LOCKMAN AVENUE (`SH 010`) | **mixed_residential_daycare**: DAY CARE CENTER | `None` |
| `B07` | `5109118` | `MH-6A` | `6` | 178 LOCKMAN AVENUE | 178 LOCKMAN AVENUE / 186 LOCKMAN AVENUE (`SH 011`) | **mixed_residential_maintenance**: JANITORIAL SHOP STOREROOM; DEVELOPMENT MAINTENANCE OFFICE / MAINTENANCE SHOP STOREROOM / MAIN STORE ROOM FOR SUPPLIES | `None` |
| `B08` | `5109119` | `MH-6A` | `6` | 208 LOCKMAN AVENUE | 200 LOCKMAN AVENUE / 208 LOCKMAN AVENUE (`SH 012`) | **mixed_residential_mgmt_office**: DEVELOPMENT MANAGEMENT OFFICE; EXTERMINATOR SHOP STORAGE ROOM / CARPENTERS SHOP STORAGE ROOM | `None` |
| `B09` | `5109120` | `MH-6D-BOILER` | `6` | 139 BRABANT STREET | 139 BRABANT STREET (`SH 013`) | **mixed_residential_boiler_plant**: BOILER | `None` |
| `B10` | `5109121` | `MH-6A` | `6` | 153 BRABANT STREET | 153 BRABANT STREET / 157 BRABANT STREET (`SH 014`) | **mixed_residential_community_center**: COMMUNITY CENTER | `None` |
| `B11` | `5109122` | `MH-6A` | `6` | 173 BRABANT STREET | 173 BRABANT STREET (`SH 015`) | **mixed_residential_trade_shops**: PAINTS SHOP STOREROOM / BRICKLAYERS SHOP STORE ROOM / PLASTERERS SHOP STORE ROOM / PAINTS SHOP STORE ROOM SHOP A AND B / ELEVATOR MECHANIC / CARETAKER X SHOP | `None` |
| `B12` | `5109123` | `MH-3A` | `3` | 331 GRANDVIEW AVENUE / 179 BRABANT STREET | 331 GRANDVIEW AVENUE / 179 BRABANT STREET (`SH 016/017`) | **mixed_residential_utility_shop**: ELECTRICIAN SHOP STOREROOM | `None` |
| `B13` | `5109989` | `MH-6B` | `6` | 361 GRANDVIEW AVENUE | 361 GRANDVIEW AVENUE (`SH 018`) | **mixed_residential_utility_shop**: PLUMBERS SHOP STORAGE ROOM | `None` |
| `B14` | `5109128` | `MH-6B` | `6` | 168 BRABANT STREET | 168 BRABANT STREET (`SH 019`) | **apartment_block**: Pure Apartment Block | `None` |
| `B15` | `5109127` | `MH-6B` | `6` | 150 BRABANT STREET | 150 BRABANT STREET (`SH 020`) | **apartment_block**: Pure Apartment Block | `None` |
| `B16` | `5109126` | `MH-6B` | `6` | 142 BRABANT STREET | 142 BRABANT STREET (`SH 021`) | **apartment_block**: Pure Apartment Block | `None` |
| `B17` | `5109125` | `MH-6B` | `6` | 124 BRABANT STREET | 124 BRABANT STREET (`SH 022`) | **mixed_residential_utility_shop**: PLUMBERS SHOP STORAGE ROOM | `None` |
| `B18` | `5109124` | `MH-3A` | `3` | 110 BRABANT STREET / 240 LOCKMAN AVENUE | 110 BRABANT STREET / 240 LOCKMAN AVENUE (`SH 023/024`) | **apartment_block**: Pure Apartment Block | `None` |
| `B19` | `5109129` | `MH-3A` | `3` | 161 CONTINENTAL PLACE / 264 LOCKMAN AVENUE | 161 CONTINENTAL PLACE / 264 LOCKMAN AVENUE (`SH 025/026`) | **apartment_block**: Pure Apartment Block | `si_v3_ref_hw1_06_build04cm` |
| `B20` | `5109130` | `MH-3A` | `3` | 177 CONTINENTAL PLACE / 169 CONTINENTAL PLACE | 177 CONTINENTAL PLACE / 169 CONTINENTAL PLACE (`SH 027/028`) | **apartment_block**: Pure Apartment Block | `si_v3_ref_dt1_23_build2` |
| `B21` | `5109131` | `MH-3B` | `3` | 189 CONTINENTAL PLACE / 183 CONTINENTAL PLACE | 189 CONTINENTAL PLACE / 183 CONTINENTAL PLACE (`SH 029/030`) | **apartment_block**: Pure Apartment Block | `si_v3_ref_hw1_06_build04cm` |
| `B22` | `5109132` | `MH-3B` | `3` | 201 CONTINENTAL PLACE / 195 CONTINENTAL PLACE | 201 CONTINENTAL PLACE / 195 CONTINENTAL PLACE (`SH 031/032`) | **apartment_block**: Pure Apartment Block | `si_v3_ref_hw1_06_build04cm` |
