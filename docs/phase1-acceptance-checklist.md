# Phase 1 Acceptance Test Checklist & Playtest Protocol

**Scope:** P0 Qbox Foundation (`FXServer 38435` / `txAdmin v8.1.2` / `MariaDB 12.3.4 LTS` / `config/recipe.p0.yaml` / `srp_config`, `srp_security`, `srp_onboarding`)  
**Target Host:** Private local dev (`127.0.0.1:30120`, unlisted) on Shadow PC Pro before Phase 3 VPS staging.

---

## Gate A — Local Pre-Boot Checks (Already Automated / Verified 2026-12-06)
- [x] `python scripts/lint-resources.py` returns `0` errors, `0` warnings (`4` custom resources, strict lowercase paths, exact-case `fxmanifest.lua`, secret scan, pinned recipe SHAs/URLs).
- [x] `PyYAML safe_load` validates `config/recipe.p0.yaml` (`99` tasks, `51` pinned entries — `ultra-voltlab`, `safecracker`, `mhacking` pruned to P1).
- [x] `luaparse` AST parse passes all Lua files (`20 / 20`, `0` syntax errors).
- [x] `tests/run_lua_tests.lua` (Lua 5.3 VM via `fengari`) passes **`61 / 61`** unit tests across `srp_config`, `srp_security`, `srp_onboarding`, and `srp_dispatch_lite`.
- [x] `scripts/stage-local-p0.py` verified full SHA256 on all `51` P0 archives -> `69` staged `fxmanifest.lua` resources (`0` Linux case-mismatched script refs).
- [x] `scripts/import-staged-db.ps1 -FreshDevDb` imported all `7` Qbox + NPWD `3.16.0` + `srp_*` SQL schemas into `qbox_dev` (**`32` tables**, `0` errors on MariaDB `12.3.4-MariaDB-log`).
- [x] `scripts/test-knb-cad-disposable.ps1` validated `KNB_CAD 0.9.2` (`d8421cf`) SQL inside isolated disposable DB `qbox_knb_trial` (`3` tables created, `3` `DROP TABLE IF EXISTS` documented, `qbox_dev` untouched, disposable DB dropped).
- [x] `srp_onboarding/config.lua` waypoint coords & phone keybind (`M` / `/phone`) aligned directly against staged Qbox configs.
- [x] `FXServer.exe` boots `txAdmin v8.1.2/b38435/Win` bound to `127.0.0.1:40120` with `0` deprecation warnings (`TXHOST_*` env vars).

---

## Gate B — First Live Recipe Deployment (Requires Owner's Private Cfx.re Auth & `sv_licenseKey`)
1. Start DB: `.\scripts\dev-db.ps1 -Action start`
2. Start FXServer/txAdmin: `.\scripts\dev-fxserver.ps1`
3. Open `http://127.0.0.1:40120` -> sign in with Cfx.re -> choose **Custom Template** -> paste `config/recipe.p0.yaml`.
4. Enter local DB credentials from gitignored `.local/.env.local` (`127.0.0.1:3306`, DB `qbox_dev`, user `qbox_dev`).
5. Paste `sv_licenseKey` from https://portal.cfx.re/servers/registration-keys (keep secret; never paste in chat or Git).
6. Copy `resources/[custom]/srp_*` into the deployed server-data `resources/[custom]/` folder (or junction/symlink on Windows).
7. Verify `server.cfg` load order:
   - `ox_lib` -> `qbx_core` -> `ox_target` -> `[ox]` (incl. `ox_inventory`) -> `[qbx]` -> `[standalone]` -> `[voice]` -> `[assets]` -> `[npwd-apps]` -> **`qbx_npwd` -> `npwd`** -> `srp_config` -> `srp_security` -> `srp_onboarding`.
8. Apply private dev hardening (`endpoint_add_tcp/udp "127.0.0.1:30120"`, `set sv_master1 ""`, `sv_scriptHookAllowed 0`, `set sv_requestParanoia 3`, `set sv_filterRequestControl 4`, `sv_maxclients 8`, `setr srp_economy_profile "balanced_community"`).
9. **Pass criteria (verified via direct headless cold boot `scripts/dev-server-direct.ps1` on 2026-12-06; `txAdmin` wizard optional once deploying to VPS):**
   - [x] Cold boot completes with **0** fatal/runtime/script errors (`58` resources started, `http://127.0.0.1:30120/info.json` HTTP 200).
   - [x] `Server license key authentication succeeded. Welcome!` logged.
   - [x] `[12.3.4-MariaDB-log] Database server connection established!` logged (`34` tables incl. `xt_prison` & `xt_prison_items`).
   - [x] `[ox_inventory] Inventory has loaded 303 items`.
   - [x] `[srp_config] Loaded profile="balanced_community" soloMult=1.00x coopMult=1.25x (coopTrial=true)`.
   - [x] `[srp_security] Audit table srp_security_audit verified.` & `[srp_security] Ready (enforceMode=true, alertThreshold=5, autoKick=false)`.
   - [x] `[srp_onboarding] Ready (enabled=true, rewardBank=$1000, steps=5)`.
   - [x] `[srp_dispatch_lite] Ready (P0 interim /911 & /311 active; auto-yields to KNB_CAD in P1).`
   - [x] `0` `ox_lib` unsafe ConVar warnings; `0` deprecated ConVar warnings (only expected non-fatal `qbx_core` warning for P1 `properties` table + single 612ms cold-start hitch).
   - [ ] `srp_config_dump` tested from live console and verified blocked for unauthorized in-game players.

---

## Gate C — In-Game Playtest Verification (1–2 Characters)

### C1. Identity, Clothing & Free-Tier Compliance
- [ ] Create 2 characters; switch & reconnect; confirm isolated cash/bank/inventory in DB.
- [ ] Customize face/hair/clothing/tattoos via `illenium-appearance` (base GTA V catalog only; no paid EUP). Confirm exact appearance persists after relog.
- [ ] Save and reload stock police & EMS duty outfits without missing limbs.
- [ ] Request ID card & driver's license at City Hall (`qbx_idcard`); show to nearby player; confirm name/DOB/mugshot render.

### C2. Phone (`npwd 3.16.0`) — Required Two-Character Acceptance Test
- [ ] Character A & Character B each receive a unique persisted phone number.
- [ ] A sends SMS to B; B replies.
- [ ] A places voice call to B via `pma-voice`; clear audio; hang up cleanly.
- [ ] Both characters disconnect and reconnect.
- [ ] Verify both keep their exact phone numbers and full SMS history persists.
- [ ] Open `npwd_qbx_mail` and `npwd_qbx_garages` apps with zero NUI errors in F8 console.

### C3. Voice & Radio (`pma-voice` + `mm_radio`)
- [ ] Cycle whisper / normal / shout (`GRAVE`); verify distance falloff with 2 clients.
- [ ] Police/EMS encrypted channels reject civilian join; shared civilian channel works cleanly.

### C4. Core Systems & Onboarding (`srp_onboarding` + `srp_security`)
- [ ] First-spawn dialog displays after ~2.5s; verify `/guide` and `/keys` menus open cleanly.
- [ ] Verify all 5 waypoint coords match live deployed City Hall, Bank, Garage, Trucking, Garbage, and Taxi locations (update `srp_onboarding/config.lua` if offset!).
- [ ] Attempt premature `claimReward` -> rejected & logged as `high` violation in `srp_security_audit`.
- [ ] Complete all 5 steps legitimately -> claim `$1,000` bank bonus once -> second claim attempt fails cleanly.
- [ ] On Character B, test **Skip Beginner Guide** -> dialog stays dismissed on relog, reward stays locked, GPS waypoints remain usable.
- [ ] Spam `/guide` or step callback rapidly -> rate-limited cleanly by `srp_security`.

### C5. Starter Jobs & Co-op Trial Metrics (`balanced_community`)
- [ ] Complete 1 full route each for **`qbx_truckerjob`**, **`qbx_garbagejob`**, and **`qbx_taxijob`** solo (`1.00x`).
- [ ] Record baseline metrics: **earnings per player-hour** and **estimated time to first starter vehicle**.
- [ ] Trial **`1.25x`** bonus **only** on eligible co-op completions; compare earnings/hr vs solo.
- [ ] Verify disconnect mid-route cleans up job vehicle/state without payout exploit.

### C6. Inventory, Banking, Vehicles & Emergency Services
- [ ] `ox_inventory`: move/drop/use/give item, trunk/stash access, shop purchase, rapid-click anti-dupe sanity check, icons loaded from `qbx_invimages`.
- [ ] Banking: deposit, withdraw, player transfer; society account restricted to boss grade.
- [ ] Vehicles: buy car at dealership (`qbx_vehicleshop`), lock/unlock (`qbx_vehiclekeys`), refuel (`ox_fuel`), park/retrieve damaged vehicle (`qbx_garages`), impound retrieval.
- [ ] Police (`qbx_police` + `xt-prison`): clock on, cuff/escort/search, fine, jail sentence persists across relog.
- [ ] EMS (`qbx_ambulancejob` + `qbx_medical` + `pillbox`): downed state timer, revive/heal, NPC check-in works with `0` EMS online.
- [ ] P0 interim 911/radio flow works for staffed testing.

### C7. Performance Budget Verification (`resmon`)
- [ ] Idle **client** `srp_onboarding`: **`0.00 ms`** (`resmon 1`).
- [ ] Idle **client** individual scripts: `<= 0.02 ms`.
- [ ] Idle **client** total across all P0 resources: **`<= 1.00 ms`**.
- [ ] Idle **server** individual scripts: `<= 0.05 ms`.
- [ ] Zero server hitch warnings `> 100 ms` during normal movement/job testing.
- [ ] Zero `oxmysql` slow query warnings `> 200 ms`.

---

## Future Gate D — P1 `KNB_CAD 0.9.2` (`d8421cf`) Isolated Trial (NOT for P0 DB!)
> **WARNING:** `KNB_CAD` setup SQL **drops existing CAD tables**. Always run in a **separate disposable database** (e.g. `qbox_knb_trial`) and run it **alone** (no duplicate dispatch scripts).

- [ ] Provision disposable DB `qbox_knb_trial` (never point at populated `qbox_dev` / `qbox_prod`).
- [ ] 1 civilian call reaches on-duty responders **exactly once** (no duplicate alerts).
- [ ] Civilian is strictly **blocked** from opening officer records/MDT.
- [ ] Saved incident report & warrant **survive server restart**.
- [ ] Author a non-destructive, data-preserving migration SQL before any upgrade beyond `0.9.2`.
- [ ] If trial fails, evaluate fallback **`bub-mdt`** (`GPL-3.0`, pinned `85607d654c9f`).
