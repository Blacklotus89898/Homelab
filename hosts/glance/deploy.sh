#!/usr/bin/env bash
# Push hosts/glance to the Glance LXC (CT 116, glance.home). Password SSH, so run
# it from your own terminal: two password prompts. Rollback is printed at the end.
# The old home of the start page: it now runs in k3s (services/glance, https://glance.lab.home),
# and this script ships the same config/glance.yml and assets/ from there until the LXC is switched off.
set -euo pipefail
cd "$(dirname "$0")"
SRC=../../services/glance # config/glance.yml and assets/ live with the k3s app
H=blacklotus@glance.home
GROVE=${GROVE_GLANCE_TOKEN_FILE:-$HOME/.grove-glance-token}
NTFY=${NTFY_GLANCE_TOKEN_FILE:-$HOME/.ntfy-glance-token}
for f in "$GROVE" "$NTFY"; do [ -s "$f" ] || { echo "missing $f"; exit 1; }; done

# 1. Tokens into ~/glance/.env on the LXC (mode 600) BEFORE the config that uses them.
#    All remote paths are home-relative so the script works for any LXC user.
printf 'GROVE_GLANCE_TOKEN=%s\nNTFY_GLANCE_TOKEN=%s\n' "$(cat "$GROVE")" "$(cat "$NTFY")" | ssh "$H" \
  'umask 077; cd ~/glance; touch .env; sed -i "/^GROVE_GLANCE_TOKEN=/d;/^NTFY_GLANCE_TOKEN=/d" .env; cat >> .env; echo ".env ok ($(wc -l < .env) lines)"'

# 2. Config + compose, keep a backup, validate, restart. assets/ (grove.css)
#    is replaced in place: an old glance.yml simply ignores it, so a config
#    rollback never needs an assets rollback too.
tar --owner=0 --group=0 -cf - docker-compose.yml -C "$SRC/config" glance.yml -C .. assets | ssh "$H" '
  set -e; cd ~/glance; rm -rf .staging; mkdir .staging; tar --no-same-owner -xf - -C .staging
  cp config/glance.yml config/glance.yml.bak; cp docker-compose.yml docker-compose.yml.bak
  mv .staging/glance.yml config/glance.yml; mv .staging/docker-compose.yml docker-compose.yml
  rm -rf assets; mv .staging/assets assets
  docker compose run --rm glance config:validate 2>&1 | tail -5   # always exits 0: read it
  docker compose up -d; sleep 5; docker logs --tail 15 glance'
echo "Rollback: ssh $H 'cd ~/glance && mv config/glance.yml.bak config/glance.yml && mv docker-compose.yml.bak docker-compose.yml && docker compose up -d'"
