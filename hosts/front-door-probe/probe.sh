#!/usr/bin/env bash
# Front-door probe, run every minute by front-door-probe.timer on Pi-hole CT 107.
# Lives outside the cluster on purpose: when the worker or the gateway is down,
# the in-cluster alerting (vmalertmanager, Uptime Kuma, ntfy) is down with it.
# Pushes to a public ntfy.sh topic, so the alert arrives even then.
#
# Config: /etc/front-door-probe.env (written by install.sh, never in git):
#   NTFY_URL=https://ntfy.sh/<random topic>
# Optional: TARGETS (space-separated name=url), FAIL_AFTER (default 3),
# REMIND_EVERY (seconds, default 3600), STATE_DIR, DRY_RUN=1 (print, don't push).
set -uo pipefail

[ -r /etc/front-door-probe.env ] && . /etc/front-door-probe.env
TARGETS=${TARGETS:-"front-door=https://argocd.lab.home/ k8s-api=https://192.168.0.112:6443/livez"}
FAIL_AFTER=${FAIL_AFTER:-3}
REMIND_EVERY=${REMIND_EVERY:-3600}
STATE_DIR=${STATE_DIR:-/var/lib/front-door-probe}
mkdir -p "$STATE_DIR"
now=$(date +%s)

push() { # title, message, priority
  if [ "${DRY_RUN:-0}" = 1 ] || [ -z "${NTFY_URL:-}" ]; then
    echo "PUSH [$3] $1: $2"
    return
  fi
  curl -sS -m 15 -o /dev/null -H "Title: $1" -H "Priority: $3" -H "Tags: homelab" \
    -d "$2" "$NTFY_URL" || echo "push failed: $1" >&2
}

for t in $TARGETS; do
  name=${t%%=*}
  url=${t#*=}
  # Up = any HTTP answer below 500 (the gateway redirects to login, the API
  # answers 401 without a token). Down = no connection, timeout or 5xx.
  code=$(curl -sk -m 10 -o /dev/null -w '%{http_code}' "$url" 2>/dev/null)
  code=${code:-000}
  f="$STATE_DIR/$name"
  { read -r fails since alerted <"$f"; } 2>/dev/null || { fails=0; since=0; alerted=0; }

  if [ "$code" != 000 ] && [ "$code" -lt 500 ]; then
    if [ "$alerted" -gt 0 ]; then
      push "$name is back" "$url answers $code after $(((now - since) / 60)) min down." default
    fi
    echo "0 0 0" >"$f"
    continue
  fi

  [ "$fails" -eq 0 ] && since=$now
  fails=$((fails + 1))
  echo "$name down: $url -> $code ($fails in a row)"
  if [ "$fails" -ge "$FAIL_AFTER" ] && { [ "$alerted" -eq 0 ] || [ $((now - alerted)) -ge "$REMIND_EVERY" ]; }; then
    push "$name DOWN" "$url: no answer (code $code) for $fails checks (~$fails min). Checked from Pi-hole, outside the cluster." high
    alerted=$now
  fi
  echo "$fails $since $alerted" >"$f"
done
