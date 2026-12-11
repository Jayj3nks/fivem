# Ultimate FiveM City Expansion — Phased Roadmap, Flags, Escalations & Rollback

**Date:** 2026-12-10  
**Development Branch:** `expansion/ultimate-city-v1` (off `main` @ `3294ca26ed4399a3c7ab5fbf2911ec003f8092d4`)  
**Default Live Impact:** **100% opt-in / OFF by default.** Every expansion workstream sits behind a dedicated `SRPProfiles.featureFlags` entry initialized to `false`, toggleable via `setr srp_flag_<flagName> "true"` on staging without touching core balance or existing profiles (`balanced_community`, `pressure_economy`, `casual_social`).

---

## 1. Feature Flag Matrix (`resources/[custom]/srp_config/config/profiles.lua`)

| Flag Name | ConVar Override | Default | Workstream | Module(s) | Commands Added |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `cityPulseEnabled` | `setr srp_flag_cityPulseEnabled "true"` | `false` | **J** (PR #1 `U01–U02`) | `srp_city_pulse` + `srp_onboarding` hook | `/citypulse`, `/pulse` |
| `scheduledEventsEnabled` | `setr srp_flag_scheduledEventsEnabled "true"` | `false` | **K** (`U05`, `U18`, City Cup) | `srp_leisure` (extended) | `/calendar` |
| `civilianExpansionEnabled` | `setr srp_flag_civilianExpansionEnabled "true"` | `false` | **C** (`U04`, `U10`) | `srp_activities` (extended) | Integrated in `/activities` |
| `commerceSupplyChainEnabled` | `setr srp_flag_commerceSupplyChainEnabled "true"` | `false` | **B + D** (`U07–U09`) | `srp_commerce` | `/commerce`, `/freight` |
| `explorationEnabled` | `setr srp_flag_explorationEnabled "true"` | `false` | **E** (`U03`) | `srp_exploration` | `/explore`, `/detect` |
| `musicIndustryExpansionEnabled` | `setr srp_flag_musicIndustryExpansionEnabled "true"` | `false` | **F** (`U12`) | `srp_venues` (extended) | `/label`, `/concert` |
| `competitiveTournamentsEnabled` | `setr srp_flag_competitiveTournamentsEnabled "true"` | `false` | **G** (`U19`) | `srp_sports` + `srp_leisure` (extended) | `/tourney` |
| `underworldExpansionEnabled` | `setr srp_flag_underworldExpansionEnabled "true"` | `false` | **H** (`U14`, `U15`) | `srp_underworld` (extended) | `/contracts` |
| `civicOpportunitiesEnabled` | `setr srp_flag_civicOpportunitiesEnabled "true"` | `false` | **L** (`U13`) | `srp_civic_rep` (extended) | `/certs` |
| `motorsportLeaguesEnabled` | `setr srp_flag_motorsportLeaguesEnabled "true"` | `false` | **A** (`U06` adapter) | `srp_motorsports` | `/league` |
| `arenasEnabled` | `setr srp_flag_arenasEnabled "true"` | `false` | **I** (`U16`, `U17`) | `srp_arenas` *(hard-gated OFF)* | `/arena` |

*All 8 existing feature flags (`coopTrialEnabled`, `onboardingEnabled`, `simple911Enabled`, `knbCadTrialEnabled`, `customEupStreaming`, `musicIndustry`, `civicReputation`, `telemetryEnabled`) retain their exact defaults.*

---

## 2. Progressive Execution Order (Section 11 Aligned)

1. **Stage 0 — Baseline & Docs (Commit 1):** Verified counts, PR #1 audit, 9-repo source & license register, `submitScore` audit, roadmap (`docs/ultimate-expansion-*.md`).
2. **Stage 1 — Immediate Enjoyment & Discovery (Commits 2–4):**
   - **Workstream J (`srp_city_pulse`):** Production reconciliation of PR #1 City Pulse prototype (`srp_config` live flag, `srp_security` rate limit, honest loaded-player counts, real live `srp_leisure` event count, next `srp_skills` goal, zero fake attendance, zero reward for opening, optional `/guide` button).
   - **Workstream K (`srp_leisure`):** Unified persistent scheduled city calendar (`srp_scheduled_events`) supporting Car Meets, Motorsport Cups, the 3-stage **City Cup** (morning freight convoy → afternoon track league → evening music showcase), Music Showcases, Festivals, Treasure Hunts, Sports Tournaments, Business Expos, and optional Co-op Rescue/Disaster Drills (explicit weather snapshot + restore; never leaves permanent zombies).
   - **Workstream C (`srp_activities`):** Daily/weekly solo & co-op civilian career challenges (`srp_activity_challenges`) with atomic duplicate-claim guard and skill-gated specialization milestone badges (no base loot rebalance).
3. **Stage 2 — Interconnected Supply Chain & Trucking Logistics (Commit 5):**
   - **Workstreams B + D (`srp_commerce`):** End-to-end vertical slice preserving all existing shops/banking/venues/trucking:
     - **Farmer** sells real `srp_wheat`, `srp_tomato`, `srp_corn` (gathered in `srp_activities`) into the regional **Wholesale Distributor** warehouse (`srp_commerce_stock`).
     - **Bounded NPC low-pop fallback** guarantees food essentials never deadlock when `0` farmers are active (capped stock & bounded fallback pricing).
     - **Trucking / Freight Exchange (`/freight`):** Shortage-triggered delivery contracts, `/crew` convoy bonus (`srp_groups`), freight reputation, fleet tiers, and certification check (`srp_civic_rep` `commercial_freight` optional bonus/tier unlock), reusing `qbx_core`, `ox_inventory`, `qbx_vehiclekeys`, `ox_fuel`, and `vehiclehandler`.
     - **Player-Owned Businesses (`/commerce`):** Storefront vertical slice for `burgershot` and `beanmachine` with owner/manager/staff permissions (`srp_commerce_employees`), kitchen prep turning delivered `srp_wheat`/`srp_tomato`/`srp_corn` into `srp_gourmet_burger` / `srp_espresso` / `burger` / `sandwich`, owner-defined prices strictly clamped inside configurable `[minPrice, maxPrice]` bounds, employee wages, P&L ledger (`srp_commerce_ledger`) synced with `Renewed-Banking` society accounts where present, and a **durable transaction compensation journal (`srp_commerce_tx_journal`)** with unique `idempotency_key` guarding every cross-system money + inventory + DB exchange.
4. **Stage 3 — Exploration, Music, Competitive Sports/Leisure (Commits 6–8):**
   - **Workstream E (`srp_exploration`):** Rotating underwater shipwreck salvage nodes (complementing `qbx_diving`/`qbx_divegear`), 3-step clue-chained treasure trails, metal detecting (`/detect`) across shoreline/wilderness zones, persistent rare collectibles codex (`srp_exploration_codex`), co-op expedition bonus, single-claim node tokens, and server speed/teleport anti-farm guard.
   - **Workstream F (`srp_venues`):** Artist profiles (`srp_music_profiles`), record labels (`srp_music_labels`), immutable co-producer royalty splits validated to sum to **exactly `100%`** (`srp_music_splits`), automatic split payout routing in `supportTrack` when enabled (online direct + offline `pending_royalties`), ticketed concerts (`srp_music_concerts` / `srp_music_tickets`) reusing existing `xsound` DJ sync + `/streamer` mute mode, unique-listener weighted stream ledger (`srp_music_streams`), and seasonal music awards snapshot.
   - **Workstream G (`srp_sports` + `srp_leisure`):** Session `token` + elapsed-time floor + max score-per-second plausibility check across both `srp_sports:submitScore` and `srp_leisure:submitScore`; atomic affected-row fix in `srp_leisure:claimSeasonalSpot`; head-to-head challenges & ranked bracket tournaments (`srp_tournaments`, `srp_tournament_entries`) with escrowed player buy-in transfers (refunded on cancel) and seasonal rankings.
5. **Stage 4 — Underworld Campaigns & Civic Opportunities (Commit 9):**
   - **Workstream H (`srp_underworld`):** Fix `GetDutyCountType` proxy check (`~= nil`); add rotating 3-stage cooperative criminal contracts (recon clue → prep pickup → finale handoff using existing `srp_skills` `criminal` rep, `srp_groups`, single `knb_cad` alert call, cooldowns, and dedup) + weekly gang turf-linked objectives (`srp_gang_objectives`). Zero new black markets, zero weapon/ammo generation.
   - **Workstream L (`srp_civic_rep`):** Earned career certifications (`srp_civic_certs`: `commercial_freight`, `event_promoter`, `dive_salvage`, `civic_safety`) + rotating legitimate contract offers gated by distinct verified civic milestones with anti-staged deduplication (preserving existing daily-capped rebates).
6. **Stage 5 — Motorsport League Adapter & Isolated Arena Scaffold (Commit 10):**
   - **Workstream A (`srp_motorsports`):** Non-competing legal motorsport leagues, car clubs, mechanic sponsorships, vehicle-class seasonal standings & time-trial ledger (`srp_motorsport_clubs`, `srp_motorsport_standings`, `srp_motorsport_trials`) using existing bank money only (no new racing currency). Does not touch `qbx_lapraces` or `qbx_streetraces`.
   - **Workstream I (`srp_arenas` — strictly disabled `arenasEnabled = false`):** OneSync routing-bucket isolated lobby core (`dm`, `tdm`, `ctf`, `pursuit`, private lobby code, spectator mode) with durable pre-entry DB snapshot (`srp_arena_snapshots`: routing bucket, coords, health, armor, loadout marker), `srp:inArena` replicated statebag, zero RP money/item/weapon leakage contract, automatic restoration on leave / `OnPlayerUnload` / `playerDropped` / `onResourceStop` / next-login crash recovery (`QBCore:Server:PlayerLoaded`), and separate arena ratings (`srp_arena_stats`).
7. **Stage 6 — Disposable MariaDB Test, Lua VM Suite, Linter & Documentation (Commit 11):**
   - Consolidated non-destructive DDL file `sql/migrations/2026-12-10-ultimate-expansion.sql` (`InnoDB`, `utf8mb4_unicode_ci`, `CREATE TABLE IF NOT EXISTS` only — verified directly against a disposable database in local portable MariaDB `12.3.4`!).
   - Extended `tests/run_lua_tests.lua` covering every new module, flag-OFF rejection, rate limit, idempotency/compensation rollback, atomic claim dedup, split-sum `= 100%`, elapsed-time spoof rejection, and arena state-restore isolation (alongside all 191 existing regression tests).
   - Updated `scripts/lint-resources.py`, `config/server.dev.cfg.example`, `docs/feature-parity-matrix.md`, `docs/playtest-guide-and-checklist.md`, `docs/ultimate-expansion-test-results.md`, and `docs/ultimate-expansion-changelog.md`.

---

## 3. Escalation & Owner Decision Gates (Do NOT Auto-Execute)

| Gate | Decision Required | Why Escalated |
| :---: | :--- | :--- |
| **G1 — `cw-racingapp` Replacement** | Approve replacing `qbx_lapraces` + `qbx_streetraces` with `Coffeelot/cw-racingapp` `v6.2.11` (`b3cc5dd`, `GPL-3.0`)? | Replaces two working upstream resources; requires converting `cw-racingapp.sql` to `utf8mb4_unicode_ci`, disabling `server/crypto.lua`, adding racing GPS item, and migrating any rows in `lapraces`. |
| **G2 — `murderface-shops` License Conflict** | Stay with `ox_inventory` + `srp_commerce` *(recommended)*, or seek upstream clarification on `MIT` vs `LGPL-3.0-or-later`? | `LICENSE` and `fxmanifest.lua` conflict, and it replaces stock shop UX with a parallel `renzu_stores` schema. |
| **G3 — Rejected External Repos** | Confirm keeping `doxdk/kl_pool` (obfuscated), `UnTanukii/tnMetalDetector` (ESX exploit), and no-redistribution repos (`baasha-jobs`, `XS-Trucking`, `XS-Arena`) excluded. | Enforces Section 3 provenance, license, and security requirements. |
| **G4 — Property Upkeep (`U11`) & Economy Rebalance** | Approve any housing lease fee / grace period or live job/shop balance changes separately. | Primary Directive forbids silently altering production balance or starter economy. |
| **G5 — Arena Activation (`arenasEnabled`)** | Keep `srp_flag_arenasEnabled "false"` until **2+ real clients** pass full routing-bucket damage, voice, explosion, dispatch, weapon, and crash-reconnect isolation testing on staging. | Section 6I hard gate. |
| **G6 — Monetization License Audit** | Before any commercial monetization (Tebex/subscriptions/perks), audit/replace existing `CC BY-NC-SA 4.0` (`Renewed-Banking`), `CC-NC` (`ultra-voltlab`), `NFRL` (`pillbox`), `AGPL-3.0` (`screencapture`), and missing-`LICENSE` upstream packages. | Existing baseline legal hygiene. |
| **G7 — Production Rollout** | Merge `expansion/ultimate-city-v1` to `main` and promote flags one wave at a time only after backup + staging 2-player playtest sign-off. | Never deploy unfinished/unplaytested features to the live production VPS. |

---

## 4. Per-Workstream Rollback Procedure

1. **Instant soft rollback (zero downtime / zero DB loss):** Set `setr srp_flag_<flagName> "false"` and restart only the affected resource (or reload ConVar — every `GetFeatureFlag()` call reads live via `GetConvar`).
2. **Resource removal (for new additive modules `srp_city_pulse`, `srp_commerce`, `srp_exploration`, `srp_motorsports`, `srp_arenas`):** Run `stop <resource>`, comment out its `ensure <resource>` line in staging `server.cfg`, remove the folder if desired, and `refresh`. Zero existing resources depend on any new expansion module.
3. **Code revert (for extended existing modules `srp_leisure`, `srp_activities`, `srp_venues`, `srp_sports`, `srp_underworld`, `srp_civic_rep`, `srp_onboarding`):** Because each workstream is a **separate commit** on `expansion/ultimate-city-v1`, run `git revert <workstream-sha>` cleanly.
4. **Database safety:** All new tables use distinct `srp_*` prefixes via `CREATE TABLE IF NOT EXISTS`. Existing 59 tables are never dropped or destructively altered (only safe idempotent `ADD COLUMN IF NOT EXISTS` where backwards-compatible with default values). Take `deploy/backup-db.sh` before any staging/prod promotion; do not wipe player characters during rollback.
