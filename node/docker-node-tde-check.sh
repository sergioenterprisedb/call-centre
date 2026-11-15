#!/usr/bin/env bash
# docker-node-tde-check.sh <relative-file-of-the-table> <text> - look at the node's data files the way someone with
# disk access would, and compare with a throw-away Postgres that has no TDE holding the same text.
# Prints key=value lines for the app.
set -u
. /var/lib/postgresql/docker-pgd-lib.sh
PG_MAJOR="$(detect_pg_version || echo 17)"
PGDATA="$EDB_PGE_ROOT/$PG_MAJOR/data"; BIN="$EDB_BIN_ROOT/$PG_MAJOR/bin"
export PATH="$BIN:$PATH"
REL="$1"; NAME="$2"
snip() { grep -a -o -m1 -- ".\{0,14\}$NAME.\{0,14\}" "$1" 2>/dev/null | tr -c '[:print:]' '.' | head -c 60; }

echo "file=$REL"
echo "tde_matches=$(grep -c -a -F -- "$NAME" "$PGDATA/$REL" 2>/dev/null || true)"
echo "tde_files_with_match=$(grep -r -l -a -F -- "$NAME" "$PGDATA/base" "$PGDATA/pg_wal" 2>/dev/null | wc -l)"
echo "tde_hex=$(od -An -tx1 -N24 "$PGDATA/$REL" | tr -s ' \n' ' ')"
echo "key_fingerprint=$(sha256sum "$PGDATA/pg_encryption/key.bin" | cut -c1-16)"
echo "key_bytes=$(stat -c %s "$PGDATA/pg_encryption/key.bin")"

# Control: same text in a Postgres without TDE
CTL="$(mktemp -d)"
initdb -D "$CTL" -A trust --no-sync -U postgres >/dev/null 2>&1
pg_ctl -D "$CTL" -o "-p 5499 -c listen_addresses='' -k $CTL" -w -s start >/dev/null 2>&1
psql -h "$CTL" -p 5499 -U postgres -d postgres -q -v n="$NAME" >/dev/null 2>&1 <<'SQL'
create table p(name text);
insert into p select :'n' from generate_series(1,5);
checkpoint;
SQL
F="$(psql -h "$CTL" -p 5499 -U postgres -d postgres -tAc "select pg_relation_filepath('p')" 2>/dev/null)"
echo "plain_matches=$(grep -c -a -F -- "$NAME" "$CTL/$F" 2>/dev/null || true)"
echo "plain_snippet=$(snip "$CTL/$F")"
pg_ctl -D "$CTL" -m immediate -s stop >/dev/null 2>&1
rm -rf "$CTL"
