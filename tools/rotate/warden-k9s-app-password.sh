#!/usr/bin/env bash
# App password of the Warden plugin in k9s, for THIS computer. Nothing to paste.
#
# 1. This makes a new app password in authentik (90 days), one per computer. The
#    old one of this computer stops working.
# 2. It saves it in ~/.config/warden/credentials and tries it on Warden.
# 3. It updates the calendar and opens a PR (only the dates).
source "$(dirname "$0")/lib.sh"

user=${WARDEN_USER:-akadmin} # the authentik user that Warden knows
file=${WARDEN_CREDENTIALS:-${XDG_CONFIG_HOME:-$HOME/.config}/warden/credentials}
host=$(hostname | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9-')
[[ $user =~ ^[A-Za-z0-9._@-]+$ ]] || die "\"$user\" is not a user name."

if [ "${DRY_RUN:-}" != 1 ]; then
  secret=$(kubectl -n default exec -i deployment/authentik-worker -- ak shell -c "
from datetime import timedelta
from django.utils.timezone import now
from authentik.core.models import Token, User
token, _ = Token.objects.update_or_create(identifier='warden-k9s-$host', defaults={
    'user': User.objects.get(username='$user'), 'intent': 'app_password', 'expiring': True,
    'expires': now() + timedelta(days=90), 'description': 'Warden in k9s on $host'})
token.key = Token._meta.get_field('key').get_default()
token.save()
print('KEY=' + token.key)" 2>/dev/null | tr -d '\r' | sed -n 's/^KEY=//p')
  [ -n "$secret" ] || die "authentik gave no app password."
  mkdir -p "$(dirname "$file")"
  (umask 077; printf '%s:%s\n' "$user" "$secret" >"$file")
  ca=$(mktemp)
  kubectl -n cert-manager get secret lab-root-ca -o jsonpath='{.data.ca\.crt}' | base64 -d >"$ca"
  # --ssl-no-revoke: Windows curl asks if the certificate was revoked; the lab CA can't tell.
  answer=$(printf 'user = "%s:%s"\n' "$user" "$secret" |
    curl -sS -m 30 -K - --ssl-no-revoke --cacert "$ca" https://warden.lab.home/console/api/whoami) || true
  rm -f "$ca"
  grep -q '"user"' <<<"$answer" || die "the app password is saved in $file, but Warden refused it."
  echo "Saved in $file. Warden accepts it: $answer"
fi

start warden-k9s-app-password
dates "$(date -d '+90 days' +%F)"
finish "nothing, the new app password is already in use on this computer."
