# Async Jetpost Handoff — 2026-12-08 (Waves 1–3 Complete & Verified Live)

> **Posting note:** Chrome remote debugging (`DevToolsActivePort`) was unavailable during this autonomous `/goal` run, so this summary is saved here ready to paste into the Jetpost note (`https://www.jetpost.com/notes/molcqmnidi/fivem-rp-server-antigravity-development`) without `@` mention noise.

## Summary of Work Completed
1. **Open-Source Advanced Server Architecture Benchmark** (`docs/architecture-benchmark-audit.md`):
   - Audited our stack's wiring against **Qbox Project**, **Overextended (`ox_*`)**, **Project Sloth**, **Renewed Scripts**, **NPWD**, and **Mythic/Sandbox** with direct official GitHub/docs links.
   - Kept a lean single **MariaDB 11.8.6 LTS** engine (avoided Mythic's unnecessary dual MongoDB split-brain).
2. **Real Bugs, Collisions & Discrepancies Fixed**:
   - **Critical OneSync wiring fix:** Lowered `sv_filterRequestControl` from `4` → `2` in live `server.cfg` (mode `4` blocks all client entity control handshakes, breaking towing, mechanics, lockpicking, and vehicle keys).
   - **Command collisions:** Renamed `srp_reports` `/report` & `/reports` → **`/ticket` & `/tickets`** (collided with `qbx_adminmenu`); guarded `srp_dispatch_lite` so `/911` & `/311` commands and chat suggestions are NOT bound while `knb_cad` is active.
   - **Department & job parity:** Added `fire` (`San Andreas Fire Rescue`, grades 0–3, `type = 'ems'`) to `qbx_core/shared/jobs.lua`; added `sasp` and `fire` to `knb_cad/config.lua` (`Config.Departments` & `Config.Jobs`); expanded `srp_dispatch_lite` responder jobs to `{ 'police', 'bcso', 'sasp', 'ambulance', 'fire' }`.
   - **Inventory items & icons:** Added explicit verified `client.image` PNG mappings to all **29** `srp_*` items (zero blank icons!) + added **7** missing upstream `[qbx]`/`ox.cfg` keys (`markedbills`, `moneybag`, `iphone`, `samsungphone`, `laptop`, `tablet`, `cola`). Verified **36/36** PNGs exist with exact case in `ox_inventory/web/images/`.
   - **Config reconciliation (`deploy/apply-vps-tuning.py`):** Idempotently aligned `qbx_core` starter cash/bank (`$2500`/`$12500`) & paycheck interval (`15m`), `qbx_truckerjob` tax (`6%`), `qbx_garbagejob` reward (`15%`), `voice.cfg` radio PTT (`CAPITAL`), and updated the welcome MOTD to guide new players to `/guide`, `/keys`, `/rentals`.
   - **Offline artist royalties:** Added `pending_royalties` column (idempotent `ALTER TABLE`) + atomic `/charts` claim flow with bank rollback so offline artists keep 100% of fan tips.
   - **Lifecycle & performance hygiene:** Added `ox_target:removeZone` cleanup on `onResourceStop` and `QBCore:Server:OnPlayerUnload` per-character cleanup across all custom modules; fixed `srp_activities` so full inventory does not consume gather cooldown; adjusted `srp_onboarding` `get_id` to verify City Services visit (`coords`) since `qbx_core` grants starter ID/license/phone at spawn.
3. **Wave 3 Custom Modules Deployed (`11` → `17` `srp_*` resources, all `GPL-3.0-or-later`, `0.00 ms` idle)**:
   - `srp_rentals` (`/rentals`): 5 kiosks, 4 starter vehicles (`bmx`, `faggio`, `blista`, `sultan`), server-side `qbx.spawnVehicle` + `qbx_vehiclekeys:GiveKeys`, state bag cleanup before `DeleteEntity`, 40% deposit refund.
   - `srp_underworld` (`/boost`, `/turfs`): rotating scarcity-aware black market, 5 atomic crafting bench recipes (with material rollback), D/C/B/A vehicle boosting with `knb_cad:CreateCall` LEO alerts, 6 seeded DB-backed gang turf zones with 30-min anti-offline-wipe cooldown.
   - `srp_doj` (`/docket`): public court docket, lawyer/LEO filings, judge scheduling/verdicts, audited record expungements.
   - `srp_sports` (`/sports`): 5 offline HTML5 Canvas mini-games (Bowling 10-frame, 8-Ball Pool 2D physics, 9-hole Stableford Golf, 45s Basketball 3-point shootout, Tennis rally match) with paid session tokens, score sanity caps & DB leaderboards (zero leaked `rcore_pool`).
   - `srp_families` (`/family`): mutual-consent household registry, relationship tags, shared noticeboard, clean leave/kick/disband.
   - `srp_civic_rep` (`/civic`, `/commend`): subtle standing tiers + daily-capped (`3/day`) Good Samaritan tax rebates (`srp_flag_civicReputation`).
   - `srp_venues` upgrade: `/invoice` mutual-consent P2P business billing wired to `Renewed-Banking` society accounts.
   - `srp_activities` upgrade: added **Construction** (`/build`) as 5th activity (`srp_skills` expanded to 8 skills).
   - `srp_leisure` upgrade: **Seasonal Event Pack** (admin `/season` via `Renewed-Weathersync` `GlobalState.weather` + 5-spot `/seasonal` scavenger hunt).
   - `deploy/health-check.sh` installed to `/opt/fivem/health-check.sh`.

## Verification Evidence (2026-12-08)
- `scripts/lint-resources.py`: **17/17** custom resources, **0 errors, 0 warnings** (now also checks `ui_page`, `files {}`, duplicate/reserved commands, item PNG icons, `server.dev.cfg.example`).
- `luaparse` AST check: **70 / 70** Lua files parsed cleanly (`0` failures).
- Offline NUI JS check (`vm.Script`): `srp_leisure/html/index.html` & `srp_sports/html/index.html` (`27,766` bytes) both **0 syntax errors**.
- Executable Lua 5.3 VM unit suite (`tests/run_lua_tests.lua` via `fengari`): **189 passed, 0 failed**.
- Live VPS (`40.160.39.174:30120`):
  - `100` active resources confirmed via both local & external `http://40.160.39.174:30120/info.json` (`17/17` `srp_*` modules ready).
  - `ox_inventory` loaded **339 items** (`0` warnings/errors).
  - `qbox_prod`: **59 tables** (`15` `srp_*` tables, 2x SQL pass idempotent, `0` slow queries).
  - Full VPS scan across all resources: `0` exact-case `fxmanifest.lua` errors, `0` oversized GTA streamed assets (`>16 MB`), `0` unintended `srp_*` command collisions.
  - Boot & soak: `ActiveState=active`, `SubState=running`, `NRestarts=0`, **241 MiB RAM** (`10,587 MiB` free), **71G free disk (`27%` used)**, **0 script errors**.
  - Post-deploy backup (`qbox_prod_20261208T205248Z.sql.gz`, `8,061` bytes) restored cleanly into scratch DB `qbox_restore_drill`: **59 / 59** tables, **6** seeded turf zones, `pending_royalties` column present; scratch DB dropped.
  - Companion services untouched: `caddy=active`, `docker=active`, `wg0=active`, `hosted-webhook-lint-live: Up 9 days`.

## Pending (Next Session Once Owner Installs GTA V / FiveM)
- **In-game client playtest** (walk through `/guide`, voice/radio, NPWD phone, `/rentals`, `/activities`, `/venues`, `/invoice`, `/charts`, `/arcade`, `/sports`, `/boost`, `/turfs`, `/docket`, `/family`, `/civic`, `/ticket`, `F10` CAD, and live `resmon` measurement).
- Link owner ACE principal (`add_principal identifier.license2:... group.admin`) in VPS `permissions.cfg` once Jeremi connects for the first time.
