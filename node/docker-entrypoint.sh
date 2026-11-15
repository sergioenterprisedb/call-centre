#!/usr/bin/env bash
# Every node container boots idle and unconfigured: the app decides the country, then bootstraps/joins the
# nodes with docker-node-init.sh / docker-node-join.sh. Once a node has data (also after `docker kill` and
# `docker start`) this script just starts Postgres again, with TDE's unwrap command from the environment.
set -eu
. /var/lib/postgresql/docker-pgd-lib.sh

cat > /etc/edb/pgd-cli/pgd-cli-config.yml <<'EOF'
cluster:
  name: pgd
  endpoints:
    - host=host-1 dbname=pgddb port=5432
    - host=host-2 dbname=pgddb port=5432
    - host=host-3 dbname=pgddb port=5432
EOF

PG_MAJOR="$(detect_pg_version || true)"
if [ -z "$PG_MAJOR" ]; then
    echo "${PGD_HOST_NAME}: idle, no country selected yet."
    exec tail -f /dev/null
fi
NAME="$(node_name)"
echo "Starting Postgres $PG_MAJOR on $NAME (${PGD_HOST_NAME})."
PGDATA="$EDB_PGE_ROOT/$PG_MAJOR/data"; BINDIR="$EDB_BIN_ROOT/$PG_MAJOR/bin"
pgd node "$NAME" stop --pgdata "$PGDATA" --bindir "$BINDIR" || true
start_pg "$NAME" "$PGDATA" "$BINDIR"
exec tail -f /dev/null
