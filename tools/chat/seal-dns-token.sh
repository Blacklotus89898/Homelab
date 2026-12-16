#!/usr/bin/env bash
# Ask for the Cloudflare token (it is not shown), check it, and write it only in sealed form.
# The token needs, for the one domain: Zone / DNS / Edit and Zone / Zone / Read.
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/../.."
out=platform/gateways/sealed-dns-token.yaml

read -rsp "Paste the Cloudflare token, then press Enter: " token; echo
token=$(printf %s "$token" | tr -d '[:space:]')
[ -n "$token" ] || { echo "No token given." >&2; exit 1; }

# The token goes in over stdin, so it is never visible in the process list.
zones=$(printf 'header = "Authorization: Bearer %s"\n' "$token" | curl -sS -m 20 -K - https://api.cloudflare.com/client/v4/zones |
  python -c 'import json,sys; print(" ".join(z["name"] for z in (json.load(sys.stdin).get("result") or [])))' | tr -d '\r')
[ -n "$zones" ] || { echo "Cloudflare refused the token, or it has no Zone / Zone / Read. Nothing was written." >&2; exit 1; }
echo "The token works for: $zones"

printf %s "$token" | python -c '
import json, sys
print(json.dumps({"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "cloudflare-dns", "namespace": "cert-manager"},
                  "stringData": {"api-token": sys.stdin.read()}}))' |
  kubeseal --controller-name sealed-secrets-controller --controller-namespace sealed-secrets --format yaml >"$out.tmp"
{ echo "# Made by tools/chat/seal-dns-token.sh: lets cert-manager edit the DNS of the chat domain."; cat "$out.tmp"; } >"$out"
rm "$out.tmp"
echo "Done: $out (sealed, safe for git)"
