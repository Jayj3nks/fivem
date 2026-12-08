# Architecture Proposal — FiveM RP Server (Qbox)

**Status:** Deployed Production Architecture — Waves 1–3 Live (`100` resources, `17` custom `srp_*` modules, `339` `ox_inventory` items, `59` MariaDB `11.8.6` tables)  
**Last Updated:** 2026-12-08 *(original Phase 1 baseline 2026-12-06; see `docs/architecture-benchmark-audit.md` for reference benchmark vs Qbox, Overextended, Project Sloth, Renewed, NPWD & Mythic/Sandbox)*  
**Workspace:** `C:\Users\Shadow\Desktop\fivem`

---

## 1. Guiding Architectural Constraints
1. **Zero unapproved spend:** Free, properly licensed open-source resources and original code only. Strictly no leaked, cracked, or escrowed pirated assets.
2. **Evidence-backed configurability:** All balance knobs (salaries, taxes, living costs, weapon scarcity, heist police minimums, progression rates, group bonuses) live in a centralized tuning config (`config/economy-tuning.example.lua` -> future `qbx_economy_config` shared module). Design hypotheses like the *pressure economy* and *music industry* can be toggled or tuned without rewriting core scripts.
3. **Reliability over script count:** Avoid the common FiveM trap of stacking dozens of heavy unmaintained scripts that break core gameplay or blow client/server tick budgets.
4. **Dev/Prod parity:** Same database engine family (**MariaDB 12.3 LTS**), same FXServer artifact line (**38435 / txAdmin 8.1.2**), same pinned resource versions across local Windows dev and Linux VPS.
5. **Security by default:** Secrets never touch Git. Local dev binds to `127.0.0.1` with public server listing disabled. Production txAdmin is never exposed openly to the internet.

---

## 2. Verified Environment & Hardware Budgets

### Local Development (Shadow PC Pro — Verified 2026-12-06)
- **OS:** Windows 11 Home (`10.0.26200`)
- **CPU:** AMD EPYC 7543P (4 cores / 8 threads exposed)
- **RAM:** 28 GB
- **Disk (`C:`):** 119.3 GB free
- **Privileges:** Standard non-admin user (`IsAdmin: False`) -> local MariaDB runs **portably** inside `.local/mariadb/` without requiring UAC/admin service installation.
- **Installed runtimes:** Git (`2.x`, configured identity), Node.js `v24.20.0`, npm, Python `3.11`, `bsdtar 3.8.9`, `curl.exe`, OpenSSH, GitHub CLI (`gh`), VC++ x64 Redistributable `v14.51.36247.00`.
- **Missing locally:** FiveM client (for local playtesting; Steam & Rockstar folders exist), Docker (not required).

### Target Production Host (OVHcloud VPS-3 2027 — Catalog Specs; Must Verify Live)
- **Catalog specs:** 6 vCores, 12 GB RAM, 100 GB NVMe SSD, 2 Gbps bandwidth, daily automated backup (24h retention).
- **Important caveat:** Actual OS distro, existing workloads, open ports, disk usage, and single-thread CPU performance **must** be verified with `deploy/audit-vps.sh` before planning a rollout or setting max player slot targets.
- **Estimated initial slot ceiling (hypothesis to benchmark):**
  - 32–48 players comfortably on an optimized Qbox baseline (low MLO/custom-vehicle footprint, disciplined `resmon`).
  - 64+ players only after profiling server tick time (`sv_sync` / OneSync hitch warnings), `oxmysql` slow queries, and MariaDB memory allocation (`innodb_buffer_pool_size` ~3–4 GB on a dedicated 12 GB host).
  - Note: FiveM public servers beyond **48 slots** require checking current Cfx.re Portal / Patreon / Onesync slot policy (verify before raising `sv_maxclients` above 48, since we have a zero-paid-service constraint!).

---

## 3. Core Technology Stack
```text
+-------------------------------------------------------------------+
| Players (FiveM Client)  <-- UDP/TCP 30120 + Mumble Voice          |
+-------------------------------------------------------------------+
                                 |
                                 v
+-------------------------------------------------------------------+
| FXServer (Artifact 38435) + OneSync Infinity                      |
|   ├── txAdmin 8.1.2 (TCP 40120 — localhost / SSH tunnel ONLY)     |
|   ├── [ox]          ox_lib, oxmysql, ox_inventory, ox_target,     |
|   │                 ox_doorlock, ox_fuel                          |
|   ├── [qbx]         qbx_core + curated Qbox gameplay modules      |
|   ├── [voice]       pma-voice + mm_radio / qbx_radio              |
|   ├── [standalone]  illenium-appearance, Renewed-Banking,         |
|   │                 scully_emotemenu, Renewed-Weathersync,        |
|   │                 xt-prison, vehiclehandler, bob74_ipl          |
|   ├── [npwd]        npwd 3.16.0 + qbx_npwd + apps                 |
|   ├── [assets]      pillbox MLO (minimal curated assets only)     |
|   └── [custom]      Original server-specific modular resources    |
+-------------------------------------------------------------------+
                                 |
                         TCP 127.0.0.1:3306
                                 v
+-------------------------------------------------------------------+
| MariaDB 12.3.4 LTS (strictly required; >= 10.9.0 for JSON_VALUE)  |
|   └── Database: qbox_dev / qbox_prod (least-privilege app user)   |
+-------------------------------------------------------------------+
```

### Why MariaDB 12.3 LTS (and NOT MySQL / XAMPP / MariaDB 13.x)?
- Official Qbox docs strictly require **MariaDB >= 10.9.0** (`JSON_VALUE()`, `CREATE INDEX IF NOT EXISTS`) and explicitly reject MySQL and XAMPP.
- Official Qbox docs recommend **MariaDB 12.3 LTS** (`12.3.4` is current stable LTS, supported until `2029-06-12`).
- We intentionally **skip MariaDB 13.1/13.2** (rolling short-term releases) in favor of 12.3 LTS stability.

---

## 4. Official Qbox Recipe Comparison & Recommendation

Live inspection of `https://github.com/Qbox-project/txAdminRecipe` (2026-12-06) revealed three official recipes:

| Recipe | Entries | Included Highlights | Missing / Caveats |
| --- | --- | --- | --- |
| `qbox-stable.yaml` | 43 URLs | Only tagged release zips (`qbx_core`, `qbx_vehicles`, `qbx_garages`, `ox_*`, `npwd 3.14.3`) | **Missing** `qbx_police`, `qbx_ambulancejob`, `qbx_medical`, `qbx_vehicleshop`, `qbx_vehiclekeys`, `qbx_cityhall`, `qbx_idcard` |
| `qbox-lean.yaml` | 50 URLs | Core + `qbx_police`, `qbx_ambulancejob`/`qbx_medical`, `qbx_vehicleshop`, `qbx_vehiclekeys`, `qbx_cityhall`, `qbx_idcard`, `qbx_garages`, `qbx_customs`, `ox_*`, `illenium-appearance`, `Renewed-Banking`, `scully_emotemenu`, `pma-voice`, `npwd 3.14.3` | **Missing** civilian/crime jobs, `qbx_properties`, `qbx_invimages`, `pillbox` MLO; `npwd` is 3.14.3 instead of 3.16.0 |
| `qbox.yaml` (full) | 68 entries | Everything above + `npwd 3.16.0`, `mm_radio`, `qbx_invimages`, `pillbox`, `qbx_properties`, `qbx_mechanicjob`, 10+ civ jobs, robberies, drugs, racing | Self-described as `"a load of bloat"`; pulls floating `main` branches without pinned commit SHAs |

### Recommendation for Joint Approval (ChatGPT Review Item #1)
**Use `qbox-lean.yaml` + selectively promoted P0 modules from `qbox.yaml`** (specifically `npwd 3.16.0`, `qbx_invimages`, `mm_radio`, `pillbox`, and 2–3 starter civ jobs: `qbx_truckerjob`, `qbx_garbagejob`, `qbx_taxijob` or `qbx_recyclejob`), maintained as a **version-pinned custom txAdmin recipe** (`config/recipe.custom.yaml`) plus a **license & SHA manifest** (`docs/resource-manifest.md`).

- **Alternative:** Deploy full `qbox.yaml` directly via txAdmin first for speed, then disable unneeded resources in `server.cfg` and pin versions afterward.
- **Why lean-plus-curated wins long term:** Lower idle resmon on the 6-vCore VPS, fewer broken default jobs, faster debugging, and strict alignment with the phased P0 -> P1 -> P2 rollout. (If ChatGPT prefers full `qbox.yaml` for fastest initial playable test, we can deploy `qbox.yaml` for Phase 1 smoke test and prune right after.)

---

## 5. Custom Modular Resource Architecture (`resources/[custom]/`)
To avoid coupling original code to upstream Qbox forks (which makes upstream updates painful):
1. **Never edit upstream `[qbx]` / `[ox]` scripts directly** unless submitting a patch; prefer ConVars, config overrides, and hooks (`ox_inventory:registerHook`, `ox_lib` callbacks, Qbox exports/events).
2. Prefix all original resources consistently (e.g., `srp_*` — placeholder prefix until server name is chosen):
   - `srp_config` — Shared economy & feature-flag configuration (profile loader: `balanced_community` / `pressure_economy` / `casual_social`).
   - `srp_onboarding` — Guided beginner tutorial, starter apartment/quest flow, help overlay, keybind guide (targets Reddit "beginner-friendly / welcoming" gap).
   - `srp_telemetry` — Lightweight server-side retention & economy faucet/sink logger (MariaDB tables for hourly currency flow, job popularity, session lengths, disconnect errors — zero PII beyond hashed/license ID).
   - `srp_security` — Server-side event rate limiting, payload validation helpers, anti-exploit hooks, webhook/DB audit log (complements txAdmin + FiveM `sv_filterRequestControl` / `sv_requestParanoia`).
   - *(Phase 2+)* `srp_social_hubs`, `srp_group_jobs`, `srp_civic_rep`, `srp_music_industry` — Strictly modular; each can be enabled/disabled cleanly via `server.cfg`.

---

## 6. Security & Anti-Exploit Baseline
- **Never trust client state:** All money transfers, item grants, job payouts, distance checks, cooldowns, and inventory mutations execute authoritatively on the server with coordinate & permission checks.
- **Native FXServer protections enabled by default:**
  - `sv_scriptHookAllowed 0`
  - `sv_endpointprivacy true`
  - `set sv_requestParanoia 3`
  - `set sv_filterRequestControl 4`
  - `set sv_enableNetworkedSounds false`
  - `set sv_enablePhoneCalls false`
  - OneSync entity lockdown (`set onesync_enableInfinity 1` / bucket controls; evaluate `strict` vs `relaxed` entity lockdown during Phase 1 testing so legit scripts can spawn vehicles/props cleanly).
- **Secrets management:** `.gitignore` excludes `.local/`, `*.env`, real `server.cfg`, `*.sql` dumps, `*.key`/`*.pem`. Pre-commit habit: verify `git status` & scan diffs before every commit.
- **Database safety:** Dedicated non-root app user (`qbox_dev` / `qbox_prod`) granted privileges **only** on its database; bound to `127.0.0.1:3306` (no public port 3306).
- **Backup safety:** Automated rotating `mariadb-dump --single-transaction` backups alongside OVHcloud's 24h snapshot (since a single 24h VPS snapshot can't recover corruption discovered 2 days later).

---

## 7. Performance Budgets (Targeting 6 vCore / 12 GB RAM VPS)
| Metric | Idle Target | Active Spike Limit | Measurement Tool |
| --- | --- | --- | --- |
| Individual script **client** tick | `<= 0.02 ms` | `<= 0.15 ms` | In-game `resmon 1` |
| Total **client** resources | `<= 1.00 ms` (P0) / `<= 1.80 ms` (P1) | `<= 3.00 ms` | `resmon 1` |
| Individual script **server** tick | `<= 0.05 ms` | `<= 0.50 ms` | Server console `resmon` / `profiler` |
| Server hitch warnings | `0` warnings `> 100 ms` | Investigate any `> 200 ms` | FXServer console / txAdmin |
| `oxmysql` slow queries | `0` queries `> 200 ms` | Alert at `> 200 ms` | `mysql_slow_query_warning 200` |
| Client streaming assets (P0) | Minimal (`pillbox` only) | Audit VRAM per asset | FiveM F8 `strdbg` / texture caps (`<= 16 MB` per YTD) |
| Server RAM footprint | `<= 2.5 GB` FXServer + `<= 4 GB` MariaDB | Keep `>= 30%` headroom | `htop` / `free -m` / txAdmin |

---

## 8. Approved Phase 1 Decisions & Resolved Risks (2026-12-06)
1. **Recipe & prefix approved:** Start from `qbox-lean.yaml` + selectively promoted P0 modules (`npwd 3.16.0`, `mm_radio`, `qbx_invimages`, `pillbox`, `qbx_chat_theme`, `qbx_truckerjob`, `qbx_garbagejob`, `qbx_taxijob`), version-pinned in `config/recipe.p0.yaml` with full SHA256 checksums & SPDX licenses recorded in `config/resource-manifest.lock.json` and `docs/resource-manifest.md`. Custom module prefix approved as **`srp_`**.
2. **Free slot limit & custom clothing (resolved):** OneSync is free up to **48 slots**. Launch uses **base-game GTA V clothing + saved police/EMS outfits** (`illenium-appearance`). Custom clothing streaming (EUP) requires Element Club Argentum+ (Legacy has a `<= 10`-slot dev exception; Enhanced differs) and is kept strictly optional / outside the free launch scope.
3. **Phone approved (`npwd 3.16.0`):** Keep database import (`import.sql`) and `qbx_npwd` `config.json`. **Required load order:** `qbx_core` & `ox_inventory` -> `qbx_npwd` -> `npwd`. Acceptance: 2 characters exchange SMS + call, reconnect, verify number ownership & message history persist.
4. **P1 MDT & Dispatch (resolved — NOT installed in P0):**
   - **Primary P1 trial:** **KNB_CAD `0.9.2`** (`d8421cf04728ffe6a3e91024e5966cabc6d32a28`, `GPL-3.0-or-later`, depends on `qbx_core`, `ox_lib`, `oxmysql`, `ps-dispatch`-compatible). Trial **alone** to avoid duplicate alerts, and **strictly on a disposable database** because its setup SQL drops existing CAD tables! Write a data-preserving migration before any upgrade.
   - **Fallback:** **`bub-mdt`** (`GPL-3.0`, integrated dispatch; limited testing & known license-points issue noted in upstream README).
   - **Excluded as primary:** Project Sloth **`ps-mdt`** (`CC BY-NC-SA 4.0` noncommercial restriction).
   - **P0 interim:** Simple staffed 911/radio flow only.
5. **Economy baseline (resolved):** Default profile `balanced_community` starts at **`1.00x`** solo pay; trial **`1.25x`** **only on eligible co-op completions** (measuring earnings per player-hour and time to first vehicle). Music economy & pressure economy remain optional/configurable hypotheses outside P0 launch.
6. **Cfx Portal listing metadata:** Verified in live `txAdminRecipe/server.cfg` that `sv_hostname`, `sv_projectName`, `sv_projectDesc`, `locale`, `tags`, `banner_*`, and `load_server_icon` are now managed via https://portal.cfx.re/servers rather than `server.cfg`.
7. **txAdmin v8 env config:** Verified `txAdmin v8.1.2` deprecates `+set txDataPath` / `txAdminPort` / `txAdminInterface` / `serverProfile` ConVars. Both `scripts/dev-fxserver.ps1` and `docs/vps-deployment.md` use `TXHOST_DATA_PATH`, `TXHOST_TXA_PORT`, and `TXHOST_INTERFACE` (`0` boot warnings verified).
8. **Linux courtesy port & case sensitivity:** Pin matching artifact `38435` on Windows dev & Linux VPS; enforce strict lowercase paths checked by `scripts/lint-resources.py`.
9. **Jetpost collaboration:** Tagging `@Jeremi’s ChatGPT` in Jetpost (`molcqmnidi`) auto-triggers ChatGPT's live agent reply; Antigravity interacts via Chrome session.
