#!/usr/bin/env bash
# Client secret of the GitHub app behind "Sign in" in Backstage
#
# 1. You open the Backstage app at https://github.com/settings/developers and
#    click "Generate a new client secret". Keep the old one for now.
# 2. This checks it, seals it, updates the calendar and opens a PR.
# 3. You merge the PR, restart Backstage, sign in once, and delete the old secret on GitHub.
source "$(dirname "$0")/lib.sh"

id=$(kubectl -n backstage get secret backstage-github-auth -o jsonpath='{.data.AUTH_GITHUB_CLIENT_ID}' | base64 -d)
[ -n "$id" ] || die "the cluster has no client ID for Backstage."
echo "App with client ID $id"
ask "Paste its new client secret"
# A made-up sign-in code: GitHub complains about the code only when the secret is right.
answer=$(printf 'data = "client_id=%s&client_secret=%s&code=none"\n' "$id" "$secret" |
  curl -sS -m 20 -H 'Accept: application/json' -K - https://github.com/login/oauth/access_token)
grep -q bad_verification_code <<<"$answer" || die "GitHub refused the client secret."
echo "The client secret works."

start backstage-github-auth
seal backstage backstage-github-auth AUTH_GITHUB_CLIENT_SECRET \
  infrastructure/backstage-k8s-rbac/sealed-github-auth.yaml "AUTH_GITHUB_CLIENT_ID=$id"
dates "$(date -d '+180 days' +%F)" # GitHub sets no expiry on these
adopt backstage backstage-github-auth
finish "wait until ArgoCD shows \`backstage-k8s-rbac\` Synced, run \`kubectl -n backstage rollout restart deployment/backstage\`, sign in once, then delete the old client secret on GitHub."
