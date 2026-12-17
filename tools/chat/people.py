#!/usr/bin/env python3
"""Add and manage people on the chat server. It runs inside the server's pod, because the
admin paths are closed from outside. Run it in your own terminal: it prints passwords.

    python tools/chat/people.py owner NAME                 your own account (once)
    python tools/chat/people.py add NAME
    python tools/chat/people.py reset NAME --owner YOU     new password, logs out every device
    python tools/chat/people.py remove NAME --owner YOU    for good: the name cannot be used again
    python tools/chat/people.py list --owner YOU
"""
import argparse
import getpass
import json
import os
import re
import secrets
import shlex
import subprocess
import sys

# Runs in the pod. It comes over stdin, so that no password is visible in a process list.
REMOTE = r'''
import hashlib, hmac, sys, urllib.error, urllib.parse, urllib.request, yaml

def call(method, path, body=None, token=None):
    head = {"Content-Type": "application/json"}
    if token:
        head["Authorization"] = "Bearer " + token
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request("http://localhost:8008" + path, data, head, method=method)
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        sys.exit("The server refused: " + e.read().decode()[:300])

def create(name, password, admin):
    path = "/_synapse/admin/v1/register"
    nonce = call("GET", path)["nonce"]
    secret = yaml.safe_load(open("/secrets/secrets.yaml"))["registration_shared_secret"]
    text = "\0".join([nonce, name, password, "admin" if admin else "notadmin"])
    mac = hmac.new(secret.encode(), text.encode(), hashlib.sha1).hexdigest()
    made = call("POST", path, {"nonce": nonce, "username": name, "password": password, "admin": admin, "mac": mac})
    call("POST", "/_matrix/client/v3/logout", {}, made["access_token"])
    print("created", made["user_id"])

def managed():
    me = call("POST", "/_matrix/client/v3/login", {"type": "m.login.password", "password": job["owner_pw"],
              "identifier": {"type": "m.id.user", "user": job["owner"]}})
    token, server = me["access_token"], me["user_id"].split(":", 1)[1]
    user = urllib.parse.quote("@%s:%s" % (job["name"], server))
    try:
        if job["do"] == "list":
            for u in call("GET", "/_synapse/admin/v2/users?limit=500", token=token)["users"]:
                print(u["name"][1:].split(":")[0])
            return
        call("GET", "/_synapse/admin/v2/users/" + user, token=token)  # an unknown name stops here
        if job["do"] == "reset":
            call("POST", "/_synapse/admin/v1/reset_password/" + user, {"new_password": job["password"], "logout_devices": True}, token)
        else:
            call("POST", "/_synapse/admin/v1/deactivate/" + user, {"erase": False}, token)
        print("done:", job["do"], job["name"])
    finally:
        call("POST", "/_matrix/client/v3/logout", {}, token)

if job["do"] in ("owner", "add"):
    create(job["name"], job["password"], job["do"] == "owner")
else:
    managed()
'''


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["owner", "add", "reset", "remove", "list"])
    p.add_argument("name", nargs="?")
    p.add_argument("--owner", help="your own user name")
    a = p.parse_args()
    if a.do != "list" and not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,30}", a.name or ""):
        p.error("NAME: small letters, digits, and . _ - only")
    if a.do in ("reset", "remove", "list") and not a.owner:
        p.error("--owner is needed")

    job = {"do": a.do, "name": a.name, "owner": a.owner, "password": "-".join(secrets.token_hex(2) for _ in range(5))}
    if a.do in ("owner", "reset", "remove", "list"):
        typed = os.environ.get("CHAT_OWNER_PW") or getpass.getpass("Owner password: ")
        if a.do == "owner":
            if len(typed) < 12:
                p.error("use at least 12 characters")
            if "CHAT_OWNER_PW" not in os.environ and getpass.getpass("Again: ") != typed:
                p.error("the two passwords differ")
            job["password"] = typed
        job["owner_pw"] = typed

    where = shlex.split(os.environ.get("CHAT_EXEC", "kubectl -n chat exec -i deploy/synapse --"))
    program = "import json\njob = json.loads(%r)\n%s" % (json.dumps(job), REMOTE)
    failed = subprocess.run(where + ["python", "-"], input=program.encode()).returncode
    if a.do in ("add", "reset"):
        print("password: " + job["password"])
    if failed:
        sys.exit("That failed, and the password is probably not valid. If the connection broke, the "
                 "change may have been made: try the password, or run reset.")


if __name__ == "__main__":
    main()
