# Feature-Parity Matrix & Competitive Backlog

**Status:** Draft v1 (Planning baseline — `0 / 73` implemented) — Ready for ChatGPT review  
**Date:** 2026-12-06  
**Policy:** Free open-source resources and original code **only**. Zero paid scripts without approval. Strictly no leaked/pirated assets.

> **Evidence caveat:** Server population (RPLookout 7-day averages, Nov 27–Dec 4 2026) and public resource names (`rpbase.org`) are **signals of prevalence**, not proof of feature-level player enjoyment or functioning gameplay. All confidence ratings distinguish verified official docs/features from inferred resource lists and qualitative Reddit threads.

## Source Key
- **S1 — RPLookout Top Servers (Nov 27–Dec 4, 2026):** https://rplookout.com/guides/top-fivem-servers-this-week *(District 99: 702, The 305: 546, The Land LA: 476, Grand RP US1: 467, The Islands: 367, City of Love: 337, The Parks: 244, Concrete RP: 202, HighLife RP: 148, NoPixel Public Green: 126; excl. PvP arenas)*
- **S2 — The 305 Cfx.re Listing:** https://forum.cfx.re/t/welcome-to-the-305/5420884
- **S3 — The 305 Public Resource List (`rpbase.org`):** https://rpbase.org/stats/servers/m44dlaa *(resource names are clues, not proof)*
- **S4 — Prodigy 4.0 Official Site:** https://prodigyrp.net/
- **S5 — Reddit Player Feedback (`r/FiveMServers`):**
  - https://www.reddit.com/r/FiveMServers/comments/1xuj6ex/genuinely_good_servers/
  - https://www.reddit.com/r/FiveMServers/comments/1y2rxty/looking_for_a_new_home/
- **S6 — Official Qbox `txAdminRecipe` (verified 2026-12-06):** https://github.com/Qbox-project/txAdminRecipe
- **S7 — Initial Project Brief (Jetpost `molcqmnidi`):** Treat as configurable hypotheses to validate via playtesting & retention.

## Status Key
- `Planned` — Scoped, not yet deployed
- `In Recipe` — Bundled in official Qbox recipe (`qbox.yaml` / `qbox-lean.yaml`), awaiting Phase 1 install
- `Needs Eval` — Candidate OSS script exists; must verify Qbox compatibility & license before adopting
- `Custom Build` — Requires original modular resource under `resources/[custom]/`
- `Deferred` — Hypothesis held for Phase 4 pending playtest/community evidence

## Default Performance Budget Column Key
Format: `Client idle ms / Server idle ms` (measured via `resmon`). Active transient spikes must remain `<= 0.15 ms` client / `<= 0.50 ms` server.

---

## Tier P0 — Playable Core Foundation (Must-Have Before Any Public Playtest)

| ID | Category | Feature | Source | Confidence | Impl. Status | Dependencies | Free OSS / Original Alternative | Acceptance Test | Perf Budget (C / S) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0-01 | Character & Identity | Multi-character slot selection & creation | S1, S6 | High | In Recipe | `qbx_core`, `oxmysql`, `ox_lib` | `qbx_core` multicharacter + `qbx_spawn` | Create 2 chars, switch, relog; DB persists both cleanly with isolated cash/inventory | `0.00 / 0.01` |
| P0-02 | Character & Identity | Character customization, barbers & tattoos | S2, S3, S6 | High | In Recipe | `ox_lib`, `oxmysql`, `qbx_core` | `illenium-appearance` | Customize face/hair/clothing/tattoo; reconnect restores exact appearance | `0.01 / 0.01` |
| P0-03 | Character & Identity | Base clothing & saved police/EMS outfits *(streamed EUP excluded from free tier)* | S3, S5, Cfx tiers | High | In Recipe | `illenium-appearance` | Base GTA V `mp_freemode` catalog + saved job outfits (streamed EUP requires Element Club Argentum+; Legacy `<=10` slot dev exception only) | Clothing shop & saved police/EMS uniforms load cleanly without invisible limbs | `0.00 / 0.00` |
| P0-04 | Character & Identity | Character ID / licenses | S6 | High | In Recipe | `qbx_core`, `ox_inventory`, `MugShotBase64` | `qbx_idcard` + `qbx_cityhall` | Issue ID & driver's license; show to nearby player; correct name/DOB/photo displayed | `0.00 / 0.01` |
| P0-05 | Onboarding | Beginner tutorial, welcome guide & keybind overlay | S5 | High | Custom Build | `ox_lib`, `qbx_core` | `srp_onboarding` (original) | New character receives skippable 5-step guided flow (ID, phone, job, ATM, garage) | `0.01 / 0.01` |
| P0-06 | Tech & Comms | Proximity voice chat (Mumble) + whisper/normal/shout | S1, S6 | High | In Recipe | FXServer OneSync, `ox_lib` | `pma-voice` | 2 clients confirm voice range modes & falloff; zero stuck audio after relog | `0.02 / 0.02` |
| P0-07 | Tech & Comms | Encrypted job/faction radio | S6 | High | In Recipe | `pma-voice`, `ox_inventory` | `mm_radio` (`qbox.yaml`) or `qbx_radio` (`qbox-lean.yaml`) | Police/EMS restricted channels reject civilian join; clear TX/RX on shared freq | `0.01 / 0.01` |
| P0-08 | Tech & Comms | Interactive smartphone (calls, SMS, contacts, camera, social, GPS) | S3, S6 | High | In Recipe | `oxmysql`, `pma-voice`, `screencapture`, load order `qbx_core`/`ox_inventory` -> `qbx_npwd` -> `npwd` | `npwd` **`3.16.0`** (pinned) + `qbx_npwd` + `npwd_qbx_mail` + `npwd_qbx_garages` | 2 chars exchange SMS & call, reconnect, verify number ownership & message history persist | `0.02 / 0.03` |
| P0-09 | Tech & Comms | Banking & business finance app / UI | S3, S6 | High | In Recipe | `qbx_core`, `oxmysql`, `ox_target` | `Renewed-Banking` (+ NPWD integration check) | Deposit, withdraw, transfer to another player; society account visible to boss only | `0.01 / 0.02` |
| P0-10 | Core Systems | Slot/weight inventory, stashes, shops, weapons & crafting base | S3, S6 | High | In Recipe | `ox_lib`, `oxmysql`, `qbx_invimages` | `ox_inventory` | Move/drop/use/give item, open trunk/stash, buy shop item; anti-dupe under rapid clicks | `0.02 / 0.04` |
| P0-11 | Core Systems | Interaction / targeting, doors & HUD | S6 | High | In Recipe | `ox_lib`, `qbx_core` | `ox_target`, `ox_doorlock`, `qbx_hud`, `qbx_radialmenu`, `qbx_chat_theme` | Target doors/NPCs/vehicles accurately; HUD reflects hunger/thirst/stress/voice/speed | `0.03 / 0.02` |
| P0-12 | Legal Economy | Starter legal jobs (3 solo + co-op-ready loops) | S4, S5, S6 | High | In Recipe | `qbx_core`, `ox_target`, `srp_config` | **`qbx_truckerjob`**, **`qbx_garbagejob`**, **`qbx_taxijob`** (`1.00x` solo; `1.25x` trial on eligible co-op completions) | Complete full route solo & co-op; payout matches `srp_config` multiplier; reconnect cancels safely | `0.01 / 0.02` |
| P0-13 | Vehicles | Car dealerships, ownership, keys & fuel | S3, S6 | High | In Recipe | `qbx_vehicles`, `oxmysql`, `ox_lib` | `qbx_vehicleshop`, `qbx_vehiclekeys`, `ox_fuel`, `qbx_seatbelt` | Purchase vehicle, lock/unlock, share keys, refuel at pump; owned plate persists in DB | `0.02 / 0.02` |
| P0-14 | Vehicles | Garages, impound lots & vehicle rentals | S3, S6 | High | In Recipe | `qbx_vehicles`, `ox_lib` | `qbx_garages` + lightweight rental config (`srp_rentals` or `qbx_smallresources`) | Store/retrieve damaged car preserving damage/fuel; impound requires fee/police release | `0.01 / 0.02` |
| P0-15 | Gov & EMS | Police department core loop | S1, S6 | High | In Recipe | `qbx_core`, `ox_inventory`, `ox_doorlock` | `qbx_police` + `xt-prison` | Clock on duty, cuff/escort/search, fine, jail sentence persists across relog | `0.02 / 0.02` |
| P0-16 | Gov & EMS | EMS, hospital interior & medical injury system | S1, S6 | High | In Recipe | `qbx_core`, `ox_inventory` | `qbx_ambulancejob`, `qbx_medical`, `pillbox` MLO | Downed state triggers timer; EMS treat/revive/heal + NPC check-in works when 0 EMS online | `0.02 / 0.02` |
| P0-17 | Infrastructure | Admin panel, moderation & txAdmin controls | S5, S6 | High | In Recipe | FXServer `txAdmin 8.1.2`, `ox_lib` | `txAdmin` + `qbx_adminmenu` + ACE permissions | Non-admin blocked from all admin commands; kick/ban/revive/noclip logged with actor ID | `0.01 / 0.01` |
| P0-18 | Infrastructure | Baseline anti-exploit & server security hardening | S5, S6 | High | Custom Build | FXServer convars, `qbx_core` | Native FXServer convars + `srp_security` (rate limits, payload/distance checks, audit log) | Spoofed client payout event rejected, rate-limited & logged; ScriptHook blocked | `0.00 / 0.02` |
| P0-19 | Infrastructure | Centralized economy & feature-flag config | S5, S7 | High | Custom Build | `ox_lib`, `qbx_core` | `srp_config` (profiles: `balanced_community`, `pressure_economy`, `casual_social`) | Switching `activeProfile` updates payouts/prices cleanly without code edits | `0.00 / 0.00` |
| P0-20 | Infrastructure | Automated DB backups & health monitoring | S6, S7 | High | Planned | MariaDB `12.3.4`, `systemd`/cron | `deploy/backup-db.sh` + txAdmin stats | Backup produces valid `.sql.gz`; restore test succeeds into scratch DB | `0.00 / 0.00` |
| P0-21 | World Sync | Weather, time, IPL interiors & NPC density control | S6 | High | In Recipe | `qbx_core` | `Renewed-Weathersync`, `bob74_ipl`, `qbx_density`, `qbx_smallresources` | Weather/time synced across 2 clients; balanced traffic without empty city or FPS tank | `0.01 / 0.01` |

**P0 Total Budget Target:** `<= 0.30–0.80 ms` idle client (well under `1.00 ms` cap).

---

## Tier P1 — Core Retention, Social & Competitive Parity

| ID | Category | Feature | Source | Confidence | Impl. Status | Dependencies | Free OSS / Original Alternative | Acceptance Test | Perf Budget (C / S) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1-01 | Character & Identity | Emotes, shared animations, props & walk styles | S2, S5, S6 | High | In Recipe | `ox_lib` | `scully_emotemenu` | Play solo/shared emote, bind hotkey, persist walk style; no stuck props on cancel | `0.01 / 0.01` |
| P1-02 | Housing & Lifestyle | Rental apartments & purchasable homes w/ stashes | S3, S6 | High | In Recipe | `qbx_core`, `ox_inventory`, `ox_target` | `qbx_properties` (or evaluate `ps-housing` Qbox fork) | Rent/buy property, enter instance, share keys, store items; routing bucket isolates players | `0.01 / 0.02` |
| P1-03 | Housing & Lifestyle | Furniture placement & decoration | S3 | Medium | Needs Eval | `qbx_properties` / housing choice, `ox_lib` | `qbx_properties` + OSS furniture addon / `ps-housing` fork / original `ox_lib` gizmo tool | Place, rotate, delete, persist furniture inside owned property; blocked outside property | `0.01 / 0.01` |
| P1-04 | Housing & Lifestyle | Hotels / motels (starter low-cost housing) | S3, S5 | Medium | Planned | `qbx_properties` | `qbx_properties` motel rooms (free/low weekly rent) | Every new player can rent an affordable starter room with personal stash & wardrobe | `0.00 / 0.01` |
| P1-05 | Housing & Lifestyle | Restaurants, food venues & nightclubs (social hubs) | S2, S5 | High | Planned | `qbx_management`, `ox_inventory`, `ox_target` | Config-driven venue system (`srp_venues`) + free/open licensed MLOs | Staff clock in, craft menu items, ring up customers via register; food buffs work | `0.01 / 0.02` |
| P1-06 | Legal Economy | Player-owned businesses (boss menu, payroll, billing) | S2, S4, S6 | High | In Recipe | `qbx_core`, `Renewed-Banking` | `qbx_management` + `Renewed-Banking` society accounts | Hire/fire/promote, adjust grades, pay invoice to society bank; unauthorized blocked | `0.01 / 0.01` |
| P1-07 | Legal Economy | Expanded gathering/trade jobs (fishing, mining, farming, hunting, construction) | S3, S4, S5 | High | Needs Eval | `ox_lib`, `ox_target`, `ox_inventory` | `qbx_diving`, `qbx_vineyard`, `qbx_scrapyard` + audited free `ox_lib` scripts or original modular `srp_jobs` | Each job works solo and with group bonus; anti-macro cooldowns enforced server-side | `0.02 / 0.02` |
| P1-08 | Legal Economy | Multi-player group jobs (co-op bonus) | S5 | High | Custom Build | `ox_lib`, `qbx_core`, `srp_config` | `srp_groups` (party lobby + `1.25x` shared payout bonus; or evaluate `Renewed` group utils) | 2–4 players form crew, complete shared delivery/garbage/salvage task, receive split + bonus | `0.01 / 0.02` |
| P1-09 | Legal Economy | Skill-based progression / XP tiers | S4, S5 | Medium | Custom Build | `oxmysql`, `ox_lib`, `srp_config` | `srp_skills` (DB-backed XP curve per legal/illegal trade; non-pay-to-win) | Completing tasks grants XP, levels unlock efficiency/contracts; caps prevent runaway inflation | `0.00 / 0.01` |
| P1-10 | Vehicles | Vehicle customization (cosmetic & performance) | S3, S6 | High | In Recipe | `qbx_vehicles`, `ox_lib` | `qbx_customs` | Apply mods, verify cost charged to player/society, persist mod props after garage cycle | `0.01 / 0.01` |
| P1-11 | Vehicles | Mechanic shops, realistic damage & towing | S3, S6 | High | In Recipe | `ox_inventory`, `ox_target` | `qbx_mechanicjob`, `qbx_towjob`, `vehiclehandler`, `qbx_carwash` | Engine/body damage requires repair kit or mechanic bay; NPC repair available if 0 mechanics | `0.02 / 0.01` |
| P1-12 | Vehicles | Player-to-player used vehicle sales | S6 | Medium | In Recipe | `qbx_vehicles`, `Renewed-Banking` | `qbx_vehiclesales` | List car, buyer purchases, DB ownership transfers atomically without duplication | `0.01 / 0.01` |
| P1-13 | Vehicles | Street racing & track leaderboards | S4, S6 | High | In Recipe | `ox_lib`, `oxmysql` | `qbx_lapraces` / `qbx_streetraces` (or evaluate `cw-racingapp` OSS) | Create track, host race with optional buy-in, record checkpoints & accurate finish order | `0.01 / 0.02` |
| P1-14 | Criminal Gameplay | Gangs, factions & family orgs | S2, S6 | High | In Recipe | `qbx_core`, `qbx_management` | `qbx_core` gangs + `qbx_management` + stash/garage gates | Boss manages roster & ranks; gang stash rejects non-members | `0.00 / 0.01` |
| P1-15 | Criminal Gameplay | Tiered robberies (stores, houses, armored trucks) | S4, S6 | High | In Recipe | `ox_inventory`, `safecracker`, `mhacking` | `qbx_storerobbery`, `qbx_houserobbery`, `qbx_truckrobbery` | Police minimum & cooldown enforced; alert dispatched; reward respects `srp_config` | `0.01 / 0.02` |
| P1-16 | Criminal Gameplay | Major heists (jewelry, banks) | S4, S6 | High | In Recipe | `ox_doorlock`, `ultra-voltlab`, `mhacking` | `qbx_jewelery`, `qbx_bankrobbery` | Multi-stage minigame, police notification, loot cap, anti-retrigger server lock | `0.01 / 0.02` |
| P1-17 | Criminal Gameplay | Underground markets, pawnshop, crafting & drugs | S6 | Medium | In Recipe | `ox_inventory`, `ox_target` | `qbx_pawnshop`, `qbx_weed`, `qbx_drugs`, `ox_inventory` crafting benches | Rotating/gated black market respects `weaponScarcity` setting; crafting consumes exact inputs | `0.01 / 0.02` |
| P1-18 | Criminal Gameplay | Vehicle boosting / chopping & criminal rep | S4, S6 | Medium | Needs Eval | `qbx_vehiclekeys`, `srp_skills` | `qbx_scrapyard` + audited OSS boosting script or custom `srp_boosting` | Accept contract, locate target car, evade tracker ping, turn in for rep + reward | `0.01 / 0.02` |
| P1-19 | Criminal Gameplay | Territory / turf contestation | S2 | Low | Needs Eval | `qbx_core` gangs, `ox_lib` zones | Lightweight original `srp_turfs` (influence zones, opt-in gang timers to avoid RDM) | Influence shifts via timed activities; prevents offline wipe spam | `0.01 / 0.01` |
| P1-20 | Gov & EMS | Police/EMS MDT, warrants, records & dispatch UI | S1, S5 | High | Needs Eval | `qbx_core`, `ox_lib`, `oxmysql` *(disposable DB for trial!)* | Primary trial: **`KNB_CAD 0.9.2`** (`d8421cf`, `GPL-3.0-or-later`, `ps-dispatch`-compat — run **alone**; SQL drops CAD tables!). Fallback: `bub-mdt` (`GPL-3.0`). *`ps-mdt` avoided (`CC BY-NC-SA 4.0`).* | 1 civilian call reaches on-duty responders once; civilian blocked from officer records; saved report survives restart | `0.02 / 0.03` |
| P1-21 | Gov & EMS | Evidence & investigations (casings, blood, GSR) | S1 | Medium | Needs Eval | `qbx_police`, `ox_inventory` | `qbx_police` built-in evidence (or evaluate `r14-evidence` / OSS `ox` evidence) | Firing weapon drops serialized casing; swab/bag matches weapon serial in MDT | `0.02 / 0.02` |
| P1-22 | Gov & EMS | Court, DOJ & lawyer careers + news job | S1, S6 | Medium | Planned | `qbx_core`, `qbx_management`, `qbx_newsjob` | `qbx_core` job roles (judge/prosecutor/lawyer) + `qbx_newsjob` + docket tool | Lawyer accesses client billing/court schedule; judge clears/expunges records with audit log | `0.00 / 0.01` |
| P1-23 | Gov & EMS | Fire department extension | ChatGPT tracker | Low | Planned | `qbx_ambulancejob` | Sub-division / role in EMS first; expand only if player headcount supports it | Fire role equips hose/extinguisher & receives dispatch calls | `0.00 / 0.01` |
| P1-24 | Entertainment & Social | Community events & car meets tooling | S2, S5 | High | Custom Build | `ox_lib`, `qbx_adminmenu` | `srp_events` (staff/player event blips, announcements, safe-zone toggle, RSVP) | Staff publishes event blip + phone alert; clean teardown removes props/blips | `0.00 / 0.01` |
| P1-25 | Infrastructure | Player reporting, ticket log & staff accountability | S5 | High | Planned | `ox_lib`, `oxmysql`, Discord webhook (opt.) | `txAdmin` + `srp_reports` (in-game `/report` w/ DB audit trail) | Player files report, staff claims/closes with reason; transparent audit log counters "unfair staff" | `0.00 / 0.01` |
| P1-26 | Infrastructure | Economy & retention telemetry dashboard | S5, S7 | High | Custom Build | `oxmysql`, `qbx_core` | `srp_telemetry` (faucets, sinks, job counts, D1/D7 return rate, avg session) | Hourly SQL summary query shows net currency change per source without impacting tick rate | `0.00 / 0.01` |
| P1-27 | Infrastructure | Performance monitoring script / alert workflow | S5 | High | Planned | FXServer profiler, `oxmysql` | `txAdmin` Live Console + `oxmysql` slow query warning + documented profiling runbook | Profiling script detects hitch >200ms and logs offending resource + query | `0.00 / 0.00` |

---

## Tier P2 — Differentiators, Leisure & Validated Hypotheses

| ID | Category | Feature | Source | Confidence | Impl. Status | Dependencies | Free OSS / Original Alternative | Acceptance Test | Perf Budget (C / S) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P2-01 | Entertainment & Social | Bowling | S3 | Low *(resource hint)* | Needs Eval | `ox_target`, `ox_lib` | Audited free OSS bowling script or defer until core stable | 2–4 players complete 10-frame game with synced pins & score | `0.01 / 0.01` |
| P2-02 | Entertainment & Social | Pool / billiards | S3 | Low | Needs Eval | `ox_target`, `ox_lib` | Free OSS pool table script (verify license — avoid leaked `rcore_pool`!) | 2 players finish rack with synced cue ball physics | `0.01 / 0.01` |
| P2-03 | Entertainment & Social | Golf, basketball & tennis | S3 | Low *(resource hint)* | Needs Eval | `ox_lib` | Native GTA V / free OSS sport minigames | Match starts, tracks score, cleans up entities on disconnect | `0.01 / 0.01` |
| P2-04 | Entertainment & Social | Arcade cabinets & minigames | S3 | Low *(resource hint)* | Needs Eval | `ox_target`, NUI | Free OSS NUI arcade games (lightweight local HTML/JS, zero external DRM) | Coin/fee deducted, game runs in NUI, high score saved to DB | `0.00 / 0.00` |
| P2-05 | Entertainment & Social | Nightclubs & live DJ booths | S2, S3 | Medium | Needs Eval | `xsound` / `mana_audio`, `ox_target` | `xsound` (OSS) + original `srp_dj` booth controller w/ volume/distance cap | DJ plays stream scoped to venue zone; nearby players toggle mute (`streamer mode`) | `0.02 / 0.01` |
| P2-06 | Entertainment & Social | Recording studios & **player-driven music industry** *(hypothesis)* | S3, S7 | Low–Med | Deferred | `qbx_management`, `Renewed-Banking`, `srp_dj`, `npwd` | Original `srp_music` (studios, labels, track catalog, royalty splits, weekly charts, concerts) | Artist creates track, assigns label split, ticket/play royalties auto-distribute accurately | `0.01 / 0.02` |
| P2-07 | Housing & Lifestyle | Relationship / family system | S2 | Medium | Deferred | `qbx_core`, `oxmysql` | Original `srp_families` (shared surname/contacts, opt-in shared property/vehicle keys) | Mutual consent required; clean breakup revokes shared keys | `0.00 / 0.00` |
| P2-08 | Core Hypothesis | Positive civic behavior & hidden opportunities *(hypothesis)* | S7 | Low *(hypothesis)* | Deferred | `srp_config`, `srp_skills`, `oxmysql` | Original `srp_civic_rep` (subtle non-grindy unlocks: lower loan rates, rare legal contracts, commendations) | Positive civic actions increment hidden score within `srp_config` toggle; zero forced grind | `0.00 / 0.01` |
| P2-09 | Entertainment & Social | Seasonal events & limited-time activities | S2, S4 | Medium | Deferred | `srp_events`, `Renewed-Weathersync` | Modular event packs (snow/fireworks via `qbx_fireworks`, holiday scavenger hunts) | Toggle event pack on/off with single `server.cfg` line; zero orphan DB tables | `0.00 / 0.01` |
| P2-10 | Housing & Lifestyle | Richer property customization & business interiors | S2, S3 | Medium | Deferred | Housing system, free MLO audit | Curated free licensed MLOs (strict VRAM/portal audit) | Interior loads with proper audio occlusion, zero falling-through-floor, FPS drop `< 10%` | `0.01 / 0.00` |

---

## Anti-Patterns Explicitly Excluded (from Reddit Feedback `S5`)
- **Pay-to-win perks:** No paid priority weapons, gang packages, unraidable bases, or economy currency sales.
- **Crime-only gameplay loop:** Maintain at least 1:1 depth across legal/social careers and criminal activities.
- **Excessive solo grind:** Reward group cooperation (`groupJobBonusMultiplier = 1.25x`) and RP interaction over repetitive AFK loops.
- **Broken script bloat:** Every third-party script must have an explicit verified license, active repo/maintenance check, Qbox compatibility test, and `resmon` pass before merging into production.
- **Opaque/unfair staff:** Log all admin actions (spawn, heal, teleport, money, kick, ban) and player report resolutions in persistent audit trails.

---

## 73-Item Tracker Rollup (Matches Companion ChatGPT Tracker)
| Category | Items | P0 | P1 | P2 | Implemented |
| --- | ---: | ---: | ---: | ---: | ---: |
| Character & identity | 6 | 5 | 1 | 0 | 0 / 6 |
| Technology & communication | 7 | 7 | 0 | 0 | 0 / 7 |
| Vehicles | 8 | 4 | 4 | 0 | 0 / 8 |
| Housing & lifestyle | 8 | 0 | 6 | 2 | 0 / 8 |
| Legal economy | 9 | 3 | 6 | 0 | 0 / 9 |
| Criminal gameplay | 9 | 1 | 8 | 0 | 0 / 9 |
| Government & emergency services | 7 | 2 | 5 | 0 | 0 / 7 |
| Entertainment & social life | 11 | 0 | 2 | 9 | 0 / 11 |
| Server infrastructure | 8 | 4 | 4 | 0 | 0 / 8 |
| **Total** | **73** | **26** | **36** | **11** | **0 / 73** |
