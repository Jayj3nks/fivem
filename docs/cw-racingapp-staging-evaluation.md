# Isolated Staging Evaluation: `Coffeelot/cw-racingapp` (`v6.2.11`)

**Date:** 2026-12-10  
**Decision Gate:** G1 (Approved for isolated staging evaluation ONLY — `qbx_lapraces` and `qbx_streetraces` remain active and untouched until live racing sign-off).  
**Evaluated Upstream Sources (Inspected Directly via GitHub API):**
- **`Coffeelot/cw-racingapp`:** `v6.2.11`, commit `b3cc5dd4c6ef29f0bf6559b1b2ec230982d22d40` (`2026-05-24`), `GPL-3.0`, `168★`, `0` open issues.
- **Hard Dependency Discovered in `fxmanifest.lua:59-61` — `Coffeelot/cw-performance`:** `v3.0`, commit `9f32d7ff86f8546150223568ed14179e389ae1b4` (`2025-03-05`), `GPL-3.0`, `35★`, `0` open issues *(client performance rating/class helper; does not overwrite GTA vehicle handling metas)*.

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
