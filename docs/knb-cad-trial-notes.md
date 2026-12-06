# P1 `KNB_CAD 0.9.2` Disposable-DB Audit & Staged P0 Config Findings

**Date:** 2026-12-06  
**Status:** Verified locally against MariaDB `12.3.4-MariaDB-log` (zero impact on `qbox_dev`).

---

## 1. `KNB_CAD 0.9.2` Isolated SQL Audit (`scripts/test-knb-cad-disposable.ps1`)
- **Repository:** https://github.com/KenobiAli/KNB_CAD
- **Pinned commit:** `d8421cf04728ffe6a3e91024e5966cabc6d32a28` (`GPL-3.0-or-later`)
- **SQL file:** `sql/knb_cad.sql` (`3,868` bytes)
- **SHA256:** `c3171dd687707328644a0856363ef2a73165f73fac0de1ddb3c58afe6f804b12`
- **Database tested:** Isolated disposable database `qbox_knb_trial` (automatically dropped after verification; `qbox_dev` stayed untouched at `32` tables).
- **Import result:** **PASS** (`exit 0` on MariaDB `12.3.4 LTS`).

### Verified Destructive Statements (Why a Disposable DB / Migration Is Mandatory)
```sql
DROP TABLE IF EXISTS `cad_calls`;
DROP TABLE IF EXISTS `cad_records`;
DROP TABLE IF EXISTS `cad_bolos`;
```
- **Tables created (`3`):** `cad_bolos`, `cad_calls`, `cad_records`.
- **Cross-table impact:** Does **not** reference or alter `players`, `player_vehicles`, or inventory tables.
- **Upgrade requirement:** Before deploying `KNB_CAD` to any persistent environment (or upgrading past `0.9.2`), strip the three `DROP TABLE IF EXISTS` lines and use an additive `ALTER TABLE` / `CREATE TABLE IF NOT EXISTS` migration so saved reports, warrants, and BOLOs are never wiped.
- **Coexistence with `srp_dispatch_lite`:** `srp_dispatch_lite` automatically enters standby whenever `srp_flag_knbCadTrialEnabled = "true"` or resource `KNB_CAD` is `started` — zero duplicate responder alerts.

---

## 2. Live Staging Findings from Pinned Qbox P0 Resources (`51` archives -> `69` `fxmanifest.lua`)
1. **Full P0 SQL schema import PASS (`32` tables in `qbox_dev`):**
   - `qbox.sql`, `qbx_core.sql`, `vehicles.sql`, `vehshop.sql`, `npwd/import.sql`, `srp_security/sql/install.sql`, and `srp_onboarding/sql/install.sql` all imported cleanly on MariaDB `12.3.4 LTS` with `0` errors.
2. **Linux case-sensitivity check PASS (`0` mismatches):**
   - Zero case-mismatched `fxmanifest.lua` script paths detected across all `69` staged resources.
3. **Onboarding coordinates & keybinds aligned (caught before first boot!):**
   - `qbx_cityhall` is at `vec3(-265.0, -963.6, 31.2)` (*City Services*), not Rockford Hills (`-544.9, -204.4`).
   - `qbx_npwd/config.json` binds phone toggle to **`M`** (`/phone`) with `PhoneAsItem = true` (not `F1`, which is `qbx_radialmenu`).
   - `qbx_garages` default public parking is `San Andreas Parking` (`-330.67, -781.12, 33.96`), `Motel Parking` (`275.58, -344.74, 45.17`), and `Spanish Ave Parking` (`-1160.46, -741.04, 19.95`).
   - `qbx_garbagejob` depot is `vec3(-313.84, -1522.82, 27.56)`; `qbx_taxijob` depot is `vec3(909.5, -177.35, 74.22)`; `qbx_truckerjob` depot is `vec3(153.0, -3211.68, 5.91)`.
4. **Items flagged for Phase 1 post-boot config tuning (review with ChatGPT at 10 PM):**
   - `qbx_cityhall/config/shared.lua` includes `tow` and `reporter` in the default employment menu even though `qbx_towjob` and `qbx_newsjob` are outside the lean P0 pack — trim those 2 options on deploy or show only `{ unemployed, trucker, garbage, taxi }`.
   - `qbx_garbagejob/config/server.lua` defaults to `giveItemReward = true, itemRewardName = 'cryptostick', itemRewardChance = 75` (`75%` drop rate for a crime-economy item on a starter legal job!). Recommend turning `giveItemReward = false` or lowering chance during P0 economy balance.
   - `qbx_truckerjob/config/server.lua` defaults to `bailPrice = 250`, `paymentTax = 15%` (compare against `srp_config` `balanced_community` `taxRatePercent = 6.0%`).
   - `qbx_taxijob/config/server.lua` has `maxFare = 2000`, `payCooldownSeconds = 5` — good built-in cap; audit against player-hour targets during C5 playtest.
