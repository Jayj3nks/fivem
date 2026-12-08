#!/usr/bin/env bash
# Read-only operational health check for the FiveM Qbox VPS stack.
# Exits 0 when all critical checks pass, non-zero if a service/endpoint is degraded.
# Safe to run manually or from cron/monitoring; prints zero secrets.

set -euo pipefail

FAIL=0
ok()   { printf '[OK]   %s\n' "$1"; }
warn() { printf '[WARN] %s\n' "$1"; }
err()  { printf '[FAIL] %s\n' "$1"; FAIL=1; }

echo "=== FiveM Qbox VPS Health Check ($(date -u '+%Y-%m-%d %H:%M:%S UTC')) ==="

for unit in fivem.service mariadb.service fivem-db-backup.timer; do
    state="$(systemctl is-active "$unit" 2>/dev/null || echo inactive)"
    if [[ "$state" == "active" ]]; then
        ok "$unit is active"
    else
        err "$unit is $state"
    fi
done

restarts="$(systemctl show fivem.service -p NRestarts --value 2>/dev/null || echo '?')"
mem_bytes="$(systemctl show fivem.service -p MemoryCurrent --value 2>/dev/null || echo 0)"
if [[ "$mem_bytes" =~ ^[0-9]+$ ]]; then
    mem_mib=$(( mem_bytes / 1024 / 1024 ))
else
    mem_mib="?"
fi
uptime_since="$(systemctl show fivem.service -p ActiveEnterTimestamp --value 2>/dev/null || echo '?')"
echo "       fivem.service uptime_since=$uptime_since restarts=$restarts memory=${mem_mib}MiB"

# Local FXServer HTTP probe
if info_json="$(curl -fsS --max-time 4 http://127.0.0.1:30120/info.json 2>/dev/null)"; then
    res_count="$(printf '%s' "$info_json" | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d.get('resources',[])))" 2>/dev/null || echo '?')"
    ok "FXServer HTTP /info.json reachable (resources=$res_count)"
else
    err "FXServer HTTP /info.json unreachable on 127.0.0.1:30120"
fi

if dyn_json="$(curl -fsS --max-time 4 http://127.0.0.1:30120/dynamic.json 2>/dev/null)"; then
    players="$(printf '%s' "$dyn_json" | python3 -c "import sys,json; d=json.load(sys.stdin); print(f\"{d.get('clients','?')}/{d.get('sv_maxclients','?')}\")" 2>/dev/null || echo '?')"
    ok "Players online: $players"
else
    warn "Could not fetch /dynamic.json"
fi

# MariaDB table & slow-query check (via root socket when run with sudo)
if command -v mariadb >/dev/null 2>&1; then
    if tbl_cnt="$(mariadb -Nse "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='qbox_prod';" 2>/dev/null)"; then
        slow_cnt="$(mariadb -Nse "SHOW GLOBAL STATUS LIKE 'Slow_queries';" 2>/dev/null | awk '{print $2}')"
        ok "MariaDB qbox_prod reachable (tables=$tbl_cnt, slow_queries=${slow_cnt:-0})"
    else
        warn "MariaDB socket check skipped (run with sudo for DB stats)"
    fi
fi

# Backup freshness check
BACKUP_DIR="/opt/fivem/backups"
if [[ -d "$BACKUP_DIR" ]]; then
    latest="$(find "$BACKUP_DIR" -maxdepth 1 -type f -name '*.sql.gz' -printf '%T@ %s %f\n' 2>/dev/null | sort -nr | head -n 1 || true)"
    if [[ -n "$latest" ]]; then
        ts="$(printf '%s' "$latest" | awk '{print int($1)}')"
        sz="$(printf '%s' "$latest" | awk '{print $2}')"
        fn="$(printf '%s' "$latest" | awk '{print $3}')"
        age_h=$(( ( $(date +%s) - ts ) / 3600 ))
        if (( age_h <= 26 )); then
            ok "Latest DB backup: $fn (${sz} bytes, ${age_h}h old)"
        else
            warn "Latest DB backup is stale: $fn (${age_h}h old)"
        fi
    else
        warn "No .sql.gz backups found in $BACKUP_DIR"
    fi
fi

# Host memory & disk utilization
read -r mem_total mem_avail < <(awk '/MemTotal:/ {t=$2} /MemAvailable:/ {a=$2} END {printf "%d %d\n", t/1024, a/1024}' /proc/meminfo)
disk_pct="$(df -P / | awk 'NR==2 {gsub(/%/,"",$5); print $5}')"
disk_avail="$(df -hP / | awk 'NR==2 {print $4}')"
echo "       Host RAM available: ${mem_avail}MiB / ${mem_total}MiB | Disk / used: ${disk_pct}% (${disk_avail} free)"
if (( disk_pct >= 85 )); then
    warn "Root disk usage is high (${disk_pct}%)"
fi

# Recent journald script errors & server hitches (last 1 hour)
err_lines="$(journalctl -u fivem.service --since '1 hour ago' --no-pager 2>/dev/null | grep -cE 'SCRIPT ERROR|Could not start resource|Couldn.t start resource' || true)"
hitch_lines="$(journalctl -u fivem.service --since '1 hour ago' --no-pager 2>/dev/null | grep -cE 'server thread hitch warning' || true)"
if (( err_lines == 0 )); then
    ok "Zero script/resource errors in last 1h (hitches=$hitch_lines)"
else
    err "Found $err_lines script/resource error line(s) in last 1h (hitches=$hitch_lines)"
fi

exit "$FAIL"
