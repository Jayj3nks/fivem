# Feature-Parity Matrix & Competitive Backlog

**Status:** Baseline Wave 1–3 complete (`71 / 73` live on `main` @ `3294ca2`, `100` active resources, `339` boot inventory items, `59` DB tables, `191` baseline Lua assertions) + **Ultimate City Expansion (Phase 1–3) staged on branch `expansion/ultimate-city-v1`** (`21` custom `srp_*` modules under `resources/` + staging-only `srp_staging_tools` under `staging/resources/`, `86` DB tables, `433 / 433` Lua assertions passing, all 3 isolated local FXServer staging modes cold-boot verified with `0` errors, all `11` expansion flags defaulted `false` in code).  
**Last Updated:** 2026-12-10 *(Phase 3 — Playable Staging, Persistent Treasury & Intent-WAL)*  
**Verification Note:** Automated static lint (`21` custom resources, `0` errors, `0` warnings), Lua 5.3 AST (`89 / 89` incl. `staging/resources/srp_staging_tools/`), inline NUI JS (`2 / 2`), `py_compile`, PowerShell AST (`4 / 4` staging scripts), `433 / 433` Lua VM tests (`+242` vs. `main`), isolated MariaDB `12.3.4` migration (`srp_staging`: `59 → 86` tables, `0` bad non-JSON `srp_*` collations, strict `IF(..., NULL)` rollback verified; `srp_staging_racing`: `91` tables w/ `9` curated tracks & `lapraces` preserved), isolated local FXServer `38435` cold boots across **`disabled` (`103/103`)**, **`enabled` (`104/104`)**, and **`racing-cw` (`104/104`)** (`0` failed starts, `0` script errors across all three), and baseline 1-player first-playtest fix pass (`73bb63f` / `5da04ff`) all passed. **Interactive 1P/2P GTA V client gameplay and live `resmon 1` remain `Awaiting gameplay verification`.** See [ultimate-expansion-test-results.md](file:///c:/Users/Shadow/Desktop/fivem/docs/ultimate-expansion-test-results.md) and [staging-playtest-walkthrough.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-playtest-walkthrough.md).  
**Policy:** Free open-source resources and original `GPL-3.0-or-later` code **only**. Zero paid scripts without approval. Strictly no leaked/pirated assets.

> **Evidence caveat:** Server population (RPLookout 7-day averages, Nov 27–Dec 4 2026) and public resource names (`rpbase.org`) are **signals of prevalence**, not proof of feature-level player enjoyment. All custom `srp_*` modules target **`0.00 ms` idle client resmon** (zero `Wait(0)` loops; spatial interactions via `ox_target`).

## Status Key
- `Deployed (awaiting playtest)` — Installed, live on VPS (`100` active resources), automated/boot-verified; awaiting first in-game client walkthrough
- `Base Deployed (tier-scoped)` — Stock GTA V equivalent deployed; optional streamed add-on excluded by free Cfx.re tier (Argentum+) or left optional

---

## Tier P0 — Playable Core Foundation (`21 / 21` rows deployed)

| ID | Category | Feature | Impl. Status | Live Resource / Implementation | Notes / Verification |
| --- | --- | --- | --- | --- | --- |
| P0-01 | Character & Identity | Multi-character slot selection & creation | Deployed (awaiting playtest) | `qbx_core` + `qbx_spawn` | Live on VPS; isolated `citizenid` state; unload hooks across `srp_*` |
| P0-02 | Character & Identity | Character customization, barbers & tattoos | Deployed (awaiting playtest) | `illenium-appearance` | Live on VPS (`en` locale) |
| P0-03 | Character & Identity | Base clothing & saved police/EMS outfits | Base Deployed (tier-scoped) | `illenium-appearance` (stock GTA V `mp_freemode`) | Custom streamed EUP excluded under free 48-slot Cfx.re tier |
| P0-04 | Character & Identity | Character ID / licenses | Deployed (awaiting playtest) | `qbx_idcard` + `qbx_cityhall` + `MugShotBase64` | Starter `id_card`, `driver_license`, `phone` granted on creation |
| P0-05 | Onboarding | Beginner tutorial, welcome guide & keybind overlay | Deployed (awaiting playtest) | `srp_onboarding` (`/guide`, `/keys`) | 5-step DB-backed checklist + atomic `$1000` bank bonus; Lua tested |
| P0-06 | Tech & Comms | Proximity voice chat (Mumble) + whisper/normal/shout | Deployed (awaiting playtest) | `pma-voice` (`GRAVE` cycle, native audio on) | Verified in `voice.cfg` |
| P0-07 | Tech & Comms | Encrypted job/faction radio | Deployed (awaiting playtest) | `mm_radio` (`CAPITAL` / Caps Lock PTT) | Verified in `voice.cfg` |
| P0-08 | Tech & Comms | Interactive smartphone (calls, SMS, contacts, mail, garage) | Deployed (awaiting playtest) | `npwd` `3.16.0` + `qbx_npwd` + `npwd_qbx_mail` + `npwd_qbx_garages` | Canonical load order (`M` / `/phone`, `PhoneAsItem = true`) |
| P0-09 | Tech & Comms | Banking & business finance app / UI | Deployed (awaiting playtest) | `Renewed-Banking` (`CC BY-NC-SA 4.0` — see license notes) | Wired to `srp_venues` `/invoice` society accounts |
| P0-10 | Core Systems | Slot/weight inventory, stashes, shops, weapons & crafting | Deployed (awaiting playtest) | `ox_inventory` (`339` items loaded) | `29` `srp_*` + `7` missing upstream items merged w/ `36/36` PNG icons |
| P0-11 | Core Systems | Interaction / targeting, doors & HUD | Deployed (awaiting playtest) | `ox_target`, `ox_doorlock`, `qbx_hud`, `qbx_radialmenu`, `qbx_chat_theme` | All custom modules remove `ox_target` zones on resource stop |
| P0-12 | Legal Economy | Starter legal jobs (3 solo + co-op-ready loops) | Deployed (awaiting playtest) | `qbx_truckerjob` (6% tax), `qbx_garbagejob` (15% reward), `qbx_taxijob` | Tuned via `deploy/apply-vps-tuning.py` |
| P0-13 | Vehicles | Car dealerships, ownership, keys & fuel | Deployed (awaiting playtest) | `qbx_vehicleshop`, `qbx_vehiclekeys`, `ox_fuel`, `qbx_seatbelt` | `sv_filterRequestControl 2` preserves key/tow handshakes |
| P0-14 | Vehicles | Garages, impound lots & vehicle rentals | Deployed (awaiting playtest) | `qbx_garages` + `srp_rentals` (`/rentals`) | 5 kiosks, 4 starter rides, `qbx.spawnVehicle`, 40% deposit refund |
| P0-15 | Gov & EMS | Police department core loop | Deployed (awaiting playtest) | `qbx_police` + `xt-prison` | `police`, `bcso`, `sasp` configured |
| P0-16 | Gov & EMS | EMS, hospital interior & medical injury system | Deployed (awaiting playtest) | `qbx_ambulancejob`, `qbx_medical`, `pillbox` MLO | Plus `fire` role in `qbx_core/shared/jobs.lua` |
| P0-17 | Infrastructure | Admin panel, moderation & txAdmin controls | Deployed (awaiting playtest) | `txAdmin 8.1.2` + `qbx_adminmenu` + `permissions.cfg` | txAdmin port `40120` firewalled externally (SSH tunnel only) |
| P0-18 | Infrastructure | Baseline anti-exploit & server security hardening | Deployed (awaiting playtest) | FXServer hardening ConVars + `srp_security` | Rate limits, distance/type/duty checks, `srp_security_audit` DB |
| P0-19 | Infrastructure | Centralized economy & feature-flag config | Deployed (awaiting playtest) | `srp_config` (`balanced_community` default) | Reconciled with `qbx_core` (`$2500/$12500`, `15m` paycheck) |
| P0-20 | Infrastructure | Automated DB backups & verified restore drill | Deployed & Verified | `deploy/backup-db.sh` + `fivem-db-backup.timer` (`04:15 UTC`) | Restore drill passed (`59/59` tables verified in scratch DB) |
| P0-21 | World Sync | Weather, time, IPL interiors & NPC density control | Deployed (awaiting playtest) | `Renewed-Weathersync`, `bob74_ipl`, `qbx_density`, `qbx_smallresources` | `GlobalState.weather` synced with `/season` |

---

## Tier P1 — Core Retention, Social & Competitive Parity (`27 / 27` rows deployed)

| ID | Category | Feature | Impl. Status | Live Resource / Implementation | Notes / Verification |
| --- | --- | --- | --- | --- | --- |
| P1-01 | Character & Identity | Emotes, shared animations, props & walk styles | Deployed (awaiting playtest) | `scully_emotemenu` | Live on VPS |
| P1-02 | Housing & Lifestyle | Rental apartments & purchasable homes w/ stashes | Deployed (awaiting playtest) | `qbx_properties` (6 IPL apartments + houses) | FK-ordered SQL tables (`property`, `decorations`, `property_garages`) |
| P1-03 | Housing & Lifestyle | Furniture placement & decoration | Deployed (awaiting playtest) | `qbx_properties` built-in `properties_decorations` catalog | Live on VPS |
| P1-04 | Housing & Lifestyle | Hotels / motels (starter low-cost housing) | Deployed (awaiting playtest) | `qbx_properties` starter apartment options + `qbx_spawn` Motels | 6 apartment interiors configured in `qbx_properties/config/shared.lua` |
| P1-05 | Housing & Lifestyle | Restaurants, food venues & nightclubs (social hubs) | Deployed (awaiting playtest) | `srp_venues` (`/venues`, `/invoice`) | 5 hubs (Burger Shot, Bean Machine, Tequi-la-la, Bahama Mamas, Legion Stage) |
| P1-06 | Legal Economy | Player-owned businesses (boss menu, payroll, billing) | Deployed (awaiting playtest) | `qbx_management` + `Renewed-Banking` + `srp_venues` `/invoice` | Mutual-consent billing routed to `Renewed-Banking` society accounts |
| P1-07 | Legal Economy | Expanded gathering/trade jobs | Deployed (awaiting playtest) | `qbx_diving`, `qbx_vineyard`, `qbx_scrapyard`, `qbx_recyclejob` + `srp_activities` | Fishing `/fish`, Mining `/mine`, Farming `/harvest`, Hunting `/hunt`, Construction `/build` |
| P1-08 | Legal Economy | Multi-player group jobs (co-op bonus) | Deployed (awaiting playtest) | `srp_groups` (`/crew`) | 2–4 player crews; verified `1.25x` proximity bonus when within `120m` |
| P1-09 | Legal Economy | Skill-based progression / XP tiers | Deployed (awaiting playtest) | `srp_skills` (`/skills`) | 8 skills (Levels 1–10, capped `+2.5%/lvl` to prevent inflation) |
| P1-10 | Vehicles | Vehicle customization (cosmetic & performance) | Deployed (awaiting playtest) | `qbx_customs` | Live on VPS |
| P1-11 | Vehicles | Mechanic shops, realistic damage & towing | Deployed (awaiting playtest) | `qbx_mechanicjob`, `qbx_towjob`, `vehiclehandler`, `qbx_carwash` | `sv_filterRequestControl 2` fixed tow-control blocking |
| P1-12 | Vehicles | Player-to-player used vehicle sales | Deployed (awaiting playtest) | `qbx_vehiclesales` | Live on VPS |
| P1-13 | Vehicles | Street racing & track leaderboards | Deployed (awaiting playtest) | `qbx_lapraces` + `qbx_streetraces` | Live on VPS |
| P1-14 | Criminal Gameplay | Gangs, factions & family orgs | Deployed (awaiting playtest) | `qbx_core` gangs (`6` gangs) + `qbx_management` + `srp_families` | Boss roster/rank tools + consent-based households |
| P1-15 | Criminal Gameplay | Tiered robberies (stores, houses, armored trucks) | Deployed (awaiting playtest) | `qbx_storerobbery`, `qbx_houserobbery`, `qbx_truckrobbery` | Missing `markedbills` added to `ox_inventory` |
| P1-16 | Criminal Gameplay | Major heists (jewelry, banks) | Deployed (awaiting playtest) | `qbx_jewelery`, `qbx_bankrobbery`, `ultra-voltlab`, `mhacking`, `safecracker` | Live on VPS |
| P1-17 | Criminal Gameplay | Underground markets, pawnshop, crafting & drugs | Deployed (awaiting playtest) | `qbx_pawnshop`, `qbx_weed`, `qbx_drugs` + `srp_underworld` | Rotating scarcity-aware black market + 5 atomic crafting bench recipes; pawnshop items fixed |
| P1-18 | Criminal Gameplay | Vehicle boosting / chopping & criminal rep | Deployed (awaiting playtest) | `qbx_scrapyard` + `srp_underworld` (`/boost`) | D/C/B/A tiers unlocked via `criminal` XP, `knb_cad` LEO pings, server-spawned targets |
| P1-19 | Criminal Gameplay | Territory / turf contestation | Deployed (awaiting playtest) | `srp_underworld` (`/turfs`, `srp_turf_zones`) | 6 seeded zones, gang-only opt-in capture, 30-min anti-offline-wipe cooldown |
| P1-20 | Gov & EMS | Police/EMS MDT, warrants, records & dispatch UI | Deployed (awaiting playtest) | `knb_cad 0.9.2` (`F10`, `/cad`, `provide 'ps-dispatch'`) + `srp_dispatch_lite` fallback | `sasp` & `fire` added to `knb_cad`; `srp_dispatch_lite` yields cleanly |
| P1-21 | Gov & EMS | Evidence & investigations (casings, blood, GSR) | Deployed (awaiting playtest) | `qbx_police` built-in `evidence.lua`, `anpr.lua`, `camera.lua`, `heli.lua`, `tracker.lua` | Live on VPS |
| P1-22 | Gov & EMS | Court, DOJ & lawyer careers + news job | Deployed (awaiting playtest) | `qbx_core` (`judge`, `lawyer`, `reporter`) + `qbx_newsjob` + `srp_doj` (`/docket`) | Public filings, judge rulings & audited expungements |
| P1-23 | Gov & EMS | Fire department extension | Deployed (awaiting playtest) | `fire` job (`San Andreas Fire Rescue`, grades 0–3) in `qbx_core` + `knb_cad` `SAFR` | Wired to `ambulance` EMS type & CAD dispatch |
| P1-24 | Entertainment & Social | Community events & car meets tooling | Deployed (awaiting playtest) | `srp_leisure` (`/events`) | Live event blips, announcements, RSVP tracking, clean teardown |
| P1-25 | Infrastructure | Player reporting, ticket log & staff accountability | Deployed (awaiting playtest) | `srp_reports` (`/ticket`, `/tickets`) + `txAdmin` | Renamed from `/report` to avoid `qbx_adminmenu` collision |
| P1-26 | Infrastructure | Economy & retention telemetry dashboard | Deployed (awaiting playtest) | `srp_telemetry` (`srp_telemetry_summary`) | Async 24h faucet/sink & session duration SQL logger |
| P1-27 | Infrastructure | Performance monitoring script / alert workflow | Deployed & Verified | `/opt/fivem/health-check.sh` (`deploy/health-check.sh`) + `oxmysql` 200ms slow query log | Checks systemd, HTTP JSON, DB, backup age, RAM/disk, 1h journal errors |

---

## Tier P2 — Differentiators, Leisure & Validated Hypotheses (`10 / 10` rows)

| ID | Category | Feature | Impl. Status | Live Resource / Implementation | Notes / Verification |
| --- | --- | --- | --- | --- | --- |
| P2-01 | Entertainment & Social | Bowling | Deployed (awaiting playtest) | `srp_sports` (`/sports`, offline HTML5 Canvas) | 10-frame official strike/spare scoring + DB leaderboard (2 alleys) |
| P2-02 | Entertainment & Social | Pool / billiards | Deployed (awaiting playtest) | `srp_sports` (`/sports`, zero leaked `rcore_pool`) | 2D physics cue/rebound/pocket 8-ball + DB leaderboard (3 bars/clubs) |
| P2-03 | Entertainment & Social | Golf, basketball & tennis | Deployed (awaiting playtest) | `srp_sports` (`/sports`, offline HTML5 Canvas) | 9-hole Stableford golf, 45s 3-pt shootout, rally tennis + leaderboards |
| P2-04 | Entertainment & Social | Arcade cabinets & minigames | Deployed (awaiting playtest) | `srp_leisure` (`/arcade`, offline HTML5/JS NUI) | 3 games (Neon Snake, Reflex Target, Memory Flash) + paid session guard |
| P2-05 | Entertainment & Social | Nightclubs & live DJ booths | Deployed (awaiting playtest) | `xsound` (`MIT`) + `srp_venues` DJ booths + `/streamer` mute | Strict `https://` URL check, clamped volume, 3D range-scoped audio |
| P2-06 | Entertainment & Social | Recording studios & player-driven music industry | Deployed (awaiting playtest) | `srp_venues` (`/charts`, Record A Studios) | Demo tapes, Top 20 charts, online & **offline `pending_royalties`** atomic claims |
| P2-07 | Housing & Lifestyle | Relationship / family system | Deployed (awaiting playtest) | `srp_families` (`/family`) | Mutual-consent invites, relationship tags, shared noticeboard, clean disband |
| P2-08 | Core Hypothesis | Positive civic behavior & hidden opportunities | Deployed (awaiting playtest) | `srp_civic_rep` (`/civic`, `/commend`) | Toggleable via `srp_flag_civicReputation`; capped at 3 tax rebates/day |
| P2-09 | Entertainment & Social | Seasonal events & limited-time activities | Deployed (awaiting playtest) | `srp_leisure` (`/season`, `/seasonal`) + `qbx_fireworks` | Weather sync via `Renewed-Weathersync` + 5-spot scavenger hunt |
| P2-10 | Housing & Lifestyle | Richer property customization & extra business MLOs | Base Deployed (tier-scoped) | `bob74_ipl` + `pillbox` MLO + `qbx_properties` furniture | Extra curated free MLO packs can be added post-playtest after VRAM/portal audit |

---

## Upstream License Transparency Notes
All **21** custom `srp_*` modules (`17` baseline + `4` expansion) are original **`GPL-3.0-or-later`** code; `knb_cad` is `GPL-3.0-or-later`; `xsound` is `MIT`. Certain pinned upstream Qbox ecosystem dependencies carry non-commercial or copyleft licenses (`Renewed-Banking`: `CC BY-NC-SA 4.0`; `ultra-voltlab`: `CC-NC`; `pillbox`: `NFRL`; `screencapture`: `AGPL-3.0`; plus 7 upstream Qbox/Cfx repos without a bundled `LICENSE` file). Do not monetize restricted components without replacing them first.

---

## 73-Item Tracker Rollup (Matches Companion ChatGPT Tracker)

| Category | Items | P0 | P1 | P2 | Deployed & Server-Verified | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Character & identity | 6 | 5 | 1 | 0 | 5 / 6 | Streamed EUP excluded on free Cfx.re tier (stock `mp_freemode` active) |
| Technology & communication | 7 | 7 | 0 | 0 | 7 / 7 | Voice, radio, NPWD phone, banking, inventory/mail/garage apps |
| Vehicles | 8 | 4 | 4 | 0 | 8 / 8 | Dealership, garages, rentals, customs, mechanic, towing, sales, racing |
| Housing & lifestyle | 8 | 0 | 6 | 2 | 7 / 8 | Optional extra custom third-party MLO packs deferred post-playtest |
| Legal economy | 9 | 3 | 6 | 0 | 9 / 9 | Starter jobs, businesses, `/invoice`, 5 gathering activities, crews, skills |
| Criminal gameplay | 9 | 1 | 8 | 0 | 9 / 9 | Gangs, robberies, heists, drugs, black market, crafting, boosting, turfs |
| Government & emergency services | 7 | 2 | 5 | 0 | 7 / 7 | Police, EMS, Fire (`SAFR`), `knb_cad`, evidence, DOJ `/docket`, news |
| Entertainment & social life | 11 | 0 | 2 | 9 | 11 / 11 | Venues, DJ booths, studio/charts, arcade, 5 sports, events, seasonal pack |
| Server infrastructure | 8 | 4 | 4 | 0 | 8 / 8 | txAdmin, hardening, `srp_config`, `srp_security`, `/ticket`, telemetry, backups, health-check |
| **Total** | **73** | **26** | **36** | **11** | **71 / 73** | All in-scope free-tier features live; awaiting first GTA V client playtest |

---

## Tier P3 — Ultimate City Expansion (`expansion/ultimate-city-v1`, All Flags Default `false`)

| Workstream | Feature Area | Classification | Status | Resource / Command(s) | Feature Flag | Notes / License Decision |
| :---: | :--- | :---: | :--- | :--- | :--- | :--- |
| **A** | Legal motorsport league, car clubs, sponsorships & OneSync-verified time trials (3 tracks) | `NEW` | Staged (boot-verified, flag OFF, awaiting playtest) | `srp_motorsports` (`/league`) | `motorsportLeaguesEnabled` | Original `GPL-3.0-or-later`; bank cash only (no racing crypto); derives class from `qbx_core:GetVehiclesByHash`, detects swap/on-foot/teleport, lazy Race Marshal NPC & glowing drive-through gates. `qbx_lapraces` & `qbx_streetraces` preserved. |
| **A (opt)** | `Coffeelot/cw-racingapp` `v6.2.11` (`b3cc5dd4`) + `cw-performance` `v3.0` (`9f32d7ff`) | `REPLACE` | Isolated staging ready (`G1`, port `30126`, awaiting live playtest) | `.\scripts\staging-start.ps1 -Mode racing-cw` | — | `GPL-3.0` (SHA-256 verified); crypto OFF (`bank` payouts), `LMENU` unbound, `@ox_lib/init.lua` & `ox_inventory:AddItem` patched in `.local/staging/racing-candidate/`; `104/104` boot pass w/ `9` curated tracks in separate `srp_staging_racing` DB. Qbox race scripts preserved. |
| **B+D** | Player-owned business supply chain & freight logistics | `NEW` | Staged (boot-verified, flag OFF in prod, ON in staging) | `srp_commerce` (`/commerce`, `/freight`) | `commerceSupplyChainEnabled` | Persisted `treasury_mode` (fail-closed on banking outage; audited `MigrateBusinessTreasury`), intent-before-call WAL escalating all `14` ambiguous `*_ing` states to `needs_review`, atomic `MySQL.transaction.await` DB batches, `srp_commerce_pending_refunds` (`claiming` lock), recovery/active-tx mutual exclusion, lazy NPCs/pallets, crate carry anim, kitchen skillCheck, roster/payroll & branding UI. `murderface-shops` (G2) & `XS-Trucking` deferred. |
| **C** | Rotating daily/weekly civilian challenges, Lv.3/6/9 gear tiers & lazy NPCs | `EXTEND` | Staged (boot-verified, flag OFF, awaiting playtest) | `srp_activities` (`/activities`) | `civilianExpansionEnabled` | Lazy Outfitter & Market Buyer NPCs, gather/rare/miss/sale SFX, challenge progress bars. `baasha-jobs` deferred (no-redistribution custom license). |
| **E** | Underwater salvage, clue trails, interactive metal detecting & relic codex | `NEW` | Staged (boot-verified, flag OFF, awaiting playtest) | `srp_exploration` (`/explore`, `/detect`) | `explorationEnabled` | Lazy sunken salvage crates, hot/cold audio-ping `w_am_digiscanner` sweep + shimmer dig, golden clue-trail radius zones + satchels, single-use tokens + `120 m/s` anti-teleport check. `tnMetalDetector` rejected. |
| **F** | Artist profiles, fame tiers/awards, labels, immutable `10,000 bps` splits & concerts | `EXTEND` | Staged (boot-verified, flag OFF, awaiting playtest) | `srp_venues` (`/label`, `/concert`) | `musicIndustryExpansionEnabled` | Studio mastering `lib.skillCheck` (`$0` lost on miss), in-menu 100% split-sheet dialog, flag-gated stage/studio targets, `xsound` DJ sync + `/streamer` mute mode + unique daily listener dedup. |
| **G** | Honest score validation tiers, bowling/golf deterministic replay & bound tournaments | `EXTEND` | Staged (boot-verified, flag OFF, hardening active) | `srp_sports` (`/tourney`) & `srp_leisure` | `competitiveTournamentsEnabled`, `paidTournamentsEnabled` | Drops misleading `verified = true`; adds USBC bowling & Stableford golf server replay; binds tournament attempts to `(cid, tid, window, token, submitted)`; gates buy-ins (`bowling`/`golf` only) behind `paidTournamentsEnabled = false`. **`doxdk/kl_pool` permanently rejected (G3; no free unobfuscated OSS 3D pool replacement).** |
| **H** | 3-stage branching syndicate contracts, weekly gang objectives & LEO proxy fix | `EXTEND` | Staged (boot-verified, flag OFF, proxy fix active) | `srp_underworld` (`/contracts`) | `underworldExpansionEnabled` | Stage 2 `quiet` (CAD priority `3`) vs `fast` (priority `1`), lazy Underground Contact NPC & heist-bag props; max **1** `knb_cad` alert; zero weapons/ammo generated. |
| **J** | Equipment/calendar-aware read-only City Pulse discovery | `NEW` (reconciled PR #1) | Staged (boot-verified, flag OFF, awaiting playtest) | `srp_city_pulse` (`/citypulse`, `/pulse`) + `/guide` + `qbx_radialmenu` | `cityPulseEnabled` | Reconciled PR #1 (`a31a1d1`) onto `srp_config` & `srp_security`; `ox_inventory:Search` tool tags, live & scheduled event counts, direct GPS waypoints, dynamic radial-menu option, `$0` browse reward. |
| **K** | Unified scheduled calendar, plaza kiosk, 3-stage City Cup & reversible weather drills | `EXTEND` | Staged (boot-verified, flag OFF, seasonal fix active) | `srp_leisure` (`/calendar`) | `scheduledEventsEnabled` | Legion Square Plaza Event Board `ox_target` kiosk, per-stage City Cup GPS buttons, `GetScheduledEventCount()`, restores `GlobalState.weather` on end & `onResourceStop`, atomic seasonal claims. |
| **L** | Diverse-action civic certifications, City Hall desk & weekly career grants | `EXTEND` | Staged (boot-verified, flag OFF, awaiting playtest) | `srp_civic_rep` (`/certs`) | `civicOpportunitiesEnabled` | Anti-farming distinct action log, progress bars, flag-gated City Hall Training & Certifications Desk `ox_target` zone, exports `HasCertification` to `srp_commerce`, `srp_venues`, `srp_exploration`. |
