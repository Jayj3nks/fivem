# FiveM Roleplay Server — Qbox Full Stack

Community-driven, zero-paid-dependency FiveM roleplay server built on **FXServer `38435`**, **txAdmin `8.1.2`**, **Qbox (`qbx_core`)**, **Overextended (`ox_*`)**, **NPWD `3.16.0`**, **KNB_CAD `0.9.2`**, and **MariaDB LTS** (`11.8.6` on live VPS; `12.3.4` portable locally).

**Live VPS:** `40.160.39.174:30120` (public listing enabled, `48` max slots, OneSync, GTA V gameBuild `3258`, **`100` active resources**, **`339` `ox_inventory` items**, **`59` MariaDB tables**, **`17` original `GPL-3.0-or-later` `srp_*` modules**).

## Core Principles
- **Free open-source & original code only** — zero paid scripts, strictly no leaked/pirated assets.
- **`0.00 ms` idle custom client budget** — zero `Wait(0)` tick loops; spatial interactions use `ox_target` zones with explicit cleanup on resource stop.
- **Server-authoritative security** — every payout, cooldown, distance check, item exchange, vehicle spawn (`qbx.spawnVehicle` / `CreateVehicleServerSetter`), and role check executes on the server via `srp_security` + `lib.callback`.
- **Configuration over hardcoding** — switch economy profiles (`balanced_community`, `pressure_economy`, `casual_social`) and feature flags (`srp_flag_*`) via ConVars without editing Lua code.

## Reference Benchmark & Audit
See [architecture-benchmark-audit.md](file:///c:/Users/Shadow/Desktop/fivem/docs/architecture-benchmark-audit.md) for our side-by-side wiring audit against authoritative open-source FiveM reference codebases (**Qbox Project**, **Overextended**, **Project Sloth**, **Renewed Scripts**, **NPWD**, and **Mythic/Sandbox**) with clickable GitHub/documentation references.

## Custom `srp_*` Modules (`17` Total — `resources/[custom]/`)

| Module | Purpose | Commands |
| :--- | :--- | :--- |
| `srp_config` | Centralized economy profiles & ConVar feature flags | `srp_config_dump` *(console/ACE)* |
| `srp_security` | Sliding-window rate limiter, validators, distance/duty guards, DB audit | — |
| `srp_telemetry` | Async 24h faucet/sink & session duration MariaDB logger | `srp_telemetry_summary` *(console/ACE)* |
| `srp_skills` | 8 capped progression skills (Lvls 1–10, `+2.5%/lvl`) | `/skills` |
| `srp_groups` | Co-op crews (2–4 players, verified `1.25x` proximity bonus) | `/crew` |
| `srp_civic_rep` | Subtle civic standing & daily-capped (3/day) Good Samaritan rebates | `/civic`, `/commend` *(staff)* |
| `srp_onboarding` | Skippable 5-step beginner checklist (`$1000` bank bonus) & keybind guide | `/guide`, `/keys` |
| `srp_dispatch_lite` | Fallback `/911` & `/311` router (auto-yields cleanly when `knb_cad` runs) | `/911clear` *(+ `/911`, `/311` if standalone)* |
| `srp_reports` | Player support ticket queue w/ staff claim/close & audit log | `/ticket`, `/tickets` *(staff)* |
| `srp_rentals` | 5 starter vehicle/bike rental kiosks w/ 40% deposit refund | `/rentals` |
| `srp_activities` | 5 gathering jobs: Fishing, Mining, Farming, Hunting, Construction | `/activities`, `/fish`, `/mine`, `/harvest`, `/hunt`, `/build` |
| `srp_venues` | 5 social hubs, `xsound` DJ booths, studio/charts (incl. offline royalties), P2P billing | `/venues`, `/charts`, `/invoice`, `/streamer` |
| `srp_leisure` | 3 offline NUI arcade games, `/events` car meets & seasonal event pack | `/arcade`, `/events`, `/seasonal`, `/season` *(admin)* |
| `srp_sports` | 5 offline HTML5 Canvas sports: Bowling, 8-Ball Pool, Golf, Basketball, Tennis | `/sports` |
| `srp_underworld` | Rotating scarcity-aware black market, crafting bench, boosting, gang turfs | `/boost`, `/turfs` |
| `srp_doj` | Public DOJ court docket, legal filings, rulings & audited expungements | `/docket` |
| `srp_families` | Consent-based family/household registry, relationship tags & noticeboard | `/family` |

## Upstream Keybinds & Commands
- `TAB` — Inventory (`ox_inventory`)
- `LEFT ALT` — Third-eye interact (`ox_target`)
- `M` / `/phone` — Smartphone (`npwd 3.16.0`)
- `F1` — Radial menu (`qbx_radialmenu`)
- `F10` / `/cad` — Police/EMS/Fire MDT & Dispatch (`knb_cad 0.9.2`, plus `/911`, `/911a`, `/311`)
- `` ` `` *(GRAVE)* — Cycle voice proximity (`Whisper / Normal / Shout`, `pma-voice`)
- `N` — Proximity voice PTT | `CAPS LOCK` — Radio PTT (`mm_radio`)
- `B` — Seatbelt | `L` — Lock/unlock vehicle | `/report` — Built-in `qbx_adminmenu` quick report

## Repository Layout
```text
fivem/
├── config/
│   ├── recipe.p0.yaml               # SHA256-pinned P0 txAdmin recipe (51 entries)
│   ├── resource-manifest.lock.json  # P0 SHA256 & SPDX license lockfile
│   ├── p1-manifest.lock.json        # P1 SHA256 lockfile (28 entries incl. knb_cad 0.9.2)
│   ├── srp-items-addon.lua          # 36 ox_inventory items (29 srp_* + 7 upstream compat, all w/ PNG icons)
│   └── server.dev.cfg.example       # Private dev server.cfg template (NO secrets)
├── deploy/
│   ├── apply-vps-tuning.py          # Idempotent upstream Qbox/knb_cad/voice/server.cfg reconciler
│   ├── audit-vps.sh                 # Read-only VPS pre-flight audit
│   ├── backup-db.sh                 # Rotating gzip MariaDB backup (14-day retention)
│   └── health-check.sh              # Read-only live service/HTTP/DB/backup/journald monitor
├── docs/
│   ├── architecture.md              # Stack & performance budgets
│   ├── architecture-benchmark-audit.md # Benchmark vs Qbox/Overextended/Project Sloth/Renewed/NPWD/Mythic
│   ├── feature-parity-matrix.md     # 73-item competitive parity tracker (71/73 live)
│   ├── implementation-plan.md       # Phased roadmap & acceptance gates
│   ├── jetpost-handoff-2026-12-08.md # Async summary for companion Jetpost note
│   └── vps-deployment.md            # OVHcloud Linux VPS runbook & systemd FIFO unit
├── resources/[custom]/              # 17 original GPL-3.0-or-later Lua 5.4 srp_* modules
├── scripts/                         # Linter, item merger, local staging & dev launch scripts
└── tests/run_lua_tests.lua          # 189-assertion Lua 5.3 VM unit test suite
```

## Automated Verification Commands (Local)
```powershell
python .\scripts\lint-resources.py
python -m py_compile .\scripts\lint-resources.py .\scripts\merge-ox-items.py .\deploy\apply-vps-tuning.py
```
On the live VPS:
```bash
sudo /opt/fivem/health-check.sh
```

## Security Rules
- Never commit `server.cfg` with real keys, `.local/.env.local`, database dumps, or SSH private keys.
- Keep MariaDB bound to `127.0.0.1:3306` and txAdmin (`40120`) reachable only via SSH tunnel/VPN.
- Run a backup before modifying production data (`sudo systemctl start fivem-db-backup.service`).
