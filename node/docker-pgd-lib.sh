#!/usr/bin/env bash
# docker-pgd-lib.sh - shared helpers, sourced by the other node scripts. Not executable on its own.

EDB_PGE_ROOT="/var/lib/edb-pge"
EDB_BIN_ROOT="/usr/lib/edb-pge"
NODE_NAME_FILE="$EDB_PGE_ROOT/node_name"   # written when the node is set up; the node's PGD name depends on the chosen country

POSTGRES_DB="${POSTGRES_DB:-pgddb}"
POSTGRES_USER="${POSTGRES_USER:-postgres}"
PGD_HOST_NAME="${PGD_HOST_NAME:-$(xargs < /etc/hostname)}"
PGD_NODE_GROUP="${PGD_NODE_GROUP:-group-1}"
PGD_CLUSTER_NAME="${PGD_CLUSTER_NAME:-pgd}"
export PGPASSWORD="${PGPASSWORD:-${POSTGRES_PASSWORD:-}}"

# Sizing is set explicitly: `pgd node setup --initial-node-count` undershoots what an all-to-all cluster needs
# once nodes are added (each peer costs a receiver plus 2 writers, plus ~7 fixed BDR workers).
MAX_WORKER_PROCESSES="${MAX_WORKER_PROCESSES:-40}"
MAX_WAL_SENDERS="${MAX_WAL_SENDERS:-25}"
MAX_REPLICATION_SLOTS="${MAX_REPLICATION_SLOTS:-30}"

node_name() {
    if [ -s "$NODE_NAME_FILE" ]; then cat "$NODE_NAME_FILE"; else echo "${PGD_NODE_NAME:-}"; fi
}

# The current major (17 or 18): the highest one with data. `pgd node upgrade` leaves the old data directory
# in place, so an upgraded node has both; an unfinished upgrade leaves a marker and the node stays on 17.
detect_pg_version() {
    for v in 18 17; do
        [ -e "$EDB_PGE_ROOT/$v/UPGRADE_IN_PROGRESS" ] && continue
        if [ -s "$EDB_PGE_ROOT/$v/data/PG_VERSION" ]; then echo "$v"; return 0; fi
    done
    return 1
}

# TDE: every node encrypts its data directory with AES (key wrapped by the command in PGDATAKEYWRAPCMD).
# Production would point these commands at a KMS/HSM/Vault; the demo wraps the key with openssl and a passphrase.
TDE_ARGS=(--data-encryption --data-encryption-keylen 256
          --key-wrap-command "$PGDATAKEYWRAPCMD" --key-unwrap-command "$PGDATAKEYUNWRAPCMD")

# Settings that must live in postgresql.auto.conf (not only as -c flags): a physical join clones this file, and
# Postgres refuses to replay WAL with a lower max_worker_processes than the primary ran with.
# aidb.allow_insecure_egress: a model server on the host (LM Studio) speaks plain HTTP, which AIDB only allows to
# private IP addresses and when asked to.
# shared_preload_libraries is appended as a literal line because ALTER SYSTEM re-quotes the comma list wrongly.
persist_conf() {
    cat >> "$1/postgresql.auto.conf" <<-CONF
	max_worker_processes = $MAX_WORKER_PROCESSES
	max_wal_senders = $MAX_WAL_SENDERS
	max_replication_slots = $MAX_REPLICATION_SLOTS
	shared_preload_libraries = 'bdr,pg_stat_statements,aidb'
	pg_stat_statements.track = all
	aidb.allow_insecure_egress = on
	CONF
}

# Start Postgres as a background process (the container's PID 1 is an idle `tail`), so stopping or restarting
# it never tears the container down. The Raft timeouts are lowered because all nodes share one Docker bridge.
start_pg() {  # $1 name  $2 pgdata  $3 bindir
    rm -f "$2/postmaster.pid"   # stale after docker kill; `pgd node start` would mistake a reused PID for a live server
    pgd node "$1" start --pgdata "$2" --bindir "$3" \
        --options="-c bdr.raft_global_election_timeout=1000" \
        --options="-c bdr.raft_group_election_timeout=1000" \
        --options="-c max_worker_processes=$MAX_WORKER_PROCESSES" \
        --options="-c max_wal_senders=$MAX_WAL_SENDERS" \
        --options="-c max_replication_slots=$MAX_REPLICATION_SLOTS"
}
