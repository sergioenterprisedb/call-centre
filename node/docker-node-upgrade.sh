#!/usr/bin/env bash
# docker-node-upgrade.sh - upgrade this node from Postgres 17 to 18 in place with `pgd node upgrade` (a pg_upgrade
# wrapper that also handles the PGD side). Run by the app on one node at a time: in a rolling upgrade the other
# nodes keep serving reads and writes while this one is down. The TDE key is carried over to the new cluster.
set -eu
. /var/lib/postgresql/docker-pgd-lib.sh
NAME="$(node_name)"
OLD=17; NEW=18
OLD_PGDATA="$EDB_PGE_ROOT/$OLD/data"; NEW_PGDATA="$EDB_PGE_ROOT/$NEW/data"
OLD_BINDIR="$EDB_BIN_ROOT/$OLD/bin"; NEW_BINDIR="$EDB_BIN_ROOT/$NEW/bin"
MARKER="$EDB_PGE_ROOT/$NEW/UPGRADE_IN_PROGRESS"
set -x
if [ -e "$MARKER" ]; then
    echo "Discarding the unfinished Postgres $NEW cluster from an interrupted upgrade."
    find "$NEW_PGDATA" -mindepth 1 -delete
fi
[ -s "$NEW_PGDATA/PG_VERSION" ] && [ ! -e "$MARKER" ] && { echo "Already on Postgres $NEW." >&2; exit 1; }
[ -s "$OLD_PGDATA/PG_VERSION" ] || { echo "Not provisioned; nothing to upgrade." >&2; exit 1; }

echo "Upgrading $NAME from Postgres $OLD to $NEW."
touch "$MARKER"
pgd node "$NAME" stop --pgdata "$OLD_PGDATA" --bindir "$OLD_BINDIR" || true

UPGRADE_ARGS=(
    --old-bindir "$OLD_BINDIR" --new-bindir "$NEW_BINDIR"
    --old-datadir "$OLD_PGDATA" --new-datadir "$NEW_PGDATA"
    --database "$POSTGRES_DB" --username "$POSTGRES_USER"
    --old-port 5432 --new-port 5432
    --socketdir /var/run/edb-pge      # this cluster's unix socket directory
    --jobs 2 --verbose
    # TDE: the new cluster is created encrypted with the same key (still wrapped by the same command)
    --data-encryption --data-encryption-keylen 256
    --key-wrap-command "$PGDATAKEYWRAPCMD" --key-unwrap-command "$PGDATAKEYUNWRAPCMD"
    --copy-key-from "$OLD_PGDATA/pg_encryption/key.bin"
)
pgd node "$NAME" upgrade "${UPGRADE_ARGS[@]}" --prepare
pgd node "$NAME" upgrade "${UPGRADE_ARGS[@]}"

persist_conf "$NEW_PGDATA"
start_pg "$NAME" "$NEW_PGDATA" "$NEW_BINDIR"   # the node catches up from its peers, which kept replicating
rm -f "$MARKER"
echo "Upgrade of $NAME to Postgres $NEW complete."
