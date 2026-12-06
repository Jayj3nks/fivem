#!/usr/bin/env bash
# Safe, rotating MariaDB backup script (credentials loaded from chmod 600 env file).
set -euo pipefail

ENV_FILE="${1:-/opt/fivem/.db-backup.env}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Env file not found: $ENV_FILE" >&2
  exit 1
fi

# Verify env file is not world-readable
PERMS="$(stat -c '%a' "$ENV_FILE" 2>/dev/null || echo '000')"
if [[ "${PERMS: -1}" != "0" ]]; then
  echo "ERROR: Refusing to read world-accessible env file ($PERMS). Run: chmod 600 $ENV_FILE" >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

: "${DB_HOST:=127.0.0.1}"
: "${DB_PORT:=3306}"
: "${DB_NAME:?DB_NAME is required}"
: "${DB_USER:?DB_USER is required}"
: "${DB_PASS:?DB_PASS is required}"
: "${BACKUP_DIR:=/opt/fivem/backups}"
: "${RETENTION_DAYS:=14}"

mkdir -p "$BACKUP_DIR"
chmod 750 "$BACKUP_DIR"

DUMP_BIN="$(command -v mariadb-dump || command -v mysqldump || true)"
if [[ -z "$DUMP_BIN" ]]; then
  echo "ERROR: Neither mariadb-dump nor mysqldump is installed." >&2
  exit 1
fi

STAMP="$(date -u '+%Y%m%dT%H%M%SZ')"
OUT_FILE="${BACKUP_DIR}/${DB_NAME}_${STAMP}.sql.gz"
TMP_FILE="${OUT_FILE}.tmp"

# Pass password via temporary option file to avoid exposing it in process args
CNF_TMP="$(mktemp)"
trap 'rm -f "$CNF_TMP" "$TMP_FILE"' EXIT
chmod 600 "$CNF_TMP"
cat > "$CNF_TMP" <<EOF
[client]
host=${DB_HOST}
port=${DB_PORT}
user=${DB_USER}
password=${DB_PASS}
EOF

"$DUMP_BIN" \
  --defaults-extra-file="$CNF_TMP" \
  --single-transaction \
  --routines \
  --triggers \
  --events \
  --hex-blob \
  --default-character-set=utf8mb4 \
  "$DB_NAME" | gzip -9 > "$TMP_FILE"

gzip -t "$TMP_FILE"
mv "$TMP_FILE" "$OUT_FILE"
chmod 600 "$OUT_FILE"

# Prune backups older than RETENTION_DAYS (cd first so unprivileged cwd is always readable)
cd "$BACKUP_DIR"
find "$BACKUP_DIR" -maxdepth 1 -type f -name "${DB_NAME}_*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete

echo "[$(date -u '+%Y-%m-%dT%H:%M:%SZ')] OK: Created $OUT_FILE ($(du -h "$OUT_FILE" | cut -f1))"
