# Ultimate FiveM City — Guided Staging Playtest Walkthrough

**Branch:** `expansion/ultimate-city-v1` · **Economy Profile:** `balanced_community` (`$2,500` cash / `$12,500` bank, untouched)  
**Isolated Staging DB:** `127.0.0.1:3310` (`srp_staging` for baseline/expansion · `srp_staging_racing` for `cw-racingapp` A/B test)  
**Bug Reporting:** Copy any block from [staging-bug-report-template.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-bug-report-template.md) and paste it with the Stop ID (e.g. `L2-03`).  
**Baseline Regression Checklist:** Legacy `T01–T30` & `E01–E18` remain in [playtest-guide-and-checklist.md](file:///c:/Users/Shadow/Desktop/fivem/docs/playtest-guide-and-checklist.md).

> Every coordinate, NPC model, item name, price, command, and control below was pulled directly from repository source files. Every new mechanic can be reached naturally in-world (via NPCs, props, `LEFT ALT` third-eye, radial menu, and GPS blips); slash commands are optional shortcuts.

---

## 0. Start, Connect & Quick Controls

### Start & Stop Commands (PowerShell from `C:\Users\Shadow\Desktop\fivem`)

| Goal | Command | FiveM `F8` Connect |
| :--- | :--- | :--- |
| **Play full expansion** *(10 flags ON, `paidTournamentsEnabled` OFF, `/stage` ON)* | `.\scripts\staging-start.ps1` | `connect 127.0.0.1:30125` |
| **Same, with live console window** *(handy for `add_principal player.1 group.admin`)* | `.\scripts\staging-start.ps1 -Foreground` | `connect 127.0.0.1:30125` |
| **Test default-OFF parity** *(all 11 expansion flags OFF, `/stage` OFF)* | `.\scripts\staging-start.ps1 -Mode disabled` | `connect 127.0.0.1:30125` |
| **Test `cw-racingapp` v6.2.11 isolated** *(crypto OFF, separate DB, Qbox races excluded)* | `.\scripts\staging-start.ps1 -Mode racing-cw` | `connect 127.0.0.1:30126` |
| **Check running status & error counts** | `.\scripts\staging-status.ps1` | — |
| **Stop staging cleanly** *(keeps your staging database)* | `.\scripts\staging-stop.ps1` | — |
| **Wipe & re-seed the staging DB for the chosen mode** | `.\scripts\staging-start.ps1 -ResetDb` | — |

*(Private access: staging binds to `127.0.0.1` and sets `sv_master1 ""` so it never advertises publicly. Only pass `-AllowRemote` when temporarily inviting a trusted friend on your TCP+UDP port.)*

### Exact FiveM Connection Steps
1. Open **PowerShell** in `C:\Users\Shadow\Desktop\fivem` and run `.\scripts\staging-start.ps1` (or add `-Foreground` the first time).
2. Wait for the `SRP PRIVATE STAGING READY` banner (~15–25 seconds).
3. Launch **FiveM** (builds stay aligned to `sv_enforceGameBuild 3258`).
4. Press **`F8`** to open the client console, type `connect 127.0.0.1:30125`, and press **Enter** (use `127.0.0.1:30126` in `racing-cw` mode).
5. Press **`F8`** again to close the console, then create or select a staging test character (production `qbox_prod` is never touched).

### Granting Yourself Admin for `/stage` (One-Time Setup)
`srp_staging_tools` lives outside `resources/` and requires **5 server-side staging locks + ACE `group.admin`** (impossible to trigger in production; all actions are audited; **no gameplay validation is bypassed**).
- **Quick session grant:** Launch with `-Foreground`, join the city, and type in the console: `add_principal player.1 group.admin`
- **Persistent staging grant:** Add `STAGING_ADMIN_IDENTIFIER=identifier.license:<your_license_id>` to your gitignored `.local/.env.local` (or add `add_principal` to `.local/server-data/permissions.cfg`).
- Once granted, run **`/stage`** (alias `/stagekit`) to jump directly to any stop below, grab non-weapon gear packs (`starter_gear`, `farm_crops`, `underworld_tools`, `crafting_ores`), add test bank funds (up to `$50,000`/click), spawn catalog vehicles with keys (`sultan`, `adder`, `futo`, `bifta`, `bati`, `benson`, `dinghy`), boost skill XP, seed 4 distinct civic actions (`+140` pts), swap jobs/gangs, inspect/migrate commerce treasuries, or revive/refill hunger & thirst.

### Core Controls Quick-Card *(0 new default keybinds added)*
| Key | Action | Key | Action |
| :--- | :--- | :--- | :--- |
| **`LEFT ALT`** | Third-eye (`ox_target`) | **`TAB`** / **`K`** | Inventory / Secondary inventory |
| **`E`** | Context interact / fuel / dig | **`1–5`** / **`F6`** | Hotbar slots / Peek hotbar |
| **`Z`** / **`F1`** | Radial menu *(incl. City Pulse)* | **`X`** | Cancel progress bar / emote |
| **`M`** | NPWD Smartphone *(or `/phone`)* | **`I`** | HUD settings menu |
| **`G`** / **`L`** | Engine toggle / Lock vehicle | **`H`** | Search parked NPC car for keys / hands up |
| **`B`** | Seatbelt / Point | **`F5`** | Emotes (`scully_emotemenu`) |
| **`F10`** | `knb_cad` MDT / Dispatch | `` ` `` / **`CAPS LOCK`** | Voice range / Radio PTT (`=`, `,`, `.`) |

---

## Loop 1 — Legion Square & Downtown Core *(~12 min)*

Start right after spawning at Legion Square.

| ID | Category | Where to Go (`x, y, z`) | How to Interact | What Should Happen (Pass Criteria) | Bugs to Watch For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **L1-01** | **Onboarding & City Pulse** | Anywhere in Legion (`198.4, -935.2, 30.7`) | Open `/guide` (click **Open City Pulse**), open Radial Menu (`Z`/`F1` → **City Pulse**), or run `/citypulse` (`/pulse`). Also check `/keys`. | Shows truthful online player count (`1` when solo), hides `min=2` `/crew`, displays truthful live & scheduled event counts, marks activities `[Ready Now]` vs `[Needs Tool]` based on `TAB`, places a GPS waypoint automatically on select, and grants **`$0`** for opening. | Fake attendance numbers; `/crew` showing at 1 player; radial entry missing; money changing on browse. |
| **L1-02** | **Scheduled Community Events & Kiosk** | Legion Square Plaza (`198.4, -935.2, 30.7`) | Hold **`LEFT ALT`** on the Plaza Community Event Board kiosk (or run `/calendar`). | Opens unified calendar. As admin, schedule a `city_cup` with blank title → auto-loads 3 stages (`Legion`, `Del Perro Pier`, `Galileo`) with clickable per-stage GPS waypoint buttons. Schedule a `disaster_drill` (`storm_rescue`), launch it → weather shifts to `THUNDER` and mirrors into `/events` → end it → pre-drill weather restores cleanly. | Weather stuck on `THUNDER` after ending drill; missing kiosk target zone; duplicate `/events` blips. |
| **L1-03** | **Arcade Games & Seasonal Hunt** | Legion Square Arcade Lounge (`204.2, -918.5, 30.7`) | Hold **`LEFT ALT`** or run `/arcade`. Play **Neon Snake**, **Reflex Target**, or **Memory Flash** (`>3 s`). *(Optional admin: `/season winter` → `/seasonal` claim Legion Fountain → retry fails → `/season none`.)* | Clean NUI canvas, submits score using automatic citizenid-bound session token, cursor releases cleanly on `ESC`. Casual result saves without fake `verified` claim. | Stuck mouse cursor after `ESC`; valid `>3 s` score rejected; duplicate seasonal payout. |
| **L1-04** | **Vehicle Rentals** | Legion Square Rentals (`215.2, -809.8, 30.7`) | Hold **`LEFT ALT`** on kiosk (or `/rentals`). Rent a bike or **Karin Sultan (`$1,100`)**. | Vehicle spawns at `219.8, -804.6, 30.7` with keys automatically assigned. Returning grants the rounded 40% deposit refund. | Missing keys (forced to hotwire); duplicate spawns; return failing to delete car. |
| **L1-05** | **Outfitter NPC & Construction Job** | Outfitter (`170.6, -985.5, 30.1`) → Alta Build Site (`-165.4, -1068.2, 30.1`) → Foreman (`-148.5, -1028.1, 27.3`) | Confirm lazy-streamed Outfitter NPC (`LEFT ALT` → Fishing Rod `$350`, Pickaxe `$450`, Skinning Knife `$400` — or grab `starter_gear` in `/stage`). At Alta site run `/build` (skill check + progress bar). Sell haul via Foreman NPC `LEFT ALT`. Check `/activities` → **Challenges / Gear Tiers**. | Outfitter & Buyer NPCs stream in when nearby and despawn when far away. Gather/rare/miss/sale SFX play. Items show valid PNG icons in `TAB`. `/skills` Construction XP rises. Progress bars render on challenges (`Lv.3 / 6 / 9` tier display). | Floating/duplicated NPCs; missing item icons; cash mismatch on Foreman sale. |
| **L1-06** | **Bean Machine Co-op & Existing Cafe** | Bean Machine (`120.8, -1038.4, 29.3`) | Hold **`LEFT ALT`** on lazy Steward NPC (`a_f_y_business_01`) or `/commerce`. *(Also check nearby baseline `/venues` counter `121.4, -1038.2, 29.3`.)* | Displays `Co-op Treasury` (`internal` persisted mode by default), `$2,000` starting balance, `$12,000` claim fee, tagline, and reputation tier. Existing `/venues` snack counter still sells Espresso `$30` / Sandwich `$28` untouched. | Broken target menu; overlapping prompt blocking baseline cafe counter. |
| **L1-07** | **Civic Certifications Desk** | City Hall Services (`-265.0, -963.6, 31.2`) | Hold **`LEFT ALT`** → **Training & Certifications Desk** (or `/certs`, plus `/civic` for standing). | Before seeding: `Commercial Freight License` (`$500`) blocks unless standing points AND `>=2` distinct positive activity types are met. Run `/stage` → **Seed Diverse Civic Standing (+140 pts)**, then purchase `Commercial Freight License` (`$500`) and claim the weekly **DOT Clean-Logistics Stipend (`$750`)** — clicking claim a 2nd time rejects. | Cert purchasable with only 1 activity type; weekly stipend double-claiming; progress bar clipped. |
| **L1-08** | **Police, EMS, Fire, DOJ, Family & Tickets** | Courthouse (`-544.9, -204.4, 38.2`) · Pillbox (`294.6, -607.2, 43.3`) | Use `/stage` → **Switch Staging Job** to test: `police` (`F10` `knb_cad`, `/911 test`), `ambulance`/`fire` (`SAFR` CAD tab), `lawyer` → `/docket` file a case → confirm judge ruling blocked → switch to `judge` → schedule/rule case. Test `/ticket` & `/tickets`, and `/family` create/notice/disband. | Single `knb_cad` dispatch active (`srp_dispatch_lite` silently in standby). Role checks block lawyer from issuing judicial verdict. Switch back to `unemployed` when done. | Duplicate 911 alerts; `F10` failing to open or trap mouse; lawyer able to rule own case. |
| **L1-09** | **Upstream City Job Depots (Spot-Check)** | Bus (`462.22, -641.15, 28.45`) · Taxi (`909.5, -177.35, 74.22`) · Garbage (`-313.84, -1522.82, 27.56`) | Optional quick check of clock-on, vehicle spawn, and `/endshift` (`srp_groups`). | Duty vehicle spawns with keys, job loop starts, vehicle return removes vehicle, `/endshift` ends shift cleanly without quitting server. | Vehicle return silently failing to despawn (`sv_protectServerEntities`); lingering job blips. |

---

## Loop 2 — Del Perro, Vespucci & West Coast *(~12 min)*

Drive west (or `/stage` → **Teleport → Loop 2: West Coast**). Grab `starter_gear` + spawn `sultan` in `/stage` if needed.

| ID | Category | Where to Go (`x, y, z`) | How to Interact | What Should Happen (Pass Criteria) | Bugs to Watch For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **L2-01** | **Fishing & Fish Buyer** | Del Perro Pier (`-1850.5, -1248.5, 8.6`) · Buyer: La Spada (`-1038.4, -1397.1, 5.5`) | Equip/carry `srp_fishingrod` and run `/fish` (or `/activities`). | Skill check + animation + SFX, adds Bass/Trout/Salmon/rare Golden Carp with valid icon and `Fishing` XP. | Stuck fishing rod prop after canceling with `X`. |
| **L2-02** | **Motorsports League & Time Trials** | Race Marshal NPC `s_m_y_xmech_01` at Del Perro Pier (`-1655.6, -1066.3, 12.2`) | Hold **`LEFT ALT`** on Marshal (or `/league`). Charter a Car Club (bank cash — zero racing crypto). Switch temporarily to `mechanic` in `/stage` to test sponsoring your club. Test **negative checks**: try starting `Del Perro Coastal Sprint` **on foot** (rejected). Now drive the `sultan` (Class A derived automatically via `qbx_core:GetVehiclesByHash`) through glowing CP1 → CP2 (`-1355.4, -1580.2, 4.2`) → CP3 (`-812.4, -1211.6, 6.9`). | Auto-class shows `A` (never a manual dropdown). Active-only glowing drive-through gates + audio chimes guide the sprint. Finishes cleanly and adds `+15` Class A standings points (exiting car mid-run aborts cleanly; 90 s cooldown before retry; 4th run in a UTC day logs PB with `0` extra points). | Gate marker failing to trigger at driving speed; Marshal NPC missing; lingering checkpoint blip after exit/abort; high idle `resmon` after trial ends. |
| **L2-03** | **Interactive Metal Detecting** | Vespucci South Shoreline (`-1355.4, -1580.2, 4.2`) *(or Del Perro North `-1912.6, -860.4, 5.1`)* | Run `/detect` (or `/explore` → shoreline metal detect). Walk inside the amber search radius listening to audio pings. | Character holds `w_am_digiscanner`. `Beep_Red` → `Beep_Green` pings accelerate as you approach the hidden target. Ground shimmer appears `<6 m`. Press **`[E]`** `<2.6 m` → `WORLD_HUMAN_GARDENER_PLANT` + `lib.skillCheck` → awards scrap/iron/copper/diamond ring/vintage Rolex. Canceling mid-sweep awards nothing. | Prop stuck in hand after cancel; beeps continuing after finishing; `[E]` prompt stuck on screen; target spawning underwater/inside building. |
| **L2-04** | **Sports, Bowling/Golf Replay & Tournament Gate** | Bowling (`-1642.5, -1085.2, 13.0`, `$50`) · Basketball (`-1275.4, -1529.2, 4.3`, `$20`) · Tennis (`-1173.4, -1622.8, 4.4`, `$25`) · Golf (`-1367.8, 56.4, 54.1`, `$75`) | Hold **`LEFT ALT`** or `/sports`. Play **1 full Bowling game** (10 frames) and **1 Golf card** (or Basketball/Tennis). Then open **`/tourney`**: try creating a `$500` buy-in bracket (must be **BLOCKED** because `paidTournamentsEnabled = false`), then create a **`$0` friendly bracket** (allowed; starting with 1 player blocked). | Bowling submits full `rolls` proof and Golf submits `strokes` proof transparently for deterministic server replay (`— Recorded!` displays **only** when `res.ok`). Cursor releases on `ESC`. Paid buy-ins remain locked OFF. | Valid finished bowling game rejected by replay scorer (report the frame rolls!); `— Recorded!` appearing on an error; stuck NUI focus. |
| **L2-05** | **Housing & Apartments (Preservation)** | Del Perro Heights (`-1447.35, -537.84, 34.74`) | Hold **`LEFT ALT`** on apartment door marker. | `qbx_properties` interaction opens identically to baseline with **no** recurring upkeep/rent charges (G4). | Missing door target or unexpected fee prompt. |
| **L2-06** | **BurgerShot Supply Co-op** | BurgerShot (`-1193.2, -891.5, 14.0`) | Note lazy Steward NPC (`u_m_y_burgerdrug_01`) — you'll supply, haul to, cook at, and shop here during **Loop 4**. | Target responds cleanly (`internal` persisted treasury, `$2,500` balance, `$15,000` claim price). | Overlaps with baseline Burger Shot counter (`-1193.2, -894.5, 14.0`). |

---

## Loop 3 — Vinewood, Rockford Hills & Nightlife *(~10 min)*

Head inland north-east (or `/stage` → **Teleport → Loop 3: Vinewood**).

| ID | Category | Where to Go (`x, y, z`) | How to Interact | What Should Happen (Pass Criteria) | Bugs to Watch For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **L3-01** | **Vehicle Customization & Repair** | Vinewood LS Customs (`-335, -135, 38.6`) *(teleport lands outside at `-355, -135, 38.6`)* · Also Airport LSC (`-1155, -2008, 13.15`) | Drive a car into the bay and press **`E`**. Apply a paint color or repair, then drive for 20 seconds. | Prompt stays stable, mouse/camera (`dragcam`) releases on exit, cash deducts accurately, and repair persists (`vehiclehandler`). | Flickering prompt; stuck garage door or camera; damage snapping back after driving. |
| **L3-02** | **Recording Studio Mastering Check** | Record A Studios (`-835.4, -231.5, 37.2`) | Hold **`LEFT ALT`** → **Record a Single (`$250`)**. Try **intentionally failing** the `lib.skillCheck` once, then succeed on the 2nd attempt. Check `/charts` and try tipping your own track. | `WORLD_HUMAN_MUSICIAN` plays during mastering. Missing the skill check charges **`$0`**. Passing mints `srp_demo_tape` (`TAB`), adds track to `/charts`, and blocks self-tipping. | Fee deducted on missed skill check; missing `srp_demo_tape` icon; animation stuck. |
| **L3-03** | **Artist Profile, Fame, Labels & 100% Royalty Splits** | Record A Studios (`-835.4, -231.5, 37.2`) | Use flag-gated **`LEFT ALT`** → **Artist Profile / Labels / Splits** (or `/label`). Save artist profile, inspect **Fame Tier** (`Bedroom Artist` → `City Icon`) & top-3 awards panel, register a record label (`$2,000`), and open **Lock Track Royalty Split Sheet (100%)**. | Submitting a split summing to `!= 10000` bps (e.g. 60%) is rejected. Locking a `10000` bps split succeeds and blocks subsequent edits. | Dialog unable to list newly recorded track; BPS math confusion; splits editable after locking. |
| **L3-04** | **Nightclubs, DJ Booth, Concerts & 8-Ball Pool** | Tequi-la-la (`-562.2, 286.6, 82.2` · DJ booth `-556.0, 285.2, 82.2` · Pool `-560.4, 279.6, 82.2`) *(also Bahama Mamas `-1388.4, -588.2, 30.2`)* | Hold **`LEFT ALT`** at the DJ booth → **Concert Box Office** (or `/concert`). Book a concert using a direct `https://` audio stream URL (non-HTTPS rejected). Toggle live, toggle **`/streamer`** mute off/on, try buying your own ticket (blocked), then end concert. Play a quick match of **8-Ball Pool (`$35`)** at the pool table. | Positional `xsound` plays smoothly within `32 m`, `/streamer` mutes/unmutes immediately, ending concert stops audio cleanly. Existing `/venues` bar drinks (`$10–$55`) still work. | Audio not stopping when concert ends; `/streamer` not suppressing concert audio; host able to buy own ticket. |
| **L3-05** | **Vinewood Hillclimb (Optional)** | Start: `372.4, 268.2, 103.0` | Run `/league` → `Vinewood Observatory Hillclimb` (CP2 Vinewood Sign Ridge `722.5, 1196.4, 326.0` → CP3 Galileo Observatory `-425.2, 1122.4, 325.9`). | Same auto-class + drive-through glowing gate flow over mountain elevation. *(Watch for unreachable off-road checkpoint heights and report any awkward coord!)* | Checkpoint placed on steep ledge/fence or above road plane. |

---

## Loop 4 — Grapeseed → City Supply Chain, Co-op & Exploration *(~15 min)*

This tests the complete vertical slice **Farmer → Distributor → Truck Driver → Restaurant Kitchen → Customer** plus persistent treasury safety.

| ID | Category | Where to Go (`x, y, z`) | How to Interact | What Should Happen (Pass Criteria) | Bugs to Watch For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **L4-01** | **Farming (or Crop Bundle) & Challenges** | Grapeseed Crop Field West (`2041.2, 4915.4, 41.0`) | Run **`/harvest`** 5 times (zero tools required). Open `/activities` → claim `daily_harvest` (`+$450` bank). *(For speed on the supply chain, grab `farm_crops` in `/stage` too.)* *(Optional nearby: Mining at Davis Quartz `2953.5, 2791.2, 40.8` `/mine`, Hunting at Paleto Forest `-769.2, 5595.6, 33.5` `/hunt`.)* | Gathers `srp_wheat`, `srp_tomato`, `srp_corn` (rare `srp_pumpkin`) with progress bar + SFX. `daily_harvest` deposits `+$450` bank once and blocks a 2nd claim. | Wrong skill XP category; duplicate challenge payout. |
| **L4-02** | **Regional Distributor & Low-Pop NPC Fallback** | Grapeseed Regional Food Distributor (`1708.5, 4786.2, 42.0`) | Hold **`LEFT ALT`** on lazy Broker NPC (`s_m_m_gardener_01`) beside crate pallet (`prop_boxpile_07d`). Supply `srp_wheat` and `srp_tomato`. Also test **Emergency NPC Fallback** on a raw item below `15` stock. | Bank increases (notes `+15% high-demand bonus!` whenever distributor pool started `<6`). Distributor pool stock increments accurately. Fallback tops pool up to `15` (bounded surcharge + 300 s cooldown). | Items taken without payout; fallback bypassing 15-unit cap or cooldown. |
| **L4-03** | **Claim Business, Branding, Prices & Wholesale Order** | Anywhere via `/commerce` or at BurgerShot (`-1193.2, -891.5, 14.0`) | Use `/stage` → **Add Test Bank Funds (`$25,000`)** if short. Open BurgerShot Supply Co-op → **Claim for `$15,000` bank**. Edit storefront **Tagline**. Open **Set Price: Gourmet Burger** — verify bounds `$60–$260` (e.g. set `$130`). Place **Wholesale Freight Orders** for `4x Wheat` (`$208`) and `4x Tomatoes` (`$296`). Check **View Accounting Mirror (P&L)**. | Claim deducts `$15,000` bank. Persisted `Co-op Treasury (internal)` drops from `$2,500` by the exact wholesale cost (`$504` → `$1,996`). Both freight contracts appear on `/freight`. | Unable to edit price after claiming; balance mismatch; wholesale order accepted when distributor is empty. |
| **L4-04** | **Freight Pickup & Hauling Delivery** | Distributor (`1708.5, 4786.2, 42.0`) OR Port Freight Exchange (`1208.6, -3115.2, 5.5`) → BurgerShot (`-1193.2, -891.5, 14.0`) | Open `/freight` (or **`LEFT ALT`** on Dock Dispatcher `s_m_m_dockwork_01` / Distributor). Accept both BurgerShot contracts. Notice crate-carry animation (`anim@heists@box_carry@` + `prop_cs_cardbox_01`) and route blip. Spawn a `benson` via `/stage` (or drive your own car) to BurgerShot and sign off delivery. | Contract completes once (duplicate blocked), BurgerShot raw stock rises by `+4` wheat and `+4` tomatoes, driver tier/runs/rep increment, and delivery fee pays to bank (with `+15%` bonus if you hold `Commercial Freight License`, and `1.25×` when in a `/crew` within `120 m`). | Box prop glued to hands after delivery or entering vehicle; route blip remaining after completion; unable to complete when standing right next to NPC. |
| **L4-05** | **Kitchen Prep, Storefront Checkout & Persistent Treasury Check** | BurgerShot (`-1193.2, -891.5, 14.0`) | Hold **`LEFT ALT`** → **Prepare Gourmet Burger** (`2` batches → `4x` Gourmet Burger; `PROP_HUMAN_BBQ` + `lib.skillCheck`). Buy `1x Gourmet Burger` at `$130`. Check `TAB` icon, `reputation` (`+2`), P&L mirror (`Rev: $130`), and **Admin: Run WAL Transaction Recovery** (`0` issues). | Single persisted treasury increments strictly by `+$130` (`$2,126`). Missing the kitchen skill check leaves ingredients untouched. *(Optional admin treasury-migration check: open `/stage` → **Commerce Treasury Tools** → create `$0` `burgershot` society account → verify `burgershot` **STAYS** `internal` with no silent auto-switch → click **Migrate -> society** → verify full `$2,126` transfers and audits cleanly!)* | Raw stock deducted on missed skill check; dual balance incremented; silent switch when creating society account. |
| **L4-06** | **3-Stage Clue Treasure Trail & Codex** | Start anywhere via `/explore` → **Lost Railway Manifest** *(or **The Smuggler's Compass**)* | Follow the golden `AddBlipForRadius` search zone to Stage 1 (`Alta -165.4, -1068.2, 30.1`), Stage 2 (`Davis Quartz 2953.5, 2791.2, 40.8`), Stage 3 (`Alamo Sea Dock 1306.8, 4227.6, 33.9`). *(Smuggler's Compass: Del Perro Pier `-1664.2, -1126.5, 13.0` → Galileo `-425.2, 1122.4, 325.9` → Paleto Church `-244.6, 6235.4, 31.5`.)* Inspect the spawned satchel prop (`prop_ld_case_01`) via **`LEFT ALT`**. | Golden radius zone updates per stage, satchel prop responds cleanly, Stage 3 unlocks a unique rare relic in the codex (progress bar increments) + bank bonus. | Satchel spawning underground/inside prop; radius blip not clearing after advancing; rapid teleporting between stages may legitimately trip the `120 m/s` anti-teleport check on salvage/detect — drive or wait briefly if testing consecutively. |
| **L4-07** | **Cooperative Work (`/crew`)** *(2P)* | Any gathering activity, distribution, or `/freight` run | Create a crew via `/crew`, invite Player 2, stay within **`120 m`** during sale or freight delivery. | Payout displays `1.25×` co-op bonus. Test `/endshift` / leaving crew afterward. | Bonus missing inside `120 m` or still firing across the map. |

---

## Loop 5 — Industrial South, Docks, Salvage & Underworld *(~12 min)*

Teleport via `/stage` → **Loop 5: Docks & Crime** (grab `underworld_tools` & `crafting_ores` in `/stage` — **zero firearms**).

| ID | Category | Where to Go (`x, y, z`) | How to Interact | What Should Happen (Pass Criteria) | Bugs to Watch For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **L5-01** | **Underwater Shipwreck Salvage** | Elysian Breakwater Barge (`88.5, -2850.6, -9.5` — surface TP at `z = 2.0`) · *(Also Chumash `-3420.4, 965.2, -14.0`, deep wrecks Paleto `-2840.2, 2410.5, -18.0` & Humane `3880.1, 3045.8, -22.0`)* | Use `diving_gear` from `TAB`, dive to the wreck, locate the lazy-spawned sunken wooden crate (`prop_box_wood02a_pu`), hold **`LEFT ALT`** → complete `lib.skillCheck` (or `/explore`). | Awards copper/steel/aluminum/gold chain/rare gold bar. Trying to salvage the same wreck immediately in the same rotation is rejected. Canceling mid-progress awards nothing. *(Also pairs with baseline `qbx_diving` starting at `-1684.13, -1068.91, 13.15`.)* | Crate floating above seafloor or buried in hull; oxygen bar ignoring `diving_gear`; third-eye hard to hit underwater. |
| **L5-02** | **Elysian Docklands Technical Run & `qbx_truckerjob`** | Freight Exchange (`1208.6, -3115.2, 5.5`) · Truck Shed (`153.0, -3211.68, 5.91`) | Optional: run `/league` → `Elysian Docklands Technical Run` (CP2 `846.4, -2362.1, 30.3` → CP3 `164.2, -2520.4, 6.0`). Spot-check baseline `qbx_truckerjob` at Truck Shed. | Existing `qbx_truckerjob` preserved alongside `/freight`. | Marker overlap at dock gate. |
| **L5-03** | **Rotating Black Market NPC & Crafting Bench** | Check `/contracts` hint or rotating spot (`cypress_dock` `846.4, -2362.1, 30.3` · `la_mesa_alley` `712.8, -969.4, 30.4` · `del_perro_sub` `-1154.2, -1521.6, 4.4` · `sandy_shack` `1982.6, 3781.4, 32.2`) · Bench: Cypress Foundry (`1112.4, -2008.2, 31.0`) | Hold **`LEFT ALT`** on lazy Underground Contact NPC (`g_m_y_lost_01`) and on the Cypress Foundry Crafting Bench (`1112.4, -2008.2, 31.0`). | Black market displays scarcity-priced tools (lockpick `$350` → thermite `$3,200`, **zero excess firearms**), plus flag-gated contracts entry. Crafting bench shows all 5 recipes (Lockpick ×2, Advanced Lockpick, Electronic Bypass Kit, Thermite, Vehicle Repair Kit) and consumes exact ores atomically. | Contact NPC not visible at active rotation spot; bench consuming partial ores on failure. |
| **L5-04** | **3-Stage Branching Criminal Contracts (`/contracts`)** | Contact NPC or `/contracts` → **Cypress Manifest Lift** (`minLevel 1`): S1 `846.4, -2362.1, 30.3` → S2 `1112.4, -2008.2, 31.0` → S3 `712.8, -969.4, 30.4` | Start `Cypress Manifest Lift`. Follow blips to the spawned heist-bag prop (`prop_cs_heist_bag_02`) at each stage and hold **`LEFT ALT`**. At **Stage 2**, pick **`quiet`** (harder hack → `knb_cad` priority `3`) or **`fast`** (quick hack → priority `1`). | Hack audio SFX plays, Stage 3 pays out + Criminal XP with **zero firearms/ammo minted**, and on-duty LEO receives at most **1** `knb_cad` alert on Stage 2. | Heist bag prop missing/unreachable; multiple duplicate CAD alerts; prop lingering after completion. |
| **L5-05** | **Vehicle Boosting (`/boost`) & Gang Turfs (`/turfs`)** | Anywhere (`Grove Turf`: `105.4, -1939.2, 20.8`) | Run `/boost` → start a **Class D** boost (`0` police required), steal target car, bypass ignition, deliver to chop drop-off. Run `/turfs`: confirm blocked as `unemployed`, then switch to `ballas` via `/stage` and inspect capture availability. | Boost spawns server-owned vehicle, despawns cleanly at drop-off, awards cash + `srp_car_parts` + Criminal XP. `6` turf zones render cleanly with 30-min anti-offline-wipe cooldown after capture. | Boost car spawning locked/inside wall; turf capturable without gang membership. |
| **L5-06** | **Existing Qbox Criminal Resources (Preserved)** | Store/House/Truck/Jewelry/Bank robberies · Scrapyard (`2403.51, 3127.95, 48.15`) | Optional quick spot-check that robbery prompts & `qbx_scrapyard` remain unmodified. | Single `knb_cad` alert pipeline, preserved scarcity. | Any missing item or script error in `F8`. |

---

## Loop 6 — Isolated Racing A/B Comparison *(Owner Decision G1)*

Never runs competing racing scripts against the same database.

### Part A — Current Racing Stack (`-Mode enabled`, Port `30125`, DB `srp_staging`)
1. Test `srp_motorsports` (`/league` — Marshal NPC, car club, glowing drive-through sprint gates, automatic Qbox vehicle class).
2. Test `qbx_streetraces`: run `/createrace` (drop quick street race start/end), `/startrace`, `/quitrace` / `/stoprace`.
3. Note `qbx_lapraces` (phone/editor race flow) usability, UI clarity, lack of ghosting/drift/ELO.

### Part B — Candidate Stack (`cw-racingapp v6.2.11` + `cw-performance v3.0`)
1. Run in PowerShell:
   ```powershell
   .\scripts\staging-stop.ps1
   .\scripts\staging-start.ps1 -Mode racing-cw
   ```
   *(Uses separate port **`30126`**, separate runtime folder `.local/staging/fx-racing-data/`, separate database **`srp_staging_racing`** pre-seeded with curated `default_tracks.sql`, excludes `qbx_lapraces` & `qbx_streetraces`, keeps crypto completely **OFF** with `'bank'` payouts, and unbinds `cw-performance`'s `LMENU` key so `LEFT ALT` stays dedicated to `ox_target`.)*
2. Reconnect in FiveM (`F8`): `connect 127.0.0.1:30126`.
3. Spawn a `sultan` or `futo` via `/stage`. Test **`/checkscore`** in chat to see `cw-performance`'s dynamic vehicle PI & class readout.
4. Open `/stage` → **Open CW Racing App Tablet (G1 Eval)** (golden flag icon at top).
   - Create a racer profile inside the tablet (or in server console: `createracinguser god 1 TestRacer`).
   - Confirm the **Crypto menu is hidden / disabled** and race buy-ins/payouts show **Bank / Cash** (zero `RAC`).
   - Pick a curated track (e.g. `Elysian`), host a race or solo time trial, inspect the **UI tablet, countdown, tire-pile checkpoints, ghosting toggle, drift mode toggle, ELO/leaderboard tabs, and track editor**.
   - Check `F8` → **`resmon 1`** both **idle** (outside a race) and **during** an active race.
5. Check `LEFT ALT` still opens `ox_target` with zero conflict from `cw-performance`.
6. Record your verdict in [staging-bug-report-template.md](file:///c:/Users/Shadow/Desktop/fivem/docs/staging-bug-report-template.md) and return to normal staging anytime with `.\scripts\staging-start.ps1`.

---

## Loop 7 — Infrastructure, Relog, Restart & Default-OFF Spot-Checks *(~5 min)*

| ID | Check | Steps | Pass Criteria |
| :--- | :--- | :--- | :--- |
| **L7-01** | **Disconnect / Reconnect Persistence** | Disconnect from FiveM and reconnect to `127.0.0.1:30125`. *(Bonus: also test swapping mid-metal-detect or mid-time-trial.)* | Cash, bank, `TAB` items/icons, `/skills` XP, `/charts` tracks, `/commerce` ownership/stock/ledger/tagline, relic codex, labels, certs, and car club all persist. Active sweeps/trials/sessions wipe cleanly with zero stuck props/blips. |
| **L7-02** | **Banking Outage Fail-Closed Check** *(if migrated to `society`)* | In live `-Foreground` console, run `stop Renewed-Banking`, open `/commerce` → BurgerShot, attempt to buy or place a wholesale order, then `ensure Renewed-Banking`. | UI displays `UNAVAILABLE (paused)` and disables finance buttons; server rejects mutations with `treasuryUnavailable = true` and **never** silently spends internal `srp_commerce_businesses.balance`. Operations resume cleanly once `Renewed-Banking` restarts. |
| **L7-03** | **Live Resource Restart & `resmon 1`** | Run `restart srp_city_pulse`, `restart srp_commerce`, `restart srp_exploration`, `restart srp_motorsports`, `restart srp_venues`, `restart srp_leisure`, `restart srp_underworld`, `restart srp_civic_rep`. Open `F8` → `resmon 1`. | Zero duplicate NPCs, props, blips, `ox_target` zones, or radial-menu entries. Idle readings target `0.00 ms` across all `21` custom `srp_*` modules when standing away from active prompts. |
| **L7-04** | **Default-OFF Mode Parity** | Run `.\scripts\staging-start.ps1 -Mode disabled`, connect to `127.0.0.1:30125`, test `/citypulse`, `/commerce`, `/explore`, `/league`, `/stage`. | Every expansion command politely reports disabled, `/stage` is not loaded, and baseline city runs with zero visual or balance change. |
| **L7-05** | **2-Player Checks** *(when a friend joins)* | `/citypulse` reveals `/crew`; `/commerce` Staff Roster & Payroll (unregistered CID rejected, hired friend paid from single treasury); `/charts` fan tip on 70/30 split track (unique stream counts once/day); `/concert` ticket purchase & single-use scan; `/tourney` `$0` friendly bracket flow. | Every payout reconciles cleanly with zero duplication. |

---

## Rollback & Cleanup Procedure
- **Stop staging without losing data:** `.\scripts\staging-stop.ps1`
- **Reset a staging database cleanly:** `.\scripts\staging-start.ps1 -ResetDb` (or `-Mode racing-cw -ResetDb`) — never touches `qbox_prod`.
- **Disable a single feature flag immediately on staging:** Edit the corresponding `setr srp_flag_<name> "false"` and restart that resource (every `GetFeatureFlag()` reads live ConVars).
- **Disable `srp_staging_tools`:** Pass `-DevTools:$false` (always forced off in `-Mode disabled`, and physically stored outside `resources/` so it cannot deploy to production).
- **Revert the Phase 3 workstreams in Git:** Each workstream sits in its own commit on `expansion/ultimate-city-v1` (see [ultimate-expansion-changelog.md](file:///c:/Users/Shadow/Desktop/fivem/docs/ultimate-expansion-changelog.md)); `main` (`3294ca2`) and the live VPS are completely untouched.
- **Remove all local staging runtime data & downloaded racing candidate:** Run `.\scripts\staging-stop.ps1`, detach junctions by re-running `Clear-StagingResourcesTree` (never run recursive delete across an active Windows junction in PowerShell 5.1; first remove `.local\staging\fx-data\resources` and `.local\staging\fx-racing-data\resources` junctions using `cmd /c rmdir`), then delete `.local\staging\`.
