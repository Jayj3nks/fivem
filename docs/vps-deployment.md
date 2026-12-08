# OVHcloud Linux VPS Deployment & Hardening Runbook

**Live Host (Verified 2026-12-08):** OVHcloud `vps-32f425d8.vps.ovh.us` (`40.160.39.174:30120`) — Ubuntu `26.04` LTS, 6 vCores, `11.4 GiB` RAM (`~10.3 GiB` free), `96 GiB` NVMe (`71G` free, `27%` used), MariaDB `11.8.6-MariaDB` (`qbox_prod`, `59` tables), FXServer Linux build `38435` (`txAdmin 8.1.2`), `100` active resources (`fivem.service` ~`241 MiB` RAM, `NRestarts=0`).  
**Ops Scripts:** `deploy/apply-vps-tuning.py` (idempotent config sync), `deploy/backup-db.sh` (`04:15 UTC` daily timer, verified restore drill), `deploy/health-check.sh` (installed at `/opt/fivem/health-check.sh`).  
**Rule:** **NEVER** overwrite existing VPS data, containers, databases, or firewall rules without confirming a fresh backup snapshot first. Keep `hosted-webhook-lint-live`, `caddy`, `wg0`, `/etc/swarmclaw/caddy.env`, and `/var/backups/swarmclaw*` untouched.

---

## Step 1 — Non-Destructive Pre-Flight Audit (Mandatory)
Copy and run `deploy/audit-vps.sh` (strictly read-only) over SSH:
```bash
scp deploy/audit-vps.sh <user>@<vps-ip>:/tmp/audit-vps.sh
ssh <user>@<vps-ip> "chmod +x /tmp/audit-vps.sh && /tmp/audit-vps.sh"
```
Confirm:
- Exact Linux distro & kernel version (Debian 12/13 or Ubuntu 22.04/24.04 LTS expected)
- Actual CPU cores, RAM, and free disk space (`>= 30 GB` free recommended for FXServer + assets + DB + backups)
- Whether ports `30120` (TCP/UDP), `40120` (TCP), or `3306` (TCP) are already in use
- Whether MariaDB/MySQL, Docker, Nginx, or another game server is already running
- Confirm OVHcloud automated backup snapshot is enabled and recent in the OVHcloud console

---

## Step 2 — Base Security & Dedicated User
```bash
sudo adduser --system --group --home /opt/fivem --shell /bin/bash fivem
sudo apt-get update && sudo apt-get install -y git curl xz-utils tar ufw fail2ban screen
```
SSH hygiene (only **after** verifying SSH key login works in a second terminal!):
- Disable root password login (`PermitRootLogin prohibit-password` or `no`)
- Disable password auth (`PasswordAuthentication no`)

Firewall (UFW — verify SSH port first so you don't lock yourself out!):
```bash
sudo ufw allow OpenSSH
sudo ufw allow 30120/tcp comment 'FiveM FXServer TCP'
sudo ufw allow 30120/udp comment 'FiveM FXServer UDP'
# DO NOT allow 3306 (MariaDB stays localhost-only)
# DO NOT allow 40120 publicly (use SSH tunnel below!)
sudo ufw enable
sudo ufw status verbose
```

---

## Step 3 — Install MariaDB 12.3 LTS (Localhost-Only)
Verify if MariaDB is already installed before running! If installing fresh, follow the official MariaDB Foundation repository setup for your exact Debian/Ubuntu codename targeting `12.3` LTS:
- Reference: https://mariadb.org/download/?t=repo-config
- Confirm `bind-address = 127.0.0.1` in `/etc/mysql/mariadb.conf.d/50-server.cnf`.
- Create a **new** isolated database and least-privilege user (never touch existing databases):
```sql
CREATE DATABASE IF NOT EXISTS qbox_prod CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'qbox_prod'@'127.0.0.1' IDENTIFIED BY 'STRONG_RANDOM_PASSWORD';
GRANT ALL PRIVILEGES ON qbox_prod.* TO 'qbox_prod'@'127.0.0.1';
FLUSH PRIVILEGES;
SELECT VERSION(), JSON_VALUE('{"ok":true}', '$.ok');
```
- Suggested tuning (dedicated 12 GB host only — adjust if sharing VPS!):
  - `innodb_buffer_pool_size = 3G`
  - `innodb_log_file_size = 512M`
  - `max_connections = 150`
  - `slow_query_log = 1`, `long_query_time = 0.2`

---

## Step 4 — Install FXServer Linux Artifact (Matched to Dev Build `38435`)
Verify current recommended build before deploying:
```bash
curl -fsSL https://changelogs-live.fivem.net/api/changelog/versions/linux/server
```
Install under `/opt/fivem/server` as the `fivem` user:
```bash
sudo -u fivem mkdir -p /opt/fivem/{server,txData,backups}
sudo -u fivem curl -fL "https://cfx-downloads.akamaized.net/prod/01a23105-a67f-78e3-9b08-b9484342f464/fx.tar.xz" -o /tmp/fx.tar.xz
sudo -u fivem tar -xf /tmp/fx.tar.xz -C /opt/fivem/server
rm -f /tmp/fx.tar.xz
```

---

## Step 5 — Run FXServer via `systemd` (Verified Live on Ubuntu 26.04 LTS)
> **Important Linux note:** Running FXServer directly under `systemd` with default `StandardInput=null` sends immediate `EOF` on stdin, which FXServer interprets as `"Ctrl-C pressed in server console"` and exits. Use a read-write FIFO (`RuntimeDirectory=fivem` -> `/run/fivem/console.fifo`) with `exec` so FXServer stays direct `MainPID` with zero wrapper overhead.

Deployed unit `/etc/systemd/system/fivem.service` (direct boot with `server.cfg`):
```ini
[Unit]
Description=FiveM Qbox RP Server (FXServer b38435)
After=network-online.target mariadb.service
Wants=network-online.target
Requires=mariadb.service

[Service]
Type=simple
User=fivem
Group=fivem
WorkingDirectory=/opt/fivem/server-data
RuntimeDirectory=fivem
RuntimeDirectoryMode=0750
ExecStart=/bin/bash -c 'rm -f /run/fivem/console.fifo && mkfifo -m 600 /run/fivem/console.fifo && exec 3<>/run/fivem/console.fifo && exec /opt/fivem/server/run.sh +exec server.cfg <&3'
KillSignal=SIGINT
TimeoutStopSec=20
Restart=on-failure
RestartSec=10
LimitNOFILE=65536
NoNewPrivileges=true
PrivateTmp=true
StandardOutput=journal
StandardError=journal
SyslogIdentifier=fivem

[Install]
WantedBy=multi-user.target
```

Optional: to switch to **txAdmin** web UI later, create/use `fivem-txadmin.service` with `TXHOST_*` env vars (bound strictly to `127.0.0.1:40120`):
```ini
[Service]
Type=simple
User=fivem
Group=fivem
WorkingDirectory=/opt/fivem
Environment=TXHOST_DATA_PATH=/opt/fivem/txData
Environment=TXHOST_TXA_PORT=40120
Environment=TXHOST_INTERFACE=127.0.0.1
ExecStart=/opt/fivem/server/run.sh
Restart=on-failure
```
Enable & inspect logs:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now fivem-txadmin
sudo journalctl -u fivem-txadmin -f
```

### Accessing txAdmin Securely (No Public Port 40120)
From your local machine:
```powershell
ssh -N -L 40120:127.0.0.1:40120 <user>@<vps-ip>
```
Then open `http://127.0.0.1:40120` in your local browser.

---

## Step 6 — Automated Rotating Database Backups
OVHcloud's built-in automated backup keeps only 24 hours. Layer `deploy/backup-db.sh` on top (14-day rolling retention, credentials loaded from a `chmod 600` file `/opt/fivem/.db-backup.env`):
```bash
sudo install -m 750 -o fivem -g fivem deploy/backup-db.sh /opt/fivem/backup-db.sh
# Create /opt/fivem/.db-backup.env (chmod 600, owned by fivem):
# DB_NAME=qbox_prod
# DB_USER=qbox_prod
# DB_PASS=...
# BACKUP_DIR=/opt/fivem/backups
# RETENTION_DAYS=14
```
Schedule daily at 04:15 UTC via `fivem`'s crontab (`crontab -e`):
```cron
15 4 * * * /opt/fivem/backup-db.sh >> /opt/fivem/backups/backup.log 2>&1
```
**Always run a restore drill** into a scratch database before going live!

---

## Step 7 — Windows-to-Linux Pre-Deploy Checklist
- [ ] All resource names, `fxmanifest.lua` entries, and `require`/`ensure` paths use exact matching case (Linux filesystem is case-sensitive — verified `0` mismatches across `69` staged `fxmanifest.lua` resources on 2026-12-06).
- [ ] All `.sh` scripts use `LF` line endings (enforced by `.gitattributes`).
- [ ] Live `server.cfg` secrets are never stored in Git (`chmod 600 server.cfg`).
- [ ] Apply verified FXServer b38435 / `ox_lib v3.43` hardening ConVars: `sv_scriptHookAllowed 0`, `set sv_requestParanoia 3`, `set sv_filterRequestControl 4`, `set sv_enableNetworkedSounds false`, `set sv_enablePhoneCalls false`, `set sv_stateBagStrictMode true`, `set sv_protectServerEntities true`, `set sv_enableNetworkedScriptEntityStates false` (omit removed `sv_endpointprivacy` and internal `onesync`).
- [ ] **Rotate `sv_licenseKey`** in https://portal.cfx.re/servers/registration-keys before public production launch (generate dedicated key for the VPS IP).
- [ ] Note on `voice.cfg`: `pma-voice` proximity voice is enabled (`voice_useNativeAudio true`, `GRAVE` cycles Whisper/Normal/Shout). Review `voice_defaultRadio` (`LMENU` = Left Alt overlaps `ox_target` default Left Alt; consider rebinding radio push-to-talk e.g. `CAPITAL` / Caps Lock during playtest).
- [ ] `txAdmin` listening exclusively on `127.0.0.1:40120` (`ss -tulpn | grep 40120`).
- [ ] `mariadb` listening exclusively on `127.0.0.1:3306` (`ss -tulpn | grep 3306`).
- [ ] Verified clean boot with 0 fatal errors + verified backup restore drill.
