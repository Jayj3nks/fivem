# Unified Economy, Multi-Discipline Crafting & Business Growth Loop

**Branch:** `feat/unified-economy-crafting-loop` (original Los Santos Qbox RP server)
**Status:** Implemented and verified offline (`490/490` Lua VM tests, `0` lint errors/warnings, `58/58` item keys & `37/37` PNG icons verified).

---

## 1. Closed-Loop Economy Architecture

Every primary activity on the original server now feeds cleanly into crafting, player-owned businesses, property ownership, and city sinks — eliminating dead-end loot while remaining low-pop friendly and strictly anti-exploit.

```mermaid
flowchart LR
    G["1. Gather & Salvage<br/>/activities (Fish, Mine, Farm, Hunt, Build)<br/>/explore & /detect | /boost | Qbox Jobs"]
    D["2a. Regional Commodity Distributor<br/>22 Commodities (/commerce)<br/>+15% High-Demand Bonus"]
    C["2b. Multi-Discipline Crafting (/craft)<br/>Smelting • Mechanical • Outfitter<br/>Culinary • Industrial • Home Benches"]
    F["3. Port Freight Exchange (/freight)<br/>Player Truckers Haul Wholesale Crates<br/>+15% Cert Bonus | 1.25x /crew Convoy"]
    B["4. 8 Player-Owned Businesses (/biz)<br/>Prep Batches • Direct Craft Stocking<br/>Walk-In Counter Shifts • Storefront Sales"]
    T["5. Growth & Ownership Sinks<br/>Tier 1->4 Expansion Crates (srp_upgrade_kit)<br/>Owned Property Benches (srp_home_bench_kit)<br/>6% Corporate Tax • Vehicles • Venues • /certs"]

    G --> D
    G --> C
    D --> F
    F --> B
    C -->|"Stock Crafted Goods"| B
    C -->|"Install Bench Kit"| T
    B -->|"Revenue, Wages, Dividends"| T
    T -->|"Tools, Gear, Reputation, Tier Unlocks"| G
```

---

## 2. Unified Multi-Discipline Crafting (`srp_crafting`)

- **Commands:** `/craft` (all 5 disciplines + GPS + material checklists) and `/workbench` (owned property Home Benches)
- **Feature Flag:** `craftingEnabled` (default `true`)
- **Performance:** `0.00 ms` idle (`lib.points` 65m lazy streaming + `ox_target` + `[E]` TextUI, zero `Wait(0)` loops)
- **Security:** 100% server-authoritative `lib.callback`, distance/bucket verified, rate-limited (`srp_security`), atomic input rollback on partial failure or `AddItem` decline.

### Public Trade Stations & Skills

| Discipline | Location | Skill | Core Outputs |
| --- | --- | --- | --- |
| **Smelting & Metallurgy** | Cypress Flats Foundry (`1110.2, -2006.5, 31.0`) | `mining` | `iron`, `copper`, `steel`, `aluminum`, `diamond_ring` (Lv 3), `goldbar` (Lv 4), `rolex` (Lv 5) |
| **Mechanical & Tuning** | LS Auto Fabrication Bay (`-345.4, -130.7, 39.0`) | `construction` | `cleaningkit`, `repairkit`, `harness` (Lv 3), `advancedrepairkit` (Lv 4), `nitrous` (Lv 5) |
| **Outfitter & Gear** | Legion Outfitter Workshop (`172.8, -987.2, 30.1`) | `crafting` | `srp_fishingrod`, `srp_pickaxe`, `srp_huntingknife`, `srp_leather_pack`, `radio` (Lv 2), `srp_med_kit` (Lv 2), `srp_tool_bundle` (Lv 3), `armour` (Lv 5) |
| **Culinary & Provisioning** | Vespucci Culinary Commissary (`-1190.5, -896.2, 14.0`) | `crafting` | `srp_seafood_platter` (Bass / Salmon+Trout / Golden Carp), `srp_venison_steak`, `srp_harvest_pie`, `srp_gourmet_burger` |
| **Industrial Fabrication** | Alta Fabrication Yard (`-151.2, -1031.5, 27.3`) | `construction` | `srp_upgrade_kit` (Lv 2, Business Expansion Crate), `srp_home_bench_kit` (Lv 3, Home Workshop Bench Kit) |

### Owned Property Home Workbenches (`srp_crafting_benches`)
- Any `qbx_properties` property owner can install a permanent **Tier 1 Home Workbench** by consuming `1x srp_home_bench_kit` (works at property door coords or inside interior routing buckets; accessible to both owners and keyholders).
- Upgrading a Home Bench to **Tier 2** consumes `1x srp_upgrade_kit`, unlocks **Industrial** crafting at home, and adds **+8% masterwork bonus-yield chance**.
- Holding the new **Master Artisan License** (`/certs`, `master_artisan`) grants **+10% masterwork bonus-yield chance** (hard-capped at `45%` total alongside `+3%/lvl` skill scaling).

---

## 3. Multi-Industry Player Businesses & Growth (`srp_commerce`)

All **8** ownable businesses preserve the hardened Phase 3 persisted single-treasury (`internal` XOR `society` fail-closed) and crash-safe intent-WAL architecture:

| Business ID | Industry | Claim Cost | Key Stock / Tier Unlocks |
| --- | --- | ---: | --- |
| `burgershot` | Grill & Smokehouse | `$15,000` | Burgers (T1), Smoked Venison Steak (T2) |
| `beanmachine` | Roastery & Bakery | `$12,000` | Espresso & Harvest Sandwich (T1), Harvest Pie (T2) |
| `upnatom` | Craft Bottling | `$14,000` | Citrus Sprunk & House Cola (T1) |
| `vinewoodtap` | Tap & Coastal Kitchen | `$20,000` | Single-Origin Coffee & Ale (T1), Coastal Seafood Platter (T2) |
| `cypress_foundry` | Hardware & Industrial | `$22,000` | Tools & Radio (T1), Toolset & Expansion Crate (T2), Home Bench Kit (T3) |
| `ls_auto_depot` | Auto Parts & Tuning | `$25,000` | Cleaning & Repair Kits (T1), Harness (T2), Adv. Repair Kit (T3), Nitrous (T4) |
| `vespucci_jewelers` | Jewelry & Bullion | `$32,000` | Diamond Ring (T1), Gold Bar (T2), Luxury Watch (T3) |
| `pillbox_wellness` | Wellness & Outfitter | `$18,000` | Leather Pack & Trauma Kit (T1), First Aid (T2), Body Armor (T3) |

### 4-Tier Business Growth Progression

| Tier | Title | Treasury Cost | Rep Required | Expansion Crates | Max Staff | Daily Walk-In Cap | Prep Bonus |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Startup Co-op | `$0` | `0` | `0` | `4` | `6` | `+0` |
| 2 | Local Brand | `$10,000` | `40` | `1x srp_upgrade_kit` | `7` | `12` | `+0` |
| 3 | Regional Franchise | `$25,000` | `140` | `2x srp_upgrade_kit` | `10` | `18` | `+1 / batch` |
| 4 | City Flagship | `$50,000` | `320` | `4x srp_upgrade_kit` | `15` | `26` | `+2 / batch` |

### New Business Owner & Staff Flows (`/biz` / `/commerce`)
1. **Direct Crafted Stocking (`srp_commerce:stockFromInventory`):** Stock finished goods crafted at `/craft` straight from pockets onto storefront shelves (`+rep`, `+crafting XP`).
2. **Walk-In Counter Shifts (`srp_commerce:runCounterShift`):** Serve real shelf stock to walk-in customers during low-pop hours (bounded by 60s cooldown + Tier daily cap, credits persisted authoritative treasury).
3. **Owner Capital Deposit (`srp_commerce:depositCapital`):** Inject personal bank funds (overdraft-guarded) into business treasury.
4. **Taxed Profit Dividends (`srp_commerce:withdrawDividend`):** Draw business profits to personal bank after live `srp_config` `economy.taxRatePercent` (`6%` default) city tax sink.
5. **Business Deed Transfer (`srp_commerce:transferBusiness`):** Sell or gift ownership to an online player with overdraft-guarded buyout and `6%` deed transfer tax sink.

---

## 4. Deployment Checklist (When Authorized for VPS / Live Server)

All changes are strictly additive and idempotent:

1. **Apply SQL migration** (non-destructive `CREATE TABLE IF NOT EXISTS` / `ADD COLUMN IF NOT EXISTS` / `INSERT IGNORE`):
   ```bash
   mariadb -u <user> -p <db> < sql/migrations/2026-12-10-ultimate-expansion.sql
   mariadb -u <user> -p <db> < sql/migrations/2026-12-18-unified-economy-crafting.sql
   ```
2. **Sync custom resources** (`resources/[custom]/`) to `/opt/fivem/server-data/resources/[custom]/`.
3. **Merge custom items** into `ox_inventory/data/items.lua`:
   ```bash
   python3 scripts/merge-ox-items.py --items /opt/fivem/server-data/resources/[ox]/ox_inventory/data/items.lua
   ```
4. **Apply idempotent server config & upstream tuning** (enables all 10 gameplay expansion flags + `srp_flag_craftingEnabled "true"`, keeps `srp_flag_paidTournamentsEnabled "false"`, fixes `ox_inventory/data/crafting.lua` `scrapmetal` typo, ensures all 24 `srp_*` modules):
   ```bash
   python3 deploy/apply-vps-tuning.py --server-data /opt/fivem/server-data
   ```
5. **Restart FXServer** and verify `[srp_crafting] Ready` and `[srp_commerce] Ready` in server console.
