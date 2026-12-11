# Ultimate FiveM City Expansion — Test & Verification Results

**Branch:** `expansion/ultimate-city-v1` (branched from `origin/main` @ `3294ca26ed4399a3c7ab5fbf2911ec003f8092d4`)  
**Date:** 2026-12-10  
**Overall Staging Status:** **Automated checks PASS · Live gameplay `Awaiting gameplay verification`**  
*(Per Section 12 acceptance requirements, no in-game client, multiplayer, or live `resmon` result is claimed or fabricated below.)*

---

## 1. Executed Automated Checks (Actual Measured Results)

| Check | Command / Tool | Scope | Measured Output | Result |
| :--- | :--- | :--- | :--- | :---: |
| Resource structure & contract lint | `python .\scripts\lint-resources.py` | All `resources/[custom]/*` (`17` baseline + `5` new) | `Linted 22 custom resource(s)` — `0 errors, 0 warning(s)` (exit `0`) | **PASS** |
| Python syntax check | `python -m py_compile .\scripts\lint-resources.py .\deploy\apply-vps-tuning.py` | Repo Python tooling | Clean compile, exit `0` | **PASS** |
| Lua 5.3 AST syntax validation | `.local/tools/luaparse` (`luaVersion: '5.3'`) | Every `.lua` file in `resources/[custom]/` | `89 files checked, 0 errors` (exit `0`) | **PASS** |
| Unit & integration Lua VM tests | `.local/tools/fengari` → `tests/run_lua_tests.lua` | Suites `1–26` (all `22` custom modules; baseline + all expansion workstreams) | **`331 passed, 0 failed`** (`+140` vs. `191` on `main` @ `3294ca2`; exit `0`) | **PASS** |
| Disposable MariaDB migration & idempotency | `.local/mariadb/bin/mariadbd.exe` `12.3.4` on isolated `127.0.0.1:3319` (`srp_exp_verify`) | `sql/schema-snapshot.sql` + `sql/migrations/2026-12-10-ultimate-expansion.sql` executed **twice** consecutively | `BASELINE_TABLES=59`, `FINAL_TABLES=86` (`+27` additive tables), `SEED_BUSINESSES=2`, `SEED_STOCK=13` unchanged after 2nd run, exit `0`; scratch instance stopped & deleted | **PASS** |
| MariaDB collation compliance | `information_schema.COLUMNS` query on `srp_exp_verify` | All `86` tables | `BAD_COLLATIONS_NON_JSON=0`; `0` non-`utf8mb4_unicode_ci` columns in any of the `27` new tables (only the `10` pre-existing baseline MariaDB `JSON` alias `utf8mb4_bin` columns) | **PASS** |
| Cross-repo command collision scan | Python walk of all `resources/**/*.lua` | `116` `fxmanifest.lua` files; `14` new commands (`arena`, `calendar`, `certs`, `citypulse`, `commerce`, `concert`, `contracts`, `detect`, `explore`, `freight`, `label`, `league`, `pulse`, `tourney`) | `NEW_CMD_LITERAL_HITS: {}` (`0` collisions) | **PASS** |
| Idle loop static guard | Regex `\bWait\s*\(\s*0\s*\)` on `resources/[custom]/*/client/*.lua` | All `22` custom clients | `[]` (`0` hits) | **PASS** |
| Server net-event surface guard | Regex `\bRegisterNetEvent\s*\(` on `resources/[custom]/*/server/*.lua` | All `22` custom servers | `[]` (`0` hits; `lib.callback.register` used throughout) | **PASS** |
| Default keybind preservation | `git diff origin/main...HEAD` scan for `RegisterKeyMapping` / `lib.addKeybind` | Full branch diff | `0` Lua keybinds added (`1` prose reference to `ox_lib` in source register) | **PASS** |
| Secret & credential hygiene | Regex scan of `git diff origin/main...HEAD` (`cfxk_`, `ghp_`, `gho_`, `license2:`, private keys, DB passwords, VPS IP) | Full branch diff | `0` keys/tokens/passwords/identifiers (2 incidental VPS IP prose mentions scrubbed from new audit/roadmap docs in final commit) | **PASS** |

### Lua Suite `16–26` Coverage Summary (`+140` New Assertions)
- **Suite 16 (Default-OFF & Preservation):** Verifies all `11` expansion feature flags evaluate to `false` by default, `starterCash = 2500` and `starterBank = 12500` remain untouched, and every expansion entry callback rejects/returns `enabled = false`.
- **Suite 17 (`srp_city_pulse`, Workstream J):** Runs 60 deterministic solo slots verifying `min=2` `crew` exclusion and strict `allowedCommands` parity, confirms live loaded player/event counts, and verifies opening the board grants `$0`.
- **Suite 18 (`srp_leisure` Calendar, Workstream K):** Blocks non-admin disaster drill scheduling, creates the 3-stage City Cup template, toggles persisted RSVP, launches drill with temporary `THUNDER` `GlobalState.weather`, checks `GetActiveEventCount()` (`1 -> 0`), and confirms pre-drill `CLEAR` weather restoration on end.
- **Suite 19 (`srp_activities` Challenges, Workstream C):** Runs 5 farming gathers, claims `daily_harvest` (`+$450` bank), and blocks duplicate claim.
- **Suite 20 (`srp_civic_rep` Certifications, Workstream L):** Rejects `commercial_freight` with only 1 distinct activity type (anti-farming), approves once a 2nd distinct positive action is logged, checks `HasCertification` true/false, claims weekly DOT grant once, and blocks duplicate claim.
- **Suite 21 (`srp_commerce`, Workstreams B+D):** Executes full vertical slice (`supplyDistributor` → bounded low-pop `restockFallback` → `claimBusiness` → non-member reject + `$9999` clamp reject + valid `$130` update → `createWholesaleOrder` → `acceptContract` → `completeContract` → `prepareProduct` → `buyFromStorefront`), confirms `committed` journal row, blocks replayed `idempotency_key`, simulates `ox_inventory:AddItem` failure and proves exact storefront stock + customer balance rollback (`compensated`), and verifies P&L totals.
- **Suite 22 (`srp_exploration`, Workstream E):** Rejects instant `<3 s` salvage claim, accepts valid post-duration salvage, rejects single-use token replay, catches ~6.75 km rapid relocation (`519 m/s > 120 m/s`) via `exploration_teleport_speed`, completes a 3-stage clue trail, and confirms 1 unique discovered relic in `srp_exploration_codex`.
- **Suite 23 (`srp_venues` Music Expansion, Workstream F):** Saves artist profile, creates record label `Vinewood Wax`, rejects split sum `!= 10000` bps, locks immutable 70/30 split, blocks mutation after lock, verifies exact `$140` online + `$60` offline split allocation, confirms daily unique-listener deduplication on repeat tips, books a concert, blocks host self-ticket buy, redeems ticket once, rejects ticket reuse, and claims `$100` box-office balance.
- **Suite 24 (Score Hardening & Tournaments, Workstream G):** Rejects `0 ms` instant spoof, forged nonce token, and implausible score rate (`300` pts in `4.5 s`), executes a 2-player `$500` buy-in escrowed tournament (`<2` start blocked, verified score single-use, exact `$1,000` winner payout, zero faucet), and confirms cancelled tournament refunds host buy-in in full.
- **Suite 25 (`srp_underworld` Contracts, Workstream H):** Completes 3-stage `dock_ledger` contract with on-duty LEO and verifies `knb_cad:CreateCall` fired exactly once (no duplicate alert).
- **Suite 26 (`srp_motorsports` & `srp_arenas`, Workstreams A & I):** Charters car club with bank cash (no racing currency), processes mechanic sponsorship, rejects impossible `2.0 s` lap below `minElapsedMs`, accepts valid `22.0 s` run (`+15` pts), verifies arena bucket isolation (`>= 4100`), `srp:inArena` statebag, `IsInArena` export, private join code rejection, spectator leave → bucket `0`, unclean `playerDropped` resetting bucket to `0` while keeping DB coord snapshot, `QBCore:Server:PlayerLoaded` consuming snapshot for reconnect restore, and `$0` mutation to RP cash/bank.

### Note on NUI HTML/JS Files
No HTML, CSS, or JavaScript files were modified in this expansion (`srp_leisure` and `srp_sports` forward their `sessionToken` nonces from their existing Lua NUI callback bridges with zero canvas-game edits).

---

## 2. Pending Checks — `Awaiting gameplay verification`

Every item below requires a running staging FXServer (not production) with at least one — and for multiplayer gates, two — connected GTA V FiveM clients. See [playtest-guide-and-checklist.md](file:///c:/Users/Shadow/Desktop/fivem/docs/playtest-guide-and-checklist.md) (`E01–E20`).

| Acceptance Area | Status | Notes / Gate |
| :--- | :---: | :--- |
| Staging FXServer cold boot with all `5` new `ensure srp_*` resources (flags `false`) | `Awaiting gameplay verification` | Confirm `0` resource load errors and zero impact on existing `100` resources. |
| 1-player interactive walkthrough (`E01–E16`) with flags toggled on per wave | `Awaiting gameplay verification` | Verify context menus, GPS waypoints, `ox_target` zones, NUI score submissions, `xsound` concert playback, and `/streamer` mute mode. |
| 2-player multiplayer walkthrough (`E17–E18`) | `Awaiting gameplay verification` | Verify `/citypulse` `crew` reveal, `/freight` convoy `1.25×` bonus, `/commerce` farmer → driver → buyer handoff, `/concert` live ticket scanning, `/tourney` escrow payout/cancel, and `knb_cad` single alert delivery. |
| Disconnect / reconnect & character switching under live Qbox | `Awaiting gameplay verification` | Confirm active trails, contracts, time trials, score nonces, and arena snapshots clear/recover with zero state leak across characters. |
| Live `restart srp_*` teardown check | `Awaiting gameplay verification` | Confirm zero orphaned blips, `ox_target` zones, context menus, stuck weather overrides, or stranded routing buckets. |
| Missing optional dependency live tests (`xsound`, `knb_cad`, `Renewed-Banking`, `srp_civic_rep`) | `Awaiting gameplay verification` | Guarded with `GetResourceState(...) == 'started'` + `pcall` in code; needs live staging confirmation. |
| Live client/server `resmon 1` readings | `Awaiting gameplay verification` | Target `0.00 ms` idle across all `22` custom `srp_*` resources. |
| 2-player `srp_arenas` OneSync isolation test (`E19–E20`) | `Awaiting gameplay verification` | **Hard gate:** keep `setr srp_flag_arenasEnabled "false"` until entity visibility, damage, `pma-voice` Mumble routing, dispatch, weapon stripping, disconnect, and resource stop are verified live with 2 players. |
| Baseline regression walkthrough (`T01–T30`) | `Awaiting gameplay verification` | Confirm all previously verified server loops (`73bb63f` / `5da04ff`) continue working identically. |
