#!/usr/bin/env bash
# docker-node-join.sh - join this idle node to the running PGD cluster (physical join: a live copy of a peer,
# including the TDE key). Used at country setup for nodes 2 and 3, and by "Add node" for the spares.
# PG_MAJOR must match the cluster's current major version.
set -eu
. /var/lib/postgresql/docker-pgd-lib.sh
NAME="${PGD_NODE_NAME:?node name required}"
PG_MAJOR="${PG_MAJOR:-17}"
PGDATA="$EDB_PGE_ROOT/$PG_MAJOR/data"; BINDIR="$EDB_BIN_ROOT/$PG_MAJOR/bin"
export PATH="$BINDIR:$PATH"

if [ -s "$EDB_PGE_ROOT/17/data/PG_VERSION" ] || [ -s "$EDB_PGE_ROOT/18/data/PG_VERSION" ]; then
    echo "Already provisioned; nothing to join." >&2; exit 1
fi
set -x
# Drop any stale registration left by a previous add/remove cycle of this name.
psql "$PGD_JOIN_NODE_DSN" -tA -c 'SELECT bdr.run_on_all_nodes($$ SELECT bdr.drop_node('"'$NAME'"', force := true) $$);' || true

pgd node "$NAME" setup --verbose \
    --dsn "host=$PGD_HOST_NAME port=5432 dbname=$POSTGRES_DB user=$POSTGRES_USER" \
    --listen-addr "$PGD_HOST_NAME,localhost" \
    --pgdata "$PGDATA" --bindir "$BINDIR" \
    --log-file "$EDB_PGE_ROOT/$PG_MAJOR/logfile" \
    --cluster-dsn "$PGD_JOIN_NODE_DSN" \
    --group-name "$PGD_NODE_GROUP" --cluster-name "$PGD_CLUSTER_NAME" \
    "${TDE_ARGS[@]}" || { rm -rf "$PGDATA"; exit 1; }
echo "$NAME" > "$NODE_NAME_FILE"
persist_conf "$PGDATA"
pgd node "$NAME" stop --pgdata "$PGDATA" --bindir "$BINDIR"
start_pg "$NAME" "$PGDATA" "$BINDIR"
echo "Node $NAME joined."
