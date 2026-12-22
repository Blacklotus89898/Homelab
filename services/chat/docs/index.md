# chat

Private messages for family and friends: a [Matrix](https://matrix.org) server (Synapse)
that people use from the **Element X** app. It works on the home network and over
WireGuard only. Text and photos are encrypted on the phones; the server can't read them.

What the server does know: who has an account, who is in which room, and when messages
were sent. For notifications, Element's and Apple's or Google's servers learn that a
message arrived, not who wrote it or what it says.

## Join

Give the person their user name and password in person or by phone call.

1. Turn on WireGuard (not needed on the home Wi-Fi). Keep it on to receive messages.
2. Install **Element X** from the App Store or Google Play.
3. Choose to sign in, change the account provider to `chat.blacklotus89898.ca:30020`,
   and enter the user name and password.
   On a computer, use <https://element.lab.home> in the browser instead (`services/element`).
4. Turn on **Recovery** in the settings and save the recovery key in a password manager.
   **Without it, a new or reset phone can't read old messages.** Nobody can recover it.

## Manage people

In your own terminal, from the repo. The commands print passwords, so don't run them
through an AI assistant.

```bash
python tools/chat/people.py owner NAME                # your own account, once
python tools/chat/people.py add NAME
python tools/chat/people.py list --owner YOU
python tools/chat/people.py reset NAME --owner YOU    # new password, logs out every device
python tools/chat/people.py remove NAME --owner YOU   # for good: the name can't be used again
```

- **Lost phone:** `reset`, then remove that phone's WireGuard peer.
- After a reset, the person needs the recovery key to read old messages.
- Messages that a removed person already received stay on their phone.
- **Friends:** allow only `192.168.0.108`, TCP 30020, for their WireGuard peer on CT 109.

## Login

| Path | Who gets in |
|---|---|
| `/health`, `/.well-known/matrix/client` | anyone on the LAN or WireGuard |
| `/_matrix/client/`, `/_matrix/media/`, `/_synapse/client/` | Synapse: user name and password |
| everything else, such as the admin and server-to-server paths | closed (404) |

Nobody can sign up by themselves. After five wrong passwords, that person has to wait.

## Operations

**There is no backup.** Accounts, encrypted messages and photos are only on the worker's
disk; the keys to read them are on the phones. Losing the disk loses the accounts and
all history that is not on a phone.

```bash
kubectl -n chat get pods,certificate
kubectl -n chat logs deploy/synapse --tail=50
tools/chat/local.sh up      # the same server on this computer, then: test, down
```

- **Settings:** change `configmap.yaml`, test it locally, and raise `homelab.io/config` in
  `synapse.yaml` or `nginx.yaml`, so that the pod restarts with the new settings.
- **Upgrade:** read the [upgrade notes](https://element-hq.github.io/synapse/latest/upgrade),
  change the image in `synapse.yaml` and `tools/chat/local.sh`, and run the local test.
  Synapse may change the database, so going back can fail. PostgreSQL stays on 17: a new
  major version needs a dump and restore.
- **Certificate:** cert-manager renews it through Cloudflare's DNS
  (`platform/gateways/letsencrypt.yaml`). For a new token, delete
  `platform/gateways/sealed-dns-token.yaml` and run `tools/chat/seal-dns-token.sh`.
- **Never change `server_name`.** It is part of every account and room.
- **Never run `tools/chat/seal.sh` again** while the database exists: the new password
  would not match it.
