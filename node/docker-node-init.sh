#!/usr/bin/env bash
# docker-node-init.sh - create the PGD group on this node (the first node of the cluster), with TDE.
# Driven by the app after the country is chosen. PGD_NODE_NAME comes from the app.
set -eu
. /var/lib/postgresql/docker-pgd-lib.sh
NAME="${PGD_NODE_NAME:?node name required}"
PG_MAJOR=17
PGDATA="$EDB_PGE_ROOT/$PG_MAJOR/data"; BINDIR="$EDB_BIN_ROOT/$PG_MAJOR/bin"
export PATH="$BINDIR:$PATH"

if [ -s "$EDB_PGE_ROOT/17/data/PG_VERSION" ] || [ -s "$EDB_PGE_ROOT/18/data/PG_VERSION" ]; then
    echo "Already provisioned." >&2; exit 1
fi
set -x
pgd node "$NAME" setup --verbose \
    --dsn "host=$PGD_HOST_NAME port=5432 dbname=$POSTGRES_DB user=$POSTGRES_USER" \
    --listen-addr "$PGD_HOST_NAME,localhost" \
    --initial-node-count 3 \
    --pgdata "$PGDATA" --bindir "$BINDIR" \
    --log-file "$EDB_PGE_ROOT/$PG_MAJOR/logfile" \
    --cluster-name "$PGD_CLUSTER_NAME" --group-name "$PGD_NODE_GROUP" \
    "${TDE_ARGS[@]}" || { rm -rf "$PGDATA"; exit 1; }
echo "$NAME" > "$NODE_NAME_FILE"
persist_conf "$PGDATA"
pgd node "$NAME" stop --pgdata "$PGDATA" --bindir "$BINDIR"
start_pg "$NAME" "$PGDATA" "$BINDIR"
echo "Node $NAME created the group $PGD_NODE_GROUP."
