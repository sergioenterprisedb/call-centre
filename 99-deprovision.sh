#!/usr/bin/env bash
# Destroy what 00-provision.sh created: containers, the node data volumes and the network.
#
#   ./99-deprovision.sh        # asks for confirmation
#   ./99-deprovision.sh -y     # no prompt
#   ./99-deprovision.sh -y --purge   # also delete the built images
set -uo pipefail
cd "$(dirname "$0")"

YES=0; PURGE=0
for a in "$@"; do case $a in -y|--yes) YES=1 ;; --purge) PURGE=1 ;; -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
  *) echo "unknown option: $a" >&2; exit 1 ;; esac; done

say() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
echo "This removes the 5 PGD node containers, the app, and all cluster data (volumes)$([[ $PURGE == 1 ]] && echo ', and the images')."
if [[ $YES != 1 ]]; then read -r -p "Continue? [y/N] " r; [[ $r =~ ^[Yy]$ ]] || exit 1; fi

down=(docker compose down -v --remove-orphans)
[[ $PURGE == 1 ]] && down+=(--rmi local)
say "Stopping and removing the environment"
"${down[@]}"
rm -rf .state .env
say "Done."
