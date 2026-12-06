#!/usr/bin/env bash
# Strictly READ-ONLY pre-flight audit for the OVHcloud Linux VPS.
# Makes zero modifications and outputs no secrets.
set -euo pipefail

echo "=== VPS Pre-Flight Audit ($(date -u '+%Y-%m-%dT%H:%M:%SZ')) ==="
echo

echo "--- OS & Kernel ---"
if [[ -f /etc/os-release ]]; then
  grep -E '^(PRETTY_NAME|VERSION_ID|ID)=' /etc/os-release || true
fi
uname -a
echo

echo "--- CPU ---"
nproc
lscpu 2>/dev/null | grep -E '^(Model name|Architecture|CPU\(s\)|Thread|Core|Socket|CPU MHz)' || true
echo

echo "--- Memory & Swap ---"
free -h
echo

echo "--- Disk Usage ---"
df -h -x tmpfs -x devtmpfs
echo

echo "--- Listening TCP/UDP Ports (checking 22, 3306, 30120, 40120) ---"
ss -tulpn 2>/dev/null || netstat -tulpn 2>/dev/null || echo "ss/netstat unavailable (try with sudo)"
echo

echo "--- Firewall Status ---"
if command -v ufw >/dev/null 2>&1; then
  ufw status 2>/dev/null || echo "ufw requires sudo to inspect"
elif command -v firewall-cmd >/dev/null 2>&1; then
  firewall-cmd --state 2>/dev/null || echo "firewalld requires sudo"
else
  echo "No ufw/firewalld detected"
fi
echo

echo "--- Existing Database / Container / Game Services ---"
for bin in mariadb mysqld mysql docker podman nginx apache2 caddy git curl tar xz screen tmux; do
  if command -v "$bin" >/dev/null 2>&1; then
    printf "  %-10s: %s\n" "$bin" "$(command -v "$bin")"
  else
    printf "  %-10s: not installed\n" "$bin"
  fi
done
echo

if command -v mariadb >/dev/null 2>&1; then
  mariadb --version || true
elif command -v mysql >/dev/null 2>&1; then
  mysql --version || true
fi

if command -v systemctl >/dev/null 2>&1; then
  echo "--- Matching systemd services ---"
  systemctl list-units --type=service --all 2>/dev/null | grep -iE 'maria|mysql|docker|fivem|fxserver|txadmin|nginx|caddy' || echo "  (none)"
fi
echo

echo "--- Existing /opt directories ---"
ls -la /opt 2>/dev/null || true
echo

echo "=== Audit complete (no changes were made) ==="
