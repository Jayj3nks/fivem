# Isolated Staging Evaluation: `Coffeelot/cw-racingapp` (`v6.2.11`)

**Date:** 2026-12-10 *(updated in Phase 3 after isolated download, SHA-256 verification, patching, and live FXServer cold boot)*  
**Decision Gate:** G1 (Approved for isolated staging evaluation ONLY — `qbx_lapraces` and `qbx_streetraces` remain active and untouched in default staging `-Mode enabled` and on production until live racing sign-off).  
**Evaluated & Downloaded Upstream Sources (Pinned inside gitignored `.local/staging/racing-candidate/` via [staging-install-cw-racing.ps1](file:///c:/Users/Shadow/Desktop/fivem/scripts/staging-install-cw-racing.ps1)):**
- **`Coffeelot/cw-racingapp`:** `v6.2.11`, commit `b3cc5dd4c6ef29f0bf6559b1b2ec230982d22d40` (`2026-05-24`), ZIP SHA-256 `8399db9b2ae1fe76ecb963ac1102d0b7e231135f7a128a9a4e299ce001bd61c7`, verbatim `LICENSE`: `GNU GENERAL PUBLIC LICENSE Version 3, 29 June 2007`, prebuilt `web/dist/index.html` confirmed present.
- **Hard Dependency Discovered in `fxmanifest.lua:60-62` — `Coffeelot/cw-performance`:** `v3.0`, commit `9f32d7ff86f8546150223568ed14179e389ae1b4` (`2025-03-05`), ZIP SHA-256 `a5c114bc80f65adc22987e0e45ed4a689ef7de8af4a8405fd65e70a3c079bf32`, verbatim `LICENSE`: `GNU GENERAL PUBLIC LICENSE Version 3, 29 June 2007`.

### Phase 3 Isolated Staging Boot Findings (Real Source & Runtime Verification)
Direct inspection of the extracted archives and live cold boot via `.\scripts\staging-start.ps1 -Mode racing-cw` (`127.0.0.1:30126`, isolated DB `srp_staging_racing`) caught and automatically patched **5** real compatibility issues strictly inside `.local/staging/racing-candidate/` (zero mutation to tracked `resources/`):
1. **Missing `@ox_lib/init.lua` in `cw-performance/fxmanifest.lua:9`:** Upstream left `'@ox_lib/init.lua'` commented out even though `client/client.lua:17` calls `lib.notify` and `client/drawtextDisplaying.lua:73` calls `lib.addKeybind`. Uncommented in staging patcher.
2. **Keybind clash with `ox_target` (`LEFT ALT`):** `cw-performance/client/drawtextDisplaying.lua:76` bound `show_performance` to `defaultKey = 'LMENU'`. Unbound to `''` in staging patcher so `LEFT ALT` stays dedicated to `ox_target` (`/checkscore` remains available).
3. **Complete cryptocurrency shutoff (`cw-racingapp/shared/config.lua`):** Set `useRacingCrypto = false`, `allowBuyingCrypto = false`, `allowSellingCrypto = false`, `allowTransferCrypto = false`, stripped `{ title = 'RAC', value = 'racingcrypto' }` from `participationCurrencyOptions`, switched `racing`, `automationPayout`, `participationPayout`, and `bountyPayout` to `'bank'`, and enabled `Config.EnableCommands = true` for staging evaluation.
4. **Deprecated Qbox inventory bridge call (`cw-racingapp/bridge/server/qbox.lua:33`):** Replaced `player.Functions.AddItem(...)` with canonical `exports.ox_inventory:AddItem(tonumber(src), itemName, amount, metadata)`. Verified `bridge/{server,client}/qb.lua` already bail out when `qbx_core` is started (no dual-bridge execution).
5. **Windows PowerShell UTF-8 BOM pitfall:** FXServer's Lua metadata parser rejects UTF-8 BOM (`<\239>`); [staging-install-cw-racing.ps1](file:///c:/Users/Shadow/Desktop/fivem/scripts/staging-install-cw-racing.ps1) writes all patched Lua files using strict UTF-8 without BOM.

- **Measured Cold-Boot Result (`-Mode racing-cw`):** **`104 / 104` resources started, `0` failed starts, `0` `SCRIPT ERROR` lines**; `cw-performance = True`, `cw-racingapp = True`, `qbx_lapraces = False`, `qbx_streetraces = False`; `srp_staging_racing` holds `91` tables (`86` staging + `5` `utf8mb4_unicode_ci` racing tables) with **`9` curated tracks** seeded from upstream `default_tracks.sql` and `lapraces` untouched.
- **How to Play & Compare:** Run `.\scripts\staging-start.ps1 -Mode racing-cw`, connect via `F8` → `connect 127.0.0.1:30126`, and open `/stage` → **Open CW Racing App Tablet (G1 Eval)** (calls server export `exports['cw-racingapp']:openRacingApp(source)` without modifying tracked `ox_inventory/data/items.lua`). Actual UI feel, ghosting, drifting, checkpoint responsiveness, and live `resmon 1` remain **`Awaiting gameplay verification`** with your GTA V client — see Loop 6 in [staging-playtest-walkthrough.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-playtest-walkthrough.md).

---

## 1. Direct Feature & Architecture Comparison

| Capability | `qbx_lapraces` (Installed) | `qbx_streetraces` (Installed) | `srp_motorsports` (Branch, Flag OFF) | `cw-racingapp v6.2.11` (Staging Candidate) |
| :--- | :---: | :---: | :---: | :---: |
| **License** | `GPL-3.0` | `GPL-3.0` | `GPL-3.0-or-later` | `GPL-3.0` *(+ `cw-performance` `GPL-3.0`)* |
| **In-world track builder** | Basic waypoint editor | Quick start/end only | Static config tracks | Full tire-pile checkpoint builder (`Config.MinimumCheckpoints = 10`) |
| **Multiplayer live races** | Yes (basic laps) | Yes (in-memory pot) | Time trials only (non-competing) | Yes (hosted, automated `autoHost`, head-to-head) |
| **Ghosting / non-contact** | No | No | Solo trials | Yes (`Config.Ghosting.Enabled = true`, configurable timer & distance) |
| **Drift mode & drift challenges** | No | No | No | Yes (`server/drift.lua`, `server/driftchallenge.lua`) |
| **Ranked ELO / TrueSkill & crews** | No | No | Car clubs + monthly points + sponsorships | Yes (`server/elo.lua`, `server/crews.lua`, `bounties.lua`) |
| **Vehicle class system** | None | None | Authoritative server Qbox hash lookup (`S/A/B/C/D`) | `cw-performance` dynamic score (`C/B/A/S`) |
| **Anti-cheat validation** | Minimal | Minimal | Server driver-seat, entity/netId/plate, Qbox hash class, per-segment speed cap, daily point cap | `Config.PositionCheatBuffer = 10.0` (note: client-side class helper via `cw-performance`) |
| **UI / UX** | Legacy HTML overlay | Chat commands only (`/createrace`) | Race Marshal NPC + glowing `lib.points` gates + `ox_lib` menu | Modern prebuilt Vite/Vue racing tablet (`web/dist/index.html`) |
| **Economy integration** | None | Cash pot | Standard `qbx_core` bank (zero crypto) | Defaults to `RAC` racing crypto — **must set `useRacingCrypto = false`** |
| **Collation alignment** | `utf8mb4_unicode_ci` | In-memory | `utf8mb4_unicode_ci` | Upstream SQL uses `utf8_general_ci` & `utf8mb4_general_ci` — **must convert** |
| **Extra dependencies / items** | None | None | None | `cw-performance` + `racing_gps` item in `ox_inventory/data/items.lua` |

---

## 2. Recommendation & How It Connects to `srp_motorsports`

- **`cw-racingapp v6.2.11` is demonstrably superior** to `qbx_lapraces` + `qbx_streetraces` for actual live multiplayer racing, drifting, ghosting, track building, and UI polish.
- **Recommended architecture if live staging passes:**
  1. Replace **`qbx_lapraces` + `qbx_streetraces`** with pinned **`cw-racingapp` (`b3cc5dd4`) + `cw-performance` (`9f32d7ff`)** so there is one authoritative live racing system.
  2. Keep **`srp_motorsports`** strictly for its non-competing **car clubs, mechanic/cardealer sponsorships, and server-verified road time trials** (or disable its time-trial menu entries once `cw-racingapp` `track_times` are active so players never see duplicate trial boards).
  3. **Required staging configuration overrides (zero cryptocurrency):**
     ```lua
     -- In cw-racingapp/shared/config.lua:
     Config.Inventory = 'ox'
     Config.UseOxLibForKeybind = true
     Config.Payments.useRacingCrypto = false
     Config.Payments.racing = 'bank'
     Config.Payments.automationPayout = 'bank'
     Config.Payments.participationPayout = 'bank'
     Config.Payments.bountyPayout = 'bank'
     Config.Payments.createRacingUser = 'bank'
     ```
  4. **Mandatory `ox_inventory` addition (staging only):** register the `Config.ItemName.gps` item (`racing_gps`) hooking `bridge/server/qbox.lua`'s `ox_inventory:usedItem` listener.
  5. **Mandatory database prep (preserving `lapraces`):** execute [cw-racingapp-prep-and-migrate.sql](file:///c:/Users/Shadow/Desktop/fivem/sql/staging/cw-racingapp-prep-and-migrate.sql) — creates all `5` tables (`race_tracks`, `racer_names`, `racing_races`, `track_times`, `racing_crews`) in **`utf8mb4_unicode_ci`** and copies existing rows from `lapraces` via `INSERT IGNORE` **without dropping `lapraces`**.
  6. **Manifest fix:** check `cw-racingapp/fxmanifest.lua` — `@qbx_core/modules/playerdata.lua` and `@ox_lib/init.lua` are already enabled for Qbox. Check idle `resmon 1` carefully because `Config.Ghosting.DistanceLoopTime = 10` runs during active ghosted races (verify `0.00–0.01 ms` when idle outside races).

---

## 3. Rollback Procedure (If Staging Evaluation Fails)

1. Remove `ensure cw-performance` and `ensure cw-racingapp` from staging `server.cfg`.
2. Re-enable `ensure qbx_lapraces` and `ensure qbx_streetraces` (their original `lapraces` table is never dropped or modified by the prep script).
3. Optionally remove the `racing_gps` staging item entry; leave or archive the unused `race_tracks`, `racer_names`, `racing_races`, `track_times`, and `racing_crews` tables on the disposable DB.

---

## 4. Physical Billiards / Pool Research Summary (Decision Gate G3)

- `doxdk/kl_pool` (`192794b29eb2abfb35a9247543789794c9ffc4d1`) remains **permanently rejected** (obfuscated `server/run.lua` identifiers `t97628106`, `t42754446`, `fx_version 'bodacious'`, suspect provenance).
- Targeted GitHub API repository searches (`billiards fivem`, `pool table fivem`, `fivem 8ball`, `cfx pool`) and Cfx.re forum search on 2026-12-10 confirmed **no reputable, actively maintained, unobfuscated free open-source (`MIT`/`GPL`/`LGPL`) physical 3D billiards resource for Qbox/QBCore**.
- Full 3D synchronized physical billiards alternatives on Cfx.re (`Just Billiard`, `RTX Billiard`, `Quasar Billiards`, etc.) are commercial/Tebex-escrowed paid releases, and `STG Billiards` is distributed via a closed storefront platform rather than an inspectable open-source GitHub repo.
- **Outcome:** Per strict licensing/no-unapproved-paid policy, we preserve our unobfuscated `GPL-3.0-or-later` `srp_sports` 8-Ball Pool game across Yellow Jack Inn, Tequi-la-la, and Bahama Mamas. Approve a specific commercial resource separately only if you want paid 3D cue-table physics later.
