# FiveM Roleplay Server — Qbox Foundation

Community-driven, zero-paid-dependency FiveM roleplay server built on **FXServer**, **txAdmin**, **Qbox**, **Overextended (`ox_*`)**, and **MariaDB 12.3 LTS**.

## Core Principles
- **Free open-source & original code only** — no paid scripts/services without explicit owner approval, and strictly no leaked/pirated assets.
- **Evidence-backed, community-first gameplay** — prioritize what FiveM players demonstrably enjoy and return for; avoid excessive grind, crime-only loops, pay-to-win, and broken script bloat.
- **Configuration over hardcoding** — economy salaries, item/vehicle pricing, crime risk/reward, progression speed, and weapon scarcity are exposed as tuning config parameters rather than baked into core code.
- **Clean runtime/source separation** — runtime binaries (FXServer, MariaDB), caches, database files, and credentials live exclusively under gitignored `.local/`.

## Team & Collaboration
Coordination hub: [Jetpost — FiveM RP Server (Antigravity Development)](https://www.jetpost.com/notes/molcqmnidi/fivem-rp-server-antigravity-development)

| Role | Owner |
| --- | --- |
| Owner / Creative Director / Final Decisions | Jeremi |
| Research, Architecture, Economy & QA Review | ChatGPT |
| Implementation, Local Testing & VPS Deployment Prep | Antigravity |

## Verified Baseline Stack (2026-12-06)
| Component | Version / Target | Notes |
| --- | --- | --- |
| FXServer | Recommended build `38435` (Windows & Linux) | Bundles **txAdmin `8.1.2`** (`latest` is `38783` / txAdmin `8.1.3`) |
| Framework | **Qbox (`qbx_core`)** | Official `Qbox-project/txAdminRecipe` (`qbox-lean.yaml` / `qbox.yaml` evaluated in `docs/architecture.md`) |
| Core Libraries | `ox_lib`, `oxmysql`, `ox_inventory`, `ox_target`, `ox_doorlock`, `ox_fuel` | Overextended open-source stack |
| Database | **MariaDB `12.3.4` LTS** | Supported until `2029-06-12`. Qbox requires MariaDB >= `10.9.0` (`JSON_VALUE()`, `CREATE INDEX IF NOT EXISTS`); MySQL/XAMPP unsupported |
| Voice | `pma-voice` + `mm_radio` / `qbx_radio` | Proximity VoIP + encrypted job/faction radio |
| Dev Machine | Shadow PC Pro (Windows 11 Home, 4c/8t AMD EPYC 7543P, 28 GB RAM) | Portable local runtime in `.local/` (no admin rights required) |
| Target Host | OVHcloud VPS-3 2027 (catalog: 6 vCores, 12 GB RAM, 100 GB NVMe, Linux) | Actual specs/OS to be verified via `deploy/audit-vps.sh` before deployment |

## Repository Layout
```text
fivem/
├── config/
│   ├── economy-tuning.example.lua   # Standalone profile tuning example
│   ├── recipe.p0.yaml               # Version-pinned txAdmin v3 recipe (51 P0 entries, 99 tasks)
│   ├── resource-manifest.lock.json  # Machine-readable SHA256 & SPDX license lockfile
│   ├── server.dev.cfg.example       # Private localhost server.cfg template (NO secrets)
│   └── server.env.example           # Local environment template (NO secrets)
├── deploy/                          # Non-destructive Linux VPS audit & rotating DB backup scripts
├── docs/
│   ├── architecture.md              # Approved stack, recipe trade-offs, security, budgets
│   ├── feature-parity-matrix.md     # P0/P1/P2 & 73-item competitive parity tracker
│   ├── implementation-plan.md       # Phased build plan, gates, blockers, risks
│   ├── knb-cad-trial-notes.md       # Isolated KNB_CAD 0.9.2 SQL audit & staged config notes
│   ├── phase1-acceptance-checklist.md # End-to-end Gate A-D playtest protocol
│   ├── resource-manifest.md         # Human-readable SHA256 & license audit table
│   └── vps-deployment.md            # Secure OVHcloud Linux VPS deployment runbook
├── resources/
│   └── [custom]/                    # Original GPL-3.0-or-later modular Lua 5.4 resources
│       ├── srp_config/              # Profile-driven economy & feature-flag config
│       ├── srp_security/            # Rate limits, validators, distance/duty checks, DB audit
│       ├── srp_onboarding/          # Skippable 5-step beginner guide (0.00 ms idle)
│       └── srp_dispatch_lite/       # Interim P0 /911 & /311 flow (auto-yields to KNB_CAD)
├── scripts/                         # Local runtime, staging, DB import, KNB_CAD audit & lint tools
├── tests/
│   └── run_lua_tests.lua            # 61-assertion Lua 5.3 VM unit test suite
└── .local/                          # GITIGNORED: fxserver/, mariadb/, server-data/, txData/, .env.local
```

## Local Dev Quickstart (Windows — Non-Admin Portable)
1. **Install/verify local prerequisites** (FXServer `38435` + portable MariaDB `12.3.4` LTS):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\setup-local-prereqs.ps1
   ```
2. **Initialize, start & verify local MariaDB** (bound strictly to `127.0.0.1:3306`; credentials stored in gitignored `.local/.env.local`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\dev-db.ps1 -Action init
   powershell -ExecutionPolicy Bypass -File .\scripts\dev-db.ps1 -Action test
   ```
3. **Stage SHA256-verified P0 resources & import all 32 Qbox + NPWD + `srp_*` tables** *(optional offline pre-stage; already completed on this machine)*:
   ```powershell
   python .\scripts\stage-local-p0.py
   powershell -ExecutionPolicy Bypass -File .\scripts\import-staged-db.ps1 -FreshDevDb
   ```
4. **Start FXServer + txAdmin** (v8 `TXHOST_*` env vars, bound strictly to `127.0.0.1:40120`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\dev-fxserver.ps1
   ```
5. **Complete txAdmin setup wizard** at `http://127.0.0.1:40120` using your Cfx.re account, `config/recipe.p0.yaml` (or point to existing `.local/server-data`), and your free registration key from https://portal.cfx.re/servers/registration-keys.

## Security Rules
- Never commit `server.cfg` containing real keys, `.local/.env.local`, database dumps, or SSH private keys.
- Keep local dev MariaDB bound to `127.0.0.1` and disable public FiveM server listing (`sv_master1 ""` / private endpoint) during development.
- Expose txAdmin on the VPS **only** over an SSH tunnel or private VPN (never open port `40120` directly to `0.0.0.0/0` unless restricted by firewall allowlist).
- Never modify or overwrite existing data on the OVHcloud VPS without running `deploy/audit-vps.sh` and confirming a fresh backup exists.
