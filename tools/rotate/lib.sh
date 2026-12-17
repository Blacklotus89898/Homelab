# Shared steps for the scripts in this folder. Not a script to run.
# The secret goes from step to step over stdin, so the process list never shows it.
# DRY_RUN=1 stops before the push and shows the change instead.
set -euo pipefail
repo=Blacklotus89898/Homelab
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)

die() { echo "Stopped: $*" >&2; exit 1; }

# ask <question>: reads $secret without showing it.
ask() {
  read -rsp "$1 (not shown): " secret; echo
  secret=$(printf %s "$secret" | tr -d '[:space:]')
  [ -n "$secret" ] || die "nothing was entered."
}

# github <path>: calls the GitHub API with $secret; prints headers and body.
github() {
  printf 'header = "Authorization: Bearer %s"\n' "$secret" |
    curl -sS -i -m 20 -K - "https://api.github.com$1" | tr -d '\r'
}

# start <credential>: a clean copy of main, so your own checkout is not touched.
start() {
  credential=$1 branch=chore/rotate-$1-$(date +%Y%m%d-%H%M%S)
  work=$(mktemp -d)/homelab
  git -C "$root" fetch -q origin main
  git -C "$root" worktree add -q -b "$branch" "$work" origin/main
  trap 'cd "$root"; git worktree remove --force "$work"; git branch -qD "$branch"' EXIT
  cd "$work"
}

# seal <namespace> <secret name> <key> <file> [<key>=<value>...]: writes $secret to <file>,
# sealed. The extra pairs show up in the process list, so only for values that aren't secret.
seal() {
  local to=(--controller-name sealed-secrets-controller --controller-namespace sealed-secrets)
  printf %s "$secret" |
    jq -Rs --arg ns "$1" --arg name "$2" --arg key "$3" \
      '{apiVersion: "v1", kind: "Secret", metadata: {name: $name, namespace: $ns}, stringData: ({($key): .}
        + ($ARGS.positional | map(capture("^(?<key>[^=]+)=(?<value>.*)$")) | from_entries))}' --args "${@:5}" |
    kubeseal "${to[@]}" --format yaml >"$4"
  kubeseal "${to[@]}" --validate <"$4" || die "the cluster cannot open the sealed secret."
}

# adopt <namespace> <secret name>: lets the sealed version replace a Secret that was made by hand.
# Without this mark the controller refuses to touch it. The value doesn't change here.
adopt() {
  if [ "${DRY_RUN:-}" = 1 ]; then return; fi
  kubectl -n "$1" annotate secret "$2" sealedsecrets.bitnami.com/managed=true --overwrite
}

# dates <review date>: updates the credentials calendar (Warden).
dates() {
  local f=services/warden/credentials.yaml entry="/\"name\": \"$credential\"/,/}/"
  sed -i -E "$entry{s/(\"created\": \")[^\"]*/\1$(date +%F)/;s/(\"review\": \")[^\"]*/\1$1/}" "$f"
  sed -n "$entry p" "$f" | grep -q "\"review\": \"$1\"" || die "$credential has no review date in $f."
}

# finish <what to do after the merge>: commits, pushes and opens the PR.
finish() {
  git add -A
  git commit -qm "chore: rotate $credential"
  if [ "${DRY_RUN:-}" = 1 ]; then git show --stat --format=%s; git show --format= -- services/warden; return; fi
  git push -q origin "$branch"
  gh pr create -R "$repo" --head "$branch" --title "chore: rotate $credential" \
    --body "Made by \`tools/rotate/$credential.sh\`. After the merge: $1"
  echo "Merge that PR. After that: $1"
}
