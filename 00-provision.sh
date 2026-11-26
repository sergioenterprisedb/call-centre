#!/usr/bin/env bash
# Create the payments PGD environment: 5 idle PGD node containers and the web app. The country (and with it the
# 3 bank sites of the cluster) is chosen in the UI once it opens.
#
#   ./00-provision.sh                  # build, start, wait until the app answers
#   COUNTRY=es ./00-provision.sh       # optional: preselect the country and skip the picker
#   COUNTRY=ma LANGUAGE=dr ./00-provision.sh   # optional: also preselect the data language (dr, ar, fr, en, es, it)
#   WEB_PORT=9000 ./00-provision.sh    # force a port (otherwise the first free one from 8080)
#   PGE17_VERSION=17.10-1.bookworm ./00-provision.sh   # start from another 17.x minor (see the Patching tab)
#   LLM_MODEL=... LLM_URL=... EMBED_MODEL=... EMBED_URL=... ./00-provision.sh   # other model server (default: LM Studio on the Mac)
#   KUBECONFIG=~/.kube/other ./00-provision.sh   # optional: kubeconfig of the Kubernetes cluster (default: ~/.kube/config)
#
# Records what it created in .state/ and .env so 99-deprovision.sh removes exactly that.
set -euo pipefail
cd "$(dirname "$0")"

. ./prerequisites.sh docker token   # exports EDB_SUBSCRIPTION_TOKEN, fails if missing or rejected

export KUBECONFIG="${KUBECONFIG:-$HOME/.kube/config}"   # kubectl/helm access to the Kubernetes cluster

say() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
port_free() { ! (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

if [[ -z ${WEB_PORT:-} ]]; then
  WEB_PORT=8080
  until port_free "$WEB_PORT"; do
    say "port $WEB_PORT is in use, trying the next one"
    WEB_PORT=$((WEB_PORT + 1))
  done
elif ! port_free "$WEB_PORT"; then
  echo "Requested WEB_PORT=$WEB_PORT is already in use." >&2; exit 1
fi
say "Web UI port: $WEB_PORT"

mkdir -p .state
PG_PASSWORD="${PG_PASSWORD:-$(openssl rand -hex 10)}"
TDE_PASSPHRASE="${TDE_PASSPHRASE:-$(openssl rand -hex 16)}"
umask 077
{
  printf 'WEB_PORT=%s\nPG_PASSWORD=%s\nTDE_PASSPHRASE=%s\nCOUNTRY=%s\nPGE17_VERSION=%s\n' \
    "$WEB_PORT" "$PG_PASSWORD" "$TDE_PASSPHRASE" "${COUNTRY:-}" "${PGE17_VERSION:-17.11-2.bookworm}"
  for v in LLM_PROVIDER LLM_MODEL LLM_URL LLM_API_KEY EMBED_MODEL EMBED_MODEL_MULTI EMBED_URL LANGUAGE; do
    [[ -n ${!v:-} ]] && printf '%s=%s\n' "$v" "${!v}"
  done
} > .env   # read by docker compose
echo "provisioned=$(date -u +%FT%TZ) web_port=$WEB_PORT" > .state/provisioned

say "Building images (first build downloads the EDB packages, a few minutes)"
docker compose build

say "Starting the containers"
docker compose up -d

say "Waiting for the app"
for _ in $(seq 1 60); do
  if curl -sf "http://127.0.0.1:$WEB_PORT/api/health" >/dev/null 2>&1; then
    cat <<EOM

Ready.
  Web UI : http://127.0.0.1:$WEB_PORT   (pick the country there; the cluster forms in about 2 minutes)
  Nodes  : bk-host-1..3 become the PGD nodes of the country's three bank sites; bk-host-4/5 are spares
  Models : AI features use LM Studio on this Mac (chat + embeddings, port 1234); without it the app falls back to keyword search and templated replies
  Remove : ./99-deprovision.sh -y
EOM
    exit 0
  fi
  sleep 2
done
{
  echo "Timed out waiting for the app. Diagnostics:"
  docker compose ps -a; docker compose logs --tail 25 app
} >&2
exit 1
