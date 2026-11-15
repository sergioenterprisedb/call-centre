#!/usr/bin/env bash
# docker-node-minor.sh - restart Postgres on this node so it runs the freshly installed minor-release binaries.
# The app installs the package as root first (apt-get install edb-postgresextended-<major>=<version>), then runs this
# as the postgres user. A fast restart: the other nodes serve meanwhile and this one catches up afterwards.
set -eu
. /var/lib/postgresql/docker-pgd-lib.sh
NAME="$(node_name)"
PG_MAJOR="$(detect_pg_version)"
PGDATA="$EDB_PGE_ROOT/$PG_MAJOR/data"; BINDIR="$EDB_BIN_ROOT/$PG_MAJOR/bin"
set -x
pgd node "$NAME" stop --pgdata "$PGDATA" --bindir "$BINDIR" || true
start_pg "$NAME" "$PGDATA" "$BINDIR"
echo "$NAME restarted on $("$BINDIR/postgres" --version)."
