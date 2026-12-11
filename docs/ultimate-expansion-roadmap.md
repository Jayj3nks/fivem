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
| `competitiveTournamentsEnabled` | `setr srp_flag_competitiveTournamentsEnabled "true"` | `false` | **G** (`U19`) | `srp_sports` + `srp_leisure` (extended) | `/tourney` (`$0` friendly brackets) |
| `paidTournamentsEnabled` | `setr srp_flag_paidTournamentsEnabled "true"` | `false` | **G** (`U19`, buy-in gate) | `srp_sports` (extended) | Unlocks `buy_in > 0` for `bowling`/`golf` only (mandatory replay proof) |
| `underworldExpansionEnabled` | `setr srp_flag_underworldExpansionEnabled "true"` | `false` | **H** (`U14`, `U15`) | `srp_underworld` (extended) | `/contracts` |
| `civicOpportunitiesEnabled` | `setr srp_flag_civicOpportunitiesEnabled "true"` | `false` | **L** (`U13`) | `srp_civic_rep` (extended) | `/certs` |
| `motorsportLeaguesEnabled` | `setr srp_flag_motorsportLeaguesEnabled "true"` | `false` | **A** (`U06` adapter) | `srp_motorsports` | `/league` |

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
     - **Player-Owned Businesses (`/commerce`):** Storefront vertical slice for `burgershot` and `beanmachine` with owner/manager/staff roster & payroll (`srp_commerce_employees`), branding tagline & reputation, kitchen prep turning delivered `srp_wheat`/`srp_tomato`/`srp_corn` into `srp_gourmet_burger` / `srp_espresso` / `burger` / `sandwich`, owner-defined prices strictly clamped inside `[minPrice, maxPrice]`, **single authoritative spendable treasury** (`Renewed-Banking` society account XOR internal `srp_commerce_businesses.balance`, never both), non-spendable P&L audit mirror (`srp_commerce_ledger`), and a **step-checkpointed crash-recoverable WAL journal (`srp_commerce_tx_journal`)** with startup/admin recovery (`RecoverPendingTransactions`) and durable offline refund queue (`srp_commerce_pending_refunds`).
4. **Stage 3 — Exploration, Music, Competitive Sports/Leisure (Commits 6–8):**
   - **Workstream E (`srp_exploration`):** Rotating underwater shipwreck salvage nodes (complementing `qbx_diving`/`qbx_divegear`), 3-step clue-chained treasure trails, metal detecting (`/detect`) across shoreline/wilderness zones, persistent rare collectibles codex (`srp_exploration_codex`), co-op expedition bonus, single-claim node tokens, and server speed/teleport anti-farm guard.
   - **Workstream F (`srp_venues`):** Artist profiles (`srp_music_profiles`), record labels (`srp_music_labels`), immutable co-producer royalty splits validated to sum to **exactly `100%`** (`srp_music_splits`), automatic split payout routing in `supportTrack` when enabled (online direct + offline `pending_royalties`), ticketed concerts (`srp_music_concerts` / `srp_music_tickets`) reusing existing `xsound` DJ sync + `/streamer` mute mode, unique-listener weighted stream ledger (`srp_music_streams`), and seasonal music awards snapshot.
   - **Workstream G (`srp_sports` + `srp_leisure`):** Session `token` + elapsed-time floor + max score-per-second plausibility check across both `srp_sports:submitScore` and `srp_leisure:submitScore`; atomic affected-row fix in `srp_leisure:claimSeasonalSpot`; head-to-head challenges & ranked bracket tournaments (`srp_tournaments`, `srp_tournament_entries`) with escrowed player buy-in transfers (refunded on cancel) and seasonal rankings.
5. **Stage 4 — Underworld Campaigns & Civic Opportunities (Commit 9):**
   - **Workstream H (`srp_underworld`):** Fix `GetDutyCountType` proxy check (`~= nil`); add rotating 3-stage cooperative criminal contracts (recon clue → prep pickup → finale handoff using existing `srp_skills` `criminal` rep, `srp_groups`, single `knb_cad` alert call, cooldowns, and dedup) + weekly gang turf-linked objectives (`srp_gang_objectives`). Zero new black markets, zero weapon/ammo generation.
   - **Workstream L (`srp_civic_rep`):** Earned career certifications (`srp_civic_certs`: `commercial_freight`, `event_promoter`, `dive_salvage`, `civic_safety`) + rotating legitimate contract offers gated by distinct verified civic milestones with anti-staged deduplication (preserving existing daily-capped rebates).
6. **Stage 5 — Motorsport League, G1 Evaluation & In-World Immersion (Phase 2):**
   - **Workstream A (`srp_motorsports`):** Non-competing legal motorsport leagues, car clubs, mechanic sponsorships, vehicle-class seasonal standings & OneSync-verified time trials (`pier_sprint`, `vinewood_hillclimb`, `elysian_circuit`; `srp_motorsport_clubs`, `srp_motorsport_standings`, `srp_motorsport_trials`) using existing bank money only (no racing currency). Derives class strictly via `exports.qbx_core:GetVehiclesByHash(hash)` (driver seat `-1`, ground vehicle types only), aborts on vehicle swap / on-foot exit / segment teleport, enforces 90 s cooldown & 3 scored runs/UTC day/track cap, streams a lazy Race Marshal NPC, and renders active-only glowing drive-through checkpoint gates. Preserves `qbx_lapraces` and `qbx_streetraces`.
   - **G1 Staging Evaluation:** Documented `Coffeelot/cw-racingapp` `v6.2.11` (`b3cc5dd4`, `GPL-3.0`) + hard dep `Coffeelot/cw-performance` `v3.0` (`9f32d7ff`, `GPL-3.0`) in [cw-racingapp-staging-evaluation.md](file:///c:/Users/Shadow/Desktop/fivem/docs/cw-racingapp-staging-evaluation.md) with non-destructive `utf8mb4_unicode_ci` SQL prep at [cw-racingapp-prep-and-migrate.sql](file:///c:/Users/Shadow/Desktop/fivem/sql/staging/cw-racingapp-prep-and-migrate.sql).
   - **Immersion & Discovery Polish:** Lazy `lib.points` NPCs/props across `srp_commerce`, `srp_exploration`, `srp_activities`, `srp_underworld`, and `srp_motorsports`; hot/cold audio-ping metal detecting & golden clue-trail radius zones; studio mastering `lib.skillCheck`, fame tiers/awards & in-menu 100% royalty split dialog; branching Stage 2 underworld breach (`quiet` vs `fast`); City Hall certifications desk; equipment/calendar-aware `srp_city_pulse` w/ direct GPS & dynamic `qbx_radialmenu` option; Legion Square plaza event board kiosk & City Cup per-stage GPS pickers.
7. **Stage 6 — Disposable MariaDB Test, Lua VM Suite, Linter, 3-Mode Playable Staging & Documentation (Phase 2–3):**
   - Consolidated non-destructive DDL file `sql/migrations/2026-12-10-ultimate-expansion.sql` (`27` additive `InnoDB utf8mb4_unicode_ci` tables, `59 → 86` verified idempotently across double-run in isolated MariaDB `12.3.4`, incl. `srp_commerce_treasury_migrations`).
   - Extended `tests/run_lua_tests.lua` (Suites `1–27`, `433/433` passing across all `21` custom modules + quintuple-locked staging-only `srp_staging_tools`).
   - Repeatable local private staging launcher (`scripts/staging-{start,stop,status,install-cw-racing}.ps1`) verified across all 3 cold-boot modes (`disabled` `103/103`, `enabled` `104/104`, `racing-cw` `104/104`, `0` failed starts, `0` script errors) alongside guided walkthrough [staging-playtest-walkthrough.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-playtest-walkthrough.md) and [staging-bug-report-template.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-bug-report-template.md).

---

## 3. Owner Decisions (`G1–G7` Recorded in Phase 2)

| Gate | Owner Decision | Current Status / Next Step |
| :---: | :--- | :--- |
| **G1 — Advanced Racing (`cw-racingapp`)** | **Approved for isolated staging evaluation only.** Do not replace working racing scripts until superior gameplay is demonstrated. | Installed SHA-256-verified `cw-racingapp` `v6.2.11` (`b3cc5dd4`, `GPL-3.0`) + `cw-performance` `v3.0` (`9f32d7ff`, `GPL-3.0`) into gitignored `.local/staging/racing-candidate/` (crypto OFF, `LMENU` unbound, `@ox_lib/init.lua` & `ox_inventory:AddItem` patched) and cold-boot verified `.\scripts\staging-start.ps1 -Mode racing-cw` (`104/104`, `0` errors, `9` curated tracks in separate `srp_staging_racing` DB). `qbx_lapraces` & `qbx_streetraces` untouched pending live playtest. |
| **G2 — Player-Owned Shop Imports** | **Keep `murderface-shops` deferred** (`MIT` vs `LGPL-3.0-or-later` conflict & overlapping schema). | Continued investing exclusively in `srp_commerce` (single treasury, WAL recovery, lazy NPCs, crate hauling, roster/payroll UI, branding). |
| **G3 — Physical Pool** | **Reject obfuscated `doxdk/kl_pool` permanently**; research legitimate OSS alternatives. | GitHub & Cfx.re search confirmed zero reputable, unobfuscated free OSS physical 3D billiards repos for Qbox/QBCore. Preserved `srp_sports` 8-Ball Pool (`GPL-3.0-or-later`). |
| **G4 — Property Upkeep** | **Preserve current housing & property behavior.** No recurring property expenses. | Zero changes to `qbx_properties` or `properties` schema. |
| **G5 — Economy** | **Preserve `balanced_community` profile**, starter cash (`$2,500`), starter bank (`$12,500`), and existing wages/prices. | Unchanged; all 3 configurable economy profiles preserved intact. |
| **G6 — Single Persistent RP World** | **Permanently excluded disconnected combat modes from scope.** | Completely removed from code, flags, rate limits, SQL migration, tests, and active docs in `0f9c6b8`. Unrelated `qbx_core` routing-bucket handling untouched. |
| **G7 — Monetization & Production** | **Do not monetize restricted upstream resources; do not merge/deploy to production yet.** | `main` (`3294ca2`), live VPS, and `qbox_prod` remain untouched. Audit/replace `CC BY-NC-SA 4.0` (`Renewed-Banking`), `CC-NC` (`ultra-voltlab`), `NFRL` (`pillbox`), `AGPL-3.0` (`screencapture`), and missing-`LICENSE` upstream packages separately before any monetization. |

---

## 4. Per-Workstream Rollback Procedure

1. **Instant soft rollback (zero downtime / zero DB loss):** Set `setr srp_flag_<flagName> "false"` and restart only the affected resource (or reload ConVar — every `GetFeatureFlag()` call reads live via `GetConvar`).
2. **Resource removal (for new additive modules `srp_city_pulse`, `srp_commerce`, `srp_exploration`, `srp_motorsports`):** Run `stop <resource>`, comment out its `ensure <resource>` line in staging `server.cfg`, remove the folder if desired, and `refresh`. Zero existing resources depend on any new expansion module.
3. **Code revert (for extended existing modules `srp_leisure`, `srp_activities`, `srp_venues`, `srp_sports`, `srp_underworld`, `srp_civic_rep`, `srp_onboarding`):** Because each workstream is a **separate commit** on `expansion/ultimate-city-v1`, run `git revert <workstream-sha>` cleanly.
4. **Database safety:** All new tables use distinct `srp_*` prefixes via `CREATE TABLE IF NOT EXISTS`. Existing 59 tables are never dropped or destructively altered (only safe idempotent `ADD COLUMN IF NOT EXISTS` where backwards-compatible with default values). Take `deploy/backup-db.sh` before any staging/prod promotion; do not wipe player characters during rollback.
