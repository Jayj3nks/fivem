# Full Feature Breakdown & Single Run-Through Playtest Checklist

**Date:** 2026-12-10 *(updated after fix batch applied live)*  
**Server:** `40.160.39.174:30120` (Public, 48 slots, OneSync, GTA V gameBuild `3258`, `100` active resources, `339` inventory items, `17` custom `srp_*` modules)  
**Baseline & Admin:** Character `Glitchgvng` (`V1ME879S`) granted `group.admin` in VPS `permissions.cfg`.

---

## 1. Issues Found in First Live Session — All Patched (2026-12-10)

### A. Bus payouts & `ESC` pause-menu money readout — FIXED
- **`qbx_busjob` route payout (`server/main.lua` + `client/main.lua`):** Expanded pickup stop tolerance (`20 m` → `35 m`), replaced the sticky `routeIndex` check with nearby-stop validation + `lastPaidStop` anti-camp guard + `15 s` cooldown, fired `NpcPay` immediately when boarding starts (instead of after `Wait(3000)`), tuned fare to **`$45–$85` cash** (plus **`$20–$40`** bonus chance), and added a green `ox_lib:notify` cash payout toast on each boarding.
- **GTA `ESC` pause-menu `BANK $0 CASH $0` (`srp_onboarding/client/main.lua`):** Added event-driven sync (`0.00 ms` idle) writing Qbox `cash` / `bank` into `MP0_WALLET_BALANCE` / `MP1_WALLET_BALANCE` / `BANK_BALANCE` on load and every money update so the pause menu matches your HUD popups and `TAB` inventory.
- **`srp_rentals` `$1` rounding (`server/main.lua`):** Replaced `math.floor(price * ratio)` with `math.floor((price * ratio) + 0.5)` so returning a `$600` Blista refunds exactly **`$240`** (instead of `$239`).

### B. Ending starter jobs & server-side vehicle deletion — FIXED
- **New `/endshift` command (`srp_groups`):** Opens a menu to either **(1)** cancel your active starter-job route/waypoints/NPC and despawn your spawned work vehicle while keeping your job, or **(2)** cancel & despawn and switch back to `unemployed`. *(Return to the depot first if you want to collect pending trucker/garbage paychecks or deposits.)*
- **Server-side deletion under `sv_protectServerEntities true`:**
  - `qbx_busjob`: Added `qbx_busjob:server:returnBus` callback + `EndShift` export + `OnPlayerUnload` cleanup; returning at the depot (`462.22, -641.15, 28.45`) now deletes the bus server-side and cleans up `pickupZone` / `deliverZone` / active passenger ped (even if an NPC is still aboard).
  - `qbx_taxijob`: Tracked spawned cabs server-side in `activeTaxis`, added `qb-taxi:server:returnTaxi` callback + `EndShift` + unload/drop/stop cleanup.
  - `qbx_truckerjob`: Removed redundant client `DeleteVehicle`, bumped server depot return radius (`8 m` → `14 m`), added owner-tracked unload/drop/stop cleanup + `EndShift` export (refunds bail if used within `25 m` of the truck shed).
  - `qbx_garbagejob`: Removed redundant client `DeleteVehicle` (`payShift` already deletes server-side), added owner-tracked unload/drop/stop cleanup + `EndShift` export.

### C. Keybind gaps & overlaps — FIXED
- **Toggle Engine** (`qbx_vehiclekeys`): Bound default key to **`G`** (was `nil` upstream via `config.keySearchBind`).
- **`K` overlap removed:** Unbound `qbx_crouch` (`'K'` → `''`), leaving **`K`** exclusively for `ox_inventory` secondary / trunk / glovebox inventory. Use **`LEFT CTRL`** (`scully_emotemenu`) to crouch.
- **`F1` overlap removed:** Changed `ox.cfg` `inventory:keys` from `["TAB", "K", "F1"]` → **`["TAB", "K", "F6"]`** so **`F6`** peeks the hotbar (`1`–`5` still equip slots directly), **`F1` / `Z`** opens the radial menu, and there is no conflict with `F2–F4` CAD shortcuts or `F5` emotes.
- **Accidental ragdoll lock removed:** Unbound `scully_emotemenu` default `ragdollKey` (`'U'` → `''`, via both config default and `setr scully_emotemenu:ragdollKey ""` in `server.cfg`). Players who want ragdoll can still bind it manually in FiveM settings.
- *Client cache note:* FiveM saves previously-cached `RegisterKeyMapping` overrides locally per player — reset under `ESC → Settings → Key Bindings → FiveM` if an old key lingers.

### D. Car Paint & Repair Garage (`qbx_customs` / `qbx_mechanicjob`) — FIXED
- **Root cause at Vinewood/Burton LS Customs:** `qbx_mechanicjob/client/main.lua` registered its lift `plateZones` for **every** player and only checked `QBX.PlayerData.job.onduty` (missing `job.type == 'mechanic'`), so on-duty non-mechanics (like a bus driver) pressing **`E`** at Vinewood got hijacked and frozen onto the mechanic lift — and exiting cleared `qbx_customs`'s text UI. Guarded `plateZone` `inside` / `onEnter` / `onExit` and `registerGarageZone` `onExit` with `QBX.PlayerData.job.type == 'mechanic'`.
- **Cash payment toast (`qbx_customs/server/main.lua`):** Added `exports.qbx_core:Notify(source, ('You paid $%d in cash'):format(amount), 'success')` to the cash branch (previously bank-only, and separated from Qbox's bank-specific locale text).
- **`vehiclehandler` repair sync (`qbx_customs/server/main.lua`):** Calls `exports.vehiclehandler:fixVehicle(veh, source)` after a paid repair so internal engine/body damage stays repaired cleanly.

### E. NPWD Phone, Hospital & HUD Defaults — FIXED
- **Database collations:** Normalized `18` non-JSON MariaDB tables (all NPWD tables including Matchmaker, Calls, Darkchat, Marketplace, Messages, Notes, Contacts, Gallery, Twitter, plus `player_jobs_activity`, `weed_plants`, `xt_prison_items`) to `utf8mb4_unicode_ci` (`0` mismatched non-binary columns left).
- **NPWD external apps JS loader (`index-ebf41f23.js`):** Switched `loadScript` `<script>` injection for `npwd_qbx_mail` / `npwd_qbx_garages` `remoteEntry.js` from `type="text/javascript"` to `type="module"`, and guarded `i.map(...)` as `(i??[]).map(...)` before config hydration.
- **Hospital / medical defaults (`qbx_ambulancejob` & `qbx_medical`):** `wipeInvOnRespawn = false` (keep cash, phone & IDs on respawn), `checkInCost = 350` (down from `$2,000`), `laststandTimer = 180` s, `deathTime = 180` s, and added a `if not player then return end` guard to `triggerEventOnEmsPlayer` so running `heal` / `status` from server console no longer throws a nil-index error.
- **Always-visible HUD defaults (`qbx_hud/config/shared.lua`):** Set `isOutMapChecked = true` (minimap stays visible on foot) and `isDynamicHealthChecked = false`, `isDynamicHungerChecked = false`, `isDynamicThirstChecked = false` (bars stay visible at 100%). *(Existing clients cache HUD checkboxes in NUI `localStorage` — press **`I`** and click **Reset Settings** if old hidden-bar settings remain.)*

---

## 2. Verified Controls & Core Mechanics Breakdown

*(Every binding below was read directly from the live VPS configs. Any key can be rebound per-player under `ESC → Settings → Key Bindings → FiveM`.)*

### Core Interaction & UI
| Key / Command | Action | System |
| :--- | :--- | :--- |
| **`TAB`** | Open personal inventory & drag/use/drop/give items (cash is stored as the `money` item synced to `cash`) | `ox_inventory` |
| **`K`** | Open nearby ground/trunk/glovebox secondary inventory *(crouch unbound from `K`)* | `ox_inventory` |
| **`F6`** | Peek inventory hotbar *(keys `1`–`5` equip hotbar slots directly)* | `ox_inventory` |
| **Hold `LEFT ALT` + Left Click** | Third-eye "target" interaction on NPCs, counters, kiosks, ATMs, doors, benches, vehicles | `ox_target` |
| **`M`** or `/phone` | Open smartphone (calls, SMS, contacts, mail, garage app — requires `phone` item in inventory) | `npwd` + `qbx_npwd` |
| **`I`** | Open HUD customization menu (position, compass, speedo, colors; click Reset if old cached toggles hide bars) | `qbx_hud` |
| **`HOME`** *(hold)* | Open online player scoreboard | `qbx_scoreboard` |
| **`F1` / `Z`** | Open Radial Menu | `qbx_radialmenu` / `ox_lib` |
| **`F5`** or `/em` / `/emotemenu` | Open emotes, shared animations, props & walk styles (`X` cancels emote, `G` prop effect) | `scully_emotemenu` |
| **`T`** | Open text chat (commands start with `/`) | System chat |
| **`F8`** | Open FiveM developer console (`resmon 1` shows live script CPU ms; `resmon 0` closes) | FiveM |

### Voice & Radio
| Key / Action | What It Does |
| :--- | :--- |
| **`N`** | Proximity voice push-to-talk (adjust mic/voice-activation in `ESC → Settings → Voice Chat`) |
| **`` ` `` (GRAVE / key left of `1`)** | Cycle proximity voice range: **Whisper → Normal → Shout** (3D native audio enabled) |
| **`=` (EQUALS)** | Pull out handheld radio (requires `radio` item in inventory) |
| **`CAPS LOCK`** | Radio push-to-talk |
| **`,` / `.`** | Previous / next radio channel (Channels `1`–`6` are emergency frequencies) |

### On-Foot Extras (`scully_emotemenu` + `qbx_smallresources`)
- **`H`** — Hands up (on foot)
- **`B`** — Point finger (on foot)
- **`LEFT CTRL`** — Stance / crouch (`scully_emotemenu`)
- **Ragdoll toggle** — Unbound by default (previously `U`, to prevent accidental ragdoll locks; bind manually in FiveM Key Bindings if desired)
- **Sprint + Jump + `E`** — Tackle someone nearby
- **Binoculars** — Use `binoculars` item (`Backspace` exits)
- **Flip / Push vehicle** — Available via `qbx_smallresources` (`qbx_flipvehicle`, `qbx_vehiclepush`) near flipped/stalled vehicles

### Vehicle Keys, Locking, "Looking for Keys" & Fuel (`qbx_vehiclekeys`, `qbx_seatbelt`, `ox_fuel`)
- **Why you saw "Search for Keys":**
  - **75%** of parked and NPC-driven GTA cars spawn **locked**. (Bicycles have `noLock = true` — always free to ride.)
  - If you enter the **driver seat** of a car **you do not have keys for**:
    - If the **engine is already running**, you automatically receive keys (`getKeysWhenEngineIsRunning = true`).
    - If the **engine is off**, press **`H`** to **search for keys / hotwire**. A **20–40 second** progress bar runs (you can cancel it). There is a **50% chance** (`findKeysChance = 0.5`) to find the keys, a **5-second cooldown** before retrying, and a **75% daytime / 50% night (01:00–06:00)** chance of triggering a police theft alert.
  - **Lockpicking:** Using a `lockpick` (40% break chance) or `advancedlockpick` (20% break chance) next to a locked car opens a timed `ox_lib` skill check (`1`–`4` keys).
  - **Carjacking:** Aim a weapon at an NPC driver for **7.5 seconds** to force them out and hand over the keys (10-second cooldown).
  - **Engines stay on** when you hop out (`keepEngineOnWhenAbandoned = true`).
- **`G`** — Toggle **vehicle engine** on/off (driver seat).
- **`L`** — Lock / unlock a vehicle you have keys to (within `5 m`).
- **`B`** — Buckle / unbuckle **seatbelt** (reduces flying through windshield in crashes; racing `harness` item blocks ejection entirely).
- **`Y`** — Toggle **cruise control** while driving.
- **`O`** — Shuffle from passenger seat to driver seat (auto-shuffle is disabled so passengers stay put).
- **`E` at a gas pump** (or hold `LEFT ALT` on pump/car) — Refuel vehicle via `ox_fuel`.

---

## 3. Everything You Can Do in the City

### A. Character, Housing & Essentials
- **Starter gear:** You spawn with `$2,500` cash, `$12,500` bank, `phone`, `id_card`, and `driver_license`.
- **Guide & Keybinds:** `/guide` (5-step starter checklist paying a one-time **`$1,000` bank bonus** when verified) and `/keys` (quick control list).
- **City Hall / City Services (`-265.0, -963.6, 31.2`):** Switch public jobs (`trucker`, `garbage`, `taxi`, `bus`, etc.) or buy replacement ID/driver/weapon licenses (`$50` each).
- **Banking (`Renewed-Banking`):** Walk up to any bank teller or ATM and hold `LEFT ALT` to deposit, withdraw, transfer, or view business society accounts.
- **Apartments & Properties (`qbx_properties`):** 6 IPL starter apartments (Del Perro Heights 4 & 7, 4 Integrity Way 28 & 30, Richard Majestic 2, Tinsel Towers 42) with private stash (`50` slots / `150 kg`), wardrobe, logout, and built-in furniture decorating mode.
- **Clothing / Barbers / Tattoos (`illenium-appearance`):** Map blips around LS to edit appearance & save outfits (stock GTA V catalog).
- **Vehicles:**
  - `/rentals` — **5 starter rental kiosks** (Legion, LSIA, Pillbox, Del Perro Pier, Paleto): BMX (`$100`), Faggio (`$250`), Blista (`$600`), Sultan (`$1,100`). Spawns with keys; return near any kiosk for **40% deposit back**.
  - Dealerships (`qbx_vehicleshop`), Public Garages (`qbx_garages`), Used Car Sales (`qbx_vehiclesales`), Customs Tuning (`qbx_customs`), Car Wash (`qbx_carwash`), Mechanics & Towing (`qbx_mechanicjob`, `qbx_towjob`), Street/Lap Racing (`qbx_lapraces`, `qbx_streetraces`).

### B. Legal Jobs, Activities, Crews & Skills
- **City Hall Jobs (upstream Qbox):** Trucking (`qbx_truckerjob`, 6% tax), Garbage (`qbx_garbagejob`, 15% `cryptostick` drop chance), Taxi (`qbx_taxijob`), Bus (`qbx_busjob` — *note bug in Section 1*), Hotdog, Vineyard (`qbx_vineyard`), Recycling (`qbx_recyclejob`), Diving (`qbx_diving` + `qbx_divegear`), Scrapyard (`qbx_scrapyard`), News Reporter (`qbx_newsjob`), Real Estate (`realestate`).
- **5 Drop-In Gathering Activities (`/activities` for GPS & tool shops — no job switch required):**
  - **Farming (`/harvest`)** — FREE (no tool). Grapeseed fields → sell at Grapeseed Farmers Market.
  - **Construction (`/build`)** — FREE (no tool). Alta or Little Seoul sites → sell at Alta Foreman Desk.
  - **Fishing (`/fish`)** — Needs Fishing Rod (`$350` at any Outfitter). Del Perro Pier / Alamo Sea / Paleto Cove → sell at La Spada Fish Market.
  - **Mining (`/mine`)** — Needs Mining Pickaxe (`$450`). Davis Quartz Quarry → sell at Quarry Ore Buyer *(or craft ores at underground benches!)*.
  - **Hunting (`/hunt`)** — Needs Skinning Knife (`$400`). Paleto Forest / Mt. Chiliad → sell at Paleto Bay Butcher.
- **Co-op Crews (`/crew`):** Create a 2–4 player crew, invite nearby friends. Selling legal activity hauls with at least 1 crewmate within **120 m** applies a **`1.25×` co-op bonus**.
- **Skills (`/skills`):** 8 persistent skills (`fishing`, `mining`, `farming`, `hunting`, `crafting`, `music`, `construction`, `criminal`), Levels 1–10 (`+2.5%` bonus per level, max `+22.5%`).
- **Civic Standing (`/civic`):** Legal sales, hosting events, studio tracks, and staff `/commend` quietly build civic standing with an **8% chance** per action (capped at **3/day**) to receive a **`$150–$375` Good Samaritan bank rebate**.

### C. Social, Nightlife, Music, Arcade, Sports & Families
- **Food Hubs, Clubs & Live DJ Booths (`/venues` for GPS):** Burger Shot, Bean Machine Cafe, Tequi-la-la, Bahama Mamas, Legion Square Amphitheater. Buy food/drinks via `LEFT ALT` even when 0 staff are online. Stand at a club/stage DJ booth to stream any direct `https://` audio URL via 3D `xsound`. Type **`/streamer`** anytime to mute all custom DJ audio locally.
- **Recording Studio & Music Charts (`/charts`):** Visit **Record A Studios** (`-835.4, -231.5, 37.2`), pay **`$250`** to master a single (receives a `srp_demo_tape` item + enters Top 20 charts). Fans stream & tip artists (`$25 / $100 / $250`); offline artist tips stack into `pending_royalties` and are claimed via the green button at the top of `/charts`.
- **Player-to-Player Business Billing (`/invoice`):** Bill a nearby player (`$1–$25,000`, requires their accept/decline popup). On-duty business jobs deposit into their `Renewed-Banking` society account; otherwise pays your bank.
- **Retro Arcade Cabinets (`/arcade`):** 3 offline games (Neon Snake, Reflex Target, Memory Flash — `$25`/play) at Legion Lounge, Del Perro Pier, and Pixel Pete's (Paleto) with Top 10 MariaDB leaderboards.
- **5 Leisure Sports (`/sports`):** Offline HTML5 Canvas minigames with Top 10 MariaDB leaderboards: **Bowling** (`$50`, 10 frames), **8-Ball Pool** (`$35`, 2D physics at Yellow Jack / Tequi-la-la / Bahama Mamas), **Golf** (`$75`, 9-hole Stableford at LS Golf Club), **Basketball** (`$20`, 45s 3-pt shootout), **Tennis** (`$25`, rally match).
- **Community Events & Car Meets (`/events`):** Any player can publish a live map blip + city announcement at their location with RSVP tracking and host/admin teardown.
- **Seasonal Event Pack (`/seasonal` + admin `/season`):** Admins toggle `none | winter | summer | halloween | holiday` (updates `Renewed-Weathersync` weather + snow) and activates a 5-spot scavenger hunt (`$250`/spot + `$750` completion bonus).
- **Families / Households (`/family`):** Register a family (`$500`), invite players with mutual consent, assign relationship tags (`Spouse`, `Partner`, `Sibling`, `Parent`, `Child`, `Cousin`, `Member`), pin household notes, leave/kick/disband.

### D. Criminal / Underworld
- **Vehicle Boosting (`/boost`):** Accept Class `D` (Lvl 1, 0 cops needed), `C` (Lvl 3, 0 cops), `B` (Lvl 5, 1 cop + Encrypted Boost Dongle), or `A` (Lvl 7, 1 cop + Dongle) contracts. Travel to pickup → `/boost` → **Bypass Ignition** skill check (triggers `knb_cad` alert if police are online) → drive to drop-off → `/boost` → **Deliver** for scaled cash + `srp_car_parts` + `criminal` XP. Also shows a street rumor hint for the hidden Black Market's current restart spot.
- **Rotating Black Market (no map blip — changes each restart):** Cash-only shop scaled by `crime.weaponScarcity` (`moderate` currently hides Tier 3 items like `thermite`/`gatecrack`).
- **Illegal Crafting Benches (no map blip):** Turn mined ores, wiring kits, and stripped auto parts into `lockpick`, `advancedlockpick`, `electronickit`, `thermite`, and `repairkit` (`1112.4, -2008.2, 31.0` in Cypress Foundry or `62.8, 3714.6, 39.8` in Stab City).
- **Gang Territories (`/turfs`):** 6 DB-backed zones (Grove, Rancho, Mirror Park, Cypress Flats, Vespucci Canals, Sandy Shores). Official gang members only (`lostmc`, `ballas`, `vagos`, `cartel`, `families`, `triads` — rejects `none`); 30-minute cooldown after capture.
- **Upstream Qbox Crime:** Pawnshop (`qbx_pawnshop`), Weed growing (`qbx_weed`), Drug deliveries (`qbx_drugs`), Store / House / Armored Truck robberies, Jewelry & Bank heists.

### E. Government, Emergency Services, Court & Support
- **Emergency Calls (`knb_cad`):** `/911 <msg>`, `/911a <msg>` (anonymous), `/311 <msg>`.
- **MDT / Dispatch (`knb_cad`):** Police (`police`, `bcso`, `sasp`), EMS (`ambulance`), and Fire (`fire` / `SAFR`) open with **`F10`** or `/cad` (in emergency vehicle or near a station computer). `Y` responds to active call.
- **DOJ Court Docket (`/docket`):** Public hearings list + Courthouse podium (`-544.9, -204.4, 38.2`). Lawyers/judges/LEO can file cases; judges schedule hearings, issue verdicts, and log audited expungements.
- **Prison (`xt-prison`) & Hospital (`pillbox` MLO + `qbx_ambulancejob` + `qbx_medical`)** incl. NPC hospital check-in when 0 EMS are online.
- **Support Tickets:** `/ticket` opens a logged staff ticket (`/tickets` for staff to claim & close). `/report` is `qbx_adminmenu`'s built-in quick report.

---

## 4. Single Continuous Run-Through Playtest Checklist

Follow this **in order** — it moves in one clean geographic loop starting at **Legion Square / Downtown → Del Perro → Vinewood → Southside → North**. Jot down **PASS / FAIL + short note** for each number. *(Before starting, press `F8`, type `resmon 1` to glance at idle client ms — `srp_*` resources should read `0.00 ms` — then type `resmon 0`.)*

### Stop 1 — Baseline, UI & Audio (right where you spawn)
- [ ] **T01 — Inventory & Starter Money:** Press `TAB`. Confirm `money` matches HUD (`$2,450` cash right now), plus `phone`, `id_card`, `driver_license` show icons (no blank squares).
- [ ] **T02 — Smartphone:** Press `M` (or `/phone`). Confirm NPWD opens smoothly and closes with `ESC` without getting cursor-stuck.
- [ ] **T03 — Voice & HUD:** Press `` ` `` and watch HUD cycle **Whisper / Normal / Shout**. Press `I` to confirm HUD menu opens & closes. Hold `HOME` to verify scoreboard shows `1` player.
- [ ] **T04 — Emotes & Stance:** Press `F5` (or `/em`), play any emote, press `X` to cancel. Try `LEFT CTRL` (crouch) and `H` (hands up). Note if `K` opens crouch + inventory together (known overlap).
- [ ] **T05 — Starter Guide:** Type `/keys` (check list) then `/guide`. Set waypoint to **City Services**.

### Stop 2 — City Hall & Courthouse (Downtown West)
- [ ] **T06 — City Hall Step:** Walk to City Services (`-265.0, -963.6, 31.2`). Open `/guide` → verify step 1 (`Visit City Services`) turns complete, AND verify step 2 (`Set up your smartphone`). Don't buy another license unless testing payment.
- [ ] **T07 — DOJ Court Docket:** Type `/docket` (or target Courthouse podium `-544.9, -204.4, 38.2`). Confirm public docket loads without error (and as non-lawyer, verify you do **not** see the File Case button).

### Stop 3 — Legion Square Loop (all within 1–2 blocks)
- [ ] **T08 — Banking & Step 3:** Visit Fleeca Bank Legion (`149.46, -1042.09, 29.37`). Hold `LEFT ALT` to open `Renewed-Banking` → deposit `$100`, withdraw `$50` → confirm cash & bank update cleanly. Verify `/guide` step 3.
- [ ] **T09 — Garage Step 4:** Walk/ride past San Andreas Parking (`-330.67, -781.12, 33.96`) and verify `/guide` step 4.
- [ ] **T10 — Starter Rental & Vehicle Keys:** Type `/rentals` → GPS to Legion Rentals (`215.2, -809.8, 30.7`). Hold `LEFT ALT` → rent a **Blista (`$600`)** (or BMX `$100`). Confirm:
  - Vehicle spawns and you **automatically have keys** (no hotwire prompt!).
  - Test **`L`** (lock/unlock), **`B`** (seatbelt), **`Y`** (cruise control while moving).
  - Return near kiosk → `/rentals` → return vehicle → confirm it **actually deletes** and refunds **40%** (`$240` for Blista / `$40` for BMX) to **bank**. *(Then rent another ride for the rest of the loop!)*
- [ ] **T11 — Food Venue & Item Icon:** Walk to Bean Machine Cafe (`121.4, -1038.2, 29.3`). Hold `LEFT ALT` → buy **1 Double Espresso (`$30`)**. Open `TAB` → confirm **coffee icon renders** (not blank!) and use it to confirm thirst fills + drinking bar completes.
- [ ] **T12 — DJ Booth & Streamer Mode:** Walk to Legion Square Amphitheater (`195.8, -934.0, 30.7`). Target DJ booth (optional: test an `https://` audio stream if you have a direct `.mp3` link) and run `/streamer` to confirm mute/unmute toggle notification.
- [ ] **T13 — Retro Arcade:** Walk to Legion Square Arcade Lounge (`204.2, -918.5, 30.7`) (or `/arcade`). Pay `$25` and play **Neon Snake** (or Reflex Target / Memory Flash). Die/finish, confirm score posts to Top 10 leaderboard, and press `ESC` to verify mouse cursor releases cleanly.
- [ ] **T14 — Community Event:** Type `/events` → host a test Car Meet → confirm city notification + map blip appear → reopen `/events` → **End Event** → confirm blip disappears.
- [ ] **T15 — Support Ticket & Families & Civic:**
  - Type `/ticket Testing first live run-through ticket` → confirm Ticket `#1` created.
  - Type `/civic` → confirm standing panel displays.
  - Type `/crew` → create a solo test crew → verify `/skills` opens with all 8 skills → leave crew.
  - *(Optional `$500`)* Type `/family` → test creating a household, pinning a notice, then disbanding.

### Stop 4 — Alta Construction & Tool Outfitter (2 blocks south of Legion)
- [ ] **T16 — Free Activity (`/build`) + Sell + Skill XP:** Drive to Alta Construction Site (`-165.4, -1068.2, 30.1`). Run `/build`, finish skill check (`WASD`) + progress bar → open `TAB` and confirm item **has an icon** → check `/skills` for `Construction` XP. Drive to Foreman Desk (`-148.5, -1028.1, 27.3`), hold `LEFT ALT` → **Sell Construction Haul** → confirm **cash increases accurately**!
- [ ] **T17 — Outfitter Shop:** Visit Legion Outdoor Outfitter (`170.6, -985.5, 30.1`). Hold `LEFT ALT` → buy a **Fishing Rod (`$350`)** → confirm icon in `TAB` and cash deducted `$350`.
- [ ] **T18 — NPC Vehicle Key Search (`H`) & Fuel:** Hop in the driver seat of any **unlocked parked NPC car** with engine off → press **`H`** → confirm key-search progress bar works (cancel anytime or finish to test 50% key find). Pull your rental up to any gas station pump and press **`E`** (or `LEFT ALT`) to test `ox_fuel`.

### Stop 5 — Finish Onboarding Bonus (`/guide` Step 5)
- [ ] **T19 — Starter Job Hub & `$1,000` Claim:** Drive near Garbage Depot (`-313.84, -1522.82, 27.56`) or Downtown Cab Co. (`909.5, -177.35, 74.22`) → open `/guide` → verify step 5 → click **Claim `$1,000` Starter Bonus** → confirm **bank increases by `+$1,000`** (and clicking again cannot double-claim).
- [ ] **T20 — Confirm Upstream Job Return Issue (optional):** Spawn a Taxi or Garbage truck and try returning it at its depot marker — confirm whether `DeleteVehicle` fails silently under `sv_protectServerEntities true` (so we know for sure whether all 4 upstream jobs need the same server-delete patch as `bus`).

### Stop 6 — Del Perro / Vespucci (West Coast)
- [ ] **T21 — Fishing (`/fish`):** Head to Del Perro Pier (`-1850.5, -1248.5, 8.6`), run `/fish`, confirm catch + icon in `TAB`.
- [ ] **T22 — Leisure Sports (`/sports`):** Right at the pier/beach, test at least 2 of the 5 canvas games (verify cursor releases on `ESC` + leaderboard saves):
  - **Bowling** (`$50`, `-1642.5, -1085.2, 13.0`)
  - **Basketball** (`$20`, `-1275.4, -1529.2, 4.3`)
  - **Tennis** (`$25`, `-1173.4, -1622.8, 4.4`)
  - *(Later/optional: **Golf** `-1367.8, 56.4, 54.1` and **8-Ball Pool** Tequi-la-la `-560.4, 279.6, 82.2`)*
- [ ] **T23 — Apartment / Clothing:** Stop by Del Perro Heights (`-1447.35, -537.84, 34.74`) to confirm `qbx_properties` door target menu loads, and any nearby clothing store to verify `illenium-appearance` opens cleanly.
- [ ] **T23b — LS Customs (Paint & Repair):** Drive a vehicle into **Vinewood LS Customs** (`-335, -135, 38.6`) AND **Airport LS Customs** (`-1155, -2008, 13.15`). Press **`E`** inside the bay. Note if the prompt flickers (Vinewood overlap w/ `qbx_mechanicjob`), if the garage door refuses to open, if mouse/camera (`dragcam`) sticks, if a paint/repair applies and deducts cash (`TAB`) cleanly, and whether damage stays repaired after driving 20 seconds (`vehiclehandler`).

### Stop 7 — Rockford Hills
- [ ] **T24 — Recording Studio & Charts:** Visit Record A Studios (`-835.4, -231.5, 37.2`). Hold `LEFT ALT` → record a single (`$250`) → confirm `srp_demo_tape` in `TAB` → type `/charts` and confirm your track appears (and trying to tip yourself is **blocked**!).

### Stop 8 — Underworld Loop (Anywhere → Pickup → Drop-off)
- [ ] **T25 — Class D Vehicle Boost (`/boost`):** Type `/boost` → start a **Class D** contract (`0` police required). Drive to red pickup blip → stand beside target car → `/boost` → **Bypass Ignition** skill check → drive to green drop-off blip → `/boost` → **Deliver Boosted Vehicle** → confirm car despawns, **cash increases**, `srp_car_parts` granted, and `Underworld` XP increases in `/skills`.
- [ ] **T26 — Gang Turfs (`/turfs`):** Type `/turfs` → confirm all 6 zones load as `Unclaimed` and non-gang characters cannot capture them.
- [ ] **T27 — Crafting Bench:** Drive to Cypress Foundry bench (`1112.4, -2008.2, 31.0`) → hold `LEFT ALT` → confirm all 5 recipes show requirements (no blank/error menu).

### Stop 9 — Quick Relog Persistence Check
- [ ] **T28 — Relog & Persistence:** Disconnect and reconnect once. Confirm exact cash, bank, inventory items/icons, `/skills` XP, `/charts` track, and `/guide` completed state all survive relog.

### Stop 10 — Needs 2nd Player or `group.admin` (Save for Next Pass)
- [ ] **T29 — 2-Player checks:** Proximity voice & radio (`CAPS LOCK`), NPWD SMS/call, `/crew` `1.25×` co-op sale bonus, `/invoice` mutual-consent billing popup, `/charts` fan tip (online + offline claim), `/family` mutual-consent invite.
- [ ] **T30 — Staff / Job checks (once granted `group.admin`):** `/admin` menu, `/tickets` claim & close Ticket `#1`, `/season winter` + `/seasonal` scavenger hunt + `/season none`, `/commend`, `/911 test` + `F10` `knb_cad` on `police` / `sasp` / `ambulance` / `fire`, `/docket` file/rule/expungement on `lawyer` & `judge`, `/turfs` capture on a gang, Pillbox NPC revive check-in.

---

## 5. Ultimate City Expansion — Staging Playtest Checklist (`E01–E18`)

> **Recommended guided walkthrough (Phase 3):** Use [staging-playtest-walkthrough.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-playtest-walkthrough.md) for the geographically routed loop guide (`L1–L7`), one-command private staging scripts (`.\scripts\staging-start.ps1`), `/stage` dev helpers, and isolated `cw-racingapp` A/B steps, alongside [staging-bug-report-template.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-bug-report-template.md).
>
> **Branch:** `expansion/ultimate-city-v1` · **Run ONLY on a staging server + disposable DB** (after importing `sql/migrations/2026-12-10-ultimate-expansion.sql`). All `11` expansion flags default to `"false"` — never deploy directly to production prior to completing this pass.

### Staging Enable / Instant Rollback Snippet (`server.cfg`)
```cfg
# Load after srp_families (order preserves srp_config / srp_security / srp_groups):
ensure srp_city_pulse
ensure srp_commerce
ensure srp_exploration
ensure srp_motorsports

# Flip one wave at a time during staging ("false" disables immediately without wiping DB):
setr srp_flag_cityPulseEnabled "false"
setr srp_flag_scheduledEventsEnabled "false"
setr srp_flag_civilianExpansionEnabled "false"
setr srp_flag_commerceSupplyChainEnabled "false"
setr srp_flag_explorationEnabled "false"
setr srp_flag_musicIndustryExpansionEnabled "false"
setr srp_flag_competitiveTournamentsEnabled "false"
# Keep paidTournamentsEnabled "false" unless buy-in bowling/golf brackets (replay-checked) are approved for live play:
setr srp_flag_paidTournamentsEnabled "false"
setr srp_flag_underworldExpansionEnabled "false"
setr srp_flag_civicOpportunitiesEnabled "false"
setr srp_flag_motorsportLeaguesEnabled "false"
```

### Safe Boot & Default-OFF Checks
- [ ] **E01 — Clean Cold Boot (All Flags `false`):** Boot staging FXServer with all `4` new `ensure` lines and every `srp_flag_*` unset/`"false"`. Confirm `0` server/client errors and `0.00 ms` idle across all `21` `srp_*` modules in `F8` → `resmon 1`.
- [ ] **E02 — Default-OFF Gate Check:** Run `/citypulse`, `/calendar`, `/commerce`, `/freight`, `/explore`, `/detect`, `/label`, `/concert`, `/tourney`, `/contracts`, `/certs`, and `/league` — verify every single one politely reports disabled and no extra commerce blips or radial-menu entries clutter the UI.
- [ ] **E03 — Keybind & Baseline Preservation:** Confirm `M` (NPWD), `TAB` (inventory), `G` (engine), `F5` (emotes), `F6` (hotbar), `F10` (CAD), and `` ` `` (voice) behave identically to baseline, and starter cash (`$2,500`) / bank (`$12,500`) and `qbx_properties` housing did not change.

### 1-Player Wave Walkthrough (Enable Wave Flags One at a Time)
- [ ] **E04 — City Pulse (`/citypulse`, `/pulse`, `/guide`, Radial Menu):** Enable `cityPulseEnabled`. Verify `/guide` shows **Open City Pulse** AND the radial menu (`Z` / `F1`) displays the **City Pulse** entry. Solo view shows `1` online, hides `min=2` `/crew`, shows truthful `0` live events + scheduled event count, marks entries `[Ready Now]` vs `[Needs Tool]` accurately against `TAB` inventory, sets GPS waypoints automatically on selection, and grants `$0` for opening.
- [ ] **E05 — Unified Calendar, Plaza Kiosk & City Cup (`/calendar`):** Enable `scheduledEventsEnabled`. Inspect the Legion Square Plaza Community Event Board (`198.4, -935.2, 30.7`) via `LEFT ALT`. As admin, schedule a blank-title `city_cup` (loads 3-stage template + verify per-stage GPS waypoint buttons) and a `disaster_drill` with `storm_rescue`. Launch the drill → confirm blip mirrors into `/events` and weather shifts to `THUNDER` → end drill → confirm pre-drill weather restores cleanly.
- [ ] **E06 — Atomic Seasonal Hunt:** As admin, run `/season winter`, claim one spot in `/seasonal`, confirm immediate retry rejects duplicate payout, then restore `/season none`.
- [ ] **E07 — Civilian Challenges & NPCs (`/activities`):** Enable `civilianExpansionEnabled`. Visit the Outfitter & Market Buyer and confirm lazy-spawned NPCs appear within radius and despawn cleanly when leaving. Open `/activities` → **Daily & Weekly Challenges / Gear Tiers** (verify progress bars & SFX on gather/rare/miss/sale). Complete 5 `/harvest` gathers → claim `daily_harvest` → confirm bank increases once and second click is rejected.
- [ ] **E08 — Commerce Supply Chain, Single Treasury & WAL (`/commerce`, `/freight`):** Enable `commerceSupplyChainEnabled`. Visit Grapeseed Regional Distributor, Freight Depot, and BurgerShot — confirm lazy NPCs & stacked crate pallets spawn w/ `LEFT ALT` targets. Harvest `srp_wheat` + `srp_tomato` → supply distributor (verify `+15%` low-pool bonus when pool `<6`) → test bounded NPC fallback on `srp_corn` → claim BurgerShot Supply Co-op → edit business tagline (`setBranding`) → check **treasury mode label** (`society` via `Renewed-Banking` XOR `internal`, never both!) → verify out-of-bounds price is rejected and valid price saves → order wholesale freight (note single balance debit only) → accept & haul pallet via `/freight` (verify box-carry animation/prop & route blip) → prepare `srp_gourmet_burger` (`PROP_HUMAN_BBQ` + `lib.skillCheck`) → buy 1 from storefront → confirm **only** the single authoritative treasury increased (no dual spendable balance!), check P&L audit mirror, confirm unpaid/queued refund button & admin WAL recovery menu open cleanly.
- [ ] **E09 — Exploration, Salvage, Hot/Cold Metal Detector & Codex (`/explore`, `/detect`):** Enable `explorationEnabled`. Start a shoreline metal-detect sweep → verify `w_am_digiscanner` prop, amber radius blip, accelerating hot/cold `Beep_Red`/`Beep_Green` audio cues, ground shimmer (`<6 m`), `[E]` prompt (`<2.6 m`), excavation animation + `lib.skillCheck`, and that canceling mid-sweep awards nothing. Dive to a shipwreck (pair with `qbx_divegear`) → confirm lazy sunken crate prop + `LEFT ALT` target + skill check + duplicate-salvage block. Start a 3-stage clue trail → verify golden search-radius zones and spawned satchel props (`prop_ld_case_01`) → confirm relic unlocks once in codex with progress bar.
- [ ] **E10 — Music Fame, Mastering Check, Splits UI & Concerts (`/label`, `/concert`):** Enable `musicIndustryExpansionEnabled`. Verify flag-gated `LEFT ALT` options at Record A Studios (Profile/Labels/Splits) and stage DJ booths (Concert Box Office). Record a track → confirm interactive `WORLD_HUMAN_MUSICIAN` mastering `lib.skillCheck` charges **$0** if missed. Save artist profile (verify fame tier & top-3 awards panel), register a label, open the in-menu **Lock Track Royalty Split Sheet (100%)** dialog and confirm sums `!= 10000` bps are rejected, book a concert with a direct `https://` audio URL, toggle live → verify `xsound` audio plays and `/streamer` mutes/unmutes cleanly → end concert and confirm audio stops.
- [ ] **E11 — Honest Score Validation & Bowling/Golf Replay (`/arcade`, `/sports`):** Complete one Neon Snake game (`>3 s`), one **Bowling** game (verify proof rolls submit seamlessly and UI only shows `— Recorded!` when `res.ok`), one **Golf** card, and one **8-Ball Pool** match (`>4 s`). Confirm cursor releases cleanly on `ESC` and `paidTournamentsEnabled = false` rejects creating any `buy_in > 0` tournament while allowing `$0` friendly brackets.
- [ ] **E12 — Underworld Branching Contracts & Props (`/contracts`):** Enable `underworldExpansionEnabled`. Approach the rotating Underground Contact (`g_m_y_lost_01`) and confirm `LEFT ALT` opens contracts. Confirm `0` weapon/ammo items appear, complete `dock_ledger` stages 1→3 using the spawned heist-bag props (`prop_cs_heist_bag_02`), test choosing Stage 2 **`quiet`** (harder hack → `knb_cad` priority `3`) vs **`fast`** (quick hack → `knb_cad` priority `1`), and confirm on-duty LEO receives at most **1** `knb_cad` alert. (Also test gang weekly objective increment after capturing a `/turfs` zone.)
- [ ] **E13 — Civic Hall Certifications Desk (`/certs`):** Enable `civicOpportunitiesEnabled`. Visit City Hall (`-265.0, -963.6, 31.2`) and confirm the flag-gated `LEFT ALT` Training & Certifications Desk opens `/certs` with progress bars. Confirm `commercial_freight` is blocked with only 1 distinct activity type and unlocked once standing points + 2 distinct activity types are met. Verify weekly grant claims once per week.
- [ ] **E14 — Motorsport League, OneSync Vehicle Verification & Gates (`/league`):** Enable `motorsportLeaguesEnabled`. Meet the lazy Race Marshal NPC (`s_m_y_xmech_01`). Charter a car club (bank cash; no alt currency), sponsor it as `mechanic`/`cardealer`. Try starting a trial **on foot**, as a **passenger**, and in a **helicopter** — confirm all 3 are rejected. Start `pier_sprint` (or `vinewood_hillclimb` / `elysian_circuit`) driving a catalog car → verify server derives its class automatically from `qbx_core` (not a manual picker) and renders active glowing drive-through checkpoint gates w/ SFX. Confirm exiting/swapping cars mid-run aborts cleanly, 90 s cooldown applies, a 4th same-day run logs PB with `0` extra standings points, and `/createrace` (`qbx_streetraces`) & `qbx_lapraces` remain intact.
- [ ] **E15 — Character Switch & Disconnect Persistence:** Disconnect, reconnect, and swap characters. Verify in-progress trails, contracts, time trials, metal-detector props/blips, and bound sports sessions wipe cleanly with zero leak between characters, and DB rows (challenges, commerce stock/ledger/pending refunds, codex, labels, certs, club/standings) survive relog.
- [ ] **E16 — Live `restart` & Missing Optional Deps:** Run `restart srp_city_pulse`, `restart srp_commerce`, `restart srp_leisure`, `restart srp_venues`, `restart srp_exploration`, `restart srp_motorsports`, `restart srp_civic_rep`, `restart srp_underworld` while online → verify zero orphaned NPCs/props/blips/zones/radial items and `0.00 ms` idle. Temporarily stop `xsound` and confirm `/concert` fails gracefully without script errors.

### 2-Player Multiplayer Gates (Requires 2 Connected Clients)
- [ ] **E17 — Co-op, Roster Payroll, Music Splits & Tickets (2P):** Confirm `/citypulse` reveals `/crew` at 2 players; complete a `/freight` run in a `/crew` within `120 m` (`1.25×` bonus); hire Player 2 via `/commerce` Staff Roster & Payroll UI and pay a wage (confirm unregistered CID is rejected first, and debit hits **only** the single authoritative treasury); tip a 70/30 split track twice in one day (exact split payouts; unique stream increments only once; test offline producer `claimSplitRoyalties`); buy & redeem a `/concert` ticket once (second scan rejected) and claim box-office revenue.
- [ ] **E18 — Bound Sports Tournament & Replay Gate (2P):** With `competitiveTournamentsEnabled = "true"` and `paidTournamentsEnabled = "false"`, run a `$0` friendly pool or bowling bracket end-to-end (confirm start blocks at 1 player and casual scores cannot satisfy a bound attempt). *(Optional staging test only: flip `paidTournamentsEnabled = "true"`, confirm paid `pool` is still blocked while paid `bowling` requires full 10-frame roll replay, allows only 1 submission per entrant via `startTournamentMatch`, settles exact `$1,000` escrowed pot with zero faucet, rejects duplicate claim, and refunds `$500` on Cancel — then reset `paidTournamentsEnabled = "false"`.)*
