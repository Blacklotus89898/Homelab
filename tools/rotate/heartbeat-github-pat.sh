#!/usr/bin/env bash
# GitHub PAT of the dead-man switch (pushes to the heartbeat branch)
#
# 1. You make a new classic PAT, scope "repo": https://github.com/settings/tokens/new
#    (fine-grained tokens were refused, ROADMAP 2026-10-15).
# 2. This checks it, seals it, updates the calendar and opens a PR.
# 3. You merge the PR, check one heartbeat, and delete the old PAT on GitHub.
source "$(dirname "$0")/lib.sh"

ask "Paste the new classic PAT"
answer=$(github "/repos/$repo")
grep -qiE '^x-oauth-scopes:.*\brepo\b' <<<"$answer" || die "GitHub refused the token, or it has no 'repo' scope."
grep -qE '"push": *true' <<<"$answer" || die "the token cannot push to $repo."
expires=$(sed -nE 's/^github-authentication-token-expiration: ([0-9-]{10}).*/\1/Ip' <<<"$answer")
echo "The token works. It expires: ${expires:-never}"

start heartbeat-github-pat
seal heartbeat heartbeat-github-pat github_token infrastructure/heartbeat/sealed-github-pat.yaml
dates "${expires:-$(date -d '+90 days' +%F)}"
finish "wait for one good heartbeat (\`kubectl -n heartbeat get jobs\`, runs at :07 and :37), then delete the old PAT on GitHub."
