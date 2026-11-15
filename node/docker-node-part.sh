#!/usr/bin/env bash
# docker-node-part.sh - remove this node from the PGD cluster (`pgd node part`) and reset it to the idle state
# docker-node-join.sh expects, so it can be added again later.
set -eu
. /var/lib/postgresql/docker-pgd-lib.sh
NAME="$(node_name)"
PG_MAJOR="$(detect_pg_version || echo 17)"
PGDATA="$EDB_PGE_ROOT/$PG_MAJOR/data"; BINDIR="$EDB_BIN_ROOT/$PG_MAJOR/bin"
export PATH="$BINDIR:$PATH"
[ -s "$PGDATA/PG_VERSION" ] || { echo "Not currently provisioned; nothing to part." >&2; exit 1; }
set -x
echo "Parting $NAME from the cluster."

# `part` only reports the request as accepted (exit code and node-name lookups are not a done-signal: the row is
# renamed to a UUID while cleanup runs), and it has been seen to hang. Bound it, then poll for PART_* states to clear.
set +e
timeout 60 pgd node "$NAME" part
rc=$?
set -e
if [ "$rc" -eq 124 ]; then
    echo "pgd node part did not answer within 60s; local data left in place. Check bdr.node_summary." >&2; exit 1
fi
for _ in $(seq 1 30); do
    n=$(psql "$PGD_JOIN_NODE_DSN" -tAc "SELECT count(*) FROM bdr.node_summary WHERE peer_state_name LIKE 'PART%'")
    [ "$n" = "0" ] && break
    sleep 1
done
pgd node "$NAME" stop --pgdata "$PGDATA" --bindir "$BINDIR" || true
find "$EDB_PGE_ROOT/17/data" "$EDB_PGE_ROOT/18/data" -mindepth 1 -delete 2>/dev/null || true
rm -f "$NODE_NAME_FILE"
