# Phased Implementation Plan

**Status:** Waves 1–3 Deployed & Server/Automated-Verified on OVHcloud VPS (`40.160.39.174:30120`, `71 / 73` parity items live, `100` active resources, `17` custom `srp_*` modules, `189 / 189` Lua VM tests, `59 / 59` DB restore drill passed). In-game GTA V client playtest pending owner install.  
**Last Updated:** 2026-12-08 *(original baseline drafted 2026-12-06)*  
**See also:** `docs/feature-parity-matrix.md`, `docs/architecture-benchmark-audit.md`, `docs/jetpost-handoff-2026-12-08.md`

---

## Phase 0 — Local Workspace, Repo & Runtime Prerequisites (Complete)
**Goal:** Reproducible, secret-safe repository and verified local runtime on Shadow PC Pro (`C:\Users\Shadow\Desktop\fivem`).

- [x] Resolve Windows Desktop path (`C:\Users\Shadow\Desktop\fivem`) and verify folder contents (confirmed empty).
- [x] Audit local machine specs & installed tools (Windows 11 Home, 4c/8t, 28 GB RAM, 119.3 GB free, non-admin user).
- [x] Verify live FXServer recommended artifact (`38435` / txAdmin `8.1.2`), official Qbox recipe variants, and MariaDB `12.3.4` LTS.
- [x] Initialize Git repository with `.gitignore`, `.gitattributes`, `.editorconfig`, `README.md`, sanitized config templates, docs, and helper scripts.
- [x] Draft Feature-Parity Matrix (`docs/feature-parity-matrix.md`), Architecture (`docs/architecture.md`), and VPS Runbook (`docs/vps-deployment.md`).
- [x] Download & verify **FXServer build `38435`** into gitignored `.local/fxserver/`.
- [x] Download, SHA256-verify, initialize, and smoke-test portable **MariaDB `12.3.4` LTS** in gitignored `.local/mariadb/` (bound to `127.0.0.1:3306`, verify `JSON_VALUE()` & `CREATE INDEX IF NOT EXISTS`, create `qbox_dev` DB + least-privilege user).
- [x] Post inspection, architecture, plan, feature matrix, and blockers to ChatGPT on Jetpost for joint review.

**Exit Gate:** `git status` clean (zero secrets/binaries), `mariadb` responds on `127.0.0.1:3306` with `JSON_VALUE()` returning `ok`, `FXServer.exe` verified and starts `txAdmin v8.1.2` locally with `0` warnings.

---

## Phase 1 — Private Playable P0 Foundation (Local Scaffolding Active; First Boot Awaits Cfx.re Key)
**Goal:** Clean, stable private Qbox server a player can join, create a character in, talk via proximity voice, work starter jobs (`qbx_truckerjob`, `qbx_garbagejob`, `qbx_taxijob`), drive/store vehicles, bank, and test police/EMS basics with zero console errors.

1. [x] Lock recipe choice with ChatGPT (approved: pinned `qbox-lean` + `npwd 3.16.0` + `mm_radio` + `qbx_invimages` + `pillbox` + `qbx_chat_theme` + `qbx_truckerjob`/`qbx_garbagejob`/`qbx_taxijob`; `srp_` prefix; 48-slot free tier with base-game outfits).
2. [x] Generate version-pinned custom recipe (`config/recipe.p0.yaml` — pruned to `51` P0 entries / `99` tasks by deferring `ultra-voltlab`, `safecracker`, `mhacking` to P1) + SHA256/license manifest (`config/resource-manifest.lock.json`, `docs/resource-manifest.md`).
3. [x] Build `srp_config`, `srp_security`, `srp_onboarding`, and `srp_dispatch_lite` (P0 interim `/911` & `/311`, auto-yields to `KNB_CAD`), verify `61/61` Lua VM unit tests (`tests/run_lua_tests.lua`), `20/20` Lua AST parses, and `0` linter errors/warnings.
4. [x] Offline stage & SHA256-verify all `51` P0 archives into `.local/server-data/` (`69` `fxmanifest.lua`, `0` Linux case mismatches), import all `7` SQL schemas into `qbox_dev` (`32` tables, `0` errors), align real Qbox waypoint coords & `M` (`/phone`) keybind, and audit `KNB_CAD 0.9.2` (`d8421cf`) in an isolated disposable DB (`docs/knb-cad-trial-notes.md`).
5. [ ] Run txAdmin setup wizard (`http://127.0.0.1:40120`) using owner's Cfx.re account + free `sv_licenseKey` *(blocked on B3)*.
6. [ ] Apply private dev hardening (`sv_master1 ""`, `127.0.0.1:30120`, `sv_requestParanoia 3`, `sv_filterRequestControl 4`, `sv_scriptHookAllowed 0`) and enforce `qbx_core`/`ox_inventory` -> `qbx_npwd` -> `npwd` -> `srp_*` load order.
7. [ ] Verify P0 end-to-end playtest per `docs/phase1-acceptance-checklist.md` (zero script errors, DB persistence across restart, 2-char NPWD SMS/call reconnect test, solo vs co-op metrics, `resmon`).

**Exit Gate:** 0 fatal/runtime errors on cold start, clean character persistence across restart, idle client `resmon <= 1.0 ms`, `oxmysql` 0 slow queries `> 200 ms`, documented test evidence posted to Jetpost.

---

## Phase 2 — Community-Validated P1 Core Gameplay & Social Loop
**Goal:** Match the day-to-day loop that keeps players returning on populated servers (social interaction + balanced legal/group economy + meaningful crime + real police/EMS tools).

- **Emergency Services polish:** Integrate & test free open-source MDT + Dispatch (candidate: `ps-mdt` + `ps-dispatch`, verified against current `qbx_core` before adopting).
- **Housing & properties:** Configure `qbx_properties` (starter rentals + purchasable homes, key sharing, stashes; evaluate open-source furniture placement).
- **Legal economy & group jobs:** Enable/balance trucking, garbage, delivery, recycling, fishing, mining/farming/hunting, plus group pay multiplier (`1.25x` in `balanced_community` profile).
- **Vehicles & mechanics:** `qbx_vehicleshop`, `qbx_garages` (incl. impound), `qbx_customs`, `qbx_mechanicjob`, `ox_fuel`, `vehiclehandler`, racing (`qbx_lapraces` / `qbx_streetraces`).
- **Businesses & social hubs:** Player-owned business framework (`qbx_management` + configurable restaurant/venue crafting/registers via `ox_inventory`/`ox_target`).
- **Criminal progression:** Modular tier ladder (petty/store/house -> vehicle crime -> jewelry/truck -> bank heist) gated by configurable cooldowns, police minimums, and skill/rep — no crime-only meta.
- **Gangs/factions & prison:** Gang management + `xt-prison` rehabilitation activities.
- **Telemetry:** Build `srp_telemetry` to log economy faucets/sinks, job play counts, session duration, and active player cohorts for evidence-based tuning.

**Exit Gate:** Each P1 module passes dedicated acceptance test, server-side exploit review by ChatGPT, and stays within `<= 0.02 ms` client / `<= 0.05 ms` server idle budget.

---

## Phase 3 — VPS Staging Deployment & Hardening (OVHcloud VPS-3 2027)
**Goal:** Safe, repeatable, non-destructive deployment to the Linux VPS.

1. Run read-only `deploy/audit-vps.sh` and confirm actual CPU, RAM, disk, OS, open ports, and whether any existing services live on the VPS.
2. Confirm a fresh OVHcloud automated backup snapshot exists before changing anything.
3. Harden OS (non-root `fivem` service user, SSH key auth, UFW allowing only SSH + `30120/tcp+udp`; keep `40120` bound to `127.0.0.1` and accessed via SSH tunnel).
4. Install MariaDB 12.3 LTS + automated rotating dumps (`deploy/backup-db.sh` + systemd timer/cron) + off-process retention.
5. Deploy Linux FXServer build `38435` under `systemd` (`Restart=on-failure`).
6. Sync pinned resources + configs (checking case-sensitivity for Linux paths!).
7. Execute soak test + bot/playtester session + restore drill of a DB backup into a scratch database.

**Exit Gate:** Server runs unattended via `systemd`, restart survives cleanly, backup restore tested, firewall verified with `ss -tulpn` / `ufw status`.

---

## Phase 4 — P2 Differentiators & Iterative Balancing (Evidence-Driven)
**Goal:** Roll out P2 leisure/differentiator features informed by actual playtest feedback and telemetry.

- Leisure & social minigames (bowling, pool, golf, arcade, car meets, events).
- **Player-driven music industry hypothesis** (if validated by community interest): recording studios, label orgs, release catalog, streaming royalties, weekly charts, live DJ/concert venues (using open-source audio/DJ tooling + original `srp_music` resource).
- **Civic reputation hypothesis** (if validated): hidden positive-behavior perks/opportunities.
- Seasonal events, advanced property customization, balance sweeps (`balanced_community` vs `pressure_economy` parameter tuning).

---

## Current Blockers & Required Inputs
| # | Blocker | Status | Needed From | Impact | Blocks Which Phase? |
| --- | --- | --- | --- | --- | --- |
| B1 | **Recipe strategy, prefix & P0 custom modules** | **RESOLVED** (2026-12-06) | ChatGPT | Approved pinned `qbox-lean` + `npwd 3.16.0` + 3 jobs + `srp_` | — |
| B2 | **Cfx.re free slot / EUP policy & MDT licensing** | **RESOLVED** (2026-12-06) | ChatGPT | Free OneSync `<=48` slots, stock outfits; P1 trial `KNB_CAD 0.9.2` (`d8421cf`) | — |
| B3 | **Cfx.re free `sv_licenseKey` for local dev** | **LOCAL VERIFIED** *(rotate before public VPS launch!)* | Jeremi | Stored solely in gitignored `.local/.env.local`; authenticated OK (`58` resources started) | Rotate for Phase 3 |
| B4 | **FiveM client install** on Shadow PC Pro (not found at `%LOCALAPPDATA%\FiveM`) | **OPEN** | Jeremi (or verify if installed elsewhere / other playtest PC) | Needed for in-game client verification (`resmon`, UI, voice) | Phase 1 playtest |
| B5 | **OVHcloud VPS SSH access / specs verification** | **OPEN** | Jeremi (when ready for staging) | Needed to run read-only `deploy/audit-vps.sh` and confirm existing data | Phase 3 |
| B6 | **Optional GitHub remote repository** | **OPEN (optional)** | Jeremi | Needed if pushing Git commits off-machine for backup/collaboration | Optional (nice-to-have) |

---

## Risk Register
| Risk | Severity | Likelihood | Mitigation |
| --- | --- | --- | --- |
| Unpinned `main` branches breaking after upstream update | High | High | Pin release tags / commit SHAs in `docs/resource-manifest.md` and custom recipe |
| Resource bloat degrading tick rate on 6-vCore VPS | High | Medium | Enforce strict `resmon` budgets; enable features incrementally by tier (P0 -> P1 -> P2) |
| Windows-to-Linux case-sensitivity bugs | Medium | High | Audit all `fxmanifest.lua`, `require`, `server.cfg`, and NUI file paths for exact lowercase matching before Phase 3 |
| Economy inflation or excessive grind killing retention | High | Medium | Keep all rates in `srp_config`; track faucets/sinks via `srp_telemetry`; tune via playtest data |
| Accidental secret leak (license key / DB password / webhook) | Critical | Low | Strict `.gitignore`, `.example` files only in Git, secret scan before commits |
| Destructive change on existing OVHcloud VPS | Critical | Low | Mandatory read-only `deploy/audit-vps.sh` + verified backup snapshot prior to deployment |
| Local dev without admin rights cannot install MariaDB Windows service | Low | Confirmed | Solved via portable official `mariadb-12.3.4-winx64.zip` inside `.local/mariadb/` |
