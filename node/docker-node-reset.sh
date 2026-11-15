#!/usr/bin/env bash
# docker-node-reset.sh - stop Postgres and wipe the node back to idle (used when the country is changed).
set -u
. /var/lib/postgresql/docker-pgd-lib.sh
PG_MAJOR="$(detect_pg_version || echo 17)"
pg_ctl -D "$EDB_PGE_ROOT/$PG_MAJOR/data" stop -m immediate >/dev/null 2>&1 || true
pkill -u postgres -x postgres >/dev/null 2>&1 || true
find "$EDB_PGE_ROOT/17" "$EDB_PGE_ROOT/18" -mindepth 1 -delete 2>/dev/null || true
mkdir -p "$EDB_PGE_ROOT/17/data" "$EDB_PGE_ROOT/18/data"
rm -f "$NODE_NAME_FILE"
echo "$PGD_HOST_NAME reset."
