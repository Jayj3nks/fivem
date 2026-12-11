# Ultimate City Experience — competitive expansion package
Date: 2026-12-10 | Baseline: 5da04ff7d8c406abea463577f20c075cbca23ad6
Status: design + experimental City Pulse resource; not live, not a claim of completed feature implementation.

## Product
A persistent open-world life RPG with immediate activities, real player dependencies, risk/reward, social competition, exploration and a creative industry. The core city remains RP; arcade modes are opt-in and separately ranked. No framework migration, no second inventory, no pay-to-win, no paid dependencies or unlicensed assets. Keep 48-slot density until measured load permits expansion. Existing balanced_community remains the default; pressure_economy is a separately tested profile.

## Evidence and differentiation
Population is a signal of demand, not enjoyment or feature causality. Dec 10 public listings show busy RP and ranked PvP servers; no access to private code or feature-level retention. Benchmark documented features, not copy proprietary assets or code.
| Reference | Documented inspiration | Adopt as |
|---|---|---|
| NoPixel | Public resource names: boosting, crafting, housing, racing, venues, crime | Progression with meaningful social dependencies; preserve existing Qbox robberies |
| Prodigy 4.0 | Restaurants, mechanics, farms, mines, hunting, player-owned industries | Supply orders and ownership progression |
| HighLife | Reputation, activity rewards, group perks, racing MMR | Capped skill rewards and group achievements, ranked racing |
| SpaceTurtles | Diving treasure, skills, fishing, trucking | Discovery and salvage contracts |
| New Day RP | Businesses with stock, employees and venues | Supply and demand, player events |
| Project Homecoming | Clean racing | Legal motorsport league, vehicle classes |
| RSM.GG | Scheduled events, car meets, racing, drift and cash hunt | Shared city calendar and opt-in competitions |
| 5M Trucking | Freight, convoys, company ownership and careers | Freight brokerage, fleet progression |
| BUSTED | Cops versus robbers arcade pursuits | Isolated pursuit matches with separate standings |
| CITYZ | Survival and cooperative disaster scenarios | Temporary disaster drills, never permanent zombies in RP city |
| District 99 / ranked PvP | Public population signal only | Study low-friction entry, do not infer their specific mechanics |
Sources:
- https://rplookout.com/guides/top-fivem-servers-this-week
- https://rplookout.com/fivem
- https://prodigyrp.net/
- https://topstats.dev/server/3lamjz (public resource names; not evidence of detailed implementation)
- https://wiki.highliferoleplay.net/books/group-system/page/reputation-points
- https://wiki.highliferoleplay.net/books/group-system/page/work-related-perks
- https://wiki.highliferoleplay.net/books/activities/page/street-racing
- https://fivestatus.com/fivem/servers/y6kjmj
- https://newdayrp.com/wiki/businesses/
- https://wiki.project-homecoming.com/
- https://rsm.gg/
- https://5mtrucking.com/
- https://discord.com/servers/400729206880731147
- https://gtaserverhub.com/fivem/zombie
- https://docs.qbox.re/resources/qbx_core/exports/server
- https://docs.fivem.net/docs/scripting-reference/onesync/
- https://docs.fivem.net/docs/developers/server-security/

## Baseline (repo-reported, not independently live verified)
README: 100 resources, 17 srp modules, 339 items, 59 tables, 48 slots. December 10 playtest document lists 5 gathering jobs, 8 skills, crews, 5 social hubs, arcade/sports leaderboards, music charts/tips, rotating black market, boosting, turf, court, family registry, dispatch and rentals. Existing parity matrix claims 71/73 deployed with automated verification, not proof of good gameplay. Actual production config is deliberately not in Git.

## First 30 minutes
0–3: character, contextual help, choice of three starter experiences (earn, explore, socialize), clear controls and free loaner bicycle option if approved.
3–10: finish one short activity; navigate by existing commands and target interactions. Show tangible goal and next unlock; no forced Discord.
10–20: deliver goods, invite crew or attend a meetup; NPC fallback where population is low.
20–30: choose longer-term career, find a player business, try a time trial or studio. Never force crime.
Daily: rotating city highlights, contracts and event calendar. Weekly: race cup, music charts, business orders and cooperative challenge. Seasons: new content and cosmetic achievements, no automatic asset wipes.

## Package matrix — implementation contracts (all new features proposed unless marked existing)
| ID | Feature | Owner / reuse | Required outcome | Wave |
|---|---|---|---|---|
| U01 | City Pulse activity board | experimental srp_citypulse, later integrate srp_onboarding/radial | 3 rotating recommendations, dependency filtered; no new payouts | 1 |
| U02 | Guided career sampler | srp_onboarding | First activity under 10 min, optional tutorial; no repeated starter grants | 1 |
| U03 | Dynamic discovery | srp_activities + qbx_diving | Treasure clues, salvage contracts, server-verified locations and finite loot | 1 |
| U04 | Cooperative contracts | srp_groups + srp_activities | Shared objectives, unique participants, per-member validation, no double payout | 1 |
| U05 | Weekly city schedule | srp_leisure | RSVP existing event system, scheduled races, showcases, sports; one calendar | 1 |
| U06 | Legal motorsport cup | qbx_lapraces / qbx_streetraces | Legal track trials, class limits, ghost times, ranked seasons | 2 |
| U07 | Businesses as productive assets | qbx_management, Renewed-Banking, srp_venues | Stock, job orders, expenses, invoices, salaries; no second wallet | 2 |
| U08 | Freight exchange and fleets | qbx_truckerjob | Supplier-to-store stock deliveries, contracts, owned fleets, condition/route validation | 2 |
| U09 | Market depth | ox_inventory + existing society accounts | Player offers, capped NPC fallback, dynamic bounded prices, stock reservations | 2 |
| U10 | Career advancement | srp_skills + qbx_core jobs | Skills unlock new tasks and responsibilities rather than uncapped cash multipliers | 2 |
| U11 | Property progression | qbx_properties | Recurring lease upkeep with grace periods and offline protection; no duplicate homes | 2 |
| U12 | Music industry expansion | srp_venues | Studio sessions, approved original/licensed audio, producer splits, labels, concerts, charts weighted by unique listeners | 2 |
| U13 | Civic opportunity offers | srp_civic_rep | Verified community contributions unlock training/contracts; no farmable passive cash | 2 |
| U14 | Investigative criminal campaigns | srp_underworld + existing robbery resources | In-game clues and branching objectives, police minimums, cooldowns and finite supply | 3 |
| U15 | Gang strategy | srp_underworld + qbx_core gangs | Opt-in turf objectives, neutral zones, anti-offline capture and no spawn camping | 3 |
| U16 | Pursuit challenge | New isolated mode only if approved | Equal loaner vehicles, checkpoint validity, no RP arrests or inventory carryover | 3 |
| U17 | Ranked arena | Separate isolated mode only if approved | Equal loadouts, cosmetic ranks, no weapons or money returned to RP city | 3 |
| U18 | Disaster cooperative events | srp_leisure + CAD integration | Rescue, evacuation, supply runs, optional participation; no persistent zombies | 3 |
| U19 | Sports and arcade expansion | srp_sports / srp_leisure | Actual head-to-head multiplayer, server-validated scores; offline NUI minigames already exist | 3 |
| U20 | City newspapers and social discovery | qbx_newsjob / NPWD | Player event coverage, moderated postings, links to official calendar | 3 |
| U21 | Competitive economic analytics | srp_telemetry | Activity funnel, net currency creation, repeat usage, retention by cohort, no private message collection | all |

### Signature event: City Cup
One existing city calendar event with stages: morning convoy/supply contracts, afternoon track races, evening player music showcase. Producers, drivers, mechanics, restaurant owners, news reporters and spectators can all participate. Sponsorships and player purchases are transfers; any seeded NPC prize is capped and logged. Use existing RSVP and invoices, never a parallel event database. At 1–5 players run time trials, salvage, studio demos and solo supply missions; at 6–15 add co-op races/crew jobs; at 16+ offer multi-industry event sessions. Do not promise attendance when empty.

## Compatibility ownership / hard exclusions
- Identity/jobs/gangs/money: qbx_core; use public exports, never duplicate player records or write player balance SQL.
- Items/stashes/crafting: ox_inventory; use server-authorized operations, unique transaction IDs, compensation on partial failure and persistence for pending settlement.
- Banking/society: existing Renewed-Banking; confirm license restrictions before monetization; no second banking UI/ledger.
- Phone: NPWD; no second phone. Interactions: ox_target + ox_lib. UI focus: no overlapping NUI, one close/cleanup path, no default keybind collisions.
- Vehicles: qbx_vehicleshop, qbx_garages, qbx_vehiclekeys, ox_fuel, vehiclehandler. Reuse ownership and server spawn APIs, never duplicate plates.
- Dispatch: knb_cad; srp_dispatch_lite only fallback. No extra MDT.
- Weather: Renewed-Weathersync; event-specific effects scoped, never global overwrite without restore.
- XP: srp_skills; co-op: srp_groups; civic: srp_civic_rep; events: srp_leisure; sports: srp_sports; studio: srp_venues; crime: srp_underworld.
- Arena modes: off by default, only on dedicated staging bucket allocation/cleanup service, separate rankings, no RP cash or item mutations. Restore original bucket/location/health and state on exit/disconnect/restart. Verify isolation of damage, voice, explosions, entities and dispatch. If any leakage, defer rather than ship. Consider separate server only if population and budget justify it.
- No concurrent ESX/QBCore cores, copied proprietary scripts, leaked MLOs, real-brand asset violations, graphic sexual content, real-money gambling, purchased progression or pay-to-win. Respect Cfx/Rockstar agreement and upstream licenses. License audit before any monetization, especially existing NC dependencies.
- No changes to production secrets, server.cfg, license key, live data or ports. No new paid assets.
- Keep current 0.00ms idle custom-client target; event-driven menus, no per-frame background polling. Retain pinned manifests; inspect exact upstream versions and local patches before edits.

## Economy tuning hypothesis
Start with 3 profiles already present; don't silently switch production. For pressure_economy, target 10–20% disposable income for a typical active entry-level session budget, not a fixed rent trap for offline players. Skilled legal work and ownership must offer higher stable earnings, crime higher gross but variable expected value. Avoid making every citizen a criminal. Benchmark expected net/hour across starter job, skilled work, racing, supply chain, and crime including costs/failed runs. Cap daily faucets, distinguish transfers from destruction, track source and sink reason codes. Use existing telemetry, add activity-specific counts after schema review.
NPC fallback supply priced within bounded bands and only fills shortages; avoid shortages that block food/fuel/EMS. For scarce firearms, one stock owner and no arena/mission export; audit creation and destruction. Player-owned businesses should have working capital and customer demand before assigning ownership.

## Verification and rollout
Wave 0: complete existing playtest checklist with 2+ players; resolve key/UI/vehicle bugs. Back up DB and verify restore. Run existing lint, Lua tests and integration checks.
Wave 1: test experimental read-only board on private dev server; check resource state filters, command collision, reconnect, resource stop, missing dependencies, 1/5/15/48 player cases, no money/items modified. Then integrate into existing onboarding only after success.
Wave 2: run mock market simulation, inventory/financial reconciliation, idempotency, failed purchase/rollback, offline character payouts, duplicate request tests, supply failure tests, player businesses with 2/8/16 people.
Wave 3: isolated arena security gates and concurrent city event load. No production deployment before two real clients pass end-to-end; test 8–16 clients and 48-slot stress before raising cap.
Suggested targets (hypotheses, not current measurements): median first meaningful action <=5 min, first completed task <=10 min, >=70% new testers finish one meaningful activity in 30 min; improve D1/D7 return versus baseline cohort, track per-activity session minutes, distinct participants, repeated player-voted enjoyment and observed downtime. Require zero reproducible critical duplication or mode leakage, no new >200ms slow queries, no regression against repo idle budget.
Rollback: disable feature flags, remove experimental resource from dev, restore only affected versioned config; do not wipe production characters. Existing feature flags remain authoritative.

## Next implementation order
1. City Pulse prototype in experiments/ (not auto-started by [custom]).
2. Playtest and wire validated board into onboarding/radial without command duplication.
3. Implement treasure and co-op contracts with existing activities, then events.
4. Build supply order vertical slice (farm -> freight -> restaurant -> player customer); prove stock and money reconciliation before expanding.
5. Legal racing cup, studio contracts and civic opportunities.
6. Optional separate competitive modes only after retention and load data support them.

## Scope disclosure
This is a curated research/design and first implementation slice, not a full finished server or a copy of anyone else's private game. No actual play sessions on competitors, proprietary code access, or direct live VPS test. No paid scripts acquired. All new features except the board experiment remain backlog with acceptance criteria.
