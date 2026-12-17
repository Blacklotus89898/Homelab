#!/usr/bin/env bash
# Token of the Kubernetes tab in Backstage (read-only). Nothing to paste.
#
# 1. This asks the cluster for a new token (180 days), checks it, seals it,
#    updates the calendar and opens a PR.
# 2. The first time, the PR also removes the old token, which never expires.
# 3. You merge the PR and restart Backstage.
source "$(dirname "$0")/lib.sh"

days=180
[ "${DRY_RUN:-}" = 1 ] && days=1 # a test leaves no long-lived token behind
secret=$(kubectl -n backstage create token backstage-k8s-reader --duration="$((days * 24))h")
expires=$(cut -d. -f2 <<<"$secret" | tr '_-' '/+' | jq -Rr '. + "=" * (-length % 4 + 4) | @base64d | fromjson | .exp | todate[:10]')
[[ $expires > $(date -d "+$((days - 2)) days" +%F) ]] || die "the cluster gave a token that ends on $expires."
echo "New token, expires $expires"

start backstage-k8s-token
seal backstage backstage-k8s-token K8S_SA_TOKEN infrastructure/backstage-k8s-rbac/sealed-k8s-token.yaml
rbac=infrastructure/backstage-k8s-rbac/rbac.yaml
awk 'BEGIN { RS = ORS = "---\n" } !/name: backstage-k8s-reader-token/' "$rbac" >"$rbac.new"
sed -i '$ { /^---$/d }' "$rbac.new"
mv "$rbac.new" "$rbac"
dates "$expires"
adopt backstage backstage-k8s-token
finish "wait until ArgoCD shows \`backstage-k8s-rbac\` Synced, run \`kubectl -n backstage rollout restart deployment/backstage\`, and open the Kubernetes tab of a component."
