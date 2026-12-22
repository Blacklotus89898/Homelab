# element

The chat in a browser: <https://element.lab.home>, on the home network or over WireGuard.
It is [Element Web](https://github.com/element-hq/element-web), fixed to the homelab's
Matrix server (`services/chat`); the phones keep using Element X.

## Sign in

1. Open <https://element.lab.home> (WireGuard on, when away from home).
2. Sign in with your Matrix user name and password. The server is already filled in and can't be changed.
3. **Verify the session:** approve it from your phone, or enter your recovery key. Without
   that step, older encrypted messages stay unreadable in this browser.

Each browser is a new device: its keys live in that browser's storage. Signing out, or
clearing the site's data, removes them; sign in and verify again. Remove old sessions in
*Settings → Sessions*.

## What it can't do here

- No sign-up, password reset or e-mail/phone login (accounts come from `tools/chat/people.py`).
- No integrations, maps or bug reports: nothing in `config/config.json` points outside.
- Calls are not tested in the browser.

## Login and network

| Path | Who gets in |
|---|---|
| everything | anyone on the LAN or WireGuard: static files only; the Matrix login is the real one |

The pod has no way out (`networkpolicy.yaml`): the browser talks to
`https://chat.blacklotus89898.ca:30020` itself. Synapse allows that from any page (CORS `*`,
checked 2026-12-22).

## Operations

```bash
kubectl -n element get pods
kubectl -n element logs deploy/element --tail=20
```

- **Settings:** `config/config.json` ([options](https://github.com/element-hq/element-web/blob/develop/docs/config.md)). Merging rolls the pod.
- **Upgrade:** change tag and digest in `deployment.yaml`. Element Web keeps no data on the server, so going back is safe.
