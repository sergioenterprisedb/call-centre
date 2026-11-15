#!/usr/bin/env bash
# docker-node-aidb.sh - add `aidb` to shared_preload_libraries on a node that was created before AIDB was part of the
# image, then restart Postgres. 01-enable-aidb.sh installs the package as root first and runs this as the postgres user.
set -eu
. /var/lib/postgresql/docker-pgd-lib.sh
NAME="$(node_name)"
PG_MAJOR="$(detect_pg_version)"
PGDATA="$EDB_PGE_ROOT/$PG_MAJOR/data"; BINDIR="$EDB_BIN_ROOT/$PG_MAJOR/bin"
if ! grep -q "^shared_preload_libraries.*aidb" "$PGDATA/postgresql.auto.conf"; then
    sed -i "s/^\(shared_preload_libraries = '.*\)'/\1,aidb'/" "$PGDATA/postgresql.auto.conf"
fi
grep -q "^aidb.allow_insecure_egress" "$PGDATA/postgresql.auto.conf" || echo "aidb.allow_insecure_egress = on" >> "$PGDATA/postgresql.auto.conf"
grep "^shared_preload_libraries" "$PGDATA/postgresql.auto.conf"
pgd node "$NAME" stop --pgdata "$PGDATA" --bindir "$BINDIR" || true
start_pg "$NAME" "$PGDATA" "$BINDIR"
echo "$NAME restarted with aidb preloaded."
