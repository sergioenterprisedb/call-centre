#!/usr/bin/env bash
# Check prerequisites for the payments PGD demo. Sourced by 00-provision.sh.
#
#   ./prerequisites.sh [docker] [token]    # standalone check
#   . ./prerequisites.sh docker token      # sourced: exports EDB_SUBSCRIPTION_TOKEN
#
# The token check verifies the file exists, is not empty, and is accepted by
# the EDB repository server (HTTP 200 for the enterprise and postgres_distributed repos).

TOKEN_FILE="${EDB_TOKEN_FILE:-$HOME/.tokens/edb_subscription_token}"
_pr_failed=0
if [[ -t 1 ]]; then _g=$(tput setaf 2); _r=$(tput setaf 1); _z=$(tput sgr0); else _g=''; _r=''; _z=''; fi
_ok()   { printf '%s[OK]%s %s\n' "$_g" "$_z" "$1"; }
_fail() { printf '%s[ERROR]%s %s\n' "$_r" "$_z" "$1" >&2; _pr_failed=1; }

check_docker() {
  command -v docker >/dev/null 2>&1 || { _fail 'Docker CLI is not installed or not on PATH.'; return; }
  docker info >/dev/null 2>&1 || { _fail 'Docker daemon is not running or permission was denied.'; return; }
  docker compose version >/dev/null 2>&1 || { _fail 'Docker Compose v2 is not available.'; return; }
  _ok "Docker and Compose are available ($(docker --version))."
}

check_token() {
  [[ -f $TOKEN_FILE ]] || { _fail "EDB subscription token file not found: $TOKEN_FILE"; return; }
  [[ -r $TOKEN_FILE ]] || { _fail "Token file is not readable: $TOKEN_FILE"; return; }
  local t; t=$(tr -d '[:space:]' < "$TOKEN_FILE")
  [[ -n $t ]] || { _fail "Token file is empty: $TOKEN_FILE"; return; }
  command -v curl >/dev/null 2>&1 || { _fail 'curl is required to validate the token.'; return; }
  local repo code
  for repo in enterprise postgres_distributed; do
    code=$(curl -s -o /dev/null -w '%{http_code}' -I --max-time 20 "https://downloads.enterprisedb.com/$t/$repo/setup.deb.sh")
    if [[ $code != 200 ]]; then
      _fail "EDB token rejected for the '$repo' repository (HTTP $code)."; return
    fi
  done
  export EDB_SUBSCRIPTION_TOKEN=$t
  _ok "EDB subscription token is present and valid (enterprise + postgres_distributed repos)."
}

[[ $# -gt 0 ]] || set -- docker token
for _c in "$@"; do
  case $_c in
    docker) check_docker ;;
    token)  check_token ;;
    *) _fail "Unknown check: $_c" ;;
  esac
done
if (( _pr_failed )); then
  echo "One or more prerequisite checks failed." >&2
  return 1 2>/dev/null || exit 1
fi
