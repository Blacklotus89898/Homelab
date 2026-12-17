#!/usr/bin/env bash
# Proxmox API token of login-watch (reads the log, nothing else)
#
# 1. First time: do the four commands in services/login-watch/docs/index.md, "Turn on Proxmox".
#    Later: in the Proxmox shell, remove the token and add it again:
#      pveum user token remove loginwatch@pve k3s
#      pveum user token add loginwatch@pve k3s --privsep 0 --expire $(date -d '+180 days' +%s)
# 2. This checks the value, seals it, updates the calendar and opens a PR.
# 3. You merge the PR.
source "$(dirname "$0")/lib.sh"

host=192.168.0.115 pin=$(sed -nE 's/^ +value: "(([0-9A-F]{2}:){31}[0-9A-F]{2})"$/\1/p' "$root/services/login-watch/proxmox.yaml")
shown=$(openssl s_client -connect $host:8006 </dev/null 2>/dev/null | openssl x509 -noout -fingerprint -sha256 | cut -d= -f2)
[ -n "$pin" ] && [ "$pin" = "$shown" ] || die "Proxmox shows another certificate than the one in services/login-watch/proxmox.yaml."

ask "Paste the token value"
[[ $secret =~ ^[0-9a-f-]{36}$ ]] || die "that is not a token value (36 characters, like 1234abcd-...)."
secret="loginwatch@pve!k3s=$secret"
api() { printf 'header = "Authorization: PVEAPIToken=%s"\n' "$secret" | curl -sSk -m 20 -K - "https://$host:8006/api2/json$1"; }
api "/nodes/my/journal?lastentries=1" | jq -e '.data | length > 0' >/dev/null || die "Proxmox refused the token, or it may not read the log."
end=$(api /access/users/loginwatch@pve/token/k3s | jq -r '.data.expire // 0' 2>/dev/null || true)
[ "${end:-0}" -gt 0 ] 2>/dev/null && expires=$(date -d "@$end" +%F) || expires=$(date -d '+180 days' +%F)
echo "The token works. Review date: $expires"

start proxmox-login-watch-token
seal login-watch login-watch-proxmox token services/login-watch/sealed-proxmox.yaml
for f in proxmox.yaml sealed-proxmox.yaml; do
  grep -q "^  - $f" services/login-watch/kustomization.yaml ||
    sed -i "s/^  - daemonset.yaml/&\n  - $f/" services/login-watch/kustomization.yaml
done
sed -i '/proxmox-login-watch-token.sh adds/d' services/login-watch/kustomization.yaml
dates "$expires"
finish "\`kubectl -n login-watch rollout restart deployment/login-watch-proxmox\` (only needed if it was already running), then check that the pod becomes ready."
