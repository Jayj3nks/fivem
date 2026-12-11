# Ultimate FiveM City Expansion — Test & Verification Results

**Branch:** `expansion/ultimate-city-v1` (branched from `origin/main` @ `3294ca26ed4399a3c7ab5fbf2911ec003f8092d4`)  
**Date:** 2026-12-10 *(Phase 3 — Playable Staging, Persistent Treasury & Intent-WAL)*  
**Overall Staging Status:** **All automated checks & all 3 isolated local FXServer staging cold boots PASS · Live 1P/2P GTA V client gameplay `Awaiting gameplay verification`**  
*(No in-game GTA V client, multiplayer, or live `resmon 1` reading is fabricated below.)*

---

## 1. Executed Automated & Staging Boot Checks (Actual Measured Results)

| Check | Command / Tool | Scope | Measured Output | Result |
| :--- | :--- | :--- | :--- | :---: |
| Resource structure & contract lint | `python .\scripts\lint-resources.py` | All `resources/[custom]/*` (`17` baseline + `4` new) | `Linted 21 custom resource(s)` — `0 errors, 0 warning(s)` (exit `0`) | **PASS** |
| Python syntax check | `python -m py_compile .\scripts\lint-resources.py .\deploy\apply-vps-tuning.py` | Repo Python tooling | Clean compile, exit `0` | **PASS** |
| PowerShell script AST validation | `[Management.Automation.Language.Parser]::ParseFile` | All `4` `scripts/staging-*.ps1` scripts | `4/4` parsed cleanly (`0` parse errors) | **PASS** |
| Lua 5.3 AST syntax validation | `.local/tools/luaparse` (`luaVersion: '5.3'`) | `resources/[custom]/` (`85`) + `staging/resources/srp_staging_tools/` (`4`) | `LUAPARSE_FILES=89 LUAPARSE_ERRS=0` (exit `0`) | **PASS** |
| NUI inline JavaScript syntax check | Node `new vm.Script()` on extracted `<script>` blocks | `srp_sports/html/index.html` + `srp_leisure/html/index.html` | `INLINE_SCRIPTS=2 JS_ERRS=0` (exit `0`) | **PASS** |
| Unit & integration Lua VM tests | `.local/tools/fengari` → `tests/run_lua_tests.lua` (`bfc58b6`) | Suites `1–27` (all `21` custom modules + `srp_staging_tools`) | **`433 passed, 0 failed`** (`+48` vs. Phase 2 `385`, `+102` vs. Phase 1 `331`, `+242` vs. `main` `191`; exit `0`) | **PASS** |
| Staging MariaDB `12.3.4` (`srp_staging`, 2× idempotent migration) | `scripts/staging-start.ps1` (`127.0.0.1:3310`, `STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_AUTO_CREATE_USER,NO_ENGINE_SUBSTITUTION`) | `sql/schema-snapshot.sql` + `sql/migrations/2026-12-10-ultimate-expansion.sql` (applied on `disabled` reset + re-applied on `enabled` boot) | `tables=86` (`59` baseline + `27` additive), `srp_commerce_treasury_migrations` present (`1`), `badColl=0` (non-JSON `srp_*`), `biz=beanmachine:internal:2000,burgershot:internal:2500`, strict `IF(quantity >= 9999, ..., NULL)` underflow rollback verified (`strictNullRollback=True`, `wheatAfter=6`) | **PASS** |
| Staging MariaDB `12.3.4` (`srp_staging_racing`, G1 isolated DB) | `scripts/staging-start.ps1 -Mode racing-cw` (`127.0.0.1:3310`) | Snapshot + expansion migration + `sql/staging/cw-racingapp-prep-and-migrate.sql` + upstream `default_tracks.sql` | `tables=91` (`86 + 5` `utf8mb4_unicode_ci` racing tables), `seededTracks=9`, `lapracesPreserved=1` | **PASS** |
| Pinned G1 racing candidate integrity & GPL-3.0 check | `scripts/staging-install-cw-racing.ps1` | `.local/staging/racing-candidate/{cw-performance,cw-racingapp}` | `cw-performance v3.0` (`a5c114bc80f6...`, `GPL-3.0`) & `cw-racingapp v6.2.11` (`8399db9b2ae1...`, `GPL-3.0`, `web/dist/index.html` present); crypto disabled (`bank` payouts), `LMENU` unbound, `@ox_lib/init.lua` & `ox_inventory:AddItem` patched UTF-8 no-BOM | **PASS** |
| **Staging Boot 1 — `-Mode disabled`** | `.\scripts\staging-start.ps1 -Mode disabled -ResetDb` (`127.0.0.1:30125`, `srp_staging`) | All `11` expansion flags `false`, `srp_staging_tools` OFF, `balanced_community`, `sv_filterRequestControl 2` | **`STARTED=103 FAILED=0 SCRIPT_ERRS=0`**; `qbx_lapraces=True`, `qbx_streetraces=True`, `cw-performance=False`, `cw-racingapp=False`, `srp_staging_tools=False`; `[srp_commerce] Ready (enabled=false, persistent treasury & intent-WAL active).` | **PASS** |
| **Staging Boot 2 — `-Mode enabled`** | `.\scripts\staging-start.ps1 -Mode enabled` (`127.0.0.1:30125`, `srp_staging`) | `10` gameplay expansion flags `true`, `paidTournamentsEnabled=false`, `srp_staging_tools` ON (`5` locks armed) | **`STARTED=104 FAILED=0 SCRIPT_ERRS=0`**; `qbx_lapraces=True`, `qbx_streetraces=True`, `cw-performance=False`, `cw-racingapp=False`, `srp_staging_tools=True` (`ARMED for PRIVATE STAGING ONLY`); `[srp_commerce] Ready (enabled=true, persistent treasury & intent-WAL active).` | **PASS** |
| **Staging Boot 3 — `-Mode racing-cw`** | `.\scripts\staging-start.ps1 -Mode racing-cw` (`127.0.0.1:30126`, `srp_staging_racing`) | `10` gameplay flags `true`, `paidTournamentsEnabled=false`, Qbox races excluded, `cw-performance` + `cw-racingapp` ON | **`STARTED=104 FAILED=0 SCRIPT_ERRS=0`**; `qbx_lapraces=False`, `qbx_streetraces=False`, `cw-performance=True`, `cw-racingapp=True`, `srp_staging_tools=True`; zero competing racing scripts | **PASS** |
| Staging clean stop & working-tree hygiene | `.\scripts\staging-stop.ps1` + process & `git status` check | Staging PIDs, generated `server.staging.cfg`, isolated `sv_npwd.log` copy | `fx=0 mdb=0`, generated cfg deleted, both staging DBs preserved in `.local/staging/mariadb-data/`, `0` tracked `resources/` files modified | **PASS** |
| Static hygiene, keybind, removed-scope & secret scans | Python scans across repo & `git diff origin/main...HEAD` | `115` manifests under `resources/` (`21` custom), docs, config, SQL, tests | `0` removed-scope hits (code/SQL/config/tests/docs), `0` command collisions across `13` new commands, `0` client `Wait(0)` loops, `0` custom server `RegisterNetEvent` calls, `0` new default keybinds, `0` secret hits | **PASS** |

### Lua Suite `16–27` Key Coverage (`433 / 433` Total Assertions)
- **Suite 16 (Default-OFF & Preservation):** Verifies all `11` expansion flags default `false`, `starterCash = 2500` and `starterBank = 12500` preserved, and every gated callback returns `enabled = false`.
- **Suite 17 (`srp_city_pulse`):** 60 deterministic solo slots (`crew` excluded, `allowedCommands` enforced), live counts, `$0` browse reward, zero-tool starter preference when unequipped.
- **Suite 18 (`srp_leisure` Calendar):** Non-admin drill rejection, 3-stage City Cup template, persisted RSVP, `THUNDER` drill weather mirror & `CLEAR` restore, `GetActiveEventCount()` (`1 -> 0`).
- **Suite 19 (`srp_activities` Challenges):** 5 farming gathers, `daily_harvest` (`+$450` bank), duplicate-claim block.
- **Suite 20 (`srp_civic_rep` Certifications):** Anti-farming distinct-action gate (`1` rejected, `2` approved), `HasCertification`, weekly DOT grant dedup.
- **Suite 21a–21c (`srp_commerce` Persistent Treasury & Intent-WAL — Phase 3):**
  - Both `burgershot` and `beanmachine` remain persisted `'internal'` even when `Renewed-Banking` already holds a `burgershot` account (no silent auto-switch).
  - Non-admin blocked from `srp_commerce:migrateTreasury`; explicit admin migration transfers exact `$2,500` `internal -> society`, zeroes internal balance, logs `completed` row in `srp_commerce_treasury_migrations`, and keeps P&L expenses uninflated.
  - Stopping `Renewed-Banking` keeps `GetTreasuryMode('burgershot')` at `'society', false`, returns `balance = nil` / `treasuryAvailable = false` in `getOverview`, and fails closed (`treasuryUnavailable = true`) on `createWholesaleOrder`, `buyFromStorefront`, and `payWage` with a `$9,999` internal sentinel untouched.
  - Full supply-chain slice (`supplyDistributor` and `restockFallback` now WAL-journaled), atomic `completeContract` & `prepareProduct`, duplicate `idempotency_key` rejection, clean `AddItem` decline rollback, clean society decline item-clawback rollback, thrown `AddItem` & `addAccountMoney` exception escalation to `needs_review`, migration blocked while `needs_review` row exists and unblocked after admin `resolveReviewTx`, and `payWage` roster guard.
  - **Active-tx vs. recovery mutual exclusion:** Calling `RecoverPendingTransactions()` inside an `ox_inventory:AddItem` hook during `buyFromStorefront` immediately rejects with `ok = false, busy = true`.
  - **Every crash-recovery boundary:** `pending` → `compensated`; `stock_reserved` → atomic stock restore + `compensated`; `items_removed` → atomic stock add + `refund_queued`; `customer_debited` (`storefront_buy` → atomic stock restore + `refund_queued`; `claim_business` when `owner_cid` already updated → finalizes owner + `committed`; `restock_fallback` → applies stock + `committed`); `item_granted` (`society` **defers** while banking offline without switching to `internal`, then commits exactly once on reconnect; `internal` commits atomically); `treasury_debited` (`wholesale_order` w/ existing `journal_key` freight row → finalizes ledger + `committed`; w/o freight row → restores stock & balance + `compensated`); `stock_delivered` → atomic `refund_queued`.
  - **All `14` ambiguous in-flight intent states** (`debiting_customer`, `granting_item`, `crediting_treasury`, `debiting_treasury`, `refunding_treasury`, `refunding_customer`, `clawing_back_item`, `crediting_employee`, `crediting_driver`, `removing_items`, `crediting_supplier`, `migrating_debit`, `migrating_credit`, `recovering`) escalate strictly to `needs_review`.
  - Interrupted refund claim in `'claiming'` escalates to `needs_review`; clean bank decline restores `'claiming' -> 'pending'` for safe retry; thrown bank deposit locks row to `needs_review` preventing double-claim.
  - Reverse audited migration `society -> internal` transfers exact remaining balance to `$0` society.
- **Suite 22 (`srp_exploration`):** Instant `<3 s` salvage reject, single-use token replay block, `120 m/s` anti-teleport check, 3-stage trail & relic codex persistence.
- **Suite 23 (`srp_venues`):** Profile, label, immutable `10,000 bps` split lock, online/offline split payouts, unique daily stream dedup, ticketed concert scan dedup & revenue claim.
- **Suite 24 (`srp_sports`):** `ReplayBowlingRolls` & `ReplayGolfStrokes`, `0 ms`/nonce/rate/char-switch/proof-mismatch rejects, honest `plausibility_checked` tier (`verified == nil`), `paidTournamentsEnabled = false` buy-in lock, bound `startTournamentMatch`/`submitTournamentScore`, `playerDropped` wipe, escrow settle, cancel refund, failed-deposit `payout_claimed` rollback.
- **Suite 25 (`srp_underworld`):** 3-stage `dock_ledger` contract with Stage 2 `'quiet'` approach emitting exactly `1` `knb_cad` alert at priority `3`.
- **Suite 26 (`srp_motorsports`):** Bank-only car club & mechanic sponsorship, on-foot / passenger / helicopter / unregistered-hash rejects, spoofed class `'D'` ignored for `adder` (`'S'`), mid-run vehicle swap / segment teleport / on-foot exit aborts, 90 s track cooldown, and 3 scored runs/UTC day/track standings cap.
- **Suite 27 (`srp_staging_tools` — Phase 3):** Defaults locked (`IsArmed() == false`), refuses non-empty `sv_master1` (public listing), refuses `sv_maxclients > 12`, arms strictly when all `5` private-staging locks pass, blocks non-admin even when armed, clamps fund grants `<= $50,000`, confirms `0` `WEAPON_*` or `AMMO-*` items in any pack, and rejects `openCwRacingApp` when `cw-racingapp` is not loaded.

---

## 2. Pending Checks — `Awaiting gameplay verification`

Follow the geographically routed guide in [staging-playtest-walkthrough.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-playtest-walkthrough.md) (`L1–L7`) and log findings with [staging-bug-report-template.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-bug-report-template.md).

| Acceptance Area | Status | Notes / Gate |
| :--- | :---: | :--- |
| Staging cold boot (`disabled`, `enabled`, `racing-cw`) | **PASS (server-side)** | `103/103`, `104/104`, `104/104` started cleanly with `0` script errors. Client join & HUD check verified in-game during `L1`. |
| 1-player interactive walkthrough (`L1–L5`, `E01–E16`) | `Awaiting gameplay verification` | Connect to `127.0.0.1:30125` (`.\scripts\staging-start.ps1`). |
| Isolated `cw-racingapp` vs. baseline racing A/B test (`L6`, G1) | `Awaiting gameplay verification` | Connect to `127.0.0.1:30126` (`.\scripts\staging-start.ps1 -Mode racing-cw`). |
| 2-player multiplayer pass (`L4-07`, `L7-05`, `E17–E18`) | `Awaiting gameplay verification` | `/crew` `1.25×` bonus, roster payroll, split track tips, concert tickets, `$0` friendly tournament bracket. |
| Relog, character switch, live `restart`, banking outage UX & `resmon 1` (`L7-01..L7-04`) | `Awaiting gameplay verification` | Target `0.00 ms` idle across all `21` custom `srp_*` modules; verify `UNAVAILABLE (paused)` UI when stopping `Renewed-Banking` on a `society`-migrated business. |
| Baseline regression spot-check (`T01–T30`) | `Awaiting gameplay verification` | Confirm existing jobs, customs, inventory, NPWD, CAD, voice, and housing behave identically. |
