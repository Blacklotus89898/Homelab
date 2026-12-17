#!/usr/bin/env bash
# GitHub token of Backstage (reads the catalog, opens golden-path PRs)
#
# 1. You make a new classic PAT, scope "repo", with an expiry: https://github.com/settings/tokens/new
# 2. This checks it, seals it, updates the calendar and opens a PR.
# 3. You merge the PR, restart Backstage, and delete the old PAT on GitHub.
source "$(dirname "$0")/lib.sh"

ask "Paste the new classic PAT"
answer=$(github "/repos/$repo")
grep -qiE '^x-oauth-scopes:.*\brepo\b' <<<"$answer" || die "GitHub refused the token, or it has no 'repo' scope."
grep -qE '"push": *true' <<<"$answer" || die "the token cannot push to $repo."
expires=$(sed -nE 's/^github-authentication-token-expiration: ([0-9-]{10}).*/\1/Ip' <<<"$answer")
echo "The token works. It expires: ${expires:-never}"

start backstage-github-token
seal backstage backstage-github-token GITHUB_TOKEN infrastructure/backstage-k8s-rbac/sealed-github-token.yaml
dates "${expires:-$(date -d '+90 days' +%F)}"
adopt backstage backstage-github-token
finish "wait until ArgoCD shows \`backstage-k8s-rbac\` Synced, run \`kubectl -n backstage rollout restart deployment/backstage\`, check the catalog, then delete the old PAT on GitHub."
