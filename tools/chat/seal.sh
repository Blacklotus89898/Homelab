#!/usr/bin/env bash
# Make the chat server's passwords and keys, and write them only in sealed form.
# Run it ONCE, before the first start. A new DB password does not match an existing database.
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/../.."
out=services/chat/sealed-secret.yaml
[ ! -e "$out" ] || { echo "$out exists; not replacing it" >&2; exit 1; }
python - <<'PY' | kubeseal --controller-name sealed-secrets-controller --controller-namespace sealed-secrets --format yaml >"$out.tmp"
import base64, json, secrets
pw = secrets.token_hex(24)
conf = {
    "database": {"name": "psycopg2", "args": {"host": "chat-db", "user": "synapse", "password": pw,
                                              "dbname": "synapse", "cp_min": 2, "cp_max": 10}},
    "macaroon_secret_key": secrets.token_hex(32),
    "form_secret": secrets.token_hex(32),
    "registration_shared_secret": secrets.token_hex(32),
}
seed = base64.b64encode(secrets.token_bytes(32)).decode().rstrip("=")
print(json.dumps({"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "chat", "namespace": "chat"}, "stringData": {
    "DB_PASSWORD": pw, "secrets.yaml": json.dumps(conf), "signing.key": "ed25519 a_%s %s\n" % (secrets.token_hex(2), seed)}}))
PY
{ echo "# Made by tools/chat/seal.sh: database password, Synapse secrets and signing key."; cat "$out.tmp"; } >"$out"
rm "$out.tmp"
echo "wrote $out"
