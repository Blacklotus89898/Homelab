#!/usr/bin/env python3
"""Check a chat server from the outside, as a phone sees it. Standard library only.

  CHAT_PW1=... CHAT_PW2=... python tools/chat/smoke.py BASE_URL USER1 USER2 [--insecure]

Use two test accounts: it creates a room and leaves a text and a file in it.
It stops at the first failure with exit code 1.
"""
import argparse
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CLIENT = "/_matrix/client/v3"
quote = lambda s: urllib.parse.quote(s, safe="")


class Server:
    def __init__(self, base, insecure=False):
        self.base = base.rstrip("/")
        self.ctx = ssl.create_default_context()
        if insecure:
            self.ctx.check_hostname = False
            self.ctx.verify_mode = ssl.CERT_NONE

    def call(self, method, path, body=None, token=None, raw=None):
        """Return (status, parsed JSON or bytes)."""
        data, headers = raw, {"Content-Type": "application/octet-stream"}
        if raw is None:
            headers = {"Content-Type": "application/json"}
            data = None if body is None else json.dumps(body).encode()
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=60) as r:
                status, out = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, out = e.code, e.read()
        try:
            return status, json.loads(out)
        except ValueError:
            return status, out

    def login(self, user, password):
        return self.call("POST", CLIENT + "/login", {
            "type": "m.login.password", "password": password,
            "identifier": {"type": "m.id.user", "user": user},
            "initial_device_display_name": "smoke test"})


def check(name, ok, got=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else "  got: " + str(got)[:300]), flush=True)
    if not ok:
        sys.exit(1)


def texts(server, token, room):
    status, out = server.call("GET", "%s/rooms/%s/messages?dir=b&limit=50" % (CLIENT, quote(room)), token=token)
    return [e["content"].get("body") for e in out.get("chunk", [])] if status == 200 else []


def main():
    p = argparse.ArgumentParser()
    p.add_argument("base")
    p.add_argument("user1")
    p.add_argument("user2")
    p.add_argument("--insecure", action="store_true", help="accept a self-signed certificate")
    a = p.parse_args()
    s = Server(a.base, a.insecure)

    try:
        status, out = s.call("GET", "/health")
    except OSError as e:
        status, out = 0, e
    check("the server is healthy", status == 200, (status, out))

    status, out = s.call("GET", "/_matrix/client/versions")
    check("it supports the sync that Element X needs",
          status == 200 and out.get("unstable_features", {}).get("org.matrix.simplified_msc3575") is True, (status, out))

    status, out = s.call("GET", "/.well-known/matrix/client")
    check("it announces its own address", status == 200 and isinstance(out, dict)
          and out.get("m.homeserver", {}).get("base_url", "").rstrip("/") == s.base, (status, out))

    s1, u1 = s.login(a.user1, os.environ["CHAT_PW1"])
    s2, u2 = s.login(a.user2, os.environ["CHAT_PW2"])
    check("both users can log in", (s1, s2) == (200, 200), (s1, s2))
    t1, t2 = u1["access_token"], u2["access_token"]

    status, out = s.call("POST", CLIENT + "/createRoom", {
        "preset": "trusted_private_chat", "is_direct": True, "invite": [u2["user_id"]]}, t1)
    check("a direct room is created", status == 200, (status, out))
    room = out["room_id"]
    status, out = s.call("GET", "%s/rooms/%s/state/m.room.encryption" % (CLIENT, quote(room)), token=t1)
    check("a new room is encrypted", status == 200 and out.get("algorithm") == "m.megolm.v1.aes-sha2", (status, out))
    status, out = s.call("POST", "%s/join/%s" % (CLIENT, quote(room)), {}, t2)
    check("the other user joins", status == 200, (status, out))

    text = "smoke %d" % time.time()
    status, out = s.call("PUT", "%s/rooms/%s/send/m.room.message/%s" % (CLIENT, quote(room), quote(text)),
                         {"msgtype": "m.text", "body": text}, t1)
    check("a text is sent", status == 200, (status, out))
    status, out = s.call("GET", CLIENT + "/sync?timeout=10000", token=t2)
    events = out.get("rooms", {}).get("join", {}).get(room, {}).get("timeline", {}).get("events", [])
    check("the other user receives it", any(e["content"].get("body") == text for e in events), (status, events))

    photo = os.urandom(1 << 20)
    status, out = s.call("POST", "/_matrix/media/v3/upload?filename=photo", token=t1, raw=photo)
    check("a 1 MB file is uploaded", status == 200, (status, out))
    path = out["content_uri"][len("mxc://"):]
    s.call("PUT", "%s/rooms/%s/send/m.room.message/file-%s" % (CLIENT, quote(room), quote(text)),
           {"msgtype": "m.file", "body": "photo", "url": out["content_uri"]}, t1)
    status, out = s.call("GET", "/_matrix/client/v1/media/download/" + path, token=t2)
    check("the other user downloads the same bytes", status == 200 and out == photo, status)
    status, out = s.call("GET", "/_matrix/client/v1/media/download/" + path)
    check("without a login the file is refused", status == 401, status)
    try:
        status, out = s.call("POST", "/_matrix/media/v3/upload", token=t1, raw=bytes(60 << 20))
    except OSError as e:  # the server may close the connection before all 60 MB are sent
        status, out = "connection closed", e
    check("a 60 MB file is refused", status in (413, "connection closed"), (status, out))
    check("the app works after that", s.call("GET", CLIENT + "/account/whoami", token=t1)[0] == 200)

    status, out = s.call("POST", CLIENT + "/register", {"username": "stranger", "password": "x" * 20})
    check("a stranger cannot sign up", status == 403, (status, out))
    for path in ("/_synapse/admin/v1/server_version", "/_matrix/federation/v1/version", "/_matrix/key/v2/server"):
        check("closed: " + path, s.call("GET", path, token=t1)[0] == 404, s.call("GET", path, token=t1))
    # nginx compares the decoded path but passes on the raw one; its own 404 is not JSON.
    sneaky = "/_synapse/admin/v2/users/x" + "%2f.." * 5 + "%2f_matrix%2fclient%2fx"
    got = s.call("GET", sneaky, token=t1)
    check("closed: the admin path behind an encoded path", got[0] == 404 and not isinstance(got[1], dict), got)

    for token in (t1, t2):
        s.call("POST", CLIENT + "/logout", {}, token)
    print("room " + room)
    print("text " + text)


if __name__ == "__main__":
    main()
