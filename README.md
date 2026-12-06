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
├── config/                   # Sanitized example configs & tuning profiles (NO secrets)
├── deploy/                   # Non-destructive Linux VPS audit & backup scripts
├── docs/
│   ├── architecture.md       # System architecture, recipe trade-offs, security, budgets
│   ├── feature-parity-matrix.md # P0/P1/P2 & 73-item competitive parity tracker
│   ├── implementation-plan.md   # Phased build plan, gates, blockers, risks
│   └── vps-deployment.md     # Secure OVHcloud Linux VPS deployment runbook
├── resources/
│   └── [custom]/             # Original custom modular resources (version controlled)
├── scripts/                  # Windows PowerShell helpers for local dev runtime
└── .local/                   # GITIGNORED: fxserver/, mariadb/, txData/, .env.local
```

## Local Dev Quickstart (Windows — Non-Admin Portable)
1. **Install/verify local prerequisites** (FXServer `38435` + portable MariaDB `12.3.4` LTS):
   ```powershell
   .\scripts\setup-local-prereqs.ps1
   ```
2. **Initialize, start & verify local MariaDB** (bound strictly to `127.0.0.1:3306`; credentials stored in gitignored `.local/.env.local`):
   ```powershell
   .\scripts\dev-db.ps1 -Action init
   .\scripts\dev-db.ps1 -Action test
   ```
3. **Start FXServer + txAdmin** (bound to localhost on port `40120`):
   ```powershell
   .\scripts\dev-fxserver.ps1
   ```
4. **Complete txAdmin recipe wizard** at `http://127.0.0.1:40120` using your Cfx.re account and registration key from https://portal.cfx.re/servers/registration-keys.

## Security Rules
- Never commit `server.cfg` containing real keys, `.local/.env.local`, database dumps, or SSH private keys.
- Keep local dev MariaDB bound to `127.0.0.1` and disable public FiveM server listing (`sv_master1 ""` / private endpoint) during development.
- Expose txAdmin on the VPS **only** over an SSH tunnel or private VPN (never open port `40120` directly to `0.0.0.0/0` unless restricted by firewall allowlist).
- Never modify or overwrite existing data on the OVHcloud VPS without running `deploy/audit-vps.sh` and confirming a fresh backup exists.
