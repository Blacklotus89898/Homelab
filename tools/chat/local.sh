#!/usr/bin/env bash
# Run the chat server on this computer, with the files from services/chat/configmap.yaml
# and the same locks as on the cluster (non-root, read-only, no capabilities).
#
#   tools/chat/local.sh up      start it on https://localhost:30020 with two test accounts
#   tools/chat/local.sh test    smoke test, login limits, new certificate, late database, recreated containers
#   tools/chat/local.sh down    remove everything that "up" made
#
# Needs Docker, openssl, and Python with PyYAML.
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash must not rewrite container paths

cd "$(dirname "$0")/../.."
SYNAPSE=ghcr.io/element-hq/synapse:v1.167.0@sha256:f71842bcef5d2b5e233944500f60ac1e11220425dccb125f8e1212ec25e3138a
POSTGRES=docker.io/library/postgres:17.12-alpine@sha256:af0fdbc877fc571fd90e131fc083cd84b6ab35e2123a34192592c016cffb8428
NGINX=docker.io/nginxinc/nginx-unprivileged:1.30.6-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03
PYTHON=docker.io/library/python:3.13-alpine@sha256:8451adc2cf05f2fb0c76ef80e3a9f9b6866b1d20137f6d39e9dc955c41cb7f56
N=chat-local
URL=https://localhost:30020
if command -v cygpath >/dev/null; then win() { cygpath -m "$1"; }; else win() { echo "$1"; }; fi
DIR=$(win "${TMPDIR:-/tmp}")/$N
HERE=$(win "$PWD")
LOCKED=(--network "$N" --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp --restart unless-stopped)

db() {
  docker run -d --name $N-db --network-alias chat-db "${LOCKED[@]}" --user 70:70 --memory 512m \
    --tmpfs /var/run/postgresql:uid=70,gid=70 -v $N-db:/var/lib/postgresql/data --env-file "$DIR/db.env" \
    "$POSTGRES" >/dev/null
}
synapse() {
  docker run -d --name $N-synapse --network-alias synapse "${LOCKED[@]}" --user 991:991 --memory 1g \
    -v "$DIR/config:/config:ro" -v "$DIR/secrets:/secrets:ro" -v $N-data:/data \
    --entrypoint python "$SYNAPSE" -m synapse.app.homeserver -c /config/homeserver.yaml -c /secrets/secrets.yaml >/dev/null
}
web() {
  docker run -d --name $N-web --network-alias web "${LOCKED[@]}" --user 101:101 --memory 64m -p 127.0.0.1:30020:8443 \
    -v "$DIR/config:/config:ro" -v "$DIR/tls:/tls:ro" -e RELOAD_SECONDS=5 \
    --entrypoint sh "$NGINX" /config/nginx.sh >/dev/null
}
certificate() {
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 30 -subj //CN=localhost \
    -keyout "$DIR/tls/tls.key" -out "$DIR/tls/tls.crt" 2>/dev/null
}
served() { openssl s_client -connect localhost:30020 </dev/null 2>/dev/null | openssl x509 -noout -serial; }
wait_healthy() { # seconds
  local end=$((SECONDS + $1))
  until curl -skf -o /dev/null -m 5 $URL/health; do
    if [ $SECONDS -ge $end ]; then
      echo "FAIL  not healthy after $1 s"; docker logs --tail 25 $N-synapse 2>&1; docker logs --tail 5 $N-web 2>&1; return 1
    fi
    sleep 2
  done
}

up() {
  mkdir "$DIR" "$DIR/config" "$DIR/secrets" "$DIR/tls" # fails if it is already up
  python - services/chat/configmap.yaml "$DIR/config" $URL/ <<'PY'
import io, re, sys, yaml
source, target, url = sys.argv[1:]
for name, text in yaml.safe_load(io.open(source, encoding="utf8"))["data"].items():
    text = re.sub(r"(?m)^public_baseurl:.*$", "public_baseurl: " + url, text).replace("blacklotus89898.ca", "test.invalid")
    io.open(target + "/" + name, "w", encoding="utf8", newline="\n").write(text)
PY
  local pw; pw=$(openssl rand -hex 24)
  printf 'POSTGRES_USER=synapse\nPOSTGRES_PASSWORD=%s\nPOSTGRES_INITDB_ARGS=--encoding=UTF8 --locale=C\n' "$pw" >"$DIR/db.env"
  cat >"$DIR/secrets/secrets.yaml" <<EOF
database: {name: psycopg2, args: {host: chat-db, user: synapse, password: $pw, dbname: synapse, cp_min: 2, cp_max: 10}}
macaroon_secret_key: $(openssl rand -hex 32)
form_secret: $(openssl rand -hex 32)
registration_shared_secret: $(openssl rand -hex 32)
EOF
  docker run --rm --entrypoint python "$SYNAPSE" -m synapse._scripts.generate_signing_key >"$DIR/secrets/signing.key"
  certificate
  printf 'CHAT_PW1=%s\nCHAT_PW2=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" >"$DIR/users.env"
  docker network create $N >/dev/null
  docker run --rm -v $N-db:/db -v $N-data:/data --user 0 --entrypoint sh "$POSTGRES" -c 'chown 70:70 /db; chown 991:991 /data'
  db; synapse; web
  wait_healthy 180
  . "$DIR/users.env"
  local i=1 pass
  for pass in "$CHAT_PW1" "$CHAT_PW2"; do
    docker exec $N-synapse register_new_matrix_user -c /secrets/secrets.yaml -u "test$i" -p "$pass" --no-admin http://localhost:8008 >/dev/null
    i=$((i + 1))
  done
  echo "up: $URL, accounts test1 and test2"
}

smoke() { (set -a; . "$DIR/users.env"; python tools/chat/smoke.py $URL test1 test2 --insecure); }

client() { # run Python against the server from a fresh container, so with its own address
  docker run --rm -i --network $N --env-file "$DIR/users.env" -v "$HERE/tools/chat:/t:ro" -e PYTHONPATH=/t \
    -e PYTHONDONTWRITEBYTECODE=1 "$PYTHON" python -
}

check() {
  smoke | tee "$DIR/smoke.txt"
  CHAT_EXEC="docker exec -i $N-synapse" PYTHONDONTWRITEBYTECODE=1 python tools/chat/test_people.py

  client <<'PY'
import os
from smoke import Server, check
s = Server("https://web:8443", True)
got = [s.login("test1", "wrong")[0] for _ in range(10)]
check("ten wrong passwords: that person must wait", got[0] == 403 and got[-1] == 429, got)
for i in range(30):
    s.login("test1", "wrong")
check("40 tries by one person: another at the same address can log in", s.login("test2", os.environ["CHAT_PW2"])[0] == 200)
PY
  client <<'PY'
from smoke import Server, check
import json, urllib.request, urllib.error
s = Server("https://web:8443", True)
def forged(i):
    body = json.dumps({"type": "m.login.password", "password": "x", "identifier": {"type": "m.id.user", "user": "nobody%d" % i}}).encode()
    r = urllib.request.Request(s.base + "/_matrix/client/v3/login", body, {"X-Forwarded-For": "10.9.8.%d" % i, "Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(r, context=s.ctx).status
    except urllib.error.HTTPError as e:
        return e.code
got = [forged(i) for i in range(100)]
check("a forged address does not escape the limit", 429 in got, got)
PY

  local before started; before=$(served); started=$(docker inspect -f '{{.State.StartedAt}}' $N-web)
  certificate; sleep 12
  if [ "$(served)" != "$before" ] && [ "$(docker inspect -f '{{.State.StartedAt}}' $N-web)" = "$started" ]; then
    echo "ok    a renewed certificate is used without a restart"
  else
    echo "FAIL  a renewed certificate is used without a restart"; return 1
  fi

  echo "-- database 30 s late, all containers new"
  docker rm -f $N-web $N-synapse $N-db >/dev/null
  synapse; web; sleep 30; db
  wait_healthy 300
  echo "ok    it recovers when the database is late"
  (set -a; . "$DIR/users.env"; ROOM=$(sed -n 's/^room //p' "$DIR/smoke.txt" | tr -d '\r'); TEXT=$(sed -n 's/^text //p' "$DIR/smoke.txt" | tr -d '\r')
   PYTHONPATH=tools/chat PYTHONDONTWRITEBYTECODE=1 python - "$ROOM" "$TEXT" <<'PY'
import os, sys
from smoke import CLIENT, Server, check, quote, texts
room, text = sys.argv[1:]
s = Server("https://localhost:30020", True)
token = s.login("test2", os.environ["CHAT_PW2"])[1]["access_token"]
check("the earlier text is still there", text in texts(s, token, room), texts(s, token, room))
events = s.call("GET", "%s/rooms/%s/messages?dir=b&limit=50" % (CLIENT, quote(room)), token=token)[1]["chunk"]
url = [e["content"]["url"] for e in events if "url" in e["content"]][0]
status, data = s.call("GET", "/_matrix/client/v1/media/download/" + url[len("mxc://"):], token=token)
check("the earlier file is still there", status == 200 and len(data) == 1 << 20, status)
PY
  )
  echo "all checks passed"
}

down() {
  docker rm -f $N-web $N-synapse $N-db >/dev/null 2>&1 || true
  docker volume rm $N-db $N-data >/dev/null 2>&1 || true
  docker network rm $N >/dev/null 2>&1 || true
  rm -rf "$DIR"
}

case "${1:-}" in
  up) up ;;
  test) check ;;
  down) down ;;
  *) echo "usage: $0 up|test|down" >&2; exit 2 ;;
esac
