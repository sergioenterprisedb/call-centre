#!/usr/bin/env bash
# Add AIDB to a cluster that is already running (created before AIDB was part of the node image): installs the package
# on every running node and restarts Postgres with `aidb` preloaded, one node at a time. New clusters (00-provision.sh)
# already have it. Run it once, then restart the app so it creates the extension, the models and the knowledge base:
#   ./01-enable-aidb.sh && docker compose restart app
set -euo pipefail
cd "$(dirname "$0")"
say() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }

for n in 1 2 3 4 5; do
  c="bk-host-$n"
  docker exec "$c" pgrep -x postgres >/dev/null 2>&1 || { say "$c: Postgres is not running, skipping"; continue; }
  major=$(docker exec "$c" psql -U postgres -d pgddb -tAc 'show server_version_num' | cut -c1-2)
  docker cp node/docker-node-aidb.sh "$c":/var/lib/postgresql/   # containers built before AIDB do not have it
  docker exec -u root "$c" bash -c 'chown postgres: /var/lib/postgresql/docker-node-aidb.sh; chmod +x /var/lib/postgresql/docker-node-aidb.sh'
  say "$c: installing edb-postgresextended-$major-aidb"
  docker exec -u root "$c" bash -c "apt-get update -qq >/dev/null && apt-get install -y -qq edb-postgresextended-$major-aidb >/dev/null"
  say "$c: preloading aidb and restarting"
  docker exec -u postgres "$c" /var/lib/postgresql/docker-node-aidb.sh
  sleep 5
done
say "Done. Restart the app: docker compose restart app"
